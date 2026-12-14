"""Cửa sổ chính và Tab đọc tài liệu PDF của QT PDF Pro (bố cục lấy cảm hứng từ PdfCraft)."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Callable, List, Optional

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QColor,
    QDesktopServices,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStatusBar,
    QTabWidget,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from qtpdfpro import __app_name__, __github_repo__, __version__
from qtpdfpro.core import content_edit, fill_sign, page_edit, page_stamp, stamp_layers
from qtpdfpro.core.converter import is_admin_document
from qtpdfpro.core.ocr_layer import CachedOcrEngine
from qtpdfpro.core.page_ops import parse_page_selection
from qtpdfpro.core.reader import PDFDocumentReader, SearchHit
from qtpdfpro.core.settings import AppSettings
from qtpdfpro.core.word_com_bridge import is_ms_word_available
from qtpdfpro.ui.annotation_tools import (
    TOOL_BY_KEY,
    AnnotationController,
    AnnotationListPanel,
    EditToolbar,
    FlowLayout,
)
from qtpdfpro.ui.batch_dialog import BatchConvertDialog
from qtpdfpro.ui.command_palette import SEARCH_IN_DOCUMENT_KEY, CommandPaletteDialog
from qtpdfpro.ui.content_edit_dialogs import (
    BatesFilesDialog,
    InsertPagesDialog,
    PageLabelsDialog,
    ReplacePagesDialog,
)
from qtpdfpro.ui.convert_dialog import ConvertToDocxDialog
from qtpdfpro.ui.dialogs import AboutDialog, DocumentInfoDialog, PageTextDialog
from qtpdfpro.ui.edit_sidebar import EditSidebar
from qtpdfpro.ui.home_page import HomePage
from qtpdfpro.ui.hotbar import FloatingHotbar
from qtpdfpro.ui.nd30_dialog import LayoutVerifyDialog, ND30ReportDialog
from qtpdfpro.ui.ocr_dialog import OcrDialog, OcrModelController
from qtpdfpro.ui.organizer_dialog import PageOrganizerDialog
from qtpdfpro.ui.page_edit_dialogs import (
    BatesDialog,
    CropMarginsDialog,
    EmbedPdfDialog,
    HeaderFooterDialog,
    InsertBlankPageDialog,
    PageBackgroundDialog,
    PageSizeDialog,
)
from qtpdfpro.ui.pdf_canvas import PDFScrollViewer
from qtpdfpro.ui.print_dialog import PrintDialog
from qtpdfpro.ui.scan_dialog import ScanDialog
from qtpdfpro.ui.function_bar import FunctionBar
from qtpdfpro.ui.top_bar import TopBar
from qtpdfpro.ui.signature_dialog import SignatureCreateDialog, SignatureManagerDialog
from qtpdfpro.ui.ocr_layer_service import OcrLayerService, shared_ocr_engine
from qtpdfpro.ui.text_select_tool import TextSelectTool
from qtpdfpro.ui.pdf_tools_dialog import PDF_TOOL_DIALOGS
from qtpdfpro.ui import commands, icons
from qtpdfpro.ui.theme import get_stylesheet, theme_tokens
from qtpdfpro.ui.default_app import DefaultAppController
from qtpdfpro.ui.update_dialog import UpdateController
from qtpdfpro.ui.whats_new_dialog import WhatsNewController

# Ô ảnh thu nhỏ ở ngăn «Trang» (px logic); số ảnh kết xuất mỗi lượt trước khi trả quyền cho vòng lặp sự kiện
THUMB_BOX_W, THUMB_BOX_H = 96, 132
THUMB_BATCH = 4
POINTER_MODES = ("select", "hand")
OPEN_ZOOM_MODES = ("fit_width", "fit_page")  # thu phóng mặc định khi mở PDF (☰ → Cài đặt → Khi mở PDF)  # chuột trái trên khung đọc: chọn chữ (V) | bàn tay kéo cuộn (H)

# Lệnh mà `QAction` tự mang hành vi (bật/tắt hoặc hành động của bộ cập nhật / trình xem mặc định): bấm / phím tắt
# không đi qua `run_command`; `run_command(khoá)` (Ctrl+K…) gọi `QAction.trigger()`.
_ACTION_DRIVEN_COMMANDS = frozenset(
    {"layout_overlay", "check_update", "auto_check_updates", "auto_download_updates", "default_app"})

# Thanh dọc phải: (chú giải, biểu tượng, chỉ số ngăn trong `sidebar_tabs`) — ngăn 3 «Soi bố cục» mở bằng công cụ
# «Soi bố cục» / F8 (không có nút riêng)
RAIL_PANELS: tuple[tuple[str, str, int, str], ...] = (  # (…, khoá lệnh — `commands`)
    ("Trang (ảnh thu nhỏ các trang)", "gallery-vertical-end", 0, "panel_pages"),
    ("Mục lục (Bookmarks)", "list-tree", 1, "panel_toc"),
    ("Tìm kiếm (Ctrl+F)", "search", 2, "find"),
    ("Chú thích (tô sáng, ghi chú, dấu đóng…)", "message-square", 4, "panel_annotations"),
)


class PDFDocumentTab(QWidget):
    """Một tab tài liệu PDF:
    - Giữa: dòng thông báo mảnh tắt được (`notice_bar`) + khung vẽ PDF tốc độ cao (`PDFScrollViewer`); khi chỉnh
      sửa thì thêm hàng kiểu dáng của công cụ đang chọn (`edit_toolbar` / `fill_toolbar`) phía trên khung đọc.
    - Phải: ngăn 5 trang (Trang, Mục lục, Tìm kiếm, Soi bố cục, Chú thích — không có hàng tab chữ) + thanh biểu
      tượng dọc `rail_panel_buttons` là chỗ chuyển ngăn duy nhất.
    Công cụ, đổi trang, thu phóng nằm ở tầng 2 của `MainWindow` (`ui/function_bar.py`).
    """

    modifiedChanged = Signal(bool)
    editModeChanged = Signal(bool)
    statusMessage = Signal(str)
    toolsetChanged = Signal(str)  # "edit" | "fill" khi vào / đổi bộ công cụ chỉnh sửa, "" khi thoát → tầng 2 đổi thẻ
    noticeCommandRequested = Signal(str)  # liên kết của dòng thông báo → MainWindow.run_command(khoá)
    historyChanged = Signal()  # có / hết thao tác để Hoàn tác / Làm lại → MainWindow bật / tắt QAction
    pointerModeRequested = Signal(str)  # "select" | "hand" (phím V/H, nút thanh dọc, menu) → MainWindow áp mọi tab
    saveSearchableRequested = Signal()  # tài liệu ảnh quét → «Lưu thành PDF tìm kiếm được» (MainWindow)
    editCommandRequested = Signal(str)  # hành động từ thanh Chỉnh sửa trái cần cửa sổ chính chạy (ghép, nén, trích…)

    def __init__(
        self,
        reader: PDFDocumentReader,
        settings: AppSettings,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.reader = reader
        self.settings = settings
        self._search_hits: List[SearchHit] = []
        self.is_admin_document = False
        self._last_page_count = reader.page_count

        root_layout = QHBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # ─── Trái: Bảng công cụ Chỉnh sửa kiểu PdfCraft (chỉ hiện khi vào mục Chỉnh sửa) ───
        self.edit_sidebar = EditSidebar(self)
        self.edit_sidebar.setVisible(False)
        self.edit_sidebar.actionTriggered.connect(self._on_edit_sidebar_action)
        self.edit_sidebar.closeRequested.connect(self._on_edit_sidebar_closed)
        root_layout.addWidget(self.edit_sidebar)

        self.splitter = QSplitter(Qt.Orientation.Horizontal, self)
        root_layout.addWidget(self.splitter, 1)

        # ─── Giữa: dòng thông báo mảnh + khung xem PDF ───────────────────────
        center_container = QWidget()
        self.center_container = center_container
        center_container.installEventFilter(self)
        center_layout = QVBoxLayout(center_container)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(self._build_notice_bar())

        self.viewer = PDFScrollViewer(self.reader, self)
        self.viewer.set_canvas_theme(self.settings.theme)
        self.viewer.set_continuous_mode(self.settings.continuous_scroll)
        self.viewer.set_show_layout_overlay(self.settings.show_layout_overlay)
        self.viewer.set_zoom_mode(
            self.settings.default_zoom_mode, self.settings.default_zoom_percent
        )

        # Chế độ chỉnh sửa: bộ điều khiển chú thích + hàng kiểu dáng (nút công cụ ở tầng 2 của MainWindow)
        self.annot_controller = AnnotationController(self.reader, self.settings.annot_author or None, self)
        self.edit_toolbar = EditToolbar(self.annot_controller, self.viewer, self)
        self.edit_toolbar.setVisible(False)
        self.annot_controller.documentChanged.connect(self._on_annotations_changed)
        self.annot_controller.docStructureChanged.connect(self._on_doc_structure_changed)
        self.annot_controller.message.connect(self.statusMessage)
        self.annot_controller.toolChanged.connect(self._on_annot_tool_changed)
        self.annot_controller.selectionChanged.connect(self._on_annotation_selection)
        # Chế độ «Điền & Ký»: cùng bộ điều khiển, hàng kiểu dáng riêng (bắt dòng chấm, chữ ký đang dùng)
        self.fill_toolbar = EditToolbar(self.annot_controller, self.viewer, self, toolset="fill")
        self.fill_toolbar.setVisible(False)
        self.fill_toolbar.manageSignaturesRequested.connect(self.open_signature_library)
        self.annot_controller.signatureNeeded.connect(self._create_signature_for_placement)
        self._toolset = "edit"
        # Công cụ «Chọn chữ» (V) / «Bàn tay» (H) khi không ở chế độ chỉnh sửa — như Acrobat.
        # Trang ảnh quét: `ocr_layer` nhận dạng ngầm trang đang xem thành lớp chữ tạm (khi máy đã có bộ mô hình).
        self.ocr_layer = OcrLayerService(self.reader, parent=self)
        self.text_select = TextSelectTool(
            self.reader, models_provider=lambda: getattr(self.window(), "ocr_models", None), parent=self,
            layer=self.ocr_layer,
        )
        self.text_select.message.connect(self.statusMessage)
        self.text_select.highlightRequested.connect(self._highlight_selection)
        self.text_select.searchRequested.connect(self._search_for_text)
        self.text_select.pointerModeRequested.connect(self.pointerModeRequested)
        self.text_select.saveSearchableRequested.connect(self.saveSearchableRequested)
        self.ocr_layer.message.connect(self.statusMessage)
        self.ocr_layer.pageReady.connect(self._on_ocr_layer_ready)
        self.ocr_layer.busyChanged.connect(lambda: self.viewer.widget().update())
        self.is_scanned_document = False
        self._pointer_mode = settings.pointer_mode if settings.pointer_mode in POINTER_MODES else "select"
        self._pointer_shortcuts: List[QShortcut] = []
        for seq, mode in (("V", "select"), ("H", "hand")):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda m=mode: self.pointerModeRequested.emit(m))
            self._pointer_shortcuts.append(sc)
        center_layout.addWidget(self.edit_toolbar)
        center_layout.addWidget(self.fill_toolbar)
        center_layout.addWidget(self.viewer, 1)

        # Thanh công cụ nổi nhanh (Hotbar) đè ở mép trái vùng đọc PDF
        self.hotbar = FloatingHotbar(center_container)
        self.hotbar.toolTriggered.connect(self._on_hotbar_tool)
        self.hotbar.hideRequested.connect(self._on_hotbar_hide)
        self.hotbar.setVisible(True)
        self.hotbar.raise_()

        # ─── 3. CỘT PHẢI: Ngăn 4 tab (Trang, Mục lục, Tìm kiếm, Soi bố cục) ──
        self.sidebar_tabs = QTabWidget()
        self.sidebar_tabs.setMinimumWidth(240)
        self.sidebar_tabs.setMaximumWidth(390)

        # Ngăn 1: Trang thu nhỏ (Thumbnails) — ảnh kết xuất dần theo vùng đang nhìn (`_render_visible_thumbnails`)
        self.thumb_list = QListWidget()
        self.thumb_list.setIconSize(QSize(THUMB_BOX_W, THUMB_BOX_H))
        self.thumb_list.setSpacing(6)
        self.thumb_list.setUniformItemSizes(True)
        self.thumb_list.currentRowChanged.connect(self._on_thumb_selected)
        self.thumb_list.itemClicked.connect(self._on_thumb_clicked)
        self.thumb_list.verticalScrollBar().valueChanged.connect(lambda _v: self._schedule_thumbnails())
        self.thumb_list.viewport().installEventFilter(self)
        self._thumb_done: set[int] = set()
        self._thumb_placeholders: dict[tuple[int, int], QIcon] = {}
        self._thumb_timer = QTimer(self)
        self._thumb_timer.setSingleShot(True)
        self._thumb_timer.setInterval(0)
        self._thumb_timer.timeout.connect(self._render_visible_thumbnails)
        self.sidebar_tabs.addTab(self.thumb_list, "Trang")

        # Ngăn 2: Mục lục (Bookmarks / TOC)
        self.toc_tree = QTreeWidget()
        self.toc_tree.setHeaderHidden(True)
        self.toc_tree.itemClicked.connect(self._on_toc_clicked)
        self.sidebar_tabs.addTab(self.toc_tree, "Mục lục")

        # Ngăn 3: Tìm kiếm thông minh (có dấu / không dấu + tự nhận dạng trang ảnh scan)
        search_panel = QWidget()
        search_layout = QVBoxLayout(search_panel)
        search_layout.setSpacing(6)
        search_row = QHBoxLayout()
        search_row.setSpacing(4)
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Tìm thông minh (có / không dấu)...")
        self.search_input.returnPressed.connect(self._on_search_return_pressed)
        self.search_input.textEdited.connect(self._schedule_live_search)
        self.search_btn = QPushButton("Tìm")
        self.search_btn.clicked.connect(lambda: self.run_search())
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.search_btn)

        nav_row = QHBoxLayout()
        nav_row.setSpacing(4)
        self.search_prev_btn = QToolButton()
        self.search_prev_btn.setToolTip("Kết quả trước (Shift+F3 / Shift+Enter)")
        self.search_prev_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        icons.bind(self.search_prev_btn, "chevron-up", 15)
        self.search_prev_btn.clicked.connect(self.prev_search_hit)
        self.search_next_btn = QToolButton()
        self.search_next_btn.setToolTip("Kết quả kế tiếp (F3 / Enter)")
        self.search_next_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        icons.bind(self.search_next_btn, "chevron-down", 15)
        self.search_next_btn.clicked.connect(self.next_search_hit)
        self.search_pos_lbl = QLabel("0 / 0")
        self.search_pos_lbl.setObjectName("mutedLabel")
        nav_row.addWidget(self.search_prev_btn)
        nav_row.addWidget(self.search_next_btn)
        nav_row.addWidget(self.search_pos_lbl)
        nav_row.addStretch(1)

        opts_row = FlowLayout(hspacing=8, vspacing=4)
        opts_row.setContentsMargins(0, 0, 0, 0)
        self.chk_search_smart = QCheckBox("Không dấu")
        self.chk_search_smart.setToolTip("Tìm thông minh cả khi gõ không dấu tiếng Việt (vd: 'quyet dinh' → 'Quyết định')")
        self.chk_search_smart.setChecked(True)
        self.chk_search_case = QCheckBox("Hoa/thường")
        self.chk_search_word = QCheckBox("Nguyên từ")
        for chk in (self.chk_search_smart, self.chk_search_case, self.chk_search_word):
            chk.toggled.connect(lambda _c: self.run_search() if self.search_input.text().strip() else None)
            opts_row.addWidget(chk)

        self.search_ocr_bar = QFrame()
        self.search_ocr_bar.setObjectName("noticeBar")
        ocr_lay = QVBoxLayout(self.search_ocr_bar)
        ocr_lay.setContentsMargins(8, 6, 8, 6)
        ocr_lay.setSpacing(4)
        self.search_ocr_lbl = QLabel()
        self.search_ocr_lbl.setWordWrap(True)
        self.search_ocr_btn = QPushButton("Tải OCR && tìm trong ảnh scan")
        self.search_ocr_btn.clicked.connect(self._start_ocr_for_search)
        ocr_lay.addWidget(self.search_ocr_lbl)
        ocr_lay.addWidget(self.search_ocr_btn)
        self.search_ocr_bar.setVisible(False)

        self.search_count_lbl = QLabel("Nhập từ khoá để tìm và điều hướng tức thì.")
        self.search_count_lbl.setWordWrap(True)
        self.search_results_list = QListWidget()
        self.search_results_list.currentRowChanged.connect(self._on_search_hit_selected)
        self.search_results_list.itemClicked.connect(
            lambda it: self._on_search_hit_selected(self.search_results_list.row(it))
        )

        self._last_search_query = ""
        self._search_timer = QTimer(self)
        self._search_timer.setSingleShot(True)
        self._search_timer.setInterval(140)
        self._search_timer.timeout.connect(lambda: self.run_search())
        self.search_panel = search_panel
        for w in (search_panel, self.search_input, self.search_results_list):
            w.installEventFilter(self)

        search_layout.addLayout(search_row)
        search_layout.addLayout(opts_row)
        search_layout.addLayout(nav_row)
        search_layout.addWidget(self.search_ocr_bar)
        search_layout.addWidget(self.search_count_lbl)
        search_layout.addWidget(self.search_results_list, 1)
        self.sidebar_tabs.addTab(search_panel, "Tìm kiếm")

        # Ngăn 4: Soi bố cục (Layout Inspector) — chỉ phân tích trang khi ngăn đang hiện (`_refresh_inspector`)
        inspector_panel = QWidget()
        self.inspector_panel = inspector_panel
        self._inspector_page: Optional[int] = None  # trang đang hiển thị trong ngăn (None = cần phân tích lại)
        inspector_panel.installEventFilter(self)
        insp_layout = QVBoxLayout(inspector_panel)
        self.chk_overlay = QCheckBox("Hiển thị khung bố cục && chữ ký trên PDF")
        self.chk_overlay.setChecked(self.settings.show_layout_overlay)
        self.chk_overlay.toggled.connect(self._on_overlay_toggled)

        self.layout_info_lbl = QLabel()
        self.layout_info_lbl.setWordWrap(True)
        self.layout_info_lbl.setAlignment(Qt.AlignmentFlag.AlignTop)

        legend_lbl = QLabel(
            "<b>Chú giải màu khung nhận diện:</b><br/>"
            "• <span style='color:#2563EB;'>■ Xanh dương</span>: Khối văn bản &amp; phông chữ<br/>"
            "• <span style='color:#16A34A;'>■ Xanh lá</span>: Bảng biểu (hàng × cột)<br/>"
            "• <span style='color:#EA580C;'>■ Cam</span>: Hình ảnh nhúng<br/>"
            "• <span style='color:#E11D48;'>■ Đỏ hồng</span>: Chữ ký số / Con dấu hành chính<br/>"
            "• <span style='color:#9333EA;'>■ Tím</span>: Đường kẻ / Khung vector"
        )
        legend_lbl.setWordWrap(True)

        self.extract_page_text_btn = QPushButton("Xem / Sao chép văn bản trang này")

        insp_layout.addWidget(self.chk_overlay)
        insp_layout.addWidget(legend_lbl)
        insp_layout.addWidget(self.layout_info_lbl, 1)
        insp_layout.addWidget(self.extract_page_text_btn)
        self.sidebar_tabs.addTab(inspector_panel, "Soi bố cục")

        # Ngăn 5: Chú thích (danh sách chú thích, đi tới, sửa, xoá)
        self.annot_panel = AnnotationListPanel()
        self.annot_panel.activated.connect(self.go_to_annotation)
        self.annot_panel.editRequested.connect(lambda pg, x: self.annot_controller.edit_annotation(pg, x, self))
        self.annot_panel.deleteRequested.connect(self.annot_controller.delete_annotation)
        self.annot_panel.startEditingRequested.connect(lambda: self.enter_edit_mode())
        self.editModeChanged.connect(lambda on: self.annot_panel.btn_start.setVisible(not on))
        self.sidebar_tabs.addTab(self.annot_panel, "Chú thích")
        self._annot_list_dirty = True

        # Ghép khung đọc + ngăn phải vào Splitter (hàng tab chữ của ngăn ẩn: chuyển ngăn bằng thanh dọc)
        self.sidebar_tabs.tabBar().hide()
        self.splitter.addWidget(center_container)
        self.splitter.addWidget(self.sidebar_tabs)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 0)
        self.splitter.setSizes([1000, 265])

        # ─── Thanh biểu tượng dọc bên phải: chuyển ngăn ─────────────────────
        self.right_rail = self._build_right_rail()
        root_layout.addWidget(self.right_rail)

        # Mở tệp nhanh: không phân tích bố cục mọi trang lúc mở. Thanh thông báo tính sau khi tab đã hiện
        # (`_analyze_document`), bảng biểu dò dần từng trang lúc rảnh (`_scan_tables_step`).
        self._banner_sigs = 0
        self._banner_tables = 0
        self._table_scan_next = 0
        self._analysis_timer = QTimer(self)
        self._analysis_timer.setSingleShot(True)
        self._analysis_timer.setInterval(30)
        self._analysis_timer.timeout.connect(self._analyze_document)
        self._table_scan_timer = QTimer(self)
        self._table_scan_timer.setInterval(15)
        self._table_scan_timer.timeout.connect(self._scan_tables_step)

        self._populate_thumbnails()
        self._populate_toc()
        self.viewer.pageChanged.connect(self._on_viewer_page_changed)
        self.sidebar_tabs.currentChanged.connect(self._sync_rail_buttons)
        self.sidebar_tabs.currentChanged.connect(lambda _i: self._refresh_annotation_list_if_visible())
        # Thu gọn bảng thumbnail mặc định khi mở tài liệu (bấm thanh dọc phải hoặc F4 để mở lại)
        self.sidebar_tabs.setVisible(False)
        self._sync_rail_buttons()
        self._apply_pointer_mode()
        self._sync_hotbar_state()
        QTimer.singleShot(0, self.hotbar, self._reposition_hotbar)
        self._analysis_timer.start()

    # Đường dẫn tệp đã tắt dòng thông báo (✕) trong phiên chạy — mở lại tệp đó không hiện lại
    _dismissed_notice_paths: set[str] = set()

    def _build_notice_bar(self) -> QFrame:
        """Dòng thông báo mảnh: biểu tượng · câu ngắn · một liên kết chữ · ✕ (spec §2.3)."""
        bar = QFrame()
        bar.setObjectName("noticeBar")
        bar.setMaximumHeight(34)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 3, 6, 3)
        lay.setSpacing(8)
        self.notice_icon = QLabel()
        self.notice_icon.setObjectName("noticeIcon")
        self.notice_icon.setFixedSize(16, 16)
        self.notice_lbl = QLabel()
        self.notice_lbl.setObjectName("noticeLbl")
        self.notice_lbl.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)  # không nới cửa sổ
        self.notice_link = QPushButton()
        self.notice_link.setObjectName("linkBtn")
        self.notice_link.setCursor(Qt.CursorShape.PointingHandCursor)
        self.notice_link.setFlat(True)
        self.notice_link.clicked.connect(self._on_notice_link)
        self.notice_close = QToolButton()
        self.notice_close.setObjectName("noticeClose")
        self.notice_close.setToolTip("Ẩn thông báo (không hiện lại cho tệp này)")
        self.notice_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.notice_close.setIconSize(QSize(14, 14))
        icons.bind(self.notice_close, "x", 14)
        self.notice_close.clicked.connect(self.dismiss_notice)
        lay.addWidget(self.notice_icon)
        lay.addWidget(self.notice_lbl, 1)
        lay.addWidget(self.notice_link)
        lay.addWidget(self.notice_close)
        self.notice_bar = bar
        self._notice_command = ""
        self.notice_dismissed = str(self.reader.path) in self._dismissed_notice_paths
        self.refresh_notice_icon()
        bar.setVisible(False)
        return bar

    def refresh_notice_icon(self) -> None:
        self.notice_icon.setPixmap(icons.icon("info", size=16).pixmap(16, 16))

    def refresh_theme_icons(self) -> None:
        self.refresh_notice_icon()
        self.hotbar.grip.refresh_icon()

    def show_notice(self, text: str, link_text: str, command_key: str) -> None:
        """Hiện dòng thông báo (trừ khi người dùng đã tắt cho tệp này). `command_key` = khoá lệnh của
        `ui/commands.py`, hoặc «saveSearchableRequested» (tài liệu ảnh quét → Lưu thành PDF tìm kiếm được)."""
        self.notice_lbl.setText(text)
        self.notice_lbl.setToolTip(text)
        self.notice_link.setText(link_text)
        self._notice_command = command_key
        self.notice_bar.setVisible(not self.notice_dismissed)

    def hide_notice(self) -> None:
        self.notice_bar.setVisible(False)

    def dismiss_notice(self) -> None:
        self.notice_dismissed = True
        self._dismissed_notice_paths.add(str(self.reader.path))
        self.notice_bar.setVisible(False)

    def _on_notice_link(self) -> None:
        if self._notice_command == "saveSearchableRequested":
            self.saveSearchableRequested.emit()
        elif self._notice_command:
            self.noticeCommandRequested.emit(self._notice_command)

    def _build_right_rail(self) -> QFrame:
        """Thanh biểu tượng dọc: Trang · Mục lục · Tìm kiếm · Chú thích; bấm lại ngăn đang mở → ẩn ngăn."""
        rail = QFrame()
        rail.setObjectName("rightRail")
        rail.setFixedWidth(48)
        rlayout = QVBoxLayout(rail)
        rlayout.setContentsMargins(5, 8, 5, 8)
        rlayout.setSpacing(6)
        self.rail_panel_buttons: List[QPushButton] = []
        self._rail_panel_indices: List[int] = []
        for tip, icon_name, tab_idx, command_key in RAIL_PANELS:
            btn = QPushButton()
            btn.setObjectName("railPanelBtn")
            btn.setProperty("command_key", command_key)  # test «mỗi lệnh một nút» (tests/test_no_duplicates.py)
            btn.setCheckable(True)
            btn.setToolTip(tip)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setFixedSize(38, 38)
            btn.setIconSize(QSize(20, 20))
            icons.bind(btn, icon_name, 20)
            btn.clicked.connect(lambda _chk=False, idx=tab_idx: self._on_rail_tab_clicked(idx))
            rlayout.addWidget(btn)
            self.rail_panel_buttons.append(btn)
            self._rail_panel_indices.append(tab_idx)
        rlayout.addStretch(1)
        return rail

    def _on_rail_tab_clicked(self, tab_idx: int) -> None:
        if self.sidebar_tabs.isVisible() and self.sidebar_tabs.currentIndex() == tab_idx:
            self.sidebar_tabs.setVisible(False)
        else:
            self.sidebar_tabs.setVisible(True)
            self.sidebar_tabs.setCurrentIndex(tab_idx)
        self._sync_rail_buttons()

    def _sync_rail_buttons(self) -> None:
        vis = self.sidebar_tabs.isVisible()
        cur_idx = self.sidebar_tabs.currentIndex()
        for idx, btn in zip(self._rail_panel_indices, self.rail_panel_buttons):
            btn.blockSignals(True)
            btn.setChecked(vis and idx == cur_idx)
            btn.blockSignals(False)

    def _analyze_document(self) -> None:
        """Chạy một lần ngay sau khi tab hiện: đếm chữ ký số / con dấu (nhanh) + nhận diện văn bản hành chính
        ở trang đầu. Không phải văn bản hành chính và không có chữ ký → dò bảng biểu dần từng trang."""
        if self.reader.is_closed:
            return
        self._banner_sigs = self.reader.count_form_widgets()
        try:
            # Trang đầu không có lớp chữ (ảnh quét) thì không thể nhận ra Quốc hiệu – Tiêu ngữ: bỏ qua bước
            # nhận diện (nó còn mã hoá PNG cả ảnh quét ~0,3 s chỉ để rồi trả False).
            self.is_admin_document = (
                self.reader.page_count > 0
                and self.reader.page_has_text(0)
                and is_admin_document(self.reader.doc, 0)
            )
        except Exception:
            self.is_admin_document = False
        self.is_scanned_document = (
            not self.is_admin_document and self.reader.page_count > 0 and self.ocr_layer.is_scanned(0)
        )
        self._layer_armed = True  # từ giờ đổi trang / bật Chọn chữ mới xin nhận dạng ngầm (không làm chậm lúc mở)
        self._update_document_banner()
        if self.is_scanned_document:
            self._request_ocr_layer()  # máy đã có bộ mô hình → nhận dạng ngầm trang đang xem ngay
        elif not self.is_admin_document and not self._banner_sigs and self.reader.page_count > 0:
            self._table_scan_next = 0
            self._table_scan_timer.start()

    def _request_ocr_layer(self) -> None:
        """Trang đang xem là ảnh quét & đang ở công cụ Chọn chữ → nhận dạng ngầm (+ trang kế)."""
        if self._pointer_mode == "select" and not self.edit_mode and not self.reader.is_closed:
            self.ocr_layer.request(self.viewer.current_page)

    def _on_ocr_layer_ready(self, page_index: int) -> None:
        self.text_select.on_layer_ready(page_index)
        self.viewer.widget().update()
        if self.search_input.text().strip():
            had_no_hits = not self._search_hits
            self.run_search(keep_position=not had_no_hits)
        else:
            self._update_search_ocr_status()

    def _scan_tables_step(self) -> None:
        """Dò bảng biểu một trang mỗi lượt (lúc rảnh) để thanh thông báo không làm chậm việc mở tệp."""
        if self.reader.is_closed or self._table_scan_next >= self.reader.page_count:
            self._table_scan_timer.stop()
            return
        try:
            tables = self.reader.quick_table_count(self._table_scan_next)
        except Exception:
            tables = 0
        self._table_scan_next += 1
        if tables:
            self._banner_tables += tables
            self._update_document_banner()

    def wait_for_document_analysis(self) -> None:
        """Chạy hết phần phân tích nền ngay (bài kiểm thử / khi cần kết quả thanh thông báo)."""
        if self._analysis_timer.isActive():
            self._analysis_timer.stop()
            self._analyze_document()
        while self._table_scan_timer.isActive():
            self._scan_tables_step()

    def _update_document_banner(self) -> None:
        """Dòng thông báo theo kết quả phân tích (ảnh quét / văn bản hành chính / chữ ký số / bảng biểu)."""
        sigs, tables = self._banner_sigs, self._banner_tables
        if self.is_scanned_document:
            self.show_notice("Tài liệu ảnh quét — công cụ Chọn chữ (V) nhận dạng chữ ngay trên máy để chọn và sao chép.",
                             "Lưu thành PDF tìm kiếm được", "saveSearchableRequested")
        elif self.is_admin_document:
            sig_txt = f" có {sigs} chữ ký số / con dấu" if sigs else ""
            self.show_notice(f"Văn bản hành chính{sig_txt} — Xuất Word chuẩn NĐ30 giữ đúng thể thức.",
                             "Xuất Word chuẩn NĐ30", "convert_word_nd30")
        elif sigs > 0:
            self.show_notice(f"Tài liệu có {sigs} chữ ký số / con dấu — giữ nguyên con dấu, chữ ký khi sang Word.",
                             "Xuất Word giữ vị trí 1:1", "convert_word_exact")
        elif tables > 0:
            self.show_notice(f"Phát hiện {tables} bảng biểu — sang Word giữ nguyên đường kẻ bảng và phông chữ.",
                             "Xuất Word giữ vị trí 1:1", "convert_word_exact")
        else:
            self.hide_notice()

    def close_document(self) -> None:
        for timer in (self._analysis_timer, self._table_scan_timer, self._thumb_timer, self._search_timer):
            timer.stop()
        self.text_select.cancel()
        self.ocr_layer.cancel()
        self.viewer.set_interaction(None)
        self.reader.close()

    def eventFilter(self, obj, event) -> bool:  # noqa: N802 (tên hàm Qt)
        etype = event.type()
        if etype == QEvent.Type.KeyPress and obj in (
            getattr(self, "search_panel", None),
            getattr(self, "search_input", None),
            getattr(self, "search_results_list", None),
        ):
            if event.key() == Qt.Key.Key_F3:
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    self.prev_search_hit()
                else:
                    self.next_search_hit()
                return True
        if etype not in (QEvent.Type.Resize, QEvent.Type.Show) or not hasattr(self, "_analysis_timer"):
            return super().eventFilter(obj, event)  # sự kiện lúc đang dựng tab → bỏ qua
        if obj is self.thumb_list.viewport():
            self._schedule_thumbnails()
        elif obj is self.center_container:
            self._reposition_hotbar()
        elif obj is self.inspector_panel and etype == QEvent.Type.Show:
            QTimer.singleShot(0, self._refresh_inspector)
        return super().eventFilter(obj, event)

    # ─── Chế độ chỉnh sửa (chú thích) ─────────────────────────────────────

    @property
    def edit_mode(self) -> bool:
        return self.viewer.interaction is self.annot_controller

    # ─── Chế độ con trỏ: Chọn chữ / Bàn tay ───────────────────────────────

    @property
    def pointer_mode(self) -> str:
        return self._pointer_mode

    def set_pointer_mode(self, mode: str) -> None:
        """«select» = chuột trái chọn chữ (công cụ `text_select`), «hand» = chuột trái kéo cuộn trang.
        Đang ở chế độ chỉnh sửa thì chỉ ghi nhớ, áp dụng khi thoát."""
        if mode not in POINTER_MODES:
            return
        self._pointer_mode = mode
        if mode == "hand":
            self.text_select.clear_selection()
        self._apply_pointer_mode()

    def _apply_pointer_mode(self) -> None:
        for sc in self._pointer_shortcuts:
            sc.setEnabled(not self.edit_mode)  # V / H của thanh chỉnh sửa dùng cho công cụ khác
        if self.edit_mode:
            return
        self.viewer.set_interaction(self.text_select if self._pointer_mode == "select" else None)
        if self._pointer_mode == "select" and getattr(self, "_layer_armed", False):
            self._request_ocr_layer()
        self._sync_hotbar_state()

    def _highlight_selection(self, page_index: int, rects: list) -> None:
        """Menu chuột phải «Tô sáng vùng chọn» của công cụ Chọn chữ."""
        if page_index is None or not rects or not self.reader.is_pdf:
            return
        try:
            ses = self.annot_controller.session
            ses.add_markup(page_index, "highlight", rects, self.annot_controller.style("highlight").copy())
        except Exception as exc:
            self.statusMessage.emit(f"Không tô sáng được: {exc}")
            return
        self._on_annotations_changed(page_index)
        self.statusMessage.emit(f"Đã tô sáng {len(rects)} dòng chữ — Ctrl+Z để hoàn tác, Ctrl+S để lưu.")

    def _search_for_text(self, text: str) -> None:
        self.sidebar_tabs.setVisible(True)
        self.sidebar_tabs.setCurrentIndex(2)
        self._sync_rail_buttons()
        self.search_input.setText(text)
        self.run_search()

    @property
    def toolset(self) -> str:
        """"edit" (Chỉnh sửa) hoặc "fill" (Điền & Ký) — bộ công cụ đang hiện khi ở chế độ chỉnh sửa."""
        return self._toolset

    @property
    def active_toolbar(self) -> EditToolbar:
        return self.fill_toolbar if self._toolset == "fill" else self.edit_toolbar

    def enter_edit_mode(self, tool: Optional[str] = None, toolset: str = "edit") -> None:
        """Bật thanh công cụ chú thích; `tool` chọn sẵn công cụ (vd "highlight", "stamp").
        `toolset="fill"` bật thanh «Điền & Ký» thay cho thanh «Chỉnh sửa»."""
        if not self.reader.is_pdf:
            self.statusMessage.emit("Chỉ chỉnh sửa được tệp PDF.")
            return
        was = self.edit_mode
        switched = toolset != self._toolset
        self._toolset = toolset
        current = self.annot_controller.tool
        group = TOOL_BY_KEY[current].group if current in TOOL_BY_KEY else "edit"
        if tool:
            self.annot_controller.set_tool(tool)
        elif group not in (toolset, "both"):  # công cụ của bộ kia → chọn công cụ đầu tiên của bộ này
            self.annot_controller.set_tool("fill_text" if toolset == "fill" else "highlight")
        for bar in (self.edit_toolbar, self.fill_toolbar):
            on = bar is self.active_toolbar
            bar.set_shortcuts_enabled(on)
            bar.set_active(on)  # hàng kiểu dáng chỉ hiện khi công cụ có kiểu dáng
        self.text_select.clear_selection()
        self.viewer.set_interaction(self.annot_controller)
        self.edit_sidebar.setVisible(toolset == "edit")
        self.edit_sidebar.sync_checked_tool(self.annot_controller.tool if toolset == "edit" else None)
        self._apply_pointer_mode()
        self._sync_hotbar_state()
        QTimer.singleShot(0, self.hotbar, self._reposition_hotbar)
        self._sync_history()
        self.viewer.setFocus()
        if not was:
            self.editModeChanged.emit(True)
        if not was or switched:
            self.toolsetChanged.emit(toolset)
            self.statusMessage.emit(
                "Điền & Ký — nhấp vào dòng chấm để gõ chữ, vào ô để đánh dấu; chữ ký: bấm nút «Chữ ký» rồi nhấp chỗ ký."
                if toolset == "fill" else
                "Chế độ chỉnh sửa — chọn công cụ ở bảng bên trái hoặc thanh nổi trên trang (Ctrl+E để thoát)."
            )

    def enter_fill_mode(self, tool: Optional[str] = None) -> None:
        """Bật chế độ «Điền & Ký» (Ctrl+Shift+F)."""
        self.enter_edit_mode(tool, toolset="fill")

    def exit_edit_mode(self) -> None:
        if not self.edit_mode:
            self.edit_sidebar.setVisible(False)
            self.edit_sidebar.sync_checked_tool(None)
            return
        self.viewer.set_interaction(None)
        self.edit_sidebar.setVisible(False)
        self.edit_sidebar.sync_checked_tool(None)
        for bar in (self.edit_toolbar, self.fill_toolbar):
            bar.set_shortcuts_enabled(False)
            bar.set_active(False)
        self._apply_pointer_mode()  # về lại Chọn chữ / Bàn tay
        self._sync_hotbar_state()
        QTimer.singleShot(0, self.hotbar, self._reposition_hotbar)
        self.editModeChanged.emit(False)
        self.toolsetChanged.emit("")

    # ─── Thanh công cụ Chỉnh sửa trái (EditSidebar) & Hotbar nổi ──────────

    def _reposition_hotbar(self) -> None:
        try:
            if not hasattr(self, "hotbar") or self.hotbar.isHidden():
                return
            top_offset = max(14, self.viewer.y() + 14)
            self.hotbar.reposition_for_parent(top_offset=top_offset)
            self.hotbar.raise_()
        except RuntimeError:
            return

    def _sync_hotbar_state(self) -> None:
        if not hasattr(self, "hotbar"):
            return
        if self.edit_mode:
            tool = self.annot_controller.tool
            hotbar_key = "hand" if tool == "pan" else tool
            self.hotbar.sync_state(hotbar_key)
            self.edit_sidebar.sync_checked_tool(tool if self._toolset == "edit" else None)
        else:
            self.hotbar.sync_state("select" if self._pointer_mode == "select" else "hand")
            self.edit_sidebar.sync_checked_tool(None)

    def _on_hotbar_tool(self, key: str) -> None:
        if key == "select":
            if self.edit_mode:
                self.annot_controller.set_tool("select")
            else:
                self.pointerModeRequested.emit("select")
            return
        if key == "hand":
            if self.edit_mode:
                self.annot_controller.set_tool("pan")
            else:
                self.pointerModeRequested.emit("hand")
            return
        if key == "fill_sign":
            self.enter_fill_mode("fill_sign")
            return
        if key == "image" and self.annot_controller.pending_image_bytes is None:
            self.annot_controller.choose_image(self)
        self.enter_edit_mode(key, "edit")

    def _on_hotbar_hide(self) -> None:
        self.hotbar.setVisible(False)
        self.statusMessage.emit("Đã ẩn thanh công cụ nhanh (Hotbar) cho tab này.")

    def _on_edit_sidebar_closed(self) -> None:
        self.edit_sidebar.setVisible(False)
        self.statusMessage.emit("Đã đóng bảng Chỉnh sửa — chọn lại thẻ «Chỉnh sửa» (Ctrl+E) để mở lại.")

    def _on_doc_structure_changed(self) -> None:
        """Đồng bộ khung xem PDF, ảnh thu nhỏ, chữ nổi và tiêu đề khi trang thay đổi cấu trúc/kích thước."""
        count_changed = self.reader.page_count != self._last_page_count
        self._last_page_count = self.reader.page_count
        self.text_select.reset()
        self.ocr_layer.file_changed()
        self.viewer.refresh_pages(range(self.reader.page_count))
        if count_changed:
            cur = self.viewer.current_page
            self._populate_thumbnails()
            if 0 <= cur < self.thumb_list.count():
                self.thumb_list.setCurrentRow(cur)
        else:
            self._thumb_done.clear()
            self._schedule_thumbnails()
        self._annot_list_dirty = True
        self._refresh_annotation_list_if_visible()
        self._sync_history()
        self.modifiedChanged.emit(self.reader.has_unsaved_changes)

    def _refresh_after_page_edit(
        self, target_page: int, message: str, *, rebuild_thumbs: bool = False
    ) -> None:
        total = max(1, self.reader.page_count)
        clamped = max(0, min(total - 1, target_page))
        self._last_page_count = self.reader.page_count
        self.text_select.reset()
        self.ocr_layer.file_changed()
        self.viewer.refresh_pages(range(self.reader.page_count))
        if rebuild_thumbs:
            self._populate_thumbnails()
        else:
            self._refresh_thumbnail(clamped)
        if clamped != self.viewer.current_page:
            self.viewer.go_to_page(clamped)
        if 0 <= clamped < self.thumb_list.count():
            self.thumb_list.blockSignals(True)
            self.thumb_list.setCurrentRow(clamped)
            self.thumb_list.blockSignals(False)
        self._annot_list_dirty = True
        self._refresh_annotation_list_if_visible()
        self._sync_history()
        self.annot_controller.docStructureChanged.emit()
        self.modifiedChanged.emit(self.reader.has_unsaved_changes)
        self.statusMessage.emit(message)

    def _run_doc_dialog_edit(self, op_label: str, dlg: QDialog, mutate_fn) -> Optional[object]:
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        cur = self.viewer.current_page
        result: list = [None]

        def _mutate(doc) -> None:
            result[0] = mutate_fn(doc, dlg.values())

        try:
            self.annot_controller.session.run_doc_operation(op_label, cur, _mutate)
        except Exception as exc:
            QMessageBox.warning(self, op_label, str(exc))
            return None
        self.reader.invalidate_all()
        self._refresh_after_page_edit(cur, f"Đã {op_label.lower()} — Ctrl+Z hoàn tác, Ctrl+S để lưu.")
        return result[0]

    def remove_stamp_layer(self, kind: str) -> int:
        """Gỡ đầu/chân trang, dấu nước, nền hoặc số Bates do ứng dụng đóng (một bước Hoàn tác)."""
        label = stamp_layers.LAYER_LABELS[kind]
        doc = self.annot_controller.session.doc
        if not stamp_layers.layer_pages(doc, kind):
            QMessageBox.information(
                self, f"Gỡ {label}",
                f"Tài liệu không có {label} nào do QT PDF Pro đóng.\n\n"
                f"Nội dung đóng bằng phần mềm khác (hoặc bản QT PDF Pro trước v1.8) không gỡ tự động được — "
                "hãy dùng «Che thông tin» để xoá vùng đó.",
            )
            return 0
        cur = self.viewer.current_page
        removed: list = [0]
        self.annot_controller.session.run_doc_operation(
            f"Gỡ {label}", cur, lambda d: removed.__setitem__(0, stamp_layers.remove_layer_content(d, kind)))
        self.reader.invalidate_all()
        self._refresh_after_page_edit(cur, f"Đã gỡ {label} trên {removed[0]} trang — Ctrl+Z hoàn tác.")
        return removed[0]

    def bates_multiple_files(self) -> None:
        """Đánh số Bates liên tục qua nhiều tệp PDF (ghi tệp mới, không đổi tài liệu đang mở)."""
        start = [str(self.reader.path)] if self.reader.path.suffix.lower() == ".pdf" else []
        dlg = BatesFilesDialog(self, files=start)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        v = dlg.values()
        files, out_dir = v.pop("files"), v.pop("out_dir")
        if not files:
            QMessageBox.warning(self, "Đánh số Bates nhiều tệp", "Chưa chọn tệp PDF nào.")
            return
        start_no = v.pop("start")
        try:
            if out_dir:
                Path(out_dir).mkdir(parents=True, exist_ok=True)
            results = content_edit.bates_files(files, out_dir, start=start_no, **v)
        except Exception as exc:
            QMessageBox.warning(self, "Đánh số Bates nhiều tệp", str(exc))
            return
        lines = "\n".join(f"• {Path(r.output_path).name} — {r.pages_changed} trang" for r in results)
        QMessageBox.information(self, "Đánh số Bates nhiều tệp",
                                f"Đã đánh số {len(results)} tệp:\n{lines}")
        self.statusMessage.emit(f"Đã đánh số Bates {len(results)} tệp.")

    def _on_edit_sidebar_action(self, action_key: str) -> None:
        if not self.reader.is_pdf or self.reader.is_closed:
            return
        cur = self.viewer.current_page
        if action_key.startswith("tool:"):
            tool = action_key.split(":", 1)[1]
            if tool == "image" and self.annot_controller.pending_image_bytes is None:
                self.annot_controller.choose_image(self)
            self.enter_edit_mode(tool, "edit")
            return

        if action_key in (
            "organize", "combine", "extract_pages", "scan", "page_numbers", "watermark",
            "compress", "fill_mode", "page_resize", "embed_pdf_pages", "new_blank_pdf",
        ):
            self.editCommandRequested.emit(action_key)
            return

        try:
            if action_key in ("page_rotate_left", "page_rotate_right"):
                delta = -90 if action_key == "page_rotate_left" else 90
                rot = self.reader.rotate_page_in_doc(cur, delta)
                self._refresh_after_page_edit(cur, f"Đã xoay trang {cur + 1} (góc {rot}°) — Ctrl+S để lưu.")
            elif action_key in ("flip_horizontal", "flip_vertical"):
                horiz = action_key == "flip_horizontal"
                self.reader.flip_page_in_doc(cur, horizontal=horiz)
                self._refresh_after_page_edit(
                    cur, f"Đã lật {'ngang' if horiz else 'dọc'} trang {cur + 1} — Ctrl+S để lưu."
                )
            elif action_key == "page_insert_blank":
                new_idx = self.reader.insert_blank_page_in_doc(cur)
                self._refresh_after_page_edit(
                    new_idx, f"Đã chèn trang trắng tại vị trí trang {new_idx + 1}.", rebuild_thumbs=True
                )
            elif action_key == "page_insert_sized":
                w, h = self.reader.get_page_size(cur)
                dlg = InsertBlankPageDialog(w, h, self.reader.page_count, cur + 1, parent=self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    vals = dlg.values()
                    pos = vals["position"]
                    after_idx = self.reader.page_count - 1 if pos == "end" else cur
                    new_idx = self.reader.insert_blank_page_in_doc(
                        after_idx,
                        preset=vals["preset"],
                        orientation=vals["orientation"],
                        width_mm=vals["width_mm"],
                        height_mm=vals["height_mm"],
                        count=vals["count"],
                        before=(pos == "before"),
                    )
                    self._refresh_after_page_edit(
                        new_idx,
                        f"Đã chèn {vals['count']} trang trắng khổ {vals['preset']} tại vị trí trang {new_idx + 1}.",
                        rebuild_thumbs=True,
                    )
            elif action_key == "page_duplicate":
                new_idx = self.reader.duplicate_page_in_doc(cur)
                self._refresh_after_page_edit(
                    new_idx, f"Đã nhân bản trang {cur + 1} sang trang {new_idx + 1}.", rebuild_thumbs=True
                )
            elif action_key == "page_delete":
                next_idx = self.reader.delete_page_in_doc(cur)
                self._refresh_after_page_edit(
                    next_idx, f"Đã xoá trang {cur + 1} (Ctrl+Z để khôi phục).", rebuild_thumbs=True
                )
            elif action_key == "crop_margins":
                w, h = self.reader.get_page_size(cur)
                dlg = CropMarginsDialog(w, h, self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    vals = dlg.values()
                    self.annot_controller.session.crop_margins(cur, **vals)
                    self.reader.invalidate_pages([cur])
                    msg = "Đã khôi phục khổ trang gốc." if vals.get("reset") else "Đã cắt lề trang."
                    self._refresh_after_page_edit(cur, msg)
            elif action_key in ("header_footer", "header_footer_update"):
                update = action_key.endswith("_update")
                dlg = HeaderFooterDialog(self.reader.page_count, self)
                if update:
                    dlg.setWindowTitle("Cập nhật đầu trang & chân trang")
                self._run_doc_dialog_edit(
                    "Cập nhật đầu trang & chân trang" if update else "Thêm đầu trang & chân trang",
                    dlg,
                    lambda d, v: page_edit.apply_header_footer_in_doc(d, replace_existing=update, **v),
                )
            elif action_key in ("bates_numbering", "bates_update"):
                update = action_key == "bates_update"
                dlg = BatesDialog(self.reader.page_count, self)
                if update:
                    dlg.setWindowTitle("Cập nhật số Bates")
                self._run_doc_dialog_edit(
                    "Cập nhật số Bates" if update else "Đánh số Bates",
                    dlg,
                    lambda d, v: page_edit.apply_bates_in_doc(d, replace_existing=update, **v),
                )
            elif action_key in ("page_background", "background_update"):
                update = action_key == "background_update"
                dlg = PageBackgroundDialog(self.reader.page_count, self)
                if update:
                    dlg.setWindowTitle("Cập nhật nền trang")
                self._run_doc_dialog_edit(
                    "Cập nhật nền trang" if update else "Đặt nền trang",
                    dlg,
                    lambda d, v: page_edit.apply_background_in_doc(d, replace_existing=update, **v),
                )
            elif action_key in ("header_footer_remove", "watermark_remove", "bates_remove", "background_remove"):
                self.remove_stamp_layer(action_key.rsplit("_", 1)[0])
            elif action_key == "bates_files":
                self.bates_multiple_files()
            elif action_key == "page_insert_file":
                dlg = InsertPagesDialog(self.reader.page_count, cur + 1, self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    res: list = [(0, 0)]
                    self.annot_controller.session.run_doc_operation(
                        "Chèn trang từ tệp", cur,
                        lambda d: res.__setitem__(0, content_edit.insert_pages_from_pdf(
                            d, v["src"], pages_spec=v["pages_spec"], at=v["at"])),
                    )
                    first, n = res[0]
                    self.reader.invalidate_all()
                    self._refresh_after_page_edit(first, f"Đã chèn {n} trang từ «{Path(v['src']).name}» "
                                                         f"tại trang {first + 1} — Ctrl+Z hoàn tác.",
                                                  rebuild_thumbs=True)
            elif action_key == "page_replace":
                dlg = ReplacePagesDialog(self.reader.page_count, cur + 1, self)
                if dlg.exec() == QDialog.DialogCode.Accepted:
                    v = dlg.values()
                    count: list = [0]
                    self.annot_controller.session.run_doc_operation(
                        "Thay trang", cur,
                        lambda d: count.__setitem__(0, content_edit.replace_pages(
                            d, v["target_spec"], v["src"], source_spec=v["source_spec"])),
                    )
                    self.reader.invalidate_all()
                    self._refresh_after_page_edit(cur, f"Đã thay {count[0]} trang — Ctrl+Z hoàn tác.",
                                                  rebuild_thumbs=True)
            elif action_key == "page_reverse":
                if self.reader.page_count < 2:
                    self.statusMessage.emit("Tài liệu chỉ có một trang.")
                    return
                self.annot_controller.session.run_doc_operation(
                    "Đảo thứ tự trang", cur, lambda d: content_edit.reverse_pages(d))
                self.reader.invalidate_all()
                self._refresh_after_page_edit(self.reader.page_count - 1 - cur,
                                              "Đã đảo ngược thứ tự trang — Ctrl+Z hoàn tác.", rebuild_thumbs=True)
            elif action_key == "page_labels":
                doc = self.annot_controller.session.doc
                dlg = PageLabelsDialog(self.reader.page_count, content_edit.page_label_rules(doc), self)
                self._run_doc_dialog_edit(
                    "Đặt nhãn trang", dlg, lambda d, v: content_edit.set_page_labels(d, v["rules"]))
            elif action_key in ("watermark_inplace", "watermark_update"):
                update = action_key == "watermark_update"
                txt, ok = QInputDialog.getText(
                    self, "Cập nhật dấu nước" if update else "Đóng dấu nước vào tài liệu",
                    "Nội dung dấu nước:", text="BẢN SAO"
                )
                if ok and txt.strip():
                    opts = page_stamp.WatermarkOptions(text=txt.strip())

                    def _wm(d) -> None:
                        if update:
                            stamp_layers.remove_layer_content(d, "watermark")
                        page_stamp.apply_watermark(d, opts)

                    self.annot_controller.session.run_doc_operation(
                        "Cập nhật dấu nước" if update else "Đóng dấu nước", cur, _wm
                    )
                    self.reader.invalidate_all()
                    self._refresh_after_page_edit(cur, f"Đã đóng dấu nước «{txt.strip()}» — Ctrl+S để lưu.")
            elif action_key == "attach_file":
                fpath, _ = QFileDialog.getOpenFileName(self, "Chọn tệp để đính kèm vào PDF", "", "Tất cả (*.*)")
                if fpath:
                    attached: list = [""]
                    self.annot_controller.session.run_doc_operation(
                        "Đính kèm tệp",
                        cur,
                        lambda d: attached.__setitem__(0, page_edit.attach_file_to_doc(d, fpath)),
                    )
                    self._refresh_after_page_edit(cur, f"Đã đính kèm tệp «{attached[0]}» vào PDF — Ctrl+S để lưu.")
            elif action_key == "redact_search":
                needle, ok = QInputDialog.getText(
                    self, "Tìm && che thông tin", "Nhập từ khoá cần tìm và đánh dấu che:"
                )
                if ok and needle.strip():
                    self.annot_controller.search_and_mark_redactions(needle.strip(), cur)
            elif action_key == "redact_apply":
                self.annot_controller.apply_redactions(cur)
            elif action_key == "sanitize_doc":
                self.annot_controller.session.run_doc_operation(
                    "Làm sạch siêu dữ liệu", cur, page_edit.sanitize_doc_in_place
                )
                self.reader.invalidate_all()
                self._refresh_after_page_edit(cur, "Đã làm sạch siêu dữ liệu & JavaScript ẩn — Ctrl+S để lưu.")
        except Exception as exc:
            QMessageBox.warning(self, "Không thực hiện được", str(exc))

    # ─── Điền & Ký: thư viện chữ ký ───────────────────────────────────────

    def open_signature_library(self, initials: bool = False) -> None:
        """Thư viện chữ ký: tạo / xoá / chọn chữ ký đang dùng cho công cụ ✍."""
        ctl = self.annot_controller
        dlg = SignatureManagerDialog(ctl.library, None, self)
        if not ctl.library.list():  # chưa có gì → mở thẳng hộp thoại tạo chữ ký
            dlg.create_new(initials)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.chosen_id:
            sig = ctl.library.get(dlg.chosen_id)
            if sig is not None:
                ctl.set_signature(sig.initials, sig.id)
                self.enter_fill_mode("fill_initials" if sig.initials else "fill_sign")
        else:
            for sig in dlg.created:  # vừa tạo mà không bấm «Dùng» → vẫn chọn chữ ký mới nhất
                ctl.set_signature(sig.initials, sig.id)
        self.fill_toolbar.sync_from_controller()

    def _create_signature_for_placement(self, initials: bool) -> None:
        """Nhấp đặt chữ ký khi thư viện chưa có → tạo chữ ký rồi đặt luôn vào chỗ vừa nhấp."""
        ctl = self.annot_controller
        dlg = SignatureCreateDialog(ctl.library, initials, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.signature is not None:
            ctl.set_signature(dlg.signature.initials, dlg.signature.id)
            if dlg.signature.initials == initials:
                ctl.place_pending_signature()
        self.fill_toolbar.sync_from_controller()

    def history_state(self) -> tuple[bool, bool, str, str]:
        """(hoàn tác được, làm lại được, tên thao tác hoàn tác, tên thao tác làm lại) của phiên chỉnh sửa."""
        if self.reader.is_closed or not self.reader.has_edit_session:
            return False, False, "", ""
        ses = self.annot_controller.session
        return ses.can_undo, ses.can_redo, ses.undo_label, ses.redo_label

    def _sync_history(self) -> None:
        self.historyChanged.emit()

    def _on_annot_tool_changed(self, tool: str) -> None:
        self.viewer.refresh_cursor()
        self._sync_hotbar_state()
        td = TOOL_BY_KEY.get(tool)
        if td is not None and self.edit_mode:  # gợi ý cách dùng (hàng kiểu dáng ẩn với Chọn / Tẩy)
            self.statusMessage.emit(f"{td.tip} — {td.hint}")

    def _on_annotations_changed(self, page_index: int) -> None:
        self.viewer.refresh_pages([page_index])
        self._refresh_thumbnail(page_index)
        self._annot_list_dirty = True
        self._refresh_annotation_list_if_visible()
        self._sync_history()
        self.modifiedChanged.emit(self.reader.has_unsaved_changes)

    def _on_annotation_selection(self) -> None:
        sel = self.annot_controller.selected
        if sel is not None:
            self.annot_panel.select(*sel)
        self.viewer.widget().update()

    def _refresh_annotation_list_if_visible(self) -> None:
        if self._annot_list_dirty and self.sidebar_tabs.isVisible() and self.sidebar_tabs.currentIndex() == 4:
            self.refresh_annotation_list()

    def refresh_annotation_list(self) -> None:
        self.annot_panel.set_items(self.annot_controller.session.list_annotations())
        self._annot_list_dirty = False

    def show_annotation_panel(self) -> None:
        self.sidebar_tabs.setVisible(True)
        self.sidebar_tabs.setCurrentIndex(4)
        self._sync_rail_buttons()
        self.refresh_annotation_list()

    def go_to_annotation(self, page_index: int, xref: int) -> None:
        rect = self.annot_controller.session.annotation_rect(page_index, xref)
        if rect is None:
            return
        self.viewer.scroll_to_rect(page_index, rect)
        self.annot_controller.select(page_index, xref)

    def after_save(self) -> None:
        """Làm mới hiển thị sau khi lưu (tệp có thể vừa được mở lại / đổi đường dẫn)."""
        count_changed = self.reader.page_count != self._last_page_count
        self._last_page_count = self.reader.page_count
        self.text_select.reset()
        self.ocr_layer.file_changed()  # nội dung tệp đổi → khoá lưu đệm lớp chữ đổi
        self.viewer.refresh_pages(range(self.reader.page_count))
        if count_changed:
            self._populate_thumbnails()
        else:
            self._thumb_done.clear()
            self._schedule_thumbnails()
        self._annot_list_dirty = True
        self._refresh_annotation_list_if_visible()
        self._sync_history()
        self.modifiedChanged.emit(self.reader.has_unsaved_changes)

    def _refresh_thumbnail(self, page_index: int) -> None:
        """Trang vừa đổi nội dung → vẽ lại ảnh thu nhỏ (ngay nếu đang nhìn thấy, không thì khi cuộn tới)."""
        self._thumb_done.discard(page_index)
        self._schedule_thumbnails()

    def _thumb_placeholder(self, w_pt: float, h_pt: float) -> QIcon:
        """Ảnh giữ chỗ (trang trắng đúng tỷ lệ) cho trang chưa kết xuất ảnh thu nhỏ."""
        scale = min(THUMB_BOX_W / max(1.0, w_pt), THUMB_BOX_H / max(1.0, h_pt))
        key = (max(1, round(w_pt * scale)), max(1, round(h_pt * scale)))
        icon = self._thumb_placeholders.get(key)
        if icon is None:
            pm = QPixmap(*key)
            pm.fill(QColor("#FFFFFF"))
            painter = QPainter(pm)
            painter.setPen(QColor("#CBD5E1"))
            painter.drawRect(0, 0, key[0] - 1, key[1] - 1)
            painter.end()
            icon = QIcon(pm)
            self._thumb_placeholders[key] = icon
        return icon

    def _populate_thumbnails(self) -> None:
        """Tạo đủ mục cho mọi trang ngay (ảnh giữ chỗ); ảnh thật kết xuất dần theo vùng đang nhìn thấy."""
        self.thumb_list.blockSignals(True)
        self.thumb_list.setUpdatesEnabled(False)
        self.thumb_list.clear()
        self._thumb_done.clear()
        for idx in range(self.reader.page_count):
            item = QListWidgetItem(f"Trang {idx + 1}")
            item.setIcon(self._thumb_placeholder(*self.reader.get_page_size(idx)))
            self.thumb_list.addItem(item)
        if self.reader.page_count > 0:
            self.thumb_list.setCurrentRow(0)
        self.thumb_list.setUpdatesEnabled(True)
        self.thumb_list.blockSignals(False)
        self._schedule_thumbnails()

    def _schedule_thumbnails(self) -> None:
        if not self._thumb_timer.isActive():
            self._thumb_timer.start()

    def _visible_thumb_rows(self) -> range:
        """Các hàng đang nằm trong vùng nhìn của danh sách ảnh thu nhỏ (tìm nhị phân, kèm vài hàng đệm)."""
        lst = self.thumb_list
        n = lst.count()
        if n == 0:
            return range(0)
        vp = lst.viewport().rect()
        lo, hi = 0, n - 1
        while lo < hi:  # hàng đầu tiên có mép dưới nằm dưới mép trên vùng nhìn
            mid = (lo + hi) // 2
            if lst.visualItemRect(lst.item(mid)).bottom() < vp.top():
                lo = mid + 1
            else:
                hi = mid
        last = lo
        while last + 1 < n and lst.visualItemRect(lst.item(last + 1)).top() <= vp.bottom():
            last += 1
        return range(max(0, lo - 2), min(n, last + 4))

    def thumbnail_pixmap(self, page_index: int) -> QPixmap:
        """Ảnh thu nhỏ vừa ô `THUMB_BOX_W × THUMB_BOX_H`, nét theo mật độ điểm ảnh màn hình."""
        dpr = max(1.0, self.thumb_list.devicePixelRatioF())
        w_pt, h_pt = self.reader.get_page_size(page_index)
        scale = min(THUMB_BOX_W / max(1.0, w_pt), THUMB_BOX_H / max(1.0, h_pt)) * dpr
        buf = self.reader.render_page(page_index, scale=scale, cache=False)
        qimg = QImage(buf.rgb_bytes, buf.width, buf.height, buf.stride, QImage.Format.Format_RGB888).copy()
        pm = QPixmap.fromImage(qimg)
        pm.setDevicePixelRatio(dpr)
        return pm

    def _render_visible_thumbnails(self) -> None:
        """Kết xuất ảnh thu nhỏ còn thiếu trong vùng nhìn, mỗi lượt tối đa `THUMB_BATCH` ảnh để giao diện
        vẫn mượt; còn thì hẹn lượt sau."""
        if self.reader.is_closed or not self.thumb_list.isVisible():
            return
        budget = THUMB_BATCH
        for row in self._visible_thumb_rows():
            if row in self._thumb_done:
                continue
            item = self.thumb_list.item(row)
            if item is None:
                continue
            try:
                item.setIcon(QIcon(self.thumbnail_pixmap(row)))
            except Exception:
                pass
            self._thumb_done.add(row)
            budget -= 1
            if budget == 0:
                self._schedule_thumbnails()
                return

    def _populate_toc(self) -> None:
        self.toc_tree.clear()
        nodes = self.reader.get_bookmarks()
        if not nodes:
            empty = QTreeWidgetItem(["(Tài liệu không có mục lục)"])
            empty.setData(0, Qt.ItemDataRole.UserRole, -1)
            self.toc_tree.addTopLevelItem(empty)
            return

        stack: List[tuple[int, QTreeWidgetItem]] = []
        for node in nodes:
            tree_item = QTreeWidgetItem([f"{node.title}  (Tr. {node.page_index + 1})"])
            tree_item.setData(0, Qt.ItemDataRole.UserRole, node.page_index)
            while stack and stack[-1][0] >= node.level:
                stack.pop()
            if not stack:
                self.toc_tree.addTopLevelItem(tree_item)
            else:
                stack[-1][1].addChild(tree_item)
            stack.append((node.level, tree_item))
        self.toc_tree.expandToDepth(1)

    def _on_thumb_selected(self, row: int) -> None:
        """Đổi hàng (chuột / phím mũi tên) → khung đọc chuyển ngay tới trang đó."""
        if 0 <= row < self.reader.page_count and row != self.viewer.current_page:
            self.viewer.go_to_page(row)

    def _on_thumb_clicked(self, item: QListWidgetItem) -> None:
        """Nhấp lại đúng trang đang chọn (đã cuộn lệch khỏi đầu trang) → đưa đầu trang về vùng nhìn."""
        row = self.thumb_list.row(item)
        if 0 <= row < self.reader.page_count:
            self.viewer.go_to_page(row)

    def _on_toc_clicked(self, item: QTreeWidgetItem, _col: int) -> None:
        page_idx = item.data(0, Qt.ItemDataRole.UserRole)
        if isinstance(page_idx, int) and 0 <= page_idx < self.reader.page_count:
            self.viewer.go_to_page(page_idx)

    def _on_viewer_page_changed(self, page_idx: int) -> None:
        self.thumb_list.blockSignals(True)
        self.thumb_list.setCurrentRow(page_idx)
        self.thumb_list.blockSignals(False)
        self._inspector_page = None
        self._refresh_inspector()
        if getattr(self, "_layer_armed", False):
            self._request_ocr_layer()

    def _on_overlay_toggled(self, checked: bool) -> None:
        self.viewer.set_show_layout_overlay(checked)
        self.settings.show_layout_overlay = checked
        self.settings.save()

    def _refresh_inspector(self) -> None:
        """Cập nhật ngăn «Soi bố cục» cho trang hiện tại — chỉ khi ngăn đang hiện (phân tích trang tốn công,
        không làm khi mở tệp hay khi cuộn qua từng trang mà ngăn đang ẩn)."""
        if self.reader.is_closed or not self.inspector_panel.isVisible():
            return
        page = self.viewer.current_page
        if self._inspector_page != page and 0 <= page < self.reader.page_count:
            self._update_inspector(page)

    def _update_inspector(self, page_idx: int) -> None:
        self._inspector_page = page_idx
        ly = self.reader.get_page_layout(page_idx)
        w_mm = ly.width * 25.4 / 72.0
        h_mm = ly.height * 25.4 / 72.0
        fonts_str = ", ".join(ly.fonts_used) if ly.fonts_used else "(Không phát hiện phông văn bản)"
        mode_label = (
            "Giữ vị trí tuyệt đối 1:1 (Exact Frame)"
            if ly.recommended_mode == "exact"
            else "Chuẩn cấu trúc thông minh (Hybrid Flow)"
        )
        self.layout_info_lbl.setText(
            f"<b>Phân tích Trang {page_idx + 1}/{self.reader.page_count}:</b><br/>"
            f"• <b>Kích thước</b>: {ly.width:.0f} × {ly.height:.0f} pt ({w_mm:.0f} × {h_mm:.0f} mm)<br/>"
            f"• <b>Khối văn bản</b>: {ly.text_block_count} khối ({ly.char_count:,} ký tự)<br/>"
            f"• <b>Bảng biểu</b>: {ly.table_count} bảng<br/>"
            f"• <b>Hình ảnh</b>: {ly.image_count} ảnh<br/>"
            f"• <b>Chữ ký số / Con dấu</b>: {ly.signature_count} vùng<br/>"
            f"• <b>Đồ hoạ Vector</b>: {ly.vector_count} nét vẽ/khung<br/>"
            f"• <b>Phông chữ chuẩn hoá</b>: <code>{fonts_str}</code><br/>"
            f"• <b>Chế độ DOCX khuyên dùng</b>: <span style='color:#16A34A;font-weight:600;'>{mode_label}</span>"
        )

    def focus_search(self) -> None:
        self.sidebar_tabs.setVisible(True)
        self.sidebar_tabs.setCurrentIndex(2)
        self._sync_rail_buttons()
        self.search_input.setFocus()
        self.search_input.selectAll()
        self._update_search_ocr_status()

    def _schedule_live_search(self, _text: str = "") -> None:
        self._search_timer.start()

    def _on_search_return_pressed(self) -> None:
        from PySide6.QtWidgets import QApplication

        query = self.search_input.text().strip()
        if query and query == self._last_search_query and self._search_hits:
            mods = QApplication.keyboardModifiers()
            if mods & Qt.KeyboardModifier.ShiftModifier:
                self.prev_search_hit()
            else:
                self.next_search_hit()
            return
        self.run_search()

    def _update_search_ocr_status(self) -> None:
        if self.reader.is_closed:
            self.search_ocr_bar.setVisible(False)
            return
        scanned = self.ocr_layer.scanned_pages()
        unrecognized = self.ocr_layer.unrecognized_scanned_pages()
        if not scanned or not unrecognized:
            self.search_ocr_bar.setVisible(False)
            return
        done = len(scanned) - len(unrecognized)
        if self.ocr_layer.models_ready():
            self.search_ocr_btn.setVisible(False)
            self.search_ocr_lbl.setText(
                f"⏳ Đang nhận dạng chữ trên trang ảnh scan để tìm ({done}/{len(scanned)} trang)..."
            )
            self.search_ocr_bar.setVisible(True)
        else:
            self.search_ocr_btn.setVisible(True)
            self.search_ocr_btn.setEnabled(True)
            self.search_ocr_lbl.setText(
                f"Tài liệu có {len(unrecognized)} trang ảnh scan — bật OCR để tìm kiếm chữ trong ảnh."
            )
            self.search_ocr_bar.setVisible(True)

    def _start_ocr_for_search(self) -> None:
        win = self.window()
        models_ctrl = getattr(win, "ocr_models", None)
        if models_ctrl is not None and not self.ocr_layer.models_ready():
            self.search_ocr_lbl.setText("⏳ Đang tải bộ mô hình OCR tiếng Việt (~88 MB)...")
            self.search_ocr_btn.setEnabled(False)
            try:
                models_ctrl.finished.connect(self._on_search_models_finished, Qt.ConnectionType.UniqueConnection)
            except Exception:
                pass
            models_ctrl.ensure_started()
        elif self.ocr_layer.models_ready():
            self.ocr_layer.request_all_scanned(self.viewer.current_page)
            self._update_search_ocr_status()

    def _on_search_models_finished(self, ok: bool, msg: str) -> None:
        self.search_ocr_btn.setEnabled(True)
        if ok:
            if self.search_input.text().strip():
                self.run_search(keep_position=bool(self._search_hits))
            else:
                self.ocr_layer.request_all_scanned(self.viewer.current_page)
                self._update_search_ocr_status()
        elif msg:
            self.search_ocr_lbl.setText(f"Không tải được OCR: {msg}")

    def _pick_initial_search_row(self, keep_position: bool, prev_hit: Optional[SearchHit]) -> int:
        if not self._search_hits:
            return -1
        if keep_position and prev_hit is not None:
            for idx, h in enumerate(self._search_hits):
                if h.page_index == prev_hit.page_index and h.bbox == prev_hit.bbox:
                    return idx
        cur_page = self.viewer.current_page
        for idx, h in enumerate(self._search_hits):
            if h.page_index >= cur_page and h.exact:
                return idx
        for idx, h in enumerate(self._search_hits):
            if h.page_index >= cur_page:
                return idx
        for idx, h in enumerate(self._search_hits):
            if h.exact:
                return idx
        return 0

    def run_search(self, *, keep_position: bool = False) -> None:
        self._search_timer.stop()
        query = self.search_input.text().strip()
        prev_row = self.search_results_list.currentRow()
        prev_hit = self._search_hits[prev_row] if 0 <= prev_row < len(self._search_hits) else None

        self.search_results_list.blockSignals(True)
        self.search_results_list.clear()
        self.search_results_list.blockSignals(False)

        if not query:
            self._last_search_query = ""
            self._search_hits = []
            self.viewer.set_search_hits([])
            self.search_pos_lbl.setText("0 / 0")
            self.search_count_lbl.setText("Nhập từ khoá để tìm và điều hướng tức thì.")
            self.search_ocr_bar.setVisible(False)
            return

        self._last_search_query = query
        ocr_words = self.ocr_layer.all_words()
        self._search_hits = self.reader.search(
            query,
            case_sensitive=self.chk_search_case.isChecked(),
            whole_word=self.chk_search_word.isChecked(),
            smart_accents=self.chk_search_smart.isChecked(),
            ocr_words=ocr_words or None,
        )

        # Nếu tài liệu có trang ảnh scan chưa nhận dạng → tự động nhận dạng ngầm toàn bộ (khi đã có mô hình)
        if self.ocr_layer.models_ready():
            self.ocr_layer.request_all_scanned(self.viewer.current_page)
        self._update_search_ocr_status()

        for hit in self._search_hits:
            tag = ""
            if hit.source == "ocr" and not hit.exact:
                tag = " · scan gần đúng"
            elif hit.source == "ocr":
                tag = " · scan"
            item = QListWidgetItem(f"[Tr. {hit.page_index + 1}{tag}] {hit.snippet}")
            self.search_results_list.addItem(item)

        if self._search_hits:
            target_row = self._pick_initial_search_row(keep_position, prev_hit)
            self.search_count_lbl.setText(f"Tìm thấy {len(self._search_hits)} kết quả cho '{query}':")
            self.search_pos_lbl.setText(f"{target_row + 1} / {len(self._search_hits)}")
            self.search_results_list.blockSignals(True)
            self.search_results_list.setCurrentRow(target_row)
            self.search_results_list.blockSignals(False)
            if keep_position:
                self.viewer.set_search_hits(self._search_hits, None)
                self.viewer._active_hit = self._search_hits[target_row]
                self.viewer.widget().update()
            else:
                self.viewer.set_search_hits(self._search_hits, self._search_hits[target_row])
        else:
            unrecognized = self.ocr_layer.unrecognized_scanned_pages()
            if unrecognized and self.ocr_layer.models_ready():
                self.search_count_lbl.setText(f"Chưa thấy '{query}' — đang tiếp tục đọc chữ trên ảnh scan...")
            else:
                self.search_count_lbl.setText(f"Không tìm thấy kết quả cho '{query}'.")
            self.search_pos_lbl.setText("0 / 0")
            self.viewer.set_search_hits([])

    def next_search_hit(self) -> None:
        if not self._search_hits:
            return
        cur = self.search_results_list.currentRow()
        nxt = 0 if cur < 0 else (cur + 1) % len(self._search_hits)
        self.search_results_list.setCurrentRow(nxt)

    def prev_search_hit(self) -> None:
        if not self._search_hits:
            return
        cur = self.search_results_list.currentRow()
        prv = len(self._search_hits) - 1 if cur <= 0 else cur - 1
        self.search_results_list.setCurrentRow(prv)

    def _on_search_hit_selected(self, row: int) -> None:
        if 0 <= row < len(self._search_hits):
            hit = self._search_hits[row]
            self.search_pos_lbl.setText(f"{row + 1} / {len(self._search_hits)}")
            self.viewer.scroll_to_hit(hit)


class MainWindow(QMainWindow):
    """Cửa sổ chính QT PDF Pro.

    - Tầng 1 (`top_bar`, `ui/top_bar.py`): Trang chủ · Mở · tab tài liệu (cùng hàng) · nhãn bản mới · ô «Tìm lệnh»
      (Ctrl+K) · nút biểu tượng Sáng/Tối · menu ☰.
    - Tầng 2 (`function_bar`, `ui/function_bar.py`, chỉ khi xem tài liệu): 5 thẻ Đọc · Chuyển đổi · Chỉnh sửa ·
      Điền & Ký · Bảo mật (Alt+1…5), công cụ của thẻ (thừa thì vào `⋯`), Chọn chữ / Bàn tay, đổi trang, thu phóng.
    - Thân: Trang chủ (`HomePage`) hoặc vùng tài liệu (`PDFDocumentTab`).
    """

    def __init__(self, settings: Optional[AppSettings] = None) -> None:
        super().__init__()
        self.settings = settings or AppSettings.load()
        self.setWindowTitle(f"{__app_name__} v{__version__} — Đọc PDF & Chuyển PDF sang Word chuẩn NĐ30")
        self.resize(1400, 880)
        self.setAcceptDrops(True)
        self._toast: Optional[QLabel] = None
        self.updater = UpdateController(self, self.settings)
        self.default_app = DefaultAppController(self, self.settings)
        self.whats_new = WhatsNewController(self, self.settings)
        self.ocr_models = OcrModelController(self, notify=lambda text: self._show_toast(text, 6000))

        self.recent_menu = QMenu("Tệp mở gần đây", self)
        self._connected_controller: Optional[AnnotationController] = None  # bộ điều khiển chú thích của tab đang xem
        self._build_command_actions()
        central = QWidget()
        central.setObjectName("appRoot")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._build_top_bar()
        root.addWidget(self.top_bar)
        root.addWidget(self._build_function_bar())
        self._build_central_area()
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)
        self._build_statusbar()
        self._apply_theme(self.settings.theme)
        self._show_home()
        self._sync_toolbar_with_active_tab()

    # ─── Lệnh: một `QAction` cho mỗi lệnh của `ui/commands.py` (dùng chung cho nút, menu, phím tắt) ───────

    def _build_command_actions(self) -> None:
        """Tạo `command_actions` từ `commands.COMMANDS`, gắn vào cửa sổ (phím tắt chạy không phụ thuộc menu) và
        tên cũ cho code / test khác."""
        reused = {  # hành động sẵn có của bộ cập nhật / trình xem mặc định (giữ kết nối & trạng thái của chúng)
            "check_update": self.updater.act_check,
            "auto_check_updates": self.updater.act_auto,
            "auto_download_updates": self.updater.act_auto_download,
            "default_app": self.default_app.act_set_default,
        }
        self.command_actions: dict[str, QAction] = {}
        for cmd in commands.COMMANDS:
            act = reused.get(cmd.key) or QAction(self)
            act.setText(cmd.label)
            act.setIconText(cmd.button_text())  # nút tầng 2 (`QToolButton.setDefaultAction`) hiện nhãn ngắn
            act.setIcon(icons.icon(cmd.icon))
            act.setCheckable(cmd.checkable)
            tip = cmd.label_text() + (f" — {cmd.summary}" if cmd.summary else "")
            if cmd.key.startswith("annot."):  # nút chỉ biểu tượng ở tầng 2: tên + phím chữ cái
                tip = cmd.label_text()
            act.setToolTip(f"{tip} ({cmd.shortcuts()[0]})" if cmd.shortcut else tip)
            if cmd.register_shortcut and cmd.shortcut:
                act.setShortcuts([QKeySequence(s) for s in cmd.shortcuts()])
            if cmd.key not in _ACTION_DRIVEN_COMMANDS:
                act.triggered.connect(lambda _checked=False, k=cmd.key: self.run_command(k, from_action=True))
            self.addAction(act)
            self.command_actions[cmd.key] = act

        overlay = self.command_actions["layout_overlay"]
        overlay.setChecked(self.settings.show_layout_overlay)
        overlay.toggled.connect(self.action_toggle_layout_overlay)
        self.pointer_actions: dict[str, QAction] = {m: self.command_actions[f"pointer_{m}"] for m in POINTER_MODES}
        for mode, act in self.pointer_actions.items():
            act.setChecked(self.settings.pointer_mode == mode)
        self._sync_open_zoom_actions()

        # Tên cũ mà code / test khác còn dùng
        ca = self.command_actions
        self.act_open, self.act_convert, self.act_batch_convert = ca["open"], ca["convert_word"], ca["batch_convert"]
        self.act_ocr, self.act_print, self.act_doc_info = ca["ocr"], ca["print"], ca["doc_info"]
        self.act_close_tab, self.act_home, self.act_palette = ca["close_tab"], ca["home"], ca["palette"]
        self.act_zoom_in, self.act_zoom_out = ca["zoom_in"], ca["zoom_out"]
        self.act_toggle_sidebar, self.act_toggle_overlay = ca["toggle_sidebar"], ca["layout_overlay"]
        self.act_read_mode, self.act_toggle_theme = ca["read_mode"], ca["toggle_theme"]
        self.act_nd30_check, self.act_edit_mode, self.act_fill_sign = ca["nd30_check"], ca["edit_mode"], ca["fill_mode"]
        self.act_undo, self.act_redo = ca["undo"], ca["redo"]
        self.act_organize, self.act_combine = ca["organize"], ca["combine"]
        self.act_save, self.act_save_as = ca["save"], ca["save_as"]

        self.menuBar().setVisible(False)

    # ─── Tầng 1: Dải tiêu đề & tab tài liệu ────────────────────────────────

    def _build_top_bar(self) -> None:
        """Tầng 1 (`TopBar`): Trang chủ · Mở · tab tài liệu · nhãn bản mới · Tìm lệnh · Sáng/Tối · ☰."""
        self.top_bar = TopBar(self.command_actions, self.recent_menu, self)
        self.btn_home, self.btn_open = self.top_bar.btn_home, self.top_bar.btn_open
        self.btn_update_badge = self.top_bar.btn_update_badge
        self.btn_update_badge.clicked.connect(self.updater.on_badge_clicked)
        self.toolbar_search_input = self.top_bar.search
        self.btn_theme_toggle = self.top_bar.btn_theme
        self.doc_tab_bar = self.top_bar.tab_bar
        self.top_bar.paletteRequested.connect(self.action_command_palette)
        self.doc_tab_bar.tabBarClicked.connect(self._on_header_tab_clicked)
        self.doc_tab_bar.currentChanged.connect(self._on_header_tab_changed)
        self.doc_tab_bar.tabCloseRequested.connect(self.close_tab_at)
        self.doc_tab_bar.tabMoved.connect(self._on_header_tab_moved)
        self._refresh_recent_menu()

    def show_update_badge(self, text: str = "", ready: bool = False) -> None:
        """Hiện/ẩn nhãn nhắc bản mới ở thanh trên cùng (`text` rỗng = ẩn)."""
        self.top_bar.show_update_badge(text, ready)

    def _sync_tab_bar(self) -> None:
        self.doc_tab_bar.setVisible(self.doc_tab_bar.count() > 0)

    # ─── Tầng 2: Thanh chức năng ───────────────────────────────────────────

    def _build_function_bar(self) -> FunctionBar:
        """Tầng 2 (`FunctionBar`) + bí danh cũ cho cụm điều khiển xem; Alt+1…5 chuyển thẻ khi có tài liệu."""
        fb = self.function_bar = FunctionBar(self.command_actions, self)
        fb.tabRequested.connect(self.set_function_tab)
        fb.dateFormatChosen.connect(self._on_date_format_chosen)
        self.page_spin, self.total_page_lbl, self.zoom_combo = fb.page_spin, fb.total_page_lbl, fb.zoom_combo
        self.btn_prev_page, self.btn_next_page = fb.btn_prev_page, fb.btn_next_page
        fb.page_spin.valueChanged.connect(self._on_spin_page_changed)
        fb.btn_prev_page.clicked.connect(self.action_prev_page)
        fb.btn_next_page.clicked.connect(self.action_next_page)
        fb.zoom_combo.activated.connect(self._on_zoom_combo_activated)
        self._tab_shortcuts: List[QShortcut] = []
        for i, (key, _label) in enumerate(commands.TABS, start=1):
            sc = QShortcut(QKeySequence(f"Alt+{i}"), self)
            sc.activated.connect(lambda k=key: self._on_tab_shortcut(k))
            self._tab_shortcuts.append(sc)
        fb.setVisible(False)
        return fb

    def _on_tab_shortcut(self, key: str) -> None:
        if self.active_tab() is None:
            return  # chưa có tài liệu → Alt+1…5 không làm gì
        self._show_documents()
        self.set_function_tab(key)

    def set_function_tab(self, key: str) -> None:
        """Chọn thẻ ở tầng 2: Chỉnh sửa / Điền & Ký bật chế độ chỉnh sửa với bộ công cụ tương ứng, thẻ khác thoát
        chế độ chỉnh sửa (về Chọn chữ / Bàn tay)."""
        if key not in commands.TAB_LAYOUT:
            return
        self.function_bar.set_tab(key)
        tab = self.active_tab()
        if tab is None:
            return
        if key == "edit":
            tab.enter_edit_mode(None, "edit")
        elif key == "fill":
            tab.enter_fill_mode()
        else:
            tab.exit_edit_mode()
        if key in ("edit", "fill") and not tab.edit_mode:  # không chỉnh sửa được (tệp không phải PDF)
            self.function_bar.set_tab("read")
        self._sync_tool_states()

    def _sync_function_tab_with_tab(self, tab: Optional[PDFDocumentTab] = None) -> None:
        """Tầng 2 theo trạng thái của tab đang xem (vào / thoát chỉnh sửa bằng đường khác)."""
        tab = tab or self.active_tab()
        if tab is None or tab is not self.active_tab():
            return
        cur = self.function_bar.current_tab()
        if tab.edit_mode:
            want = tab.toolset
        else:
            want = "read" if cur in ("edit", "fill") else cur
        if want != cur:
            self.function_bar.set_tab(want)
        self._sync_tool_states()

    def _connect_active_controller(self, tab: Optional[PDFDocumentTab]) -> None:
        """Nút công cụ chú thích ở tầng 2 theo bộ điều khiển của tab đang xem: ngắt tab cũ, nối tab mới."""
        old = self._connected_controller
        new = tab.annot_controller if tab is not None else None
        if old is not new:
            if old is not None:
                try:
                    old.toolChanged.disconnect(self._on_active_tool_changed)
                except (RuntimeError, TypeError):  # tab đã đóng (đối tượng C++ đã huỷ)
                    pass
            if new is not None:
                new.toolChanged.connect(self._on_active_tool_changed)
            self._connected_controller = new
        self._sync_tool_states()

    def _on_active_tool_changed(self, _tool: str) -> None:
        self._sync_tool_states()

    def _sync_tool_states(self) -> None:
        """Trạng thái «đang chọn» ở tầng 2: công cụ chú thích (thân nút nhóm ▾ theo công cụ vừa dùng), mẫu ngày;
        nút Chọn chữ / Bàn tay không sáng khi công cụ chú thích đang nhận chuột (thẻ Chỉnh sửa / Điền & Ký)."""
        tab = self.active_tab()
        editing = tab is not None and tab.edit_mode
        self.function_bar.set_checked_tool(tab.annot_controller.tool if editing else None)
        if tab is not None:
            self.function_bar.set_date_format(tab.annot_controller.date_format)
        for mode, act in self.pointer_actions.items():
            act.setChecked(not editing and mode == self.settings.pointer_mode)

    def _on_date_format_chosen(self, key: str) -> None:
        """Nút «Ngày ▾»: chọn mẫu ngày rồi đặt ngày (công cụ «Ngày tháng» của Điền & Ký)."""
        tab = self.active_tab()
        if tab is None:
            return
        tab.annot_controller.date_format = key
        tab.enter_edit_mode("fill_date", "fill")
        self._sync_tool_states()

    def activate_pointer_tool(self, mode: str) -> None:
        """Công cụ «Chọn & sao chép chữ» / «Bàn tay» từ danh mục, Ctrl+K hay thanh công cụ nhanh: thoát chế độ chỉnh sửa
        (nếu đang bật), đổi chế độ con trỏ rồi trả bàn phím cho khung đọc để Ctrl+A / Ctrl+C dùng được ngay."""
        tab = self.active_tab()
        if tab is not None and tab.edit_mode:
            tab.exit_edit_mode()
        self.set_pointer_mode(mode)
        if tab is not None:
            tab.viewer.widget().setFocus()

    def _sync_open_zoom_actions(self) -> None:
        mode = self.settings.default_zoom_mode
        for key in OPEN_ZOOM_MODES:
            self.command_actions[f"open_zoom_{key}"].setChecked(mode == key)

    def set_default_open_zoom(self, mode: str) -> None:
        """Thu phóng mặc định khi mở PDF: `fit_width` (Vừa ngang) hoặc `fit_page` (Vừa trang) — ghi nhớ trong
        thiết lập; áp luôn cho tài liệu đang xem để thấy ngay."""
        if mode not in OPEN_ZOOM_MODES:
            return
        if self.settings.default_zoom_mode != mode:
            self.settings.default_zoom_mode = mode
            self.settings.save()
        self._sync_open_zoom_actions()
        tab = self.active_tab()
        if tab is not None:
            tab.viewer.set_zoom_mode(mode)
        name = "Vừa ngang" if mode == "fit_width" else "Vừa trang"
        self.statusBar().showMessage(f"Từ nay mỗi tệp PDF mở ra sẽ hiển thị «{name}».", 6000)

    def set_pointer_mode(self, mode: str) -> None:
        """Chuyển Chọn chữ ↔ Bàn tay ở mọi tab tài liệu và ghi nhớ cho lần mở sau."""
        if mode not in POINTER_MODES:
            return
        if self.settings.pointer_mode != mode:
            self.settings.pointer_mode = mode
            self.settings.save()
        for i in range(self.doc_tabs.count()):
            w = self.doc_tabs.widget(i)
            if isinstance(w, PDFDocumentTab):
                w.set_pointer_mode(mode)
        self._sync_tool_states()
        self.statusBar().showMessage(
            "Chọn chữ — kéo qua chữ để chọn, Ctrl+C để chép; trang ảnh quét: kéo khung để nhận dạng. Giữ Space để kéo cuộn."
            if mode == "select" else "Bàn tay — kéo để cuộn trang (V để quay lại chọn chữ).", 6000)

    # ─── Thân cửa sổ ───────────────────────────────────────────────────────

    def _build_central_area(self) -> None:
        self.stack = QStackedWidget(self)
        self.home_page = HomePage()
        self.home_page.commandRequested.connect(lambda key: self.run_command(key))
        self.home_page.openRequested.connect(self.action_open_pdf)
        self.home_page.versionClicked.connect(lambda: self.whats_new.show_current())
        self.home_page.recentActivated.connect(lambda p: self.open_pdf_path(p))
        self.home_page.resumeRequested.connect(self._show_documents)
        self.home_page.filesDropped.connect(lambda files: [self.open_pdf_path(f) for f in files])
        self.stack.addWidget(self.home_page)
        # Giữ tên cũ: danh sách gần đây của trang chủ
        self.welcome_recent_list = self.home_page.recent_box
        self.btn_resume_tabs = self.home_page.btn_resume

        self.doc_tabs = QTabWidget()
        self.doc_tabs.setObjectName("docTabs")
        self.doc_tabs.tabBar().hide()  # tab hiển thị ở dải tiêu đề (doc_tab_bar)
        self.doc_tabs.setDocumentMode(True)
        self.doc_tabs.currentChanged.connect(self._on_active_doc_tab_changed)
        self.stack.addWidget(self.doc_tabs)
        self._refresh_welcome_recent_list()

    def _build_statusbar(self) -> None:
        sb = QStatusBar(self)
        self.setStatusBar(sb)
        self.status_doc_lbl = QLabel("Sẵn sàng — Kéo thả tệp PDF vào cửa sổ hoặc bấm Ctrl+O để mở.")
        self.status_theme_lbl = QLabel("")
        self.status_zoom_lbl = QLabel("Thu phóng: 100%")
        sb.addWidget(self.status_doc_lbl, 1)
        sb.addPermanentWidget(self.status_theme_lbl)
        sb.addPermanentWidget(self.status_zoom_lbl)

    def _apply_theme(self, theme: str) -> None:
        normalized = "light" if theme == "light" else "dark"
        self.settings.theme = normalized
        self.setStyleSheet(get_stylesheet(normalized))
        icons.set_icon_color(theme_tokens(normalized)["text"])
        for key, act in getattr(self, "command_actions", {}).items():
            act.setIcon(icons.icon(commands.get(key).icon))
        if hasattr(self, "function_bar"):
            self.function_bar.refresh_icons()
        if hasattr(self, "top_bar"):
            self.top_bar.set_theme(normalized)
            for i in range(self.doc_tab_bar.count()):
                self.doc_tab_bar.setTabIcon(i, icons.icon("file-text", size=16))
        if hasattr(self, "status_theme_lbl"):
            mode_txt = "Sáng (Light)" if normalized == "light" else "Tối (Dark)"
            self.status_theme_lbl.setText(f"Giao diện: {mode_txt}  |  ")
        if hasattr(self, "doc_tabs"):
            for i in range(self.doc_tabs.count()):
                w = self.doc_tabs.widget(i)
                if isinstance(w, PDFDocumentTab):
                    w.viewer.set_canvas_theme(normalized)
                    w.refresh_theme_icons()

    # ─── Điều hướng Trang chủ / Tài liệu ───────────────────────────────────

    def _show_home(self) -> None:
        self.stack.setCurrentWidget(self.home_page)
        self.btn_home.setChecked(True)
        self.function_bar.setVisible(False)
        self._refresh_welcome_recent_list()
        self.status_doc_lbl.setText(
            f"Trang chủ — {self.doc_tabs.count()} tài liệu đang mở." if self.doc_tabs.count() else
            "Sẵn sàng — Kéo thả tệp PDF vào cửa sổ hoặc bấm Ctrl+O để mở."
        )

    def _show_documents(self) -> None:
        if self.doc_tabs.count() == 0:
            self._show_home()
            return
        self.stack.setCurrentWidget(self.doc_tabs)
        self.btn_home.setChecked(False)
        self.function_bar.setVisible(True)
        self._sync_toolbar_with_active_tab()

    def active_tab(self) -> Optional[PDFDocumentTab]:
        if self.doc_tabs.count() == 0:
            return None
        w = self.doc_tabs.currentWidget()
        return w if isinstance(w, PDFDocumentTab) else None

    def _with_active_tab(self, fn: Callable[[PDFDocumentTab], None]) -> None:
        tab = self.active_tab()
        if tab is not None:
            fn(tab)

    def _on_header_tab_clicked(self, index: int) -> None:
        if 0 <= index < self.doc_tabs.count():
            self.doc_tabs.setCurrentIndex(index)
            self._show_documents()

    def _on_header_tab_changed(self, index: int) -> None:
        if 0 <= index < self.doc_tabs.count() and self.doc_tabs.currentIndex() != index:
            self.doc_tabs.setCurrentIndex(index)

    def _on_header_tab_moved(self, from_idx: int, to_idx: int) -> None:
        self.doc_tabs.tabBar().moveTab(from_idx, to_idx)

    # ─── Mở & Quản lý tài liệu ─────────────────────────────────────────────

    def open_pdf_path(self, pdf_path: str | Path, password: Optional[str] = None) -> Optional[PDFDocumentTab]:
        """Mở một tệp PDF vào tab mới (hoặc chuyển tới tab đang mở tệp đó)."""
        path = Path(pdf_path).resolve()
        if not path.exists():
            QMessageBox.warning(self, "Không tìm thấy tệp", f"Tệp không tồn tại:\n{path}")
            return None

        for i in range(self.doc_tabs.count()):
            w = self.doc_tabs.widget(i)
            if isinstance(w, PDFDocumentTab) and w.reader.path == path:
                self.doc_tabs.setCurrentIndex(i)
                self._show_documents()
                return w

        try:
            reader = PDFDocumentReader(path, password=password)
        except PermissionError:
            pwd, ok = QInputDialog.getText(
                self, "Tệp PDF có mật khẩu", f"Nhập mật khẩu để mở '{path.name}':", QLineEdit.EchoMode.Password
            )
            if not ok or not pwd:
                return None
            try:
                reader = PDFDocumentReader(path, password=pwd)
            except Exception as exc:
                QMessageBox.critical(self, "Sai mật khẩu", str(exc))
                return None
        except Exception as exc:
            QMessageBox.critical(self, "Lỗi mở tệp PDF", f"Không thể mở tệp PDF:\n{exc}")
            return None

        tab = PDFDocumentTab(reader, self.settings, self)
        tab.pointerModeRequested.connect(self.set_pointer_mode)
        tab.saveSearchableRequested.connect(self.action_save_searchable)
        tab.editCommandRequested.connect(self.run_command)
        tab.viewer.pageChanged.connect(lambda _p: self._sync_toolbar_with_active_tab())
        tab.viewer.zoomChanged.connect(lambda _z: self._sync_toolbar_with_active_tab())
        tab.annot_controller.docStructureChanged.connect(
            lambda t=tab: self._sync_toolbar_with_active_tab() if t is self.active_tab() else None
        )
        tab.extract_page_text_btn.clicked.connect(self.action_extract_current_page_text)
        tab.noticeCommandRequested.connect(self.run_command)
        tab.historyChanged.connect(lambda t=tab: self._sync_history_actions() if t is self.active_tab() else None)
        tab.toolsetChanged.connect(lambda _ts, t=tab: self._sync_function_tab_with_tab(t))
        tab.modifiedChanged.connect(lambda _m, t=tab: self._update_tab_title(t))
        tab.modifiedChanged.connect(lambda _m: self._sync_toolbar_with_active_tab())
        tab.statusMessage.connect(lambda text: self.statusBar().showMessage(text, 6000))

        safe_tab_title = path.name.replace("&", "&&")
        idx = self.doc_tabs.addTab(tab, safe_tab_title)
        self.doc_tab_bar.blockSignals(True)
        self.doc_tab_bar.insertTab(idx, icons.icon("file-text", size=16), safe_tab_title)
        self.doc_tab_bar.setTabToolTip(idx, str(path))
        self.doc_tab_bar.blockSignals(False)
        self._sync_tab_bar()
        self.doc_tabs.setTabToolTip(idx, str(path))
        self.doc_tabs.setCurrentIndex(idx)
        self._show_documents()
        self.set_function_tab("read")  # tài liệu mới mở luôn ở thẻ Đọc

        self.settings.add_recent_file(path)
        self._refresh_recent_menu()
        self._refresh_welcome_recent_list()
        self._sync_toolbar_with_active_tab()
        return tab

    def close_tab_at(self, index: int, force: bool = False) -> None:
        if not 0 <= index < self.doc_tabs.count():
            return
        w = self.doc_tabs.widget(index)
        if not force and isinstance(w, PDFDocumentTab) and not self._confirm_close_tab(w):
            return
        self.doc_tabs.removeTab(index)
        self.doc_tab_bar.blockSignals(True)
        self.doc_tab_bar.removeTab(index)
        self.doc_tab_bar.blockSignals(False)
        self._sync_tab_bar()
        if isinstance(w, PDFDocumentTab):
            w.close_document()
            w.deleteLater()
        if self.doc_tabs.count() == 0:
            self.set_function_tab("read")
            self._show_home()
        else:
            self.doc_tab_bar.setCurrentIndex(self.doc_tabs.currentIndex())
        self._refresh_welcome_recent_list()
        self._sync_toolbar_with_active_tab()

    def _on_active_doc_tab_changed(self, index: int) -> None:
        if 0 <= index < self.doc_tab_bar.count() and self.doc_tab_bar.currentIndex() != index:
            self.doc_tab_bar.blockSignals(True)
            self.doc_tab_bar.setCurrentIndex(index)
            self.doc_tab_bar.blockSignals(False)
        tab = self.active_tab()
        self._connect_active_controller(tab)
        mode = self.function_bar.current_tab()
        if tab is not None and mode in ("edit", "fill"):  # đang ở thẻ Chỉnh sửa / Điền & Ký → tab mới cũng vậy
            self.set_function_tab(mode)
        else:
            self._sync_function_tab_with_tab()
        self._sync_toolbar_with_active_tab()

    def _sync_toolbar_with_active_tab(self) -> None:
        tab = self.active_tab()
        for key in ("close_tab", "save", "save_as"):  # menu ☰: chỉ bật khi có tài liệu
            self.command_actions[key].setEnabled(tab is not None)
        self._sync_history_actions()
        if tab is None:
            self.function_bar.set_page(0, 0)
            self._sync_save_button()
            self.status_zoom_lbl.setText("Thu phóng: --")
            return
        total = tab.reader.page_count
        cur = tab.viewer.current_page
        self.function_bar.set_page(cur + 1, total)
        self.function_bar.set_zoom(tab.viewer.zoom_mode, tab.viewer.zoom_percent)
        self._sync_save_button()
        if self.stack.currentWidget() is self.doc_tabs:
            pw, ph = tab.reader.get_page_size(cur)
            self.status_doc_lbl.setText(f"{tab.reader.path.name} — Trang {cur + 1}/{total} ({pw:.0f}×{ph:.0f} pt)")
        self.status_zoom_lbl.setText(f"Thu phóng: {tab.viewer.zoom_percent}%")

    def _sync_save_button(self) -> None:
        """«Lưu ▾»: thẻ Đọc / Chuyển đổi / Bảo mật chỉ hiện khi tài liệu có thay đổi chưa lưu; thẻ Chỉnh sửa /
        Điền & Ký luôn hiện, là nút chính (màu nhấn) chỉ khi có thay đổi chưa lưu."""
        tab = self.active_tab()
        self.function_bar.set_save_visible(tab is not None and tab.reader.has_unsaved_changes)

    def _sync_history_actions(self) -> None:
        """Hoàn tác / Làm lại (nút tầng 2, Ctrl+Z / Ctrl+Y) theo phiên chỉnh sửa của tab đang xem; không có
        tài liệu → tắt."""
        tab = self.active_tab()
        can_undo, can_redo, undo_label, redo_label = tab.history_state() if tab is not None else (False, False, "", "")
        for key, enabled, what in (("undo", can_undo, undo_label), ("redo", can_redo, redo_label)):
            cmd, act = commands.get(key), self.command_actions[key]
            act.setEnabled(enabled)
            name = f"{cmd.label_text()}: {what}" if what else cmd.label_text()
            act.setToolTip(f"{name} ({cmd.shortcuts()[0]})")

    # ─── Công cụ ───────────────────────────────────────────────────────────

    def run_command(self, key: str, from_action: bool = False) -> None:
        """Chạy một lệnh của `ui/commands.py` (khoá không có trong danh mục thì bỏ qua).

        Lệnh cần tài liệu mà chưa có tab → hỏi mở tệp rồi chạy nếu đã mở được (spec §5.3). Riêng lệnh
        `quiet_without_document` gọi từ phím tắt / `QAction` (`from_action=True`) thì bỏ qua khi chưa có tài liệu
        và không rời Trang chủ khi đã có."""
        cmd = commands.BY_KEY.get(key)
        if cmd is None:
            return
        fn = self._command_handlers().get(key)
        name, needs_document = cmd.label_text(), cmd.needs_document
        quiet = from_action and cmd.quiet_without_document
        if needs_document and self.active_tab() is None:
            if quiet:
                return
            self._show_toast(f"Hãy mở một tệp PDF trước khi dùng «{name}».")
            self.action_open_pdf()
            if self.active_tab() is None:
                return
        if needs_document and not quiet:
            self._show_documents()
        if fn is not None:
            fn()

    def _command_handlers(self) -> dict[str, Callable[[], None]]:
        """Khoá lệnh → hàm xử lý (lệnh `_ACTION_DRIVEN_COMMANDS` gọi `QAction.trigger()`)."""
        on_tab = self._with_active_tab
        handlers: dict[str, Callable[[], None]] = {
            # Đọc
            "rotate_left": lambda: on_tab(lambda t: t.viewer.rotate_current_page(-90)),
            "rotate_right": lambda: on_tab(lambda t: t.viewer.rotate_current_page(90)),
            "read_mode": self.action_read_mode,
            "print": self.action_print,
            "doc_info": self.action_show_doc_info,
            # Chuyển đổi
            "convert_word": self.action_convert_to_docx,
            "convert_word_nd30": lambda: self.action_convert_to_docx_mode("nd30"),
            "convert_word_exact": lambda: self.action_convert_to_docx_mode("exact"),
            "convert_word_flow": lambda: self.action_convert_to_docx_mode("hybrid"),
            "ocr": self.action_ocr,
            "whats_new": lambda: self.whats_new.show_current(),
            "nd30_check": self.action_nd30_check,
            "verify_docx": self.action_verify_docx,
            "batch_convert": self.action_batch_convert,
            # Chỉnh sửa
            "undo": lambda: on_tab(lambda t: t.annot_controller.undo()),
            "redo": lambda: on_tab(lambda t: t.annot_controller.redo()),
            "organize": lambda: self.action_organize("organize"),
            "combine": lambda: self.action_organize("combine"),
            "split": lambda: self.action_organize("split"),
            "extract_pages": lambda: self.action_organize("extract"),
            "page_resize": self.action_page_resize,
            "embed_pdf_pages": self.action_embed_pdf_pages,
            "insert_pages_file": lambda: on_tab(lambda t: t._on_edit_sidebar_action("page_insert_file")),
            "replace_pages": lambda: on_tab(lambda t: t._on_edit_sidebar_action("page_replace")),
            "reverse_pages": lambda: on_tab(lambda t: t._on_edit_sidebar_action("page_reverse")),
            "page_labels": lambda: on_tab(lambda t: t._on_edit_sidebar_action("page_labels")),
            "scan": self.action_scan,
            "save": self.action_save,
            "save_as": self.action_save_as,
            "export_flattened": self.action_export_flattened,
            # Điền & Ký, Bảo mật
            "signatures": self.action_signature_library,
            "sig_inspect": lambda: self._open_inspector(True),
            # Hệ thống
            "open": self.action_open_pdf,
            "new_blank_pdf": self.action_new_blank_pdf,
            "close_tab": self.action_close_current_tab,
            "home": self.action_go_home,
            "quit": self.close,
            "zoom_in": lambda: on_tab(lambda t: t.viewer.zoom_in()),
            "zoom_out": lambda: on_tab(lambda t: t.viewer.zoom_out()),
            "fit_width": lambda: on_tab(lambda t: t.viewer.set_zoom_mode("fit_width")),
            "fit_page": lambda: on_tab(lambda t: t.viewer.set_zoom_mode("fit_page")),
            "open_zoom_fit_width": lambda: self.set_default_open_zoom("fit_width"),
            "open_zoom_fit_page": lambda: self.set_default_open_zoom("fit_page"),
            "pointer_select": lambda: self.activate_pointer_tool("select"),
            "pointer_hand": lambda: self.activate_pointer_tool("hand"),
            "toggle_sidebar": self.action_toggle_sidebar,
            "toggle_theme": self.action_toggle_theme,
            "palette": lambda: self.action_command_palette(""),
            "find": lambda: on_tab(lambda t: t.focus_search()),
            "panel_pages": lambda: on_tab(lambda t: t._on_rail_tab_clicked(0)),
            "panel_toc": lambda: on_tab(lambda t: t._on_rail_tab_clicked(1)),
            "panel_annotations": lambda: on_tab(lambda t: t._on_rail_tab_clicked(4)),
            "extract_text": self.action_extract_current_page_text,
            "edit_mode": self.action_edit_mode,
            "fill_mode": self.action_fill_sign,
            "github": lambda: self._open_link(f"https://github.com/{__github_repo__}"),
            "about": self.action_show_about,
        }
        for key in PDF_TOOL_DIALOGS:  # compress, watermark, page_numbers, protect, unlock
            handlers[key] = lambda k=key: self.action_pdf_tool(k)
        for cmd in commands.COMMANDS:
            if cmd.key.startswith("annot."):
                handlers[cmd.key] = lambda c=cmd: self._enter_annot_tool(c.key.split(".", 1)[1], c.tab)
        for key in _ACTION_DRIVEN_COMMANDS:
            handlers[key] = lambda k=key: self.command_actions[k].trigger()
        return handlers

    def _enter_annot_tool(self, tool: str, toolset: str) -> None:
        """Chọn công cụ chú thích (bật chế độ chỉnh sửa / Điền & Ký); «Tẩy» giữ bộ công cụ đang dùng."""
        tab = self.active_tab()
        if tab is None:
            return
        if tool == "eraser" and tab.edit_mode:
            toolset = tab.toolset
        tab.enter_edit_mode(tool, toolset)

    def action_edit_mode(self) -> None:
        """Ctrl+E: thẻ «Chỉnh sửa»; đang ở đó thì về thẻ «Đọc»."""
        tab = self.active_tab()
        if tab is None:
            return
        self.set_function_tab("read" if tab.edit_mode and tab.toolset == "edit" else "edit")

    def action_fill_sign(self) -> None:
        """Ctrl+Shift+F: luôn sang thẻ «Điền & Ký» (chỉ Ctrl+E bấm lại mới về thẻ «Đọc»)."""
        if self.active_tab() is None:
            self.run_command("fill_mode")
            return
        self.set_function_tab("fill")

    def action_signature_library(self) -> None:
        """Thư viện chữ ký — dùng được cả khi chưa mở tài liệu."""
        tab = self.active_tab()
        if tab is not None:
            tab.open_signature_library()
            return
        dlg = SignatureManagerDialog(fill_sign.SignatureLibrary(), None, self)
        dlg.exec()

    # ─── Chỉnh sửa PDF: lưu, sắp xếp & cắt ghép trang ─────────────────────

    def _update_tab_title(self, tab: PDFDocumentTab) -> None:
        idx = self.doc_tabs.indexOf(tab)
        if idx < 0:
            return
        name = tab.reader.path.name.replace("&", "&&")
        mark = "● " if tab.reader.has_unsaved_changes else ""
        self.doc_tab_bar.setTabText(idx, f"{mark}{name}")
        self.doc_tab_bar.setTabToolTip(idx, str(tab.reader.path))
        self.doc_tabs.setTabText(idx, name)
        self.doc_tabs.setTabToolTip(idx, str(tab.reader.path))

    def _save_tab(self, tab: PDFDocumentTab, path: Optional[Path] = None) -> bool:
        signed = tab.reader.has_digital_signature
        try:
            saved = tab.reader.save(path)
        except Exception as exc:
            QMessageBox.critical(
                self, "Không lưu được tệp",
                f"Không ghi được tệp PDF:\n{exc}\n\nTệp có thể đang mở ở chương trình khác hoặc chỉ cho phép đọc — "
                "hãy dùng «Lưu thành tệp mới…» (Ctrl+Shift+S).",
            )
            return False
        tab.after_save()
        self._update_tab_title(tab)
        self.settings.add_recent_file(saved)
        self._refresh_recent_menu()
        note = " — ghi bổ sung, chữ ký số gốc vẫn kiểm tra được" if signed and path is None else ""
        self._show_toast(f"💾 Đã lưu {saved.name}{note}")
        self._sync_toolbar_with_active_tab()
        return True

    def action_save(self) -> None:
        tab = self.active_tab()
        if tab is None:
            return
        if not tab.reader.has_unsaved_changes and not tab.reader.has_pending_view_rotations:
            self._show_toast("Không có thay đổi nào cần lưu.")
            return
        self._save_tab(tab)

    def action_save_as(self) -> None:
        tab = self.active_tab()
        if tab is None:
            return
        src = tab.reader.path
        default = str(src.with_name(f"{src.stem}_da_chinh_sua.pdf"))
        chosen, _ = QFileDialog.getSaveFileName(self, "Lưu thành tệp PDF mới", default, "Tài liệu PDF (*.pdf)")
        if not chosen:
            return
        target = Path(chosen).resolve()
        if target.suffix.lower() != ".pdf":
            target = target.with_suffix(".pdf")
        if target != src and self._tab_for_path(target) is not None:
            QMessageBox.warning(self, "Tệp đang mở", f"«{target.name}» đang mở ở tab khác — hãy đóng tab đó trước.")
            return
        if tab.reader.has_digital_signature and target != src:
            ok = QMessageBox.question(
                self, "Văn bản có chữ ký số",
                "Lưu thành tệp mới sẽ ghi lại toàn bộ tệp nên chữ ký số gốc không còn kiểm tra được.\n"
                "Muốn giữ chữ ký số, hãy dùng «Lưu» (Ctrl+S — ghi bổ sung vào tệp gốc).\n\nVẫn lưu thành tệp mới?",
            )
            if ok != QMessageBox.StandardButton.Yes:
                return
        self._save_tab(tab, target)

    def action_export_flattened(self) -> None:
        tab = self.active_tab()
        if tab is None:
            return
        src = tab.reader.path
        chosen, _ = QFileDialog.getSaveFileName(
            self, "Xuất bản làm phẳng chú thích", str(src.with_name(f"{src.stem}_lam_phang.pdf")),
            "Tài liệu PDF (*.pdf)",
        )
        if not chosen:
            return
        target = Path(chosen).resolve()
        if self._tab_for_path(target) is not None:
            QMessageBox.warning(self, "Tệp đang mở", f"«{target.name}» đang mở — hãy chọn tên khác.")
            return
        try:
            out = tab.reader.export_flattened(target)
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được tệp", str(exc))
            return
        self._show_toast(f"Đã xuất bản làm phẳng: {out.name} (chú thích đã vẽ vào nội dung trang)")

    def _tab_for_path(self, path: Path) -> Optional[PDFDocumentTab]:
        target = Path(path).resolve()
        for i in range(self.doc_tabs.count()):
            w = self.doc_tabs.widget(i)
            if isinstance(w, PDFDocumentTab) and w.reader.path == target:
                return w
        return None

    def _confirm_close_tab(self, tab: PDFDocumentTab) -> bool:
        """Hỏi lưu khi đóng tab có chú thích chưa lưu; trả về True nếu được phép đóng."""
        if not tab.reader.has_unsaved_changes:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Lưu thay đổi?")
        box.setText(f"Tài liệu «{tab.reader.path.name}» có chú thích / chỉnh sửa chưa lưu.")
        box.setInformativeText("Lưu vào tệp trước khi đóng?")
        btn_save = box.addButton("Lưu", QMessageBox.ButtonRole.AcceptRole)
        btn_discard = box.addButton("Không lưu", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Huỷ", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(btn_save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is btn_save:
            return self._save_tab(tab)
        return clicked is btn_discard

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - API Qt
        for i in range(self.doc_tabs.count()):
            w = self.doc_tabs.widget(i)
            if isinstance(w, PDFDocumentTab) and w.reader.has_unsaved_changes:
                self.doc_tabs.setCurrentIndex(i)
                self._show_documents()
                if not self._confirm_close_tab(w):
                    event.ignore()
                    return
        self.ocr_models.cancel_and_wait()
        self.updater.on_window_closing()
        super().closeEvent(event)

    def action_organize(self, mode: str = "organize") -> None:
        """Mở «Sắp xếp & cắt ghép trang» (mode: organize / combine / split / extract)."""
        tab = self.active_tab()
        sources = []
        files: List[str] = []
        if tab is not None and tab.reader.is_pdf:
            sources.append((str(tab.reader.path), tab.reader.doc, tab.reader.path.name))
        elif mode != "combine":
            chosen, _ = QFileDialog.getOpenFileName(self, "Chọn tệp PDF", "", "Tài liệu PDF (*.pdf)")
            if not chosen:
                return
            files.append(chosen)
        dlg = PageOrganizerDialog(
            self, sources=sources, files=files, mode=mode, theme=self.settings.theme,
            is_locked=lambda p: self._tab_for_path(p) is not None,
            overwrite_handler=self._overwrite_open_document,
        )
        if not dlg.exec():
            return
        paths = dlg.result_paths
        if dlg.result_kind == "file" and paths:
            self._show_toast(f"💾 Đã lưu {paths[0].name} ({paths[0].parent})")
            if dlg.open_results:
                self.open_pdf_path(paths[0])
        elif dlg.result_kind == "parts" and paths:
            folder = paths[0].parent
            self._show_toast(f"✂ Đã tách thành {len(paths)} tệp trong {folder}")
            if dlg.open_results:
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ─── Công cụ văn phòng: nén, dấu nước, đánh số trang, mật khẩu ───────

    def _tool_source(self) -> Optional[tuple[Optional[Path], Optional[str]]]:
        """Tệp nguồn cho công cụ PDF = tệp của tab đang đọc (hỏi lưu chú thích chưa lưu); None = huỷ."""
        tab = self.active_tab()
        if tab is None or not tab.reader.is_pdf:
            return None, None
        if tab.reader.has_unsaved_changes:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Icon.Question)
            box.setWindowTitle("Chú thích chưa lưu")
            box.setText(f"«{tab.reader.path.name}» có chú thích / chỉnh sửa chưa lưu.")
            box.setInformativeText("Công cụ đọc tệp trên đĩa — lưu trước để kết quả có cả các chỉnh sửa này?")
            btn_save = box.addButton("Lưu rồi tiếp tục", QMessageBox.ButtonRole.AcceptRole)
            btn_skip = box.addButton("Dùng bản đã lưu", QMessageBox.ButtonRole.DestructiveRole)
            box.addButton("Huỷ", QMessageBox.ButtonRole.RejectRole)
            box.setDefaultButton(btn_save)
            box.exec()
            clicked = box.clickedButton()
            if clicked is btn_save:
                if not self._save_tab(tab):
                    return None
            elif clicked is not btn_skip:
                return None
        return tab.reader.path, tab.reader.password

    def action_pdf_tool(self, key: str) -> None:
        """Mở hộp thoại công cụ PDF (`compress`, `watermark`, `page_numbers`, `protect`, `unlock`)."""
        dialog_cls = PDF_TOOL_DIALOGS.get(key)
        if dialog_cls is None:
            return
        picked = self._tool_source()
        if picked is None:
            return
        source, password = picked
        if source is None:
            chosen, _ = QFileDialog.getOpenFileName(
                self, f"{dialog_cls.TOOL_TITLE} — chọn tệp PDF", "", "Tài liệu PDF (*.pdf)"
            )
            if not chosen:
                return
            source = Path(chosen)
        dlg = dialog_cls(self, source=source, password=password,
                         is_locked=lambda p: self._tab_for_path(p) is not None)
        if not dlg.exec() or dlg.tool_result is None or not dlg.tool_result.written:
            return
        self._offer_open_result(dlg.TOOL_TITLE, dlg.result_summary(), Path(dlg.tool_result.output_path),
                                dlg.result_password)

    def _offer_open_result(self, title: str, summary: str, out: Path, password: Optional[str] = None) -> None:
        answer = QMessageBox.question(
            self, title, f"{summary}\n\nĐã lưu: {out}\n\nMở tệp kết quả thành tab mới?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.open_pdf_path(out, password=password)
        else:
            self._show_toast(f"💾 Đã lưu {out.name} ({out.parent})")

    def _overwrite_open_document(self, path: Path, data: bytes) -> bool:
        """Ghi đè một tệp đang mở trong tab bằng kết quả sắp xếp trang rồi mở lại đúng vị trí."""
        tab = self._tab_for_path(path)
        if tab is None:
            return False
        answer = QMessageBox.question(
            self, "Ghi đè tài liệu đang mở?",
            f"Ghi đè «{path.name}» bằng kết quả sắp xếp / cắt ghép trang?\n"
            "Chú thích chưa lưu của tab đã được gộp vào kết quả.",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return False
        idx = self.doc_tabs.indexOf(tab)
        page = tab.viewer.current_page
        self.close_tab_at(idx, force=True)
        target = Path(path).resolve()
        tmp = target.with_name(f".{target.stem}.qtpdfpro-tmp.pdf")
        try:
            tmp.write_bytes(data)
            os.replace(tmp, target)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            QMessageBox.critical(self, "Không ghi được tệp", str(exc))
            self.open_pdf_path(target)
            return False
        new_tab = self.open_pdf_path(target)
        if new_tab is not None:
            cur = self.doc_tabs.indexOf(new_tab)
            if 0 <= idx < self.doc_tabs.count() and cur != idx:
                self.doc_tab_bar.moveTab(cur, idx)
            new_tab.viewer.go_to_page(min(page, new_tab.reader.page_count - 1))
        return True

    def _open_inspector(self, overlay: bool) -> None:
        tab = self.active_tab()
        if tab is None:
            return
        self.action_toggle_layout_overlay(overlay)
        tab.sidebar_tabs.setVisible(True)
        tab.sidebar_tabs.setCurrentIndex(3)
        tab._sync_rail_buttons()

    def _pick_pdf_for_tool(self, title: str) -> Optional[Path]:
        tab = self.active_tab()
        if tab is not None:
            return tab.reader.path
        chosen, _ = QFileDialog.getOpenFileName(self, title, "", "Tài liệu PDF (*.pdf)")
        return Path(chosen) if chosen else None

    def action_nd30_check(self) -> None:
        pdf = self._pick_pdf_for_tool("Chọn văn bản PDF cần kiểm tra thể thức NĐ30")
        if pdf is None:
            return
        dlg = ND30ReportDialog(pdf, parent=self)
        dlg.convertRequested.connect(lambda: self._convert_path_with_mode(pdf, "nd30"))
        dlg.exec()

    def action_verify_docx(self) -> None:
        pdf = self._pick_pdf_for_tool("Chọn tệp PDF gốc")
        if pdf is None:
            return
        default_docx = str(pdf.with_suffix(".docx"))
        docx, _ = QFileDialog.getOpenFileName(
            self, "Chọn tệp Word (.docx) cần kiểm chứng với PDF", default_docx, "Tài liệu Word (*.docx)"
        )
        if not docx:
            return
        if not is_ms_word_available():
            QMessageBox.information(
                self,
                "Cần Microsoft Word",
                "Kiểm chứng bố cục cần Microsoft Word để dựng lại tệp DOCX đúng như khi mở trong Word.",
            )
            return
        LayoutVerifyDialog(pdf, docx, self).exec()

    def action_save_searchable(self) -> None:
        """Tài liệu ảnh quét → «Lưu thành PDF tìm kiếm được»: hộp thoại OCR (kết quả PDF), trang đã nhận dạng ngầm
        khi xem (`PDFDocumentTab.ocr_layer`) được dùng lại thay vì nhận dạng lại."""
        tab = self.active_tab()
        factory = None
        if tab is not None and tab.ocr_layer.pages and self.ocr_models.is_installed():
            pages = dict(tab.ocr_layer.pages)
            factory = lambda: CachedOcrEngine(pages, shared_ocr_engine)  # noqa: E731
        self.action_ocr(engine_factory=factory)

    def action_ocr(self, engine_factory: Optional[Callable[[], object]] = None) -> None:
        """Ctrl+Shift+R: OCR tiếng Việt — lần đầu tự tải ngầm bộ mô hình (~88 MB); nhận dạng tệp của tab đang đọc."""
        self.ocr_models.ensure_started()
        picked = self._tool_source()
        if picked is None:
            return
        source, password = picked
        dlg = OcrDialog(self, source=source, password=password, models=self.ocr_models,
                        is_locked=lambda p: self._tab_for_path(p) is not None, engine_factory=engine_factory)
        if not dlg.exec() or dlg.ocr_result is None:
            return
        res = dlg.ocr_result
        out = Path(res.output_path)
        if res.output_kind == "pdf":
            self._offer_open_result(dlg.TOOL_TITLE, dlg.result_summary(), out, dlg.source_password)
            return
        answer = QMessageBox.question(self, dlg.TOOL_TITLE, f"{dlg.result_summary()}\n\nĐã lưu: {out}\n\nMở tệp kết quả?")
        if answer == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(out)))
        else:
            self._show_toast(f"💾 Đã lưu {out.name} ({out.parent})")

    def action_batch_convert(self) -> None:
        """Mở hộp thoại chuyển đổi hàng loạt nhiều tệp PDF sang Word."""
        BatchConvertDialog(self.settings, parent=self).exec()

    def action_scan(self) -> None:
        """Ctrl+Shift+D: Mở hộp thoại Scan tài liệu (WIA đa thiết bị — Mặt kính / ADF)."""
        tab = self.active_tab()
        has_doc = tab is not None and tab.reader.is_pdf and not tab.reader.is_closed
        dlg = ScanDialog(self.settings, has_active_doc=has_doc, parent=self)

        def _on_pdf_saved(path: str, open_in_app: bool) -> None:
            if open_in_app:
                self.open_pdf_path(path)
                self._show_toast(f"📄 Đã mở bản scan: {Path(path).name}")

        def _on_insert_pages(pdf_bytes: bytes) -> None:
            import fitz

            target = self.active_tab()
            if target is None or not target.reader.is_pdf or target.reader.is_closed:
                return
            cur = target.viewer.current_page
            src = fitz.open("pdf", pdf_bytes)
            inserted = src.page_count
            try:
                target.annot_controller.session.run_doc_operation(
                    "Chèn trang từ máy scan",
                    cur,
                    lambda d: d.insert_pdf(src, start_at=cur + 1),
                )
            finally:
                src.close()
            target.reader.invalidate_all()
            target._refresh_after_page_edit(
                cur + 1,
                f"Đã chèn {inserted} trang vừa scan — Ctrl+Z hoàn tác, Ctrl+S để lưu.",
                rebuild_thumbs=True,
            )
            self._show_toast(f"📄 Đã chèn {inserted} trang vừa scan vào {target.reader.path.name}")

        dlg.pdfSaved.connect(_on_pdf_saved)
        dlg.insertPagesRequested.connect(_on_insert_pages)
        try:
            dlg.exec()
        finally:
            dlg.deleteLater()

    def action_command_palette(self, query: str = "") -> None:
        dlg = CommandPaletteDialog(self, query=query, has_document=self.active_tab() is not None)
        geo = self.geometry()
        dlg.move(geo.x() + (geo.width() - dlg.width()) // 2, geo.y() + 90)
        if dlg.exec() and dlg.selected_key:
            if dlg.selected_key == SEARCH_IN_DOCUMENT_KEY:
                self._search_in_document(dlg.search_text)
            else:
                self.run_command(dlg.selected_key)

    def _show_toast(self, text: str, msec: int = 3200) -> None:
        if self._toast is None:
            self._toast = QLabel(self)
            self._toast.setObjectName("toast")
            self._toast.setWordWrap(True)
            self._toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._toast.setText(text)
        self._toast.setMaximumWidth(560)
        self._toast.adjustSize()
        w = min(560, max(320, self._toast.sizeHint().width() + 24))
        self._toast.resize(w, self._toast.heightForWidth(w) + 20)
        self._toast.move((self.width() - self._toast.width()) // 2, self.height() - self._toast.height() - 48)
        self._toast.show()
        self._toast.raise_()
        self.statusBar().showMessage(text, msec)
        QTimer.singleShot(msec, self._toast.hide)

    def _open_link(self, url: str) -> None:
        QDesktopServices.openUrl(QUrl(url))

    # ─── Các hành động trên Menu & Thanh công cụ ───────────────────────────

    def action_go_home(self) -> None:
        if self.stack.currentWidget() is self.home_page and self.doc_tabs.count() > 0:
            self._show_documents()
        else:
            self._show_home()

    def action_open_pdf(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(self, "Chọn tệp PDF để mở", "", "Tài liệu PDF (*.pdf);;Tất cả các tệp (*.*)")
        for f in files:
            self.open_pdf_path(f)

    def action_new_blank_pdf(self) -> None:
        """Ctrl+N: Tạo tài liệu PDF trắng mới theo khổ giấy chọn sẵn (A4, A5…)."""
        dlg = InsertBlankPageDialog(for_new_doc=True, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        docs_dir = Path.home() / "Documents"
        base_dir = docs_dir if docs_dir.is_dir() else Path.home()
        preset_slug = "tuy_chinh" if vals["preset"] == "custom" else str(vals["preset"]).lower()
        default_path = str(base_dir / f"Tai_lieu_{preset_slug}.pdf")
        chosen, _ = QFileDialog.getSaveFileName(self, "Lưu tài liệu PDF mới", default_path, "Tài liệu PDF (*.pdf)")
        if not chosen:
            return
        target = Path(chosen).resolve()
        if target.suffix.lower() != ".pdf":
            target = target.with_suffix(".pdf")
        if self._tab_for_path(target) is not None:
            QMessageBox.warning(self, "Tệp đang mở", f"«{target.name}» đang mở ở tab khác — hãy chọn tên khác.")
            return
        try:
            data = page_edit.create_blank_pdf_bytes(
                preset=vals["preset"],
                orientation=vals["orientation"],
                width_mm=vals["width_mm"],
                height_mm=vals["height_mm"],
                page_count=vals["count"],
            )
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except Exception as exc:
            QMessageBox.critical(self, "Không tạo được tệp PDF", str(exc))
            return
        tab = self.open_pdf_path(target)
        if tab is not None:
            self.set_function_tab("edit")
            self._show_toast(f"📄 Đã tạo {target.name} ({vals['count']} trang khổ {vals['preset']}).")

    def action_page_resize(self) -> None:
        """Đổi khổ giấy (A4, A5, A3, Letter hoặc mm tuỳ chỉnh) cho trang hiện tại hoặc nhiều trang."""
        tab = self.active_tab()
        if tab is None or not tab.reader.is_pdf or tab.reader.is_closed:
            return
        cur = tab.viewer.current_page
        w, h = tab.reader.get_page_size(cur)
        dlg = PageSizeDialog(w, h, tab.reader.page_count, cur + 1, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        try:
            changed = tab.reader.resize_pages_in_doc(cur, **vals)
        except Exception as exc:
            QMessageBox.warning(self, "Không đổi được khổ giấy", str(exc))
            return
        tab._refresh_after_page_edit(
            cur,
            f"Đã đổi khổ giấy {changed} trang — Ctrl+Z hoàn tác, Ctrl+S để lưu.",
            rebuild_thumbs=True,
        )
        self._sync_toolbar_with_active_tab()

    def action_embed_pdf_pages(self) -> None:
        """Import 1 hoặc nhiều trang từ tệp PDF khác đặt lên trang hiện tại (kéo 8 tay nắm chỉnh cỡ)."""
        import fitz

        tab = self.active_tab()
        if tab is None or not tab.reader.is_pdf or tab.reader.is_closed:
            return
        cur = tab.viewer.current_page
        w, h = tab.reader.get_page_size(cur)
        open_pdfs: list[tuple[str, str]] = []
        for i in range(self.doc_tabs.count()):
            other = self.doc_tabs.widget(i)
            if isinstance(other, PDFDocumentTab) and other.reader.is_pdf and not other.reader.is_closed:
                open_pdfs.append((str(other.reader.path), f"{other.reader.path.name} ({other.reader.page_count} trang)"))
        dlg = EmbedPdfDialog(w, h, open_pdfs=open_pdfs, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        vals = dlg.values()
        src_path = Path(vals["source_path"])
        try:
            src_doc = fitz.open(str(src_path))
        except Exception as exc:
            QMessageBox.warning(self, "Không mở được tệp PDF nguồn", str(exc))
            return
        try:
            if src_doc.needs_pass:
                pwd, ok = QInputDialog.getText(
                    self, "Tệp nguồn có mật khẩu", f"Nhập mật khẩu để mở «{src_path.name}»:", QLineEdit.EchoMode.Password
                )
                if not ok or not src_doc.authenticate(pwd):
                    QMessageBox.warning(self, "Sai mật khẩu", "Không mở khoá được tệp PDF nguồn.")
                    return
            page_indices = parse_page_selection(vals["pages_spec"], src_doc.page_count)
            if vals.get("ensure_a4"):
                tab.reader.resize_pages_in_doc(
                    cur, preset="A4", orientation="portrait", scale_mode="fit", pages_spec=str(cur + 1)
                )
            border_color = "#CBD5E1" if vals["border"] else None
            border_width = 0.6 if vals["border"] else 0.0
            xrefs = tab.annot_controller.session.embed_pdf_pages(
                cur,
                src_doc,
                page_indices,
                source_name=src_path.name,
                layout_mode=vals["layout_mode"],
                margin_mm=vals["margin_mm"],
                gap_mm=vals["gap_mm"],
                border_color=border_color,
                border_width=border_width,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Không chèn được trang PDF", str(exc))
            return
        finally:
            src_doc.close()

        tab.enter_edit_mode("select", "edit")
        if xrefs:
            tab.annot_controller.select(cur, xrefs[-1])
        tab._refresh_after_page_edit(
            cur,
            f"Đã chèn {len(xrefs)} trang PDF từ «{src_path.name}» — kéo 8 tay nắm để phóng to/thu nhỏ, Ctrl+Z hoàn tác.",
            rebuild_thumbs=bool(vals.get("ensure_a4")),
        )
        self._sync_toolbar_with_active_tab()

    def action_convert_to_docx_mode(self, mode: str = "auto") -> None:
        tab = self.active_tab()
        if tab is None:
            chosen, _ = QFileDialog.getOpenFileName(self, "Chọn tệp PDF cần chuyển sang Word (.docx)", "", "Tài liệu PDF (*.pdf)")
            if not chosen:
                return
            tab = self.open_pdf_path(chosen)
            if tab is None:
                return
        self._open_convert_dialog(tab, mode)

    def _convert_path_with_mode(self, pdf: Path, mode: str) -> None:
        tab = self.open_pdf_path(pdf)
        if tab is not None:
            self._open_convert_dialog(tab, mode)

    def action_convert_to_docx(self) -> None:
        self.action_convert_to_docx_mode(self.settings.default_convert_mode)

    def _open_convert_dialog(self, tab: PDFDocumentTab, mode: Optional[str]) -> None:
        dlg = ConvertToDocxDialog(
            pdf_path=tab.reader.path,
            total_pages=tab.reader.page_count,
            current_page=tab.viewer.current_page,
            settings=self.settings,
            parent=self,
            initial_mode=mode,
        )
        dlg.exec()

    def action_prev_page(self) -> None:
        tab = self.active_tab()
        if tab is not None and tab.viewer.current_page > 0:
            tab.viewer.go_to_page(tab.viewer.current_page - 1)

    def action_next_page(self) -> None:
        tab = self.active_tab()
        if tab is not None and tab.viewer.current_page < tab.reader.page_count - 1:
            tab.viewer.go_to_page(tab.viewer.current_page + 1)

    def _on_spin_page_changed(self, val_1based: int) -> None:
        tab = self.active_tab()
        if tab is not None:
            tab.viewer.go_to_page(val_1based - 1)

    def _on_zoom_combo_activated(self, index: int) -> None:
        data = self.zoom_combo.itemData(index)
        tab = self.active_tab()
        if tab is not None and isinstance(data, tuple):
            mode, pct = data
            tab.viewer.set_zoom_mode(mode, pct)

    def _search_in_document(self, query: str) -> None:
        """Tìm `query` trong tài liệu đang mở (ngăn «Tìm kiếm» bên phải)."""
        query = query.strip()
        if not query:
            return
        tab = self.active_tab()
        if tab is not None:
            self._show_documents()
            tab.sidebar_tabs.setVisible(True)
            tab.sidebar_tabs.setCurrentIndex(2)
            tab._sync_rail_buttons()
            tab.search_input.setText(query)
            tab.run_search()
        else:
            self.action_command_palette(query)

    def action_toggle_sidebar(self) -> None:
        tab = self.active_tab()
        if tab is not None:
            tab.sidebar_tabs.setVisible(not tab.sidebar_tabs.isVisible())
            tab._sync_rail_buttons()

    def action_read_mode(self) -> None:
        """Chế độ đọc tập trung: ẩn bảng phụ và bật/tắt toàn màn hình."""
        tab = self.active_tab()
        entering = not self.isFullScreen()
        if entering:
            self.function_bar.setVisible(False)
        elif self.stack.currentWidget() is self.doc_tabs:  # chỉ hiện lại khi đang xem tài liệu (Trang chủ ẩn sẵn)
            self.function_bar.setVisible(True)
        if tab is not None:
            tab.sidebar_tabs.setVisible(not entering)
            tab._sync_rail_buttons()
        if entering:
            self.showFullScreen()
            self._show_toast("Chế độ đọc tập trung — nhấn F11 để thoát.")
        else:
            self.showNormal()

    def action_toggle_layout_overlay(self, checked: bool) -> None:
        self.settings.show_layout_overlay = checked
        self.settings.save()
        self.act_toggle_overlay.blockSignals(True)
        self.act_toggle_overlay.setChecked(checked)
        self.act_toggle_overlay.blockSignals(False)
        for i in range(self.doc_tabs.count()):
            w = self.doc_tabs.widget(i)
            if isinstance(w, PDFDocumentTab):
                w.chk_overlay.blockSignals(True)
                w.chk_overlay.setChecked(checked)
                w.chk_overlay.blockSignals(False)
                w.viewer.set_show_layout_overlay(checked)
        tab = self.active_tab()
        if checked and tab is not None:  # bật lớp phủ → hiện luôn ngăn «Soi bố cục» (không có nút riêng ở thanh dọc)
            tab.sidebar_tabs.setVisible(True)
            tab.sidebar_tabs.setCurrentIndex(3)
            tab._sync_rail_buttons()

    def action_toggle_theme(self) -> None:
        self._apply_theme("light" if self.settings.theme == "dark" else "dark")
        self.settings.save()

    def action_print(self) -> None:
        """Hộp thoại «In tài liệu» cho tab đang mở (in cả chú thích chưa lưu)."""
        tab = self.active_tab()
        if tab is None:
            return
        dlg = PrintDialog(
            tab.reader.doc,
            self.settings,
            doc_name=tab.reader.path.name,
            doc_path=str(tab.reader.path),
            current_page=tab.viewer.current_page,
            theme=self.settings.theme,
            parent=self,
        )
        try:
            if dlg.exec() and dlg.result_message:
                self._show_toast(dlg.result_message)
        finally:
            dlg.deleteLater()  # không giữ bản chụp tài liệu & ảnh xem trước sau khi đóng

    def action_show_doc_info(self) -> None:
        tab = self.active_tab()
        if tab is None:
            self._show_toast("Hãy mở một tệp PDF để xem thuộc tính.")
            return
        DocumentInfoDialog(tab.reader.get_info(), self).exec()

    def action_extract_current_page_text(self) -> None:
        tab = self.active_tab()
        if tab is None:
            return
        cur = tab.viewer.current_page
        txt = tab.reader.get_page_text(cur)
        PageTextDialog(f"Văn bản Trang {cur + 1}/{tab.reader.page_count} — {tab.reader.path.name}", txt, self).exec()

    def action_close_current_tab(self) -> None:
        if self.doc_tabs.count() > 0:
            self.close_tab_at(self.doc_tabs.currentIndex())

    def action_show_about(self) -> None:
        AboutDialog(self).exec()

    def _refresh_recent_menu(self) -> None:
        self.recent_menu.clear()
        existing = [p for p in self.settings.recent_files if Path(p).exists()]
        if not existing:
            empty_act = QAction("(Chưa có tệp gần đây)", self)
            empty_act.setEnabled(False)
            self.recent_menu.addAction(empty_act)
            return
        for p in existing:
            act = QAction(p.replace("&", "&&"), self)
            act.triggered.connect(lambda _chk=False, path=p: self.open_pdf_path(path))
            self.recent_menu.addAction(act)

    def _refresh_welcome_recent_list(self) -> None:
        if hasattr(self, "home_page"):
            self.home_page.set_recent_files(self.settings.recent_files, has_open_docs=self.doc_tabs.count() > 0)

    # ─── Kéo thả tệp PDF vào cửa sổ ────────────────────────────────────────

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 - API Qt
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".pdf"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 - API Qt
        for url in event.mimeData().urls():
            local_file = url.toLocalFile()
            if local_file.lower().endswith(".pdf"):
                self.open_pdf_path(local_file)
        event.acceptProposedAction()
