"""Exact 2-page A4 ReportLab PDF generator matching Rawaes_Worker_CV_Template.pdf."""

from pathlib import Path
from typing import Any

import fitz  # PyMuPDF
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from arabic_utils import has_arabic, register_fonts, shape_bidi, shape_multiline
from config import (
    ASSETS_DIR,
    BORDER_GRAY,
    CREAM_BG,
    GOLD_ACCENT,
    GOLD_BORDER,
    PRIMARY_TEAL,
    TEXT_DARK,
    TEXT_MUTED,
)

PAGE_W, PAGE_H = A4  # 595.27 x 841.89 pt
MARGIN_X = 28.0
CONTENT_W = PAGE_W - 2 * MARGIN_X

RAWAES_LOGO_PATH = ASSETS_DIR / "rawees_logo.png"

TEMPLATE_PROFESSIONS = [
    ("Private Driver (Male)", "سائق خاص"),
    ("Private Driver (Female)", "سائقة خاصة"),
    ("Cook (Male)", "طباخ"),
    ("Cook (Female)", "طباخة"),
    ("Domestic Worker (Male)", "عامل منزلي"),
    ("Domestic Worker (Female)", "عاملة منزلية"),
    ("Private Teacher", "مدرسة خاصة"),
    ("Home Nanny", "مربية منزلية"),
    ("Caregiver", "مقدمة رعاية"),
    ("Other", "أخرى - اكتب المهنة"),
]

TEMPLATE_EDUCATION = [
    ("Illiterate", "غير متعلم"),
    ("Literate", "القراءة والكتابة"),
    ("Primary school", "ابتدائي"),
    ("High school", "ثانوي"),
    ("Diploma", "دبلوم"),
    ("University level", "جامعي"),
]

TEMPLATE_LEVELS = [
    ("Expert", "ممتاز"),
    ("Advanced", "جيد جداً"),
    ("Intermediate", "جيد"),
    ("Beginner", "مبتدأ"),
    ("Non", "لا تجيد"),
]

TEMPLATE_EXPERIENCE = [
    ("Novice", "Trained, no experience", "مدربة بدون خبرة", "Training", "مدربة"),
    ("Intermediate", "Trained, moderate experience", "مدربة بخبرة متوسطة", "1-2 Years", "سنوات"),
    ("Well-experienced", "Good experience", "خبرة جيدة", "3-4 Years", "سنوات"),
    ("Expert", "Excellent experience", "خبرة ممتازة", "5 and More", "وأكثر"),
]

TEMPLATE_SKILLS = [
    ("Cooking", "الطبخ"),
    ("Washing", "الغسيل"),
    ("Ironing", "الكوي"),
    ("Cleaning", "التنظيف"),
    ("Sewing", "الخياطة"),
    ("Elderly Care", "رعاية كبار السن"),
    ("Child Care", "العناية بالأطفال"),
    ("Newborn Care", "العناية بالرضع"),
]


class PDFGenerationError(RuntimeError):
    """Raised when PDF generation or strict 2-page A4 verification fails."""


def _hex(hex_str: str) -> colors.Color:
    return colors.HexColor(hex_str)


def _draw_checkbox(c: canvas.Canvas, x: float, y: float, size: float, checked: bool, teal: colors.Color) -> None:
    c.saveState()
    c.setStrokeColor(_hex("#333333"))
    c.setLineWidth(0.75)
    c.setFillColor(colors.white)
    c.rect(x, y, size, size, stroke=1, fill=1)
    if checked:
        c.setStrokeColor(_hex("#1A1A1A"))
        c.setLineWidth(1.1)
        pad = 1.4
        c.line(x + pad, y + pad, x + size - pad, y + size - pad)
        c.line(x + pad, y + size - pad, x + size - pad, y + pad)
    c.restoreState()


def _draw_image_contain(
    c: canvas.Canvas,
    img_path: Path | None,
    x: float,
    y: float,
    w: float,
    h: float,
    placeholder: str,
    font_reg: str,
) -> None:
    if img_path and img_path.exists():
        try:
            with Image.open(img_path) as im:
                iw, ih = im.size
            if iw > 0 and ih > 0:
                scale = min(w / iw, h / ih)
                dw = iw * scale
                dh = ih * scale
                dx = x + (w - dw) / 2.0
                dy = y + (h - dh) / 2.0
                c.drawImage(
                    ImageReader(str(img_path)),
                    dx,
                    dy,
                    width=dw,
                    height=dh,
                    preserveAspectRatio=True,
                    mask="auto",
                )
                return
        except Exception:
            pass

    c.saveState()
    c.setFont(font_reg, 8)
    c.setFillColor(_hex(TEXT_MUTED))
    c.drawCentredString(x + w / 2.0, y + h / 2.0 - 3, placeholder)
    c.restoreState()


