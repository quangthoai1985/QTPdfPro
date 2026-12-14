# Lịch sử thay đổi (Changelog)

Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/); phiên bản theo [SemVer](https://semver.org/lang/vi/).
**Quy tắc bắt buộc cho mọi Agent**: Sau mỗi phiên làm việc, phải cập nhật mục mới **ở trên cùng** của tệp này (ngày giờ, việc đã làm, kết quả test, lỗi gặp phải, việc còn dở), cập nhật [CLAUDE.md](CLAUDE.md), rồi `git commit` và `git push` lên GitHub.

---

## [Chưa phát hành]

### Việc còn dở / Ưu tiên kế tiếp cho Agent phiên sau (cập nhật 2026-12-14)
1. ~~**Phát hành**~~ — đã phát hành **v1.8.0** ngày 2026-12-14.
2. ~~**Hoàn thiện công cụ «Chọn chữ»**~~ — xong 2026-11-08 tối. Còn: Ctrl+A lần hai = cả tài liệu, chọn liền qua trang ở chế độ xem một trang.
3. **Kiểm thử engine NĐ30 trên văn bản thật** (PDF ký số VGCA, PDF xuất từ phần mềm quản lý văn bản, PDF in từ LibreOffice): chạy `python -m qtpdfpro.cli convert <tệp> --mode nd30 --verify-layout` (hoặc `cli batch <thư mục> --verify-layout`) và xử lý các trường hợp «Lệch nhỏ».
4. **Lộ trình** (`docs/DE_XUAT_TINH_NANG.md`): **Xem 2 trang song song**, ~~**V1**~~ (xong v1.4.0), **V2** thông báo «Đã lưu», phần còn lại của **A3** (dấu nước ảnh), **A6** giai đoạn 2 (điền AcroForm); sau đó **B1** (áp công cụ trên tab có Hoàn tác), **B2** (so sánh 2 PDF), **V5** (trang quản lý mô-đun), **B4** (ký số USB token, v2.0). OCR: thử thêm bản scan mờ / nghiêng / có bảng, dựng bảng Word từ trang scan. In thử 1 trang ra giấy trên máy in thật khi người dùng đồng ý.
   - «Chỉnh sửa PDF» mở rộng: ~~đổi cỡ hộp chữ/hình bằng tay nắm~~ (xong v1.7.0), sửa kiểu dáng chú thích đã có, sao chép/dán đối tượng (`Ctrl+C`/`Ctrl+V`), ~~sửa chữ gốc trên trang PDF~~ (xong 2026-12-14, từng dòng), ~~chọn phông bất kỳ của Windows~~ (xong 2026-12-14), dấu đóng có ảnh chữ ký.
5. Tuỳ chọn: chuyển hàng loạt song song bằng nhiều tiến trình (`ProcessPoolExecutor`, cần `multiprocessing.freeze_support()` cho bản PyInstaller); ký số (code signing) bộ cài để SmartScreen không cảnh báo.

---

## [1.8.0] — 2026-12-14 (Sửa chữ & ảnh có sẵn, Cập nhật/Gỡ dấu, thao tác trang mới, chọn mọi phông Windows đủ chữ Việt, thu phóng mặc định khi mở PDF)

### Chọn mọi phông Windows có đủ chữ tiếng Việt
- **Lõi `core/system_fonts.py`** (không Qt): quét `%WINDIR%\Fonts` + phông cài riêng `%LOCALAPPDATA%\Microsoft\Windows\Fonts` (hoặc chỉ `QT_PDF_PRO_FONT_DIR`), đọc tên họ (nameID 1 — nhóm Thường/Đậm/Nghiêng/Đậm nghiêng như Word), kiểu, độ đậm `usWeightClass`, quyền nhúng `fsType`, và kiểm đủ 134 chữ cái tiếng Việt có dấu bằng bộ đọc `cmap` thô định dạng 4/12 (`_cmap_has_all`, nhanh hơn `getBestCmap` hàng chục lần, khớp 100% trên 162 tệp thử). Lưu đệm `<dữ liệu>/font_cache.json` theo (kích thước, mtime); quét một lần mỗi tiến trình (~1,9 giây cho ~1.300 tệp lần đầu, ~0,5 giây khi có đệm). Máy phát triển: 500 họ phông đủ chữ Việt (Calibri, Cambria, Segoe UI, Tahoma, Roboto, các bộ SVN-/UTM…).
  - `resolve_face(họ, đậm, nghiêng)`: họ thiếu kiểu → dùng kiểu gần nhất + **giả lập** đậm (tô viền chữ `2 Tr`) / nghiêng (trượt ma trận chữ 12°) — cả chữ đóng (`_TextStamps`) lẫn hộp chữ/dấu đóng dựng bằng `insert_htmlbox` (`annotations._apply_fake_styles`, vì MuPDF không tự giả lập với `@font-face`).
  - `family_for_pdf_font`: «Sửa chữ & ảnh có sẵn» giữ đúng phông gốc nếu máy có cài (`Calibri-Bold` → Calibri), không thì Arial / Times / Courier như trước.
  - Khoá cũ `sans`/`serif`/`mono` giữ nguyên (kiểu dáng đã lưu, JSON CLI); họ khác dùng chính tên họ. Họ chưa cài trên máy → tự lùi về Arial.
- **Giao diện `ui/font_picker.py`**: `FontComboBox` — Arial / Times New Roman / Courier New đứng đầu, sau đó mọi phông đủ chữ Việt; mỗi mục vẽ bằng chính phông đó (delegate — chỉ vẽ mục đang hiện), gõ để tìm (khớp một phần); danh mục quét ở luồng nền (`FontCatalog`), trong lúc chờ vẫn chọn được 3 phông quen. Thay ô phông ở: thanh kiểu dáng hộp chữ / chữ điền / **dấu đóng** (mới hiện ô phông), hộp thoại sửa dòng chữ, đầu & chân trang, dấu nước, đánh số trang.
- **CLI**: lệnh mới `fonts [--all] [--json] [--refresh] [--check HỌ --text "…"]`; `--font` của `watermark`, `number`, `header-footer` nhận tên họ phông bất kỳ; `edit-text --font`.
- **Đóng gói**: `build.bat` thêm `--hidden-import` 3 bảng fontTools nạp động (`_n_a_m_e`, `O_S_2f_2`, `_h_e_a_d`).
- **Test**: `tests/test_system_fonts.py` (8 bài, quét thư mục phông tạm chép từ Windows).
- **Lỗi gặp & cách xử lý**: (1) `TTFont.getBestCmap` dựng tên glyph cho mọi mã → quét 5,5 giây, chạy nền thì tranh GIL làm luồng giao diện chậm hàng chục giây → tự đọc `cmap` thô; (2) gán `FontRole` cho ~500 mục `QComboBox` làm Qt nạp mọi phông khi dựng bố cục → mở một tệp PDF chậm thêm 12 giây → vẽ phông xem trước trong delegate; (3) fontTools in hàng trăm cảnh báo dấu thời gian khi quét → hạ mức log trong lúc quét.
- **Đã chạy thử bản `.exe` đóng gói**: mở PDF với thư mục dữ liệu tạm → `font_cache.json` đọc được 1.290 tệp phông, 716 tệp đủ chữ Việt (như chạy từ mã nguồn).
- **Còn dở**: chữ ký «Gõ tên» vẫn chỉ dùng bộ phông viết tay riêng (`SCRIPT_FONTS`).

### Học mục «Edit» của PdfCraft: sửa chữ & ảnh có sẵn, Cập nhật/Gỡ dấu, thao tác trang mới, tuỳ chọn thu phóng khi mở PDF
- **Khảo sát** `crates/engine/src/catalog.rs` của PdfCraft (nhóm «edit» + phần trang của «organize») → bổ sung những gì app còn thiếu:
  - **Sửa chữ & ảnh có sẵn trên trang (`core/content_edit.py`, công cụ `edit_content` phím `E`, nút «Sửa chữ && ảnh» thẻ Chỉnh sửa + đầu bảng Chỉnh sửa bên trái)**: rê chuột hiện khung nét đứt (xanh = dòng chữ, tím = ảnh); nhấp dòng chữ → `EditTextLineDialog` (nội dung, phông Arial/Times/Courier, cỡ, đậm/nghiêng, màu; để trống = xoá dòng) → `replace_text_line` xoá đúng chữ của dòng bằng `apply_redactions` (giữ ảnh, nét vẽ; khung che thu 40% giữa chiều cao để không ăn dòng kề) rồi đặt chữ mới cùng chân chữ/lề trái bằng `_TextStamps` (phông Windows nhúng tập con, đủ tiếng Việt; phông TCVN3 tự đổi sang Unicode). Từ chối dòng không nằm ngang và trang còn vùng che chưa áp dụng. Nhấp ảnh → menu «Thay ảnh khác…» / «Xoá ảnh khỏi trang» (`replace_image`, `delete_image`). Hoàn tác/Làm lại qua `EditSession.run_doc_operation`.
  - **Cập nhật & Gỡ bỏ đầu/chân trang, dấu nước, nền trang, số Bates (`core/stamp_layers.py`)**: nội dung app đóng lên trang được gắn lớp OCG có tên (`QTPdfPro · …`, tham số `oc` của `show_pdf_page`) → gỡ đúng phần đó (làm rỗng Form XObject bọc ngoài) mà không đụng nội dung gốc; «Cập nhật» = gỡ cũ + đóng mới (`replace_existing=True`). Nền trang viết lại: dựng mọi trang nền trên tài liệu tạm trước rồi mới đặt (tránh lỗi «source object number out of range»), nền nằm dưới nội dung, đúng cả trang `/Rotate`.
  - **Bates nhiều tệp** (`bates_files`): đánh số liên tục qua nhiều PDF, ghi `<tên>_bates.pdf`.
  - **Trang**: chèn trang từ tệp PDF khác (`insert_pages_from_pdf`, `InsertPagesDialog`), thay trang bằng trang của tệp khác (`replace_pages`, `ReplacePagesDialog`), đảo thứ tự trang (`reverse_pages`), nhãn trang i, ii, 1, 2, PL-1… (`set_page_labels`, `PageLabelsDialog` có xem trước). Lệnh mới trong `commands.py`: `insert_pages_file`, `replace_pages`, `reverse_pages`, `page_labels` (biểu tượng Lucide mới `arrow-down-up`, `tag`).
  - **CLI (`qtpdfpro/cli_content.py`)**: `header-footer`, `bates` (nhiều tệp → thư mục), `background`, `remove-stamp --kind`, `insert-pages`, `replace-pages`, `reverse`, `labels --rules/--clear/--list`, `edit-text --find/--replace`, `images --list/--replace XREF --with anh/--delete`; đều có `--json`, `--password`, `--force`.
- **Tuỳ chọn «Thu phóng khi mở PDF»: Vừa ngang / Vừa trang** (thiết lập `default_zoom_mode` có sẵn nhưng trước đây không có chỗ chỉnh): ☰ → Cài đặt → «Thu phóng khi mở PDF», hoặc chuột phải ô thu phóng trên thanh chức năng; lưu vào `settings.json`, áp ngay cho tab đang xem và mọi tệp mở sau đó (`MainWindow.set_default_open_zoom`, lệnh `open_zoom_fit_width`/`open_zoom_fit_page`).
- **Test**: `tests/test_content_edit.py` (11 bài: lớp dấu thêm/cập nhật/gỡ kể cả trang xoay, nền ảnh dưới chữ, chèn/thay/đảo trang, nhãn trang, sửa dòng chữ giữ dòng kề, thay/xoá ảnh, Bates nhiều tệp, toàn bộ lệnh CLI, giao diện: thu phóng khi mở, công cụ sửa chữ & ảnh, thao tác bảng Chỉnh sửa có Hoàn tác + lưu).
- **Lỗi gặp & cách xử lý**: (1) `page.replace_image` của PyMuPDF để lại bản ảnh trùng nội dung trong tài nguyên trang và `get_image_info` báo nhầm xref đó → `delete_image` xoá mọi ảnh của trang trùng dữ liệu; (2) `QMenu.exec` gán đè ở lớp không có tác dụng trong test (menu thật hiện và chờ) → tách `_choose_image_action` để test thay.
- **Còn dở**: ~~chọn phông chữ mới chỉ có 3 họ~~ (xong cùng ngày — mục trên). Chưa làm «Set page boxes» (MediaBox/TrimBox…) của PdfCraft.

---

## [1.7.0] — 2026-11-17 (Đổi khổ giấy, Tạo PDF trắng, Import PDF lên trang, 8 tay nắm & Kéo thả vị trí trang in)

### Tính năng mới & Cải tiến
- **Tuỳ chỉnh tỷ lệ (5–400%) & kéo thả trực tiếp vị trí trang in trên bản xem trước (`core/printing.py`, `ui/print_dialog.py`, `cli.py`)**:
  - Thêm chế độ `"custom": "Tuỳ chỉnh tỷ lệ & vị trí"` vào `SCALE_MODES`, bổ sung `ALIGN_POSITIONS` (9 vị trí neo: tâm, 4 góc, 4 cạnh) và `custom_scale` (`5.0–400.0%`), `position_anchor`, `offset_x_pt`, `offset_y_pt` trong `PrintOptions` (cố ý không đưa vào `REMEMBERED_KEYS` để không nhớ nhầm toạ độ cũ giữa các lần mở); cập nhật `plan_print()`, `PrintPlan.summary()`, `PrintPlan.to_dict()`.
  - Nâng cấp `PrintPreviewView`: hỗ trợ nắm kéo trang nội dung tới bất kỳ vị trí nào trên tờ giấy (bắt dính `≤ 4.0 pt` vào lề vùng in / mép giấy / tâm trang; giữ `Alt` để kéo tự do), 8 tay nắm góc/cạnh thu phóng giữ nguyên tỷ lệ (5–400%), lăn chuột ±5%, vẽ khung nét đứt và badge `% · W×H mm · (X, Y) mm`, phát tín hiệu `placementChanged`.
  - Nâng cấp `PrintDialog`: thêm bảng điều khiển tuỳ chỉnh (`custom_box`) gồm `scale_pct_spin`, nút «Vừa giấy», `align_combo` (9 góc + «Tự do (kéo chuột)»), nhập trực tiếp tọa độ `X`/`Y (mm)`, nút đặt lại «Giữa»; đồng bộ hai chiều với thao tác kéo trên bản xem trước; kết xuất và in ra `QPrinter` / PDF đúng `sheet.target`.
  - Bổ sung `--scale custom`, `--scale-percent`, `--align`, `--offset-mm X,Y` cho lệnh `cli print`.
- **Đổi khổ giấy trang (`core/page_edit.py` -> `resize_pages_in_doc`, `PageSizeDialog`, CLI `resize`)**:
  - Hỗ trợ đổi trang hiện tại, khoảng trang hoặc toàn tài liệu sang **A4, A5, A3, B5, Letter, Legal** hoặc kích thước **tuỳ chỉnh (`mm`)**, hướng **Dọc / Ngang / Giữ tự động theo từng trang**, với 3 chế độ: *Co giãn nội dung vừa khổ mới (`fit`)*, *Giữ nguyên kích thước nội dung căn giữa (`center`)* và *Kéo giãn khít trang (`stretch`)*.
  - Bảo toàn nội dung vector/ảnh cùng chú thích & liên kết trên trang (loại bỏ khoá `id` khi nhân bản liên kết qua `insert_link` để tránh lỗi `KeyError: 'xref'` của PyMuPDF); hỗ trợ Hoàn tác / Làm lại (`EditSession.run_doc_operation`) và Lưu `Ctrl+S`.
- **Tạo PDF trắng mới (`Ctrl+N`) & Chèn trang trắng theo khổ (`InsertBlankPageDialog`, `create_blank_pdf_bytes`, `insert_sized_blank_page`)**:
  - Tạo nhanh tài liệu PDF trắng với số trang và khổ giấy chuẩn/tuỳ chỉnh (`Ctrl+N` / bảng lệnh `Ctrl+K` / nút `+` trên `EditSidebar` — giữ nguyên menu `☰` theo spec §5.1); chèn thêm 1 hoặc nhiều trang trắng theo khổ giấy (trước/sau trang hiện tại hoặc cuối tài liệu).
- **Chèn (Import) 1 hoặc nhiều trang từ PDF khác lên mặt trang hiện tại (`embed_pdf_pages`, `EmbedPdfDialog`, `add_pdf_page_annotation`)**:
  - Import các trang chọn (`1-3, 5` hoặc tất cả) từ tệp PDF bất kỳ (hoặc tab PDF đang mở) vào một trang đích (ví dụ khổ A4), có tuỳ chọn tự động đổi trang đích sang A4 trước khi chèn.
  - Mỗi trang nhúng là đối tượng độc lập sắc nét vector (`Form XObject`, nén `zlib` + base64 `pdf_z64` trong `/QTPdfPro` giúp tiếp tục phóng to/thu nhỏ không mất nét kể cả sau khi lưu & mở lại), hỗ trợ xếp *Tự động chia lưới*, *2 / 4 / 6 ô* hoặc *Xếp tự do*, xoay 90° và lật ngang/dọc.
- **Nâng cấp công cụ Chọn (`V`) có 8 tay nắm kéo kích thước (`AnnotationController` trong `ui/annotation_tools.py`, `EditSession.resize`, `page_edit.resize_annotation_in_page`)**:
  - Hiển thị 8 tay nắm ở 4 góc và 4 cạnh cho **Trang PDF nhúng**, **Hình ảnh**, **Hộp chữ**, **Dấu đóng**, **Chữ ký**, **Dấu điền**, **Khung chữ nhật**, **Elip** và **Vùng che (`Redact`)**.
  - Kéo 4 góc mặc định giữ nguyên tỷ lệ đối với ảnh / trang PDF nhúng / chữ ký / dấu đóng (giữ `Shift` để kéo tự do); kéo 4 cạnh co giãn độc lập; tính toán theo `page_view_matrix` nên đúng hướng trên mọi góc xoay `/Rotate` và xoay xem; hiển thị nhãn kích thước `Rộng × Cao mm` trực quan; Hoàn tác `Ctrl+Z` / Làm lại `Ctrl+Y`.
- **Kiểm thử & Xác minh**:
  - Bổ sung kiểm thử trong `tests/test_edit_enhanced.py`, `tests/test_printing.py`, `tests/test_print_ui.py`.
  - Kiểm tra AST: 0 import `PySide6` trong `qtpdfpro/core/`.
  - Chạy toàn bộ bộ kiểm thử `python -m pytest -q tests`: **343 passed, 1 skipped** (`EXIT=0`).

---

## [1.6.0] — 2026-11-16 (Tích hợp Scan tài liệu đa thiết bị WIA & Tìm kiếm thông minh hỗ trợ ảnh scan OCR)

### Tính năng mới & Cải tiến
1. **Tích hợp chức năng Scan tài liệu đa thiết bị từ `PDFScanner`** (nhận mọi máy scan chuẩn WIA 1.0/2.0/MFP):
   - **Lõi điều khiển WIA (`qtpdfpro/core/scanner_wia.py`)**: Dò tìm đầy đủ thiết bị scan (`Type == 1` và máy đa chức năng MFP `Type == 0` có thuộc tính scan), tự chọn nguồn Mặt kính (Flatbed) hoặc Khay nạp tự động (ADF), dò kích thước vùng quét đa tầng (`MAX_HORIZONTAL_SIZE`/`BED_WIDTH`/`SHEET_FEED_WIDTH`/`X_EXTENT.SubTypeMax`/mặc định A4-Letter), ép giá trị `SubTypeStep`/`SubTypeValues` chuẩn xác kèm trả về DPI thực tế, đọc luồng ảnh qua 3 tầng (`TYMED_CALLBACK` `idtGetBandedData` -> `item.Transfer` -> `scan_via_common_dialog` WIA CommonDialog), giải mã DIB 1/4/8/16/24/32-bit + PNG/JPEG/TIFF bằng OpenCV/numpy; quét nhiều trang ADF (`scan_adf_pages`). Phụ thuộc thêm `comtypes>=1.4.0` trong `requirements.txt`.
   - **Lõi xử lý & đóng gói Scan thuần không Qt (`qtpdfpro/core/scanner.py`)**: Dùng thuần `PyMuPDF` (`fitz`) + `cv2` + `numpy` (không thêm Pillow/img2pdf, không import PySide6 trong `core/`). Hỗ trợ các bộ mẫu (`PRESETS`: Văn bản, Văn bản + hình ảnh, Bìa màu, Bản vẽ nét, Gốc), khổ giấy (`PAPER_SIZES`), cắt vùng chọn (`paper_area`), xoay/tẩy chấm nhiễu (`clean_page`/`degraded_page`), bộ nhớ đệm trang `Page` LRU, lưu PDF/ảnh chuẩn DPI (`build_pdf_bytes`, `save_pdf`, `save_image`), và phiên tạm `ScanSession` theo tệp khóa PID (`QT_PDF_PRO_DATA` cô lập khi test).
   - **Giao diện Scan & Tích hợp (`qtpdfpro/ui/scan_dialog.py`, `commands.py`, `edit_sidebar.py`, `main_window.py`, `cli.py`, `icons.py`)**:
     - `ScanDialog`: chế độ quét đơn/nhiều trang, chọn thiết bị WIA / nguồn / DPI / màu / khổ giấy, thanh trượt chỉnh sáng-tương phản-cắt nền-tẩy nhiễu, khung cắt tương tác `ScanImageView` có nhãn kích thước `mm`, dải ảnh thu nhỏ kéo thả đổi thứ tự/xoay/xoá, khôi phục phiên quét dở, nút quét qua hộp thoại chuẩn Windows, xuất PDF tự mở tab mới hoặc **chèn trực tiếp trang vừa scan vào tài liệu PDF đang mở** (hỗ trợ Hoàn tác).
     - Đăng ký lệnh `scan` (`Ctrl+Shift+D`, nhóm `pages` tab Chỉnh sửa, ô `Scan tài liệu` trên Trang chủ, nút `Scan trang mới từ máy scan…` trong `EditSidebar`, 6 icon Lucide mới trong `ui/assets/icons/`), và lệnh CLI `python -m qtpdfpro.cli scan` (`--list-devices`, `--device`, `--synthetic`).
2. **Nâng cấp Tìm kiếm thông minh & Tìm kiếm trên văn bản ảnh scan (OCR)**:
   - **Engine tìm kiếm thông minh (`qtpdfpro/core/smart_search.py` & `core/reader.py`)**: Tùy chọn `SearchOptions` (không phân biệt dấu tiếng Việt, phân biệt Hoa/thường, nguyên từ). Tự động giữ tìm chính xác khi từ khóa có dấu và mở rộng khớp tiếng Việt không dấu (gồm xử lý `đ`/`d`) khi từ khóa không dấu; khớp cụm từ **vắt nhiều dòng** trả về đầy đủ danh sách khung `rects` từng dòng; giải mã phông **TCVN3 (`.Vn*`)** qua `text_select.page_words`; tạo trích đoạn ngữ cảnh canh giữa theo từng lần xuất hiện; hợp nhất tìm kiếm từ lớp chữ PDF lẫn `ocr_words` trên trang ảnh quét (kèm Pass 2 nới lỏng dấu trên dữ liệu OCR).
   - **Giao diện & Tự động OCR nền khi tìm (`ui/pdf_canvas.py`, `ui/ocr_layer_service.py`, `ui/main_window.py`)**:
     - `scroll_to_hit()` căn giữa cả chiều dọc và chiều ngang tới đúng vùng khớp (cả chế độ cuộn liên tục lẫn xem từng trang) và tô sáng toàn bộ các đoạn `rects` với viền cam nổi bật cho kết quả đang chọn.
     - `OcrLayerService`: bổ sung `scanned_pages()`, `unrecognized_scanned_pages()`, `all_words()`, `request_all_scanned(priority_page)` tự nhận dạng ngầm toàn bộ các trang ảnh scan ngay khi mở ngăn Tìm kiếm (tự nạp lại kết quả & điều hướng ngay khi từng trang OCR xong; hiện thanh tải mô hình `search_ocr_bar` nếu máy chưa cài bộ mô hình OCR).
     - Ngăn Tìm kiếm mới (`Ngăn 3`): tìm live có debounce, 3 tùy chọn (`Không dấu`, `Hoa/thường`, `Nguyên từ`) bố trí bằng `FlowLayout(hspacing=8, vspacing=4)`, nút Lên/Xuống kèm chỉ báo vị trí `k/N`, `Enter`/`Shift+Enter` và `F3`/`Shift+F3` (xử lý qua `eventFilter` của `PDFDocumentTab`), khởi đầu nhảy tới kết quả gần trang đang xem nhất (`_pick_initial_search_row`).
3. **Kiểm thử & Kiểm chứng**:
   - Bổ sung `tests/test_scanner.py` (15 bài test phần Scan + WIA mock) và `tests/test_smart_search.py`.
   - `python -m pytest -q tests`: **335 passed, 1 skipped** (`EXIT=0`).
   - Kiểm chứng AST: 0 import `PySide6` trong `qtpdfpro/core/`.
   - Kiểm chứng với **bộ mô hình ONNX OCR thật** trên ảnh scan 200 dpi từ `samples/nd30/cong_van_mau.pdf`: trích được `202` từ OCR và tìm `"cong hoa"` ra 1 kết quả đúng toạ độ `(317.52, 55.80, 388.80, 72.36)`.
   - Chụp kiểm tra hiển thị giao diện tiếng Việt thực tế (`scan_dialog_v2.png` và `main_smart_search_v2.png`) bằng `QT_PDF_PRO_DATA` tạm: chữ rõ nét, không cắt chữ/vỡ bố cục.

---

## [1.5.1] — 2026-11-15 (Làm sạch đối tượng nền & nâng cấp hậu xử lý OCR bản quét màu sang DOCX)

### Sửa lỗi & Cải tiến
- **Khử triệt để đối tượng ảnh rác dưới nền (`qtpdfpro/core/ocr.py` — `ink_images`)**: Trên bản quét màu nén JPEG bị quang sai viền đỏ/xanh quanh chữ in đen (ví dụ bản scan thực tế `801/QĐ-SGDĐT`), `ink_images` trước đây gom nhầm tới 55 ảnh nhỏ (`w:drawing`) rải rác dưới nền chữ. Giờ đây khử vùng hào quang `5×5` quanh chữ tối trung tính, lọc hạt mầm liên thông trước khi giãn `25×25`, kiểm tra mật độ & tổng pixel mực màu thật; đồng thời gộp cả nét chữ ký tay mực đen nằm ngoài khung chữ đã nhận dạng (`text_box_mask`) nối liền với con dấu đỏ và cắt khít kênh alpha → giảm từ **55** ảnh xuống **1 ảnh duy nhất** (con dấu đỏ + trọn chữ ký tay đen sạch nền).
- **Trích xuất đường kẻ ngang trên trang quét (`extract_scan_rules` + `OcrPage.rules` + `build_text_pdf`)**: Tự động dò các đường kẻ ngang mảnh độc lập (dưới tên cơ quan, Quốc hiệu – Tiêu ngữ, trích yếu) bằng hình thái học kèm kiểm tra mật độ mực lân cận trên/dưới để bỏ qua nét ngang của chữ/chữ ký, vẽ lại thành nét vector trong `build_text_pdf` → engine NĐ30 tái tạo đủ 3 đường kẻ viền đoạn (`w:pBdr`) trong Word.
- **Lọc nhiễu OCR, chuẩn hoá cỡ chữ/độ đậm & nối khối ký 2 cột (`_filter_false_lines`, `assign_styles`, `harmonize_sizes`, `split_long_line`, `clean_ocr_text`, `admin_layout._NOI_NHAN_RE`)**:
  - Loại bỏ hộp nhiễu bụi nhỏ ở mép trang (`< 6,5 pt`, `≤ 2` ký tự) và nét chữ ký tay cao mảnh bị nhận nhầm thành chữ (`> 28 pt`, `≤ 6` ký tự, nét/chiều cao `< 0,025`).
  - Điều chỉnh `BOLD_STROKE_RATIO = 1.19` và chuẩn hoá độ dày nét theo cỡ chữ thân bài để nhận đúng các tiêu đề in đậm (`SỞ GIÁO DỤC VÀ ĐÀO TẠO`, `QUYẾT ĐỊNH:`); kéo dòng dấu tên đóng nghiêng có chữ thường về cỡ thân bài trong `harmonize_sizes`.
  - Mở rộng cửa sổ tìm khoảng trắng `split_long_line` (`±3,5×h`, chặn tối đa `15,5×h`, ngưỡng `≥ 0,08×h`) để không cắt dính từ ở các dòng dài; bổ sung `clean_ocr_text` sửa `? Nơi nhận:` → `* Nơi nhận:`, ` ? ` → ` – `, `Điều N Chữ` → `Điều N. Chữ`, và khôi phục dấu `-` bị rớt trong mã hiệu văn bản (`TT BNV` → `TT-BNV`, `QĐ UBND` → `QĐ-UBND`).
  - Cập nhật `admin_layout._NOI_NHAN_RE` chấp nhận ký tự đầu dòng `* Nơi nhận:` / `- Nơi nhận:` để khối ký tách đúng thành bảng 2 cột không viền.
- **Kiểm thử & Xác minh**:
  - Bổ sung 3 bài kiểm thử đơn vị trong `tests/test_ocr.py` (`test_ink_images_ignores_chromatic_aberration_and_keeps_seal_with_signature`, `test_extract_scan_rules`, `test_clean_ocr_text_and_filter_false_lines`).
  - Kiểm thử toàn bộ bộ test: `python -m pytest -q tests` → **320 passed, 1 skipped**, thoát mã **0**; kiểm chứng lại 3 văn bản mẫu `samples/nd30/` (`cong_van_mau` 100,0%, `ke_hoach_mau` 99,9%, `quyet_dinh_mau` 99,9%) và chạy thử thực tế `ocr_to_docx` trên PDF scan `801/QĐ-SGDĐT` → **1** ảnh con dấu + chữ ký sạch nền, **2** bảng không viền NĐ30, **3** đường kẻ ngang (`w:pBdr`).
- **Đóng gói phát hành (`python tools/build_release.py`)**:
  - `QTPdfPro_Setup.exe` (98,0 MB) — `sha256:08468b4a1a7a9729cf2d06f7389381eb839848910a4bd9c7214bbcf353cff16b`
  - `QTPdfPro_Update.zip` & `QTPdfPro-v1.5.1-win64.zip` (137,6 MB, 1052 tệp, `whats_new.json` đầu mục `1.5.1`, không có `pymupdf/layout`) — `sha256:c7a996b6b4824ccafcabecaadfc06dab003414001b0ed7883e945e1c325d44fd`
  - Chạy thử bản đóng gói `dist\QTPdfPro\QTPdfPro.exe --skip-default-prompt` với `QT_PDF_PRO_DATA` tạm trên `cong_van_mau.pdf`: khởi động sạch, ghi `last_seen_version="1.5.1"` vào `settings.json`.

---

## [1.5.0] — 2026-11-14 (Nâng cấp Chỉnh sửa PDF kiểu PdfCraft, Thanh công cụ nổi Hotbar & Lưu thay đổi trang)

### Thêm mới
- **Thu gọn bảng thumbnail mặc định & mở rộng không gian đọc**: Khi mở tài liệu PDF, bảng trang nhỏ/mục lục bên phải (`sidebar_tabs`) tự động thu gọn mặc định; người dùng đóng/mở nhanh qua thanh dọc phải hoặc phím `F4`.
- **Thanh Chỉnh sửa bên trái (`EditSidebar`, `qtpdfpro/ui/edit_sidebar.py`)**: Chỉ xuất hiện khi chuyển sang tab **Chỉnh sửa** (`Ctrl+E`), tự ẩn ở tab Đọc / Điền & Ký hoặc khi bấm nút `✕`. Bố cục theo nhóm thao tác kiểu PdfCraft:
  - *Sửa đổi trang*: Xoay trái/phải (`90°`), Lật ngang (`Flip Horizontal`), Lật dọc (`Flip Vertical`), Cắt trang (`Crop` kéo chuột hoặc hộp thoại cắt lề), Chèn trang trắng, Nhân bản trang, Xoá trang, Tổ chức trang.
  - *Thêm nội dung*: Hộp văn bản, Chèn Ảnh (kéo/nhấp chèn + xoay/lật ngang-dọc ảnh đang chọn trên `EditToolbar`), Đầu trang & Chân trang, Đánh số trang, Dấu nước (tại chỗ & xuất tệp), Liên kết (URL hoặc nhảy tới trang), Đánh số Bates, Nền trang (màu/ảnh), Đính kèm tệp.
  - *Tác vụ khác*: Ghép nhiều PDF, Che thông tin nhạy cảm (`Redact`: khoanh vùng, tìm & đánh dấu hàng loạt, áp dụng xoá vĩnh viễn), Làm sạch siêu dữ liệu (`Sanitize`), Nén PDF, Trích xuất trang, Điền & Ký (`Fill & Sign`).
- **Thanh công cụ nổi nhanh (`FloatingHotbar`, `qtpdfpro/ui/hotbar.py`)**: Thanh dạng viên thuốc dọc nổi ở góc trên-trái vùng đọc với tay nắm kéo thả (`.grip`), chọn nhanh công cụ đọc/chỉnh sửa (`select`, `hand`, `crop`, `text`, `image`, `highlight`, `draw`, `stamp`, `link`, `redact`, `fill_sign`), tuỳ chỉnh ẩn/hiện từng nút và ẩn/khôi phục thanh nổi.
- **Lõi xử lý trang (`qtpdfpro/core/page_edit.py` & `qtpdfpro/ui/page_edit_dialogs.py`)**: Thực hiện lật nội dung vector/ảnh chuẩn theo ma trận trang (`flip_page_contents`), cắt vùng/lề trang, chèn/biến đổi ảnh (`add_image_annotation`, `rebuild_image_annotation`), liên kết, đầu/chân trang, Bates, nền trang, đính kèm, Redact và Sanitize — hỗ trợ đầy đủ **Hoàn tác / Làm lại (`EditSession`)**.
- **Lưu thay đổi bền vững (`Ctrl+S`)**: Bật trạng thái cần lưu cho cả xoay trang xem (`has_pending_view_rotations`), xoay/lật/cắt/thêm-xoá trang, ảnh, liên kết, Redact, Sanitize và các thao tác cấp tài liệu; ghi nguyên vẹn qua lưu nguyên tử (`PDFDocumentReader.save()`) và cập nhật lại ảnh thu nhỏ trang sau khi lưu.
- **Bộ 14 biểu tượng Lucide SVG mới** trong `qtpdfpro/ui/assets/icons/` (đăng ký trong `qtpdfpro/ui/icons.py`).

### Sửa lỗi
- Sửa lỗi không lưu được khi xoay trang ở chế độ Đọc hoặc sau các thao tác sửa cấu trúc/lật/cắt trang trong chế độ Chỉnh sửa.
- Sửa lỗi `sanitize_doc_in_place` khi PyMuPDF gặp xref rác sau thao tác liên kết/Redact (nén dọn rác tạm trên `src`, vẫn giữ liên kết rõ & tệp đính kèm khi `remove_links=False`).
- Giữ `font-weight: 600` tối đa trên các QSS mới trong `qtpdfpro/ui/theme.py` để đồng bộ với chuẩn phông Inter/Segoe UI.

### Kiểm thử & Xác minh
- Bổ sung `tests/test_edit_enhanced.py` kiểm thử đầy đủ thu gọn thumbnail, vòng đời `EditSidebar`, `FloatingHotbar`, xoay/lật ngang-dọc/cắt/chèn-nhân bản-xoá trang, chèn-biến đổi ảnh, liên kết, Redact, Đầu/Chân trang, Bates, nền trang, đính kèm, dấu nước, Sanitize, Hoàn tác/Làm lại và Lưu `Ctrl+S`.

## [1.4.0] — 2026-11-10 (Một cửa sổ duy nhất: mở nhiều PDF cùng lúc thành các tab, như Foxit Reader)

### 2026-11-10 — Một cửa sổ duy nhất (mục V1) và phát hành v1.4.0
- **Người dùng thấy gì**: chọn nhiều PDF trong Explorer rồi Enter, nhấp đúp từng tệp, hay kéo tệp vào lối tắt khi ứng dụng đang chạy → tất cả mở thành **tab trong cùng một cửa sổ**; cửa sổ đang thu nhỏ tự bật lên và lên trước. Tệp đã mở thì chỉ chuyển sang tab đó. Bấm lối tắt khi ứng dụng đang mở chỉ đưa cửa sổ lên (không mở cửa sổ thứ hai).
- **Cách làm** — Explorer chạy **một tiến trình cho mỗi tệp** (`"QTPdfPro.exe" "%1"`):
  - `qtpdfpro/core/single_instance.py` (không Qt): `channel_name()` theo người dùng + thư mục dữ liệu (bản chạy thử với `QT_PDF_PRO_DATA` tạm không gửi tệp sang ứng dụng thật), `normalize_paths` (đường dẫn tuyệt đối theo thư mục làm việc của tiến trình phụ, bỏ trùng), `encode_message`/`decode_message` (một dòng JSON `{"v":1,"files":[…]}`), `PrimaryLock` (mutex `Local\<tên kênh>` bầu tiến trình chính — Windows tự nhả khi tiến trình thoát/treo), `allow_foreground_for_any_process` (`AllowSetForegroundWindow(ASFW_ANY)`: tiến trình phụ vừa được người dùng mở nhường quyền lên trước cho cửa sổ chính).
  - `qtpdfpro/ui/single_instance.py`: `InstanceServer` (`QLocalServer`, `UserAccessOption`, trả `ok` rồi phát `filesRequested`), `send_to_primary` (thử kết nối lại tới 60 giây, chờ xác nhận 60 giây), `SingleInstance.start()` → `primary` / `forwarded` / `standalone` (không gửi được thì cư xử như trước), `attach(handler)` phát lại các yêu cầu đến khi cửa sổ còn đang dựng.
  - `ui/app.main`: bầu tiến trình **trước** khi nạp `MainWindow` (PyMuPDF, ONNX…) → tiến trình phụ thoát sau ~1–5 giây; `open_files_from_instance` + `bring_to_front` (khôi phục nếu thu nhỏ, giữ trạng thái phóng to/thường, `_force_foreground`).
- **Rào cản gặp phải**: (1) trên Windows `QLocalServer.listen` **không** báo lỗi khi tên kênh đã có người nghe (named pipe cho nhiều phiên bản cùng tên) → phải bầu bằng mutex. (2) Lần thử đầu mở 4 tệp vẫn ra 2–4 cửa sổ: `QLocalServer` trên Windows chỉ giữ một phiên bản ống chờ, phiên bản kế tiếp tạo trong vòng lặp sự kiện — tức khi cửa sổ chính dựng xong (có lúc > 15 giây khi máy bận) → tiến trình phụ thứ hai trở đi nhận ERROR_PIPE_BUSY, hết 15 giây thì tự mở cửa sổ riêng. Nới lên 60 giây (mutex đã bảo đảm có tiến trình chính). (3) Test gửi bằng luồng Python bị kẹt: các hàm chờ chặn của `QLocalSocket` giữ GIL → phía gửi chạy ở tiến trình con.
- **Kiểm thử**: `tests/test_single_instance.py` 16 bài (tên kênh theo thư mục dữ liệu, chuẩn hoá đường dẫn, mã hoá đường dẫn tiếng Việt / `&`, từ chối thông điệp hỏng, mutex một người giữ, máy chủ nhận + xác nhận, bỏ cuộc khi không có máy chủ, phát lại yêu cầu trước `attach`, tiến trình thứ hai chuyển tiếp, **tiến trình thật `python -m qtpdfpro tệp_tương_đối.pdf`** gửi tệp rồi thoát mã 0, cửa sổ chính mở tab + khôi phục khi đang thu nhỏ + không mở trùng). Chạy thật (dữ liệu tạm): khởi chạy **6 PDF cùng lúc** (có tên «Văn bản số 2 & phụ lục.pdf») → còn **1** tiến trình, 5 tiến trình phụ thoát mã 0, đủ 6 tệp trong «Gần đây».
- Ghi chú «Có gì mới» bản 1.4.0; lộ trình: đánh dấu V1 xong.

---

## [1.3.0] — 2026-11-10 (Giao diện mới gọn 2 tầng, «Có gì mới», chọn chữ trên bản scan và qua nhiều trang)

### 2026-11-10 — Phát hành v1.3.0 trên GitHub
- `__version__` 1.3.0; gộp mọi thay đổi chưa phát hành từ 2026-11-08 (Chọn chữ / Bàn tay, chọn chữ trên bản scan, chọn liền nhiều trang, mở tệp nhanh, đường tải dự phòng) và đại tu giao diện 2026-11-10.
- Ghi chú «Có gì mới» bản 1.3.0 (`qtpdfpro/ui/assets/whats_new.json`, ngày 2026-11-10); `tests/test_version.py::test_whats_new_has_notes_for_current_version` giờ bắt buộc có ghi chú cho đúng `__version__`.
- Đóng gói bằng `python tools/build_release.py` (Python 3.14.5 trên PATH, PyInstaller + Inno Setup 6): `QTPdfPro_Setup.exe` 99,3 MB (sha256 `41b550cc43d039e9d2e1e465142df3ba9a5e6129c74e65645646afd7f34480e9`), `QTPdfPro_Update.zip` = `QTPdfPro-v1.3.0-win64.zip` 139,9 MB (sha256 `a746b382606053b699425ace603c6ec714070da3beabf033ba81e2dd4e1ba493`). Gói zip: gốc `QTPdfPro/`, 1040 tệp, có `assets/icons/*.svg` + `assets/whats_new.json` (mục 1.3.0), không có `pymupdf/layout`.
- Máy phát triển có bản cài thật → không cài thử bộ cài. Chạy thử `dist\QTPdfPro\QTPdfPro.exe --skip-default-prompt` với `QT_PDF_PRO_DATA` tạm chứa `last_seen_version` 1.2.1 (giả lập máy vừa cập nhật): mở cửa sổ «QT PDF Pro v1.3.0» cùng hộp thoại «Có gì mới», mở được PDF mẫu.
- `python -m pytest -q tests` → 296 qua, 1 bỏ qua, mã thoát 0.

### 2026-11-10 — Ghi bảng nhớ tạm chắc chắn (sau khi gộp đại tu giao diện)
- **Vấn đề**: trên máy phát triển, bài test chép chữ (Ctrl+Shift+C) đỏ ~1/2 số lần. Đo bằng Qt thuần: ghi rồi đọc lại bảng nhớ tạm ngay thì sai 18/40 lần — một chương trình theo dõi bảng nhớ tạm của Windows giữ nó trong chốc lát sau mỗi lần ghi, lệnh ghi kế tiếp của Qt thất bại **im lặng**. Người dùng thật cũng có thể bấm Ctrl+C mà không chép được.
- **Sửa**: `qtpdfpro/ui/clipboard.py` — `set_text` / `set_image` ghi rồi đọc lại, chưa khớp thì chờ 20 ms và ghi lại (tối đa 10 lần, đo được cần tới 4 lần); mọi chỗ chép trong ứng dụng (Chọn chữ, bong bóng OCR, ảnh vùng chọn, báo cáo NĐ30, thông tin tài liệu, văn bản trang) dùng hàm này; ghi thất bại hẳn thì thanh trạng thái báo «Không ghi được vào bộ nhớ tạm… — thử lại» thay vì báo «Đã sao chép». Test: `tests/test_clipboard.py` (bảng nhớ tạm giả thất bại 2 lần đầu, bỏ cuộc sau N lần, bảng nhớ tạm thật); `tests/ui_helpers.clipboard_text` đọc lại có chờ. `python -m pytest -q tests` → 296 qua, 1 bỏ qua, mã thoát 0; bài test chép chữ qua 8/8 lần liên tiếp.

### 2026-11-10 — Đại tu giao diện (đã gộp vào `main`, CHƯA phát hành — sẽ vào bản v1.3.0)
Giao diện gọn hơn, ít tầng hơn, một nguồn lệnh duy nhất. Spec: `docs/superpowers/specs/2026-11-08-dai-tu-giao-dien-design.md`.
- **Người dùng thấy gì mới**: chỉ còn **2 tầng** phía trên trang PDF — tầng 1 (Trang chủ · Mở · tab tài liệu · «Tìm lệnh» Ctrl+K · Sáng/Tối · menu ☰) và tầng 2 (5 thẻ **Đọc · Chuyển đổi · Chỉnh sửa · Điền & Ký · Bảo mật**, công cụ của thẻ, ô nhập trang, thu phóng; công cụ thừa vào nút `⋯`). Mỗi màn hình tối đa **một nút chính** (màu nhấn). Biểu tượng **Lucide** (ISC) thay emoji ở thanh, thanh dọc phải, Trang chủ và ☰. Công cụ chú thích nằm ngay thanh chức năng (nhóm ▾ nhớ kiểu vừa dùng); hàng kiểu dáng chỉ hiện khi đang dùng công cụ.
- **Trang chủ mới**: Bắt đầu (Mở tệp + Văn bản hành chính NĐ30) → Gần đây → 8 ô công cụ nhanh. Hộp thoại **«Có gì mới»** hiện một lần sau khi cập nhật (ghi chú riêng cho người dùng ở `qtpdfpro/ui/assets/whats_new.json`), mở lại từ ☰.
- **Đã bỏ**: cột «Tất cả công cụ» bên trái và phím **F3**, thanh chế độ, thanh công cụ nhanh `tool_strip`, danh mục `ui/tool_catalog.py` và nhãn **«Coming Soon»** (công cụ chưa làm không hiện trong ứng dụng; lộ trình chỉ còn ở `docs/DE_XUAT_TINH_NANG.md`), bí danh `MainWindow.run_tool`, bảng ánh xạ khoá cũ, mã `add_menu_actions` của bộ cập nhật / trình xem mặc định, QSS không còn dùng (`themeToggleBtn`, `modePillBtn`, `welcomeCard`, `panelTitle`, `sectionCard`, `privacyTitle`, `ghostBtn`, màu `soon_*`). `settings.show_tools_panel` giữ để đọc tệp cũ.
- **Phím tắt**: giữ nguyên các phím cũ còn dùng (Ctrl+O, Ctrl+P, Ctrl+K, Ctrl+E, Ctrl+F, V, H, Ctrl+Shift+R/B/O/F…); **thêm Alt+1…Alt+5** chuyển thẻ khi có tài liệu; **bỏ F3**. Ctrl+Shift+F luôn sang «Điền & Ký»; Hoàn tác / Làm lại theo lịch sử của tab đang xem.
- **Mã**: `ui/commands.py` (nguồn lệnh duy nhất: `COMMANDS` + `TAB_LAYOUT`), `ui/icons.py` + `ui/assets/icons/`, `ui/top_bar.py`, `ui/function_bar.py`, `core/whats_new.py`, `ui/whats_new_dialog.py`; `MainWindow.command_actions` (mỗi lệnh một `QAction`, phím tắt đặt trên cửa sổ) + `run_command(khoá)`. Bài test `tests/test_no_duplicates.py` chặn một lệnh hiện hai lần trên cùng thanh.
- **Dọn dẹp cuối phiên**: ngăn «Chú thích» bỏ emoji ở nút (dùng biểu tượng Lucide); `WhatsNewController` dùng bộ hẹn giờ là con của cửa sổ và bỏ qua nếu cửa sổ đã ẩn / bị huỷ (+2 bài test); các bài test cũ dùng `tool_catalog` / `run_tool` chuyển sang `commands` / `run_command`; `build.bat` đóng gói thêm `assets/icons` và `assets/whats_new.json` (`QTPdfPro.spec` sinh lại).
- Kiểm thử: `python -m pytest -q tests` xanh, thoát mã 0 (290 passed, 1 skipped). Đóng gói thử bằng `build.bat`: thư mục `dist` có đủ `icons/search.svg` và `whats_new.json`. Ảnh chụp cuối (1366×768 và 1920×1080, Sáng / Tối) kiểm theo spec §1.
- **Chưa làm**: **không** tăng `__version__` (vẫn 1.2.1); khi phát hành phải sửa ngày và mục của phiên bản mới trong `whats_new.json` (test `test_version` kiểm); chưa chạy thử bản `.exe` đóng gói bằng tay trên máy khác.

### 2026-11-08 (tối) — Hoàn thiện công cụ «Chọn chữ»: chọn liền nhiều trang, bong bóng OCR không che chữ, khung từ theo khe mực
- **Chọn liền qua nhiều trang**: kéo từ chữ trên trang này sang trang khác → chọn đúng thứ tự đọc qua mọi trang ở giữa (trang ảnh quét chưa nhận dạng bị bỏ qua); con trỏ ở khe giữa hai trang = chọn tới hết trang trên; kéo ra dưới / trên mọi dòng chữ = tới cuối / đầu trang (`text_select._range_index`). Shift+nhấp mở rộng sang trang khác (`_anchor_page`). Ctrl+C ghép chữ các trang (`join_page_texts`: Ctrl+Shift+C nối câu bị ngắt ở cuối trang). Tô sáng vùng chọn nhiều trang → chú thích trên từng trang; «Sao chép ảnh vùng chọn» chỉ bật khi vùng chọn nằm trên một trang.
  - Khung đọc: `PDFScrollViewer.page_near(pos)` (trang gần con trỏ kể cả khe / ngoài vùng trang); giữ chuột ở mép trên / dưới khi đang kéo thì **tự cuộn đều** (`_autoscroll_timer` 40 ms, phát lại một lần di chuột — trước đây phải lắc chuột mới cuộn). Công cụ chuột đổi toạ độ theo trang dưới con trỏ (`TextSelectTool._pointer_target`), vì khung đọc chỉ báo toạ độ theo trang lúc nhấn chuột.
- **Danh mục công cụ / Ctrl+K**: thêm «Chọn & sao chép chữ» (`select_text`) và «Bàn tay kéo trang» (`hand_tool`) ở nhóm Đọc (tìm không dấu «chon chu», «ban tay»…), nút «Aa Chọn chữ» đầu thanh công cụ nhanh chế độ Đọc; `MainWindow.activate_pointer_tool` thoát chế độ chỉnh sửa nếu đang bật rồi trả bàn phím cho khung đọc. Danh mục: 45 công cụ, 35 dùng được.
- **Bong bóng OCR không che chữ**: `place_beside` đặt bong bóng cạnh vùng chọn theo thứ tự dưới → phải → trái → trên (phía trên thường là đoạn vừa đọc), không chỗ nào vừa thì chọn chỗ che ít nhất; kéo phần tiêu đề / nền để dời bong bóng (`user_moved` — không tự đặt lại khi cuộn, tới lần nhận dạng sau).
- **Khung từ trên bản scan theo khe mực thật** (`ocr_layer.column_ink` + `split_line_words(text, rect, ink)`): ranh giới từ ước lượng theo số ký tự được kéo về khe trắng gần nhất (khe ≥ 0,12 × chiều cao dòng, trong ±2,5 ký tự), hai đầu dòng về mép mực. Đo với bộ mô hình thật trên bản scan 200 dpi của `samples/nd30/quyet_dinh_mau.pdf` (284 từ): tâm khung nằm trong từ thật 97,5% → 99,3%, **lệch mép trung vị 3,63 pt → 0,51 pt** (90% từ: 7,75 → 0,84 pt) — nhấp đúp / tô chọn trên trang scan trúng đúng chữ.
- **Trang «xoay xem» dùng lại lớp chữ khi lưu PDF tìm kiếm được**: `recognize_page` luôn ghi `lines` (hệ khung nhìn), `CachedOcrEngine` trả `OcrPage(view_rotation=…)`, `ocr._TextLayer` đặt chữ ẩn theo tổng góc /Rotate + xoay xem (`ocr.view_matrix` — khớp ma trận của trang có /Rotate cộng thêm, kiểm 16 tổ hợp). Bản scan quay ngang người dùng xoay xem cho đúng chiều giờ lưu ra lớp chữ đúng chiều đọc, không nhận dạng lại. Xuất Word vẫn nhận dạng lại theo trang hiển thị.
- Kiểm thử: `tests/test_text_select.py` +6 bài (chọn nhiều trang lõi + giao diện: kéo qua khe, Shift+nhấp sang trang 3, tô sáng 3 trang; `page_near`; `place_beside`; kéo dời bong bóng; danh mục công cụ), `tests/test_ocr_layer.py` +7 bài (khe mực tổng hợp, khung từ khớp chữ thật ±1,5 pt trên ảnh 200 dpi, `view_matrix` 16 tổ hợp, lớp chữ trang xoay xem 4 tổ hợp góc). `python -m pytest -q tests` → **233 qua, 1 bỏ qua, mã thoát 0**. Chạy cửa sổ thật (dữ liệu tạm, giao diện Tối): kéo từ cuối trang 1 sang đầu trang 2 văn bản mẫu → tô liền hai trang, chép «…của cơ quan có thẩm quyền; / 2 / b) Đối với văn bản»; bong bóng OCR trên trang scan đặt phía trên vùng sát đáy, không che vùng.

