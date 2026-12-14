"""Kiểm thử «Chỉnh sửa PDF» mở rộng học từ PdfCraft (`core/content_edit.py`, `core/stamp_layers.py`, CLI, giao diện):

- Đầu/chân trang, dấu nước, nền trang, số Bates: Thêm → Cập nhật → Gỡ bỏ (lớp OCG có nhãn), kể cả trang xoay.
- Chèn trang từ tệp khác, thay trang, đảo thứ tự trang, nhãn trang.
- Sửa dòng chữ có sẵn (giữ dòng kề), thay / xoá ảnh có sẵn.
- Bates liên tục qua nhiều tệp; các lệnh CLI tương ứng.
- Giao diện: công cụ «Sửa chữ & ảnh» (E), thao tác bảng Chỉnh sửa có Hoàn tác, thiết lập «Khi mở PDF: Vừa ngang /
  Vừa trang».
"""

from __future__ import annotations

import json
from pathlib import Path

import fitz  # PyMuPDF
import pytest

from qtpdfpro.cli import main as cli_main
from qtpdfpro.core import content_edit as ce
from qtpdfpro.core import page_edit, page_stamp, stamp_layers


def _make_pdf(path: Path, pages: int = 4, rotate_second: bool = False) -> Path:
    doc = fitz.open()
    for i in range(pages):
        p = doc.new_page()
        p.insert_text((72, 100), f"Dong mot trang {i + 1}", fontsize=12)
        p.insert_text((72, 115), "Dong hai sat ben", fontsize=12)
    if rotate_second and pages > 1:
        doc[1].set_rotation(90)
    doc.save(str(path))
    doc.close()
    return path


def _png_bytes(color=(255, 0, 0)) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 20, 20), False)
    pix.set_rect(pix.irect, color)
    return pix.tobytes("png")


def _first_line(page: fitz.Page) -> str:
    return page.get_text().split("\n")[0]


# ─── Lớp đầu/chân trang, dấu nước, nền, Bates ─────────────────────────────


def test_stamp_layers_add_update_remove(tmp_path: Path) -> None:
    doc = fitz.open(str(_make_pdf(tmp_path / "a.pdf", rotate_second=True)))
    page_edit.apply_header_footer_in_doc(doc, header_center="HDR {page}")
    page_edit.apply_bates_in_doc(doc, prefix="BT")
    page_edit.apply_background_in_doc(doc, color="#FFEEAA")
    page_stamp.apply_watermark(doc, page_stamp.WatermarkOptions(text="MAT"))
    assert stamp_layers.layers_present(doc) == {"header_footer": 4, "watermark": 4, "background": 4, "bates": 4}
    assert "HDR 2" in doc[1].get_text()  # cả trang xoay 90°

    # Cập nhật = gỡ cũ + đóng mới
    page_edit.apply_header_footer_in_doc(doc, header_center="NEW {page}", replace_existing=True)
    text = doc[1].get_text()
    assert "NEW 2" in text and "HDR" not in text

    # Gỡ từng loại, các loại khác giữ nguyên
    assert ce.remove_stamp_layer(doc, "watermark") == 4
    assert "MAT" not in doc[0].get_text() and "BT000001" in doc[0].get_text()
    assert ce.remove_stamp_layer(doc, "bates", "1-2") == 2
    assert stamp_layers.layer_pages(doc, "bates") == [2, 3]
    assert ce.remove_stamp_layer(doc, "background") == 4
    # Nền đã gỡ → điểm ảnh góc trang trở lại trắng
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.5, 0.5), alpha=False)
    assert pix.pixel(5, 5)[:3] == (255, 255, 255)
    assert ce.remove_stamp_layer(doc, "watermark") == 0  # gỡ lần hai: không còn gì

    # Lưu & mở lại: lớp còn nhận ra được
    out = tmp_path / "out.pdf"
    doc.save(str(out))
    doc.close()
    with fitz.open(str(out)) as again:
        assert stamp_layers.layers_present(again) == {"header_footer": 4, "bates": 2}

    with pytest.raises(ce.ContentEditError):
        ce.remove_stamp_layer(fitz.open(), "khong_co")


