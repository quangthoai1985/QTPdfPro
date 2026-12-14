"""Danh mục phông chữ Windows dùng được cho chữ tiếng Việt (hộp chữ, chữ điền, sửa chữ, đầu/chân trang…).

- Quét thư mục phông của Windows (`%WINDIR%\\Fonts`) và phông cài riêng cho người dùng
  (`%LOCALAPPDATA%\\Microsoft\\Windows\\Fonts`) — hoặc chỉ `QT_PDF_PRO_FONT_DIR` nếu đặt (test).
- Mỗi tệp đọc bằng fontTools (chỉ bảng `name`, `OS/2`, `head`, `cmap`): tên họ (nameID 1 — nhóm 4 kiểu Thường /
  Đậm / Nghiêng / Đậm nghiêng như Word), kiểu, có đủ 134 chữ cái tiếng Việt có dấu không, có cho nhúng vào
  tài liệu không (`OS/2.fsType` = 2 «Restricted» thì không dùng).
- Kết quả lưu đệm theo (kích thước, thời điểm sửa) của từng tệp ở `<thư mục dữ liệu>/font_cache.json`; lần đầu
  ~5 giây cho ~1.300 tệp, các lần sau chỉ vài chục mili-giây. Trong một tiến trình chỉ quét một lần.
- Ba họ quen thuộc giữ khoá cũ: `sans` = Arial, `serif` = Times New Roman, `mono` = Courier New (tương thích
  kiểu dáng đã lưu và JSON CLI cũ). Họ khác dùng chính tên họ làm khoá, vd `"Segoe UI"`, `"Calibri"`.

Không import Qt.
"""

from __future__ import annotations

import bisect
import json
import logging
import os
import re
import struct
import threading
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

ALIASES: Dict[str, str] = {"sans": "Arial", "serif": "Times New Roman", "mono": "Courier New"}
ALIAS_FILES: Dict[str, Dict[str, str]] = {
    "sans": {"": "arial.ttf", "b": "arialbd.ttf", "i": "ariali.ttf", "bi": "arialbi.ttf"},
    "serif": {"": "times.ttf", "b": "timesbd.ttf", "i": "timesi.ttf", "bi": "timesbi.ttf"},
    "mono": {"": "cour.ttf", "b": "courbd.ttf", "i": "couri.ttf", "bi": "courbi.ttf"},
}
FONT_SUFFIXES = (".ttf", ".otf", ".ttc")
CACHE_FORMAT = 2
CACHE_NAME = "font_cache.json"

# Mọi chữ cái tiếng Việt có dấu (thường + hoa) — phông thiếu một chữ là không dùng được cho văn bản tiếng Việt
VIETNAMESE_LETTERS = (
    "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
)
VIETNAMESE_CODEPOINTS = frozenset(ord(c) for c in VIETNAMESE_LETTERS + VIETNAMESE_LETTERS.upper())

_STYLE_KEYS = ("", "b", "i", "bi")
_FALLBACK_ORDER = {"": ("", "b", "i", "bi"), "b": ("b", "", "bi", "i"), "i": ("i", "", "bi", "b"),
                   "bi": ("bi", "b", "i", "")}


def style_key(bold: bool, italic: bool) -> str:
    return ("b" if bold else "") + ("i" if italic else "")


@dataclass(frozen=True)
class FontFace:
    """Một tệp phông (một kiểu của một họ)."""

    path: str
    family: str
    bold: bool
    italic: bool
    vietnamese: bool
    embeddable: bool = True
    postscript: str = ""
    weight: int = 400  # OS/2.usWeightClass

    def score(self) -> Tuple[int, int]:
        """Độ «chuẩn» của tệp cho kiểu của nó (nhỏ hơn = tốt hơn): đủ tiếng Việt & nhúng được, độ đậm gần
        400 (thường) / 700 (đậm) — để «Roboto Black Italic» không lấn «Roboto Bold Italic»."""
        target = 700 if self.bold else 400
        return (0 if (self.vietnamese and self.embeddable) else 1, abs(self.weight - target))

    @property
    def key(self) -> str:
        return style_key(self.bold, self.italic)


