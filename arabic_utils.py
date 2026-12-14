"""Arabic font registration, reshaping, and bidirectional text utilities for ReportLab."""

from pathlib import Path
import re

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")
_FONTS_REGISTERED = False
FONT_REGULAR = "ElnaSans"
FONT_BOLD = "ElnaSans-Bold"

_FONT_CANDIDATES = [
    # Windows standard fonts with comprehensive Arabic + Latin glyphs
    (Path("C:/Windows/Fonts/tahoma.ttf"), Path("C:/Windows/Fonts/tahomabd.ttf")),
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
    (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
    # Linux / macOS fallbacks
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    (Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf"), Path("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf")),
]


def register_fonts() -> tuple[str, str]:
    """Register Unicode Arabic+Latin TTF fonts with ReportLab once."""
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return FONT_REGULAR, FONT_BOLD

    # Also check local assets/fonts if bundled
    local_fonts_dir = Path(__file__).resolve().parent / "assets" / "fonts"
    candidates = [
        (local_fonts_dir / "tahoma.ttf", local_fonts_dir / "tahomabd.ttf"),
        (local_fonts_dir / "arial.ttf", local_fonts_dir / "arialbd.ttf"),
        *_FONT_CANDIDATES,
    ]

    for reg_path, bold_path in candidates:
        if reg_path.exists():
            pdfmetrics.registerFont(TTFont(FONT_REGULAR, str(reg_path)))
            if bold_path.exists():
                pdfmetrics.registerFont(TTFont(FONT_BOLD, str(bold_path)))
            else:
                pdfmetrics.registerFont(TTFont(FONT_BOLD, str(reg_path)))
            _FONTS_REGISTERED = True
            return FONT_REGULAR, FONT_BOLD

    # Last-resort fallback to ReportLab built-in Helvetica (won't render Arabic)
    return "Helvetica", "Helvetica-Bold"


def has_arabic(text: str) -> bool:
    """Return True if text contains any Arabic script character."""
    return bool(text and _ARABIC_RE.search(text))


def shape_bidi(text: str) -> str:
    """Reshape Arabic characters and apply BiDi visual ordering for ReportLab."""
    if not text:
        return ""
    if not has_arabic(text):
        return text
    reshaped = arabic_reshaper.reshape(text)
    return get_display(reshaped)


def shape_multiline(text: str, max_width: float, font_name: str, font_size: float) -> list[str]:
    """Wrap logical lines to fit max_width, then shape each visual line for BiDi."""
    if not text:
        return []

    visual_lines: list[str] = []
    for raw_line in text.replace("\r\n", "\n").split("\n"):
        if not raw_line.strip():
            visual_lines.append("")
            continue
        words = raw_line.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip() if current else word
            # Measure width using shaped version so Arabic ligature widths are accurate
            measured_w = pdfmetrics.stringWidth(shape_bidi(candidate), font_name, font_size)
            if measured_w <= max_width or not current:
                current = candidate
            else:
                visual_lines.append(shape_bidi(current))
                current = word
        if current:
            visual_lines.append(shape_bidi(current))
    return visual_lines