### 2026-11-08 — Tổng kết phiên (đọc trước) — mọi thay đổi đã lên `main`, CHƯA phát hành
Người dùng yêu cầu ghi bàn giao, **chưa cần phát hành** bản cập nhật mới. Các commit của phiên (cũ → mới):

| Commit | Nội dung | Chi tiết |
|---|---|---|
| `d7f8e47` | Nhấp ảnh thu nhỏ chuyển trang ngay; mở tệp PDF nhanh hơn | mục «Nhấp ảnh thu nhỏ…» bên dưới |
| `0ff86b0` | Công cụ Chọn chữ / Bàn tay như Acrobat; OCR vùng trên bản scan (Đợt 1) | mục «Công cụ «Chọn chữ» / «Bàn tay»…» |
| `70fe630` | `tests/conftest.py` huỷ cửa sổ Qt → pytest thoát mã 0 ổn định (phiên phụ làm) | mục «Sửa lỗi pytest thoát mã…» |
| `c4458e0` | OCR vùng đọc phần đầu 2 cột đúng thứ tự cột; thử với bộ mô hình thật | mục «Thử OCR vùng với bộ mô hình thật…» |
| `5c36d27` | Đường tải dự phòng qua API GitHub (bản cập nhật + bộ mô hình OCR) | mục «Đường tải dự phòng…» |
| `8a4ccdf` | Chọn chữ Đợt 2: nhận dạng ngầm trang scan → chọn chữ như PDF thường, lưu đệm, «Lưu thành PDF tìm kiếm được» | mục «Công cụ «Chọn chữ» Đợt 2…» |