def test_background_image_behind_text(tmp_path: Path) -> None:
    doc = fitz.open(str(_make_pdf(tmp_path / "bg.pdf", pages=1)))
    page_edit.apply_background_in_doc(doc, image_bytes=_png_bytes((0, 0, 255)))
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(0.5, 0.5), alpha=False)
    r, g, b = pix.pixel(20, 300)[:3]
    assert b > 200 and r < 60  # ảnh nền phủ kín trang
    assert "Dong mot trang 1" in doc[0].get_text()  # chữ vẫn ở trên


# ─── Trang ────────────────────────────────────────────────────────────────


def test_insert_replace_reverse_pages(tmp_path: Path) -> None:
    doc = fitz.open(str(_make_pdf(tmp_path / "d.pdf", pages=3)))
    src = fitz.open()
    for name in ("SRC A", "SRC B", "SRC C"):
        src.new_page().insert_text((72, 72), name)

    first, n = ce.insert_pages_from_pdf(doc, src, pages_spec="1-2", at=1)
    assert (first, n) == (1, 2) and doc.page_count == 5
    assert [_first_line(p) for p in doc][:3] == ["Dong mot trang 1", "SRC A", "SRC B"]

    assert ce.insert_pages_from_pdf(doc, src, pages_spec="3")[0] == 5  # mặc định: cuối tài liệu
    assert _first_line(doc[5]) == "SRC C"

    assert ce.replace_pages(doc, "1", src, source_spec="3") == 1
    assert _first_line(doc[0]) == "SRC C" and doc.page_count == 6
    with pytest.raises(ce.ContentEditError):
        ce.replace_pages(doc, "1-2", src, source_spec="1")  # số trang lệch nhau

    before = [_first_line(p) for p in doc]
    assert ce.reverse_pages(doc) == 6
    assert [_first_line(p) for p in doc] == before[::-1]
    assert ce.reverse_pages(doc, "2-3") == 2  # chỉ đảo khối trang 2–3
    after = [_first_line(p) for p in doc]
    assert after[1] == before[::-1][2] and after[2] == before[::-1][1] and after[0] == before[-1]

    # Chèn từ chính tài liệu (nhân bản trang)
    n_before = doc.page_count
    ce.insert_pages_from_pdf(doc, doc, pages_spec="1", at=0)
    assert doc.page_count == n_before + 1 and _first_line(doc[0]) == _first_line(doc[1])


def test_page_labels(tmp_path: Path) -> None:
    doc = fitz.open(str(_make_pdf(tmp_path / "l.pdf", pages=5)))
    ce.set_page_labels(doc, [ce.PageLabelRule(3, "D", "PL-", 1), ce.PageLabelRule(1, "r")])
    assert ce.page_labels(doc) == ["i", "ii", "PL-1", "PL-2", "PL-3"]
    assert [r.start_page for r in ce.page_label_rules(doc)] == [1, 3]
    # Quy tắc không bắt đầu ở trang 1 → tự thêm số thường cho các trang trước
    ce.set_page_labels(doc, [ce.PageLabelRule(4, "A")])
    assert ce.page_labels(doc) == ["1", "2", "3", "A", "B"]
    ce.set_page_labels(doc, [])
    assert ce.page_labels(doc) == ["1", "2", "3", "4", "5"]
    with pytest.raises(ce.ContentEditError):
        ce.set_page_labels(doc, [ce.PageLabelRule(9, "D")])
    assert [r.style for r in ce.parse_label_rules("1:r;5:-:Phụ lục ")] == ["r", ""]


# ─── Sửa nội dung có sẵn ──────────────────────────────────────────────────