def _fit_single_line(text: str, max_w: float, font_name: str, start_size: float, min_size: float = 6.5) -> float:
    size = start_size
    shaped = shape_bidi(text)
    while size > min_size and pdfmetrics.stringWidth(shaped, font_name, size) > max_w:
        size -= 0.4
    return max(size, min_size)


def _draw_header(c: canvas.Canvas, font_reg: str, font_bold: str, teal: colors.Color, gold: colors.Color) -> None:
    header_top = PAGE_H - 20.0
    if RAWAES_LOGO_PATH.exists():
        _draw_image_contain(c, RAWAES_LOGO_PATH, MARGIN_X, header_top - 50.0, 168.0, 52.0, "", font_reg)

    right_x = PAGE_W - MARGIN_X
    c.setFont(font_bold, 15.5)
    c.setFillColor(teal)
    c.drawRightString(right_x, header_top - 22, "WORKER CV FORM")
    c.setFont(font_bold, 11.0)
    c.setFillColor(gold)
    c.drawRightString(right_x, header_top - 38, shape_bidi("نموذج السيرة الذاتية للعاملة"))


def _draw_footer(c: canvas.Canvas, page_num: int, font_reg: str, gold: colors.Color) -> None:
    line_y = 38.0
    c.saveState()
    c.setStrokeColor(gold)
    c.setLineWidth(0.8)
    c.line(MARGIN_X, line_y, PAGE_W - MARGIN_X, line_y)

    # Match exact footer: Rawaes Recruitment · روائس للاستقدام | Page X of 2
    footer_text = f"Rawaes Recruitment  ·  روائس للاستقدام  |  Page {page_num} of 2"
    c.setFont(font_reg, 8.2)
    c.setFillColor(_hex(TEXT_MUTED))
    c.drawCentredString(PAGE_W / 2.0, 24.0, shape_bidi(footer_text))
    c.restoreState()


