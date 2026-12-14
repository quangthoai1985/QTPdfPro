"""Kiểm thử chọn phông Windows tuỳ ý (`core/system_fonts.py`, `ui/font_picker.py`):

- Quét thư mục phông (đọc tên họ / kiểu / bảng cmap thô), lưu đệm theo (kích thước, thời điểm sửa), nhóm 4 kiểu.
- Chọn tệp cho (họ, đậm, nghiêng), giả lập kiểu thiếu (Tahoma không có nghiêng), đoán họ từ tên phông PDF.
- Chữ đóng (`_TextStamps`), hộp chữ (`build_text_box_appearance`), sửa dòng chữ giữ phông gốc dùng đúng phông chọn.
- CLI `fonts`, `edit-text --font`; ô chọn phông trong giao diện.

Để nhanh & ổn định, test quét một thư mục tạm chỉ gồm vài phông chép từ Windows (`QT_PDF_PRO_FONT_DIR`).
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import fitz  # PyMuPDF
import pytest

from qtpdfpro.cli import main as cli_main
from qtpdfpro.core import annotations as an
from qtpdfpro.core import content_edit as ce
from qtpdfpro.core import system_fonts as sf
from qtpdfpro.core.page_stamp import _TextStamps

WIN_FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
NEEDED = ("arial.ttf", "arialbd.ttf", "times.ttf", "tahoma.ttf", "tahomabd.ttf", "webdings.ttf")
pytestmark = pytest.mark.skipif(not all((WIN_FONTS / n).exists() for n in NEEDED),
                                reason="Cần phông Windows (Arial, Times New Roman, Tahoma, Webdings)")


@pytest.fixture
def font_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    d = tmp_path / "fonts"
    d.mkdir()
    for n in NEEDED:
        shutil.copy2(WIN_FONTS / n, d / n)
    monkeypatch.setenv("QT_PDF_PRO_FONT_DIR", str(d))
    an.system_font_dir.cache_clear()
    an._font_archive.cache_clear()
    an._measure_font.cache_clear()
    yield d
    sf.clear_memo()
    an.system_font_dir.cache_clear()
    an._font_archive.cache_clear()
    an._measure_font.cache_clear()


def _pdf_fonts(doc: fitz.Document) -> str:
    names = []
    for page in doc:
        names += [f[3] for f in page.get_fonts(full=True)]
    for xref in range(1, doc.xref_length()):  # cả phông trong Form XObject
        t = doc.xref_get_key(xref, "BaseFont")
        if t[0] == "name":
            names.append(t[1])
    return " ".join(names)


# ─── Lõi ──────────────────────────────────────────────────────────────────


def test_scan_groups_styles_and_detects_vietnamese(font_dir: Path, monkeypatch) -> None:
    fams = sf.families()
    assert {"Arial", "Times New Roman", "Tahoma", "Webdings"} <= set(fams)
    assert fams["Arial"].styles() == ["", "b"] and fams["Tahoma"].styles() == ["", "b"]
    assert fams["Tahoma"].vietnamese and not fams["Webdings"].vietnamese
    assert sf.vietnamese_families() == ["Arial", "Tahoma", "Times New Roman"]
    cache = sf._cache_path()
    data = json.loads(cache.read_text(encoding="utf-8"))
    assert data["format"] == sf.CACHE_FORMAT and len(data["files"]) == len(NEEDED)

    # Lần quét sau dùng đệm: không đọc lại tệp nào
    sf.clear_memo()
    monkeypatch.setattr(sf, "read_font_file", lambda p: pytest.fail(f"đọc lại {p}"))
    assert set(sf.families()) == set(fams)
    # Tệp đổi (mtime khác) → chỉ đọc lại tệp đó
    os.utime(font_dir / "tahoma.ttf", (1_000_000_000, 1_000_000_000))
    seen = []
    monkeypatch.setattr(sf, "read_font_file", lambda p: (seen.append(p.name), None)[1])
    sf.clear_memo()
    fams2 = sf.families()
    assert seen == ["tahoma.ttf"] and fams2["Tahoma"].styles() == ["b"]  # tệp «hỏng» bị bỏ


def test_cmap_reader_matches_fonttools(font_dir: Path) -> None:
    from fontTools.ttLib import TTFont

    for n in NEEDED:
        tt = TTFont(str(font_dir / n), lazy=True)
        full = sf.VIETNAMESE_CODEPOINTS.issubset((tt.getBestCmap() or {}).keys())
        assert sf._cmap_has_all(tt.reader["cmap"], sf.VIETNAMESE_CODEPOINTS) == full, n
        assert sf._cmap_has_all(tt.reader["cmap"], frozenset({0x2603})) is False  # ☃ không có
        tt.close()


def test_resolve_face_fake_styles_and_pdf_names(font_dir: Path) -> None:
    sf.families()
    face = sf.resolve_face("Tahoma", bold=True, italic=True)
    assert Path(face.path).name == "tahomabd.ttf" and not face.fake_bold and face.fake_italic
    face = sf.resolve_face("tahoma", italic=True)  # không phân biệt hoa thường
    assert Path(face.path).name == "tahoma.ttf" and face.fake_italic
    face = sf.resolve_face("sans", bold=True)  # khoá cũ
    assert Path(face.path).name == "arialbd.ttf" and not face.fake_bold
    face = sf.resolve_face("Times New Roman", bold=True)  # timesbd.ttf không chép vào thư mục tạm → giả đậm
    assert Path(face.path).name == "times.ttf" and face.fake_bold
    assert sf.resolve_face("Không Có Phông") is None
    assert sf.alias_key("Arial") == "sans" and sf.display_name("mono") == "Courier New"
    assert sf.family_for_pdf_font("ABCDEF+TimesNewRomanPSMT") == "serif"
    assert sf.family_for_pdf_font("Arial-BoldMT") == "sans"
    assert sf.family_for_pdf_font("BCDEFG+Tahoma-Bold") == "Tahoma"
    assert sf.family_for_pdf_font(".VnTime") is None
    assert sf.missing_characters("Tahoma", "Tiếng Việt ☃") == "☃"
    assert [it["family"] for it in sf.font_list()] == ["Arial", "Tahoma", "Times New Roman"]


def test_text_stamps_and_text_box_use_chosen_font(font_dir: Path) -> None:
    sf.families()
    doc = fitz.open()
    page = doc.new_page()
    st = _TextStamps("Tahoma", False, 14, "#C00000", 1.0, italic=True)  # nghiêng giả lập
    assert st.fake_italic and not st.fake_bold
    label = st.add("Tiếng Việt ẵẫỗữ")
    st.finish()
    st.place(page, label, fitz.Point(200, 100))
    st.close()
    assert "Tiếng Việt ẵẫỗữ" in page.get_text()
    assert "Tahoma" in _pdf_fonts(doc)

    # Họ chưa cài → Arial, không lỗi
    st = _TextStamps("Phông Không Có", True, 12, "#000000")
    assert Path(st.fontfile).name == "arialbd.ttf"
    st.close()

    # Hộp chữ: Tahoma đậm (tệp thật) và Tahoma nghiêng (giả lập: ma trận chữ bị trượt)
    style = an.AnnotStyle(color="#000000", text_color="#000000", font_family="Tahoma", font_size=12, italic=True)
    tmp, _w, _h = an.build_text_box_appearance("Hộp chữ Tahoma", 200, style)
    streams = b"".join(tmp.xref_stream(x) or b"" for x in range(1, tmp.xref_length()) if tmp.xref_is_stream(x)
                       and b"BT" in (tmp.xref_stream(x) or b""))
    assert b"1 0 0.21 -1" in streams  # Tm «1 0 0 -1 …» trượt thành «1 0 0.21 -1 …»
    assert "Tahoma" in _pdf_fonts(tmp) and "Hộp chữ Tahoma" in tmp[0].get_text().replace("\xa0", " ")
    style.italic, style.bold = False, True
    tmp2, _w, _h = an.build_text_box_appearance("Đậm thật", 200, style)
    assert "Tahoma" in _pdf_fonts(tmp2)
    assert b"2 Tr" not in b"".join(tmp2.xref_stream(x) or b"" for x in range(1, tmp2.xref_length())
                                   if tmp2.xref_is_stream(x))

    # Text box vào trang thật qua phiên chỉnh sửa vẫn đúng phông
    sess_doc = fitz.open()
    sess_doc.new_page()
    annot = an.add_text_box(sess_doc[0], fitz.Rect(50, 50, 250, 90), "Chú thích Tahoma", style)
    assert annot is not None and "Tahoma" in _pdf_fonts(sess_doc)


def test_replace_text_line_keeps_installed_original_font(font_dir: Path, tmp_path: Path) -> None:
    sf.families()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "Dòng chữ Tahoma gốc", fontsize=13, fontname="Tahoma",
                     fontfile=str(font_dir / "tahoma.ttf"))
    page.insert_text((72, 140), "Dòng Arial", fontsize=12, fontname="helv")
    line = ce.text_line_at(doc[0], (100, 96))
    assert line.family == "Tahoma"
    ce.replace_text_line(doc, line, "Đã sửa, giữ phông Tahoma")
    assert "Đã sửa, giữ phông Tahoma" in doc[0].get_text()
    # Chọn phông khác hẳn
    line2 = ce.text_line_at(doc[0], (90, 137))
    assert line2.family == "sans"
    ce.replace_text_line(doc, line2, "Đổi sang Times", family="Times New Roman")
    assert "Times" in _pdf_fonts(doc)


def test_cli_fonts_and_edit_text_font(font_dir: Path, tmp_path: Path, capsys) -> None:
    assert cli_main(["fonts", "--json"]) == 0
    items = json.loads(capsys.readouterr().out)
    assert [it["family"] for it in items] == ["Arial", "Tahoma", "Times New Roman"]
    assert items[0]["key"] == "sans"
    assert cli_main(["fonts", "--all", "--json"]) == 0
    assert "Webdings" in [it["family"] for it in json.loads(capsys.readouterr().out)]
    assert cli_main(["fonts", "--check", "Tahoma", "--text", "Việt ☃", "--json"]) == 0
    info = json.loads(capsys.readouterr().out)
    assert info["missing"] == "☃" and info["faces"]["i"]["fake_italic"]
    assert cli_main(["fonts", "--check", "Phông Lạ"]) == 1
    capsys.readouterr()

    src = tmp_path / "in.pdf"
    d = fitz.open()
    d.new_page().insert_text((72, 100), "Số 125/QĐ", fontsize=12)
    d.save(str(src))
    out = tmp_path / "out.pdf"
    assert cli_main(["edit-text", str(src), "-o", str(out), "--find", "125", "--replace", "999",
                     "--font", "Tahoma"]) == 0
    with fitz.open(str(out)) as r:
        assert "999" in r[0].get_text() and "Tahoma" in _pdf_fonts(r)

    hf = tmp_path / "hf.pdf"
    assert cli_main(["header-footer", str(src), "-o", str(hf), "--top-center", "Đầu trang", "--font", "Tahoma"]) == 0
    with fitz.open(str(hf)) as r:
        assert "Tahoma" in _pdf_fonts(r)


# ─── Giao diện ────────────────────────────────────────────────────────────


def test_font_combo_box(font_dir: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from qtpdfpro.ui.font_picker import LOADING_TEXT, FontCatalog, FontComboBox

    app = QApplication.instance() or QApplication([])
    sf.clear_memo()
    combo = FontComboBox(family="serif")
    assert FontCatalog.instance().wait(60)
    for _ in range(5):
        app.processEvents()
    assert combo.item_families() == ["sans", "serif", "mono", "Tahoma"]  # 3 phông quen + phông đủ chữ Việt
    assert LOADING_TEXT not in [combo.itemText(i) for i in range(combo.count())]
    assert combo.family() == "serif" and combo.currentText() == "Times New Roman"

    got = []
    combo.familyChanged.connect(got.append)
    combo.lineEdit().setText("tahoma")
    combo.lineEdit().editingFinished.emit()
    assert combo.family() == "Tahoma" and got == ["Tahoma"] and combo.currentData() == "Tahoma"
    combo.lineEdit().setText("không có phông này")
    combo.lineEdit().editingFinished.emit()
    assert combo.family() == "Tahoma" and combo.currentText() == "Tahoma" and got == ["Tahoma"]
    combo.set_family("Calibri Chưa Cài")  # kiểu đã lưu từ máy khác: vẫn hiện, không phát tín hiệu
    assert combo.family() == "Calibri Chưa Cài" and got == ["Tahoma"]
    idx = combo.findData("sans")
    combo.activated.emit(idx)
    assert got == ["Tahoma", "sans"]
    combo.deleteLater()


def test_edit_toolbar_and_dialogs_use_font_combo(font_dir: Path, tmp_path: Path, monkeypatch) -> None:
    from PySide6.QtWidgets import QApplication

    from qtpdfpro.core.settings import AppSettings
    from qtpdfpro.ui import page_edit_dialogs as ped
    from qtpdfpro.ui.content_edit_dialogs import EditTextLineDialog
    from qtpdfpro.ui.font_picker import FontCatalog, FontComboBox
    from qtpdfpro.ui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    sf.families()
    FontCatalog.instance().wait(60)
    pdf = tmp_path / "a.pdf"
    d = fitz.open()
    d.new_page().insert_text((72, 100), "Xin chào", fontsize=12)
    d.save(str(pdf))
    win = MainWindow(settings=AppSettings())
    win.resize(1400, 900)
    win.show()
    try:
        tab = win.open_pdf_path(pdf)
        app.processEvents()
        win.set_function_tab("edit")
        win.run_command("annot.text")
        app.processEvents()
        bar = tab.edit_toolbar
        assert isinstance(bar.font_combo, FontComboBox) and bar.font_combo.isVisibleTo(bar)
        assert "Tahoma" in bar.font_combo.item_families()
        bar.font_combo.set_family("Tahoma")
        bar.font_combo.familyChanged.emit("Tahoma")
        assert tab.annot_controller.style("text").font_family == "Tahoma"

        dlg = ped.HeaderFooterDialog(1, tab)
        dlg.combo_font.set_family("Tahoma")
        assert dlg.values()["font_family"] == "Tahoma"
        dlg.deleteLater()

        line = ce.text_line_at(tab.reader.doc[0], (90, 97))
        edlg = EditTextLineDialog(line)
        edlg.combo_family.set_family("Tahoma")
        assert edlg.values()["family"] == "Tahoma"
        edlg.deleteLater()
    finally:
        for i in range(win.doc_tabs.count()):
            win.doc_tabs.widget(i).reader._edit_session = None
        win.close()
