"""Lệnh CLI cho «Chỉnh sửa PDF» mở rộng (học từ PdfCraft): đầu/chân trang, Bates nhiều tệp, nền trang, gỡ lớp
nội dung, chèn / thay / đảo trang, nhãn trang, sửa dòng chữ & ảnh có sẵn.

Tách khỏi `cli.py` cho gọn; `cli.py` gọi `add_content_commands(sub)` và `run_content_command(args)`.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List

import fitz  # PyMuPDF

from qtpdfpro.core import content_edit as ce
from qtpdfpro.core import page_edit, page_ops, stamp_layers, system_fonts
from qtpdfpro.core.pdf_io import PdfToolError, ToolResult, open_pdf

CONTENT_COMMANDS = (
    "header-footer", "bates", "background", "remove-stamp", "insert-pages", "replace-pages", "reverse",
    "labels", "edit-text", "images", "fonts",
)
FONT_HELP = "Phông: serif (Times New Roman), sans (Arial), mono (Courier New) hoặc tên họ phông Windows, vd \"Calibri\" (xem lệnh fonts)"


_TITLES = {
    "header_footer": "Đã đóng đầu trang & chân trang", "bates": "Đã đánh số Bates", "background": "Đã đặt nền trang",
    "insert_pages": "Đã chèn trang", "replace_pages": "Đã thay trang", "reverse": "Đã đảo thứ tự trang",
    "labels": "Đã đặt nhãn trang", "edit_text": "Đã sửa dòng chữ", "images": "Đã sửa ảnh",
}


def add_content_commands(sub) -> None:
    def common(p) -> None:
        p.add_argument("input_pdf", help="Tệp PDF nguồn")
        p.add_argument("-o", "--output", help="Tệp kết quả (mặc định: cạnh tệp gốc, thêm hậu tố)")
        p.add_argument("--password", help="Mật khẩu của tệp nguồn nếu có")
        p.add_argument("--force", action="store_true", help="Vẫn xử lý tệp có chữ ký số (chữ ký sẽ mất hiệu lực)")
        p.add_argument("--json", action="store_true", help="In kết quả dạng JSON")

    p = sub.add_parser("header-footer", help="Đóng đầu trang & chân trang (6 ô: trái / giữa / phải; {page} {total} {date})")
    common(p)
    for slot in ("top-left", "top-center", "top-right", "bottom-left", "bottom-center", "bottom-right"):
        p.add_argument(f"--{slot}", default="", help=f"Nội dung ô {slot}")
    p.add_argument("--size", type=float, default=10.0, help="Cỡ chữ (pt, mặc định 10)")
    p.add_argument("--font", default="serif", help="Phông: serif (Times New Roman), sans (Arial), mono (Courier New) hoặc tên họ phông Windows, vd \"Calibri\" (xem lệnh fonts)")
    p.add_argument("--color", default="#111827", help="Màu chữ")
    p.add_argument("--margin", type=float, default=12.0, help="Cách mép trên / dưới (mm)")
    p.add_argument("--skip-first", action="store_true", help="Bỏ trang đầu")
    p.add_argument("-p", "--pages", default="", help="Phạm vi trang (mặc định tất cả)")
    p.add_argument("--replace", action="store_true", help="Cập nhật: gỡ đầu / chân trang cũ trước khi đóng")

    p = sub.add_parser("bates", help="Đánh số Bates; nhiều tệp thì đánh số liên tục qua các tệp")
    p.add_argument("inputs", nargs="+", help="Một hoặc nhiều tệp PDF (theo thứ tự đánh số)")
    p.add_argument("-o", "--output", help="Một tệp: tệp kết quả; nhiều tệp: thư mục kết quả")
    p.add_argument("--password", help="Mật khẩu của tệp nguồn nếu có")
    p.add_argument("--force", action="store_true", help="Vẫn xử lý tệp có chữ ký số")
    p.add_argument("--prefix", default="BATES-", help="Tiền tố (mặc định BATES-)")
    p.add_argument("--suffix", default="", help="Hậu tố")
    p.add_argument("--start", type=int, default=1, help="Số bắt đầu")
    p.add_argument("--digits", type=int, default=6, help="Số chữ số (1–12)")
    p.add_argument("--position", default="top-right", help="top-left|top-center|top-right|bottom-left|bottom-center|bottom-right")
    p.add_argument("--size", type=float, default=10.0, help="Cỡ chữ (pt)")
    p.add_argument("--color", default="#111827", help="Màu chữ")
    p.add_argument("--margin", type=float, default=10.0, help="Cách mép (mm)")
    p.add_argument("--replace", action="store_true", help="Gỡ số Bates cũ trước khi đánh số")
    p.add_argument("--json", action="store_true", help="In kết quả dạng JSON")

    p = sub.add_parser("background", help="Đặt màu nền / ảnh nền dưới nội dung trang")
    common(p)
    p.add_argument("--color", help="Màu nền (#RRGGBB)")
    p.add_argument("--image", help="Tệp ảnh nền")
    p.add_argument("--opacity", type=float, default=1.0, help="Độ đậm màu nền 0.05–1")
    p.add_argument("-p", "--pages", default="", help="Phạm vi trang")
    p.add_argument("--replace", action="store_true", help="Cập nhật: gỡ nền cũ trước khi đặt")

    p = sub.add_parser("remove-stamp", help="Gỡ đầu/chân trang, dấu nước, nền trang hoặc số Bates do QT PDF Pro đóng")
    common(p)
    p.add_argument("--kind", required=True, choices=list(stamp_layers.LAYER_NAMES),
                   help="header_footer | watermark | background | bates")
    p.add_argument("-p", "--pages", default="", help="Phạm vi trang (mặc định tất cả)")

    p = sub.add_parser("insert-pages", help="Chèn trang từ tệp PDF khác vào vị trí bất kỳ")
    common(p)
    p.add_argument("--from", dest="source", required=True, help="Tệp PDF nguồn")
    p.add_argument("--from-pages", default="", help="Trang nguồn, vd '1-3,5' (mặc định tất cả)")
    where = p.add_mutually_exclusive_group()
    where.add_argument("--before", type=int, help="Chèn trước trang N (1-based)")
    where.add_argument("--after", type=int, help="Chèn sau trang N (1-based; mặc định: cuối tài liệu)")

    p = sub.add_parser("replace-pages", help="Thay các trang bằng trang của tệp PDF khác")
    common(p)
    p.add_argument("--pages", required=True, help="Các trang cần thay, vd '2' hoặc '3-5'")
    p.add_argument("--from", dest="source", required=True, help="Tệp PDF nguồn")
    p.add_argument("--from-pages", default="", help="Trang nguồn (mặc định: các trang đầu, đủ số lượng)")

    p = sub.add_parser("reverse", help="Đảo ngược thứ tự trang (cả tài liệu hoặc một khối trang)")
    common(p)
    p.add_argument("-p", "--pages", default="", help="Khối trang cần đảo, vd '3-8' (mặc định tất cả)")

    p = sub.add_parser("labels", help="Nhãn trang (i, ii, iii… / 1, 2… / tiền tố) — xem, đặt hoặc xoá")
    common(p)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--rules", help="'trang:kiểu[:tiền tố[:số đầu]]' cách nhau ';' — kiểu D r R a A hoặc - ; vd '1:r;5:D'")
    g.add_argument("--clear", action="store_true", help="Xoá nhãn trang")
    g.add_argument("--list", action="store_true", help="Liệt kê nhãn từng trang (không ghi tệp)")

    p = sub.add_parser("edit-text", help="Sửa dòng chữ có sẵn: tìm cụm từ trên trang, thay cả dòng chứa nó")
    common(p)
    p.add_argument("--page", type=int, default=1, help="Trang (1-based, mặc định 1)")
    p.add_argument("--find", required=True, help="Cụm từ cần tìm trên trang")
    p.add_argument("--replace", dest="replacement", required=True, help="Chữ thay cho cụm từ (rỗng = xoá cụm từ)")
    p.add_argument("--size", type=float, help="Cỡ chữ mới (mặc định giữ cỡ cũ)")
    p.add_argument("--color", help="Màu chữ mới (mặc định giữ màu cũ)")
    p.add_argument("--font", help="Phông mới (mặc định: phông gốc nếu máy có cài, không thì Arial / Times / Courier)")
    p.add_argument("--all", action="store_true", help="Thay mọi dòng chứa cụm từ trên trang")

    p = sub.add_parser("images", help="Liệt kê / thay / xoá ảnh có sẵn trên trang")
    common(p)
    p.add_argument("--page", type=int, default=1, help="Trang (1-based)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--list", action="store_true", help="Liệt kê ảnh (xref, khung)")
    g.add_argument("--replace", type=int, metavar="XREF", help="Thay ảnh có xref này")
    g.add_argument("--delete", type=int, metavar="XREF", help="Xoá ảnh có xref này")
    p.add_argument("--with", dest="image", help="Tệp ảnh mới (cho --replace)")

    p = sub.add_parser("fonts", help="Liệt kê phông Windows dùng được cho chữ tiếng Việt (hộp chữ, chữ điền, sửa chữ…)")
    p.add_argument("--all", action="store_true", help="Liệt kê cả phông thiếu chữ tiếng Việt")
    p.add_argument("--refresh", action="store_true", help="Quét lại thư mục phông (bỏ qua lưu đệm)")
    p.add_argument("--check", metavar="HỌ_PHÔNG", help="Kiểm tra một họ phông: tệp dùng cho từng kiểu, ký tự thiếu")
    p.add_argument("--text", default="", help="Chữ cần kiểm tra cùng --check")
    p.add_argument("--json", action="store_true", help="In kết quả dạng JSON")


def _print_result(res: ToolResult, as_json: bool, extra: str = "") -> None:
    if as_json:
        data = res.to_dict()
        if extra:
            data["detail"] = extra
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print(f"{_TITLES.get(res.tool, 'Xong')} → {res.output_path}")
    print(f"  - {res.pages_changed}/{res.pages} trang")
    if extra:
        print(f"  - {extra}")


def _run_fonts(args: argparse.Namespace) -> int:
    fams = system_fonts.families(refresh=args.refresh)
    if args.check:
        key = system_fonts.alias_key(args.check)
        faces = {}
        for k in ("", "b", "i", "bi"):
            face = system_fonts.resolve_face(key, "b" in k, "i" in k)
            if face is not None:
                faces[k or "regular"] = {"file": face.path, "fake_bold": face.fake_bold,
                                         "fake_italic": face.fake_italic}
        if not faces:
            print(f"Lỗi: Không có phông «{args.check}» trên máy này.", file=sys.stderr)
            return 1
        missing = system_fonts.missing_characters(key, args.text) if args.text else ""
        fam = fams.get(system_fonts.display_name(key))
        info = {"family": system_fonts.display_name(key), "key": key,
                "vietnamese": bool(fam.vietnamese) if fam else True, "faces": faces, "missing": missing}
        if args.json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            print(f"{info['family']} (khoá «{key}») — {'đủ' if info['vietnamese'] else 'THIẾU'} chữ tiếng Việt")
            for k, v in faces.items():
                fake = " (giả đậm)" if v["fake_bold"] else ""
                fake += " (giả nghiêng)" if v["fake_italic"] else ""
                print(f"  - {k}: {v['file']}{fake}")
            if args.text:
                print(f"  - Ký tự thiếu: {missing or 'không'}")
        return 0
    items = system_fonts.font_list(only_vietnamese=not args.all)
    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
    else:
        styles = {"": "Thường", "b": "Đậm", "i": "Nghiêng", "bi": "Đậm nghiêng"}
        for it in items:
            mark = "" if it["vietnamese"] else "  [thiếu chữ Việt]"
            print(f"{it['family']}  ({', '.join(styles[k] for k in it['styles'])}){mark}")
        print(f"— {len(items)} họ phông")
    return 0


def _replace_lines(doc: fitz.Document, args: argparse.Namespace) -> int:
    system_fonts.families()  # để nhận ra phông gốc của dòng chữ nếu máy có cài
    if not 1 <= args.page <= doc.page_count:
        raise ce.ContentEditError(f"Trang {args.page} nằm ngoài tài liệu (1–{doc.page_count}).")
    page = doc[args.page - 1]
    hits = page.search_for(args.find)
    if not hits:
        raise ce.ContentEditError(f"Không tìm thấy «{args.find}» trên trang {args.page}.")
    done, seen = 0, []
    for rect in hits:
        page = doc[args.page - 1]
        line = ce.text_line_at(page, ((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2))
        if line is None or any(abs(line.bbox.y0 - y) < 0.5 for y in seen) or args.find not in line.text:
            continue
        seen.append(line.bbox.y0)
        ce.replace_text_line(doc, line, line.text.replace(args.find, args.replacement),
                             size=args.size, color=args.color, family=args.font or None)
        done += 1
        if not args.all:
            break
    if not done:
        raise ce.ContentEditError(f"Không sửa được dòng chứa «{args.find}» (cụm từ vắt nhiều dòng / phông lạ?).")
    return done


def run_content_command(args: argparse.Namespace) -> int:
    force = bool(getattr(args, "force", False))
    cmd = args.command
    if cmd == "fonts":
        return _run_fonts(args)
    try:
        if cmd == "bates":
            opts = dict(prefix=args.prefix, suffix=args.suffix, digits=args.digits, position=args.position,
                        font_size=args.size, color=args.color, margin_mm=args.margin,
                        replace_existing=args.replace)
            if len(args.inputs) == 1:
                out = args.output
                if out and Path(out).is_dir():
                    out = str(Path(out) / f"{Path(args.inputs[0]).stem}_bates.pdf")
                results = [ce.run_on_pdf("bates", args.inputs[0], out, "_bates",
                                         lambda d: page_edit.apply_bates_in_doc(d, start=args.start, **opts),
                                         args.password, force)]
            else:
                if args.output:
                    Path(args.output).mkdir(parents=True, exist_ok=True)
                results = ce.bates_files(args.inputs, args.output, start=args.start, password=args.password,
                                         allow_signed=force, **opts)
            if args.json:
                print(json.dumps([r.to_dict() for r in results], ensure_ascii=False, indent=2))
            else:
                for r in results:
                    _print_result(r, False)
            return 0

        src, out = args.input_pdf, args.output
        extra = ""
        if cmd == "header-footer":
            vals = {k.replace("-", "_"): getattr(args, k.replace("-", "_")) for k in (
                "top-left", "top-center", "top-right", "bottom-left", "bottom-center", "bottom-right")}
            hf = dict(header_left=vals["top_left"], header_center=vals["top_center"], header_right=vals["top_right"],
                      footer_left=vals["bottom_left"], footer_center=vals["bottom_center"],
                      footer_right=vals["bottom_right"], font_size=args.size, font_family=args.font,
                      color=args.color, margin_mm=args.margin, skip_first=args.skip_first, pages_spec=args.pages,
                      replace_existing=args.replace)
            res = ce.run_on_pdf("header_footer", src, out, "_dau_chan_trang",
                                lambda d: page_edit.apply_header_footer_in_doc(d, **hf), args.password, force)
        elif cmd == "background":
            img = Path(args.image).read_bytes() if args.image else None
            res = ce.run_on_pdf("background", src, out, "_nen", lambda d: page_edit.apply_background_in_doc(
                d, color=args.color, image_bytes=img, opacity=args.opacity, pages_spec=args.pages,
                replace_existing=args.replace), args.password, force)
        elif cmd == "remove-stamp":
            res = ce.run_on_pdf(f"remove_{args.kind}", src, out, f"_go_{args.kind}",
                                lambda d: ce.remove_stamp_layer(d, args.kind, args.pages), args.password, force)
            extra = f"đã gỡ {stamp_layers.LAYER_LABELS[args.kind]}"
            if res.pages_changed == 0:
                extra = (f"không có {stamp_layers.LAYER_LABELS[args.kind]} nào do QT PDF Pro đóng "
                         "(nội dung đóng bằng bản cũ / phần mềm khác không gỡ được)")
        elif cmd == "insert-pages":
            def ins(d: fitz.Document) -> int:
                if args.before is not None:
                    at = args.before - 1
                elif args.after is not None:
                    at = args.after
                else:
                    at = -1
                if not 0 <= at <= d.page_count and at != -1:
                    raise ce.ContentEditError(f"Vị trí chèn nằm ngoài tài liệu (1–{d.page_count}).")
                return ce.insert_pages_from_pdf(d, args.source, pages_spec=args.from_pages, at=at)[1]
            res = ce.run_on_pdf("insert_pages", src, out, "_chen_trang", ins, args.password, force)
        elif cmd == "replace-pages":
            res = ce.run_on_pdf("replace_pages", src, out, "_thay_trang", lambda d: ce.replace_pages(
                d, args.pages, args.source, source_spec=args.from_pages), args.password, force)
        elif cmd == "reverse":
            res = ce.run_on_pdf("reverse", src, out, "_dao_trang", lambda d: ce.reverse_pages(d, args.pages),
                                args.password, force)
        elif cmd == "labels":
            if args.list:
                doc = open_pdf(src, args.password).doc
                try:
                    labels = ce.page_labels(doc)
                    rules = ce.page_label_rules(doc)
                finally:
                    doc.close()
                if args.json:
                    print(json.dumps({"labels": labels, "rules": [r.__dict__ for r in rules]},
                                     ensure_ascii=False, indent=2))
                else:
                    for i, lbl in enumerate(labels, 1):
                        print(f"  Trang {i}: {lbl}")
                return 0
            rules = [] if args.clear else ce.parse_label_rules(args.rules)
            res = ce.run_on_pdf("labels", src, out, "_nhan_trang", lambda d: ce.set_page_labels(d, rules),
                                args.password, force)
        elif cmd == "edit-text":
            res = ce.run_on_pdf("edit_text", src, out, "_sua_chu", lambda d: _replace_lines(d, args),
                                args.password, force)
            extra = f"«{args.find}» → «{args.replacement}»"
        else:  # images
            if args.list:
                doc = open_pdf(src, args.password).doc
                try:
                    if not 1 <= args.page <= doc.page_count:
                        raise PdfToolError(f"Trang {args.page} nằm ngoài tài liệu.")
                    imgs = ce.page_images(doc[args.page - 1])
                finally:
                    doc.close()
                rows = [{"xref": im.xref, "rect": [round(v, 1) for v in im.rect], "width": im.width,
                         "height": im.height} for im in imgs]
                if args.json:
                    print(json.dumps(rows, ensure_ascii=False, indent=2))
                else:
                    if not rows:
                        print("  (trang không có ảnh)")
                    for r in rows:
                        print(f"  xref {r['xref']}: {r['width']}×{r['height']} px tại {r['rect']}")
                return 0
            if args.replace is not None and not args.image:
                raise PdfToolError("Hãy chọn ảnh mới bằng --with.")
            data = Path(args.image).read_bytes() if args.replace is not None else b""

            def img_op(d: fitz.Document) -> int:
                if not 1 <= args.page <= d.page_count:
                    raise ce.ContentEditError(f"Trang {args.page} nằm ngoài tài liệu.")
                if args.replace is not None:
                    ce.replace_image(d, args.page - 1, args.replace, data)
                else:
                    ce.delete_image(d, args.page - 1, args.delete)
                return 1
            res = ce.run_on_pdf("images", src, out, "_sua_anh", img_op, args.password, force)
    except (PdfToolError, ce.ContentEditError, page_ops.PageOpsError, page_edit.PageEditError,
            FileNotFoundError, PermissionError, ValueError, OSError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    _print_result(res, args.json, extra)
    return 0