@dataclass
class FontFamily:
    """Một họ phông: tối đa 4 kiểu Thường («»), Đậm («b»), Nghiêng («i»), Đậm nghiêng («bi»)."""

    name: str
    faces: Dict[str, FontFace] = field(default_factory=dict)

    @property
    def vietnamese(self) -> bool:
        return any(f.vietnamese and f.embeddable for f in self.faces.values())

    def styles(self) -> List[str]:
        return [k for k in _STYLE_KEYS if k in self.faces]


@dataclass(frozen=True)
class ResolvedFace:
    """Tệp phông chọn được cho (họ, đậm, nghiêng); `fake_bold` / `fake_italic` = họ không có kiểu đó → giả lập."""

    path: str
    family: str
    fake_bold: bool = False
    fake_italic: bool = False


# ─── Thư mục phông ─────────────────────────────────────────────────────────


def windows_font_dir() -> Optional[Path]:
    """Thư mục phông có Arial/Times New Roman (hoặc `QT_PDF_PRO_FONT_DIR`); None nếu không có."""
    candidates = [os.environ.get("QT_PDF_PRO_FONT_DIR", "")]
    candidates.append(str(Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"))
    for c in candidates:
        if c and (Path(c) / "arial.ttf").exists():
            return Path(c)
    return None


def font_dirs() -> List[Path]:
    """Các thư mục quét phông: `QT_PDF_PRO_FONT_DIR` (nếu đặt — chỉ thư mục đó), ngược lại phông hệ thống +
    phông cài riêng của người dùng."""
    override = os.environ.get("QT_PDF_PRO_FONT_DIR", "").strip()
    if override:
        return [Path(p) for p in override.split(os.pathsep) if p and Path(p).is_dir()]
    dirs = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"]
    local = os.environ.get("LOCALAPPDATA", "")
    if local:
        dirs.append(Path(local) / "Microsoft" / "Windows" / "Fonts")
    return [d for d in dirs if d.is_dir()]


def alias_key(family: str) -> str:
    """Khoá lưu cho một họ: Arial / Times New Roman / Courier New → `sans` / `serif` / `mono`; họ khác giữ tên."""
    family = (family or "").strip()
    if family in ALIASES:
        return family
    for key, name in ALIASES.items():
        if family.casefold() == name.casefold():
            return key
    return family


def display_name(family: str) -> str:
    """Tên hiển thị của khoá họ phông (`serif` → «Times New Roman»)."""
    return ALIASES.get(family, family)


# ─── Đọc một tệp phông ─────────────────────────────────────────────────────


def _name(table, *ids: int) -> str:
    for nid in ids:
        rec = table.getName(nid, 3, 1, 0x409) or table.getName(nid, 1, 0, 0)
        if rec is None:
            for r in table.names:
                if r.nameID == nid:
                    rec = r
                    break
        if rec is not None:
            try:
                text = rec.toUnicode().strip()
            except Exception:
                continue
            if text:
                return text
    return ""


def _cmap_has_all(raw: bytes, codepoints: frozenset) -> bool:
    """Bảng `cmap` (dữ liệu thô) có đủ glyph cho mọi mã trong `codepoints` không — đọc thẳng định dạng 4 / 12
    của bảng con Unicode (nhanh hơn `TTFont.getBestCmap` hàng chục lần: không dựng tên glyph)."""
    try:
        _ver, n = struct.unpack_from(">HH", raw, 0)
        subs = []
        for i in range(n):
            pid, eid, off = struct.unpack_from(">HHI", raw, 4 + 8 * i)
            if (pid, eid) in ((3, 10), (0, 4), (0, 6), (3, 1), (0, 3), (0, 1), (0, 0)):
                fmt = struct.unpack_from(">H", raw, off)[0]
                if fmt in (4, 12):
                    rank = 0 if fmt == 12 else 1
                    subs.append((rank, fmt, off))
        if not subs:
            return False
        subs.sort()
        _rank, fmt, off = subs[0]
        if fmt == 12:
            ngroups = struct.unpack_from(">I", raw, off + 12)[0]
            flat = struct.unpack_from(f">{3 * ngroups}I", raw, off + 16)
            g_starts, g_ends, g_gids = flat[0::3], flat[1::3], flat[2::3]
            for cp in codepoints:
                i = bisect.bisect_right(g_starts, cp) - 1
                if i < 0 or cp > g_ends[i] or not (g_gids[i] + cp - g_starts[i]):
                    return False
            return True
        seg2 = struct.unpack_from(">H", raw, off + 6)[0]
        segs = seg2 // 2
        ends = struct.unpack_from(f">{segs}H", raw, off + 14)
        starts = struct.unpack_from(f">{segs}H", raw, off + 16 + seg2)
        deltas = struct.unpack_from(f">{segs}h", raw, off + 16 + 2 * seg2)
        ro_pos = off + 16 + 3 * seg2
        ranges = struct.unpack_from(f">{segs}H", raw, ro_pos)
        for cp in codepoints:
            if cp > 0xFFFF:
                return False
            i = bisect.bisect_left(ends, cp)
            if i >= segs or starts[i] > cp:
                return False
            if ranges[i] == 0:
                gid = (cp + deltas[i]) & 0xFFFF
            else:
                addr = ro_pos + 2 * i + ranges[i] + 2 * (cp - starts[i])
                gid = struct.unpack_from(">H", raw, addr)[0]
                if gid:
                    gid = (gid + deltas[i]) & 0xFFFF
            if not gid:
                return False
        return True
    except (struct.error, IndexError):
        return False


def read_font_file(path: Path) -> Optional[dict]:
    """Thông tin một tệp phông (mặt đầu tiên với `.ttc`) → dict lưu đệm, None nếu không đọc được."""
    from fontTools.ttLib import TTFont  # nạp khi cần: fontTools khá nặng

    try:
        tt = TTFont(str(path), lazy=True, fontNumber=0)
    except Exception:
        return None
    try:
        name = tt["name"]
        family = _name(name, 1, 16)
        sub = _name(name, 2, 17).lower()
        if not family:
            return None
        mac = int(getattr(tt["head"], "macStyle", 0)) if "head" in tt else 0
        os2 = tt["OS/2"] if "OS/2" in tt else None
        fs_sel = int(getattr(os2, "fsSelection", 0)) if os2 is not None else 0
        fs_type = int(getattr(os2, "fsType", 0)) if os2 is not None else 0
        weight = int(getattr(os2, "usWeightClass", 0) or 0) if os2 is not None else 0
        bold = bool(fs_sel & 0x20) or bool(mac & 1) or "bold" in sub
        italic = bool(fs_sel & 0x01) or bool(mac & 2) or "italic" in sub or "oblique" in sub
        try:
            vietnamese = _cmap_has_all(tt.reader["cmap"], VIETNAMESE_CODEPOINTS)
        except Exception:
            vietnamese = False
        return {
            "family": family,
            "bold": bold,
            "italic": italic,
            "vi": vietnamese,
            "embed": (fs_type & 0x000F) != 2,
            "ps": _name(name, 6),
            "weight": weight or (700 if bold else 400),
        }
    except Exception:
        return None
    finally:
        try:
            tt.close()
        except Exception:
            pass


# ─── Quét & lưu đệm ────────────────────────────────────────────────────────

_lock = threading.Lock()
_memo: Dict[Tuple[str, ...], Dict[str, FontFamily]] = {}


def _cache_path() -> Path:
    from qtpdfpro.core.settings import get_data_dir

    return get_data_dir() / CACHE_NAME


def _load_cache(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("format") == CACHE_FORMAT and isinstance(data.get("files"), dict):
            return data["files"]
    except Exception:
        pass
    return {}


def _save_cache(path: Path, files: dict) -> None:
    try:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"format": CACHE_FORMAT, "files": files}, ensure_ascii=False), encoding="utf-8",
                       newline="\n")
        os.replace(tmp, path)
    except OSError:
        pass  # không ghi được đệm thì lần sau quét lại


