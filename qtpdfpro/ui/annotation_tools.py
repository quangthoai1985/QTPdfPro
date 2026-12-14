"""Chế độ «Chỉnh sửa PDF» trên khung đọc: thanh công cụ chú thích, bộ xử lý chuột và ngăn danh sách chú thích.

- `AnnotationController` — nhận thao tác chuột từ `PDFScrollViewer` (toạ độ trang chưa xoay), vẽ xem trước,
  gọi `EditSession` (core) để thêm / chọn / di chuyển / xoá chú thích, có Hoàn tác – Làm lại.
- `EditToolbar` — hàng kiểu dáng mảnh theo công cụ đang chọn (màu, nét, độ đậm, phông, mẫu dấu, chữ ký); nút chọn
  công cụ nằm ở tầng 2 (`ui/function_bar.py`).
- `AnnotationListPanel` — ngăn «Chú thích» bên phải: liệt kê, đi tới, sửa nội dung, xoá.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from PySide6.QtCore import QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QShortcut,
)
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLayout,
    QLayoutItem,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from qtpdfpro.core import annotations as an
from qtpdfpro.core import content_edit as ce
from qtpdfpro.core import fill_sign as fs
from qtpdfpro.core import page_edit as pe
from qtpdfpro.core.edit_session import EditSession
from qtpdfpro.core.reader import PDFDocumentReader
from qtpdfpro.ui import icons

MARKUP_TOOLS = ("highlight", "underline", "strikeout", "squiggly")
INK_TOOLS = ("pen", "marker")
SHAPE_TOOLS = ("rect", "ellipse", "line", "arrow")
# Điền & Ký (core/fill_sign.py)
FILL_TEXT_TOOLS = ("fill_text", "fill_date")
FILL_MARK_TOOLS = {"fill_check": "check", "fill_cross": "cross", "fill_dot": "dot", "fill_line": "line"}
FILL_SIGN_TOOLS = ("fill_sign", "fill_initials")
FILL_TOOLS = FILL_TEXT_TOOLS + tuple(FILL_MARK_TOOLS) + FILL_SIGN_TOOLS
CREATE_TOOLS = MARKUP_TOOLS + INK_TOOLS + SHAPE_TOOLS + ("text", "image", "redact", "note", "stamp") + FILL_TOOLS
TEXT_COLOR_TOOLS = ("text",) + FILL_TEXT_TOOLS  # màu chọn trên thanh = màu chữ
STYLELESS_TOOLS = ("pan", "eraser", "crop", "link", "edit_content")  # không có hàng kiểu dáng ("select" hiện nút khi chọn ảnh)


@dataclass(frozen=True)
class ToolDef:
    key: str
    label: str
    tip: str
    shortcut: str
    hint: str
    group: str = "edit"  # "edit" (Chỉnh sửa) | "fill" (Điền & Ký) | "both"


TOOL_DEFS: List[ToolDef] = [
    ToolDef("pan", "✋", "Cuộn trang", "Esc", "Kéo để cuộn trang. Chọn một công cụ để tô màu, đánh dấu, vẽ hoặc chèn chữ.",
            "both"),
    ToolDef("select", "↖", "Chọn / di chuyển chú thích", "V",
            "Nhấp chọn chú thích · kéo để di chuyển · Delete để xoá · nhấp đúp để sửa nội dung.", "both"),
    ToolDef("highlight", "🖍", "Tô sáng chữ", "H",
            "Kéo chuột qua chữ để tô sáng · giữ Alt để chọn theo vùng · trang ảnh quét: kéo một vùng."),
    ToolDef("underline", "U", "Gạch chân chữ", "U", "Kéo chuột qua chữ cần gạch chân · giữ Alt để chọn theo vùng."),
    ToolDef("strikeout", "S", "Gạch ngang chữ", "K", "Kéo chuột qua chữ cần gạch ngang (đánh dấu xoá)."),
    ToolDef("squiggly", "〰", "Gạch sóng chữ", "G", "Kéo chuột qua chữ cần gạch sóng (lưu ý / cần sửa)."),
    ToolDef("pen", "✏️", "Bút vẽ tay", "P", "Giữ chuột trái và vẽ tự do lên trang."),
    ToolDef("marker", "🖌️", "Bút dạ quang", "M", "Vẽ đè lên chữ — nét to, trong suốt, không che chữ."),
    ToolDef("rect", "▭", "Khung chữ nhật", "R", "Kéo để vẽ khung · giữ Shift để vẽ hình vuông."),
    ToolDef("ellipse", "◯", "Hình elip", "O", "Kéo để vẽ elip · giữ Shift để vẽ hình tròn."),
    ToolDef("line", "╱", "Đường thẳng", "L", "Kéo từ điểm đầu tới điểm cuối · giữ Shift để bắt góc 45°."),
    ToolDef("arrow", "➜", "Mũi tên", "A", "Kéo từ gốc tới đầu mũi tên · giữ Shift để bắt góc 45°."),
    ToolDef("text", "T", "Hộp chữ", "T", "Nhấp (hoặc kéo để đặt độ rộng) rồi nhập nội dung hộp chữ."),
    ToolDef("image", "🖼", "Chèn ảnh", "I",
            "Chọn ảnh rồi nhấp hoặc kéo khung để đặt lên trang (kéo di chuyển, xoay/lật khi đang chọn)."),
    ToolDef("edit_content", "✎", "Sửa chữ & ảnh có sẵn", "E",
            "Nhấp vào dòng chữ của trang để sửa nội dung · nhấp vào ảnh để thay hoặc xoá ảnh."),
    ToolDef("crop", "✂", "Cắt trang", "C", "Kéo chọn vùng cần giữ lại trên trang để cắt lề."),
    ToolDef("link", "🔗", "Thêm liên kết", "J",
            "Nhấp hoặc kéo khung để chèn liên kết URL hoặc nhảy tới trang đích."),
    ToolDef("redact", "▓", "Che thông tin", "B",
            "Kéo khung vùng thông tin nhạy cảm cần che rồi bấm «Áp dụng che vĩnh viễn»."),
    ToolDef("note", "💬", "Ghi chú dán", "N", "Nhấp vào vị trí cần ghi chú rồi nhập nội dung."),
    ToolDef("stamp", "🔖", "Đóng dấu", "D", "Chọn mẫu dấu rồi nhấp vào trang để đóng dấu."),
    ToolDef("fill_text", "Aa", "Gõ chữ", "T",
            "Nhấp vào chỗ cần điền (dòng chấm «……», gạch dưới, đường kẻ) rồi gõ — chữ tự nằm đúng dòng.", "fill"),
    ToolDef("fill_check", "✓", "Dấu tích", "C", "Nhấp vào ô cần đánh dấu — tự căn giữa ô vuông ☐ gần đó.", "fill"),
    ToolDef("fill_cross", "✕", "Dấu nhân", "K", "Nhấp vào ô cần đánh dấu ✕ — tự căn giữa ô vuông gần đó.", "fill"),
    ToolDef("fill_dot", "●", "Chấm tròn", "O", "Nhấp để đặt chấm tròn (chọn phương án trắc nghiệm).", "fill"),
    ToolDef("fill_line", "─", "Gạch ngang", "L", "Nhấp để gạch một ô / phương án không chọn.", "fill"),
    ToolDef("fill_date", "📅", "Ngày tháng", "D", "Nhấp vào chỗ ghi ngày — điền ngày hôm nay theo mẫu đã chọn.", "fill"),
    ToolDef("fill_sign", "✍", "Chữ ký", "S",
            "Nhấp để đặt chữ ký (kéo một khung để chọn cỡ). Chưa có chữ ký thì tạo mới: vẽ, gõ tên, ảnh.", "fill"),
    ToolDef("fill_initials", "✍ₙ", "Chữ ký nháy", "N", "Nhấp để đặt chữ ký nháy (ký tắt) — kéo khung để chọn cỡ.",
            "fill"),
    ToolDef("eraser", "⌫", "Tẩy chú thích", "X", "Nhấp hoặc kéo qua chú thích để xoá (Ctrl+Z để khôi phục).", "both"),
]
TOOL_BY_KEY = {t.key: t for t in TOOL_DEFS}

_DEFAULT_STYLES: Dict[str, an.AnnotStyle] = {
    "highlight": an.AnnotStyle(color="#FACC15"),
    "underline": an.AnnotStyle(color="#16A34A"),
    "strikeout": an.AnnotStyle(color="#DC2626"),
    "squiggly": an.AnnotStyle(color="#F97316"),
    "pen": an.AnnotStyle(color="#DC2626", width=2.0),
    "marker": an.AnnotStyle(color="#FACC15", width=12.0, opacity=0.4),
    "rect": an.AnnotStyle(color="#DC2626", width=2.0),
    "ellipse": an.AnnotStyle(color="#DC2626", width=2.0),
    "line": an.AnnotStyle(color="#DC2626", width=2.0),
    "arrow": an.AnnotStyle(color="#DC2626", width=2.0),
    "text": an.AnnotStyle(color="#111827", text_color="#111827", font_size=12.0),
    "image": an.AnnotStyle(color="#3B82F6", opacity=1.0),
    "redact": an.AnnotStyle(color="#111827", opacity=1.0),
    "note": an.AnnotStyle(color="#FACC15"),
    "stamp": an.AnnotStyle(color="#16A34A", font_size=18.0, opacity=0.9),
    **{k: an.AnnotStyle(color="#1E3A8A", text_color="#1E3A8A", font_family="serif", font_size=12.0)
       for k in FILL_TEXT_TOOLS},
    **{k: an.AnnotStyle(color="#111827", font_size=12.0) for k in FILL_MARK_TOOLS},
    **{k: an.AnnotStyle(color="#1E3A8A") for k in FILL_SIGN_TOOLS},
}

_CURSORS = {
    "pan": Qt.CursorShape.OpenHandCursor,
    "select": Qt.CursorShape.ArrowCursor,
    "eraser": Qt.CursorShape.PointingHandCursor,
    "edit_content": Qt.CursorShape.PointingHandCursor,
    **{k: Qt.CursorShape.IBeamCursor for k in MARKUP_TOOLS},
}


@dataclass
class _Drag:
    page: int
    start: fitz.Point
    current: fitz.Point
    points: List[Tuple[float, float]] = field(default_factory=list)
    rects: List[fitz.Rect] = field(default_factory=list)
    xref: Optional[int] = None  # chú thích đang kéo di chuyển / đổi cỡ (công cụ Chọn)
    area: bool = False
    handle: str = ""  # "nw" | "n" | "ne" | "e" | "se" | "s" | "sw" | "w"
    orig_rect: Optional[fitz.Rect] = None
    preview_rect: Optional[fitz.Rect] = None
    keep_aspect: bool = False


_HANDLE_CURSORS: Dict[str, Qt.CursorShape] = {
    "nw": Qt.CursorShape.SizeFDiagCursor,
    "se": Qt.CursorShape.SizeFDiagCursor,
    "ne": Qt.CursorShape.SizeBDiagCursor,
    "sw": Qt.CursorShape.SizeBDiagCursor,
    "n": Qt.CursorShape.SizeVerCursor,
    "s": Qt.CursorShape.SizeVerCursor,
    "w": Qt.CursorShape.SizeHorCursor,
    "e": Qt.CursorShape.SizeHorCursor,
}
_ASPECT_LOCKED_KINDS = ("image", "pdfpage", "signature", "stamp", "fillmark")


def _qcolor(hex_color: str, alpha: Optional[int] = None) -> QColor:
    c = QColor(hex_color or "#000000")
    if alpha is not None:
        c.setAlpha(alpha)
    return c


def _snap_45(p0: fitz.Point, p1: fitz.Point) -> fitz.Point:
    dx, dy = p1.x - p0.x, p1.y - p0.y
    length = math.hypot(dx, dy)
    angle = round(math.atan2(dy, dx) / (math.pi / 4)) * (math.pi / 4)
    return fitz.Point(p0.x + length * math.cos(angle), p0.y + length * math.sin(angle))


def _square(p0: fitz.Point, p1: fitz.Point) -> fitz.Point:
    side = max(abs(p1.x - p0.x), abs(p1.y - p0.y))
    return fitz.Point(p0.x + math.copysign(side, p1.x - p0.x or 1), p0.y + math.copysign(side, p1.y - p0.y or 1))


class AnnotationController(QObject):
    """Bộ xử lý chuột của chế độ chỉnh sửa (gắn vào `PDFScrollViewer.set_interaction`)."""

    documentChanged = Signal(int)  # trang vừa thay đổi chú thích
    toolChanged = Signal(str)
    styleChanged = Signal()
    selectionChanged = Signal()
    message = Signal(str)
    signatureNeeded = Signal(bool)  # Điền & Ký: chưa có chữ ký (True = chữ ký nháy) → mở hộp thoại tạo chữ ký
    docStructureChanged = Signal()  # cắt / xoay / lật / chèn / xoá trang hoặc che vĩnh viễn

    def __init__(self, reader: PDFDocumentReader, author: Optional[str] = None, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.reader = reader
        self.author = author or None
        self._tool = "highlight"
        self._styles: Dict[str, an.AnnotStyle] = {k: v.copy() for k, v in _DEFAULT_STYLES.items()}
        self.stamp_label = an.STAMP_PRESETS[0][0]
        self.stamp_with_date = False
        self._drag: Optional[_Drag] = None
        self._selected: Optional[Tuple[int, int]] = None
        self._hover: Optional[Tuple[int, int]] = None
        self._erased: set[Tuple[int, int]] = set()
        # Chèn ảnh
        self.pending_image_bytes: Optional[bytes] = None
        self.pending_image_name: str = ""
        self.pending_image_rotation: int = 0
        self.pending_image_flip_h: bool = False
        self.pending_image_flip_v: bool = False
        # Điền & Ký
        self.fill_snap = True  # chữ tự bắt dòng chấm, dấu tự vào ô vuông
        self.date_format = "dmy"
        self.signature_ids: Dict[bool, Optional[str]] = {False: None, True: None}
        self._library: Optional[fs.SignatureLibrary] = None
        self._fill_hover: Optional[Tuple[int, fitz.Rect, str]] = None  # (trang, khung xem trước, kiểu)
        self._pending_sign: Optional[Tuple[int, fitz.Point, Optional[fitz.Rect], bool]] = None
        # Sửa chữ & ảnh có sẵn: khung dòng chữ / ảnh dưới con trỏ (trang, khung, "text" | "image")
        self._content_hover: Optional[Tuple[int, fitz.Rect, str]] = None

    # ─── Trạng thái công cụ & kiểu dáng ───────────────────────────────────

    @property
    def session(self) -> EditSession:
        return self.reader.edit_session(self.author)

    @property
    def tool(self) -> str:
        return self._tool

    @property
    def selected(self) -> Optional[Tuple[int, int]]:
        return self._selected

    def set_tool(self, key: str) -> None:
        if key not in TOOL_BY_KEY:
            return
        self._tool = key
        self._drag = None
        self._hover = None
        self._fill_hover = None
        self._content_hover = None
        if key not in ("select",):
            self._set_selected(None)
        self.toolChanged.emit(key)

    def style(self, tool: Optional[str] = None) -> an.AnnotStyle:
        return self._styles.get(tool or self._tool, an.AnnotStyle())

    def update_style(self, **changes) -> None:
        if self._tool not in self._styles:
            return
        style = self._styles[self._tool]
        for key, value in changes.items():
            setattr(style, key, value)
        if self._tool in TEXT_COLOR_TOOLS and "color" in changes:
            style.text_color = changes["color"]
        self.styleChanged.emit()

    def set_stamp_preset(self, label: str, color: Optional[str] = None) -> None:
        self.stamp_label = an._nfc(label).strip().upper() or self.stamp_label
        if color:
            self._styles["stamp"].color = color
        self.styleChanged.emit()

    # ─── Điền & Ký: thư viện chữ ký ──────────────────────────────────────

    @property
    def library(self) -> fs.SignatureLibrary:
        if self._library is None:
            self._library = fs.SignatureLibrary()
        return self._library

    def set_library(self, library: fs.SignatureLibrary) -> None:
        self._library = library

    def current_signature(self, initials: bool) -> Optional[fs.Signature]:
        """Chữ ký đang chọn (hoặc chữ ký mới nhất cùng loại trong thư viện)."""
        sig_id = self.signature_ids.get(initials)
        sig = self.library.get(sig_id) if sig_id else None
        if sig is None:
            saved = self.library.list(initials=initials)
            sig = saved[-1] if saved else None
            self.signature_ids[initials] = sig.id if sig else None
        return sig

    def set_signature(self, initials: bool, sig_id: Optional[str]) -> None:
        self.signature_ids[initials] = sig_id
        self.styleChanged.emit()

    def place_pending_signature(self) -> bool:
        """Đặt chữ ký vào chỗ người dùng đã nhấp trước khi tạo chữ ký (sau khi hộp thoại tạo chữ ký đóng)."""
        pending, self._pending_sign = self._pending_sign, None
        if pending is None:
            return False
        page_index, point, rect, initials = pending
        sig = self.current_signature(initials)
        if sig is None:
            return False
        try:
            self.session.add_signature(page_index, sig, center=point, rect=rect)
        except (an.AnnotationError, pe.PageEditError) as exc:
            self.message.emit(str(exc))
            return False
        self._done(page_index, "Đã ký nháy." if initials else "Đã ký.")
        return True

    def cursor(self) -> Qt.CursorShape:
        return _CURSORS.get(self._tool, Qt.CursorShape.CrossCursor)

    # ─── Chèn ảnh & Che thông tin ─────────────────────────────────────────

    def set_pending_image(self, image_bytes: bytes, name: str = "") -> None:
        """Gán dữ liệu ảnh chờ đặt lên trang khi nhấp/kéo với công cụ Chèn ảnh."""
        self.pending_image_bytes = bytes(image_bytes)
        self.pending_image_name = name
        self.pending_image_rotation = 0
        self.pending_image_flip_h = False
        self.pending_image_flip_v = False
        self.styleChanged.emit()

    def choose_image(self, parent: Optional[QWidget] = None) -> bool:
        """Mở hộp thoại chọn ảnh từ máy để chèn vào trang."""
        path, _ = QFileDialog.getOpenFileName(
            parent,
            "Chọn hình ảnh để chèn",
            "",
            "Hình ảnh (*.png *.jpg *.jpeg *.webp *.bmp *.gif);;Tất cả (*.*)",
        )
        if not path:
            return False
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            self.message.emit(f"Không đọc được tệp ảnh: {exc}")
            return False
        self.set_pending_image(data, Path(path).name)
        self.message.emit(f"Đã chọn ảnh «{Path(path).name}» — nhấp hoặc kéo khung lên trang để đặt.")
        return True

    def is_image_selected(self) -> bool:
        if self._selected is None:
            return False
        info = self.session.info(*self._selected)
        return info is not None and info.app_kind in ("image", "pdfpage")

    def is_pdf_page_selected(self) -> bool:
        if self._selected is None:
            return False
        info = self.session.info(*self._selected)
        return info is not None and info.app_kind == "pdfpage"

    def transform_selected_image(
        self,
        *,
        rotate_delta: int = 0,
        flip_h: bool = False,
        flip_v: bool = False,
    ) -> bool:
        """Xoay 90° hoặc lật ngang/dọc hình ảnh hoặc trang PDF nhúng đang chọn (hoặc ảnh sắp chèn)."""
        if self._selected is not None and self.is_image_selected():
            page_index, xref = self._selected
            is_pdf = self.is_pdf_page_selected()
            if self.session.transform_image_annot(
                page_index,
                xref,
                rotate_delta=rotate_delta,
                toggle_flip_h=flip_h,
                toggle_flip_v=flip_v,
            ):
                self._done(page_index, "Đã biến đổi trang PDF nhúng." if is_pdf else "Đã biến đổi hình ảnh.")
                return True
        if self._tool == "image":
            if rotate_delta:
                self.pending_image_rotation = (self.pending_image_rotation + rotate_delta) % 360
            if flip_h:
                self.pending_image_flip_h = not self.pending_image_flip_h
            if flip_v:
                self.pending_image_flip_v = not self.pending_image_flip_v
            self.styleChanged.emit()
            self.message.emit("Đã cập nhật hướng xoay/lật cho ảnh sắp chèn.")
            return True
        self.message.emit("Hãy chọn một hình ảnh trên trang để xoay hoặc lật.")
        return False

    def search_and_mark_redactions(self, needle: str, page_index: int = 0) -> int:
        """Tìm từ khoá trên toàn tài liệu và đánh dấu vùng che tương ứng (Hoàn tác được)."""
        q = an._nfc(needle).strip()
        if not q:
            self.message.emit("Hãy nhập từ khoá cần che.")
            return 0
        hits = 0
        q_nbsp = q.replace(" ", "\u00a0")
        for pg in self.reader.doc:
            rects = list(pg.search_for(q))
            if not rects and q_nbsp != q:
                rects = list(pg.search_for(q_nbsp))
            hits += len(rects)
        if hits == 0:
            self.message.emit(f"Không tìm thấy «{q}» trong tài liệu để đánh dấu che.")
            return 0
        self.session.run_doc_operation(
            "Đánh dấu che từ khoá",
            page_index,
            lambda d: pe.mark_redactions_for_text(d, q),
        )
        self.reader.invalidate_all()
        self.docStructureChanged.emit()
        self._done(page_index, f"Đã đánh dấu che {hits} vị trí cho «{q}».")
        return hits

    def apply_redactions(self, page_index: int = 0) -> int:
        """Áp dụng xoá vĩnh viễn mọi vùng đã đánh dấu Redact trong tài liệu."""
        has_any = any(
            a.type[1] == "Redact"
            for pg in self.reader.doc
            for a in (pg.annots() or ())
        )
        if not has_any:
            self.message.emit("Chưa có vùng che thông tin nào trên tài liệu.")
            return 0
        applied_pages: List[int] = [0]

        def _mutate(d: fitz.Document) -> None:
            applied_pages[0] = pe.apply_document_redactions(d)

        self.session.run_doc_operation("Áp dụng che vĩnh viễn", page_index, _mutate)
        self.reader.invalidate_all()
        self._set_selected(None)
        self.docStructureChanged.emit()
        n = applied_pages[0]
        self._done(page_index, f"Đã che vĩnh viễn thông tin trên {n} trang.")
        return n

    @staticmethod
    def _is_structure_label(label: str) -> bool:
        low = label.lower()
        return any(
            kw in low
            for kw in (
                "trang", "cắt lề", "khổ", "xoay", "lật", "nhân bản", "che", "bates",
                "nền", "dấu nước", "làm sạch", "liên kết", "đính kèm",
            )
        )

    # ─── Hoàn tác / chọn / xoá / sửa ──────────────────────────────────────

    def _set_selected(self, value: Optional[Tuple[int, int]]) -> None:
        if value != self._selected:
            self._selected = value
            self.selectionChanged.emit()

    def undo(self) -> bool:
        old_count = self.reader.page_count
        res = self.session.undo()
        if res is None:
            self.message.emit("Không còn thao tác để hoàn tác.")
            return False
        self._set_selected(None)
        if self.reader.page_count != old_count or self._is_structure_label(res[0]):
            self.reader.invalidate_all()
            self.docStructureChanged.emit()
        self.documentChanged.emit(res[1])
        self.message.emit(f"Đã hoàn tác: {res[0]}")
        return True

    def redo(self) -> bool:
        old_count = self.reader.page_count
        res = self.session.redo()
        if res is None:
            self.message.emit("Không còn thao tác để làm lại.")
            return False
        self._set_selected(None)
        if self.reader.page_count != old_count or self._is_structure_label(res[0]):
            self.reader.invalidate_all()
            self.docStructureChanged.emit()
        self.documentChanged.emit(res[1])
        self.message.emit(f"Đã làm lại: {res[0]}")
        return True

    def select(self, page_index: int, xref: int) -> None:
        self._set_selected((page_index, xref))

    def delete_annotation(self, page_index: int, xref: int) -> bool:
        if self.session.delete(page_index, xref):
            if self._selected == (page_index, xref):
                self._set_selected(None)
            self.documentChanged.emit(page_index)
            self.message.emit("Đã xoá chú thích — Ctrl+Z để khôi phục.")
            return True
        return False

    def edit_annotation(self, page_index: int, xref: int, parent: QWidget | None = None) -> bool:
        info = self.session.info(page_index, xref)
        if info is None:
            return False
        if info.app_kind in ("fillmark", "signature", "image", "pdfpage"):
            extra = " (hoặc kéo 8 tay nắm để phóng to/thu nhỏ, bấm Xoay/Lật ở trên)" if info.app_kind in ("image", "pdfpage") else ""
            self.message.emit(f"{info.label}: kéo bằng công cụ Chọn để di chuyển{extra}, Delete để xoá.")
            return False
        title = {"textbox": "Sửa hộp chữ", "filltext": "Sửa chữ điền"}.get(info.app_kind, f"Nội dung — {info.label}")
        own_text = info.app_kind in ("textbox", "filltext")
        current = an.qt_data(self.reader.doc, xref).get("text", info.content) if own_text else info.content
        if info.app_kind == "filltext":
            text, ok = QInputDialog.getText(parent, title, "Nội dung:", text=current)
        else:
            text, ok = QInputDialog.getMultiLineText(parent, title, "Nội dung:", current)
        if not ok or text == current:
            return False
        if own_text and not text.strip():
            return self.delete_annotation(page_index, xref)
        try:
            self.session.set_content(page_index, xref, text)
        except (an.AnnotationError, pe.PageEditError) as exc:
            self.message.emit(str(exc))
            return False
        self.documentChanged.emit(page_index)
        return True

    # ─── Giao diện CanvasInteraction ─────────────────────────────────────

    def press(self, viewer, page_index: int, pt: fitz.Point, event: QMouseEvent) -> None:
        tool = self._tool
        self._drag = _Drag(page_index, pt, pt, area=bool(event.modifiers() & Qt.KeyboardModifier.AltModifier))
        if tool in INK_TOOLS:
            self._drag.points.append((pt.x, pt.y))
        elif tool == "select":
            handle = self._handle_at(viewer, page_index, pt) if self._selected is not None and self._selected[0] == page_index else ""
            if handle and self._selected is not None:
                xref = self._selected[1]
                info = self.session.info(page_index, xref)
                orig = self.session.annotation_rect(page_index, xref)
                if orig is not None and pe.is_resizable_annotation(info):
                    self._drag.xref = xref
                    self._drag.handle = handle
                    self._drag.orig_rect = orig
                    self._drag.preview_rect = orig
                    self._drag.keep_aspect = bool(info and info.app_kind in _ASPECT_LOCKED_KINDS)
                    return
            xref = self.session.annotation_at(page_index, pt)
            self._set_selected((page_index, xref) if xref else None)
            info = self.session.info(page_index, xref) if xref else None
            self._drag.xref = xref if info is not None and info.movable else None
        elif tool == "eraser":
            self._erased.clear()
            self._erase_at(page_index, pt)

    def move(self, viewer, page_index: Optional[int], pt: Optional[fitz.Point], event: QMouseEvent,
             dragging: bool) -> None:
        if not dragging or self._drag is None:
            self._update_hover(viewer, page_index, pt)
            return
        d = self._drag
        shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
        tool = self._tool
        if tool == "select" and d.xref is not None and d.handle and d.orig_rect is not None and pt is not None:
            d.current = pt
            d.preview_rect = self._compute_resized_unrot_rect(
                d.page, d.orig_rect, d.handle, pt, shift_pressed=shift, keep_aspect_default=d.keep_aspect
            )
            return
        if tool in ("rect", "ellipse") and shift:
            pt = _square(d.start, pt)
        elif tool in ("line", "arrow") and shift:
            pt = _snap_45(d.start, pt)
        d.current = pt
        if tool in INK_TOOLS:
            last = d.points[-1]
            if math.hypot(pt.x - last[0], pt.y - last[1]) >= 0.6:
                d.points.append((pt.x, pt.y))
        elif tool in MARKUP_TOOLS:
            d.area = d.area or bool(event.modifiers() & Qt.KeyboardModifier.AltModifier)
            d.rects = self.session.select_text(d.page, d.start, pt, area=d.area)
        elif tool == "eraser":
            self._erase_at(d.page, pt)

    def release(self, viewer, page_index: int, pt: fitz.Point, event: QMouseEvent) -> None:
        d, self._drag = self._drag, None
        if d is None:
            return
        tool = self._tool
        end = d.current if tool in SHAPE_TOOLS else pt
        moved = math.hypot(end.x - d.start.x, end.y - d.start.y)
        style = self.style().copy()
        session = self.session
        try:
            if tool in MARKUP_TOOLS:
                rects = d.rects or session.select_text(page_index, d.start, end, area=d.area)
                if moved < 1.5:
                    rects = [r for r in session.select_text(page_index, end, end) if r.contains(end)]
                if not rects and tool == "highlight" and moved >= 4 and (d.area or not session.page_has_text(page_index)):
                    rects = [fitz.Rect(d.start, end).normalize()]  # tô sáng vùng (trang ảnh quét)
                if not rects:
                    self.message.emit(TOOL_BY_KEY[tool].hint)
                    return
                session.add_markup(page_index, tool, rects, style)
                verb = {"highlight": "tô sáng", "underline": "gạch chân", "strikeout": "gạch ngang",
                        "squiggly": "gạch sóng"}[tool]
                self._done(page_index, f"Đã {verb} {len(rects)} dòng chữ.")
            elif tool in INK_TOOLS:
                if len(d.points) >= 1:
                    session.add_ink(page_index, [d.points], style, marker=tool == "marker")
                    self._done(page_index, "Đã thêm nét vẽ.")
            elif tool in SHAPE_TOOLS:
                if moved < 3:
                    self.message.emit(TOOL_BY_KEY[tool].hint)
                    return
                session.add_shape(page_index, tool, d.start, end, style)
                self._done(page_index, f"Đã vẽ {TOOL_BY_KEY[tool].tip.lower()}.")
            elif tool == "text":
                self._create_text_box(viewer, page_index, d.start, end, moved, style)
            elif tool == "image":
                if self.pending_image_bytes is None and not self.choose_image(viewer):
                    return
                rect = fitz.Rect(d.start, end).normalize()
                xref = session.add_image(
                    page_index,
                    rect,
                    self.pending_image_bytes or b"",
                    rotation=self.pending_image_rotation,
                    flip_h=self.pending_image_flip_h,
                    flip_v=self.pending_image_flip_v,
                    opacity=style.opacity,
                )
                self._set_selected((page_index, xref))
                self._done(page_index, "Đã chèn hình ảnh.")
            elif tool == "edit_content":
                if moved < 4:
                    self.edit_content_at(viewer, page_index, end)
            elif tool == "crop":
                rect = fitz.Rect(d.start, end).normalize()
                if moved < 8 or rect.width < 12 or rect.height < 12:
                    self.message.emit("Kéo chọn khung vùng trang cần giữ lại (tối thiểu 12 × 12 pt).")
                    return
                self.reader.crop_page_in_doc(page_index, rect, view_coords=True)
                self.docStructureChanged.emit()
                self._done(page_index, "Đã cắt trang theo vùng chọn.")
            elif tool == "link":
                from qtpdfpro.ui.page_edit_dialogs import LinkInsertDialog

                rect = fitz.Rect(d.start, end).normalize()
                dlg = LinkInsertDialog(
                    self.reader.page_count, current_page_1based=page_index + 1, parent=viewer
                )
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    vals = dlg.values()
                    session.add_link(page_index, rect, **vals)
                    self._done(page_index, "Đã thêm liên kết.")
            elif tool == "redact":
                rect = fitz.Rect(d.start, end).normalize()
                session.add_redaction(page_index, rect)
                self._done(page_index, "Đã đánh dấu vùng che — bấm «Áp dụng che vĩnh viễn» để xoá hẳn.")
            elif tool == "note":
                text, ok = QInputDialog.getMultiLineText(viewer, "Ghi chú dán", "Nội dung ghi chú:", "")
                if ok and text.strip():
                    session.add_note(page_index, end, text, style)
                    self._done(page_index, "Đã thêm ghi chú.")
            elif tool == "stamp":
                date_text = an.stamp_date_text() if self.stamp_with_date else None
                session.add_stamp(page_index, end, self.stamp_label, style, date_text)
                self._done(page_index, f"Đã đóng dấu «{self.stamp_label}».")
            elif tool in FILL_TEXT_TOOLS:
                if tool == "fill_date":
                    text = fs.format_date(self.date_format)
                else:
                    text, ok = QInputDialog.getText(viewer, "Gõ chữ", "Nội dung cần điền:")
                    if not ok or not text.strip():
                        return
                kind = "date" if tool == "fill_date" else "text"
                session.add_fill_text(page_index, d.start, text, style, self.fill_snap, kind=kind)
                self._fill_hover = None
                self._done(page_index, f"Đã điền «{fs._one_line(text)}».")
            elif tool in FILL_MARK_TOOLS:
                session.add_fill_mark(page_index, end, FILL_MARK_TOOLS[tool], style, self.fill_snap)
                self._done(page_index, f"Đã đánh {fs.MARKS[FILL_MARK_TOOLS[tool]][1].lower()}.")
            elif tool in FILL_SIGN_TOOLS:
                initials = tool == "fill_initials"
                rect = fitz.Rect(d.start, end).normalize() if moved >= 12 else None
                sig = self.current_signature(initials)
                if sig is None:
                    self._pending_sign = (page_index, fitz.Point(end), rect, initials)
                    self.signatureNeeded.emit(initials)
                    return
                session.add_signature(page_index, sig, center=end, rect=rect)
                self._done(page_index, "Đã ký nháy." if initials else "Đã ký.")
            elif tool == "select" and d.xref is not None and d.handle and d.orig_rect is not None:
                if moved >= 1.0:
                    shift = bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier)
                    new_rect = d.preview_rect or self._compute_resized_unrot_rect(
                        page_index, d.orig_rect, d.handle, end, shift_pressed=shift, keep_aspect_default=d.keep_aspect
                    )
                    if session.resize(page_index, d.xref, new_rect, sig_library=self.library):
                        self._done(page_index, "Đã đổi kích thước đối tượng.")
            elif tool == "select" and d.xref is not None and moved >= 0.5:
                if session.move(page_index, d.xref, end.x - d.start.x, end.y - d.start.y):
                    self._done(page_index, "Đã di chuyển chú thích.")
        except (an.AnnotationError, pe.PageEditError) as exc:
            self.message.emit(str(exc))
        except Exception as exc:  # lỗi bất ngờ từ PyMuPDF — báo, không làm hỏng giao diện
            self.message.emit(f"Không thêm được chú thích: {exc}")

    def double_click(self, viewer, page_index: int, pt: fitz.Point, event: QMouseEvent) -> None:
        if self._tool not in ("select", "pan"):
            return
        xref = self.session.annotation_at(page_index, pt)
        if xref:
            self._set_selected((page_index, xref))
            self.edit_annotation(page_index, xref, viewer)

    def key_press(self, viewer, event: QKeyEvent) -> bool:
        key = event.key()
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self._selected is not None:
            return self.delete_annotation(*self._selected) or True
        if key == Qt.Key.Key_Escape:
            if self._drag is not None:
                self._drag = None
                viewer.widget().update()
                return True
            if self._selected is not None:
                self._set_selected(None)
                viewer.widget().update()
                return True
        return False

    def paint(self, viewer, painter: QPainter, page_index: int) -> None:
        t = viewer.page_transform(page_index)
        scale = viewer.effective_scale
        if self._hover is not None and self._hover[0] == page_index and self._hover != self._selected:
            r = self.session.annotation_rect(*self._hover)
            if r is not None:
                color = "#DC2626" if self._tool == "eraser" else "#2563EB"
                painter.setPen(QPen(_qcolor(color, 200), 1.2, Qt.PenStyle.DashLine))
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(viewer.page_rect_to_widget(page_index, r, t).adjusted(-2, -2, 2, 2))
        if self._selected is not None and self._selected[0] == page_index:
            r = self.session.annotation_rect(*self._selected)
            if r is not None:
                d = self._drag
                resizing = d is not None and d.xref == self._selected[1] and bool(d.handle) and d.preview_rect is not None
                if resizing and d is not None and d.preview_rect is not None:
                    r = d.preview_rect
                elif d is not None and d.xref == self._selected[1] and not d.handle:
                    dx, dy = d.current.x - d.start.x, d.current.y - d.start.y
                    r = r + (dx, dy, dx, dy)
                wr = viewer.page_rect_to_widget(page_index, r, t).adjusted(-3, -3, 3, 3)
                painter.setPen(QPen(_qcolor("#2563EB"), 1.5, Qt.PenStyle.DashLine))
                painter.setBrush(QBrush(_qcolor("#2563EB", 22)))
                painter.drawRect(wr)
                info = self.session.info(*self._selected)
                if pe.is_resizable_annotation(info):
                    self._paint_resize_handles(painter, wr)
                if resizing:
                    self._paint_size_badge(painter, wr, r)
        ch = self._content_hover
        if ch is not None and ch[0] == page_index and self._tool == "edit_content":
            wr = viewer.page_rect_to_widget(page_index, ch[1], t).adjusted(-2, -2, 2, 2)
            color = "#7C3AED" if ch[2] == "image" else "#2563EB"
            painter.setPen(QPen(_qcolor(color, 230), 1.4, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(_qcolor(color, 24)))
            painter.drawRect(wr)
        fh = self._fill_hover
        if fh is not None and fh[0] == page_index and self._drag is None:
            wr = viewer.page_rect_to_widget(page_index, fh[1], t)
            painter.setPen(QPen(_qcolor("#2563EB", 220), 1.2, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(_qcolor("#2563EB", 26)))
            painter.drawRect(wr)
            if fh[2] == "text":  # vạch chân chữ: chữ sẽ nằm trên vạch này
                y = wr.bottom() - wr.height() * 0.22
                painter.setPen(QPen(_qcolor("#2563EB"), 1.6))
                painter.drawLine(QPointF(wr.left(), y), QPointF(wr.right(), y))
        d = self._drag
        if d is None or d.page != page_index:
            return
        style = self.style()
        tool = self._tool
        color = _qcolor(style.color)
        if tool in MARKUP_TOOLS:
            for r in d.rects:
                if tool == "highlight":
                    painter.fillRect(viewer.page_rect_to_widget(page_index, r, t), _qcolor(style.color, 110))
                    continue
                y = r.y1 - 0.5 if tool in ("underline", "squiggly") else (r.y0 + r.y1) / 2
                pen = QPen(color, max(1.2, scale), Qt.PenStyle.DotLine if tool == "squiggly" else Qt.PenStyle.SolidLine)
                painter.setPen(pen)
                painter.drawLine(t.map(QPointF(r.x0, y)), t.map(QPointF(r.x1, y)))
            if not d.rects and (d.area or tool == "highlight"):
                painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
                painter.setBrush(QBrush(_qcolor(style.color, 40)))
                painter.drawRect(viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t))
        elif tool in INK_TOOLS and len(d.points) >= 1:
            path = QPainterPath(t.map(QPointF(*d.points[0])))
            for x, y in d.points[1:]:
                path.lineTo(t.map(QPointF(x, y)))
            c = _qcolor(style.color, int(255 * style.opacity))
            painter.setPen(QPen(c, max(1.0, style.width * scale), Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)
        elif tool in SHAPE_TOOLS:
            pen = QPen(_qcolor(style.color, int(255 * style.opacity)), max(1.0, style.width * scale))
            painter.setPen(pen)
            painter.setBrush(QBrush(_qcolor(style.fill)) if style.fill and tool in ("rect", "ellipse")
                             else Qt.BrushStyle.NoBrush)
            if tool in ("rect", "ellipse"):
                wr = viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t)
                painter.drawRect(wr) if tool == "rect" else painter.drawEllipse(wr)
            else:
                a, b = t.map(QPointF(d.start.x, d.start.y)), t.map(QPointF(d.current.x, d.current.y))
                painter.drawLine(a, b)
                if tool == "arrow":
                    self._paint_arrow_head(painter, a, b, max(6.0, style.width * scale * 3.5), pen.color())
        elif tool == "text" or tool in FILL_SIGN_TOOLS or tool == "image":
            painter.setPen(QPen(_qcolor("#2563EB"), 1, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(_qcolor("#2563EB", 24)) if tool == "image" else Qt.BrushStyle.NoBrush)
            painter.drawRect(viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t))
        elif tool == "link":
            painter.setPen(QPen(_qcolor("#0284C7"), 1.4, Qt.PenStyle.DashLine))
            painter.setBrush(QBrush(_qcolor("#0284C7", 36)))
            painter.drawRect(viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t))
        elif tool == "redact":
            painter.setPen(QPen(_qcolor("#DC2626"), 1.5, Qt.PenStyle.SolidLine))
            painter.setBrush(QBrush(_qcolor("#111827", 95)))
            painter.drawRect(viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t))
        elif tool == "crop":
            sel = viewer.page_rect_to_widget(page_index, fitz.Rect(d.start, d.current).normalize(), t)
            pg_w, pg_h = self.reader.get_page_size(page_index)
            page_rect = viewer.page_rect_to_widget(page_index, fitz.Rect(0, 0, pg_w, pg_h), t)
            # Làm tối phần bên ngoài khung cắt trang
            outer = QPainterPath()
            outer.addRect(page_rect)
            inner = QPainterPath()
            inner.addRect(sel)
            painter.fillPath(outer.subtracted(inner), QBrush(_qcolor("#000000", 85)))
            painter.setPen(QPen(_qcolor("#2563EB"), 1.8, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(sel)

    # ─── Nội bộ ───────────────────────────────────────────────────────────

    @staticmethod
    def _paint_arrow_head(painter: QPainter, a: QPointF, b: QPointF, size: float, color: QColor) -> None:
        ang = math.atan2(b.y() - a.y(), b.x() - a.x())
        left = QPointF(b.x() - size * math.cos(ang - 0.45), b.y() - size * math.sin(ang - 0.45))
        right = QPointF(b.x() - size * math.cos(ang + 0.45), b.y() - size * math.sin(ang + 0.45))
        painter.setBrush(QBrush(color))
        painter.drawPolygon(QPolygonF([b, left, right]))

    # ─── Sửa chữ & ảnh có sẵn ─────────────────────────────────────────────

    def _content_target(self, page_index: int, pt: fitz.Point):
        """(trang, khung, kiểu, đối tượng) của dòng chữ / ảnh dưới điểm `pt` (trang chưa xoay), ưu tiên chữ."""
        page = self.session.doc[page_index]
        line = ce.text_line_at(page, pt)
        if line is not None:
            return page_index, line.bbox, "text", line
        img = ce.image_at(page, pt)
        if img is not None:
            return page_index, img.rect, "image", img
        return None

    def _run_content_op(self, page_index: int, label: str, fn) -> bool:
        try:
            self.session.run_doc_operation(label, page_index, fn)
        except (ce.ContentEditError, pe.PageEditError, ValueError) as exc:
            self.message.emit(str(exc))
            return False
        self._content_hover = None
        self.reader.invalidate_all()
        self.docStructureChanged.emit()
        self._done(page_index, f"Đã {label[0].lower()}{label[1:]}.")
        return True

    def edit_content_at(self, viewer, page_index: int, pt: fitz.Point) -> bool:
        """Nhấp bằng công cụ «Sửa chữ & ảnh»: dòng chữ → hộp thoại sửa; ảnh → menu Thay / Xoá ảnh."""
        from qtpdfpro.ui.content_edit_dialogs import EditTextLineDialog

        target = self._content_target(page_index, pt)
        if target is None:
            self.message.emit(TOOL_BY_KEY["edit_content"].hint)
            return False
        _, _rect, kind, obj = target
        if kind == "text":
            dlg = EditTextLineDialog(obj, viewer)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return False
            vals = dlg.values()
            new_text = vals.pop("new_text")
            return self._run_content_op(page_index, "Sửa dòng chữ",
                                        lambda d: ce.replace_text_line(d, obj, new_text, **vals))
        chosen = self._choose_image_action(viewer)
        if chosen == "replace":
            path, _ = QFileDialog.getOpenFileName(viewer, "Chọn ảnh thay thế", "",
                                                  "Hình ảnh (*.png *.jpg *.jpeg *.bmp *.webp *.tif *.tiff)")
            if not path:
                return False
            data = Path(path).read_bytes()
            return self._run_content_op(page_index, "Thay ảnh",
                                        lambda d: ce.replace_image(d, page_index, obj.xref, data))
        if chosen == "delete":
            return self._run_content_op(page_index, "Xoá ảnh",
                                        lambda d: ce.delete_image(d, page_index, obj.xref))
        return False

    def _choose_image_action(self, viewer) -> Optional[str]:
        """Menu ảnh tại con trỏ → "replace" / "delete" / None (test thay hàm này)."""
        menu = QMenu(viewer)
        act_replace = menu.addAction("Thay ảnh khác…")
        act_delete = menu.addAction("Xoá ảnh khỏi trang")
        chosen = menu.exec(QCursor.pos())
        return "replace" if chosen is act_replace else "delete" if chosen is act_delete else None

    def _done(self, page_index: int, text: str) -> None:
        self.documentChanged.emit(page_index)
        self.message.emit(text + " (Ctrl+Z để hoàn tác)")

    def _create_text_box(self, viewer, page_index: int, p0: fitz.Point, p1: fitz.Point, moved: float,
                         style: an.AnnotStyle) -> None:
        text, ok = QInputDialog.getMultiLineText(viewer, "Hộp chữ", "Nội dung hộp chữ:", "")
        if not ok or not text.strip():
            return
        if moved >= 12:
            rect = fitz.Rect(p0, p1).normalize()
        else:
            page = self.reader.doc[page_index]
            disp = fitz.Point(p0) * page.rotation_matrix
            rect = (fitz.Rect(disp.x, disp.y, disp.x + 220, disp.y + 10) * page.derotation_matrix).normalize()
        self.session.add_text_box(page_index, rect, text, style)
        self._done(page_index, "Đã thêm hộp chữ.")

    def _erase_at(self, page_index: int, pt: fitz.Point) -> None:
        xref = self.session.annotation_at(page_index, pt)
        if xref and (page_index, xref) not in self._erased:
            self._erased.add((page_index, xref))
            self.delete_annotation(page_index, xref)

    def _fill_preview(self, page_index: int, pt: fitz.Point) -> Optional[Tuple[int, fitz.Rect, str]]:
        """Khung xem trước (toạ độ trang chưa xoay) của công cụ Điền & Ký tại điểm chuột."""
        tool = self._tool
        page = self.reader.doc[page_index]
        style = self.style()
        derot = page.derotation_matrix
        if tool in FILL_TEXT_TOOLS:
            target = self.session.fill_target(page_index, pt, style, self.fill_snap)
            sample = fs.format_date(self.date_format) if tool == "fill_date" else "Nội dung điền"
            disp = fs.fill_text_rect(page, target, sample, style)
            return page_index, (disp * derot).normalize(), "text"
        if tool in FILL_MARK_TOOLS:
            box = None
            if self.fill_snap and tool != "fill_line":
                box = fs.snap_mark_box(page, pt, self.session.boxes(page_index))
            if box is None:
                c = fitz.Point(pt) * page.rotation_matrix
                s = style.font_size
                w = s * 1.6 if tool == "fill_line" else s
                box = fitz.Rect(c.x - w / 2, c.y - s / 2, c.x + w / 2, c.y + s / 2)
            return page_index, (box * derot).normalize(), "mark"
        if tool in FILL_SIGN_TOOLS:
            sig = self.current_signature(tool == "fill_initials")
            if sig is not None:
                w, h = fs.default_signature_size(sig)
            else:
                w, h = (fs.INITIALS_WIDTH, 24.0) if tool == "fill_initials" else (fs.SIGNATURE_WIDTH, 50.0)
            c = fitz.Point(pt) * page.rotation_matrix
            box = fitz.Rect(c.x - w / 2, c.y - h / 2, c.x + w / 2, c.y + h / 2)
            return page_index, (box * derot).normalize(), "sign"
        return None

    @staticmethod
    def _widget_handle_rects(wr: QRectF) -> Dict[str, QRectF]:
        """Tám ô tay nắm (góc & cạnh) quanh khung widget `wr`."""
        cx = (wr.left() + wr.right()) / 2.0
        cy = (wr.top() + wr.bottom()) / 2.0
        pts = {
            "nw": (wr.left(), wr.top()),
            "n": (cx, wr.top()),
            "ne": (wr.right(), wr.top()),
            "e": (wr.right(), cy),
            "se": (wr.right(), wr.bottom()),
            "s": (cx, wr.bottom()),
            "sw": (wr.left(), wr.bottom()),
            "w": (wr.left(), cy),
        }
        return {k: QRectF(x - 4.0, y - 4.0, 8.0, 8.0) for k, (x, y) in pts.items()}

    def _handle_at(self, viewer, page_index: int, pt: fitz.Point) -> str:
        """Trả về mã tay nắm (`nw`..`w`) nếu con trỏ nằm trên một tay nắm của đối tượng đang chọn."""
        if self._selected is None or self._selected[0] != page_index:
            return ""
        info = self.session.info(*self._selected)
        if not pe.is_resizable_annotation(info):
            return ""
        r = self.session.annotation_rect(*self._selected)
        if r is None:
            return ""
        t = viewer.page_transform(page_index)
        wr = viewer.page_rect_to_widget(page_index, r, t).adjusted(-3, -3, 3, 3)
        wp = t.map(QPointF(pt.x, pt.y))
        for key, hrect in self._widget_handle_rects(wr).items():
            if hrect.adjusted(-3.0, -3.0, 3.0, 3.0).contains(wp):
                return key
        return ""

    def _compute_resized_unrot_rect(
        self,
        page_index: int,
        orig_unrot: fitz.Rect,
        handle: str,
        current_pt: fitz.Point,
        *,
        shift_pressed: bool = False,
        keep_aspect_default: bool = True,
    ) -> fitz.Rect:
        """Tính khung trang chưa xoay mới khi kéo tay nắm `handle` tới `current_pt` (khớp hướng nhìn trên màn hình)."""
        mat = self.reader.page_view_matrix(page_index, 1.0)
        inv = ~mat
        orig_view = (fitz.Rect(orig_unrot) * mat).normalize()
        cur_view = fitz.Point(current_pt) * mat
        pw, ph = self.reader.get_page_size(page_index)
        min_dim = 12.0

        x0, y0, x1, y1 = orig_view.x0, orig_view.y0, orig_view.x1, orig_view.y1
        if "w" in handle:
            x0 = max(0.0, min(cur_view.x, x1 - min_dim))
        if "e" in handle:
            x1 = min(pw, max(cur_view.x, x0 + min_dim))
        if "n" in handle:
            y0 = max(0.0, min(cur_view.y, y1 - min_dim))
        if "s" in handle:
            y1 = min(ph, max(cur_view.y, y0 + min_dim))

        keep_aspect = keep_aspect_default ^ shift_pressed
        if len(handle) == 2 and keep_aspect:
            aspect = orig_view.height / max(1.0, orig_view.width)
            w = max(min_dim, x1 - x0)
            h = max(min_dim, y1 - y0)
            if h / max(1.0, orig_view.height) > w / max(1.0, orig_view.width):
                w = max(min_dim, h / aspect)
            else:
                h = max(min_dim, w * aspect)
            ax = orig_view.x1 if "w" in handle else orig_view.x0
            ay = orig_view.y1 if "n" in handle else orig_view.y0
            max_w = ax if "w" in handle else (pw - ax)
            max_h = ay if "n" in handle else (ph - ay)
            if w > max_w > 1.0:
                w = max(min_dim, max_w)
                h = max(min_dim, w * aspect)
            if h > max_h > 1.0:
                h = max(min_dim, max_h)
                w = max(min_dim, h / aspect)
            if "w" in handle:
                x0, x1 = ax - w, ax
            else:
                x0, x1 = ax, ax + w
            if "n" in handle:
                y0, y1 = ay - h, ay
            else:
                y0, y1 = ay, ay + h

        new_view = fitz.Rect(x0, y0, x1, y1).normalize()
        return (new_view * inv).normalize()

    def _paint_resize_handles(self, painter: QPainter, wr: QRectF) -> None:
        painter.save()
        painter.setPen(QPen(_qcolor("#2563EB"), 1.3))
        painter.setBrush(QBrush(_qcolor("#FFFFFF")))
        for hrect in self._widget_handle_rects(wr).values():
            painter.drawRect(hrect)
        painter.restore()

    def _paint_size_badge(self, painter: QPainter, wr: QRectF, unrot_rect: fitz.Rect) -> None:
        disp = an._display_rect(self.reader.doc[self._selected[0]], unrot_rect) if self._selected else unrot_rect
        label = f"{disp.width / pe.MM:.0f} × {disp.height / pe.MM:.0f} mm"
        painter.save()
        fm = painter.fontMetrics()
        bw = fm.horizontalAdvance(label) + 12
        bh = fm.height() + 6
        bx = wr.right() - bw
        by = wr.bottom() + 6
        box = QRectF(max(4.0, bx), by, bw, bh)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(_qcolor("#1E293B", 230)))
        painter.drawRoundedRect(box, 4, 4)
        painter.setPen(_qcolor("#F8FAFC"))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
        painter.restore()

    def _update_hover(self, viewer, page_index: Optional[int], pt: Optional[fitz.Point]) -> None:
        if self._tool in FILL_TOOLS:
            preview = None
            if page_index is not None and pt is not None:
                try:
                    preview = self._fill_preview(page_index, pt)
                except Exception:  # xem trước không được làm hỏng thao tác chuột
                    preview = None
            if preview != self._fill_hover:
                self._fill_hover = preview
                viewer.widget().update()
            return
        if self._tool == "edit_content":
            hover = None
            if page_index is not None and pt is not None:
                try:
                    hover = self._content_target(page_index, pt)
                except Exception:  # xem trước không được làm hỏng thao tác chuột
                    hover = None
            box = (hover[0], hover[1], hover[2]) if hover else None
            if box != self._content_hover:
                self._content_hover = box
                viewer.widget().update()
            return
        if self._tool not in ("select", "eraser"):
            return
        if self._tool == "select" and page_index is not None and pt is not None:
            handle = self._handle_at(viewer, page_index, pt)
            if handle:
                viewer.refresh_cursor(_HANDLE_CURSORS[handle])
                return
        hover = None
        if page_index is not None and pt is not None:
            xref = self.session.annotation_at(page_index, pt)
            hover = (page_index, xref) if xref else None
        if hover != self._hover or self._tool == "select":
            changed = hover != self._hover
            self._hover = hover
            if self._tool == "select":
                viewer.refresh_cursor(Qt.CursorShape.SizeAllCursor if hover else Qt.CursorShape.ArrowCursor)
            if changed:
                viewer.widget().update()


# ─── Thanh công cụ ────────────────────────────────────────────────────────


def _swatch_style(color: str) -> str:
    return (
        f"QPushButton {{ background-color: {color}; border: 2px solid rgba(127,127,127,0.45); border-radius: 10px;"
        " min-width: 16px; max-width: 16px; min-height: 16px; max-height: 16px; padding: 0px; }"
        " QPushButton:checked { border: 3px solid #2563EB; }"
        " QPushButton:hover { border-color: #60A5FA; }"
    )


class _HintLabel(QLabel):
    """Gợi ý một dòng: thiếu chỗ thì rút gọn «…» (xem đủ ở chú giải / thanh trạng thái), không cắt giữa chữ."""

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - API Qt
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, event) -> None:  # noqa: N802 - API Qt
        rect = self.contentsRect()
        text = self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, rect.width())
        painter = QPainter(self)
        self.style().drawItemText(painter, rect, int(self.alignment()), self.palette(), self.isEnabled(), text,
                                  self.foregroundRole())


class FlowLayout(QLayout):
    """Bố cục xếp hàng ngang, tự xuống dòng khi hết chỗ (thanh công cụ không ép cửa sổ rộng ra)."""

    def __init__(self, parent: QWidget | None = None, hspacing: int = 4, vspacing: int = 4) -> None:
        super().__init__(parent)
        self._items: List[QLayoutItem] = []
        self._h = hspacing
        self._v = vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802 - API Qt
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> Optional[QLayoutItem]:  # noqa: N802 - API Qt
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> Optional[QLayoutItem]:  # noqa: N802 - API Qt
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:  # noqa: N802 - API Qt
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - API Qt
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - API Qt
        return self._do_layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 - API Qt
        super().setGeometry(rect)
        self._do_layout(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802 - API Qt
        """Kích thước mong muốn = xếp tất cả trên một hàng."""
        visible = [it.sizeHint() for it in self._items if not it.isEmpty()]
        m = self.contentsMargins()
        w = sum(sz.width() for sz in visible) + self._h * max(0, len(visible) - 1)
        h = max((sz.height() for sz in visible), default=0)
        return QSize(w + m.left() + m.right(), h + m.top() + m.bottom())

    def minimumSize(self) -> QSize:  # noqa: N802 - API Qt
        size = QSize()
        for it in self._items:
            if not it.isEmpty():
                size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        lines: List[List[Tuple[QLayoutItem, QSize]]] = [[]]
        x = 0
        for it in self._items:
            if it.isEmpty():
                continue
            hint = it.sizeHint()
            if lines[-1] and x + hint.width() > area.width():
                lines.append([])
                x = 0
            lines[-1].append((it, hint))
            x += hint.width() + self._h
        y = area.y()
        for line in lines:
            if not line:
                continue
            line_h = max(h.height() for _it, h in line)
            if apply:
                lx = area.x()
                for it, hint in line:
                    it.setGeometry(QRect(QPoint(lx, y + (line_h - hint.height()) // 2), hint))
                    lx += hint.width() + self._h
            y += line_h + self._v
        return max(0, y - self._v - rect.y()) + m.bottom()


class EditToolbar(QFrame):
    """Hàng kiểu dáng mảnh dưới tầng 2 (màu, nét, độ đậm, phông, mẫu dấu, bắt dòng chấm, chữ ký đang dùng).

    Nút chọn công cụ, Hoàn tác / Làm lại, Lưu… nằm ở tầng 2 (`ui/function_bar.py`) — ở đây chỉ còn kiểu dáng của
    công cụ đang chọn và phím tắt chữ cái chọn công cụ. Hàng chỉ hiện khi là bộ công cụ đang dùng của chế độ chỉnh
    sửa (`set_active(True)`) **và** công cụ đang chọn có tuỳ chọn kiểu dáng (Chọn / Tẩy / Cuộn → ẩn).
    `toolset="fill"` = bộ «Điền & Ký» (gõ chữ, ✓ ✕ ● ─, ngày, chữ ký) dùng chung bộ điều khiển chú thích.
    """

    manageSignaturesRequested = Signal(bool)  # Điền & Ký: «＋ Tạo chữ ký mới…» (True = chữ ký nháy)

    def __init__(self, controller: AnnotationController, shortcut_parent: QWidget, parent: QWidget | None = None,
                 toolset: str = "edit"):
        super().__init__(parent)
        self.setObjectName("editToolbar")
        self.controller = controller
        self.toolset = toolset
        self.tool_defs = [td for td in TOOL_DEFS if td.group in (toolset, "both")]
        self._syncing = False
        self._active = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 3, 10, 3)
        root.setSpacing(0)

        # Kiểu dáng theo công cụ
        row2 = QHBoxLayout()
        row2.setSpacing(5)
        self.style_box = QWidget()
        sb = FlowLayout(self.style_box, hspacing=8, vspacing=3)
        self.color_box = QWidget()
        cl = QHBoxLayout(self.color_box)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(5)
        self.lbl_color = QLabel("Màu")
        cl.addWidget(self.lbl_color)
        self.swatch_group = QButtonGroup(self)
        self.swatch_group.setExclusive(True)
        self.swatches: Dict[str, QPushButton] = {}
        for hex_color, name in an.COLOR_PRESETS:
            sw = QPushButton()
            sw.setCheckable(True)
            sw.setToolTip(name)
            sw.setStyleSheet(_swatch_style(hex_color))
            sw.setCursor(Qt.CursorShape.PointingHandCursor)
            sw.clicked.connect(lambda _c=False, c=hex_color: self._on_color(c))
            self.swatch_group.addButton(sw)
            self.swatches[hex_color] = sw
            cl.addWidget(sw)
        self.btn_custom_color = QPushButton("＋")
        self.btn_custom_color.setObjectName("ghostIconBtn")
        self.btn_custom_color.setToolTip("Chọn màu khác…")
        self.btn_custom_color.clicked.connect(self._pick_color)
        cl.addWidget(self.btn_custom_color)
        sb.addWidget(self.color_box)

        self.width_box = QWidget()
        wl = QHBoxLayout(self.width_box)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.addWidget(QLabel("Nét"))
        self.width_spin = QDoubleSpinBox()
        self.width_spin.setRange(0.5, 40.0)
        self.width_spin.setSingleStep(0.5)
        self.width_spin.setSuffix(" pt")
        self.width_spin.valueChanged.connect(lambda v: self._set_style(width=float(v)))
        wl.addWidget(self.width_spin)
        sb.addWidget(self.width_box)

        self.opacity_box = QWidget()
        ol = QHBoxLayout(self.opacity_box)
        ol.setContentsMargins(0, 0, 0, 0)
        ol.addWidget(QLabel("Độ đậm"))
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(10, 100)
        self.opacity_slider.setFixedWidth(90)
        self.opacity_slider.valueChanged.connect(self._on_opacity)
        self.opacity_lbl = QLabel("100%")
        self.opacity_lbl.setMinimumWidth(34)
        ol.addWidget(self.opacity_slider)
        ol.addWidget(self.opacity_lbl)
        sb.addWidget(self.opacity_box)

        self.font_box = QWidget()
        fl = QHBoxLayout(self.font_box)
        fl.setContentsMargins(0, 0, 0, 0)
        self.font_combo = QComboBox()
        for key, name in an.FONT_FAMILIES:
            self.font_combo.addItem(name, key)
        self.font_combo.currentIndexChanged.connect(
            lambda _i: self._set_style(font_family=self.font_combo.currentData())
        )
        self.size_spin = QDoubleSpinBox()
        self.size_spin.setRange(6, 96)
        self.size_spin.setDecimals(0)
        self.size_spin.setSuffix(" pt")
        self.size_spin.valueChanged.connect(lambda v: self._set_style(font_size=float(v)))
        self.bold_btn = QPushButton("B")
        self.bold_btn.setObjectName("annotToolBtn")
        self.bold_btn.setCheckable(True)
        f = self.bold_btn.font(); f.setBold(True); self.bold_btn.setFont(f)
        self.bold_btn.setToolTip("Chữ đậm")
        self.bold_btn.toggled.connect(lambda v: self._set_style(bold=bool(v)))
        fl.addWidget(self.font_combo)
        fl.addWidget(self.size_spin)
        fl.addWidget(self.bold_btn)
        sb.addWidget(self.font_box)

        self.fill_chk = QCheckBox("Tô nền")
        self.fill_chk.setToolTip("Tô nền nhạt cùng màu cho khung / elip / hộp chữ")
        self.fill_chk.toggled.connect(self._on_fill)
        sb.addWidget(self.fill_chk)

        self.stamp_box = QWidget()
        stl = QHBoxLayout(self.stamp_box)
        stl.setContentsMargins(0, 0, 0, 0)
        stl.addWidget(QLabel("Mẫu dấu"))
        self.stamp_combo = QComboBox()
        for label, color in an.STAMP_PRESETS:
            self.stamp_combo.addItem(label, (label, color))
        self.stamp_combo.addItem("Tuỳ chỉnh…", None)
        self.stamp_combo.activated.connect(self._on_stamp_preset)
        self.stamp_date_chk = QCheckBox("Kèm ngày")
        self.stamp_date_chk.setToolTip("Thêm dòng «Ngày dd/mm/yyyy» dưới nhãn dấu")
        self.stamp_date_chk.toggled.connect(lambda v: setattr(self.controller, "stamp_with_date", bool(v)))
        stl.addWidget(self.stamp_combo)
        stl.addWidget(self.stamp_date_chk)
        sb.addWidget(self.stamp_box)

        # Điền & Ký: bắt dòng chấm, chữ ký đang dùng (mẫu ngày chọn ở nút «Ngày ▾» của tầng 2)
        self.snap_chk = QCheckBox("Bắt dòng chấm / ô vuông")
        self.snap_chk.setToolTip("Chữ tự nằm lên dòng chấm «……», gạch dưới, đường kẻ gần chỗ nhấp; dấu ✓ ✕ tự vào giữa ô")
        self.snap_chk.toggled.connect(self._on_snap)
        sb.addWidget(self.snap_chk)
        self.sig_box = QWidget()
        gl = QHBoxLayout(self.sig_box)
        gl.setContentsMargins(0, 0, 0, 0)
        self.sig_combo = QComboBox()
        self.sig_combo.setIconSize(QSize(84, 24))
        self.sig_combo.setMinimumWidth(170)
        self.sig_combo.setToolTip("Chữ ký đặt lên trang — «＋ Tạo chữ ký mới…» để vẽ, gõ tên hoặc dùng ảnh")
        self.sig_combo.activated.connect(self._on_signature_chosen)
        gl.addWidget(QLabel("Chữ ký"))
        gl.addWidget(self.sig_combo)
        sb.addWidget(self.sig_box)
        self._sig_combo_key: Optional[tuple] = None

        # Chèn ảnh: chọn ảnh, xoay/lật ảnh đang chọn hoặc sắp chèn
        self.image_box = QWidget()
        il = QHBoxLayout(self.image_box)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(4)
        self.btn_pick_image = QPushButton("Chọn ảnh…")
        self.btn_pick_image.setIcon(icons.icon("image-plus"))
        self.btn_pick_image.setToolTip("Chọn tệp ảnh khác để chèn lên trang")
        self.btn_pick_image.clicked.connect(lambda: self.controller.choose_image(self))
        self.btn_img_rot_l = QPushButton("Xoay trái")
        self.btn_img_rot_l.setIcon(icons.icon("rotate-ccw"))
        self.btn_img_rot_l.setToolTip("Xoay ảnh 90° ngược chiều kim đồng hồ")
        self.btn_img_rot_l.clicked.connect(lambda: self.controller.transform_selected_image(rotate_delta=-90))
        self.btn_img_rot_r = QPushButton("Xoay phải")
        self.btn_img_rot_r.setIcon(icons.icon("rotate-cw"))
        self.btn_img_rot_r.setToolTip("Xoay ảnh 90° theo chiều kim đồng hồ")
        self.btn_img_rot_r.clicked.connect(lambda: self.controller.transform_selected_image(rotate_delta=90))
        self.btn_img_flip_h = QPushButton("Lật ngang")
        self.btn_img_flip_h.setIcon(icons.icon("flip-horizontal-2"))
        self.btn_img_flip_h.setToolTip("Lật ngang hình ảnh")
        self.btn_img_flip_h.clicked.connect(lambda: self.controller.transform_selected_image(flip_h=True))
        self.btn_img_flip_v = QPushButton("Lật dọc")
        self.btn_img_flip_v.setIcon(icons.icon("flip-vertical-2"))
        self.btn_img_flip_v.setToolTip("Lật dọc hình ảnh")
        self.btn_img_flip_v.clicked.connect(lambda: self.controller.transform_selected_image(flip_v=True))
        for w in (self.btn_pick_image, self.btn_img_rot_l, self.btn_img_rot_r,
                  self.btn_img_flip_h, self.btn_img_flip_v):
            w.setObjectName("annotToolBtn")
            il.addWidget(w)
        sb.addWidget(self.image_box)

        # Che thông tin nhạy cảm: tìm từ khoá hoặc áp dụng xoá vĩnh viễn
        self.redact_box = QWidget()
        rl = QHBoxLayout(self.redact_box)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(5)
        self.btn_redact_search = QPushButton("Tìm && che chữ…")
        self.btn_redact_search.setObjectName("annotToolBtn")
        self.btn_redact_search.setToolTip("Tìm cụm từ trên toàn tài liệu và đánh dấu che")
        self.btn_redact_search.clicked.connect(self._on_redact_search)
        self.btn_redact_apply = QPushButton("Áp dụng che vĩnh viễn")
        self.btn_redact_apply.setObjectName("annotToolBtn")
        self.btn_redact_apply.setIcon(icons.icon("eye-off"))
        self.btn_redact_apply.setToolTip("Xoá vĩnh viễn nội dung dưới các vùng đã đánh dấu che")
        self.btn_redact_apply.clicked.connect(self._on_redact_apply)
        rl.addWidget(self.btn_redact_search)
        rl.addWidget(self.btn_redact_apply)
        sb.addWidget(self.redact_box)

        # Hàng kiểu dáng lấy đủ chỗ cho một hàng trước; gợi ý chỉ dùng phần còn trống
        self.style_box.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        row2.addWidget(self.style_box, 0)
        self.hint_lbl = _HintLabel()
        self.hint_lbl.setObjectName("mutedLabel")
        # Gợi ý dài không được ép chiều rộng tối thiểu của cửa sổ: thiếu chỗ thì bị cắt, xem đủ ở tooltip
        self.hint_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        row2.addWidget(self.hint_lbl, 1)
        root.addLayout(row2)

        # Phím tắt chọn công cụ — chỉ khi con trỏ đang ở khung đọc
        self._shortcuts: List[QShortcut] = []
        for td in self.tool_defs:
            sc = QShortcut(QKeySequence(td.shortcut), shortcut_parent)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda k=td.key: self.controller.set_tool(k))
            sc.setEnabled(False)
            self._shortcuts.append(sc)

        for box in (self.style_box, self.color_box, self.width_box, self.opacity_box,
                    self.font_box, self.stamp_box, self.sig_box, self.image_box, self.redact_box):
            box.setObjectName("editToolbarBox")  # nền trong suốt (theme.py), không lệch màu với thanh công cụ

        controller.toolChanged.connect(lambda _k: self.sync_from_controller())
        controller.styleChanged.connect(self.sync_from_controller)
        controller.selectionChanged.connect(self.sync_from_controller)
        self.sync_from_controller()

    def set_shortcuts_enabled(self, enabled: bool) -> None:
        for sc in self._shortcuts:
            sc.setEnabled(enabled)

    def set_active(self, active: bool) -> None:
        """Bộ công cụ này đang dùng ở chế độ chỉnh sửa (False → luôn ẩn)."""
        self._active = bool(active)
        self.sync_from_controller()

    # ─── Đồng bộ giao diện ↔ bộ điều khiển ───────────────────────────────

    def sync_from_controller(self) -> None:
        """Ô kiểu dáng theo công cụ đang chọn; tự ẩn cả hàng khi công cụ không có kiểu dáng (Chọn, Tẩy, Cuộn)."""
        tool = self.controller.tool
        self._syncing = True
        try:
            self._sync_style_widgets(tool)
        finally:
            self._syncing = False
        boxes = (self.color_box, self.width_box, self.opacity_box, self.font_box, self.fill_chk, self.stamp_box,
                 self.snap_chk, self.sig_box, self.image_box, self.redact_box)
        has_style = tool not in STYLELESS_TOOLS and not self.style_box.isHidden() and any(
            not box.isHidden() for box in boxes)
        self.setVisible(self._active and has_style)

    def _sync_style_widgets(self, tool: str) -> None:
        td = TOOL_BY_KEY[tool]
        hint = td.hint
        img_selected = tool == "select" and self.controller.is_image_selected()
        if tool == "stamp":
            hint = f"Nhấp vào trang để đóng dấu «{self.controller.stamp_label}»."
        elif tool == "image" and self.controller.pending_image_name:
            hint = f"Ảnh đang chọn: «{self.controller.pending_image_name}» — nhấp hoặc kéo lên trang để đặt."
        elif img_selected:
            if self.controller.is_pdf_page_selected():
                hint = "Đang chọn trang PDF nhúng — kéo để di chuyển, kéo 8 tay nắm để phóng to/thu nhỏ, bấm Xoay / Lật hoặc Delete để xoá."
            else:
                hint = "Đang chọn hình ảnh — kéo để di chuyển, kéo 8 tay nắm để đổi cỡ, Delete để xoá, hoặc bấm Xoay / Lật ở bên trái."
        elif tool in FILL_SIGN_TOOLS and self.controller.current_signature(tool == "fill_initials") is None:
            hint = "Chưa có chữ ký — nhấp vào trang hoặc bấm «Thư viện chữ ký» để tạo (vẽ, gõ tên, ảnh)."
        self.hint_lbl.setText(hint)
        self.hint_lbl.setToolTip(hint)
        creating = tool in CREATE_TOOLS or img_selected
        self.style_box.setVisible(creating)
        if not creating:
            return
        style = self.controller.style()
        matched = None
        if not img_selected and tool not in ("image", "redact"):
            color = (style.text_color if tool in TEXT_COLOR_TOOLS else style.color).upper()
            matched = self.swatches.get(color)
            if matched is not None:
                matched.setChecked(True)
            else:
                checked = self.swatch_group.checkedButton()
                if checked is not None:
                    self.swatch_group.setExclusive(False)
                    checked.setChecked(False)
                    self.swatch_group.setExclusive(True)
            self.btn_custom_color.setStyleSheet(
                "" if matched is not None else f"QPushButton {{ color: {color}; font-weight: 600; }}"
            )
        self.width_box.setVisible(not img_selected and tool in INK_TOOLS + SHAPE_TOOLS)
        self.width_spin.setValue(style.width)
        self.opacity_slider.setValue(int(round(style.opacity * 100)))
        self.opacity_lbl.setText(f"{int(round(style.opacity * 100))}%")
        signing = tool in FILL_SIGN_TOOLS
        is_image_mode = tool == "image" or img_selected
        is_redact = tool == "redact"
        self.color_box.setVisible(not signing and not is_image_mode and not is_redact)
        self.opacity_box.setVisible(tool not in FILL_TOOLS and not img_selected and not is_redact)
        self.font_box.setVisible(tool in ("text", "stamp") + FILL_TEXT_TOOLS + tuple(FILL_MARK_TOOLS))
        self.font_combo.setVisible(tool in ("text",) + FILL_TEXT_TOOLS)
        self.bold_btn.setVisible(tool in ("text",) + FILL_TEXT_TOOLS)
        self.size_spin.setToolTip("Cỡ dấu (khi không có ô vuông)" if tool in FILL_MARK_TOOLS else
                                  "Cỡ chữ (khi bắt dòng chấm thì theo cỡ chữ in quanh đó)" if tool in FILL_TEXT_TOOLS
                                  else "Cỡ chữ")
        idx = self.font_combo.findData(style.font_family)
        self.font_combo.setCurrentIndex(max(0, idx))
        self.size_spin.setValue(style.font_size)
        self.bold_btn.setChecked(style.bold)
        self.fill_chk.setVisible(tool in ("rect", "ellipse", "text"))
        self.fill_chk.setChecked(bool(style.fill))
        self.stamp_box.setVisible(tool == "stamp")
        for i in range(self.stamp_combo.count()):
            data = self.stamp_combo.itemData(i)
            if data and data[0] == self.controller.stamp_label:
                self.stamp_combo.setCurrentIndex(i)
                break
        self.stamp_date_chk.setChecked(self.controller.stamp_with_date)
        self.snap_chk.setVisible(tool in FILL_TEXT_TOOLS + ("fill_check", "fill_cross", "fill_dot"))
        self.snap_chk.setChecked(self.controller.fill_snap)
        self.sig_box.setVisible(signing)
        if signing:
            self.refresh_signatures()
        self.image_box.setVisible(is_image_mode)
        self.btn_pick_image.setVisible(tool == "image")
        self.redact_box.setVisible(is_redact)

    def refresh_signatures(self) -> None:
        """Nạp lại danh sách chữ ký (hoặc chữ ký nháy) đã lưu vào ô chọn, kèm ảnh xem trước."""
        initials = self.controller.tool == "fill_initials"
        sigs = self.controller.library.list(initials=initials)
        current = self.controller.current_signature(initials)
        key = (initials, tuple(s.id for s in sigs))
        was_syncing, self._syncing = self._syncing, True
        try:
            if key != self._sig_combo_key:
                self._sig_combo_key = key
                self.sig_combo.clear()
                for s in sigs:
                    pix = QPixmap()
                    try:
                        pix.loadFromData(fs.render_signature_png(s, 24, 84), "PNG")
                    except Exception:
                        pass
                    self.sig_combo.addItem(QIcon(pix), s.name or ("Chữ ký nháy" if s.initials else "Chữ ký"), s.id)
                self.sig_combo.addItem("＋ Tạo chữ ký mới…", None)
            idx = self.sig_combo.findData(current.id) if current is not None else -1
            self.sig_combo.setCurrentIndex(idx if idx >= 0 else self.sig_combo.count() - 1)
        finally:
            self._syncing = was_syncing

    def _on_signature_chosen(self, index: int) -> None:
        sig_id = self.sig_combo.itemData(index)
        initials = self.controller.tool == "fill_initials"
        if sig_id is None:
            self.manageSignaturesRequested.emit(initials)
            return
        self.controller.set_signature(initials, sig_id)

    def _on_snap(self, checked: bool) -> None:
        if not self._syncing:
            self.controller.fill_snap = bool(checked)

    def _on_redact_search(self) -> None:
        text, ok = QInputDialog.getText(self, "Tìm && che thông tin", "Nhập từ khoá cần tìm và che đỏ:")
        if ok and text.strip():
            self.controller.search_and_mark_redactions(text.strip())

    def _on_redact_apply(self) -> None:
        self.controller.apply_redactions()

    def _set_style(self, **changes) -> None:
        if not self._syncing:
            self.controller.update_style(**changes)

    def _on_color(self, color: str) -> None:
        if self._syncing:
            return
        changes = {"color": color}
        style = self.controller.style()
        if style.fill and self.controller.tool in ("rect", "ellipse"):
            changes["fill"] = an.tint(color)
        self.controller.update_style(**changes)

    def _pick_color(self) -> None:
        style = self.controller.style()
        current = style.text_color if self.controller.tool in TEXT_COLOR_TOOLS else style.color
        c = QColorDialog.getColor(QColor(current), self, "Chọn màu")
        if c.isValid():
            self._on_color(c.name().upper())

    def _on_opacity(self, value: int) -> None:
        self.opacity_lbl.setText(f"{value}%")
        self._set_style(opacity=value / 100.0)

    def _on_fill(self, checked: bool) -> None:
        if self._syncing:
            return
        tool = self.controller.tool
        style = self.controller.style()
        if not checked:
            self.controller.update_style(fill=None, border=None)
        elif tool == "text":
            self.controller.update_style(fill="#FEF9C3", border="#CA8A04")
        else:
            self.controller.update_style(fill=an.tint(style.color))

    def _on_stamp_preset(self, index: int) -> None:
        data = self.stamp_combo.itemData(index)
        if data is None:
            text, ok = QInputDialog.getText(self, "Dấu tuỳ chỉnh", "Nhãn dấu (vd: ĐÃ KIỂM TRA):",
                                            text=self.controller.stamp_label)
            if ok and text.strip():
                self.controller.set_stamp_preset(text)
                label = an._nfc(text).strip().upper()
                if self.stamp_combo.findText(label) < 0:
                    self.stamp_combo.insertItem(self.stamp_combo.count() - 1, label,
                                                (label, self.controller.style("stamp").color))
            self.sync_from_controller()
            return
        label, color = data
        self.controller.set_stamp_preset(label, color)
        if self.controller.tool != "stamp":
            self.controller.set_tool("stamp")


# ─── Ngăn danh sách chú thích ─────────────────────────────────────────────


def _color_icon(color: str) -> QIcon:
    pix = QPixmap(14, 14)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setBrush(QBrush(QColor(color or "#94A3B8")))
    p.setPen(QPen(QColor(0, 0, 0, 60), 1))
    p.drawRoundedRect(QRectF(1, 1, 12, 12), 3, 3)
    p.end()
    return QIcon(pix)


class AnnotationListPanel(QWidget):
    """Ngăn «Chú thích»: danh sách mọi chú thích của tài liệu."""

    activated = Signal(int, int)  # trang, xref
    editRequested = Signal(int, int)
    deleteRequested = Signal(int, int)
    startEditingRequested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        self.count_lbl = QLabel()
        self.count_lbl.setWordWrap(True)
        lay.addWidget(self.count_lbl)
        self.list = QListWidget()
        self.list.setIconSize(QSize(14, 14))
        self.list.setWordWrap(True)
        self.list.itemClicked.connect(self._on_clicked)
        self.list.itemDoubleClicked.connect(self._on_double)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        self.btn_edit = QPushButton("Sửa nội dung")
        self.btn_edit.clicked.connect(lambda: self._emit_current(self.editRequested))
        self.btn_delete = QPushButton("Xoá")
        self.btn_delete.clicked.connect(lambda: self._emit_current(self.deleteRequested))
        icons.bind(self.btn_edit, "pencil", 16)
        icons.bind(self.btn_delete, "x", 16)
        row.addWidget(self.btn_edit)
        row.addWidget(self.btn_delete)
        lay.addLayout(row)
        self.btn_start = QPushButton("Bật chế độ chỉnh sửa (Ctrl+E)")
        self.btn_start.clicked.connect(self.startEditingRequested)
        icons.bind(self.btn_start, "pencil", 16)
        lay.addWidget(self.btn_start)
        self.set_items([])

    def set_items(self, items: List[an.AnnotationInfo]) -> None:
        current = self._current()
        self.list.clear()
        for info in items:
            head = f"Tr. {info.page_index + 1} · {info.icon} {info.label}"
            meta = " · ".join(x for x in (info.author, info.modified) if x)
            body = info.content if len(info.content) <= 90 else info.content[:89] + "…"
            text = head + (f"\n{body}" if body else "") + (f"\n{meta}" if meta else "")
            item = QListWidgetItem(_color_icon(info.color), text)
            item.setData(Qt.ItemDataRole.UserRole, (info.page_index, info.xref))
            item.setToolTip(info.content or info.label)
            self.list.addItem(item)
            if current == (info.page_index, info.xref):
                self.list.setCurrentItem(item)
        n = len(items)
        self.count_lbl.setText(
            f"<b>{n} chú thích</b> trong tài liệu — nhấp để đi tới, nhấp đúp để sửa nội dung." if n else
            "Tài liệu chưa có chú thích. Bật chế độ chỉnh sửa để tô sáng, gạch chân, vẽ, chèn chữ, "
            "ghi chú hoặc đóng dấu."
        )
        self.btn_edit.setEnabled(n > 0)
        self.btn_delete.setEnabled(n > 0)

    def select(self, page_index: int, xref: int) -> None:
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.data(Qt.ItemDataRole.UserRole) == (page_index, xref):
                self.list.setCurrentItem(item)
                return

    def _current(self) -> Optional[Tuple[int, int]]:
        item = self.list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def _emit_current(self, signal) -> None:
        cur = self._current()
        if cur is not None:
            signal.emit(*cur)

    def _on_clicked(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.activated.emit(*data)

    def _on_double(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if data:
            self.editRequested.emit(*data)
