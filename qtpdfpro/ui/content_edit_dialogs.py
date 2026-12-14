"""Hộp thoại cho «Chỉnh sửa PDF» mở rộng (học từ PdfCraft): sửa dòng chữ có sẵn, chèn / thay trang từ tệp khác,
nhãn trang, đánh số Bates nhiều tệp. Lõi ở `qtpdfpro/core/content_edit.py`.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Sequence

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from qtpdfpro.core import content_edit as ce
from qtpdfpro.ui.page_edit_dialogs import BatesDialog, _color_btn_style


def _buttons(dlg: QDialog, ok_text: str = "Áp dụng") -> QDialogButtonBox:
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
    buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Huỷ")
    buttons.accepted.connect(dlg.accept)
    buttons.rejected.connect(dlg.reject)
    return buttons


class EditTextLineDialog(QDialog):
    """Sửa một dòng chữ có sẵn trên trang (nội dung, cỡ, màu, phông, đậm / nghiêng)."""

    FAMILIES = (("serif", "Times New Roman"), ("sans", "Arial"), ("mono", "Courier New"))

    def __init__(self, line: ce.TextLine, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sửa dòng chữ")
        self.setMinimumWidth(480)
        self.line = line
        self._color = line.color

        root = QVBoxLayout(self)
        hint = QLabel(f"Phông gốc: <b>{line.font or '—'}</b> · {line.size:g} pt. "
                      "Chữ mới đặt đúng chỗ dòng cũ, dùng phông Windows gần nhất. Để trống = xoá dòng.")
        hint.setWordWrap(True)
        hint.setObjectName("dialogHint")
        root.addWidget(hint)

        form = QFormLayout()
        self.ed_text = QLineEdit(line.text)
        self.ed_text.selectAll()
        self.combo_family = QComboBox()
        for key, label in self.FAMILIES:
            self.combo_family.addItem(label, key)
        self.combo_family.setCurrentIndex(max(0, self.combo_family.findData(line.family)))
        self.spin_size = QDoubleSpinBox()
        self.spin_size.setRange(2.0, 300.0)
        self.spin_size.setDecimals(1)
        self.spin_size.setSuffix(" pt")
        self.spin_size.setValue(line.size)
        self.chk_bold = QCheckBox("Đậm")
        self.chk_bold.setChecked(line.bold)
        self.chk_italic = QCheckBox("Nghiêng")
        self.chk_italic.setChecked(line.italic)
        style_row = QHBoxLayout()
        style_row.addWidget(self.chk_bold)
        style_row.addWidget(self.chk_italic)
        style_row.addStretch(1)
        self.btn_color = QPushButton(self._color)
        self.btn_color.setStyleSheet(_color_btn_style(self._color))
        self.btn_color.clicked.connect(self._pick_color)

        form.addRow("Nội dung:", self.ed_text)
        form.addRow("Phông chữ:", self.combo_family)
        form.addRow("Cỡ chữ:", self.spin_size)
        form.addRow("Kiểu:", style_row)
        form.addRow("Màu chữ:", self.btn_color)
        root.addLayout(form)
        root.addWidget(_buttons(self, "Thay chữ"))

    def _pick_color(self) -> None:
        c = QColorDialog.getColor(QColor(self._color), self, "Chọn màu chữ")
        if c.isValid():
            self._color = c.name().upper()
            self.btn_color.setText(self._color)
            self.btn_color.setStyleSheet(_color_btn_style(self._color))

    def values(self) -> dict:
        return {
            "new_text": self.ed_text.text(),
            "size": float(self.spin_size.value()),
            "color": self._color,
            "family": str(self.combo_family.currentData()),
            "bold": self.chk_bold.isChecked(),
            "italic": self.chk_italic.isChecked(),
        }


class _SourcePdfMixin:
    """Ô chọn tệp PDF nguồn + đếm số trang."""

    def _build_source_row(self, form: QFormLayout) -> None:
        self.source_path = ""
        self.source_pages = 0
        row = QHBoxLayout()
        self.ed_source = QLineEdit()
        self.ed_source.setReadOnly(True)
        self.ed_source.setPlaceholderText("Chọn tệp PDF nguồn…")
        btn = QPushButton("Chọn tệp…")
        btn.clicked.connect(self._pick_source)
        row.addWidget(self.ed_source, 1)
        row.addWidget(btn)
        form.addRow("Tệp nguồn:", row)
        self.lbl_source = QLabel("")
        self.lbl_source.setObjectName("dialogHint")
        form.addRow("", self.lbl_source)

    def _pick_source(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Chọn tệp PDF nguồn", "", "Tệp PDF (*.pdf)")
        if path:
            self.set_source(path)

    def set_source(self, path: str) -> None:
        import fitz

        self.source_path = path
        self.ed_source.setText(path)
        try:
            with fitz.open(path) as d:
                self.source_pages = d.page_count
            self.lbl_source.setText(f"{self.source_pages} trang")
        except Exception as exc:  # tệp hỏng / có mật khẩu
            self.source_pages = 0
            self.lbl_source.setText(f"Không mở được: {exc}")


class InsertPagesDialog(_SourcePdfMixin, QDialog):
    """Chèn trang từ tệp PDF khác: chọn tệp, trang nguồn, vị trí (trước / sau trang hiện tại, đầu, cuối)."""

    def __init__(self, page_count: int, current_1based: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chèn trang từ tệp PDF")
        self.setMinimumWidth(480)
        self.page_count = page_count
        root = QVBoxLayout(self)
        form = QFormLayout()
        self._build_source_row(form)
        self.ed_pages = QLineEdit()
        self.ed_pages.setPlaceholderText("Tất cả — hoặc vd 1-3,5")
        form.addRow("Trang nguồn:", self.ed_pages)
        self.combo_where = QComboBox()
        self.combo_where.addItem(f"Sau trang hiện tại ({current_1based})", "after")
        self.combo_where.addItem(f"Trước trang hiện tại ({current_1based})", "before")
        self.combo_where.addItem("Đầu tài liệu", "start")
        self.combo_where.addItem("Cuối tài liệu", "end")
        form.addRow("Vị trí chèn:", self.combo_where)
        root.addLayout(form)
        root.addWidget(_buttons(self, "Chèn"))
        self.current_1based = current_1based

    def accept(self) -> None:  # noqa: D401 - Qt
        if not self.source_path:
            self.lbl_source.setText("Hãy chọn tệp PDF nguồn.")
            return
        super().accept()

    def values(self) -> dict:
        where = self.combo_where.currentData()
        cur0 = self.current_1based - 1
        at = {"after": cur0 + 1, "before": cur0, "start": 0, "end": -1}[where]
        return {"src": self.source_path, "pages_spec": self.ed_pages.text().strip(), "at": at}


class ReplacePagesDialog(_SourcePdfMixin, QDialog):
    """Thay các trang của tài liệu bằng trang của tệp PDF khác."""

    def __init__(self, page_count: int, current_1based: int, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Thay trang")
        self.setMinimumWidth(480)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.ed_targets = QLineEdit(str(current_1based))
        self.ed_targets.setPlaceholderText(f"vd 2 hoặc 3-5 (1–{page_count})")
        form.addRow("Thay các trang:", self.ed_targets)
        self._build_source_row(form)
        self.ed_src_pages = QLineEdit()
        self.ed_src_pages.setPlaceholderText("Mặc định: các trang đầu, đủ số lượng")
        form.addRow("Bằng trang nguồn:", self.ed_src_pages)
        root.addLayout(form)
        root.addWidget(_buttons(self, "Thay trang"))

    def accept(self) -> None:  # noqa: D401 - Qt
        if not self.source_path:
            self.lbl_source.setText("Hãy chọn tệp PDF nguồn.")
            return
        super().accept()

    def values(self) -> dict:
        return {"target_spec": self.ed_targets.text().strip(), "src": self.source_path,
                "source_spec": self.ed_src_pages.text().strip()}


class PageLabelsDialog(QDialog):
    """Nhãn trang: bảng quy tắc (từ trang · kiểu số · tiền tố · số đầu) + xem trước nhãn vài trang đầu."""

    def __init__(self, page_count: int, rules: Sequence[ce.PageLabelRule], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Nhãn trang")
        self.setMinimumWidth(560)
        self.page_count = page_count
        root = QVBoxLayout(self)
        hint = QLabel("Nhãn trang là số hiển thị trong trình đọc (vd phần mở đầu i, ii, iii rồi nội dung 1, 2, 3) — "
                      "không in lên trang. Mỗi dòng áp dụng từ trang đó tới trước dòng kế tiếp.")
        hint.setWordWrap(True)
        hint.setObjectName("dialogHint")
        root.addWidget(hint)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Từ trang", "Kiểu số", "Tiền tố", "Số đầu"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        root.addWidget(self.table, 1)
        for r in rules or [ce.PageLabelRule()]:
            self.add_rule(r)

        row = QHBoxLayout()
        btn_add = QPushButton("Thêm dòng")
        btn_add.clicked.connect(lambda: self.add_rule(ce.PageLabelRule(min(page_count, self._next_start()), "D")))
        btn_del = QPushButton("Xoá dòng")
        btn_del.clicked.connect(self._remove_selected)
        btn_clear = QPushButton("Bỏ nhãn (1, 2, 3…)")
        btn_clear.clicked.connect(lambda: self.table.setRowCount(0) or self._update_preview())
        row.addWidget(btn_add)
        row.addWidget(btn_del)
        row.addStretch(1)
        row.addWidget(btn_clear)
        root.addLayout(row)
        self.lbl_preview = QLabel()
        self.lbl_preview.setWordWrap(True)
        root.addWidget(self.lbl_preview)
        root.addWidget(_buttons(self))
        self._update_preview()

    def _next_start(self) -> int:
        starts = [r.start_page for r in self.rules()]
        return (max(starts) + 1) if starts else 1

    def add_rule(self, rule: ce.PageLabelRule) -> None:
        i = self.table.rowCount()
        self.table.insertRow(i)
        spin = QSpinBox()
        spin.setRange(1, max(1, self.page_count))
        spin.setValue(max(1, min(self.page_count, rule.start_page)))
        combo = QComboBox()
        for key, label in ce.LABEL_STYLES:
            combo.addItem(label, key)
        combo.setCurrentIndex(max(0, combo.findData(rule.style)))
        first = QSpinBox()
        first.setRange(1, 999999)
        first.setValue(max(1, rule.first_number))
        self.table.setCellWidget(i, 0, spin)
        self.table.setCellWidget(i, 1, combo)
        self.table.setItem(i, 2, QTableWidgetItem(rule.prefix))
        self.table.setCellWidget(i, 3, first)
        spin.valueChanged.connect(self._update_preview)
        combo.currentIndexChanged.connect(self._update_preview)
        first.valueChanged.connect(self._update_preview)
        self.table.itemChanged.connect(self._update_preview)
        self._update_preview()

    def _remove_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        if not rows and self.table.rowCount():
            rows = [self.table.rowCount() - 1]
        for r in rows:
            self.table.removeRow(r)
        self._update_preview()

    def rules(self) -> List[ce.PageLabelRule]:
        out = []
        for i in range(self.table.rowCount()):
            spin, combo, first = (self.table.cellWidget(i, c) for c in (0, 1, 3))
            item = self.table.item(i, 2)
            if spin is None or combo is None or first is None:
                continue
            out.append(ce.PageLabelRule(spin.value(), str(combo.currentData()), item.text() if item else "",
                                        first.value()))
        return out

    def _update_preview(self, *_args) -> None:
        if not hasattr(self, "lbl_preview"):
            return
        import fitz

        rules = self.rules()
        n = min(self.page_count, 12)
        if not rules:
            labels = [str(i + 1) for i in range(n)]
        else:
            tmp = fitz.open()
            try:
                for _ in range(self.page_count):
                    tmp.new_page(width=10, height=10)
                ce.set_page_labels(tmp, rules)
                labels = ce.page_labels(tmp)[:n]
            except ce.ContentEditError as exc:
                self.lbl_preview.setText(f"⚠ {exc}")
                return
            finally:
                tmp.close()
        more = " …" if self.page_count > n else ""
        self.lbl_preview.setText("Xem trước: " + ", ".join(labels) + more)

    def values(self) -> dict:
        return {"rules": self.rules()}


class BatesFilesDialog(BatesDialog):
    """Đánh số Bates liên tục qua nhiều tệp: danh sách tệp (theo thứ tự) + thư mục lưu + tuỳ chọn Bates."""

    def __init__(self, parent: Optional[QWidget] = None, files: Sequence[str] = ()) -> None:
        super().__init__(0, parent)
        self.setWindowTitle("Đánh số Bates nhiều tệp")
        self.ed_pages.setVisible(False)
        lay = self.layout()
        box = QVBoxLayout()
        box.addWidget(QLabel("Các tệp PDF (đánh số nối tiếp theo thứ tự):"))
        self.list_files = QListWidget()
        self.list_files.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.list_files.setMinimumHeight(110)
        box.addWidget(self.list_files)
        row = QHBoxLayout()
        b_add = QPushButton("Thêm tệp…")
        b_add.clicked.connect(self._add_files)
        b_del = QPushButton("Bỏ tệp")
        b_del.clicked.connect(lambda: [self.list_files.takeItem(self.list_files.row(i))
                                       for i in self.list_files.selectedItems()])
        row.addWidget(b_add)
        row.addWidget(b_del)
        row.addStretch(1)
        box.addLayout(row)
        out_row = QHBoxLayout()
        self.ed_out = QLineEdit()
        self.ed_out.setPlaceholderText("Trống = lưu cạnh từng tệp gốc (hậu tố _bates)")
        b_out = QPushButton("Thư mục…")
        b_out.clicked.connect(self._pick_out)
        out_row.addWidget(QLabel("Lưu vào:"))
        out_row.addWidget(self.ed_out, 1)
        out_row.addWidget(b_out)
        box.addLayout(out_row)
        lay.insertLayout(0, box)
        for f in files:
            self.list_files.addItem(f)

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Chọn các tệp PDF", "", "Tệp PDF (*.pdf)")
        for p in paths:
            self.list_files.addItem(p)

    def _pick_out(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu")
        if d:
            self.ed_out.setText(d)

    def files(self) -> List[str]:
        return [self.list_files.item(i).text() for i in range(self.list_files.count())]

    def values(self) -> dict:
        vals = super().values()
        vals.pop("pages_spec", None)
        vals["files"] = self.files()
        vals["out_dir"] = self.ed_out.text().strip() or None
        return vals