def _iter_font_files(dirs: Iterable[Path]) -> Iterable[Path]:
    for d in dirs:
        try:
            entries = sorted(d.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for p in entries:
            if p.suffix.lower() in FONT_SUFFIXES and p.is_file():
                yield p


def scan_fonts(dirs: Optional[Iterable[Path]] = None, cache_file: Optional[Path] = None,
               refresh: bool = False) -> Dict[str, FontFamily]:
    """Quét `dirs` (mặc định `font_dirs()`) → {tên họ: FontFamily}. Tệp không đổi lấy từ đệm `cache_file`."""
    dirs = list(font_dirs() if dirs is None else dirs)
    cache_file = _cache_path() if cache_file is None else cache_file
    old = {} if refresh else _load_cache(cache_file)
    new: dict = {}
    fams: Dict[str, FontFamily] = {}
    ft_log = logging.getLogger("fontTools")
    level = ft_log.level
    ft_log.setLevel(logging.CRITICAL)  # phông lỗi nhẹ (dấu thời gian, cmap) làm fontTools in cảnh báo hàng loạt
    try:
        _scan_into(dirs, old, new, fams)
    finally:
        ft_log.setLevel(level)
    if new != old:
        _save_cache(cache_file, new)
    return fams


def _scan_into(dirs: List[Path], old: dict, new: dict, fams: Dict[str, FontFamily]) -> None:
    for p in _iter_font_files(dirs):
        try:
            st = p.stat()
        except OSError:
            continue
        key = str(p)
        rec = old.get(key)
        if not (rec and rec.get("size") == st.st_size and rec.get("mtime") == int(st.st_mtime)):
            info = read_font_file(p)
            rec = {"size": st.st_size, "mtime": int(st.st_mtime)}
            rec.update(info if info else {"error": True})
        new[key] = rec
        if rec.get("error"):
            continue
        face = FontFace(path=key, family=rec["family"], bold=bool(rec["bold"]), italic=bool(rec["italic"]),
                        vietnamese=bool(rec["vi"]), embeddable=bool(rec.get("embed", True)),
                        postscript=rec.get("ps", ""), weight=int(rec.get("weight", 400)))
        fam = fams.setdefault(face.family, FontFamily(face.family))
        current = fam.faces.get(face.key)
        # Trùng kiểu: giữ tệp «chuẩn» hơn (FontFace.score); ngang nhau thì giữ tệp gặp trước (phông hệ thống)
        if current is None or face.score() < current.score():
            fam.faces[face.key] = face


def families(refresh: bool = False) -> Dict[str, FontFamily]:
    """Mọi họ phông đã cài (quét một lần mỗi tiến trình; `refresh=True` quét lại không dùng đệm)."""
    key = tuple(str(d) for d in font_dirs())
    with _lock:
        if refresh or key not in _memo:
            _memo[key] = scan_fonts([Path(k) for k in key], refresh=refresh)
        return _memo[key]


def peek_families() -> Optional[Dict[str, FontFamily]]:
    """Danh mục nếu đã quét trong tiến trình này, None nếu chưa (không quét — dùng trên luồng giao diện)."""
    return _memo.get(tuple(str(d) for d in font_dirs()))


def clear_memo() -> None:
    with _lock:
        _memo.clear()


def vietnamese_families(fams: Optional[Dict[str, FontFamily]] = None) -> List[str]:
    """Tên các họ phông đủ chữ tiếng Việt và cho nhúng, xếp theo bảng chữ cái (không phân biệt hoa thường)."""
    fams = families() if fams is None else fams
    return sorted((n for n, f in fams.items() if f.vietnamese), key=lambda s: s.casefold())


# ─── Chọn tệp phông cho (họ, đậm, nghiêng) ─────────────────────────────────


def _alias_face(key: str, bold: bool, italic: bool) -> Optional[ResolvedFace]:
    d = windows_font_dir()
    if d is None:
        return None
    want = style_key(bold, italic)
    for k in _FALLBACK_ORDER[want]:
        p = d / ALIAS_FILES[key][k]
        if p.exists():
            return ResolvedFace(str(p), ALIASES[key], fake_bold=bold and "b" not in k,
                                fake_italic=italic and "i" not in k)
    return None


def resolve_face(family: str, bold: bool = False, italic: bool = False,
                 scan: bool = True) -> Optional[ResolvedFace]:
    """Tệp phông cho họ `family` (khoá `sans`/`serif`/`mono` hoặc tên họ) ở kiểu (đậm, nghiêng).

    Họ thiếu kiểu → dùng kiểu gần nhất và đánh dấu giả lập (`fake_bold` / `fake_italic`). None nếu không có họ
    đó (hoặc chưa quét và `scan=False`) — nơi gọi tự lùi về Arial."""
    key = alias_key(family)
    if key in ALIASES:
        return _alias_face(key, bold, italic)
    fams = families() if scan else peek_families()
    if not fams:
        return None
    fam = fams.get(family) or next((f for n, f in fams.items() if n.casefold() == family.casefold()), None)
    if fam is None or not fam.faces:
        return None
    want = style_key(bold, italic)
    usable = {k: f for k, f in fam.faces.items() if f.embeddable} or fam.faces
    for k in _FALLBACK_ORDER[want]:
        face = usable.get(k)
        if face is not None:
            return ResolvedFace(face.path, fam.name, fake_bold=bold and "b" not in k,
                                fake_italic=italic and "i" not in k)
    return None


def family_faces(family: str, scan: bool = True) -> Dict[str, str]:
    """{kiểu: đường dẫn} của họ `family` (chỉ các kiểu có thật)."""
    key = alias_key(family)
    if key in ALIASES:
        d = windows_font_dir()
        if d is None:
            return {}
        return {k: str(d / f) for k, f in ALIAS_FILES[key].items() if (d / f).exists()}
    fams = families() if scan else peek_families()
    fam = (fams or {}).get(family)
    if fam is None:
        return {}
    return {k: f.path for k, f in fam.faces.items() if f.embeddable}


def is_available(family: str, scan: bool = True) -> bool:
    return resolve_face(family, scan=scan) is not None


# ─── Đoán họ phông từ tên phông trong PDF ──────────────────────────────────

_STYLE_TAIL_RE = re.compile(
    r"[-,_ ]?(psmt|ps|mt|regular|roman|bolditalic|boldoblique|bold|italic|oblique|semibold|light|medium|black|"
    r"condensed|narrow|it|bd|bi)$", re.IGNORECASE)


def _compact(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", name).casefold())


def family_for_pdf_font(font_name: str, fams: Optional[Dict[str, FontFamily]] = None) -> Optional[str]:
    """Khoá họ phông đã cài khớp với tên phông PDF (`TimesNewRomanPSMT` → `serif`, `Calibri-Bold` → `Calibri`);
    None nếu không khớp. `fams=None` → chỉ dùng danh mục đã quét (không quét trên luồng gọi)."""
    from qtpdfpro.core.font_resolver import strip_subset_prefix

    clean = strip_subset_prefix(font_name or "")
    if not clean:
        return None
    base = clean.split("+")[-1]
    head = base.split("-")[0].split(",")[0]
    candidates = []
    for c in (base, head):
        cur = c
        for _ in range(4):
            cur2 = _STYLE_TAIL_RE.sub("", cur)
            if cur2 == cur:
                break
            cur = cur2
        candidates += [_compact(c), _compact(cur)]
    candidates = [c for c in candidates if c]
    for key, name in ALIASES.items():
        if _compact(name) in candidates:
            return key
    fams = peek_families() if fams is None else fams
    if not fams:
        return None
    by_compact: Dict[str, str] = {}
    for n, fam in fams.items():
        if not fam.vietnamese:
            continue
        by_compact.setdefault(_compact(n), n)
        for face in fam.faces.values():
            if face.postscript:
                by_compact.setdefault(_compact(face.postscript.split("-")[0]), n)
    for c in candidates:
        if c in by_compact:
            return alias_key(by_compact[c])
    return None


def missing_characters(family: str, text: str, bold: bool = False, italic: bool = False) -> str:
    """Các ký tự của `text` mà phông không có (bỏ khoảng trắng) — để cảnh báo trước khi đặt chữ."""
    face = resolve_face(family, bold, italic)
    if face is None:
        return ""
    import fitz

    try:
        font = fitz.Font(fontfile=face.path)
    except Exception:
        return ""
    out = []
    for ch in dict.fromkeys(unicodedata.normalize("NFC", text or "")):
        if ch.isspace():
            continue
        if not font.has_glyph(ord(ch)):
            out.append(ch)
    return "".join(out)


def font_list(only_vietnamese: bool = True) -> List[dict]:
    """Danh sách họ phông cho CLI (`fonts --list`)."""
    fams = families()
    out = []
    for name in sorted(fams, key=lambda s: s.casefold()):
        fam = fams[name]
        if only_vietnamese and not fam.vietnamese:
            continue
        out.append({
            "family": name,
            "key": alias_key(name),
            "vietnamese": fam.vietnamese,
            "styles": fam.styles(),
            "files": {k: f.path for k, f in fam.faces.items()},
        })
    return out