def test_replace_text_line_keeps_neighbours(tmp_path: Path) -> None:
    doc = fitz.open(str(_make_pdf(tmp_path / "t.pdf", pages=2, rotate_second=True)))
    line = ce.text_line_at(doc[0], (100, 97))
    assert line is not None and line.text == "Dong mot trang 1"
    assert line.family == "sans" and abs(line.size - 12) < 0.01 and line.angle == 0
    new_rect = ce.replace_text_line(doc, line, "Dòng đã sửa tiếng Việt", color="#C00000")
    text = doc[0].get_text()
    assert "Dòng đã sửa tiếng Việt" in text and "Dong mot trang 1" not in text
    assert "Dong hai sat ben" in text  # dòng ngay dưới không bị xoá
    assert new_rect is not None and abs(new_rect.x0 - line.bbox.x0) < 1.5
    # Chân chữ mới trùng dòng cũ (± 1,5 pt)
    found = doc[0].search_for("Dòng đã sửa")
    assert found and abs(found[0].y1 - line.bbox.y1) < 2.5

    # Xoá dòng (chữ rỗng)
    second = ce.text_line_at(doc[0], (100, 112))
    assert second is not None and second.text == "Dong hai sat ben"
    assert ce.replace_text_line(doc, second, "") is None
    assert "Dong hai sat ben" not in doc[0].get_text()

    # Trang xoay 90°: chữ viết theo trang chưa xoay → dọc theo hướng đọc → từ chối rõ ràng
    rotated = ce.text_line_at(doc[1], (100, 97))
    assert rotated is not None and abs(rotated.angle) == 90
    with pytest.raises(ce.ContentEditError):
        ce.replace_text_line(doc, rotated, "x")

    # Trang có vùng che chưa áp dụng → từ chối (apply_redactions sẽ áp luôn vùng che đó)
    page = doc[0]
    page.add_redact_annot(fitz.Rect(300, 300, 400, 320))
    again = ce.text_line_at(page, (100, 97))
    with pytest.raises(ce.ContentEditError):
        ce.replace_text_line(doc, again, "y")
    assert ce.text_line_at(doc[0], (500, 700)) is None


def test_replace_and_delete_image(tmp_path: Path) -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_image(fitz.Rect(100, 100, 200, 200), stream=_png_bytes((255, 0, 0)))
    img = ce.image_at(page, (150, 150))
    assert img is not None and img.rect.contains(fitz.Point(150, 150))
    assert ce.image_at(page, (400, 400)) is None

    ce.replace_image(doc, 0, img.xref, _png_bytes((0, 255, 0)))
    pix = doc[0].get_pixmap(alpha=False)
    r, g, b = pix.pixel(150, 150)[:3]
    assert g > 200 and r < 60

    img2 = ce.image_at(doc[0], (150, 150))
    ce.delete_image(doc, 0, img2.xref)
    pix = doc[0].get_pixmap(alpha=False)
    assert pix.pixel(150, 150)[:3] == (255, 255, 255)
    with pytest.raises(ce.ContentEditError):
        ce.replace_image(doc, 0, 1, b"")


def test_bates_files_continuous(tmp_path: Path) -> None:
    a = _make_pdf(tmp_path / "a.pdf", pages=2)
    b = _make_pdf(tmp_path / "b.pdf", pages=3)
    out = tmp_path / "out"
    out.mkdir()
    results = ce.bates_files([a, b], out, start=7, prefix="QT-", digits=4)
    assert [r.pages_changed for r in results] == [2, 3]
    with fitz.open(str(out / "b_bates.pdf")) as d:
        assert "QT-0009" in d[0].get_text() and "QT-0011" in d[2].get_text()


# ─── CLI ──────────────────────────────────────────────────────────────────