- **Môi trường đã đổi trong phiên**: `git config --global` = `quangthoai1985` / `quangthoaiphoto@yahoo.com` (commit `d7f8e47` đã sửa tác giả bằng `--amend` + `push --force-with-lease`); máy phát triển **đã cài bộ mô hình OCR** (`%LOCALAPPDATA%\QTPdfPro\modules\ocr-vi-1`, tải qua `gh release download` vì đường tải công khai của GitHub trả 504, kiểm SHA-256 khớp mã ghim).
- **Kết quả kiểm thử cuối phiên**: `python -m pytest -q tests` → 219 qua, 2 bỏ qua, **mã thoát 0**. Chuyển đổi 3 văn bản mẫu `samples/nd30` (`--mode nd30 --verify-layout`): điểm chuẩn xác 100% / 99,9% / 99,9%; bước kiểm chứng bằng Word **không chạy được vì máy chưa cài Microsoft Word** (bộ chuyển đổi không đổi trong phiên).
- **Việc còn dở**: mục «Việc còn dở / Ưu tiên kế tiếp» cuối phần này và `CLAUDE.md` mục 6.

### 2026-11-08 — Công cụ «Chọn chữ» Đợt 2: chọn chữ trên trang ảnh quét như PDF thường, lưu PDF tìm kiếm được
- **Nhận dạng ngầm trang đang xem** (`ui/ocr_layer_service.py` → `OcrLayerService`, mỗi tab một dịch vụ): ở công cụ Chọn chữ, trang ảnh quét đang xem (+ trang kế) được nhận dạng thành **lớp chữ tạm** — xong thì kéo chọn theo dòng, nhấp đúp, nhấp ba lần, Ctrl+A, Ctrl+C trên trang scan **y như PDF thường** (trước đó chỉ kéo khung → OCR vùng). Chỉ chạy khi máy **đã có** bộ mô hình (không tự tải 88 MB ngầm; tải lần đầu vẫn do người dùng kéo khung / mở hộp thoại OCR — tải xong thì tự nhận dạng cả trang luôn); Bàn tay / chế độ chỉnh sửa không nhận dạng; đổi trang thì trang mới được ưu tiên. Ảnh trang kết xuất ở luồng giao diện, nhận dạng ở `QThread`. Nhãn «⏳ Đang nhận dạng chữ…» góc trên-phải trang + thanh trạng thái báo tiến độ; trong lúc chờ vẫn kéo khung OCR vùng được.
- **Lưu đệm** (`core/ocr_layer.py` → `OcrLayerCache`): `<thư mục dữ liệu>/ocr_cache/<sha256 tệp>.json` (băm tệp ở luồng nền, giữ 300 tệp gần nhất, bỏ khi bộ mô hình đổi phiên bản; lưu tệp có chú thích → ghi lại theo khoá mới). Mở lại tệp: có lớp chữ sau ~1 giây.
- **«💾 Lưu thành PDF tìm kiếm được»**: thanh thông báo mới cho tài liệu ảnh quét (`is_scanned_document`, thay nút Xuất Word) + menu chuột phải trên trang scan → `MainWindow.action_save_searchable` mở hộp thoại OCR (kết quả PDF) với `CachedOcrEngine`: trang đã nhận dạng khi xem **không nhận dạng lại**, trang khác mới nạp mô hình.
- **Lõi** `core/ocr_layer.py` (không Qt): `prepare_page_image` / `recognize_page` → `PageOcr(words, lines)` (từ theo thứ tự cột, khung từ chia theo tỷ lệ ký tự — `split_line_words`; `lines` theo hệ trang hiển thị như `OcrEngine.ocr_page` khi không xoay xem thêm), `OcrLayerCache`, `CachedOcrEngine`, `page_layer`. **CLI** `text in.pdf --layer [--rect …] [--join]` (dùng / ghi lưu đệm). `shared_ocr_engine` chuyển sang `ui/ocr_layer_service.py`; `TextSelectTool.needs_ocr` = trang scan **chưa** có lớp chữ.
- Thử thật (mô hình thật, bản scan giả văn bản mẫu): mở tệp → tự nhận dạng 2 trang (~30 s khi máy đang bận chạy test); kéo chọn đoạn «Căn cứ…» ra đúng từng chữ; mở lại có lớp chữ sau 1,0 s; lưu PDF tìm kiếm được dùng lại trang 1, chỉ nhận dạng trang 2, tìm thấy «công tác văn thư».
- Kiểm thử: `tests/test_ocr_layer.py` (7 bài, engine giả tìm dòng theo dải mực: chia từ, toạ độ từ / dòng, lưu đệm + đổi phiên bản bộ mô hình + dọn tệp cũ, `ocr_pdf` dùng lại lớp chữ, CLI `--layer` dùng lưu đệm, giao diện: nhận dạng ngầm trang đang xem + trang kế → kéo chọn / Ctrl+A / Ctrl+C trên trang scan, sang trang mới, nút lưu dùng lại lớp chữ, mở lại lấy từ lưu đệm, không nhận dạng khi chưa có mô hình / ở Bàn tay). `python -m pytest -q tests` → 219 qua, 2 bỏ qua, mã thoát 0.

### 2026-11-08 — Đường tải dự phòng qua API GitHub cho bản cập nhật và bộ mô hình OCR
- **Vấn đề**: đường tải công khai `github.com/<kho>/releases/download/...` trả **HTTP 504** liên tục (cả kho khác), trong khi API vẫn chạy → trình cập nhật và bộ tải mô hình OCR (chỉ có một đường tải) đều báo lỗi, người dùng không cài được mô hình / bản mới.
- **Sửa** (`core/update_check.py`): `open_asset(asset)` mở đường chính trước; gặp **lỗi máy chủ (5xx) hoặc mất kết nối** (`NetworkUnavailable`, lớp con của `UpdateError` do `_open` ném) thì tải qua API `api.github.com/repos/<kho>/releases/assets/<id>` với `Accept: application/octet-stream` (chuyển hướng tới `release-assets.githubusercontent.com` — host đã cho phép). URL API lấy sẵn từ trường `url` của asset trong `releases/latest` (`ReleaseAsset.api_url`, chỉ nhận `https://api.github.com/`); tệp ghim trong mã (bộ mô hình OCR) thì `api_asset_url` tra `releases/tags/<thẻ>` theo URL công khai. **Không** thử đường khác khi gặp lỗi bảo mật (host lạ), 404, giới hạn truy vấn; cả hai đường cùng lỗi → báo lỗi của đường chính. Kích thước + SHA-256 vẫn kiểm như cũ. `download_asset` và `ocr_models._download` dùng `open_asset`; `_read_json` dùng chung.
- **Thử thật** (đường chính đang 504): bộ mô hình OCR → 504 sau 11,6 s → tra thẻ (0,5 s) → tải qua API được; tệp `QTPdfPro_Update.zip` v1.2.1 → 504 → tải qua API được; `cli ocr --install` vào thư mục dữ liệu tạm: cài xong trong 11 s (trước đây dừng ở «HTTP 504»).
- Kiểm thử: 3 bài mới trong `tests/test_update_check.py` (504 / mất kết nối → API; tra URL API theo thẻ; không chuyển đường khi 404 / 429 / cả hai đường lỗi / URL không theo mẫu GitHub) + 1 bài trong `tests/test_ocr.py` (cài mô hình qua đường dự phòng). `python -m pytest -q tests` → 212 qua, 2 bỏ qua, mã thoát 0.

### 2026-11-08 — Thử OCR vùng với bộ mô hình thật; đọc phần đầu 2 cột đúng thứ tự cột
- Cài bộ mô hình OCR v1 vào máy phát triển (`%LOCALAPPDATA%\QTPdfPro\modules\ocr-vi-1`). Đường tải công khai `github.com/<repo>/releases/download/...` trả **HTTP 504** liên tục (cả với kho khác như `cli/cli` → sự cố phía GitHub / đường mạng), nên tải bằng `gh release download` (đi qua API) rồi cài bằng đúng các bước của `install_models` (kích thước + SHA-256 ghim khớp, giải nén chặn zip-slip, `read_bundle(verify_hashes=True)`).
- Đo trên bản scan giả của `samples/nd30/quyet_dinh_mau.pdf` (200 dpi xám, nhiễu, nghiêng 0,3°, JPEG 80): đoạn «Căn cứ…», tiêu đề + trích yếu: **0% lỗi ký tự**; cả trang 1: **1/1343 ký tự (0,07%)** sau khi sửa thứ tự cột (trước đó 4%). Giao diện thật: kéo khung đoạn «Căn cứ…» → đúng 100%, 4,5 giây gồm cả nạp mô hình lần đầu.
- **Sửa**: phần đầu văn bản hành chính 2 cột bị chép xen kẽ từng hàng («…TỈNH AN / CỘNG HÒA… / GIANG / VIỆT NAM…») vì `ocr.order_lines` gom theo hàng. `text_select.order_by_columns` sắp theo cột kiểu cắt XY đệ quy (cắt tại khoảng trắng lớn nhất; khe dọc ≥ 1,2 × chiều cao dòng → hết cột trái rồi mới sang cột phải), dùng trong `recognize_region`. OCR cả tệp (`ocr.py`) không đổi.
- Kiểm thử: thêm `test_order_by_columns_reads_left_column_first` và `test_real_models_recognize_scanned_region` (chạy mô hình thật, tự bỏ qua khi máy chưa cài). `python -m pytest -q tests` → 208 qua, 2 bỏ qua (tổng 210).

### 2026-11-08 — Sửa lỗi pytest thoát mã lỗi truy cập bộ nhớ sau khi mọi test đã qua
- **Triệu chứng**: `python -m pytest -q tests/test_ui.py` báo «7 passed» nhưng tiến trình thoát mã -1073740791 / -1073741819 khoảng 2/5 lần (cả `python -m pytest -q tests`); faulthandler: «Fatal Python error: Aborted» rồi «access violation», không có khung Python → lỗi xảy ra khi trình thông dịch đã tắt. Chạy riêng từng test thì không bị.
- **Nguyên nhân**: các bài test GUI tạo `MainWindow` / hộp thoại rồi chỉ `close()`. Đối tượng C++ vẫn sống cả sau `gc.collect()` (tín hiệu nối tới lambda giữ vòng tham chiếu mà `gc` không thấy) — cuối `test_ui.py` còn **69 cửa sổ cấp trên** (3 `MainWindow`, 2 `ConvertToDocxDialog`, 21 `QMenu`, 39 `QFrame`…). Lúc Python tắt, PySide huỷ hết chúng theo thứ tự tuỳ ý trong khi trình thông dịch đã tắt dở.
- **Sửa** (chỉ `tests/conftest.py`, không đổi mã ứng dụng): fixture autouse `_release_qt_widgets_after_test` sau mỗi bài test và `pytest_sessionfinish` cuối phiên gọi `_release_qt_widgets`: chờ `QThread` còn chạy (huỷ `QThread` đang chạy → `qFatal`), `deleteLater()` mọi cửa sổ không có cha (không gọi `close()` vì `closeEvent` có thể hỏi lưu bằng hộp thoại modal → treo), rồi `sendPostedEvents(None, DeferredDelete)` + `processEvents`. Bài test không dùng Qt không nạp PySide6.
- Kiểm thử: trước khi sửa `tests/test_ui.py` 5 lượt → mã thoát -1073740791 ở lượt 1 và 4. Sau khi sửa: `tests/test_ui.py` 5/5 lượt mã 0 (7 qua); `python -m pytest -q tests` 2/2 lượt mã 0 — 206 qua, 2 bỏ qua (tổng 208 bài như trước).

### 2026-11-08 — Công cụ «Chọn chữ» / «Bàn tay» như Acrobat, chọn chữ trên bản scan bằng OCR vùng (đợt 1)
- **Hai chế độ con trỏ** trên khung đọc: **Chọn chữ** (phím `V`, mặc định) và **Bàn tay** (phím `H`, kéo cuộn); nút «Aa Chọn» / «✋ Tay» đầu thanh dọc bên phải, menu Xem; ghi nhớ ở `settings.pointer_mode`, áp mọi tab (`MainWindow.set_pointer_mode`). Giữ `Space` = tạm kéo cuộn (cả khi đang chỉnh sửa). Chế độ chỉnh sửa / Điền & Ký tạm tắt phím V/H của chế độ con trỏ (thanh chỉnh sửa dùng V/H), thoát ra thì về chế độ đã chọn. `PDFDocumentTab.edit_mode` giờ = `viewer.interaction is annot_controller`.
- **Chọn chữ trên PDF có lớp chữ** (`ui/text_select_tool.py` → `TextSelectTool`): con trỏ chữ I trên chữ / dấu + ở chỗ trống; kéo từ chữ = chọn theo dòng đúng thứ tự đọc, kéo từ chỗ trống (hoặc giữ Alt) = khung chữ nhật (lấy từ có tâm trong khung — chọn một cột / ô bảng); nhấp đúp = từ, nhấp ba lần = dòng, Shift+nhấp = mở rộng, Ctrl+A = cả trang, Esc = bỏ chọn. `Ctrl+C` sao chép, `Ctrl+Shift+C` sao chép **nối dòng thành đoạn**. Chuột phải: Sao chép · Sao chép nối dòng · Sao chép ảnh vùng chọn (200 dpi) · Tô sáng vùng chọn (thành chú thích, Ctrl+Z được) · Tìm cụm này · Nhận dạng chữ (OCR) vùng này · Nhận dạng cả trang (trang scan) · Chọn tất cả · Chuyển sang Bàn tay. Chữ chép ra chuẩn hoá NFC, phông TCVN3 `.Vn*` tự chuyển Unicode.
- **Trang ảnh quét** (`text_select.is_scanned_page`: < 100 ký tự chữ thật + có ảnh) hoặc khung không có chữ thật: kéo khung → kết xuất đúng vùng ở độ phân giải ảnh quét (`render_region`, luồng giao diện, đúng chiều xem kể cả `/Rotate` + xoay xem; đệm trắng tới 736 px để bộ dò dòng không phóng dải hẹp) → nhận dạng ở `QThread` bằng `OcrEngine.ocr_image` dùng chung (`shared_ocr_engine`, nạp một lần) → bong bóng `OcrResultPopup` (sửa được, «Nối dòng thành đoạn», Sao chép) + **tự chép vào bộ nhớ tạm**, khung các dòng tô xanh lá. Chưa có bộ mô hình → tải ngầm qua `MainWindow.ocr_models` (hiện tiến trình), tải xong tự nhận dạng. Số hiệu / ngày chèn dạng chữ thật hiện trên ảnh kết xuất nên được đọc cùng.
- **Lõi** `core/text_select.py` (không Qt): `page_words`, `select_range/area/word/line`, `selection_rects`, `word_lines`, `lines_to_text(join_lines)` (tách đoạn: khoảng cách đoạn, thụt so với dòng trước / lề trái, dòng kết thúc sớm, gạch đầu dòng / đánh số), `render_region` → `RegionImage.to_page/rect_to_page`, `recognize_region`, `region_png`. **CLI** `text in.pdf [--page N] [--rect x0,y0,x1,y1] [--join] [--ocr] [--json]`.
- `pdf_canvas`: `_space_pan`, `contextMenuEvent` gọi `interaction.context_menu(...)` nếu có. Theme: `QFrame#ocrPopup`.
- Kiểm thử: `tests/test_text_select.py` (16 bài: chọn khoảng/khung/từ/dòng, ghép đoạn, TCVN3, đổi toạ độ vùng trên 4 góc /Rotate × 2 góc xoay xem, CLI, kéo chuột + Ctrl+C + menu chuột phải + tô sáng, chuyển chế độ + ghi nhớ + Space kéo cuộn, trang scan với engine OCR giả + chờ tải mô hình). `python -m pytest -q tests` → 205 qua, 3 bỏ qua. Chạy GUI thật: chọn hai đoạn «Căn cứ…» trên văn bản mẫu, bong bóng OCR ở giao diện Tối / Sáng.
- **Chưa kiểm**: nhận dạng bằng bộ mô hình thật (máy chưa cài bộ mô hình 88 MB — đã thử bằng engine giả). **Lỗi có sẵn** (không do thay đổi này, bản trước cũng bị 3/5 lần): chạy `tests/test_ui.py` cùng nhau đôi khi Python lỗi truy cập bộ nhớ **lúc thoát** (mã -1073740791 / -1073741819) sau khi mọi test đã qua — cần dọn cửa sổ Qt cuối phiên test.

