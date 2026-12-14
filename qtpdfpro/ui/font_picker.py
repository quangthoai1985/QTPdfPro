"""Ô chọn phông chữ dùng chung: Arial / Times New Roman / Courier New đứng đầu, sau đó mọi phông Windows đủ chữ
tiếng Việt (`core/system_fonts.py`), mỗi mục vẽ bằng chính phông đó, gõ để tìm (khớp một phần, không phân biệt
hoa thường).

Danh mục phông quét ở luồng nền lần đầu (`FontCatalog`) — trong lúc chờ ô vẫn chọn được 3 phông quen thuộc.
Giá trị của ô là khoá họ phông như `AnnotStyle.font_family`: `sans` / `serif` / `mono` hoặc tên họ phông.
"""

from __future__ import annotations

import threading
from typing import List, Optional

from PySide6.QtCore import QObject, QSignalBlocker, QStringListModel, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QComboBox, QCompleter, QStyledItemDelegate, QStyleOptionViewItem, QWidget

from qtpdfpro.core import system_fonts

LOADING_TEXT = "Đang tải danh sách phông…"


class FontCatalog(QObject):
    """Danh mục phông đủ chữ tiếng Việt, quét một lần ở luồng nền (luồng Python daemon — không giữ ứng dụng
    khi thoát). `ready` phát trên luồng giao diện khi xong."""

    ready = Signal()
    _instance: Optional["FontCatalog"] = None

    def __init__(self) -> None:
        super().__init__()
        self._families: Optional[List[str]] = None
        self._source = None  # danh mục (`system_fonts.peek_families()`) đã dựng `_families`
        self._thread: Optional[threading.Thread] = None
        self._done.connect(self._on_done, Qt.ConnectionType.QueuedConnection)

    _done = Signal(object)

    @classmethod
    def instance(cls) -> "FontCatalog":
        if cls._instance is None:
            cls._instance = FontCatalog()
        return cls._instance

    @property
    def loaded(self) -> bool:
        return self.families() is not None

    def families(self) -> Optional[List[str]]:
        """Tên các họ phông đủ chữ Việt (đã xếp), None khi chưa quét xong. Theo danh mục của thư mục phông hiện
        hành (`QT_PDF_PRO_FONT_DIR` đổi khi test → danh sách đổi theo)."""
        fams = system_fonts.peek_families()
        if fams is None:
            return None
        if fams is not self._source:
            self._source = fams
            self._families = system_fonts.vietnamese_families(fams)
        return self._families

    def ensure_loaded(self) -> None:
        if self.families() is not None or (self._thread is not None and self._thread.is_alive()):
            return

        def work() -> None:
            try:
                system_fonts.families()
            except Exception:
                pass
            try:
                self._done.emit(None)
            except RuntimeError:
                pass  # ứng dụng đã thoát

        self._thread = threading.Thread(target=work, name="QTPdfPro-fonts", daemon=True)
        self._thread.start()

    def wait(self, timeout: float = 120.0) -> bool:
        """Chờ quét xong (test). Trả True nếu đã có danh mục."""
        if self._thread is not None:
            self._thread.join(timeout)
        return self.families() is not None

    def _on_done(self, _unused=None) -> None:
        self.ready.emit()