def test_cli_content_commands(tmp_path: Path, capsys) -> None:
    src = _make_pdf(tmp_path / "in.pdf", pages=3)
    other = _make_pdf(tmp_path / "other.pdf", pages=2)
    hf = tmp_path / "hf.pdf"
    assert cli_main(["header-footer", str(src), "-o", str(hf), "--top-center", "Đầu {page}/{total}"]) == 0
    with fitz.open(str(hf)) as d:
        assert "Đầu 2/3" in d[1].get_text()
    hf2 = tmp_path / "hf2.pdf"
    assert cli_main(["header-footer", str(hf), "-o", str(hf2), "--top-center", "MỚI", "--replace"]) == 0
    with fitz.open(str(hf2)) as d:
        assert "MỚI" in d[0].get_text() and "Đầu" not in d[0].get_text()
    capsys.readouterr()
    gone = tmp_path / "gone.pdf"
    assert cli_main(["remove-stamp", str(hf2), "-o", str(gone), "--kind", "header_footer", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["pages_changed"] == 3

    bg = tmp_path / "bg.pdf"
    assert cli_main(["background", str(src), "-o", str(bg), "--color", "#FFF7D6"]) == 0

    ins = tmp_path / "ins.pdf"
    assert cli_main(["insert-pages", str(src), "-o", str(ins), "--from", str(other), "--from-pages", "1",
                     "--before", "1"]) == 0
    with fitz.open(str(ins)) as d:
        assert d.page_count == 4
    rep = tmp_path / "rep.pdf"
    assert cli_main(["replace-pages", str(src), "-o", str(rep), "--pages", "2-3", "--from", str(other)]) == 0
    rev = tmp_path / "rev.pdf"
    assert cli_main(["reverse", str(src), "-o", str(rev)]) == 0
    with fitz.open(str(rev)) as d:
        assert _first_line(d[0]) == "Dong mot trang 3"

    lb = tmp_path / "lb.pdf"
    assert cli_main(["labels", str(src), "-o", str(lb), "--rules", "1:r;2:D:PL-"]) == 0
    capsys.readouterr()
    assert cli_main(["labels", str(lb), "--list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["labels"] == ["i", "PL-1", "PL-2"]

    et = tmp_path / "et.pdf"
    assert cli_main(["edit-text", str(src), "-o", str(et), "--page", "2", "--find", "trang 2",
                     "--replace", "trang hai"]) == 0
    with fitz.open(str(et)) as d:
        assert "Dong mot trang hai" in d[1].get_text()
    capsys.readouterr()
    assert cli_main(["images", str(src), "--list", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == []

    outdir = tmp_path / "bates"
    assert cli_main(["bates", str(src), str(other), "-o", str(outdir), "--prefix", "B-", "--digits", "3"]) == 0
    with fitz.open(str(outdir / "other_bates.pdf")) as d:
        assert "B-004" in d[0].get_text()
    assert cli_main(["edit-text", str(src), "-o", str(et), "--find", "khong co", "--replace", "x"]) == 1


# ─── Giao diện ────────────────────────────────────────────────────────────


@pytest.fixture
def _no_modal(monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    def _unexpected(kind: str):
        def _handler(*args, **kwargs):
            raise AssertionError(f"Unexpected QMessageBox.{kind}: {args[1:3]}")
        return _handler

    monkeypatch.setattr(QMessageBox, "warning", _unexpected("warning"))
    monkeypatch.setattr(QMessageBox, "critical", _unexpected("critical"))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Discard)
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: QMessageBox.StandardButton.Ok)


def _window():
    from PySide6.QtWidgets import QApplication

    from qtpdfpro.core.settings import AppSettings
    from qtpdfpro.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    settings = AppSettings()
    win = MainWindow(settings=settings)
    win.resize(1400, 900)
    win.show()
    return app, win


def _close(win) -> None:
    for i in range(win.doc_tabs.count()):
        tab = win.doc_tabs.widget(i)
        if hasattr(tab, "reader") and hasattr(tab.reader, "_edit_session"):
            tab.reader._edit_session = None
    win.close()


def test_ui_default_open_zoom(tmp_path: Path, _no_modal) -> None:
    from qtpdfpro.core.settings import AppSettings

    app, win = _window()
    try:
        assert win.command_actions["open_zoom_fit_width"].isChecked()  # mặc định: Vừa ngang
        assert not win.command_actions["open_zoom_fit_page"].isChecked()
        win.run_command("open_zoom_fit_page")
        assert win.settings.default_zoom_mode == "fit_page"
        assert AppSettings.load().default_zoom_mode == "fit_page"  # đã ghi xuống đĩa
        assert win.command_actions["open_zoom_fit_page"].isChecked()
        assert not win.command_actions["open_zoom_fit_width"].isChecked()
        tab = win.open_pdf_path(_make_pdf(tmp_path / "z.pdf", pages=2))
        app.processEvents()
        assert tab.viewer.zoom_mode == "fit_page"
        # Bấm lại mục đang chọn không bỏ chọn
        win.command_actions["open_zoom_fit_page"].trigger()
        assert win.command_actions["open_zoom_fit_page"].isChecked()
        win.run_command("open_zoom_fit_width")
        assert tab.viewer.zoom_mode == "fit_width" and win.settings.default_zoom_mode == "fit_width"
        # Có trong ☰ → Cài đặt và menu chuột phải của ô thu phóng
        zoom_actions = win.function_bar.zoom_combo.actions()
        assert win.command_actions["open_zoom_fit_page"] in zoom_actions
    finally:
        _close(win)


def test_ui_edit_content_tool_and_sidebar_actions(tmp_path: Path, monkeypatch, _no_modal) -> None:
    from PySide6.QtWidgets import QDialog

    from qtpdfpro.ui import content_edit_dialogs as ced

    pdf = _make_pdf(tmp_path / "ui.pdf", pages=3)
    other = _make_pdf(tmp_path / "other.pdf", pages=2)
    app, win = _window()
    try:
        tab = win.open_pdf_path(pdf)
        app.processEvents()
        win.set_function_tab("edit")
        app.processEvents()

        # Công cụ «Sửa chữ & ảnh» (E): nhấp vào dòng chữ → hộp thoại → thay chữ, Hoàn tác được
        win.run_command("annot.edit_content")
        assert tab.edit_mode and tab.annot_controller.tool == "edit_content"
        assert tab.edit_sidebar.btn_edit_content.isChecked()
        monkeypatch.setattr(ced.EditTextLineDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(ced.EditTextLineDialog, "values", lambda self: {
            "new_text": "Đã sửa trong giao diện", "size": 12.0, "color": "#000000", "family": "sans",
            "bold": False, "italic": False})
        assert tab.annot_controller.edit_content_at(tab.viewer, 0, fitz.Point(100, 97))
        assert "Đã sửa trong giao diện" in tab.reader.doc[0].get_text()
        assert tab.reader.has_unsaved_changes
        assert tab.annot_controller.undo()
        assert "Dong mot trang 1" in tab.reader.doc[0].get_text()
        assert not tab.annot_controller.edit_content_at(tab.viewer, 0, fitz.Point(500, 700))  # chỗ trống

        # Ảnh: menu Thay / Xoá
        tab.reader.doc[0].insert_image(fitz.Rect(300, 300, 360, 360), stream=_png_bytes())
        tab.reader.invalidate_all()
        monkeypatch.setattr(type(tab.annot_controller), "_choose_image_action", lambda self, viewer: "delete")
        assert tab.annot_controller.edit_content_at(tab.viewer, 0, fitz.Point(330, 330))
        assert tab.reader.doc[0].get_pixmap(alpha=False).pixel(330, 330)[:3] == (255, 255, 255)

        # Đầu/chân trang: Thêm → Cập nhật → Gỡ, mỗi bước một lần Hoàn tác
        from qtpdfpro.ui import page_edit_dialogs as ped

        monkeypatch.setattr(ped.HeaderFooterDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
        hf_text = {"v": "CU {page}"}
        monkeypatch.setattr(ped.HeaderFooterDialog, "values", lambda self: {
            "header_center": hf_text["v"], "font_size": 10.0, "font_family": "serif", "color": "#111827",
            "margin_mm": 12.0, "skip_first": False, "pages_spec": ""})
        tab._on_edit_sidebar_action("header_footer")
        assert "CU 1" in tab.reader.doc[0].get_text()
        hf_text["v"] = "MOI {page}"
        tab._on_edit_sidebar_action("header_footer_update")
        text = tab.reader.doc[0].get_text()
        assert "MOI 1" in text and "CU 1" not in text
        tab._on_edit_sidebar_action("header_footer_remove")
        assert "MOI 1" not in tab.reader.doc[0].get_text()
        assert tab.annot_controller.undo()
        assert "MOI 1" in tab.reader.doc[0].get_text()

        # Chèn trang từ tệp, thay trang, đảo thứ tự, nhãn trang
        monkeypatch.setattr(ced.InsertPagesDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(ced.InsertPagesDialog, "values",
                            lambda self: {"src": str(other), "pages_spec": "", "at": 1})
        win.run_command("insert_pages_file")
        assert tab.reader.page_count == 5 and tab.thumb_list.count() == 5
        monkeypatch.setattr(ced.ReplacePagesDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(ced.ReplacePagesDialog, "values",
                            lambda self: {"target_spec": "5", "src": str(other), "source_spec": "2"})
        win.run_command("replace_pages")
        assert tab.reader.page_count == 5
        win.run_command("reverse_pages")
        assert "Dong mot trang 1" in tab.reader.doc[4].get_text()
        assert tab.annot_controller.undo()
        assert "Dong mot trang 1" in tab.reader.doc[0].get_text()
        monkeypatch.setattr(ced.PageLabelsDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
        monkeypatch.setattr(ced.PageLabelsDialog, "values",
                            lambda self: {"rules": [ce.PageLabelRule(1, "R")]})
        win.run_command("page_labels")
        assert ce.page_labels(tab.reader.doc)[:3] == ["I", "II", "III"]

        # Gỡ khi không có gì → báo thông tin (không lỗi)
        assert tab.remove_stamp_layer("bates") == 0

        # Lưu Ctrl+S rồi đọc lại trên đĩa
        win.action_save()
        with fitz.open(str(pdf)) as saved:
            assert saved.page_count == 5
            assert ce.page_labels(saved)[0] == "I"
            assert "MOI 1" in saved[0].get_text()
    finally:
        _close(win)


def test_ui_dialogs_build(tmp_path: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from qtpdfpro.ui import content_edit_dialogs as ced

    QApplication.instance() or QApplication([])
    doc = fitz.open(str(_make_pdf(tmp_path / "x.pdf", pages=4)))
    line = ce.text_line_at(doc[0], (100, 97))
    dlg = ced.EditTextLineDialog(line)
    assert dlg.values()["new_text"] == "Dong mot trang 1" and dlg.values()["family"] == "sans"
    labels = ced.PageLabelsDialog(4, [ce.PageLabelRule(1, "r"), ce.PageLabelRule(3, "D")])
    assert [r.style for r in labels.rules()] == ["r", "D"]
    assert "i, ii, 1, 2" in labels.lbl_preview.text()
    ins = ced.InsertPagesDialog(4, 2)
    ins.set_source(str(tmp_path / "x.pdf"))
    assert ins.values()["at"] == 2 and ins.source_pages == 4
    rep = ced.ReplacePagesDialog(4, 3)
    assert rep.values()["target_spec"] == "3"
    bf = ced.BatesFilesDialog(files=[str(tmp_path / "x.pdf")])
    v = bf.values()
    assert v["files"] == [str(tmp_path / "x.pdf")] and "pages_spec" not in v
    for d in (dlg, labels, ins, rep, bf):
        d.deleteLater()
