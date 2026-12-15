"""Configuration and client-specific bilingual constants for ELNA Digital Worker CV Generator."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"

# Brand & UI Identity
APP_BRAND_EN = "BISRAT TRAVEL AGENCY"
APP_BRAND_AR = "وكالة بسرات للسفريات"
APP_TITLE = "WORKER CV GENERATOR"
APP_SUBTITLE = "Create professional worker CV documents quickly and easily."

# Palette
PRIMARY_TEAL = "#0B4F4A"
GOLD_ACCENT = "#B8954A"
GOLD_BORDER = "#C5A059"
CREAM_BG = "#F9F5EB"
LIGHT_NEUTRAL = "#F4F6F6"
BORDER_GRAY = "#D5D8DC"
TEXT_DARK = "#1A1A1A"
TEXT_MUTED = "#5D6D7E"
WHITE = "#FFFFFF"

SUPPORTED_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_BYTES = 15 * 1024 * 1024  # 15 MB

CURRENCIES = ["SR", "SAR", "AED", "QAR", "KWD", "BHD", "OMR", "USD"]

LANGUAGE_PROFICIENCY_LEVELS = [
    {"en": "Excellent", "ar": "ممتاز"},
    {"en": "Very Good", "ar": "جيد جداً"},
    {"en": "Good", "ar": "جيد"},
    {"en": "Poor", "ar": "ضعيف"},
    {"en": "None", "ar": "لا يوجد"},
]

EDUCATION_LEVELS = [
    {"en": "Illiterate", "ar": "غير متعلم"},
    {"en": "Literate", "ar": "القراءة والكتابة"},
    {"en": "Primary School", "ar": "ابتدائي"},
    {"en": "High School", "ar": "ثانوي"},
    {"en": "Diploma", "ar": "دبلوم"},
    {"en": "University", "ar": "جامعي"},
]

# Required skills with proficiency rating selection
SKILL_LEVELS = ["Expert", "Advanced", "Intermediate", "Beginner", "Non"]

REQUIRED_SKILLS = [
    {"en": "Baby Sitting", "ar": "رعاية الرضع"},
    {"en": "Disabled Care", "ar": "رعاية ذوي الاحتياجات"},
    {"en": "Ironing", "ar": "الكوي"},
    {"en": "Children Care", "ar": "العناية بالأطفال"},
    {"en": "Cleaning", "ar": "التنظيف"},
    {"en": "Cooking", "ar": "الطبخ"},
    {"en": "Tutoring", "ar": "التدريس"},
    {"en": "Washing", "ar": "الغسيل"},
    {"en": "Arabic Cooking", "ar": "الطبخ العربي"},
    {"en": "Sewing", "ar": "الخياطة"},
]

# Modular Physical & Status fields (easily extensible without redesign)
PHYSICAL_STATUS_FIELDS = [
    {"key": "marital_status", "en": "Marital Status", "ar": "الحالة الاجتماعية", "type": "select", "options": ["", "Single", "Married", "Divorced", "Widowed"]},
    {"key": "num_children", "en": "No. of Children", "ar": "عدد الأطفال", "type": "text", "placeholder": "e.g. 0"},
    {"key": "height_cm", "en": "Height (cm)", "ar": "الطول (سم)", "type": "text", "placeholder": "e.g. 163"},
    {"key": "weight_kg", "en": "Weight (kg)", "ar": "الوزن (كجم)", "type": "text", "placeholder": "e.g. 55"},
]

PDF_BRANDING = {
    "office_name_en": APP_BRAND_EN,
    "office_name_ar": APP_BRAND_AR,
    "form_title_en": "WORKER CV FORM",
    "form_title_ar": "نموذج السيرة الذاتية للعاملة",
    "primary_color": PRIMARY_TEAL,
    "accent_color": GOLD_ACCENT,
}