### 2026-11-08 — Nhấp ảnh thu nhỏ chuyển trang ngay; mở tệp PDF nhanh hơn
- **Sửa lỗi**: nhấp một trang ở ngăn «Trang» (ảnh thu nhỏ) thì khung đọc không đổi, phải lăn chuột mới hiện trang. Nguyên nhân: `PDFScrollViewer.go_to_page` gọi `verticalScrollBar().blockSignals(True)` trước khi đặt vị trí cuộn — `QScrollArea` dời bề mặt vẽ nhờ chính tín hiệu `valueChanged` nên thanh cuộn nhảy mà nội dung đứng yên. Giờ không chặn tín hiệu; cờ `_tracking_suspended` chỉ tạm bỏ việc dò «trang hiện tại» theo vị trí cuộn (trang cuối vẫn là trang được chọn). Cùng lỗi ảnh hưởng nút trang trước/sau, mục lục, chú thích → đều đã hết. Nhấp lại đúng trang đang chọn (`itemClicked`) đưa đầu trang về vùng nhìn. `go_to_page` chỉ phát `pageChanged` khi trang đổi; dò trang theo vị trí cuộn bằng tìm nhị phân (`_page_index_at_y`).
- **Mở tệp nhanh hơn** — trước đây lúc mở, `_update_document_banner` chạy `analyze_page_layout` (có `find_tables`) cho **mọi** trang và kết xuất 60 ảnh thu nhỏ:
  - Thanh thông báo tính **sau** khi tab hiện (`_analyze_document`, hẹn 30 ms): đếm widget chữ ký số / con dấu bằng `reader.count_form_widgets()` (vài ms cho 200 trang), nhận diện văn bản hành chính trang đầu (bỏ qua nếu trang không có lớp chữ — `reader.page_has_text` — tránh mã hoá PNG cả ảnh quét ~0,3 s). Chỉ khi không phải văn bản hành chính và không có chữ ký mới dò bảng biểu **dần từng trang lúc rảnh** (`_scan_tables_step`, `reader.quick_table_count` bỏ qua trang không có nét vẽ vector). `wait_for_document_analysis()` cho test.
  - Ảnh thu nhỏ: đủ mục cho mọi trang ngay (ảnh giữ chỗ đúng tỷ lệ — trước đây trang > 60 không bao giờ có ảnh), ảnh thật kết xuất **theo vùng đang nhìn** (`_render_visible_thumbnails`, 4 ảnh mỗi lượt), nét theo mật độ điểm ảnh màn hình, `render_page(..., cache=False)` để không đẩy ảnh trang của khung đọc ra khỏi bộ đệm LRU.
  - Ngăn «Soi bố cục» chỉ phân tích trang khi ngăn đang hiện (`_refresh_inspector`) — trước đây phân tích mỗi lần đổi trang khi cuộn.
  - `reader.get_page_layout` dò bảng **không** dùng mô hình ONNX của `pymupdf_layout` (`analyze_page_layout(use_layout_model=False)` → `find_tables(use_layout=False)`; ~0,7 s → ~30 ms/trang trong môi trường có gói này, bản đóng gói vốn đã loại). Bộ chuyển đổi giữ mặc định — kết quả chuyển Word không đổi. `get_page_size` nhớ kích thước trang.
  - Đo (chặn `pymupdf.layout` như bản `.exe`, cửa sổ 1500×900): PDF 200 trang 1,32 s → 0,17 s; PDF ảnh quét 80 trang 3,27 s → 0,32 s; văn bản mẫu NĐ30 không đổi (~0,15 s). Trong môi trường dev có `pymupdf_layout`, PDF 200 trang trước đây mất hàng phút.
- Kiểm thử: `python -m pytest -q tests` → 189 qua, 3 bỏ qua. Mới: `tests/test_viewer_navigation.py` (6 bài; bài nhấp ảnh thu nhỏ báo lỗi với mã cũ: thanh cuộn 17587 px nhưng bề mặt vẽ ở 0); chạy GUI thật, nhấp chuột vào ảnh «Trang 9» của PDF 200 trang → khung đọc tới đầu trang 9 ngay.

### 2026-10-25 — Đồng bộ máy cục bộ với GitHub, sửa test OCR mô hình thật
- Kéo 13 commit (v1.0.1 → v1.2.1) về `main` cục bộ, cài thêm `onnxruntime` theo `requirements.txt`.
- **Sửa** `tests/test_ocr.py::test_real_models_read_vietnamese` lỗi `OcrModelsMissing` trên máy **đã** cài mô hình OCR: `skipif` gọi `find_bundle()` lúc nạp module (thư mục dữ liệu thật) nhưng khi chạy, `conftest` đã đổi `QT_PDF_PRO_DATA` sang thư mục tạm. Test giờ đặt `QT_PDF_PRO_OCR_MODELS` (`ocr_models.MODELS_ENV`) trỏ về bộ mô hình đã tìm thấy.
- Kiểm thử: `python -m pytest -q tests` → 185 qua, 1 bỏ qua.

---

## [1.2.1] — 2026-10-25 (Mở cửa sổ phóng to toàn màn hình, luôn lên trước)

### 2026-10-25 — Phát hành v1.2.1 trên GitHub
- `__version__` 1.2.1; đóng gói bằng `python tools/build_release.py` (PATH trỏ `.venv\Scripts` — máy phát triển chỉ còn Python 3.12, v1.2.0 dựng bằng 3.14): `QTPdfPro_Setup.exe` 89,9 MB, `QTPdfPro_Update.zip` = `QTPdfPro-v1.2.1-win64.zip` 128,3 MB.
- **Lỗi đóng gói đã sửa**: `.venv` có PyMuPDF 2.0 + gói phụ `pymupdf_layout` / `pymupdf4llm` (không có trong `requirements.txt`); `import fitz` tự `import pymupdf.layout` và nạp mô hình ONNX → bản `.exe` lần dựng đầu báo «Unhandled exception… layout_rf2.4.1+imf1.yaml» ngay khi mở. `build.bat` thêm `--exclude-module pymupdf.layout` và `--exclude-module pymupdf4llm` (ứng dụng không dùng; PyMuPDF tự bỏ qua khi `ImportError`).
- Máy phát triển có bản cài thật → không chạy thử bộ cài. **Smart App Control** (bật trên máy) chặn chạy bản `.exe` dựng lại lần 2 (chưa ký số); kiểm thay bằng: zip không còn tệp `pymupdf/layout`, chạy GUI từ mã nguồn khi chặn import `pymupdf.layout`/`pymupdf4llm` → mở cửa sổ phóng to, mở được PDF mẫu, `onnxruntime` nạp được. Lần dựng đầu (trước khi loại gói) đã chạy được tới bước `import fitz` trong bản đóng gói.
- `core/fill_sign.py`: thời điểm tạo chữ ký (`Signature.created`) luôn tăng dần (`_next_signature_created`) — hai chữ ký tạo cùng một tích tắc đồng hồ vẫn xếp đúng thứ tự trong thư viện.

### Sửa lỗi — 2026-10-25: cửa sổ mở xong nằm dưới thanh tác vụ
- **Hiện tượng**: khởi chạy QT PDF Pro thì cửa sổ không lên trước mà chỉ nhấp nháy trên thanh tác vụ, cỡ 1400×880; PdfCraft mở phóng to toàn màn hình.
- **Nguyên nhân**: `win.show()` cỡ cố định; Windows khoá tiền cảnh (foreground lock) với tiến trình khởi động chậm (nạp PySide6/PyMuPDF/ONNX vài giây, người dùng bấm sang cửa sổ khác trong lúc chờ) hoặc được mở bởi tiến trình nền (script cập nhật, bộ cài) → `SetForegroundWindow` bị từ chối.
- **Sửa** (`ui/app.py`): `show_main_window` mở **phóng to** (`showMaximized`, cỡ 1400×880 vẫn là cỡ khi bấm «Thu nhỏ cửa sổ»), `raise_` + `activateWindow`, rồi `_force_foreground` (khôi phục nếu đang thu nhỏ; gắn tạm hàng đợi nhập với luồng đang giữ tiền cảnh bằng `AttachThreadInput` rồi `SetForegroundWindow`); gọi lại một lần sau khi vòng lặp sự kiện chạy (mở tệp lớn từ dòng lệnh).
- **Kiểm thử**: `tests/test_app_startup.py` (2 bài); chạy thật từ tiến trình nền PowerShell: cửa sổ phóng to, là cửa sổ tiền cảnh. Toàn bộ: 183 qua, 3 bỏ qua.

---

## [1.2.0] — 2026-10-23 (OCR tiếng Việt cho PDF ảnh quét & phông giao diện Inter)