class _FontPreviewDelegate(QStyledItemDelegate):
    """Vẽ mỗi mục bằng chính phông của nó — chỉ lúc vẽ mục đang hiện. (Gán `FontRole` cho cả ~500 mục làm Qt nạp
    mọi phông khi dựng bố cục: mở một tệp PDF chậm thêm hơn 10 giây.)"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._fonts: dict = {}

    def paint(self, painter, option, index) -> None:
        family = index.data(Qt.ItemDataRole.UserRole)
        if family:
            name = system_fonts.display_name(str(family))
            font = self._fonts.get(name)
            if font is None:
                font = QFont(option.font)
                font.setFamilies([name, option.font.family()])
                self._fonts[name] = font
            opt = QStyleOptionViewItem(option)
            opt.font = font
            super().paint(painter, opt, index)
            return
        super().paint(painter, option, index)


class FontComboBox(QComboBox):
    """Ô chọn phông: `family()` / `set_family(khoá)`; tín hiệu `familyChanged(khoá)` khi người dùng đổi."""

    familyChanged = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None, family: str = "sans") -> None:
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setMaxVisibleItems(18)
        self.setMinimumContentsLength(14)
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setToolTip("Phông chữ — gõ tên để tìm; danh sách gồm mọi phông Windows có đủ chữ tiếng Việt")
        self._completer_model = QStringListModel(self)
        comp = QCompleter(self._completer_model, self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        comp.activated[str].connect(self._on_completer)
        self.setCompleter(comp)
        self._current = system_fonts.alias_key(family or "sans")
        self.view().setItemDelegate(_FontPreviewDelegate(self.view()))
        self.view().setUniformItemSizes(True)
        self.view().setMinimumWidth(280)  # danh sách rộng hơn ô để tên phông dài không bị cắt
        self._populate()
        self.activated.connect(self._on_activated)
        self.lineEdit().editingFinished.connect(self._on_edit_finished)
        catalog = FontCatalog.instance()
        catalog.ready.connect(self._populate)
        catalog.ensure_loaded()

    # ─── dữ liệu ──────────────────────────────────────────────────────────

    def family(self) -> str:
        return self._current

    def currentData(self, role: int = Qt.ItemDataRole.UserRole):  # noqa: N802 — giữ API QComboBox cũ
        if role == Qt.ItemDataRole.UserRole:
            return self._current
        return super().currentData(role)

    def set_family(self, family: str) -> None:
        """Chọn họ phông (không phát `familyChanged`); họ chưa có trong danh sách thì thêm vào cuối nhóm đầu."""
        key = system_fonts.alias_key(family or "sans")
        self._current = key
        idx = self.findData(key)
        if idx < 0:
            with QSignalBlocker(self):
                self.insertItem(len(system_fonts.ALIASES), system_fonts.display_name(key), key)
            idx = self.findData(key)
        with QSignalBlocker(self):
            self.setCurrentIndex(idx)

    def item_families(self) -> List[str]:
        return [self.itemData(i) for i in range(self.count()) if self.itemData(i)]

    # ─── dựng danh sách ───────────────────────────────────────────────────

    def _populate(self) -> None:
        names = FontCatalog.instance().families()
        with QSignalBlocker(self):
            self.clear()
            for key, name in system_fonts.ALIASES.items():
                self.addItem(name, key)
            if names is None:
                self.insertSeparator(self.count())
                self.addItem(LOADING_TEXT, "")
                model = self.model()
                item = model.item(self.count() - 1) if hasattr(model, "item") else None
                if item is not None:
                    item.setEnabled(False)
            else:
                others = [n for n in names if system_fonts.alias_key(n) not in system_fonts.ALIASES]
                if others:
                    self.insertSeparator(self.count())
                for n in others:
                    self.addItem(n, n)
        self._completer_model.setStringList(
            [self.itemText(i) for i in range(self.count()) if self.itemData(i)]
        )
        self.set_family(self._current)

    # ─── người dùng chọn ──────────────────────────────────────────────────

    def _commit(self, key: str) -> None:
        if not key:
            self.set_family(self._current)
            return
        changed = key != self._current
        self.set_family(key)
        if changed:
            self.familyChanged.emit(self._current)

    def _on_activated(self, index: int) -> None:
        self._commit(self.itemData(index) or "")

    def _on_completer(self, text: str) -> None:
        self._commit(self._key_for_text(text))

    def _key_for_text(self, text: str) -> str:
        text = (text or "").strip()
        for i in range(self.count()):
            if self.itemData(i) and self.itemText(i).casefold() == text.casefold():
                return self.itemData(i)
        return ""

    def _on_edit_finished(self) -> None:
        key = self._key_for_text(self.lineEdit().text())
        if key:
            self._commit(key)
        else:  # gõ tên không có → trả lại phông đang chọn
            self.set_family(self._current)