def _draw_section_bar(
    c: canvas.Canvas, x: float, y: float, w: float, h: float, title_en: str, title_ar: str, teal: colors.Color, font_bold: str
) -> None:
    c.saveState()
    c.setFillColor(teal)
    c.rect(x, y, w, h, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(font_bold, 9.5)
    c.drawString(x + 8, y + (h - 9.5) / 2.0 + 1.5, title_en)
    c.drawRightString(x + w - 8, y + (h - 9.5) / 2.0 + 1.5, shape_bidi(title_ar))
    c.restoreState()


def _draw_bilingual_label(
    c: canvas.Canvas, x: float, y_center: float, en: str, ar: str, font_reg: str, font_bold: str, gold: colors.Color, en_size: float = 8.2, ar_size: float = 7.2, hint: str = ""
) -> None:
    c.setFont(font_bold, en_size)
    c.setFillColor(_hex(TEXT_DARK))
    c.drawString(x, y_center + 2.0, en)
    if hint:
        ew = pdfmetrics.stringWidth(en, font_bold, en_size)
        c.setFont(font_reg, 6.8)
        c.setFillColor(_hex(TEXT_MUTED))
        c.drawString(x + ew + 4, y_center + 2.0, hint)
    if ar:
        c.setFont(font_reg, ar_size)
        c.setFillColor(gold)
        c.drawString(x, y_center - 8.5, shape_bidi(ar))


def _map_professions(worker: dict[str, Any]) -> tuple[set[str], str]:
    selected = set(worker.get("professions") or [])
    custom = (worker.get("custom_profession") or "").strip()
    if not selected and worker.get("position"):
        raw_items = [p.strip() for p in str(worker["position"]).split(",") if p.strip()]
        custom_parts: list[str] = []
        for raw_item in raw_items:
            pos = raw_item.lower()
            if "driver" in pos:
                selected.add("Private Driver (Male)" if "male" in pos and "female" not in pos else "Private Driver (Female)")
            elif "cook" in pos:
                selected.add("Cook (Female)" if "male" not in pos or "female" in pos else "Cook (Male)")
            elif "nanny" in pos or "baby" in pos:
                selected.add("Home Nanny")
            elif "care" in pos or "nurse" in pos:
                selected.add("Caregiver")
            elif "teacher" in pos or "tutor" in pos:
                selected.add("Private Teacher")
            elif "maid" in pos or "domestic" in pos or "house" in pos:
                selected.add("Domestic Worker (Female)" if "male" not in pos or "female" in pos else "Domestic Worker (Male)")
            else:
                selected.add("Other")
                custom_parts.append(raw_item)
        if custom_parts and not custom:
            custom = ", ".join(custom_parts)
    return selected, custom


def _map_level_to_template(val: str) -> str:
    """Map either template levels (Expert/Advanced/Intermediate/Beginner/Non) or Excellent/Very Good/Good/Poor/None."""
    v = (val or "").strip().lower()
    mapping = {
        "expert": "Expert",
        "excellent": "Expert",
        "advanced": "Advanced",
        "very good": "Advanced",
        "intermediate": "Intermediate",
        "good": "Intermediate",
        "beginner": "Beginner",
        "poor": "Beginner",
        "non": "Non",
        "none": "Non",
    }
    return mapping.get(v, "")


def _draw_page_1(c: canvas.Canvas, worker: dict[str, Any], font_reg: str, font_bold: str, teal: colors.Color, gold: colors.Color) -> None:
    _draw_header(c, font_reg, font_bold, teal, gold)

    cream = _hex(CREAM_BG)
    gold_border = _hex(GOLD_BORDER)
    gray_border = _hex(BORDER_GRAY)

    # 1. TOP PROFILE BOX (y = 616 .. 760, h = 144)
    top_h = 144.0
    top_y = 616.0
    face_w = 136.0
    lbl_w = 114.0
    val_w = CONTENT_W - face_w - lbl_w

    c.setFillColor(cream)
    c.rect(MARGIN_X + face_w, top_y, lbl_w, top_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, top_y, CONTENT_W, top_h, stroke=1, fill=0)
    c.line(MARGIN_X + face_w, top_y, MARGIN_X + face_w, top_y + top_h)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + face_w + lbl_w, top_y, MARGIN_X + face_w + lbl_w, top_y + top_h)

    c.setFont(font_bold, 8.5)
    c.setFillColor(_hex(TEXT_DARK))
    c.drawCentredString(MARGIN_X + face_w / 2.0, top_y + top_h - 14, "Face Photo")
    c.setFont(font_reg, 7.8)
    c.setFillColor(gold)
    c.drawCentredString(MARGIN_X + face_w / 2.0, top_y + top_h - 24, shape_bidi("صورة الوجه"))

    face_p = Path(worker["face_photo_path"]) if worker.get("face_photo_path") else None
    _draw_image_contain(c, face_p, MARGIN_X + 8, top_y + 6, face_w - 16, top_h - 34, "No Face Photo", font_reg)

    office_val = (worker.get("recruitment_office") or "RAWAES").strip()
    full_name_val = (worker.get("full_name") or "").strip()
    salary_val = str(worker.get("salary") or "").strip()
    curr = (worker.get("currency") or "SAR").strip()
    if curr == "SR":
        curr = "SAR"
    nationality_val = (worker.get("nationality") or "").strip()

    gen_rows = [
        ("Recruitment Office", "اسم المكتب", office_val),
        ("Full Name", "الاسم كما في جواز السفر", full_name_val),
        (f"Salary ({curr})", "الراتب", salary_val),
        ("Nationality", "الجنسية", nationality_val),
    ]
    row_h = top_h / 4.0
    for idx, (en, ar, val) in enumerate(gen_rows):
        ry = top_y + top_h - (idx + 1) * row_h
        if idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X + face_w, ry + row_h, MARGIN_X + CONTENT_W, ry + row_h)
        _draw_bilingual_label(c, MARGIN_X + face_w + 8, ry + row_h / 2.0, en, ar, font_reg, font_bold, gold)
        if val:
            fit_sz = _fit_single_line(val, val_w - 16, font_bold, 10.0)
            c.setFont(font_bold, fit_sz)
            c.setFillColor(_hex(TEXT_DARK))
            if has_arabic(val):
                c.drawRightString(MARGIN_X + CONTENT_W - 10, ry + row_h / 2.0 - 3, shape_bidi(val))
            else:
                c.drawString(MARGIN_X + face_w + lbl_w + 10, ry + row_h / 2.0 - 3, val)

    # 2. PROFESSION BOX (y = 498 .. 606, h = 108)
    prof_h = 108.0
    prof_y = 498.0
    prof_lbl_w = 112.0
    c.setFillColor(cream)
    c.rect(MARGIN_X, prof_y, prof_lbl_w, prof_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, prof_y, CONTENT_W, prof_h, stroke=1, fill=0)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + prof_lbl_w, prof_y, MARGIN_X + prof_lbl_w, prof_y + prof_h)

    _draw_bilingual_label(c, MARGIN_X + 8, prof_y + prof_h / 2.0, "Profession", "المهنة", font_reg, font_bold, gold)

    sel_profs, custom_prof = _map_professions(worker)
    grid_x = MARGIN_X + prof_lbl_w + 10
    grid_w = CONTENT_W - prof_lbl_w - 16
    cell_w = grid_w / 3.0
    cell_h = (prof_h - 10) / 4.0

    for i, (en_lbl, ar_lbl) in enumerate(TEMPLATE_PROFESSIONS):
        r = i // 3
        col = i % 3
        cx = grid_x + col * cell_w
        cy = prof_y + prof_h - 8 - r * cell_h
        is_checked = en_lbl in sel_profs
        disp_en = f"Other: {custom_prof}" if (en_lbl == "Other" and custom_prof) else en_lbl
        _draw_checkbox(c, cx, cy - 10, 8.5, is_checked, teal)
        c.setFont(font_reg, _fit_single_line(disp_en, cell_w - 16, font_reg, 7.8, 6.2))
        c.setFillColor(_hex(TEXT_DARK))
        c.drawString(cx + 12, cy - 8.5, shape_bidi(disp_en))
        c.setFont(font_reg, 6.8)
        c.setFillColor(gold)
        c.drawString(cx + 12, cy - 17.5, shape_bidi(ar_lbl))

    # 3. BOTTOM TWO-COLUMN SPLIT (y = 54 .. 488)
    left_w = 312.0
    gap = 12.0
    right_x = MARGIN_X + left_w + gap
    right_w = CONTENT_W - left_w - gap
    pi_lbl_w = 114.0

    # LEFT TOP: PERSONAL INFORMATION
    pi_header_y = 468.0
    _draw_section_bar(c, MARGIN_X, pi_header_y, left_w, 20.0, "PERSONAL INFORMATION", "البيانات الشخصية", teal, font_bold)
    pi_row_h = 30.0
    pi_total_h = pi_row_h * 7  # 210 pt -> y = 258 .. 468
    pi_y = pi_header_y - pi_total_h

    c.setFillColor(cream)
    c.rect(MARGIN_X, pi_y, pi_lbl_w, pi_total_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, pi_y, left_w, pi_total_h, stroke=1, fill=0)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + pi_lbl_w, pi_y, MARGIN_X + pi_lbl_w, pi_y + pi_total_h)

    phys = worker.get("physical_status") or {}
    religion_val = (worker.get("religion") or "").strip().lower()
    marital_val = (worker.get("marital_status") or phys.get("marital_status") or "").strip().lower()
    dob_val = (worker.get("date_of_birth") or "").strip()
    children_val = str(worker.get("num_children") if worker.get("num_children") is not None else phys.get("num_children", "")).strip()
    height_val = str(worker.get("height_cm") or phys.get("height_cm") or "").strip()
    weight_val = str(worker.get("weight_kg") or phys.get("weight_kg") or "").strip()
    mobile_val = str(worker.get("mobile_no") or worker.get("contact_number") or "").strip()

    pi_fields = [
        ("Religion", "الديانة", "", "religion"),
        ("Marital Status", "الحالة الاجتماعية", "", "marital"),
        ("Date of Birth", "تاريخ الميلاد", "(01/01/1900)", dob_val),
        ("No. of Children", "عدد الأطفال", "", children_val),
        ("Height (cm)", "الطول بالسنتيمتر", "", height_val),
        ("Weight (kg)", "الوزن بالكيلوغرام", "", weight_val),
        ("Mobile No.", "رقم الجوال", "", mobile_val),
    ]
    for idx, (en, ar, hint, val) in enumerate(pi_fields):
        ry = pi_y + pi_total_h - (idx + 1) * pi_row_h
        if idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X, ry + pi_row_h, MARGIN_X + left_w, ry + pi_row_h)
        _draw_bilingual_label(c, MARGIN_X + 6, ry + pi_row_h / 2.0, en, ar, font_reg, font_bold, gold, 7.8, 7.0, hint=hint)

        vx = MARGIN_X + pi_lbl_w + 8
        if val == "religion":
            is_muslim = "muslim" in religion_val and "non" not in religion_val
            is_non = bool(religion_val) and not is_muslim
            for ox, opt_en, opt_ar, chk in [
                (vx, "Muslim", "مسلم", is_muslim),
                (vx + 78, "Non-Muslim", "غير مسلم", is_non),
            ]:
                _draw_checkbox(c, ox, ry + 11, 8.0, chk, teal)
                c.setFont(font_reg, 7.6)
                c.setFillColor(_hex(TEXT_DARK))
                c.drawString(ox + 11, ry + 13.5, opt_en)
                c.setFont(font_reg, 6.8)
                c.setFillColor(gold)
                c.drawString(ox + 11, ry + 4.5, shape_bidi(opt_ar))
        elif val == "marital":
            for ox, opt_en, opt_ar in [
                (vx, "Single", "عازبة"),
                (vx + 60, "Married", "متزوجة"),
                (vx + 124, "Divorced", "مطلقة"),
            ]:
                _draw_checkbox(c, ox, ry + 11, 8.0, marital_val == opt_en.lower(), teal)
                c.setFont(font_reg, 7.4)
                c.setFillColor(_hex(TEXT_DARK))
                c.drawString(ox + 10.5, ry + 13.5, opt_en)
                c.setFont(font_reg, 6.6)
                c.setFillColor(gold)
                c.drawString(ox + 10.5, ry + 4.5, shape_bidi(opt_ar))
        elif val:
            c.setFont(font_bold, _fit_single_line(val, left_w - pi_lbl_w - 16, font_bold, 9.0))
            c.setFillColor(_hex(TEXT_DARK))
            c.drawString(vx, ry + pi_row_h / 2.0 - 3, shape_bidi(val))

    # LEFT BOTTOM: PASSPORT DETAILS (y = 148 .. 248)
    pp_header_y = 228.0
    _draw_section_bar(c, MARGIN_X, pp_header_y, left_w, 20.0, "PASSPORT DETAILS", "بيانات جواز السفر", teal, font_bold)
    pp_row_h = 31.0
    pp_total_h = pp_row_h * 3  # 93 pt -> y = 135 .. 228
    pp_y = pp_header_y - pp_total_h

    c.setFillColor(cream)
    c.rect(MARGIN_X, pp_y, pi_lbl_w, pp_total_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, pp_y, left_w, pp_total_h, stroke=1, fill=0)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + pi_lbl_w, pp_y, MARGIN_X + pi_lbl_w, pp_y + pp_total_h)

    pp_fields = [
        ("Passport No.", "رقم جواز السفر", "", str(worker.get("passport_no") or "")),
        ("Date of Issue", "تاريخ الإصدار", "(01/01/1900)", str(worker.get("passport_issue_date") or "")),
        ("Date of Expiry", "تاريخ الانتهاء", "(01/01/1900)", str(worker.get("passport_expiry_date") or "")),
    ]
    for idx, (en, ar, hint, val) in enumerate(pp_fields):
        ry = pp_y + pp_total_h - (idx + 1) * pp_row_h
        if idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X, ry + pp_row_h, MARGIN_X + left_w, ry + pp_row_h)
        _draw_bilingual_label(c, MARGIN_X + 6, ry + pp_row_h / 2.0, en, ar, font_reg, font_bold, gold, 7.8, 7.0, hint=hint)
        if val:
            c.setFont(font_bold, _fit_single_line(val, left_w - pi_lbl_w - 16, font_bold, 9.2))
            c.setFillColor(_hex(TEXT_DARK))
            c.drawString(MARGIN_X + pi_lbl_w + 8, ry + pp_row_h / 2.0 - 3, shape_bidi(val))

    # RIGHT COLUMN: FULL IMAGE (matches exact height from top of Personal Info down to bottom of Passport Details)
    full_header_y = 468.0
    _draw_section_bar(c, right_x, full_header_y, right_w, 20.0, "FULL IMAGE", "الصورة الكاملة", teal, font_bold)
    full_box_y = pp_y
    full_box_h = full_header_y - full_box_y
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(right_x, full_box_y, right_w, full_box_h, stroke=1, fill=0)

    full_p = Path(worker["full_body_photo_path"]) if worker.get("full_body_photo_path") else None
    _draw_image_contain(c, full_p, right_x + 6, full_box_y + 6, right_w - 12, full_box_h - 12, "No Full-Body Photo", font_reg)

    _draw_footer(c, 1, font_reg, gold)