### 2026-10-23 — Phát hành v1.2.0 trên GitHub
- Đăng bộ mô hình OCR [ocr-models-v1](https://github.com/quangthoai1985/QTPdfPro/releases/tag/ocr-models-v1) (**pre-release**, `QTPdfPro_OCR_vi_v1.zip` 91 937 523 byte, SHA-256 `a9f6ea0f…a71b7` khớp mã ghim); `releases/latest` vẫn trỏ bản ứng dụng. Đã tải thật bằng `ocr --install` vào thư mục dữ liệu tạm (mạng máy phát triển ~140 KB/s → ~11 phút) và nhận dạng thử trang 1 Thông tư 47 (34 dòng).
- `__version__` 1.2.0; `python tools/build_release.py`: `QTPdfPro_Setup.exe` 95,5 MB (v1.1.0: 86,8 MB — thêm onnxruntime + phông Inter), `QTPdfPro_Update.zip` = `QTPdfPro-v1.2.0-win64.zip` 137,8 MB (gốc `QTPdfPro/`, có `onnxruntime.dll`, `assets/fonts/Inter-*.ttf`).
- Máy phát triển có bản cài thật (khoá gỡ cài `…_is1` tồn tại) → theo CLAUDE.md **không** chạy thử bộ cài; chạy `dist\QTPdfPro\QTPdfPro.exe --skip-default-prompt` với dữ liệu tạm: cửa sổ «QT PDF Pro v1.2.0» mở bình thường, phông Inter đã nạp, thẻ «OCR tiếng Việt» có ở Trang chủ / «Tất cả công cụ». OCR trong môi trường đóng gói đã chạy thử riêng (PyInstaller cùng cấu hình). 182/184 `pytest`.
- Phát hành cùng phiên «Font PDFCraft tương tự» (phần phông Inter, commit 8435e59) — phiên OCR dựng và đăng bản phát hành.

### 2026-10-23 — Phông giao diện Inter giống PdfCraft
- PdfCraft (`storytold/pdfcraft`, egui) dùng **Inter** Regular / Medium / SemiBold cho giao diện. Nhúng **Inter 4.1** chính thức (`rsms/inter`, tệp trùng kích thước với bản PdfCraft dùng) vào `qtpdfpro/ui/assets/fonts/` — Regular, Medium, SemiBold, Bold (~1,6 MB) + `OFL-Inter.txt` (SIL OFL 1.1, ghi vào `THIRD_PARTY_NOTICES.md`). Đủ **146/146 chữ cái tiếng Việt** ở cả 4 độ đậm; ký hiệu / emoji Inter không có (✕ ⌂ ✂ 📂…) Qt tự lấy từ Segoe UI Symbol / Emoji.
- `theme.py`: `load_ui_fonts` / `install_ui_fonts(app)` (gọi trong `ui/app.py` trước khi dựng cửa sổ) nạp phông một lần và đặt phông ứng dụng `["Inter", "Segoe UI", "Arial"]` **không nắn nét** (`PreferNoHinting`, giống cách egui vẽ); QSS Sáng/Tối `font-family: "Inter", "Segoe UI", …`, độ đậm tối đa **600** như PdfCraft (tiêu đề, nhãn «Soon», tiêu đề bảng — trước là 700). Thiếu tệp phông thì lùi về Segoe UI như trước.
- `home_page.py`: tên công cụ ở cột «Tất cả công cụ» tự rút gọn «…» (`_ElidedLabel`) — Inter rộng hơn Segoe UI ~5% làm nhãn «Soon» bị đẩy khỏi cột («Soo»); trước đây tên dài («PDF sang Word dạng dòng chả») cũng đã bị cắt cụt. `pdf_canvas.py`: nhãn khung soi bố cục dùng phông giao diện thay cho «Segoe UI» viết cứng.
- `build.bat` + `QTPdfPro.spec`: `--add-data` thư mục `fonts` (đã dựng thử `build.bat` vào thư mục tạm: phông nằm ở `_internal/qtpdfpro/ui/assets/fonts/`, spec sinh lại trùng nội dung).
- Lỗi gặp khi làm: nắn nét **dọc** hoặc **đầy đủ** (mặc định của DirectWrite) ép Inter 13 px vào lưới điểm ảnh làm **mất dấu hỏi trên chữ có mũ** («Kiểm» → «Kiếm», «thể» → «thế», «Ổn» → «Ôn») và chữ Medium dính nhau → `PreferNoHinting`. Chiều rộng tối thiểu cửa sổ khi xem tài liệu 1184 → 1208 px (vẫn ≤ 1400).
- **182/184** `pytest` (thêm `test_ui_fonts.py` 5 bài: đủ chữ Việt trong tệp phông, nạp vào Qt không trùng, QSS, cửa sổ dùng Inter SemiBold + không nắn nét, tên dài rút gọn giữ nhãn «Soon»). Đã chụp Trang chủ + khung tài liệu Sáng/Tối, phóng to kiểm dấu tiếng Việt.

### 2026-10-23 — OCR tiếng Việt cho PDF ảnh quét (mục B3) + tải bộ mô hình ngầm lần đầu (V5, mô-đun OCR)
- **Lõi `core/ocr.py`** (không PySide6, chỉ ONNX Runtime + OpenCV + numpy): PP-OCRv6 det small tìm dòng (tiền xử lý / hậu xử lý DB viết lại theo RapidOCR, nới khung chữ nhật chính xác không cần pyclipper) → VietOCR vgg_seq2seq đọc chữ (giải mã tham lam numpy, cắt dòng > 14:1 tại khoảng trắng). Thêm so với bản thử: xoá nét đỏ / xanh trước khi đọc, tách hai cột cùng hàng (`column_spans`), khôi phục gạch «-» đầu dòng, sửa chữ hoa lạc («BGDĐT NGÀY» → «ngày»), chân chữ theo hình chiếu mực, đậm / nghiêng ước lượng từ nét chữ, cỡ chữ gom theo trung vị cả tài liệu, dpi tự chọn theo ảnh quét (200–300). Trang đã có ≥ 100 ký tự chữ thật thì bỏ qua; chữ chèn sau khi scan (số / ngày) được đọc từ trang kết xuất.
- **Đầu ra**: `ocr_pdf` — PDF tìm kiếm được (ảnh giữ nguyên, lớp chữ ẩn Times New Roman nhúng tập con, dấu cách chép ra U+0020, đúng chỗ cả trên trang `/Rotate` 90/180/270); `ocr_to_text`; `ocr_to_docx` — dựng trang chữ thật + ảnh con dấu / chữ ký rồi chuyển bằng `convert_pdf_to_docx` (văn bản hành chính tự đi đường NĐ30).
- **Kết quả trên Thông tư 47/2026/TT-BGDĐT scan thật** (3 trang, 986 từ): lỗi ký tự theo dòng 0,25%, lỗi từ 2,2%, 4 lỗi dấu, ~5,5 giây/trang trên i7-7700; DOCX đúng 3 trang như bản gốc, phần đầu 2 cột, «Căn cứ…» nghiêng, tiêu đề / «Điều» đậm, con dấu + chữ ký neo đúng chỗ (dựng lại bằng Word).
- **Bộ mô hình `core/ocr_models.py`**: `QTPdfPro_OCR_vi_v1.zip` (91 937 523 byte: PP-OCRv6 det 10 MB + VietOCR ONNX 84 + 5 MB) **không nằm trong bộ cài**; tải từ GitHub Release `ocr-models-v1` (URL / kích thước / SHA-256 ghim trong mã, chỉ https + host GitHub qua `update_check._open`), giải nén chặn zip-slip, kiểm từng tệp theo `manifest.json`, cài vào `%LOCALAPPDATA%\QTPdfPro\modules\ocr-vi-1\`. Dựng bằng `tools/export_ocr_models.py` (môi trường riêng có PyTorch; tự kiểm ONNX khớp PyTorch).
- **Giao diện `ui/ocr_dialog.py`**: «OCR tiếng Việt» (`Ctrl+Shift+R`, menu Tệp, chế độ Chuyển đổi, Trang chủ, công cụ `ocr` `ready=True`). Lần đầu bấm là **tự tải ngầm** bộ mô hình (`OcrModelController` thuộc cửa sổ chính — đóng hộp thoại vẫn tải tiếp, xong báo thông báo nổi; thoát ứng dụng thì huỷ và đợi luồng). Hộp thoại: tệp nguồn (đếm trang ảnh quét), PDF / Word / văn bản, trang, bỏ trang có chữ, bỏ nét màu; bấm «Nhận dạng» khi đang tải thì chạy ngay khi tải xong; «Dừng» giữa các trang.
- **CLI** `ocr in.pdf [-o|--docx|--txt] [--pages] [--dpi] [--all-pages] [--no-clean] [--json]`, `ocr --status|--install|--remove`.
- `page_stamp.shrink_font_tables` tách thành hàm dùng chung; `onnxruntime>=1.20.0` vào `requirements.txt` + `THIRD_PARTY_NOTICES.md` (kèm giấy phép mô hình). Bản PyInstaller đóng được onnxruntime (đã chạy OCR trong bản đóng gói thử): thư mục cài +38 MB (305 → 343 MB), gói cập nhật +18,6 MB, bộ cài ước +8 MB (LZMA).
- Lỗi gặp khi làm: kéo giãn chữ bằng `Matrix(sx, 1)` làm cỡ chữ đọc lại tăng √sx → dùng `Matrix(sx, 1/sx)`; chèn từng từ làm MuPDF dính từ → chèn cả dòng; trang xoay 90/270 phải kéo theo trục dọc; chân chữ theo 78% khung lệch ở dòng ngắn → đo theo hình chiếu mực; `tests/test_ui.py` dùng «ocr» làm ví dụ Coming Soon (mở hộp thoại thật, treo test) → đổi sang «pdf_to_excel».
- **177/179** `pytest` (thêm `test_ocr.py` 26 bài — bài mô hình thật chạy khi máy có mô hình, `test_ocr_ui.py` 6 bài). 3 văn bản mẫu NĐ30 vẫn «Trùng khớp PDF gốc». Đã chụp hộp thoại OCR giao diện Sáng / Tối.
- **Chưa làm**: đăng GitHub Release `ocr-models-v1` (pre-release) — trước khi đăng, nút tải báo lỗi 404; thử thêm bản scan mờ / nghiêng / có bảng / fax; bảng biểu trên trang scan chưa dựng thành bảng Word.

### 2026-10-23 — Thử nghiệm OCR tiếng Việt trên bản scan thật, chốt phương án cho B3 (chỉ sửa tài liệu)
- So **6 nhóm công nghệ, gần 30 cấu hình** trên «Thông tư 47/2026/TT-BGDĐT» bản scan thật (3 trang, JPEG màu 200 dpi, có con dấu đỏ + chữ ký xanh; 986 từ). Bản chuẩn chép tay, mọi chỗ lệch soi lại trên ảnh; máy i7-7700, không GPU. Mã thử nghiệm để ở thư mục tạm, **không** đưa vào kho.
- **Chốt**: PP-OCRv6 det small (ONNX) tìm dòng + VietOCR `vgg_seq2seq` (xuất ONNX, khớp PyTorch 144/144 đoạn) đọc chữ, cắt dòng dài, lọc nét đỏ / xanh, giữ lớp chữ sẵn có → lỗi ký tự 0,75%, lỗi từ 3,3%, 3 lỗi dấu, 99/103 số hiệu, **5,1 giây/trang**; chỉ cần thêm `onnxruntime` + ~100 MB mô hình (tải qua V5).
- Loại: bộ đọc chữ PP-OCRv5/v6 (từ điển thiếu 88/146 chữ cái tiếng Việt), Tesseract làm chính (sai dấu gấp 6 lần; qua PyMuPDF còn dính từ — lỗi từ 29%), VLM PaddleOCR-VL-1.6 / SenOCR-Vi trên CPU (30–216 giây mỗi dòng, đọc «BGDĐT» → «BGDDT»), OCR của Windows (thiếu gói tiếng Việt).
- Phát hiện: văn bản scan có số hiệu / ngày do phần mềm cấp số **chèn dạng chữ thật sau khi scan** — OCR riêng ảnh gốc sẽ mất số hiệu.
- Cập nhật `docs/DE_XUAT_TINH_NANG.md` (B3, V5, Giai đoạn 2 — bảng số liệu và dây chuyền chi tiết; mốc OCR v1.1 → v1.2), `CLAUDE.md` mục 5 (6 rào cản mới) và mục 6.

---

## [1.1.0] — 2026-10-23 (Điền & Ký: gõ chữ vào dòng chấm, dấu ✓ ✕, ngày tháng, chữ ký hình ảnh)

### 2026-10-23 — «Điền & Ký» giai đoạn 1: gõ chữ bắt dòng chấm, dấu ✓ ✕ ● ─, ngày tháng, thư viện chữ ký
- **Lõi `core/fill_sign.py`** (không PySide6): `find_leaders` tìm dòng chấm «……» / «.....» / gạch dưới «____» trong chữ (rawdict, chỉ dòng nằm ngang khi xem) và đường kẻ ngang mảnh không phải gạch chân chữ in sẵn; `snap_text_target` đặt chân chữ lên dòng (nâng ~0,14 cỡ chữ để dấu dưới không lẫn chấm), cỡ chữ theo chữ in quanh đó, nhấp ở ¼ đầu dòng thì bắt đầu đầu dòng; `add_fill_text` (FreeText `/IT /FreeTextTypeWriter`, hình hiển thị dựng bằng `page_stamp._TextStamps` → phông Windows nhúng tập con, `ToUnicode` gọn — chép chữ ra đúng dấu cách), `rebuild_fill_text`; `add_mark` ✓ ✕ ● ─ vẽ vector, tự căn giữa ô vuông (☐ hoặc khung 5–24 pt); `format_date` (`dmy`, `nd30`, `nd30_cap`, `dmy_dash`, `dmy_dot`); `Signature` (vẽ / gõ tên / ảnh, chữ ký nháy), `add_signature` (nhấp = cỡ mặc định 150 pt, chữ ký nháy 60 pt, giới hạn cao; kéo khung = vừa khung giữ tỷ lệ), `render_signature_png`; `clean_signature_photo` (OpenCV: đóng hình thái học trên **kênh tối nhất** để ước lượng giấy, độ đậm, ngưỡng kép + bỏ đốm, xoá mặt bàn tối, **giữ màu mực từng điểm**, cắt sát, điểm trong suốt không mang màu → PNG nhỏ), `prepare_signature_image`; `SignatureLibrary` (`<dữ liệu>/signatures/<id>.qtsig`, **mã hoá DPAPI** `CryptProtectData` + entropy riêng, tệp hỏng bị bỏ qua); `apply_fill_operations` (JSON).
- `annotations.py`: `APP_KIND_LABELS` (Chữ điền / Ngày tháng / Dấu điền / Chữ ký / Chữ ký nháy trong ngăn «Chú thích»). `EditSession`: `leaders`/`boxes` (đệm theo trang), `fill_target`, `add_fill_text`, `add_fill_mark`, `add_signature`, sửa nội dung chữ điền.
- **Giao diện**: chế độ **«Điền & Ký»** trên thanh chế độ (`CATEGORIES`, nhóm công cụ «ĐIỀN & KÝ»: Điền & Ký, Thư viện chữ ký, Điền biểu mẫu PDF — Coming Soon), `Ctrl+Shift+F`, menu Chỉnh sửa PDF, thẻ ở cột trái, `STRIP_TOOLS["fill"]`. `EditToolbar(toolset="fill")` dùng chung `AnnotationController`: Aa Gõ chữ, ✓, ✕, ●, ─, 📅 Ngày, ✍ Chữ ký, ✍ₙ Chữ ký nháy, chọn, tẩy; ô «Bắt dòng chấm / ô vuông», mẫu ngày, ô chọn chữ ký có ảnh xem trước + «Thư viện chữ ký…». Rê chuột thấy khung xem trước (vạch chân chữ). Nhấp ký khi chưa có chữ ký → hộp thoại tạo chữ ký rồi đặt luôn vào chỗ vừa nhấp. `ui/signature_dialog.py`: `SignatureCreateDialog` (thẻ Vẽ — `SignaturePad`, Gõ tên — báo khi phông thiếu chữ Việt, Ảnh có sẵn — tách nền trắng, Ảnh chụp trên giấy — thanh «độ nhạy mực», «giữ màu mực»), `SignatureManagerDialog`; ghi chú «chữ ký hình ảnh không thay thế chữ ký số».
- **CLI**: `fill` (`--text/--check/--cross/--dot/--line TRANG:X,Y[:CHỮ]`, `--date --date-format`, `--sign/--initials` + `--signature-id|--signature-image|--signature-text`, `--no-snap`, `--ops`, `--leaders`, `--flatten`, `--json`), `signature list|add|delete|clean`.
- Lỗi gặp khi làm: đóng hình thái học **từng kênh màu** coi con dấu đỏ là «giấy» ở kênh đỏ → vệt xanh quanh dấu; làm mờ ước lượng giấy tràn qua mép bóng tay thành «mực» → dùng kênh tối nhất, không làm mờ, nới vùng mặt bàn. Phông viết tay của Windows (Segoe Script/Print, Ink Free, Gabriola) **thiếu chữ tiếng Việt** → chữ ký gõ tên lùi về Times New Roman nghiêng (báo trên hộp thoại). Đọc `doc[0].load_annot(x).rect` (trang tạm bị thu hồi) gây lỗi bộ nhớ — giữ biến trang.
- **146/147** `pytest` (thêm `test_fill_sign.py` 11 bài, `test_fill_sign_ui.py` 3 bài — chuột thật trên khung đọc). Đã chụp giao diện chế độ Điền & Ký, các thẻ của hộp thoại tạo chữ ký, thư viện chữ ký.

---

## [1.0.2] — 2026-10-23 (Thanh top ngang, Trang chủ sắp lại, báo bản mới ngay khi mở)

### 2026-10-23 — Thanh top ngang, Trang chủ sắp lại, kiểm tra bản mới ngay khi mở
- **Thanh top một hàng** (`MainWindow._build_top_bar`): `⌂ Trang chủ` · `📂 Mở` · các menu **Tệp · Xem · Công cụ · Chỉnh sửa PDF · Trợ giúp** thành nút thả xuống nằm ngang (`menu_buttons`, mỗi submenu của `main_menu`; bỏ nút «☰ Menu» và «？», đổi tên menu «Công cụ && Chuyển đổi» → «Công cụ») · nhãn nhắc bản mới · ô tìm công cụ Ctrl+K (chuyển từ thanh chế độ lên) · GitHub · Sáng/Tối. Hàng tab tài liệu (`tab_strip`) tách riêng và **chỉ hiện khi có tài liệu mở**; thanh chế độ gọn lại (chiều rộng tối thiểu cửa sổ giảm). QSS mới: `topBar`, `menuBarBtn`, `openTopBtn`, `homeTabBtn` (chữ «Trang chủ»), `updateBadgeBtn`.
- **Trang chủ** (`ui/home_page.py`): lời chào gọn + nhãn phiên bản; «Bắt đầu» = thẻ **Mở tệp PDF** (kéo thả) cạnh thẻ **NĐ30** (xếp chồng khi hẹp); **Gần đây** đưa lên ngay dưới (6 tệp); **Công cụ đề xuất** xuống dưới (bỏ thẻ «Mở tệp» khỏi lưới); chân trang gom quyền riêng tư + GitHub + Bản phát hành (bỏ 2 nút này khỏi thẻ NĐ30).
- **Kiểm tra bản mới ngay khi mở**: `STARTUP_CHECK_DELAY_MS` 4000 → 600 ms; `UpdateController.start_auto_check` **bỏ giới hạn 1 lần/ngày** (hỏi GitHub mỗi lần mở, luồng nền; `core.update_check.should_auto_check` vẫn còn nhưng UI không dùng). Có bản mới là **báo ngay** (`announce`): thông báo nổi + nhãn «🎉 Có bản mới vX — Cập nhật» ở thanh top, *rồi mới* tải ngầm (trước đây chỉ báo sau khi tải xong); trong lúc tải: «Đã có bản vX — đang tải ngầm…», xong đổi sang «Khởi động lại để cập nhật» (nhãn xanh lá). Bản đã «Bỏ qua» vẫn không báo.
- **«ℹ» và «📄 Xuất Word»** chuyển vào `doc_controls` nên chỉ hiện khi đang xem tài liệu (ẩn ở Trang chủ).
- **Test**: sửa `test_update_ui.py` (không còn «cùng ngày → không hỏi lại»), thêm `test_startup_check_announces_new_version_immediately`; `test_ui.py` kiểm nút Mở, 5 menu ngang, `tab_strip` ẩn/hiện. Đã chụp thử cửa sổ Sáng/Tối (Trang chủ, khung tài liệu) — tiếng Việt hiển thị đúng.

---

## [1.0.1] — 2026-10-21 (Khung xem tài liệu gọn hơn: thanh công cụ nhanh thay cột trái)

### 2026-10-21 — Phát hành v1.0.1 trên GitHub
- `__version__` = `1.0.1`. Đóng gói bằng `python tools/build_release.py` (PyInstaller 6.22.3, Python 3.14; Inno Setup 6.7.3 chưa có trên máy nên script tự cài bằng `winget --scope user`; ISCC không cảnh báo; `QTPdfPro.spec` không đổi): `QTPdfPro_Setup.exe` **86,8 MB** (SHA-256 `27b5400c489e0d0f6f14238dea983fc4a7ab5827bb8462236f8bc39bdecba1fd`), `QTPdfPro_Update.zip` = `QTPdfPro-v1.0.1-win64.zip` **123,3 MB** (SHA-256 `7e627164190b2db66988fa31d70909551cd8c9720c8cabc58334e377777b78d3`, 321 mục, thư mục gốc `QTPdfPro/` có `QTPdfPro.exe` + `_internal/`).
- Chạy thử `dist\QTPdfPro\QTPdfPro.exe --skip-default-prompt <PDF mẫu>` với dữ liệu tạm: cửa sổ «QT PDF Pro v1.0.1 — …». **Không** cài thử / gỡ im lặng bộ cài lần này: máy đang có bản QT PDF Pro cài thật (cùng `AppId`), gỡ bản thử sẽ xoá khoá gỡ cài đặt & liên kết `.pdf` của bản thật — muốn thử bộ cài thì dùng máy ảo / tài khoản Windows khác.
- Người dùng v1.0.0 nhận bản này qua trình tải cập nhật ngầm (`QTPdfPro_Update.zip`); v0.5.0 qua `QTPdfPro-v1.0.1-win64.zip`.

### 2026-10-21 — Gọn khung xem tài liệu: ẩn cột công cụ trái, thêm thanh công cụ nhanh trên cùng
- **Cột «Tất cả công cụ» bên trái mặc định ẩn** khi xem tài liệu (khung đọc rộng thêm ~255 px). Bật lại bằng **F3**, nút **«◧ Bảng công cụ»** hoặc ☰ Menu › Xem; tắt bằng ✕ trên cột. Lựa chọn áp cho mọi tab và **được ghi nhớ** (`settings.show_tools_panel`, mặc định `False`). Đổi chế độ trên thanh chế độ **không còn tự bật** cột trái; chế độ đọc tập trung (F11) khôi phục theo lựa chọn đã nhớ.
- **Thanh công cụ nhanh** (`MainWindow.tool_strip`, tầng 3 dưới thanh chế độ, chỉ hiện khi xem tài liệu, ẩn ở Trang chủ và F11): nút đổi theo chế độ đang chọn — `STRIP_TOOLS` trong `ui/main_window.py`: *Tất cả công cụ* (Word NĐ30, Kiểm tra NĐ30, Chỉnh sửa, Sắp xếp trang, Nén, Dấu nước, Số trang, Mật khẩu, In), *Đọc* (Tìm kiếm, Trích văn bản, Mục lục, Xoay trái/phải, Đọc tập trung, Thuộc tính, In), *Chuyển đổi* (Word NĐ30 / 1:1 / dòng chảy, Tuỳ chỉnh xuất…, Kiểm tra NĐ30, Kiểm chứng DOCX, Hàng loạt), *Chỉnh sửa* (Sắp xếp trang, Ghép, Tách, Trích trang, Nén, Dấu nước, Số trang — công cụ chú thích vẫn ở thanh chỉnh sửa), *Ký số & Bảo mật* (Soi chữ ký số, Đặt / Gỡ mật khẩu, Ký số và Xác thực chữ ký hiện mờ «Coming Soon»). Nút gọi `run_tool(khoá)` (hoặc lệnh riêng `:rotate_left`, `:convert_dialog`), chú thích khi trỏ chuột lấy từ danh mục. Dùng `FlowLayout` nên tự xuống dòng, **không tăng** chiều rộng tối thiểu cửa sổ (vẫn 1376 px). QSS `toolStrip` / `stripToolBtn` / `stripToolSoonBtn` cho cả Sáng/Tối.
- Đã chụp thử cửa sổ (dữ liệu tạm) ở các chế độ Tất cả / Chuyển đổi / Chỉnh sửa, Sáng/Tối, bật/tắt cột trái: tiếng Việt hiển thị đúng. Lỗi gặp khi làm: đổi chế độ thì nút cũ còn đè nút mới (`deleteLater` chỉ xoá khi về vòng lặp sự kiện) → ẩn nút cũ ngay trước khi xoá.
- **131/132** `pytest` (1 bài in qua trình điều khiển bỏ qua mặc định). Thêm `test_tool_strip_replaces_left_panel_and_remembers_choice`; sửa `test_ui.py`/`test_edit_ui.py` theo hành vi mới (cột trái ẩn → kiểm lọc thẻ bằng `isHidden`).

---

## [1.0.0] — 2026-10-21 (Bộ cài Windows, trình xem PDF mặc định & tự cập nhật ngầm)

### 2026-10-21 — Bộ cài Inno Setup, đăng ký trình mở .pdf, tải cập nhật ngầm, phát hành v1.0.0
- **Bộ cài `installer.iss`** (Inno Setup 6.7.3, cài bằng `winget install JRSoftware.InnoSetup --scope user`) → `dist\QTPdfPro_Setup.exe`: **cài theo người dùng, không UAC** (`PrivilegesRequired=lowest`) vào `%LOCALAPPDATA%\Programs\QT PDF Pro`; lối tắt Start Menu (+ màn hình nền tuỳ chọn); giao diện tiếng Việt (`installer/Vietnamese.isl` tự viết, gộp với `compiler:Default.isl`); cài đè xoá `_internal` cũ; `AppMutex=QTPdfPro.AppMutex` (ứng dụng giữ mutex này trong `ui/app.py`) + `CloseApplications`; `/SILENT`, `/VERYSILENT /SUPPRESSMSGBOXES`. Gỡ cài đặt xoá thư mục cài, `.old`, bộ đệm `%LOCALAPPDATA%\QT PDF Pro`, mọi khoá registry; hỏi trước khi xoá thiết lập `%LOCALAPPDATA%\QTPdfPro` (gỡ im lặng thì giữ).
- **Đăng ký trình mở `.pdf`** (HKCU, `core/file_assoc.py` là nguồn chuẩn, test đối chiếu với `[Registry]` của `installer.iss`): ProgID `HKCU\Software\Classes\QTPdfPro.PDF` (lệnh mở `"…\QTPdfPro.exe" "%1"`, biểu tượng), `.pdf\OpenWithProgids`, `Applications\QTPdfPro.exe\SupportedTypes`, `Software\QTPdfPro\Capabilities\FileAssociations` + `RegisteredApplications`, `App Paths`. Windows 10/11 **không cho ứng dụng tự đặt mình làm mặc định** (`UserChoice` có mã băm, Windows 11 có driver UCPD bảo vệ `.pdf`) — nên cuối bộ cài tự mở `ms-settings:defaultapps?registeredAppUser=QTPdfPro` (trang của chính QT PDF Pro, bấm «Đặt mặc định» một lần; bỏ qua nếu đã là mặc định hoặc cài im lặng). Ứng dụng: ☰ Menu › Trợ giúp › «Đặt QT PDF Pro làm trình xem PDF mặc định...» (`ui/default_app.py`; bản giải nén tay tự đăng ký `.exe` đang chạy), lần đầu chạy bản cài hỏi một lần (`default_app_prompted`; bộ cài mở ứng dụng kèm `--skip-default-prompt` để không hỏi trùng). CLI `assoc [--status|--register --exe …|--open-settings] [--json]`.
- **Tải cập nhật ngầm** (`core/updater.py` — `auto_install_blocker`, `download_and_prepare`, `PreparedUpdate`): tự kiểm tra thấy bản mới (không «Bỏ qua») và bản đang chạy là `.exe` cài ở thư mục ghi được → `BackgroundUpdateWorker` tải `QTPdfPro_Update.zip` (kiểm SHA-256) về **`%LOCALAPPDATA%\QT PDF Pro\updates\`**, giải nén, sinh script; thông báo «✅ Bản vX.Y.Z đã tải xong — Khởi động lại để cập nhật». Không bấm thì bản mới **được cài khi thoát** (không mở lại). Lỗi tải → lùi về thông báo «Cập nhật» thủ công. Tắt được ở ☰ Menu › Trợ giúp › «Tự tải bản mới ở chế độ nền & cài khi thoát» (`auto_download_updates`).
- **`core/update_check.py`**: tệp cập nhật chính tên **`QTPdfPro_Update.zip`** (`UPDATE_ASSET_NAME`), vẫn nhận tên cũ `QTPdfPro-v<x.y.z>-win64.zip`; `updates_dir()` = `%LOCALAPPDATA%\QT PDF Pro\updates` (ngoài thư mục cài `Programs`; `QT_PDF_PRO_DATA` khi test); script `apply_update.ps1` chép lại `unins000.exe/.dat` của bộ cài sang thư mục mới và ghi `DisplayVersion` vào `HKCU\…\Uninstall\{A23779E2-FE6A-4983-9D0C-82D2465C4D8B}_is1` (`INNO_APP_ID`, trùng `AppId`); dọn `QTPdfPro_Update.zip` cũ lúc khởi động.
- **`tools/build_release.py`**: tự cài PyInstaller (pip) / Inno Setup (winget → choco) nếu thiếu, chạy `build.bat`, `iscc /DAppVersion=<__version__>`, nén `dist\QTPdfPro` → `QTPdfPro_Update.zip` (thư mục gốc `QTPdfPro/`) + bản sao tên cũ `QTPdfPro-v1.0.0-win64.zip` cho người dùng v0.5.0 (bản đó chỉ nhận tên cũ), in SHA-256.
- **Đóng gói** (PyInstaller 6.22.3, Python 3.14, Inno Setup 6.7.3 — ISCC không cảnh báo): `QTPdfPro_Setup.exe` **88,8 MB** (SHA-256 `a346164353645ea3fc327137dca28f0ee6f7e88196794d4f9ed92a1213c978b1`), `QTPdfPro_Update.zip` = `QTPdfPro-v1.0.0-win64.zip` **122,8 MB** (SHA-256 `cd3c66f904d7eba0d1c2301e2ff4c280ac14be6b2f97ae14809568641cda15df`). `QTPdfPro.spec` sinh lại không đổi nội dung.
- **Chạy thử đầu-cuối trên máy** (thư mục tạm, dữ liệu tạm): `QTPdfPro_Setup.exe /VERYSILENT /SUPPRESSMSGBOXES /DIR=…\Cài thử\QT PDF Pro` → mã 0, có `unins000.exe/.dat`, lối tắt Start Menu, «Apps & features» hiện `QT PDF Pro 1.0.0`, `cli assoc --json` báo đã đăng ký (mặc định vẫn là `MSEdgePDF` — đúng: Windows bắt người dùng tự chọn); mở `.exe` kèm PDF mẫu bằng đúng lệnh đã đăng ký → cửa sổ «QT PDF Pro v1.0.0 — …». Hoán đổi cập nhật thật trên bản cài (giả làm 1.0.1, `QTPdfPro_Update.zip`): giải nén 3,3 giây, script mã 0, giữ `unins*`, tạo `.old`, `DisplayVersion` → `1.0.1`. Gỡ im lặng → thư mục cài, `.old`, ProgID, Capabilities, RegisteredApplications, OpenWithProgids, App Paths, khoá gỡ cài, lối tắt đều đã xoá. Chưa bấm thử giao diện bộ cài có cửa sổ (chỉ chạy im lặng).
- `__version__` = `1.0.0`. **130/131** `pytest` (1 bài in qua trình điều khiển bỏ qua mặc định). Kiểm thử mới: `tests/test_installer.py` (registry dưới khoá tạm `HKCU\Software\QTPdfProTest-…` rồi xoá, đối chiếu `installer.iss` ↔ `file_assoc`, BOM, zip cập nhật), thêm vào `test_update_check.py` (tên tệp mới, giữ `unins*` khi chạy script thật, thư mục tải mặc định) và `test_update_ui.py` (tải ngầm → khởi động lại / cài khi thoát, lỗi tải, tắt tự tải, trình xem mặc định).

---

## [0.5.0] — 2026-10-20 (In tài liệu, công cụ văn phòng & tự cập nhật)

### 2026-10-20 — Phát hành bản Release v0.5.0 trên GitHub
- Gộp vào `main` hai nhánh làm song song: «In tài liệu» (`claude/recursing-borg-149273`, A1) và «Công cụ văn phòng» (`claude/hungry-hermann-d58117`, A2 + A3/A4 một phần); xung đột chỉ ở các dòng thêm cạnh nhau (`cli.py`, `main_window.py`, `settings.py`, CHANGELOG, CLAUDE.md) — giữ cả hai bên.
- `__version__` = `0.5.0`. Danh mục: 41 công cụ — 30 dùng được; «Xem 2 trang song song» dời mốc sang **v0.6**, «So sánh 2 tệp PDF» sang **v0.7** (theo lộ trình).
- **Bản đầu tiên có trình tự cập nhật** (V4): người dùng v0.4.0 phải tải tay bản này một lần; từ v0.5.0 trở đi bấm «Cập nhật» là xong. Tệp phát hành giữ đúng mẫu `QTPdfPro-v0.5.0-win64.zip` (thư mục gốc `QTPdfPro/`).
- Đóng gói: PyInstaller 6.22.3, Python 3.14.0, PySide6 6.11.2, PyMuPDF 1.28.2 — thư mục 303,5 MB / 321 tệp, nén còn **127,1 MB** (`QTPdfPro-v0.5.0-win64.zip`, SHA-256 `544e79d6701b5f055211be654ee6b7227506b287af91dcf64e7ed272d0658deb`); `QTPdfPro.spec` sinh lại không đổi. Tệp zip tạo bằng `zipfile` (đường dẫn `/`, thư mục gốc `QTPdfPro/`) và đã giải nén thử bằng chính `update_check.extract_update` → tìm thấy `QTPdfPro/QTPdfPro.exe`.
- Chạy thử `dist\QTPdfPro\QTPdfPro.exe` (dữ liệu tạm): tiêu đề «QT PDF Pro v0.5.0 — …», mở `samples/nd30/cong_van_mau.pdf`; `Qt6PrintSupport.dll` + `QtPrintSupport.pyd` có trong gói (Qt 6 không còn plugin `printsupport` riêng). Chưa in thử ra giấy từ bản .exe.
- **121/121** `pytest` (1 bài in qua trình điều khiển Windows bỏ qua mặc định).

### 2026-10-20 — Tự phát hiện bản mới & cập nhật một chạm từ GitHub Release (mục V4)
- **`core/update_check.py`** (không PySide6, chỉ `urllib`): đọc `releases/latest` của kho trong `__github_repo__`, so thẻ với `__version__` theo SemVer (bỏ qua bản nháp, pre-release và thẻ `-rc`/`-beta`), chọn tệp **`QTPdfPro-v<x.y.z>-win64.zip`**, trả ghi chú phát hành. Tải về `<thư mục dữ liệu>/updates/` qua tệp `.part`: có tiến trình, huỷ được, kiểm kích thước + **SHA-256** (trường `digest` của asset). Chỉ nhận **https + host GitHub** (`api.github.com`, `github.com`, `objects.githubusercontent.com`, `release-assets.githubusercontent.com`), kiểm từng bước chuyển hướng và URL cuối; timeout + User-Agent `QTPdfPro/<phiên bản>`. Biến `QT_PDF_PRO_UPDATE_API` (chỉ để kiểm thử) đổi địa chỉ API và cho phép `127.0.0.1`/`localhost`.
- **Cài bản mới** (bản đóng gói onedir): giải nén vào `updates/staging` (chặn đường dẫn thoát ra ngoài), sinh `apply_update.ps1` (UTF-8 có BOM, `param` đầu tiên). Script đợi ứng dụng thoát, đổi thư mục cài thành `.old` (khôi phục nếu lỗi), chuyển bản mới vào (khác ổ đĩa thì chép), mở lại ứng dụng; lần khởi động sau báo «Đã cập nhật lên …» và xoá `.old`, thư mục tạm, tệp zip cũ. Thư mục cài không ghi được (Program Files) → chỉ tải về, mở thư mục chứa tệp và hướng dẫn chép tay. Chạy từ mã nguồn → chỉ báo và mở trang phát hành.
- **Giao diện** (`ui/update_dialog.py`, `MainWindow` chỉ thêm 5 dòng): tự kiểm tra 4 giây sau khi mở, tối đa 1 lần/ngày, chạy nền `QThread`; thông báo nổi góc dưới phải «🎉 Đã có bản vX.Y.Z — Cập nhật»; hộp thoại ghi chú phát hành (Markdown), dung lượng, «Tải về & cập nhật» / «Để sau» / «Bỏ qua bản này», thanh tiến trình, Huỷ, rồi «Khởi động lại & cập nhật» / «Cài khi thoát ứng dụng». Khởi động lại đi qua `closeEvent` nên vẫn hỏi lưu tab chưa lưu (bấm Huỷ thì để cài khi thoát). ☰ Menu › Trợ giúp: «Kiểm tra cập nhật...» (báo «Bạn đang dùng bản mới nhất») và «Tự kiểm tra cập nhật khi khởi động». Cài đặt mới: `auto_check_updates`, `last_update_check`, `skipped_update_version`.
- **CLI**: `update --check [--json]`, `update --download [-o thư_mục] [--json]`.
- **Kiểm thử**: `tests/test_update_check.py` (18 bài: SemVer, bỏ pre-release, chọn asset, đúng/sai SHA-256, sai host / chuyển hướng lạ, huỷ giữa chừng, HTTP server cục bộ qua đúng `urllib`, nhịp 1 lần/ngày, zip-slip, nội dung + mã hoá script, **chạy script thật trên thư mục giả** đổi `.old`, dọn dẹp, CLI) và `tests/test_update_ui.py` (7 bài, giả lập hộp thoại modal). **87/87** `pytest`; không bài nào gọi mạng thật.
- **Chạy thử đầu-cuối trên bản `build.bat`** (thư mục tạm): bản 0.4.0 cài ở `E:\…\Ứng dụng\QTPdfPro` (có dấu và khoảng trắng, khác ổ với dữ liệu trên C:), server cục bộ phát tệp zip 166 MB của bản build 0.4.1 qua chuyển hướng 302 → tự báo bản mới, tải + kiểm SHA-256, giải nén, khởi động lại → script thay 319/319 tệp trong ~2 giây → mở lại tiêu đề «QT PDF Pro v0.4.1», thông báo «Đã cập nhật lên QT PDF Pro v0.4.1.», `.old` đã xoá. Kiểm tra thật với API GitHub: đang ở v0.4.0 → «Bạn đang dùng bản mới nhất»; tệp v0.4.0 được chuyển hướng tới `release-assets.githubusercontent.com` (được chấp nhận).
- **Việc còn dở**: khi phát hành phải giữ đúng tên tệp `QTPdfPro-v<x.y.z>-win64.zip` (thư mục gốc `QTPdfPro/` trong zip) thì trình cập nhật mới nhận ra. Bản v0.4.0 chưa có trình cập nhật — người dùng phải tải tay bản kế tiếp một lần.
### 2026-10-20 — Chức năng «In tài liệu» (Ctrl+P) — mục A1 của lộ trình v0.5
Trước đây ứng dụng chưa có chức năng in. Học ý tưởng hộp thoại in của cit-pdf (không chép mã — AGPL-3.0).

#### Thêm mới — Engine (`qtpdfpro/core/printing.py`, không phụ thuộc PySide6)
- **Khoảng trang** `parse_print_range`: cú pháp của `cli extract` (`1-3,5`, `end`, `le`/`chan`) cộng khoảng mở `8-` (từ trang 8 tới hết) và `-3`; giữ thứ tự nhập, bỏ trùng; chịu gạch ngang dài «–» khi dán từ Word. `resolve_print_pages` cho «Tất cả / Trang hiện tại / Tuỳ chọn»; `apply_subset` lọc trang lẻ / chẵn (theo số trang) và in ngược thứ tự — dùng để **in 2 mặt thủ công** trên máy in không có in 2 mặt tự động.
- **Kế hoạch in** `plan_print` / `plan_document` → `PrintPlan` gồm các `PrintSheet` (trang, góc xoay thêm, khung đặt ảnh trên tờ, tỷ lệ, cờ mất mép): khổ A4 / A5 / A3 / Letter / Legal; hướng giấy «Tự động theo trang» (theo đa số trang được in) / Dọc / Ngang; **tự xoay** trang khác hướng giấy (trang ngang trên giấy dọc xoay ngược chiều kim đồng hồ — đầu trang về mép gáy; trang dọc trên giấy ngang xoay thuận chiều); tỷ lệ «Vừa khổ giấy» (căn giữa vùng in được, tránh lề phần cứng của máy in) / «Cỡ thật (100%)» (căn giữa tờ giấy, báo mất mép) / «Chỉ thu nhỏ trang quá khổ». `job_sheets` nhân bản (trọn bộ hoặc 1-1, 2-2…) và chèn tờ trắng giữa các bộ khi in 2 mặt để bộ sau bắt đầu ở mặt trước.
- **Kết xuất** `render_sheet` / `render_sheet_pixmap`: PyMuPDF dựng ảnh đúng cỡ khung ở DPI máy in (`clamp_print_dpi` giới hạn 300–600 dpi; trang quá khổ như A0 tự hạ DPI để một ảnh ≤ 48 triệu điểm ảnh), **đen trắng = pixmap xám 1 kênh** (dữ liệu gửi máy in nhỏ hơn 3 lần), in kèm chú thích / con dấu / chữ ký (`annots=True`, tắt được).
- `PrintOptions` (chuẩn hoá giá trị lạ, `to_settings`/`from_settings` — nhớ máy in, khổ giấy, hướng, tỷ lệ, 2 mặt, màu, chất lượng; **không** nhớ số bản và khoảng trang); `printing_allowed` (tôn trọng cờ cấm in của PDF mã hoá); `snapshot_pdf_bytes` (bản chụp tài liệu kèm chú thích chưa lưu cho luồng in); `print_to_pdf` dựng «bản in» thành PDF chỉ bằng PyMuPDF.
- `settings.py`: trường mới `print_settings`.

#### Thêm mới — Giao diện
- **`ui/print_job.py`**: gửi lệnh in bằng `QPrinter` độ phân giải cao — `setFullPage(True)` (gốc toạ độ = góc tờ giấy), khổ / hướng / màu / 2 mặt, đọc lề phần cứng của máy in; để trình điều khiển tự in nhiều bản khi hỗ trợ (`supportsMultipleCopies`), ngược lại nhân bản trong lệnh in; dừng giữa chừng gọi `printer.abort()` và xoá tệp dở. Máy in ảo «Microsoft Print to PDF» / «XPS Document Writer» được hỏi nơi lưu trước (tránh hộp thoại của trình điều khiển bật lên trong luồng nền).
- **Hộp thoại «In tài liệu»** (`ui/print_dialog.py`): chọn máy in (mặc định của Windows, kèm mục «💾 Lưu bản in thành tệp PDF…»), hiện khả năng máy in (in 2 mặt tự động, máy in màu / đen trắng — mục không hỗ trợ bị làm mờ kèm gợi ý in 2 mặt thủ công), số bản + «In trọn từng bộ», trang in (Tất cả / Trang hiện tại / Tuỳ chọn + báo lỗi khoảng trang ngay khi gõ), lọc trang lẻ / chẵn, in ngược, khổ giấy, hướng, tỷ lệ, tự xoay, in 2 mặt, màu / đen trắng, chất lượng (theo máy in tối đa 600 dpi / nhanh 300 dpi), in kèm chú thích. **Xem trước từng tờ** đúng như sẽ in (tờ giấy, viền vùng in được, ảnh trang đặt theo kế hoạch, đen trắng), ◀ ▶ / PgUp PgDn, dòng tóm tắt. In trong `QThread` (luồng in mở bản chụp tài liệu riêng — PyMuPDF không dùng chung tài liệu giữa các luồng) có thanh tiến trình và nút «Dừng in»; nhớ thiết lập lần trước trong `settings.json`.
- `MainWindow`: menu «Tệp → In…» **Ctrl+P**, thẻ «🖨 In tài liệu» ở cột «Tất cả công cụ» của tab, công cụ «In tài liệu» (`print`, nhóm Đọc) trong danh mục / Ctrl+K; báo «🖨 Đã gửi n tờ tới …» / «💾 Đã lưu bản in …».
- CLI `print`: `--to-pdf` (dựng bản in ra PDF, không cần máy in), `--printer TÊN|mac-dinh`, `--plan` (xem hướng / tỷ lệ / xoay từng tờ), `--list-printers`; `--paper --orientation --scale --no-auto-rotate --grayscale --duplex --copies --no-collate --subset --reverse --no-annots --dpi --json`. Bắt buộc chọn đích — không bao giờ tự in ra máy in mặc định.

#### Kiểm thử
- `tests/test_printing.py` (12 bài): khoảng trang, tự xoay & hướng giấy, tỷ lệ & lề máy in, nhân bản / tờ trắng khi in 2 mặt, chuẩn hoá & nhớ thiết lập, DPI, ảnh xám / xoay / chú thích, `print_to_pdf`, cờ cấm in, `cli print`.
- `tests/test_print_ui.py` (5 bài): in bằng `QPrinter` `PdfFormat` ra tệp tạm (số trang, hướng, ảnh `DeviceGray`, dừng giữa chừng), hộp thoại in (khoảng trang sai, in «2-» ra PDF, nhớ thiết lập), điều hướng xem trước, Ctrl+P / thẻ công cụ / `run_tool("print")` (giả lập `exec`, không mở hộp thoại modal). Bài in qua trình điều khiển Windows («Microsoft Print to PDF» ghi ra tệp) chỉ chạy khi đặt `QTPDFPRO_NATIVE_PRINT_TEST=1`.
- Đã chạy tay: in qua trình điều khiển «Microsoft Print to PDF» trong `QThread` (3 tờ × 2 bản do trình điều khiển nhân → 6 trang, chú thích & trang xoay đúng); chụp hộp thoại Sáng / Tối kiểm tra tiếng Việt. **Chưa in thử ra giấy** trên máy in thật (cần người dùng đồng ý).
- **78/78** `pytest` đạt (+1 bài in qua trình điều khiển bỏ qua mặc định).

#### Rào cản kỹ thuật đã gặp (ghi vào CLAUDE.md mục 5)
- In qua hàng đợi in của Windows khi bật «Để Windows quản lý máy in mặc định» (`LegacyDefaultPrinterMode = 0`) làm Windows **đổi máy in mặc định** sang máy in vừa dùng — lần chạy thử với «Microsoft Print to PDF» đã đổi máy in mặc định của máy dev → bài test in qua trình điều khiển chuyển sang tuỳ chọn bật bằng biến môi trường.
- Bộ in Windows của Qt (`QAlphaPaintEngine`) ghi lại lệnh vẽ cả trang rồi phát lại khi `newPage()`/`end()`, còn `QImage` dựng từ bộ đệm PyMuPDF chỉ trỏ vào bộ nhớ → giữ ảnh của trang đang vẽ tới sau khi sang trang.
- `QPageLayout.minimumMargins()` trả cùng một bộ lề cho cả hướng dọc và ngang → dùng lề lớn nhất cho cả 4 cạnh.
- `QPrinter.setPrinterName` mất 0,2–1 giây (lần đầu với «Microsoft Print to PDF» ~1 giây) → hộp thoại lưu đệm lề theo máy in & khổ giấy và chỉ đọc sau khi đã hiện.
### 2026-10-20 — Công cụ văn phòng: Nén PDF, Đóng dấu nước, Đánh số trang, Đặt / Gỡ mật khẩu (A2, A3 một phần, A4 một phần)
Chỉ dùng PyMuPDF 1.28 có sẵn (không Ghostscript, không thêm thư viện). Học ý tưởng từ cit-pdf, **không chép mã** (AGPL).

#### Thêm mới — Engine (`qtpdfpro/core/`, không phụ thuộc PySide6)
- **`pdf_io.py`** — hàm dùng chung: `open_pdf` (đăng nhập mật khẩu; tệp hạn chế quyền sửa chỉ xử lý khi có **mật khẩu chủ**), `resolve_output` (mặc định `<tên><hậu tố>.pdf`, **từ chối ghi đè tệp nguồn** kể cả khác hoa/thường), `check_signature` (tệp có chữ ký số → `SignedDocumentError` trừ khi `allow_signed`), `write_pdf_bytes` (qua tệp tạm), `ToolResult` (`to_dict()` cho `--json`), `format_size` («1,25 MB»).
- **`compress.py`** — `compress_pdf`: `rewrite_images` theo 3 mức **Nhẹ** (> 250 → 200 dpi, JPEG 85) / **Vừa** (> 180 → 150 dpi, JPEG 75) / **Mạnh** (> 120 → 96 dpi, JPEG 60), `subset_fonts()`, `tobytes(garbage=4, deflate, clean, use_objstms=1)`; báo dung lượng trước/sau; **không ghi** khi kết quả không nhỏ hơn; tệp có mật khẩu giữ nguyên mật khẩu. PDF có ảnh 1200×1600 px (~260 dpi): 5,14 MB → 903 KB (Nhẹ) / 463 KB (Vừa) / 32,7 KB (Mạnh).
- **`page_stamp.py`** — **dấu nước chữ** (`watermark_pdf`/`apply_watermark`: tiếng Việt nhiều dòng, cỡ, độ mờ, góc bất kỳ, màu, giữa trang hoặc **lát gạch so le**, khoảng trang, đặt trên/dưới nội dung) và **đánh số trang** (`number_pages`/`apply_page_numbers`: 6 vị trí, mẫu `{n}` / `Trang {n}` / `{n} / {total}`…, bắt đầu từ số bất kỳ, bỏ trang đầu vẫn tính số, lề mm, Times New Roman / Arial; mẫu **«Chuẩn NĐ30»** = giữa lề trên, Times New Roman 13, không hiện số trang 1). Chữ vẽ trên tài liệu tạm bằng phông Windows (`insert_text` + `fontfile`, mọi nhãn dùng chung 1 phông) → `subset_fonts()` → thu gọn `/W` và `ToUnicode` về đúng ký tự đã dùng → `show_pdf_page` lên từng trang (toạ độ trang hiển thị × `derotation_matrix`, góc + `/Rotate`) — **đúng chiều trên trang xoay 90/180/270°**, chữ tìm kiếm / chép được, không lỗi «Ỷ» → «Ý».
- **`pdf_security.py`** — `protect_pdf` (**AES-256**, mật khẩu mở + mật khẩu chủ, quyền in / sao chép / sửa / chú thích; hạn chế quyền bắt buộc có mật khẩu chủ khác mật khẩu mở), `unlock_pdf` (gỡ khi biết mật khẩu; tệp hạn chế quyền cần mật khẩu chủ), `security_info`.
- `page_ops.save_pdf(doc, path, **save_options)` nhận thêm tham số `Document.save` (vd giữ mã hoá); `reader.password`.

#### Thêm mới — Dòng lệnh
- `compress`, `watermark`, `number` (`--preset nd30`), `protect`, `unlock` — đều có `--json`, `--password` (tệp nguồn có mật khẩu), `--force` (tệp có chữ ký số); lỗi → mã thoát 1.

#### Thêm mới — Giao diện
- **`ui/pdf_tools_dialog.py`**: khung `PdfToolDialog` (tệp nguồn = tệp của tab đang đọc hoặc chọn tệp, hỏi mật khẩu; nơi lưu mặc định cạnh tệp gốc; chạy `QThread`; **hỏi trước khi xử lý tệp có chữ ký số**; tệp hạn chế quyền → hỏi mật khẩu chủ rồi chạy lại) và 5 hộp thoại `CompressDialog`, `WatermarkDialog` (mẫu nhanh BẢN SAO / MẬT / DỰ THẢO…, **xem trước** trang), `PageNumberDialog` (nút «Dùng mẫu Chuẩn NĐ30», xem trước đúng số của trang), `ProtectDialog` (nhập lại mật khẩu, hiện mật khẩu, 4 quyền), `UnlockDialog` (tình trạng bảo vệ của tệp).
- `tool_catalog.py`: `compress`, `protect` → dùng được; thêm `watermark`, `page_numbers`, `unlock` (40 công cụ — 29 dùng được). `MainWindow.run_tool` → `action_pdf_tool` (tab có chú thích chưa lưu → hỏi «Lưu rồi tiếp tục / Dùng bản đã lưu»; xong → **hỏi mở tệp kết quả thành tab mới**, kèm mật khẩu). Cột trái của tab: mục «CÔNG CỤ VĂN PHÒNG» và «BẢO MẬT» (tín hiệu `PDFDocumentTab.toolRequested`); menu «Chỉnh sửa PDF» thêm 5 mục.

#### Lỗi gặp phải & cách xử lý
- **MuPDF 1.28: đọc `doc.needs_pass` sau `doc.authenticate()` làm hỏng khoá giải mã** → lần lưu sau ghi luồng nội dung rác («aes padding out of range», trang trắng). `pdf_io` chỉ đọc `needs_pass` một lần trước khi đăng nhập; sau đó dùng `is_encrypted` / `metadata["encryption"]`.
- `ToUnicode` MuPDF sinh cho Arial/Times ánh xạ glyph dấu cách → U+00A0 (chép ra «BẢN\xa0SAO»), và ghi `/W` + `ToUnicode` cho **cả phông** (~25 KB mỗi lần). Tự viết lại 2 bảng theo các ký tự đã dùng: đánh số 10 trang chỉ thêm ~21 KB/tệp (phông Times nhúng tập con), dấu nước ~17 KB, thay vì ~45 KB.
- `insert_htmlbox` trên nhiều trang của cùng tài liệu tạm nhúng **mỗi trang một bản phông** → dùng `insert_text` + `fontfile` (một phông chung) cho nhãn số trang / dấu nước.
- `QDoubleSpinBox` chưa có kiểu trong QSS giao diện Tối → ô lề dùng `QSpinBox` (mm nguyên).

#### Kiểm thử
- `tests/test_pdf_tools.py` (10 bài: nén nhỏ hơn với ảnh lớn, không ghi khi không nhỏ hơn, từ chối tệp ký số / ghi đè nguồn, dấu nước tiếng Việt + trang chọn + trang xoay + lát gạch, số trang mẫu/bắt đầu/bỏ trang đầu/vị trí mm/trang xoay, mẫu NĐ30, đặt/gỡ mật khẩu & quyền, công cụ trên tệp có mật khẩu giữ mã hoá, CLI) và `tests/test_pdf_tools_ui.py` (8 bài: danh mục, nén → mở tab kết quả, xem trước, mẫu NĐ30, hỏi chữ ký số, đặt/gỡ mật khẩu, hỏi mật khẩu chủ trên tab hạn chế quyền). **80/80** `pytest`.
- Chạy thử GUI với `QT_PDF_PRO_DATA` tạm: chụp 5 hộp thoại ở giao diện Sáng/Tối và cột công cụ — chữ tiếng Việt hiển thị đúng.

### 2026-10-20 — Lộ trình v0.5 → v2.0 sau khi khảo sát cit-pdf (chỉ tài liệu)
- Khảo sát [cit-pdf](https://github.com/Cuongyd196/cit-pdf) (bản desktop Electron của BentoPDF, AGPL-3.0): chuyển PDF → Word của ta vượt xa (họ dùng PyMuPDF/pdf2docx mặc định, không có tuỳ chọn); giữ nguyên công nghệ Python + PySide6 + PyMuPDF native (nhanh, nhẹ hơn Electron + WASM). Chỉ học ý tưởng, không chép mã AGPL.
- `docs/DE_XUAT_TINH_NANG.md`: thêm mục **«Lộ trình gần»** — bảng mốc v0.5 / v0.6 / v0.7 / v0.8 / v1.1 / v2.0 và 14 mục có mã: nhóm **A** công cụ văn phòng (A1 In PDF — hiện chưa có chức năng in, A2 Nén, A3 Dấu nước / Đánh số trang / Đầu – chân trang / Bates, A4 Mật khẩu – metadata – làm sạch, A5 Chèn ảnh chữ ký / con dấu), nhóm **B** (B1 áp công cụ ngay trên tab có Hoàn tác, B2 So sánh 2 PDF, B3 OCR → DOCX NĐ30, B4 ký số USB token & xác thực đầy đủ), **vỏ ứng dụng** (V1 một cửa sổ duy nhất, V2 thông báo «Đã lưu», V3 bộ cài + «Mở bằng», V4 kiểm tra cập nhật, V5 tải mô-đun khi cần). Ghi rõ **không làm** nhóm tiện ích scan (người dùng đã có app scan riêng). Giai đoạn 2/4 trỏ tới B3/B4; «Chuyển đổi hàng loạt» đánh dấu đã xong (v0.3.0); «Đặt mật khẩu» dời lên v0.6.
- `CLAUDE.md`: liên kết lộ trình ở đầu tệp; mục 6 xếp việc theo mã mục.
- Không đổi mã nguồn; **62/62** `pytest`.

---

## [0.4.0] — 2026-10-20 (Chỉnh sửa PDF: tô màu, đánh dấu, chú thích & sắp xếp / cắt ghép trang)

### 2026-10-20 — Phát hành bản Release v0.4.0 trên GitHub
- Gói chức năng «Chỉnh sửa PDF» (mục dưới) thành bản **v0.4.0** — bản có tính năng mới nên tăng số phụ theo SemVer; «Xem 2 trang song song» (trước dự kiến v0.4) dời sang **v0.5**.
- `__version__` = `0.4.0`; đóng gói bằng `build.bat` → `QTPdfPro-v0.4.0-win64.zip`; tag `v0.4.0`; GitHub Release: https://github.com/quangthoai1985/QTPdfPro/releases/tag/v0.4.0.
- Đóng gói: PyInstaller 6.22.3, Python 3.14.0, PySide6 6.11.2, PyMuPDF 1.28.2 — thư mục 303 MB / 319 tệp, nén còn 123,6 MB. `QTPdfPro.spec` sinh lại không đổi.
- Chạy thử `dist\QTPdfPro\QTPdfPro.exe` (dữ liệu tạm): tiêu đề «QT PDF Pro v0.4.0»; mở `samples/nd30/cong_van_mau.pdf` → đóng dấu «ĐÃ DUYỆT», tô sáng một dòng bằng chuột, `Ctrl+S` → tệp lưu có chú thích, hình hiển thị dùng phông TrueType nhúng (`/FontFile2`) — `insert_htmlbox`/`Story`/`subset_fonts` chạy được trong bản đóng gói (nhúng tập con dùng hàm của MuPDF, không cần `fontTools`).
- **Sửa trước khi phát hành — thanh công cụ chỉnh sửa ép cửa sổ rộng tràn màn hình**: khi bật chế độ chỉnh sửa trên cửa sổ ~1376 px, hàng nút (16 công cụ + Hoàn tác/Lưu…) và dòng gợi ý dài làm chiều rộng tối thiểu của cửa sổ vượt màn hình. Thêm `FlowLayout` (`ui/annotation_tools.py`) — nút công cụ và nhóm kiểu dáng tự xuống dòng; dòng gợi ý `QSizePolicy.Ignored` (thiếu chỗ thì ẩn, xem ở tooltip); các khung chứa nền trong suốt (`QWidget#editToolbarBox`). Chiều rộng tối thiểu của thanh công cụ còn ~370 px; `test_edit_ui` kiểm tra thêm (< 500 px, cửa sổ ≤ 1400 px).
- **62/62** `pytest`.

### 2026-10-20 — Chức năng «Chỉnh sửa PDF»: tô màu, đánh dấu, chú thích & sắp xếp / cắt ghép trang

#### Thêm mới — Engine (`qtpdfpro/core/`, không phụ thuộc PySide6)
- **`page_ops.py`** — tổ chức trang: mô hình `PageRef` (trang nguồn + góc xoay thêm; `page_index=None` = trang trắng), `assemble_pdf` (gom các trang liên tiếp cùng nguồn vào 1 lệnh `insert_pdf`, giữ chú thích / liên kết / trường biểu mẫu, **giữ mục lục** của trang còn lại — trỏ tới lần xuất hiện đầu tiên, sửa cấp mục lục; khi ghép nhiều tệp thêm 1 mục cấp 1 cho mỗi tệp), `merge_pdfs` (nhận `a.pdf:1-3`, chịu ổ đĩa `C:\`), `split_pdf` (mỗi N trang / theo khoảng / cắt sau các trang), `extract_pages`, `organize_pdf` theo chuỗi thứ tự (`'3,1-2r90,blank,end,le,chan'`), `save_pdf` ghi qua tệp tạm rồi đổi tên; từ chối ghi đè tệp nguồn đang mở.
- **`annotations.py`** — chú thích: tô sáng / gạch chân / gạch ngang / gạch sóng (chọn chữ theo **thứ tự đọc** từ điểm đầu tới điểm cuối như bôi đen trong Word, hoặc theo vùng), vẽ tay, bút dạ quang (Multiply, trong suốt), khung / elip / đường / mũi tên, ghi chú dán, **hộp chữ** và **dấu đóng** (9 mẫu: ĐÃ DUYỆT, BẢN SAO, MẬT, KHẨN, HỎA TỐC, ĐÃ XEM, ĐÃ KÝ, KHÔNG DUYỆT, BẢN NHÁP — kèm dòng ngày tuỳ chọn); liệt kê (`list_annotations`, kèm chữ dưới vùng tô sáng), chọn theo điểm (nét vẽ/đường xét khoảng cách tới nét), dời chú thích (`translate_annotation`), xoá mềm, làm phẳng (`bake`), `mark_text` (đánh dấu mọi chỗ có cụm từ), `apply_operations` (danh sách thao tác JSON, toạ độ trang đang hiển thị).
- **`edit_session.py`** — `EditSession`: thêm / xoá / di chuyển / sửa nội dung kèm **Hoàn tác – Làm lại** (tối đa 200 bước), trạng thái «chưa lưu» theo mốc lưu.
- **`reader.py`**: `edit_session()`, `has_unsaved_changes`, `save()` (vào chính tệp: **ghi bổ sung incremental**, giữ bản ký số trước đó; tệp không ghi bổ sung được thì ghi đè an toàn qua tệp tạm rồi mở lại; tệp khác: ghi toàn bộ rồi tab chuyển sang tệp mới), `export_flattened()`, `invalidate_pages()`, `page_view_matrix()` / `view_to_page()` (toạ độ trang chưa xoay ↔ điểm ảnh, tính cả `/Rotate` lẫn xoay xem).

#### Thêm mới — Giao diện
- **Chế độ chỉnh sửa trên khung đọc** (`ui/annotation_tools.py`): bật bằng `Ctrl+E`, chế độ «Chỉnh sửa» trên thanh trên cùng, thẻ «CHỈNH SỬA PDF» ở cột trái hoặc công cụ trong danh mục. Thanh công cụ 2 tầng: 16 công cụ (Cuộn, Chọn, Tô sáng, Gạch chân, Gạch ngang, Gạch sóng, Bút, Bút dạ quang, Khung, Elip, Đường, Mũi tên, Hộp chữ, Ghi chú, Dấu, Tẩy — phím tắt V/H/U/K/G/P/M/R/O/L/A/T/N/D/X khi con trỏ ở khung đọc) + Hoàn tác/Làm lại + «🧩 Trang» + «💾 Lưu»; tầng 2 đổi theo công cụ: 9 màu nhanh + màu tuỳ chọn (mỗi công cụ nhớ màu riêng), độ dày nét, độ đậm, phông Arial/Times/Courier + cỡ + đậm, «Tô nền», mẫu dấu + «Kèm ngày», dòng gợi ý cách dùng. Xem trước khi kéo (vùng chọn chữ, nét đang vẽ, hình, mũi tên); Shift bắt hình vuông/tròn/góc 45°; Alt chọn chữ theo vùng; trang ảnh quét tô sáng theo vùng; công cụ Chọn kéo để di chuyển, Delete để xoá, nhấp đúp để sửa nội dung; tự cuộn khi kéo sát mép.
- **Ngăn «Chú thích»** (tab thứ 5 bên phải + nút trên thanh dọc): danh sách theo trang (màu, loại, nội dung/chữ được tô, tác giả, thời gian), nhấp để đi tới & chọn, sửa nội dung, xoá.
- **«Sắp xếp & cắt ghép trang»** (`ui/organizer_dialog.py`, `Ctrl+Shift+O`; «Ghép tệp PDF» `Ctrl+Shift+M`, «Tách tệp PDF», «Trích trang»): lưới ảnh trang kéo thả (vẽ bằng delegate: số thứ tự, tệp nguồn có chấm màu, góc xoay, «Phần k», điểm cắt ✂), chọn nhiều, xoay, nhân bản, xoá, chèn trang trắng, đảo thứ tự, di chuyển (Ctrl+←/→, «Di chuyển tới vị trí…»), thêm tệp PDF (có hỏi mật khẩu), đặt điểm cắt → «Xuất các phần…», «Chia tệp…» (mỗi N trang / khoảng trang / điểm cắt / mỗi trang một tệp), trích trang chọn, hoàn tác/làm lại, menu chuột phải, thanh cỡ ảnh. Làm việc trên tài liệu đang mở (gồm cả chú thích chưa lưu); lưu đè lên tệp đang mở thì tab được đóng, ghi tệp, mở lại đúng trang.
- `MainWindow`: menu «Chỉnh sửa PDF», `Ctrl+S` Lưu / `Ctrl+Shift+S` Lưu thành (cảnh báo văn bản có chữ ký số) / Xuất bản làm phẳng, `Ctrl+Z` / `Ctrl+Y`; dấu **●** trên tab có thay đổi chưa lưu; hỏi «Lưu / Không lưu / Huỷ» khi đóng tab hoặc thoát ứng dụng. Danh mục: 8 công cụ nhóm «Chỉnh sửa» chuyển sang dùng được (thêm «Tô sáng & đánh dấu chữ», «Vẽ & hình khối»); «Chỉnh sửa PDF» vào «Công cụ đề xuất».
- Cài đặt mới `annot_author` (tên người chú thích; trống = tên đăng nhập Windows).
- CLI: `merge`, `split`, `organize`, `extract`, `annotate` (`--highlight/--underline/--strikeout` cụm từ, `--stamp … --stamp-date`, `--ops` JSON, `--flatten`, `--author`), `annots`.

#### Đã sửa
- Tô sáng kết quả tìm kiếm và khung «Soi bố cục» lệch chỗ trên trang có `/Rotate` hoặc đang xoay xem — nay đổi toạ độ qua `page_transform` (cùng phép biến đổi với chú thích).

#### Rào cản kỹ thuật đã gặp (ghi vào CLAUDE.md mục 5)
- Hộp chữ (FreeText) do MuPDF tự vẽ dùng Helvetica dựng sẵn → «Ỷ» thành «Ý»; chế độ rich-text thì thụt lề ~40 pt, lẫn phông, bỏ qua màu viền. → Tự dựng hình hiển thị bằng `insert_htmlbox` + phông Windows (nhúng tập con) trên trang tạm, chép nội dung + tài nguyên thành Form XObject (`_graft_form_xobject`) làm `/AP /N`; xoay bằng `/Matrix` theo `/Rotate`.
- Gọi `set_info` / `set_rect` sau khi gắn hình hiển thị riêng làm MuPDF coi chú thích «cần vẽ lại» và tự sinh lại bằng Helvetica → ghi `/Rect`, `/T`, `/M`, `/Contents`, `/CA` trực tiếp qua `xref_set_key`. Dấu đóng đặt `/Name /QTDauDong` để MuPDF không vẽ lại thành «APPROVED».
- Bật journal của MuPDF (undo/redo gốc) thì PyMuPDF 1.28 chặn `show_pdf_page`/`new_page`… (`ENSURE_OPERATION` → «Can't undo/redo during an operation») → tự viết lịch sử hoàn tác (xoá mềm bằng cờ Hidden, dịch ngược, khôi phục khoá).
- `set_rect` không dùng được cho Ink/Line và làm khung chữ nhật phình 1 pt mỗi lần `update()` → di chuyển bằng cách dịch mọi khoá hình học (`Rect`, `QuadPoints`, `InkList`, `L`, `Vertices`, `CL`) trong không gian PDF.
- `QImage(pix.samples, …)`: `pix.samples` tạo bytes mới mỗi lần gọi, bị giải phóng trước khi `.copy()` → ảnh rác; phải giữ biến tạm. Vẽ viền ảnh bằng `drawRect` khi chổi tô còn màu nền thẻ sẽ phủ kín ảnh → đặt `NoBrush`.
- Giữ `Page` còn sống khi dùng `Annot` (duyệt `doc[0].annots()` trên trang tạm rồi đọc `annot.rect` có thể gây segfault).

#### Kiểm thử
- **62/62** `pytest` (thêm `test_page_ops.py` 8 bài, `test_annotations.py` 8 bài, `test_edit_ui.py` 5 bài — thao tác chuột thật qua `PDFScrollViewer`: tô sáng, vẽ, đóng dấu, kéo di chuyển, hộp chữ, ghi chú, tẩy, hoàn tác, lưu; hộp thoại sắp xếp: xoay/nhân bản/xoá/trang trắng/di chuyển/kéo thả (`moveRow`)/ghép tệp/điểm cắt/lưu/tách/ghi đè tệp đang mở). `test_ui.py`: kiểm tra «Coming Soon» chuyển sang công cụ OCR.
- Kiểm chứng NĐ30 (MS Word) 3 văn bản mẫu sau khi sửa `core/`: cả 3 «Trùng khớp PDF gốc» (công văn 26/26 dòng, lệch ≤ 0,48 pt; quyết định 51/51, ≤ 0,72 pt; kế hoạch 78/78, ≤ 0,84 pt).
- Chạy thử GUI với `QT_PDF_PRO_DATA` tạm (Sáng/Tối): thanh chỉnh sửa, ngăn Chú thích, hộp thoại sắp xếp hiển thị đúng tiếng Việt; **kéo thả thật bằng chuột** trong lưới trang đổi đúng thứ tự (nhấp/rê nhẹ không đổi), Ctrl+Z hoàn tác. Dấu đóng/hộp chữ đứng thẳng và đúng tâm trên trang xoay 0/90/180/270°.

---

## [0.3.1] — 2026-10-20 (Icon ứng dụng mới)

### 2026-10-20 — Phát hành bản Release v0.3.1 trên GitHub
- Bản vá sau v0.3.0: chỉ thêm icon ứng dụng (cửa sổ, thanh tác vụ, tệp `QTPdfPro.exe`); engine chuyển đổi không đổi.
- `__version__` = `0.3.1`; đóng gói bằng `build.bat` → `QTPdfPro-v0.3.1-win64.zip`; tag `v0.3.1`; GitHub Release: https://github.com/quangthoai1985/QTPdfPro/releases/tag/v0.3.1.

### 2026-10-20 — Icon ứng dụng mới

#### Thêm mới
- **Icon QT PDF Pro**: nền vuông bo góc xanh dương (màu nhấn của app), trang tài liệu gấp góc có nhãn đỏ «PDF» và huy hiệu xanh lá mũi tên chuyển đổi. Nguồn SVG: `qtpdfpro/ui/assets/app_icon.svg` (cỡ lớn) và `app_icon_small.svg` (bản giản lược cho 16–32 px để không nhoè); `tools/make_app_icon.py` dựng bằng Qt ra `app_icon.ico` 10 cỡ (16, 20, 24, 32, 40, 48, 64, 96, 128, 256 px, ảnh PNG trong .ico) và `app_icon_256.png` (dùng trong README).
- `qtpdfpro/ui/app.py`: `app_icon()` + `app.setWindowIcon(...)` → icon ở thanh tiêu đề mọi cửa sổ/hộp thoại và thanh tác vụ. Khi chạy bằng `python -m qtpdfpro`, đặt `SetCurrentProcessExplicitAppUserModelID("quangthoai1985.QTPdfPro")` để thanh tác vụ không gộp vào nhóm «Python» (hiện icon của app); bản .exe không đặt (Windows lấy icon nhúng, và để không tách khỏi lối tắt đã ghim).
- `build.bat`: `--icon qtpdfpro\ui\assets\app_icon.ico` (nhúng icon vào `QTPdfPro.exe`) và `--add-data` chép `app_icon.ico` vào `_internal\qtpdfpro\ui\assets\` cho icon cửa sổ; `QTPdfPro.spec` sinh lại tương ứng.

#### Đã sửa
- Ứng dụng không có icon: thanh tiêu đề và thanh tác vụ hiện biểu tượng cửa sổ mặc định của Windows (chưa từng gọi `setWindowIcon`, `build.bat` chưa có `--icon`).

#### Kiểm thử
- **41/41** `pytest` (thêm `test_app_icon_has_all_sizes`: tệp .ico tồn tại, `QIcon` đọc đủ các cỡ 16/24/32/48/256).
- Chạy `python -m qtpdfpro` và `dist\QTPdfPro\QTPdfPro.exe` (dữ liệu tạm): icon mới hiện ở thanh tiêu đề và thanh tác vụ; icon nhúng trong .exe đọc lại được.

---

## [0.3.0] — 2026-10-20 (Engine chuẩn thể thức NĐ30, Chuyển đổi hàng loạt, Trang chủ kiểu PdfCraft & Phát hành Release)

### 2026-10-20 — Phát hành bản Release v0.3.0 trên GitHub
- Gộp các thay đổi «Chuyển đổi hàng loạt» và «Sửa theme» (trước ghi ở [Chưa phát hành]) vào bản **v0.3.0** (bản v0.3.0 chưa từng phát hành; «Xem 2 trang» chưa xong nên chưa lên v0.4.0).
- Đóng gói bằng `build.bat` (PyInstaller, `--onedir --windowed`) → `QTPdfPro-v0.3.0-win64.zip`; tag `v0.3.0`; GitHub Release: https://github.com/quangthoai1985/QTPdfPro/releases/tag/v0.3.0.
- README: thêm mục «Chuyển đổi hàng loạt», «Tải bản chạy ngay», lệnh `cli batch`.
- Kiểm thử: **40/40** `pytest`; chạy thử `dist\QTPdfPro\QTPdfPro.exe` (PyInstaller 6.22.3, Python 3.14, PySide6 6.11.2) với `QT_PDF_PRO_DATA` tạm — mở `samples/nd30/cong_van_mau.pdf`, tiếng Việt hiển thị đúng, tiêu đề «QT PDF Pro v0.3.0», ghi được `theme/check_ffffff.svg` (bản đóng gói có sẵn plugin `qsvg`/`qsvgicon`).
- Tệp phát hành: thư mục 304 MB / 318 tệp, nén còn 128,7 MB. `build.bat` sinh lại `QTPdfPro.spec` (chỉ khác CRLF) → khôi phục bằng `git checkout -- QTPdfPro.spec`, không commit.

### 2026-10-20 — Sửa theme: nút chọn (radio) và ô đánh dấu (checkbox) hiện rõ trạng thái

#### Đã sửa
- **`QRadioButton` đang chọn không hiện chấm** ở cả giao diện Sáng lẫn Tối (kiểu `windows11` của Qt 6 + QSS của ứng dụng không vẽ trạng thái đã chọn — bảng màu `Accent` vẫn đúng, lỗi nằm ở phần vẽ). Thấy rõ nhất ở nhóm «Phạm vi trang» của hộp thoại chuyển 1 tệp: mục «Tất cả các trang» đang chọn mà không có vòng/chấm nào.
- `qtpdfpro/ui/theme.py` (`_SHELL_TEMPLATE`, theo bảng màu Sáng/Tối) tự vẽ toàn bộ `QRadioButton::indicator` và `QCheckBox::indicator`:
  - Chưa chọn: vòng tròn / ô vuông bo góc viền `faint`, nền `indicator_bg`; di chuột: viền màu nhấn + nền `accent_soft`.
  - Radio đang chọn: hình tròn màu nhấn (`accent`) có chấm trắng giữa (gradient tròn), chấm to hơn khi di chuột — giống Windows 11.
  - Checkbox đang chọn: ô tô màu nhấn + dấu ✔ trắng (trước đây chỉ có dấu ✔, không có khung ô).
  - Trạng thái vô hiệu (`:disabled`, cả đã chọn) chuyển sang màu xám; chữ của radio/checkbox vô hiệu dùng màu `faint`.
- Dấu ✔ là tệp SVG nhỏ do `theme._check_icon()` ghi vào `<thư mục dữ liệu>/theme/check_ffffff.svg` (QSS không nhận ảnh nhúng; cách này không phải sửa `build.bat`/PyInstaller). Không ghi được tệp thì dùng `image: none` — ô đang chọn vẫn tô màu nhấn nên vẫn phân biệt được.

#### Kiểm thử
- **40/40** bài test `pytest` vượt qua (thêm `test_theme_styles_radio_and_checkbox_indicators`: QSS cả 2 theme có kiểu indicator, không còn khoá màu `@…` chưa thay, tệp SVG dấu ✔ được ghi đúng thư mục dữ liệu tạm).
- Đã chụp hộp thoại «Chuyển PDF sang Word» thật ở giao diện Tối và Sáng (kiểu `windows11`): radio «Tất cả các trang» hiện chấm, các checkbox có khung + dấu ✔; trạng thái vô hiệu hiển thị xám.

### 2026-10-20 — Chuyển đổi hàng loạt PDF sang Word

#### Thêm mới
- **Engine chuyển đổi hàng loạt** `qtpdfpro/core/batch.py` (không phụ thuộc PySide6):
  - `convert_batch(pdf_paths, out_dir, options, progress_cb, should_cancel)` chuyển lần lượt từng tệp bằng `convert_pdf_to_docx`; mặc định `default_batch_options()` = chế độ `auto` (văn bản hành chính tự dùng engine `nd30`, chính sách `faithful`), **không** kiểm chứng bằng MS Word (bật `verify_layout` nếu cần — chậm ~7 giây/tệp).
  - Kết quả `BatchReport` gồm danh sách `BatchItemResult` từng tệp: trạng thái (Hoàn tất / Thất bại / Đã huỷ), chế độ thực thi, số trang, điểm chuẩn xác (fidelity), điểm thể thức NĐ30 (nếu là văn bản hành chính), kết luận kiểm chứng Word, lỗi, ghi chú; kèm số tệp đạt/lỗi và điểm trung bình.
  - Một tệp lỗi (hỏng, có mật khẩu, không tìm thấy, DOCX đang mở trong Word…) chỉ đánh dấu tệp đó thất bại, không dừng cả lượt; `should_cancel` dừng trước tệp kế tiếp.
  - `collect_pdf_paths` gom tệp từ đường dẫn tệp/thư mục (bỏ trùng không phân biệt hoa/thường, tuỳ chọn duyệt thư mục con); `plan_output_paths` đặt tên DOCX không ghi đè lẫn nhau khi hai PDF trùng tên (`_2`, `_3`…); `write_batch_report` lưu báo cáo `.csv` (UTF-8 có BOM, mở đúng tiếng Việt trong Excel) hoặc `.json`.
- **Lệnh CLI** `python -m qtpdfpro.cli batch <thư mục | a.pdf b.pdf …> [-o <thư mục ra>] [--mode auto] [--nd30-policy faithful] [--verify-layout] [-r] [--report bao_cao.csv] [--json]`: in từng tệp khi xong và dòng tổng kết; mã thoát 1 nếu có tệp thất bại hoặc không tìm thấy PDF.
- **Hộp thoại «Chuyển đổi hàng loạt»** `qtpdfpro/ui/batch_dialog.py` (`BatchConvertDialog`): kéo thả nhiều PDF hoặc cả thư mục, nút thêm tệp/thư mục, bỏ tệp chọn; lưu vào thư mục chọn (ghi nhớ trong `settings.batch_output_dir`) hoặc cạnh từng tệp gốc; hỏi trước khi ghi đè DOCX đã có; chạy nền bằng `QThread` với thanh tiến trình và bảng điểm từng tệp (trạng thái, chế độ, số trang, chuẩn xác, thể thức NĐ30, kiểm chứng Word, tệp Word/lỗi — tô màu theo điểm); nút «Dừng» (sau tệp hiện tại), «📂 Mở thư mục kết quả», «Lưu báo cáo (.csv)…»; nhấp đúp một dòng để mở tệp Word.
- Công cụ `batch_convert` chuyển từ «Coming Soon» sang **dùng được** trên Trang chủ / bảng lệnh Ctrl+K; thêm mục menu «Tệp → Chuyển đổi hàng loạt PDF sang Word…» (**Ctrl+Shift+B**).

#### Thay đổi
- `convert_pdf_to_docx` báo lỗi tiếng Việt «Không mở được tệp PDF (tệp hỏng hoặc không đúng định dạng PDF)» thay cho thông báo tiếng Anh của PyMuPDF.
- Danh sách chế độ engine / chính sách NĐ30 tách thành `MODE_CHOICES`, `POLICY_CHOICES` trong `convert_dialog.py`, dùng chung cho hộp thoại chuyển 1 tệp và hàng loạt.

#### Kiểm thử
- **39/39** bài test `pytest` vượt qua (thêm `tests/test_batch.py` 10 bài: gom tệp/đặt tên, chuyển 3 văn bản mẫu `samples/nd30` + `sample_vietnamese_pdf` + tệp hỏng, huỷ giữa chừng, báo cáo CSV/JSON, CLI `--json` & mã thoát, hộp thoại kéo thả → chuyển → bảng điểm, `MainWindow.run_tool("batch_convert")`).
- `cli batch samples/nd30 --mode nd30 --verify-layout`: cả 3 văn bản mẫu «Trùng khớp PDF gốc» (chuẩn xác 99,9–100%, thể thức NĐ30 96,2–100%).
- Đã chụp hộp thoại thật ở giao diện Sáng và Tối (tiếng Việt hiển thị đúng).

#### Ghi chú kỹ thuật
- Sự kiện tiến trình mang **bản sao** `BatchItemResult` tại thời điểm phát — trước đó tham chiếu chung khiến nơi nhận (luồng giao diện xử lý tín hiệu muộn) thấy trạng thái đã bị luồng nền ghi đè.
- Chạy tuần tự trong một luồng: bộ vá `pdf2docx` dùng biến toàn cục theo trang nên không an toàn khi song song trong cùng tiến trình.
- Kiểu `windows11` của Qt + QSS hiện tại **không vẽ chấm của `QRadioButton` đang chọn** (lỗi có sẵn, thấy ở «Phạm vi trang» của hộp thoại chuyển 1 tệp) → hộp thoại hàng loạt dùng `QComboBox` cho nơi lưu.

### 2026-10-20 — Engine chuẩn thể thức NĐ30 giữ đúng bố cục PDF & Trang chủ kiểu PdfCraft

#### Thêm mới
- **Chế độ chuyển đổi `nd30` — tái dựng văn bản hành chính đúng thể thức Nghị định 30/2020/NĐ-CP** (`qtpdfpro/core/admin_layout.py`, `nd30_standard.py`, `nd30_engine.py`):
  - **Đo trên PDF rồi ước lượng về giá trị gốc người soạn đã đặt**: lề 4 phía (vd 29,98 mm → 30 mm), cỡ chữ, khoảng cách dòng (bội số chuẩn của Word 1,0/1,15/1,5… hoặc «Exactly 18 pt»), khoảng cách đoạn, thụt đầu dòng (1 cm / 1,27 cm). Lề dưới được ước lượng theo khoảng [cận dưới, cận trên] từ các trang đầy.
  - **Phần đầu văn bản** (Tên cơ quan | Quốc hiệu – Tiêu ngữ; Số, ký hiệu | Địa danh, ngày tháng) và **khối ký** (Nơi nhận | Quyền hạn, chức vụ, họ tên) dựng bằng **bảng 2 cột không viền**; từng dòng được căn tâm đúng toạ độ PDF bằng thụt lề đoạn trong ô.
  - **Đường kẻ giữ nguyên PDF**: dựng bằng viền dưới của đoạn văn với đúng toạ độ x và độ dài như PDF (chỉnh sửa được trong Word, không dùng ảnh). Nhận diện cả đường kẻ dạng hình chữ nhật mảnh `re` mà Microsoft Word xuất ra.
  - Số trang là trường `PAGE` ở đầu trang, không hiển thị trang 1; bảng dữ liệu có viền (gộp ô, chiều cao hàng, lề ô đo từ PDF); con dấu / chữ ký số giữ ảnh PNG trong suốt neo theo đoạn văn.
  - **Hai chính sách**: `faithful` (mặc định — giữ đúng bố cục PDF, chỉ làm tròn về giá trị chuẩn khi sai số đo nhỏ) và `nd30` (ép chuẩn hoá lề/cỡ chữ/giãn dòng/cách đoạn ≥ 6 pt theo NĐ30, có thể đổi dàn trang).
  - Chế độ `auto` tự chọn `nd30` khi trang đầu có khối Quốc hiệu – Tiêu ngữ 2 cột.
- **Đối chiếu thể thức NĐ30** (`check_nd30_compliance`): 26 hạng mục (khổ giấy, 4 lề, phông, cỡ chữ, căn lề, giãn dòng, cách đoạn, thụt đầu dòng, Quốc hiệu, Tiêu ngữ & gạch nối có cách chữ, đường kẻ dưới Tiêu ngữ/tên cơ quan, số ký hiệu, ngày tháng có số 0, tên loại, trích yếu, Nơi nhận, «Lưu: VT», chức vụ, họ tên, đánh số trang) với kết quả Đạt / Cần xem lại / Chưa đạt và điểm %.
- **Kiểm chứng bố cục bằng Microsoft Word** (`qtpdfpro/core/layout_verify.py`): xuất DOCX trở lại PDF bằng chính Word rồi so từng dòng với PDF gốc (số trang, dòng khớp, dòng bị đẩy trang, độ lệch dọc/ngang theo pt).
- **CLI**: lệnh mới `nd30 <pdf>` (báo cáo đối chiếu + thông số Word ước lượng), cờ `convert --mode nd30 --nd30-policy faithful|nd30 --verify-layout`, `verify --render`.
- **Trang chủ thiết kế lại theo [storytold/pdfcraft](https://github.com/storytold/pdfcraft)** (`qtpdfpro/ui/home_page.py`, `tool_catalog.py`, `command_palette.py`, `nd30_dialog.py`):
  - Header 2 tầng: dải tiêu đề (⌂ Trang chủ, tab tài liệu, «＋ Mở», GitHub, Trợ giúp, Sáng/Tối) và thanh chế độ («☰ Menu», Tất cả công cụ · Đọc · Chuyển đổi · Chỉnh sửa · Ký số & Bảo mật, ô tìm công cụ, «Xuất Word»).
  - Cột trái «Tất cả công cụ» (35 công cụ chia nhóm — 14 dùng được, 21 «Coming Soon», tìm không dấu, lọc theo chế độ); lời chào; thẻ nổi bật văn bản hành chính NĐ30; lưới «Công cụ đề xuất» + thẻ «Mở tệp» (kéo thả); «Gần đây» kèm số trang & dung lượng; ghi chú quyền riêng tư.
  - Công cụ chưa phát triển hiển thị nhãn **«Coming Soon»** kèm mốc dự kiến (Sắp xếp/Ghép/Tách trang, OCR, Chuyển hàng loạt, PDF sang Excel/ảnh/PowerPoint, Ký số, Đặt mật khẩu…); bấm vào chỉ hiện thông báo nhỏ.
  - Bảng lệnh **Ctrl+K** tìm mọi công cụ/lệnh và tìm chữ trong tài liệu đang mở; hộp thoại **Kiểm tra thể thức NĐ30** (Ctrl+Shift+N) và **Kiểm chứng DOCX với PDF**; chế độ đọc tập trung (F11).
  - Khung tài liệu: thêm thẻ «Xuất Word chuẩn NĐ30», «Kiểm tra thể thức NĐ30», lọc thẻ theo chế độ; thanh thông báo nhận diện văn bản hành chính.
- **Dữ liệu mẫu** `samples/nd30/` (Quyết định, Kế hoạch có bảng & con dấu, Công văn — nội dung hư cấu, tạo theo chuẩn NĐ30 rồi xuất PDF bằng Microsoft Word).

#### Sửa lỗi
- Nút «Xuất Word — Giữ vị trí 1:1» không chọn sẵn chế độ `exact` trong hộp thoại (ghi vào thuộc tính `last_convert_mode` không ai đọc) → hộp thoại nhận `initial_mode`.
- Chế độ `word_com` luôn thất bại âm thầm rồi lùi về `hybrid`: script PowerShell đặt `param(...)` sau câu lệnh khác (PowerShell bắt buộc `param` đứng đầu).
- Ký tự `&` trong tiêu đề nhóm/hộp chọn của hộp thoại chuyển đổi và nút «Mở tệp PDF để đọc & soi bố cục» bị Qt biến thành phím tắt (mất chữ).

#### Kiểm thử
- **29/29** bài test `pytest` vượt qua (thêm `tests/test_nd30.py` 11 bài và 2 bài giao diện Trang chủ / hộp thoại).
- Kiểm chứng bằng Microsoft Word trên 3 văn bản mẫu (dựng DOCX → Word xuất PDF → so từng dòng): **Quyết định 51/51 dòng, Công văn 26/26 dòng, Kế hoạch 78/78 dòng khớp; đúng số trang; lệch dọc tối đa 0,84 pt, lệch ngang tối đa 0,42 pt** (≈ 0,3 mm).

#### Ghi chú kỹ thuật (đã gặp & xử lý)
- Mẫu DOCX mặc định của `python-docx` dùng `compatibilityMode=14` (Word 2010) → ngắt dòng / căn đều khác văn bản Word hiện đại; engine NĐ30 đặt `15`.
- Word đặt baseline tại **0,8 × chiều cao dòng** khi giãn dòng «Exactly», còn với «Multiple» thì phần giãn thêm nằm **dưới** dòng chữ; Word bỏ khoảng cách trước đoạn ở đầu trang.
- Bội số giãn dòng chỉ được làm tròn khi sai lệch ≤ 0,04 pt/dòng (đo trên toàn văn bản), tránh cộng dồn lệch làm tràn trang.

---

## [0.2.0] — 2026-10-19 (Hoàn thiện Chuyển đổi Văn bản Hành chính Việt Nam 100% & Giao diện PdfCraft Sáng/Tối & Phát hành Release)

### Thêm mới
- **Đóng gói bản phát hành Windows độc lập & Xuất bản GitHub Release**:
  - Biên dịch hoàn chỉnh thành tệp thực thi độc lập `QTPdfPro.exe` bằng PyInstaller ([`build.bat`](file:///c:/Users/quang/OneDrive/Desktop/App/QTPdfPro/build.bat), [`QTPdfPro.spec`](file:///c:/Users/quang/OneDrive/Desktop/App/QTPdfPro/QTPdfPro.spec)).
  - Đóng gói tệp nén `QTPdfPro-v0.2.0-win64.zip` (125.6 MB) chứa đầy đủ runtime, DLLs và tài liệu đi kèm (người dùng giải nén là chạy được ngay, không cần cài đặt Python).
  - Xuất bản bản phát hành chính thức đầu tiên lên GitHub Releases: [Release v0.2.0](https://github.com/quangthoai1985/QTPdfPro/releases/tag/v0.2.0) kèm tệp đính kèm `QTPdfPro-v0.2.0-win64.zip`.
- **Bảo toàn 100% thành phần văn bản hành chính Việt Nam có chữ ký số & đóng dấu (`qtpdfpro/core/converter.py`, `qtpdfpro/core/openxml_fixer.py`)**:
  - **Ghép tự động số hiệu & ngày tháng đóng dấu đè (`_splice_overlapping_stamped_text`)**: Trong các văn bản hành chính ký số (VGCA), số văn bản (`"3865"`) và ngày ban hành (`"14"`) được đóng dấu đè lên khoảng trắng của dòng mẫu (`"Số:           /QĐ-UBND"`, `"An Giang, ngày      tháng 8 năm 2026"`). Can thiệp trực tiếp vào `RawPageFitz._preprocess_text` để chèn các ký tự đóng dấu vào đúng khe khoảng trắng của dòng gốc trước khi `pdf2docx` chạy bước lọc chồng lấp.
  - **Trích xuất Chữ ký số, Con dấu đỏ UBND & Chữ ký nháy từ PDF Signature Widgets (`_extract_widget_overlays`)**: Duyệt cây đối tượng `/AP /N -> /FRM -> /n2` của mọi `page.widgets()`, giải mã ảnh gốc kết hợp kênh mặt nạ Alpha (`/SMask`) thành ảnh PNG RGBA trong suốt 100%, tính toạ độ trang chính xác từ ma trận biến đổi `cm`, và neo nổi phía trên văn bản Word (`<wp:anchor behindDoc="0" relativeFrom="page">`).
  - **Tái tạo đường kẻ chân Quốc hiệu / Tiêu ngữ & Tiêu đề (`_extract_standalone_horizontal_rules`)**: Tự động phát hiện các đường kẻ vector ngang độc lập dưới *"TỈNH AN GIANG"*, *"Độc lập - Tự do - Hạnh phúc"* và tiêu đề Quyết định; loại bỏ chúng khỏi luồng `shapes` của `pdf2docx` (tránh tạo đường viền bảng kéo dài hết trang) và neo đúng kích thước, đúng toạ độ trang trong Word.
  - **Bố cục chuẩn 2 cột cho Quốc hiệu – Tiêu ngữ và Khối Nơi nhận – Chữ ký (`_patched_parse_section`, `_patched_parse_line_break`)**: Tách khối tiêu đề căn giữa (*"QUYẾT ĐỊNH"*) khỏi khối 2 cột Quốc hiệu – Tiêu ngữ; giữ nguyên khối *"Nơi nhận"* và *"TM. ỦY BAN NHÂN DÂN / KT. CHỦ TỊCH"* trong cùng 1 section 2 cột chuẩn xác; bảo toàn ngắt dòng ở các khối căn giữa và danh sách gạch đầu dòng (`- Như Điều 4;`) mà không làm đứt dòng các đoạn văn căn đều (`JUSTIFY`).
  - **Kiểm định thực tế bằng Microsoft Word (`WINWORD.EXE`) trên Quyết định 3865/QĐ-UBND của UBND tỉnh An Giang**: Đạt **100.0/100 điểm chuẩn xác** (`1075/1075` từ, `3734/3734` ký tự, `7/7` lớp đồ hoạ con dấu/chữ ký/đường kẻ, giữ nguyên đúng **3 trang** như PDF gốc). Lưu tệp mẫu tại `samples/Quyet_dinh_3865_UBND_An_Giang.docx`.
- **Thiết kế lại Giao diện theo phong cách [storytold/pdfcraft](https://github.com/storytold/pdfcraft) & Chuyển đổi Sáng/Tối 1 chạm (`qtpdfpro/ui/main_window.py`, `qtpdfpro/ui/theme.py`, `qtpdfpro/ui/pdf_canvas.py`)**:
  - **Nút chuyển nhanh Giao diện Sáng / Tối (`☀️ Giao diện Sáng` / `🌙 Giao diện Tối`)** đặt nổi bật ngay góc phải thanh Header (`Ctrl+Shift+T`), đồng bộ tức thì toàn bộ cửa sổ, các bảng công cụ và cả màu nền vùng vẽ PDF (`#E2E8F0` ở chế độ Sáng / `#111318` ở chế độ Tối).
  - **Bố cục bàn làm việc 3 cột kiểu PdfCraft (`PDFDocumentTab`)**:
    1. **Cột trái (`Tất cả công cụ` — `F3`)**: Có ô lọc nhanh công cụ (`🔍 Tìm nhanh công cụ...`) và các thẻ thao tác 1 chạm chia theo nhóm (*Chuyển đổi sang Word*, *Soi bố cục & Văn bản*, *Thao tác trang & Tài liệu*).
    2. **Cột giữa (Khung đọc PDF + Thanh thông báo thông minh)**: Tự động phát hiện và hiển thị thanh thông báo số lượng chữ ký số / con dấu hành chính hoặc bảng biểu trong tài liệu kèm nút **⚡ Xuất Word chuẩn 1:1 ngay**.
    3. **Cột phải (Ngăn 4 tab `Trang`, `Mục lục`, `Tìm kiếm`, `Soi bố cục` + Thanh điều khiển dọc `Right Rail`)**: Thanh icon dọc bên phải cùng cho phép bật/tắt nhanh từng ngăn và điều khiển Trang (`▲`, `1/3`, `▼`), Thu phóng (`＋`, `100%`, `－`, `↔`, `↻`) chuẩn phong cách PdfCraft.
  - **Nhận diện khung Chữ ký số / Con dấu (`signature`) trong Layout Inspector (`F8`)**: Vẽ khung viền đỏ hồng (`#E11D48`) kèm nhãn trực tiếp lên các vùng chữ ký số và con dấu trên trang PDF.

### Kiểm thử
- Mở rộng bộ kiểm thử tự động `pytest` lên **16/16 bài test vượt qua 100%** (bao gồm kiểm thử ghép số văn bản đóng dấu đè `_splice_overlapping_stamped_text` và kiểm thử giao diện PdfCraft Sáng/Tối).

---

## [0.1.0] — 2026-10-19 (Phiên khởi tạo dự án & Phát triển nền tảng Giai đoạn 1)

### Thêm mới
- **Khởi tạo dự án & Hệ thống tài liệu bàn giao Agent**:
  - Tạo kho lưu trữ GitHub `quangthoai1985/QTPdfPro` và cấu trúc dự án chuẩn mã nguồn mở MIT (`LICENSE`, `README.md`, `CLAUDE.md`, `AGENTS.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `THIRD_PARTY_NOTICES.md`).
  - Viết báo cáo nghiên cứu & đề xuất công nghệ chi tiết tại [docs/NGHIEN_CUU_CONG_NGHE.md](docs/NGHIEN_CUU_CONG_NGHE.md), thiết kế kiến trúc kỹ thuật tại [docs/THIET_KE.md](docs/THIET_KE.md) và lộ trình mở rộng tại [docs/DE_XUAT_TINH_NANG.md](docs/DE_XUAT_TINH_NANG.md).
- **Chức năng 1 — Trình đọc PDF chuyên nghiệp (`qtpdfpro/core/reader.py`, `qtpdfpro/ui/main_window.py`, `qtpdfpro/ui/pdf_canvas.py`)**:
  - Đọc và kết xuất trang PDF tốc độ cao bằng `PyMuPDF` (`fitz`) hỗ trợ màn hình High-DPI, có bộ nhớ đệm `LRU Cache` 24 trang.
  - Giao diện đa tab tài liệu (`QTabWidget`), hỗ trợ kéo-thả tệp `.pdf`, danh sách tệp mở gần đây, đổi chủ đề Sáng / Tối (`qtpdfpro/ui/theme.py`).
  - Hỗ trợ chế độ cuộn liên tục (`Continuous Scroll`) và từng trang (`Single Page`), thu phóng `25% – 400%` (`Ctrl + Cuộn chuột`), Vừa chiều ngang, Vừa trang, xoay trang `90°`.
  - Sidebar 4 ngăn: **Trang thu nhỏ (Thumbnails)**, **Mục lục (Bookmarks/TOC)**, **Tìm kiếm toàn văn tiếng Việt** (tô sáng vị trí từ khoá trên trang và tự cuộn tới đúng toạ độ), và **Soi bố cục (Layout Inspector)** vẽ trực tiếp khung nhận diện Văn bản / Bảng biểu / Hình ảnh / Vector lên trang PDF.
- **Chức năng 2 — Chuyển đổi PDF sang DOCX chuẩn xác đa chế độ (`qtpdfpro/core/converter.py`)**:
  - **Chế độ `hybrid` (Mặc định)**: Kết hợp `pdf2docx` tái tạo cấu trúc đoạn văn, bảng biểu, cột, hình ảnh với cấu hình dung sai tối ưu + **Bộ Hậu xử lý Chuẩn xác OpenXML (`qtpdfpro/core/openxml_fixer.py`)** can thiệp bằng `lxml`.
  - **Chế độ `exact` (`qtpdfpro/core/exact_layout_engine.py`)**: Giữ nguyên vị trí tuyệt đối 1:1 bằng cách tách riêng lớp đồ hoạ vector/ảnh làm nền (`apply_redactions` giữ nguyên ảnh & vector) neo dưới chữ (`wp:anchor behindDoc="1"`) và đặt từng dòng chữ vào khung toạ độ OpenXML `<w:framePr>` theo đơn vị `twips`.
  - **Chế độ `word_com` (`qtpdfpro/core/word_com_bridge.py`)**: Cầu nối gọi Microsoft Word Reflow qua COM (khi máy có cài Office) kết hợp hậu xử lý OpenXML.
  - **Chế độ `auto`**: Tự động phân tích trang PDF để chọn `hybrid` hoặc `exact`.
  - **Bộ Chuẩn hoá Phông chữ & Tiếng Việt (`qtpdfpro/core/font_resolver.py`)**: Gỡ tiền tố subset `ABCDEF+`, ánh xạ tên phông PostScript sang phông chuẩn Windows trên cả 4 thuộc tính (`w:ascii`, `w:hAnsi`, `w:cs`, `w:eastAsia`), chuẩn hoá Unicode NFD → NFC và chuyển mã TCVN3 (`.Vn*`) sang Unicode.
  - **Bộ Kiểm định Độ chính xác (`qtpdfpro/core/fidelity.py`)**: Đối chiếu PDF gốc và DOCX đầu ra, tính điểm chuẩn xác tổng hợp (`overall_score %`), tỷ lệ giữ từ vựng/ký tự, số bảng biểu, khung, hình ảnh.
  - **Giao diện dòng lệnh CLI (`qtpdfpro/cli.py`)**: Hỗ trợ các lệnh `convert`, `inspect`, `verify` kèm xuất JSON.
- **Kiểm thử tự động (`tests/`)**:
  - Xây dựng bộ test `pytest` gồm 5 tệp kiểm thử (`test_version.py`, `test_font_resolver.py`, `test_reader.py`, `test_converter_fidelity.py`, `test_ui.py`), 15/15 bài test vượt qua 100%, cô lập hoàn toàn dữ liệu qua biến môi trường `QT_PDF_PRO_DATA`.

### Sửa lỗi & Tinh chỉnh kỹ thuật phát hiện trong quá trình kiểm thử
- **Vá lỗi mất cột thứ 2/3 trong `pdf2docx` (`RawPage._create_section`)**: Khi trang PDF có Quốc hiệu – Tiêu ngữ 2 cột phía trên và tiêu đề *"QUYẾT ĐỊNH"* căn giữa phía dưới, `group_by_columns()` của `pdf2docx` tách thành 3 cụm X và chỉ lấy dải Y của cụm giữa, làm mất dòng *"Độc lập - Tự do - Hạnh phúc"*. Đã bổ sung bản vá `_install_pdf2docx_patches()` trong `qtpdfpro/core/converter.py` để hợp nhất dải Y của mọi cụm cột, giữ đủ 100% văn bản.
- **Xử lý khoảng trắng không ngắt (`\u00a0` NBSP) và gạch nối mềm (`\u00ad`) từ phông TrueType**: Nhiều tệp PDF nhúng phông `Times New Roman` ánh xạ khoảng trắng sang `U+00A0` khiến Word coi cả đoạn là 1 từ dài không ngắt dòng được. Đã chuẩn hoá về `U+0020` và `U+002D` trong `font_resolver.py`.
- **Ẩn thông báo phụ ra `stdout` của `PyMuPDF 1.27+` (`pymupdf_layout`)**: Bọc `page.find_tables()` bằng `redirect_stdout` để đầu ra `--json` của CLI luôn sạch tuyệt đối.
