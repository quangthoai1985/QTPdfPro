"""Lớp nội dung có nhãn (Optional Content Group) cho nội dung ứng dụng đóng lên trang.

Đầu trang & chân trang, dấu nước, nền trang và số Bates được đặt lên trang bằng `show_pdf_page` — mỗi lần đặt tạo
một Form XObject «vỏ» riêng cho từng trang. Gắn `/OC` của vỏ đó vào một OCG có tên cố định (`LAYER_NAMES`) thì về
sau tìm lại được đúng nội dung mình đã đóng để **gỡ bỏ** hoặc **cập nhật** (gỡ rồi đóng lại), như mục
«Header and footer ▸ Update / Remove» của PdfCraft / Acrobat. Trình đọc khác hiện các OCG này trong ngăn «Lớp».

Gỡ bỏ = làm rỗng luồng của Form XObject vỏ và xoá khoá `/OC` của nó: lệnh `/fzFrmN Do` còn lại trong nội dung
trang không vẽ gì, không phải phân tích lại luồng nội dung trang. Nội dung đóng bằng bản cũ (chưa gắn nhãn)
không gỡ được theo cách này.

Không phụ thuộc `PySide6`.
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional

import fitz  # PyMuPDF

LAYER_NAMES: Dict[str, str] = {
    "header_footer": "QTPdfPro · Đầu trang & chân trang",
    "watermark": "QTPdfPro · Dấu nước",
    "background": "QTPdfPro · Nền trang",
    "bates": "QTPdfPro · Số Bates",
}
LAYER_LABELS: Dict[str, str] = {
    "header_footer": "đầu trang & chân trang",
    "watermark": "dấu nước",
    "background": "nền trang",
    "bates": "số Bates",
}


def _check_kind(kind: str) -> str:
    if kind not in LAYER_NAMES:
        raise ValueError(f"Loại lớp nội dung không hợp lệ: «{kind}» ({', '.join(LAYER_NAMES)}).")
    return kind


def find_layer(doc: fitz.Document, kind: str) -> int:
    """xref của OCG ứng với `kind`, 0 nếu tài liệu chưa có."""
    name = LAYER_NAMES[_check_kind(kind)]
    try:
        ocgs = doc.get_ocgs() or {}
    except Exception:
        return 0
    for xref, info in ocgs.items():
        if (info or {}).get("name") == name:
            return int(xref)
    return 0


def layer_ocg(doc: fitz.Document, kind: str) -> int:
    """xref OCG của `kind` (tạo mới, bật sẵn nếu chưa có). Trả 0 nếu tài liệu không phải PDF."""
    xref = find_layer(doc, kind)
    if xref:
        return xref
    if not doc.is_pdf:
        return 0
    return int(doc.add_ocg(LAYER_NAMES[kind], on=True))


def _ref_xref(value: tuple) -> int:
    kind, text = value
    if kind != "xref":
        return 0
    try:
        return int(text.split()[0])
    except (ValueError, IndexError):
        return 0


def _tagged_xobjects(doc: fitz.Document, page: fitz.Page, ocg: int) -> list[int]:
    found = []
    for item in page.get_xobjects():
        xref = item[0]
        if xref > 0 and _ref_xref(doc.xref_get_key(xref, "OC")) == ocg:
            found.append(xref)
    return found


def _pages(doc: fitz.Document, pages: Optional[Iterable[int]]) -> list[int]:
    if pages is None:
        return list(range(doc.page_count))
    return [p for p in pages if 0 <= p < doc.page_count]


def layer_pages(doc: fitz.Document, kind: str, pages: Optional[Iterable[int]] = None) -> list[int]:
    """Các trang (chỉ số từ 0) đang có nội dung của lớp `kind`."""
    ocg = find_layer(doc, kind)
    if not ocg:
        return []
    return [p for p in _pages(doc, pages) if _tagged_xobjects(doc, doc[p], ocg)]


def layers_present(doc: fitz.Document) -> Dict[str, int]:
    """{loại lớp: số trang đang có nội dung} cho mọi lớp có ít nhất một trang."""
    out: Dict[str, int] = {}
    for kind in LAYER_NAMES:
        n = len(layer_pages(doc, kind))
        if n:
            out[kind] = n
    return out


def remove_layer_content(doc: fitz.Document, kind: str, pages: Optional[Iterable[int]] = None) -> int:
    """Gỡ nội dung lớp `kind` khỏi các trang `pages` (mặc định mọi trang) → số trang đã gỡ."""
    ocg = find_layer(doc, kind)
    if not ocg:
        return 0
    removed = 0
    for pno in _pages(doc, pages):
        xrefs = _tagged_xobjects(doc, doc[pno], ocg)
        for xref in xrefs:
            doc.update_stream(xref, b" ")
            doc.xref_set_key(xref, "OC", "null")
            doc.xref_set_key(xref, "Resources", "<<>>")
        if xrefs:
            removed += 1
    return removed