def _draw_page_2(c: canvas.Canvas, worker: dict[str, Any], font_reg: str, font_bold: str, teal: colors.Color, gold: colors.Color) -> None:
    _draw_header(c, font_reg, font_bold, teal, gold)

    cream = _hex(CREAM_BG)
    gold_border = _hex(GOLD_BORDER)
    gray_border = _hex(BORDER_GRAY)

    cursor_y = 760.0
    min_bottom_y = 48.0

    # 1. EDUCATION & LANGUAGES
    _draw_section_bar(c, MARGIN_X, cursor_y - 20, CONTENT_W, 20.0, "EDUCATION & LANGUAGES", "التعليم واللغات", teal, font_bold)
    cursor_y -= 20.0

    edu_h = 48.0
    edu_y = cursor_y - edu_h
    lbl_col_w = 132.0
    c.setFillColor(cream)
    c.rect(MARGIN_X, edu_y, lbl_col_w, edu_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, edu_y, CONTENT_W, edu_h, stroke=1, fill=0)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + lbl_col_w, edu_y, MARGIN_X + lbl_col_w, edu_y + edu_h)

    _draw_bilingual_label(c, MARGIN_X + 8, edu_y + edu_h / 2.0, "Education Level", "مستوى التعليم", font_reg, font_bold, gold)
    sel_edu = (worker.get("education_level") or "").strip().lower()
    if sel_edu == "university":
        sel_edu = "university level"

    edu_cell_w = (CONTENT_W - lbl_col_w - 16) / 3.0
    for idx, (en_edu, ar_edu) in enumerate(TEMPLATE_EDUCATION):
        r = idx // 3
        col = idx % 3
        ex = MARGIN_X + lbl_col_w + 10 + col * edu_cell_w
        ey = edu_y + edu_h - 14 - r * 22
        _draw_checkbox(c, ex, ey, 8.5, sel_edu == en_edu.lower(), teal)
        c.setFont(font_reg, 8.0)
        c.setFillColor(_hex(TEXT_DARK))
        c.drawString(ex + 12, ey + 1.5, en_edu)
        c.setFont(font_reg, 6.8)
        c.setFillColor(gold)
        c.drawString(ex + 12, ey - 7.5, shape_bidi(ar_edu))

    cursor_y = edu_y

    # Language table
    sub_h = 24.0
    sub_y = cursor_y - sub_h
    prof_col_w = (CONTENT_W - lbl_col_w) / 5.0
    c.setFillColor(teal)
    c.rect(MARGIN_X, sub_y, CONTENT_W, sub_h, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(font_bold, 8.2)
    c.drawCentredString(MARGIN_X + lbl_col_w / 2.0, sub_y + 13, "Language")
    c.setFont(font_reg, 7.0)
    c.drawCentredString(MARGIN_X + lbl_col_w / 2.0, sub_y + 4, shape_bidi("اللغة"))

    for i, (pl_en, pl_ar) in enumerate(TEMPLATE_LEVELS):
        px = MARGIN_X + lbl_col_w + i * prof_col_w
        c.setFont(font_bold, 8.0)
        c.drawCentredString(px + prof_col_w / 2.0, sub_y + 13, pl_en)
        c.setFont(font_reg, 7.0)
        c.drawCentredString(px + prof_col_w / 2.0, sub_y + 4, shape_bidi(pl_ar))

    cursor_y = sub_y
    lang_row_h = 19.5
    other_lang = (worker.get("other_language_name") or "").strip()
    other_lvl = _map_level_to_template(worker.get("other_language_proficiency") or "")
    lang_rows = [
        ("Arabic Language", "اللغة العربية", _map_level_to_template(worker.get("arabic_proficiency") or "")),
        ("English Language", "اللغة الإنجليزية", _map_level_to_template(worker.get("english_proficiency") or "")),
        ("Amharic Language", "اللغة الأمهرية", _map_level_to_template(worker.get("amharic_proficiency") or "")),
        ("Oromifa Language", "لغة الأورومو", _map_level_to_template(worker.get("oromifa_proficiency") or "")),
        (f"Other Language: {other_lang}" if other_lang else "Other Language: ___________", "لغة أخرى", other_lvl),
    ]
    lang_total_h = lang_row_h * len(lang_rows)
    lang_y = cursor_y - lang_total_h
    c.setFillColor(cream)
    c.rect(MARGIN_X, lang_y, lbl_col_w, lang_total_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, lang_y, CONTENT_W, lang_total_h, stroke=1, fill=0)

    for r_idx, (l_en, l_ar, sel_lvl) in enumerate(lang_rows):
        ry = cursor_y - (r_idx + 1) * lang_row_h
        if r_idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X, ry + lang_row_h, MARGIN_X + CONTENT_W, ry + lang_row_h)
        _draw_bilingual_label(c, MARGIN_X + 6, ry + lang_row_h / 2.0, l_en[:28], l_ar, font_reg, font_bold, gold, 7.8, 6.2)
        for c_idx, (pl_en, _) in enumerate(TEMPLATE_LEVELS):
            px = MARGIN_X + lbl_col_w + c_idx * prof_col_w
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(px, lang_y, px, cursor_y)
            _draw_checkbox(c, px + prof_col_w / 2.0 - 4.25, ry + (lang_row_h - 8.5) / 2.0, 8.5, sel_lvl == pl_en, teal)

    cursor_y = lang_y - 10.0

    # 2. EXPERIENCE
    _draw_section_bar(c, MARGIN_X, cursor_y - 20, CONTENT_W, 20.0, "EXPERIENCE", "الخبرة", teal, font_bold)
    cursor_y -= 20.0

    exp_c1 = 140.0
    exp_c2 = 253.27
    exp_c3 = CONTENT_W - exp_c1 - exp_c2

    exp_sub_y = cursor_y - 24.0
    c.setFillColor(teal)
    c.rect(MARGIN_X, exp_sub_y, CONTENT_W, 24.0, stroke=0, fill=1)
    c.setFillColor(colors.white)
    for col_x, col_w, en_t, ar_t in [
        (MARGIN_X, exp_c1, "Experience Level", "مستوى الخبرة"),
        (MARGIN_X + exp_c1, exp_c2, "Description", "الوصف"),
        (MARGIN_X + exp_c1 + exp_c2, exp_c3, "Years of Experience", "سنوات الخبرة"),
    ]:
        c.setFont(font_bold, 8.0)
        c.drawCentredString(col_x + col_w / 2.0, exp_sub_y + 13, en_t)
        c.setFont(font_reg, 7.0)
        c.drawCentredString(col_x + col_w / 2.0, exp_sub_y + 4, shape_bidi(ar_t))

    cursor_y = exp_sub_y
    exp_row_h = 26.0
    exp_total_h = exp_row_h * len(TEMPLATE_EXPERIENCE)
    exp_y = cursor_y - exp_total_h

    c.setFillColor(cream)
    c.rect(MARGIN_X, exp_y, exp_c1, exp_total_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, exp_y, CONTENT_W, exp_total_h, stroke=1, fill=0)
    c.setStrokeColor(gray_border)
    c.setLineWidth(0.5)
    c.line(MARGIN_X + exp_c1, exp_y, MARGIN_X + exp_c1, cursor_y)
    c.line(MARGIN_X + exp_c1 + exp_c2, exp_y, MARGIN_X + exp_c1 + exp_c2, cursor_y)

    sel_exp = (worker.get("experience_level") or "").strip().lower()
    if not sel_exp:
        sel_exp = "novice" if worker.get("first_time") else "well-experienced"

    for idx, (lvl_en, desc_en, desc_ar, yrs_en, yrs_ar) in enumerate(TEMPLATE_EXPERIENCE):
        ry = cursor_y - (idx + 1) * exp_row_h
        if idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X, ry + exp_row_h, MARGIN_X + CONTENT_W, ry + exp_row_h)

        _draw_checkbox(c, MARGIN_X + 8, ry + (exp_row_h - 8.5) / 2.0, 8.5, sel_exp == lvl_en.lower(), teal)
        c.setFont(font_bold, 8.0)
        c.setFillColor(_hex(TEXT_DARK))
        c.drawString(MARGIN_X + 22, ry + exp_row_h / 2.0 - 2.5, lvl_en)

        c.setFont(font_reg, 7.8)
        c.setFillColor(_hex(TEXT_DARK))
        c.drawString(MARGIN_X + exp_c1 + 8, ry + exp_row_h / 2.0 + 2, desc_en)
        c.setFont(font_reg, 6.8)
        c.setFillColor(gold)
        c.drawString(MARGIN_X + exp_c1 + 8, ry + exp_row_h / 2.0 - 8, shape_bidi(desc_ar))

        c.setFont(font_bold, 8.0)
        c.setFillColor(_hex(TEXT_DARK))
        c.drawString(MARGIN_X + exp_c1 + exp_c2 + 8, ry + exp_row_h / 2.0 - 2.5, yrs_en)
        yw = pdfmetrics.stringWidth(yrs_en, font_bold, 8.0)
        c.setFont(font_reg, 7.0)
        c.setFillColor(gold)
        c.drawString(MARGIN_X + exp_c1 + exp_c2 + 14 + yw, ry + exp_row_h / 2.0 - 2.5, shape_bidi(yrs_ar))

    cursor_y = exp_y - 10.0

    # 3. SKILLS
    _draw_section_bar(c, MARGIN_X, cursor_y - 20, CONTENT_W, 20.0, "SKILLS", "المهارات", teal, font_bold)
    cursor_y -= 20.0

    sk_sub_y = cursor_y - 22.0
    c.setFillColor(teal)
    c.rect(MARGIN_X, sk_sub_y, CONTENT_W, 22.0, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(font_bold, 8.0)
    c.drawCentredString(MARGIN_X + lbl_col_w / 2.0, sk_sub_y + 12, "Skill")
    c.setFont(font_reg, 6.8)
    c.drawCentredString(MARGIN_X + lbl_col_w / 2.0, sk_sub_y + 3.5, shape_bidi("المهارة"))
    for i, (pl_en, pl_ar) in enumerate(TEMPLATE_LEVELS):
        px = MARGIN_X + lbl_col_w + i * prof_col_w
        c.setFont(font_bold, 7.8)
        c.drawCentredString(px + prof_col_w / 2.0, sk_sub_y + 12, pl_en)
        c.setFont(font_reg, 6.8)
        c.drawCentredString(px + prof_col_w / 2.0, sk_sub_y + 3.5, shape_bidi(pl_ar))

    cursor_y = sk_sub_y
    sk_row_h = 20.0
    skills_total_h = sk_row_h * len(TEMPLATE_SKILLS)
    skills_y = cursor_y - skills_total_h
    c.setFillColor(cream)
    c.rect(MARGIN_X, skills_y, lbl_col_w, skills_total_h, stroke=0, fill=1)
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, skills_y, CONTENT_W, skills_total_h, stroke=1, fill=0)

    skill_ratings = worker.get("skills_ratings") or {}
    yes_no = worker.get("skills_yes_no") or {}

    for r_idx, (sk_en, sk_ar) in enumerate(TEMPLATE_SKILLS):
        ry = cursor_y - (r_idx + 1) * sk_row_h
        if r_idx > 0:
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(MARGIN_X, ry + sk_row_h, MARGIN_X + CONTENT_W, ry + sk_row_h)

        _draw_bilingual_label(c, MARGIN_X + 8, ry + sk_row_h / 2.0, sk_en, sk_ar, font_reg, font_bold, gold, 7.8, 6.6)
        sel_lvl = _map_level_to_template(skill_ratings.get(sk_en, ""))
        if not sel_lvl:
            raw_yn = ""
            if sk_en in yes_no:
                raw_yn = yes_no[sk_en]
            elif sk_en == "Child Care" and "Children Care" in yes_no:
                raw_yn = yes_no["Children Care"]
            elif sk_en == "Newborn Care" and "Baby Sitting" in yes_no:
                raw_yn = yes_no["Baby Sitting"]
            elif sk_en == "Elderly Care" and "Disabled Care" in yes_no:
                raw_yn = yes_no["Disabled Care"]
            if raw_yn:
                sel_lvl = _map_level_to_template(raw_yn) or ("Expert" if str(raw_yn).upper() == "YES" else "Non")

        for c_idx, (pl_en, _) in enumerate(TEMPLATE_LEVELS):
            px = MARGIN_X + lbl_col_w + c_idx * prof_col_w
            c.setStrokeColor(gray_border)
            c.setLineWidth(0.5)
            c.line(px, skills_y, px, cursor_y)
            _draw_checkbox(c, px + prof_col_w / 2.0 - 4.25, ry + (sk_row_h - 8.5) / 2.0, 8.5, sel_lvl == pl_en, teal)

    cursor_y = skills_y - 10.0

    # 4. REMARKS (bottom of Page 2, never overflows to Page 3)
    _draw_section_bar(c, MARGIN_X, cursor_y - 20, CONTENT_W, 20.0, "REMARKS", "ملاحظات", teal, font_bold)
    remarks_top = cursor_y - 20.0
    remarks_h = max(44.0, remarks_top - min_bottom_y)
    remarks_y = remarks_top - remarks_h
    c.setStrokeColor(gold_border)
    c.setLineWidth(1.0)
    c.rect(MARGIN_X, remarks_y, CONTENT_W, remarks_h, stroke=1, fill=0)

    remarks_text = (worker.get("remarks") or worker.get("profile_summary") or "").strip()
    if remarks_text:
        inner_w = CONTENT_W - 16
        inner_h = remarks_h - 12
        chosen_size = 9.0
        lines: list[str] = []
        for sz in (9.0, 8.2, 7.5, 6.8, 6.2):
            candidate = shape_multiline(remarks_text, inner_w, font_reg, sz)
            line_h = sz * 1.35
            if len(candidate) * line_h <= inner_h or sz == 6.2:
                chosen_size = sz
                lines = candidate
                break

        line_h = chosen_size * 1.35
        max_lines = max(1, int(inner_h // line_h))
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1][:-3] + "..." if len(lines[-1]) > 3 else "..."

        c.setFont(font_reg, chosen_size)
        c.setFillColor(_hex(TEXT_DARK))
        ty = remarks_top - 14.0
        for line in lines:
            if ty < remarks_y + 4:
                break
            if has_arabic(remarks_text):
                c.drawRightString(MARGIN_X + CONTENT_W - 8, ty, line)
            else:
                c.drawString(MARGIN_X + 8, ty, line)
            ty -= line_h

    _draw_footer(c, 2, font_reg, gold)


def verify_pdf_two_a4_pages(pdf_path: Path) -> tuple[bool, int, str]:
    """Verify PDF opens, has exactly 2 pages, and both pages are A4."""
    if not pdf_path.exists():
        return False, 0, "Generated PDF file does not exist."
    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        return False, 0, f"Failed to open generated PDF: {exc}"

    try:
        count = len(doc)
        if count != 2:
            return False, count, f"Expected exactly 2 pages, got {count}."
        for idx, page in enumerate(doc, start=1):
            rect = page.rect
            if abs(rect.width - PAGE_W) > 3.0 or abs(rect.height - PAGE_H) > 3.0:
                return False, count, f"Page {idx} is not A4 ({rect.width:.1f} x {rect.height:.1f} pt)."
        return True, count, "OK"
    finally:
        doc.close()


def generate_worker_cv_pdf(worker: dict[str, Any], output_path: Path) -> Path:
    """Generate a strict 2-page A4 CV PDF matching Rawaes_Worker_CV_Template.pdf."""
    font_reg, font_bold = register_fonts()
    teal = _hex(PRIMARY_TEAL)
    gold = _hex(GOLD_ACCENT)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=A4)
    c.setTitle(f"Worker CV - {worker.get('full_name', '')}")
    c.setAuthor("Rawaes Recruitment")

    _draw_page_1(c, worker, font_reg, font_bold, teal, gold)
    c.showPage()
    _draw_page_2(c, worker, font_reg, font_bold, teal, gold)
    c.showPage()
    c.save()

    ok, count, msg = verify_pdf_two_a4_pages(output_path)
    if not ok:
        raise PDFGenerationError(f"PDF verification failed ({count} pages): {msg}")

    return output_path
