"""Chỉnh sửa PDF mở rộng (học từ nhóm «Edit a PDF» / «Organize pages» của PdfCraft).

- **Trang**: chèn trang từ tệp PDF khác vào vị trí bất kỳ (`insert_pages_from_pdf`), thay trang bằng trang của tệp
  khác (`replace_pages`), đảo thứ tự trang (`reverse_pages`), nhãn trang i, ii, iii… / A-1… (`set_page_labels`).
- **Sửa nội dung gốc**: dòng chữ có sẵn trên trang (`text_line_at` → `replace_text_line`: xoá chữ cũ bằng redaction
  chỉ-chữ rồi đặt chữ mới bằng phông Windows nhúng tập con, cùng chân chữ / cỡ / màu / đậm-nghiêng), ảnh có sẵn
  (`image_at` → `replace_image` / `delete_image`).
- **Đầu/chân trang, dấu nước, nền, Bates**: gỡ bỏ (`remove_stamp_layer`) và đánh số Bates liên tục qua nhiều tệp
  (`bates_files`).

Mọi hàm `*_in_doc` / nhận `doc` thay đổi tài liệu đang mở (giao diện bọc trong `EditSession.run_doc_operation` để
Hoàn tác); hàm `*_pdf` / `bates_files` chạy trên tệp (CLI). Không phụ thuộc `PySide6`.
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import fitz  # PyMuPDF

from qtpdfpro.core import stamp_layers
from qtpdfpro.core.font_resolver import convert_tcvn3_to_unicode, detect_font_encoding, strip_subset_prefix
from qtpdfpro.core.page_ops import PageOpsError, parse_page_selection
from qtpdfpro.core.page_stamp import _TextStamps, _run_on_file
from qtpdfpro.core import system_fonts
from qtpdfpro.core.pdf_io import PathLike, PdfToolError, ToolResult, open_pdf

__all__ = [
    "ContentEditError", "insert_pages_from_pdf", "replace_pages", "reverse_pages", "LABEL_STYLES",
    "PageLabelRule", "set_page_labels", "page_label_rules", "page_labels", "TextLine", "text_line_at",
    "replace_text_line", "PageImage", "image_at", "replace_image", "delete_image", "remove_stamp_layer",
    "bates_files",
]


class ContentEditError(ValueError):
    """Lỗi thao tác chỉnh sửa (thông báo tiếng Việt cho người dùng)."""


def _open_source(src: "PathLike | fitz.Document", password: Optional[str] = None) -> Tuple[fitz.Document, bool]:
    if isinstance(src, fitz.Document):
        return src, False
    return open_pdf(src, password).doc, True


# ─── Chèn / thay / đảo trang ───────────────────────────────────────────────


def insert_pages_from_pdf(
    doc: fitz.Document,
    src: "PathLike | fitz.Document",
    *,
    pages_spec: str = "",
    at: int = -1,
    password: Optional[str] = None,
) -> Tuple[int, int]:
    """Chèn các trang `pages_spec` (mặc định tất cả) của `src` vào `doc` trước vị trí `at` (0-based; -1 = cuối).

    Giữ chú thích, liên kết của trang nguồn. Trả (chỉ số trang chèn đầu tiên, số trang đã chèn)."""
    source, owned = _open_source(src, password)
    try:
        if source.page_count == 0:
            raise ContentEditError("Tệp nguồn không có trang nào.")
        picks = parse_page_selection(pages_spec, source.page_count)
        if not picks:
            raise ContentEditError("Không có trang nguồn nào được chọn.")
        start = doc.page_count if at is None or at < 0 or at > doc.page_count else int(at)
        if source is doc:  # chèn từ chính tài liệu → chép qua bản tạm (insert_pdf không nhận cùng tài liệu)
            tmp = fitz.open("pdf", doc.tobytes())
            try:
                return insert_pages_from_pdf(doc, tmp, pages_spec=pages_spec, at=at)
            finally:
                tmp.close()
        pos = start
        for run in _runs(picks):
            doc.insert_pdf(source, from_page=run[0], to_page=run[-1], start_at=pos, links=True, annots=True)
            pos += len(run)
        return start, len(picks)
    finally:
        if owned:
            source.close()


def _runs(indices: Sequence[int]) -> List[List[int]]:
    """Gom chỉ số liên tiếp tăng dần thành từng đoạn (mỗi đoạn một lần `insert_pdf`)."""
    runs: List[List[int]] = []
    for i in indices:
        if runs and i == runs[-1][-1] + 1:
            runs[-1].append(i)
        else:
            runs.append([i])
    return runs


def replace_pages(
    doc: fitz.Document,
    target_spec: str,
    src: "PathLike | fitz.Document",
    *,
    source_spec: str = "",
    password: Optional[str] = None,
) -> int:
    """Thay các trang `target_spec` của `doc` bằng các trang `source_spec` của `src` (từng cặp theo thứ tự).

    Số trang nguồn phải bằng số trang đích (trống = lấy số trang đầu tiên của nguồn cho đủ). Trả số trang đã thay."""
    if not (target_spec or "").strip():
        raise ContentEditError("Hãy nhập các trang cần thay (vd «2» hoặc «3-5»).")
    targets = parse_page_selection(target_spec, doc.page_count)
    if not targets:
        raise ContentEditError("Không có trang đích hợp lệ.")
    source, owned = _open_source(src, password)
    try:
        if source.page_count == 0:
            raise ContentEditError("Tệp nguồn không có trang nào.")
        if (source_spec or "").strip():
            picks = parse_page_selection(source_spec, source.page_count)
        else:
            picks = list(range(min(len(targets), source.page_count)))
        if len(picks) != len(targets):
            raise ContentEditError(
                f"Số trang nguồn ({len(picks)}) khác số trang cần thay ({len(targets)})."
            )
        if source is doc:
            tmp = fitz.open("pdf", doc.tobytes())
            try:
                return replace_pages(doc, target_spec, tmp, source_spec=",".join(str(p + 1) for p in picks))
            finally:
                tmp.close()
        for t, s in zip(targets, picks):
            doc.insert_pdf(source, from_page=s, to_page=s, start_at=t, links=True, annots=True)
            doc.delete_page(t + 1)
        return len(targets)
    finally:
        if owned:
            source.close()


def reverse_pages(doc: fitz.Document, pages_spec: str = "") -> int:
    """Đảo ngược thứ tự trang: cả tài liệu, hoặc chỉ khối trang `pages_spec` (các trang khác giữ nguyên chỗ)."""
    n = doc.page_count
    if n < 2:
        return 0
    chosen = sorted(set(parse_page_selection(pages_spec, n)))
    if len(chosen) < 2:
        return 0
    order = list(range(n))
    for slot, page in zip(chosen, reversed(chosen)):
        order[slot] = page
    doc.select(order)
    return len(chosen)


# ─── Nhãn trang (PageLabels) ───────────────────────────────────────────────

# Kiểu số của nhãn trang theo chuẩn PDF (ISO 32000 §12.4.2)
LABEL_STYLES: List[Tuple[str, str]] = [
    ("D", "1, 2, 3"),
    ("r", "i, ii, iii"),
    ("R", "I, II, III"),
    ("a", "a, b, c"),
    ("A", "A, B, C"),
    ("", "Chỉ tiền tố (không số)"),
]


@dataclass
class PageLabelRule:
    """Từ trang `start_page` (1-based) trở đi: nhãn = `prefix` + số kiểu `style` bắt đầu từ `first_number`."""

    start_page: int = 1
    style: str = "D"
    prefix: str = ""
    first_number: int = 1

    def to_pymupdf(self) -> dict:
        return {"startpage": self.start_page - 1, "prefix": self.prefix, "style": self.style,
                "firstpagenum": self.first_number}


def page_label_rules(doc: fitz.Document) -> List[PageLabelRule]:
    """Quy tắc nhãn trang đang có trong tài liệu (rỗng = dùng số trang thường)."""
    out = []
    try:
        raw = doc.get_page_labels() or []
    except Exception:
        raw = []
    for r in raw:
        out.append(PageLabelRule(int(r.get("startpage", 0)) + 1, r.get("style", "") or "",
                                 r.get("prefix", "") or "", int(r.get("firstpagenum", 1) or 1)))
    return sorted(out, key=lambda r: r.start_page)


def set_page_labels(doc: fitz.Document, rules: Sequence[PageLabelRule]) -> int:
    """Đặt nhãn trang theo `rules` (rỗng = xoá nhãn, quay về 1, 2, 3…). Trả số quy tắc đã ghi."""
    valid = {k for k, _ in LABEL_STYLES}
    seen: Dict[int, PageLabelRule] = {}
    for r in rules:
        if r.style not in valid:
            raise ContentEditError(f"Kiểu số nhãn trang không hợp lệ: «{r.style}».")
        if not 1 <= int(r.start_page) <= doc.page_count:
            raise ContentEditError(f"Trang bắt đầu {r.start_page} nằm ngoài tài liệu (1–{doc.page_count}).")
        if int(r.first_number) < 1:
            raise ContentEditError("Số bắt đầu của nhãn trang phải ≥ 1.")
        seen[int(r.start_page)] = PageLabelRule(int(r.start_page), r.style, unicodedata.normalize("NFC", r.prefix),
                                                int(r.first_number))
    ordered = [seen[k] for k in sorted(seen)]
    if ordered and ordered[0].start_page != 1:  # PDF bắt buộc quy tắc cho trang đầu → trang trước đó số thường
        ordered.insert(0, PageLabelRule(1, "D", "", 1))
    doc.set_page_labels([r.to_pymupdf() for r in ordered])
    return len(ordered)


def page_labels(doc: fitz.Document) -> List[str]:
    """Nhãn hiển thị của từng trang (khi tài liệu không có nhãn: «1», «2»…)."""
    out = []
    for p in doc:
        try:
            lbl = p.get_label()
        except Exception:
            lbl = ""
        out.append(lbl or str(p.number + 1))
    return out


def parse_label_rules(spec: str) -> List[PageLabelRule]:
    """CLI: `'1:r;5:D;20:D:PL-:1'` → các quy tắc `trang:kiểu[:tiền tố[:số đầu]]` (kiểu `-` = chỉ tiền tố)."""
    rules = []
    for part in [p.strip() for p in (spec or "").split(";") if p.strip()]:
        bits = part.split(":")
        if len(bits) < 2:
            raise ContentEditError(f"Quy tắc nhãn trang không hợp lệ: «{part}» (dạng trang:kiểu[:tiền tố[:số]]).")
        try:
            start = int(bits[0])
            first = int(bits[3]) if len(bits) > 3 and bits[3].strip() else 1
        except ValueError as exc:
            raise ContentEditError(f"Quy tắc nhãn trang không hợp lệ: «{part}».") from exc
        style = "" if bits[1].strip() == "-" else bits[1].strip()
        rules.append(PageLabelRule(start, style, bits[2] if len(bits) > 2 else "", first))
    return rules


# ─── Sửa dòng chữ có sẵn ──────────────────────────────────────────────────


@dataclass
class TextLine:
    """Một dòng chữ có sẵn trên trang (toạ độ trang chưa xoay, như `get_text`)."""

    page_index: int
    text: str
    bbox: fitz.Rect
    origin: fitz.Point  # chân chữ của ký tự đầu (trang chưa xoay)
    size: float
    font: str
    family: str  # "serif" | "sans" | "mono" | tên họ phông Windows đã cài trùng phông gốc (vd "Calibri")
    bold: bool
    italic: bool
    color: str  # "#RRGGBB"
    angle: float = 0.0  # góc dòng chữ theo hướng người đọc nhìn (độ, ngược chiều kim đồng hồ)
    spans: List[fitz.Rect] = field(default_factory=list)


def _family_of(font: str) -> str:
    """Họ phông để viết lại dòng chữ: phông Windows đã cài trùng tên phông gốc (khi danh mục phông đã quét —
    `system_fonts.families()`), ngược lại Arial / Times New Roman / Courier New gần nhất."""
    installed = system_fonts.family_for_pdf_font(font)
    if installed:
        return installed
    name = strip_subset_prefix(font).lower()
    if any(k in name for k in ("courier", "mono", "consol")):
        return "mono"
    if any(k in name for k in ("times", "roman", "serif", "georgia", "cambria", "garamond", "book", ".vntime")) \
            and "sans" not in name:
        return "serif"
    return "sans"


def _span_text(span: dict) -> str:
    text = span.get("text", "")
    font = span.get("font", "")
    if detect_font_encoding(font) == "tcvn3":
        clean = strip_subset_prefix(font)
        text = convert_tcvn3_to_unicode(text, is_upper_font=bool(re.search(r"H$", clean)))
    return text


def _display_angle(page: fitz.Page, origin: fitz.Point, direction: Sequence[float]) -> float:
    m = page.rotation_matrix
    p0 = origin * m
    p1 = fitz.Point(origin.x + direction[0], origin.y + direction[1]) * m
    # trục y của trang hướng xuống → góc người đọc thấy = -atan2(dy, dx)
    return round(-math.degrees(math.atan2(p1.y - p0.y, p1.x - p0.x)), 1)


def text_line_at(page: fitz.Page, point, tolerance: float = 2.0) -> Optional[TextLine]:
    """Dòng chữ chứa điểm `point` (toạ độ trang chưa xoay), None nếu không có."""
    pt = fitz.Point(point)
    best: Optional[Tuple[float, dict, dict]] = None
    for block in page.get_text("dict", flags=fitz.TEXTFLAGS_TEXT).get("blocks", []):
        for line in block.get("lines", []):
            r = fitz.Rect(line["bbox"])
            grown = fitz.Rect(r.x0 - tolerance, r.y0 - tolerance, r.x1 + tolerance, r.y1 + tolerance)
            if not grown.contains(pt):
                continue
            spans = [s for s in line.get("spans", []) if s.get("text", "").strip()]
            if not spans:
                continue
            dist = abs((r.y0 + r.y1) / 2 - pt.y)
            if best is None or dist < best[0]:
                best = (dist, line, block)
    if best is None:
        return None
    line = best[1]
    spans = [s for s in line["spans"] if s.get("text", "")]
    main = max((s for s in spans if s.get("text", "").strip()), key=lambda s: len(s["text"].strip()))
    text = unicodedata.normalize("NFC", "".join(_span_text(s) for s in spans)).strip()
    flags = int(main.get("flags", 0))
    font = main.get("font", "")
    low = strip_subset_prefix(font).lower()
    color = int(main.get("color", 0))
    first = next(s for s in spans if s.get("text", "").strip())
    return TextLine(
        page_index=page.number,
        text=text,
        bbox=fitz.Rect(line["bbox"]),
        origin=fitz.Point(first["origin"]),
        size=round(float(main.get("size", 12.0)), 2),
        font=strip_subset_prefix(font),
        family=_family_of(font),
        bold=bool(flags & fitz.TEXT_FONT_BOLD) or "bold" in low or "black" in low,
        italic=bool(flags & fitz.TEXT_FONT_ITALIC) or "italic" in low or "oblique" in low,
        color=f"#{color:06X}",
        angle=_display_angle(page, fitz.Point(first["origin"]), line.get("dir", (1, 0))),
        spans=[fitz.Rect(s["bbox"]) for s in spans],
    )


def _has_pending_redactions(page: fitz.Page) -> bool:
    return any(True for _ in page.annots(types=[fitz.PDF_ANNOT_REDACT]))


def replace_text_line(
    doc: fitz.Document,
    line: TextLine,
    new_text: str,
    *,
    size: Optional[float] = None,
    color: Optional[str] = None,
    family: Optional[str] = None,
    bold: Optional[bool] = None,
    italic: Optional[bool] = None,
) -> Optional[fitz.Rect]:
    """Thay dòng chữ `line` bằng `new_text` (rỗng = xoá dòng). Trả khung chữ mới (trang chưa xoay) hoặc None.

    Chữ cũ bị xoá bằng redaction chỉ-chữ (ảnh & nét vẽ giữ nguyên) trên khung đã thu hẹp theo chiều dọc để không
    đụng dòng kề; chữ mới đặt cùng chân chữ / mép trái, phông Windows (`family`: khoá hoặc tên họ phông) nhúng tập con —
    vẫn tìm kiếm & sao chép được."""
    if not 0 <= line.page_index < doc.page_count:
        raise ContentEditError("Trang của dòng chữ không còn trong tài liệu.")
    page = doc[line.page_index]
    if abs(line.angle) > 0.5:
        raise ContentEditError("Hiện chỉ sửa được dòng chữ nằm ngang (theo hướng đọc).")
    if _has_pending_redactions(page):
        raise ContentEditError(
            "Trang đang có vùng «Che thông tin» chưa áp dụng — hãy áp dụng hoặc xoá vùng che trước khi sửa chữ."
        )
    new_text = unicodedata.normalize("NFC", (new_text or "").replace("\r", "").replace("\n", " ")).strip()
    fs = float(size or line.size)
    if not 2 <= fs <= 300:
        raise ContentEditError("Cỡ chữ phải từ 2 đến 300 pt.")

    # 1. Xoá chữ cũ — từng span, khung thu hẹp còn nửa giữa theo chiều cao
    for r in line.spans or [line.bbox]:
        h = r.height
        shrunk = fitz.Rect(r.x0 + 0.2, r.y0 + h * 0.3, r.x1 - 0.2, r.y1 - h * 0.3)
        if shrunk.is_empty:
            continue
        page.add_redact_annot(shrunk)
    page.apply_redactions(
        images=fitz.PDF_REDACT_IMAGE_NONE,
        graphics=fitz.PDF_REDACT_LINE_ART_NONE,
        text=fitz.PDF_REDACT_TEXT_REMOVE,
    )
    if not new_text:
        return None

    # 2. Đặt chữ mới: mép trái & chân chữ trùng dòng cũ (toạ độ trang đang hiển thị)
    stamps = _TextStamps(family or line.family, line.bold if bold is None else bool(bold), fs,
                         color or line.color, 1.0, italic=line.italic if italic is None else bool(italic))
    try:
        label = stamps.add(new_text)
        stamps.finish()
        origin = line.origin * page.rotation_matrix
        asc = stamps.font.ascender
        left = origin.x - label.pad_x
        top = origin.y - label.pad_y - asc * fs
        w = label.width + 2 * label.pad_x
        h = label.height + 2 * label.pad_y
        stamps.place(page, label, fitz.Point(left + w / 2, top + h / 2), angle=0.0, behind=False)
        disp = fitz.Rect(origin.x, top + label.pad_y, origin.x + label.width, top + label.pad_y + label.height)
        return disp * page.derotation_matrix
    finally:
        stamps.close()


# ─── Ảnh có sẵn ────────────────────────────────────────────────────────────


@dataclass
class PageImage:
    page_index: int
    xref: int
    rect: fitz.Rect  # trang chưa xoay
    width: int
    height: int


def page_images(page: fitz.Page) -> List[PageImage]:
    """Ảnh vẽ trực tiếp trên trang (không gồm ảnh trong chú thích)."""
    out = []
    for info in page.get_image_info(xrefs=True):
        xref = int(info.get("xref", 0) or 0)
        if xref <= 0:
            continue
        r = fitz.Rect(info["bbox"]) * page.derotation_matrix if page.rotation else fitz.Rect(info["bbox"])
        out.append(PageImage(page.number, xref, r, int(info.get("width", 0)), int(info.get("height", 0))))
    return out


def image_at(page: fitz.Page, point) -> Optional[PageImage]:
    """Ảnh nhỏ nhất chứa điểm `point` (toạ độ trang chưa xoay)."""
    pt = fitz.Point(point)
    hits = [im for im in page_images(page) if im.rect.contains(pt)]
    if not hits:
        return None
    return min(hits, key=lambda im: abs(im.rect.width * im.rect.height))


def replace_image(doc: fitz.Document, page_index: int, xref: int, image_bytes: bytes) -> None:
    """Thay ảnh `xref` trên trang bằng `image_bytes` (giữ vị trí & khung; ảnh dùng chung ở trang khác cũng đổi)."""
    if not image_bytes:
        raise ContentEditError("Chưa có dữ liệu ảnh mới.")
    page = doc[page_index]
    try:
        page.replace_image(xref, stream=image_bytes)
    except Exception as exc:
        raise ContentEditError(f"Không thay được ảnh: {exc}") from exc


def delete_image(doc: fitz.Document, page_index: int, xref: int) -> None:
    """Xoá ảnh `xref` khỏi trang (MuPDF thay bằng ảnh trong suốt 1×1 — mọi nơi dùng ảnh đó đều biến mất).

    Sau `replace_image` của PyMuPDF, tài nguyên trang có hai xref cùng nội dung (bản gốc được chép đè + bản mới
    bỏ lại) và `get_image_info` có thể báo nhầm bản bỏ lại → xoá mọi ảnh của trang trùng dữ liệu với `xref`.
    """
    page = doc[page_index]
    try:
        raw = doc.xref_stream_raw(xref)
        targets = {xref}
        if raw:
            for item in page.get_images(full=True):
                other = int(item[0])
                if other != xref and doc.xref_stream_raw(other) == raw:
                    targets.add(other)
        for x in sorted(targets):
            page.delete_image(x)
    except Exception as exc:
        raise ContentEditError(f"Không xoá được ảnh: {exc}") from exc


# ─── Lớp đầu/chân trang, dấu nước, nền, Bates ─────────────────────────────


def remove_stamp_layer(doc: fitz.Document, kind: str, pages_spec: str = "") -> int:
    """Gỡ đầu/chân trang (`header_footer`), dấu nước (`watermark`), nền (`background`) hoặc số Bates (`bates`)
    do ứng dụng đóng → số trang đã gỡ."""
    if kind not in stamp_layers.LAYER_NAMES:
        raise ContentEditError(f"Loại nội dung không hợp lệ: «{kind}» ({', '.join(stamp_layers.LAYER_NAMES)}).")
    pages = parse_page_selection(pages_spec, doc.page_count) if (pages_spec or "").strip() else None
    return stamp_layers.remove_layer_content(doc, kind, pages)


def remove_stamp_layer_pdf(src: PathLike, kind: str, output: Optional[PathLike] = None, pages_spec: str = "",
                           password: Optional[str] = None, allow_signed: bool = False) -> ToolResult:
    return _run_on_file(f"remove_{kind}", src, output, f"_go_{kind}", password, allow_signed,
                        lambda d: remove_stamp_layer(d, kind, pages_spec))


def bates_files(
    paths: Sequence[PathLike],
    out_dir: Optional[PathLike] = None,
    *,
    start: int = 1,
    password: Optional[str] = None,
    allow_signed: bool = False,
    **bates_options,
) -> List[ToolResult]:
    """Đánh số Bates **liên tục** qua nhiều tệp theo thứ tự (tệp 2 nối tiếp số cuối của tệp 1…).

    `out_dir` trống → lưu cạnh tệp gốc với hậu tố `_bates`; `bates_options` = tham số của
    `page_edit.apply_bates_in_doc` (prefix, suffix, digits, position, font_size, color, margin_mm)."""
    from qtpdfpro.core import page_edit  # tránh nhập vòng

    if not paths:
        raise ContentEditError("Chưa chọn tệp nào để đánh số Bates.")
    results: List[ToolResult] = []
    num = int(start)
    for path in paths:
        src = Path(path).resolve()
        output = Path(out_dir).resolve() / f"{src.stem}_bates.pdf" if out_dir else None
        counter = {"n": 0}

        def apply(doc: fitz.Document, first: int = num) -> int:
            n = page_edit.apply_bates_in_doc(doc, start=first, **bates_options)
            counter["n"] = n
            return n

        results.append(_run_on_file("bates", src, output, "_bates", password, allow_signed, apply))
        num += counter["n"]
    return results


def run_on_pdf(tool: str, src: PathLike, output: Optional[PathLike], suffix: str, apply,
               password: Optional[str] = None, allow_signed: bool = False) -> ToolResult:
    """Chạy `apply(doc)` trên tệp rồi ghi ra `output` (mặc định `<tên><suffix>.pdf`) — dùng cho CLI."""
    try:
        return _run_on_file(tool, src, output, suffix, password, allow_signed, apply)
    except (ContentEditError, PageOpsError) as exc:
        raise PdfToolError(str(exc)) from exc
