"""Bisrat Travel Agency — Single-page Worker CV PDF Generator with Light/Dark Mode."""

import base64
from pathlib import Path
import streamlit as st

from config import APP_BRAND_EN, APP_SUBTITLE, APP_TITLE, ASSETS_DIR
from views.default_settings import render_default_settings_tab
from views.worker_form import render_batch_excel, render_cv_form, render_history_tab

st.set_page_config(
    page_title="Bisrat Travel Agency — Worker CV Generator",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="collapsed",
)


def _inject_theme_css(dark_mode: bool) -> None:
    if dark_mode:
        vars_css = """
        :root {
            --bg-main: #0B1120;
            --bg-card: #161F30;
            --bg-card-alt: #1E293B;
            --bg-input: #0F172A;
            --text-main: #F8FAFC;
            --text-muted: #CBD5E1;
            --border-color: #2A364B;
            --gold: #E2B857;
            --teal: #2DD4BF;
            --teal-dark: #0F766E;
            --card-shadow-hover: 0 10px 28px rgba(0, 0, 0, 0.50);
            --alert-info-bg: rgba(56, 189, 248, 0.16);
            --alert-info-border: rgba(56, 189, 248, 0.45);
            --alert-ok-bg: rgba(16, 185, 129, 0.18);
            --alert-ok-border: rgba(16, 185, 129, 0.50);
            --alert-warn-bg: rgba(245, 158, 11, 0.20);
            --alert-warn-border: rgba(245, 158, 11, 0.55);
            --alert-err-bg: rgba(239, 68, 68, 0.20);
            --alert-err-border: rgba(239, 68, 68, 0.55);
            --alert-text: #F8FAFC;
            --filled-bg: #102B26;
            --missing-bg: #2E161D;
        }
        """
    else:
        vars_css = """
        :root {
            --bg-main: #F8FAFC;
            --bg-card: #FFFFFF;
            --bg-card-alt: #F9F5EB;
            --bg-input: #FFFFFF;
            --text-main: #0F172A;
            --text-muted: #475569;
            --border-color: #E2E8F0;
            --gold: #B8954A;
            --teal: #0B4F4A;
            --teal-dark: #083D39;
            --card-shadow-hover: 0 10px 26px rgba(15, 23, 42, 0.09);
            --alert-info-bg: #EFF6FF;
            --alert-info-border: #BFDBFE;
            --alert-ok-bg: #ECFDF5;
            --alert-ok-border: #A7F3D0;
            --alert-warn-bg: #FFFBEB;
            --alert-warn-border: #FDE68A;
            --alert-err-bg: #FEF2F2;
            --alert-err-border: #FECACA;
            --alert-text: #0F172A;
            --filled-bg: #ECFDF5;
            --missing-bg: #FEF2F2;
        }
        """

    st.markdown(
        f"""
        <style>
        {vars_css}

        /* Hide Streamlit Deploy button and File-Change status banner; keep 3-dot menu */
        [data-testid="stAppDeployButton"],
        .stDeployButton,
        [data-testid="stStatusWidget"] {{
            display: none !important;
            visibility: hidden !important;
        }}
        header[data-testid="stHeader"] {{
            background-color: transparent !important;
            height: 2.6rem !important;
        }}
        .block-container {{
            padding-top: 2.2rem !important;
            padding-bottom: 2rem !important;
        }}

        html, body, .stApp, [data-testid="stAppViewContainer"] {{
            font-family: 'Plus Jakarta Sans', 'Cairo', system-ui, -apple-system, sans-serif !important;
            background-color: var(--bg-main) !important;
            color: var(--text-main) !important;
        }}

        /* Ensure all text elements respect theme */
        p, span, label, small, h1, h2, h3, h4,
        [data-testid="stCaptionContainer"],
        [data-testid="stWidgetLabel"],
        [data-testid="stMarkdownContainer"] p {{
            color: var(--text-main) !important;
        }}
        [data-testid="stCaptionContainer"] p,
        .hero-sub {{
            color: var(--text-muted) !important;
        }}
        code {{
            background-color: var(--bg-card-alt) !important;
            color: var(--teal) !important;
            padding: 1px 6px !important;
            border-radius: 4px !important;
            border: 1px solid var(--border-color) !important;
        }}

        /* Alerts (Info, Success, Warning, Error) — single clean border in both Light & Dark Mode */
        div[data-testid="stAlert"] {{
            background-color: var(--alert-info-bg) !important;
            border: 1px solid var(--alert-info-border) !important;
            border-radius: 10px !important;
            color: var(--alert-text) !important;
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) {{
            background-color: var(--alert-ok-bg) !important;
            border: 1px solid var(--alert-ok-border) !important;
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) {{
            background-color: var(--alert-warn-bg) !important;
            border: 1px solid var(--alert-warn-border) !important;
        }}
        div[data-testid="stAlert"]:has([data-testid="stAlertContentError"]) {{
            background-color: var(--alert-err-bg) !important;
            border: 1px solid var(--alert-err-border) !important;
        }}
        div[data-testid="stAlert"] div,
        div[data-testid="stAlert"] [role="alert"],
        div[data-testid="stAlert"] [data-testid="stAlertContainer"] {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
        }}
        div[data-testid="stAlert"] * {{
            color: var(--alert-text) !important;
        }}
        [data-testid="stTooltipContent"],
        [data-baseweb="tooltip"],
        [role="tooltip"] {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
            border: 1px solid var(--border-color) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stTooltipContent"] *,
        [data-baseweb="tooltip"] *,
        [role="tooltip"] * {{
            background-color: transparent !important;
            color: var(--text-main) !important;
        }}

        .hero-banner {{
            background: transparent;
            padding: 6px 0 12px 0;
            margin-bottom: 4px;
        }}
        .hero-logo-wrap {{
            display: flex;
            justify-content: flex-end;
            align-items: center;
        }}
        .hero-logo {{
            height: 74px;
            width: auto;
            object-fit: contain;
            flex-shrink: 0;
        }}
        .hero-logo-dark-wrap {{
            background: rgba(255, 255, 255, 0.92);
            border-radius: 10px;
            padding: 6px 12px;
            display: inline-flex;
            align-items: center;
        }}
        .header-divider {{
            border-bottom: 1px solid var(--border-color);
            margin-bottom: 12px;
        }}

        /* Pill Switch Style for Dark/Light Mode Toggle with smooth slide animation */
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"],
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"] > div.stButton {{
            width: 100% !important;
            display: flex !important;
            justify-content: flex-end !important;
        }}
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"] button {{
            position: relative !important;
            width: 64px !important;
            min-width: 64px !important;
            height: 32px !important;
            min-height: 32px !important;
            padding: 0 !important;
            margin-left: auto !important;
            border-radius: 999px !important;
            background-color: {"#0F766E" if dark_mode else "#E2E8F0"} !important;
            border: 1px solid {"#2DD4BF" if dark_mode else "#CBD5E1"} !important;
            box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.18) !important;
            transition: background-color 0.28s ease, border-color 0.28s ease !important;
        }}
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"] button div[data-testid="stMarkdownContainer"] {{
            position: absolute !important;
            top: 3px !important;
            left: {"34px" if dark_mode else "4px"} !important;
            width: 24px !important;
            height: 24px !important;
            border-radius: 50% !important;
            background-color: {"#0B1120" if dark_mode else "#FFFFFF"} !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            box-shadow: 0 1px 4px rgba(0, 0, 0, 0.25) !important;
            transition: left 0.28s cubic-bezier(0.4, 0, 0.2, 1), background-color 0.28s ease !important;
        }}
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"] button:active div[data-testid="stMarkdownContainer"] {{
            left: 19px !important;
        }}
        div[data-testid="stElementContainer"]:has(.theme-switch-anchor) + div[data-testid="stElementContainer"] button p {{
            margin: 0 !important;
            font-size: 13px !important;
            line-height: 1 !important;
        }}
        .hero-brand {{
            color: var(--gold) !important;
            font-weight: 800;
            font-size: 0.8rem;
            letter-spacing: 2.2px;
            text-transform: uppercase;
            margin-bottom: 2px;
        }}
        .hero-title {{
            color: var(--text-main) !important;
            font-weight: 800;
            font-size: 1.85rem;
            margin: 0 0 4px 0;
            letter-spacing: -0.5px;
        }}
        .hero-sub {{
            font-size: 0.92rem;
            margin: 0;
        }}

        /* Sticky completion bar (locked fixed height so cards below never jump) */
        .progress-card {{
            box-sizing: border-box;
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            padding: 8px 14px;
            width: 100%;
            max-width: 100%;
            height: 88px;
            min-height: 88px;
            max-height: 88px;
            overflow: hidden;
            margin: 0 0 12px 0 !important;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06);
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) div[data-testid="stElementContainer"]:has(.sticky-progress) {{
            margin-bottom: 8px !important;
        }}
        .progress-card:hover {{
            box-shadow: var(--card-shadow-hover);
        }}

        /* Sticky left column (Progress + Passport + Photos) locked on desktop only */
        @media (min-width: 769px) {{
            div[data-testid="stColumn"]:has(.sticky-left-col) {{
                position: sticky !important;
                top: 2.9rem !important;
                align-self: flex-start !important;
                overflow: visible !important;
            }}
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stVerticalBlock"] {{
            gap: 0.42rem !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) h4 {{
            font-size: 0.95rem !important;
            margin: 0.1rem 0 0.2rem 0 !important;
            line-height: 1.2 !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stFileUploader"] label {{
            font-size: 0.78rem !important;
            min-height: 0 !important;
            margin-bottom: 0.15rem !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stFileUploaderDropzone"] {{
            padding: 0.35rem 0.55rem !important;
            min-height: 0 !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stFileUploaderDropzoneInstructions"] {{
            display: none !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stFileUploaderDropzone"] button {{
            padding: 0.2rem 0.55rem !important;
            font-size: 0.76rem !important;
            min-height: 1.7rem !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stFileUploaderFile"] {{
            padding: 0.15rem 0.4rem !important;
            font-size: 0.76rem !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) .stButton > button {{
            padding: 0.24rem 0.55rem !important;
            font-size: 0.78rem !important;
            min-height: 1.85rem !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stAlert"] {{
            padding: 0.35rem 0.6rem !important;
            font-size: 0.76rem !important;
            margin: 0.15rem 0 !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stImage"] img {{
            max-height: 260px !important;
            width: 100% !important;
            object-fit: contain !important;
            margin: 0 auto !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stElementToolbar"],
        div[data-testid="stColumn"]:has(.sticky-left-col) button[data-testid="StyledFullScreenButton"],
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stImage"] button[aria-label*="fullscreen" i],
        div[data-testid="stColumn"]:has(.sticky-left-col) [data-testid="stImage"] button[title*="fullscreen" i] {{
            display: none !important;
            pointer-events: none !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) .mini-thumb-row {{
            padding: 3px 6px !important;
            margin: 2px 0 !important;
            gap: 6px !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) .mini-thumb-img {{
            width: 22px !important;
            height: 22px !important;
        }}
        div[data-testid="stColumn"]:has(.sticky-left-col) .mini-thumb-meta {{
            font-size: 0.74rem !important;
        }}

        /* Bordered cards on left column & expanders */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--bg-card) !important;
            border: 1px solid var(--border-color) !important;
            border-radius: 12px !important;
            transition: box-shadow 0.25s ease !important;
        }}
        div[data-testid="stVerticalBlockBorderWrapper"]:hover {{
            box-shadow: var(--card-shadow-hover) !important;
        }}
        .progress-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 8px;
        }}
        .progress-title {{
            font-weight: 600;
            font-size: 0.88rem;
            color: var(--text-muted) !important;
        }}
        .progress-pct {{
            font-weight: 700;
            font-size: 0.85rem;
            color: #16A34A !important;
        }}
        .progress-track {{
            width: 100%;
            height: 7px;
            background: var(--border-color);
            border-radius: 999px;
            overflow: hidden;
        }}
        .progress-fill {{
            height: 100%;
            border-radius: 999px;
            background: linear-gradient(90deg, #16A34A, #22C55E);
            transition: width 0.45s cubic-bezier(0.4, 0, 0.2, 1) !important;
        }}

        /* Bold Start New Applicant button above progress with hover color change */
        div[data-testid="stElementContainer"]:has(.start-new-anchor) {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button,
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button p,
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button span,
        .start-new-wrap button,
        .start-new-wrap button p {{
            background-color: var(--gold) !important;
            color: #0B1120 !important;
            font-weight: 800 !important;
            border-color: var(--gold) !important;
            transition: background-color 0.22s ease, color 0.22s ease, transform 0.15s ease !important;
        }}
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button:hover,
        .start-new-wrap button:hover {{
            background-color: var(--teal-dark) !important;
            color: #FFFFFF !important;
            border-color: var(--teal) !important;
        }}
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button:hover p,
        div[data-testid="stElementContainer"]:has(.start-new-anchor) + div[data-testid="stElementContainer"] button:hover span {{
            background-color: transparent !important;
            color: #FFFFFF !important;
        }}

        /* Bold Read Passport & Auto-Fill button */
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button,
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button p,
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button span {{
            background-color: var(--teal-dark) !important;
            color: #FFFFFF !important;
            font-weight: 800 !important;
            border-color: var(--teal) !important;
        }}
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button:hover {{
            background-color: var(--teal) !important;
            color: #0B1120 !important;
        }}
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button:hover p,
        div[data-testid="stElementContainer"]:has(.ocr-btn-anchor) + div[data-testid="stElementContainer"] button:hover span {{
            background-color: transparent !important;
            color: #0B1120 !important;
        }}

        /* Red Delete / Delete All buttons */
        div[data-testid="stElementContainer"]:has(.danger-btn-anchor) {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        div[data-testid="stElementContainer"]:has(.danger-btn-anchor) + div[data-testid="stElementContainer"] button,
        div[data-testid="stElementContainer"]:has(.danger-btn-anchor) + div[data-testid="stElementContainer"] button p,
        div[data-testid="stElementContainer"]:has(.danger-btn-anchor) + div[data-testid="stElementContainer"] button span {{
            background-color: #DC2626 !important;
            color: #FFFFFF !important;
            font-weight: 700 !important;
            border-color: #B91C1C !important;
        }}
        div[data-testid="stElementContainer"]:has(.danger-btn-anchor) + div[data-testid="stElementContainer"] button:hover {{
            background-color: #B91C1C !important;
            border-color: #991B1B !important;
        }}

        /* Cards / Expanders: smooth background shadow on hover, subtle steady border */
        div[data-testid="stExpander"],
        div[data-testid="stExpander"] details,
        div[data-testid="stExpander"] summary {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
        }}
        div[data-testid="stExpander"] {{
            position: relative !important;
            border: 1px solid var(--border-color) !important;
            border-radius: 12px !important;
            box-shadow: 0 2px 8px rgba(0,0,0,0.03);
            transition: box-shadow 0.25s ease, transform 0.2s ease;
            margin-bottom: 12px;
        }}
        div[data-testid="stExpander"]:hover {{
            box-shadow: var(--card-shadow-hover) !important;
            border-color: var(--border-color) !important;
        }}
        div[data-testid="stExpander"] summary p {{
            color: var(--text-main) !important;
            font-weight: 700 !important;
        }}

        /* Inputs, Selects (Baseweb + React Aria) & Popover Menus in Light & Dark Mode */
        .stTextInput div[data-baseweb="input"],
        .stTextInput div[data-baseweb="base-input"],
        .stTextInput input,
        .stTextArea div[data-baseweb="textarea"],
        .stTextArea div[data-baseweb="base-input"],
        .stTextArea textarea,
        div[data-baseweb="select"] > div,
        div[data-baseweb="select"] > div > div,
        [data-testid="stSelectbox"] [role="group"],
        [data-testid="stSelectbox"] [role="combobox"],
        [data-testid="stSelectbox"] input,
        [data-testid="stSelectbox"] button[aria-label="Open"] {{
            background-color: var(--bg-input) !important;
            color: var(--text-main) !important;
            border-color: var(--border-color) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stSelectbox"] button[aria-label="Open"] {{
            border-top-left-radius: 0 !important;
            border-bottom-left-radius: 0 !important;
        }}
        [data-testid="stSelectbox"] input::placeholder {{
            color: var(--text-muted) !important;
            opacity: 0.85 !important;
        }}
        div[data-baseweb="select"] span,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] div,
        [data-testid="stSelectbox"] span {{
            color: var(--text-main) !important;
        }}

        /* Fade green for filled inputs & fade red for missing inputs on Generate CV */
        .stTextInput .field-filled-input,
        .stTextInput input.field-filled-input,
        .stTextArea .field-filled-input,
        .stTextArea textarea.field-filled-input,
        .stSelectbox .field-filled-input,
        .stSelectbox .field-filled-input > div,
        [data-testid="stSelectbox"] [role="group"].field-filled-input,
        [data-testid="stSelectbox"] [role="group"].field-filled-input input,
        [data-testid="stSelectbox"] [role="group"].field-filled-input button,
        .field-filled-input {{
            background-color: var(--filled-bg) !important;
            border-color: rgba(16, 185, 129, 0.65) !important;
            color: var(--text-main) !important;
            transition: background-color 0.25s ease, border-color 0.25s ease !important;
        }}
        .stTextInput .field-missing-input,
        .stTextInput input.field-missing-input,
        .stTextArea .field-missing-input,
        .stTextArea textarea.field-missing-input,
        .stSelectbox .field-missing-input,
        .stSelectbox .field-missing-input > div,
        [data-testid="stSelectbox"] [role="group"].field-missing-input,
        [data-testid="stSelectbox"] [role="group"].field-missing-input input,
        [data-testid="stSelectbox"] [role="group"].field-missing-input button,
        .field-missing-input {{
            background-color: var(--missing-bg) !important;
            border-color: rgba(239, 68, 68, 0.72) !important;
            color: var(--text-main) !important;
            transition: background-color 0.25s ease, border-color 0.25s ease !important;
        }}
        [data-baseweb="popover"],
        [data-baseweb="menu"],
        [role="listbox"] {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
            border-color: var(--border-color) !important;
        }}
        [data-baseweb="menu"] li,
        [role="listbox"] [role="option"] {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
        }}
        [data-baseweb="menu"] li:hover,
        [data-baseweb="menu"] li[aria-selected="true"],
        [role="listbox"] [role="option"]:hover,
        [role="listbox"] [role="option"][aria-selected="true"],
        [role="listbox"] [role="option"][data-focused="true"] {{
            background-color: var(--bg-card-alt) !important;
            color: var(--teal) !important;
        }}
        [data-baseweb="tag"],
        [data-baseweb="tag"] span,
        [data-baseweb="tag"] svg {{
            background-color: var(--teal-dark) !important;
            color: #FFFFFF !important;
            fill: #FFFFFF !important;
        }}
        [data-testid="stExpander"] summary svg,
        [data-testid="stSelectbox"] svg,
        [data-testid="stFileUploaderFile"] *,
        [data-testid="stFileUploaderFile"] svg {{
            color: var(--text-main) !important;
            fill: currentColor !important;
        }}
        .stTextInput input::placeholder, .stTextArea textarea::placeholder {{
            color: var(--text-muted) !important;
            opacity: 0.78 !important;
        }}
        [data-testid="stFileUploaderDropzone"] {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
            border: 1px dashed var(--border-color) !important;
            border-radius: 10px !important;
            transition: box-shadow 0.25s ease, background-color 0.25s ease, border-color 0.25s ease;
        }}
        [data-testid="stFileUploaderDropzone"].field-filled-input {{
            background-color: rgba(16, 185, 129, 0.14) !important;
            border: 1px dashed rgba(16, 185, 129, 0.65) !important;
        }}
        [data-testid="stFileUploaderDropzone"].field-missing-input {{
            background-color: rgba(239, 68, 68, 0.12) !important;
            border: 1px dashed rgba(239, 68, 68, 0.78) !important;
        }}
        [data-testid="stFileUploaderDropzone"]:hover {{
            box-shadow: var(--card-shadow-hover) !important;
        }}
        [data-testid="stFileUploaderDropzone"] small,
        [data-testid="stFileUploaderDropzone"] span {{
            color: var(--text-muted) !important;
        }}
        [data-testid="stFileUploaderDropzone"] button {{
            background-color: var(--bg-card-alt) !important;
            color: var(--text-main) !important;
            border: 1px solid var(--border-color) !important;
        }}

        /* Buttons */
        .stButton > button,
        .stDownloadButton > button {{
            background-color: var(--bg-card) !important;
            color: var(--text-main) !important;
            border: 1px solid var(--border-color) !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            transition: box-shadow 0.2s ease, background-color 0.2s ease !important;
        }}
        .stButton > button:hover,
        .stDownloadButton > button:hover {{
            box-shadow: var(--card-shadow-hover);
        }}
        .stButton > button:disabled,
        .stDownloadButton > button:disabled {{
            background-color: var(--bg-card-alt) !important;
            color: var(--text-muted) !important;
            opacity: 0.65 !important;
        }}
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"] {{
            background-color: var(--teal-dark) !important;
            color: #FFFFFF !important;
            border: 1px solid var(--teal) !important;
        }}
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] span,
        .stDownloadButton > button[kind="primary"] p,
        .stDownloadButton > button[kind="primary"] span {{
            color: #FFFFFF !important;
        }}

        /* Minimized photo thumbnail row */
        .mini-thumb-row {{
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 6px 10px;
            background: var(--bg-card);
            border: 1px solid var(--border-color);
            border-radius: 8px;
            margin-top: 4px;
            margin-bottom: 6px;
            transition: box-shadow 0.2s ease;
        }}
        .mini-thumb-row:hover {{
            box-shadow: var(--card-shadow-hover);
        }}
        .mini-thumb-img {{
            width: 40px;
            height: 40px;
            object-fit: cover;
            border-radius: 6px;
            border: 1px solid var(--border-color);
            transition: transform 0.2s ease;
        }}
        .mini-thumb-row:hover .mini-thumb-img {{
            transform: scale(1.12);
        }}
        .mini-thumb-meta {{
            font-size: 0.82rem;
            color: var(--text-muted) !important;
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
        }}

        /* Circular SVG OCR progress indicator */
        .ocr-ring-box {{
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 10px 14px;
            background: var(--bg-card-alt);
            border: 1px solid var(--border-color);
            border-radius: 10px;
            margin-top: 6px;
            margin-bottom: 6px;
        }}
        .ocr-ring-msg {{
            font-size: 0.85rem;
            font-weight: 600;
            color: var(--text-main) !important;
        }}
        .ocr-ring-sub {{
            font-size: 0.76rem;
            color: var(--text-muted) !important;
        }}

        /* Full-screen blurred circular progress overlay for PDF generation */
        .pdf-blur-overlay {{
            position: fixed;
            inset: 0;
            z-index: 99999;
            background: rgba(15, 23, 42, 0.45);
            backdrop-filter: blur(8px);
            -webkit-backdrop-filter: blur(8px);
            display: flex;
            align-items: center;
            justify-content: center;
        }}
        .pdf-blur-modal {{
            background: var(--bg-card);
            border: 1px solid var(--gold);
            border-radius: 18px;
            padding: 32px 42px;
            text-align: center;
            box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35);
            min-width: 280px;
        }}
        .pdf-blur-title {{
            margin-top: 14px;
            font-weight: 800;
            font-size: 1.05rem;
            color: var(--text-main) !important;
        }}
        .pdf-blur-sub {{
            margin-top: 4px;
            font-size: 0.85rem;
            color: var(--text-muted) !important;
        }}

        /* Top Navigation Tabs (stateful radio styled as clean underline tabs) */
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) > div[role="radiogroup"] {{
            display: flex !important;
            gap: 22px !important;
            border-bottom: 1px solid var(--border-color) !important;
            padding-bottom: 4px !important;
            margin-bottom: 8px !important;
        }}
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) label > div:first-of-type > div:first-child:not([data-testid="stMarkdownContainer"]),
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) input[type="radio"] {{
            display: none !important;
        }}
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) label {{
            padding: 6px 4px !important;
            margin: 0 !important;
            cursor: pointer !important;
            border-bottom: 2px solid transparent !important;
            transition: border-color 0.2s ease, color 0.2s ease !important;
        }}
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) label p {{
            font-weight: 600 !important;
            font-size: 0.92rem !important;
            color: var(--text-muted) !important;
        }}
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) label:has(input:checked) {{
            border-bottom: 2px solid var(--teal) !important;
        }}
        div[data-testid="stRadio"]:has([aria-label="Navigation"]) label:has(input:checked) p {{
            color: var(--teal) !important;
            font-weight: 700 !important;
        }}

        /* Generate CV button hover color change */
        div[data-testid="stElementContainer"]:has(.gen-cv-anchor) {{
            display: none !important;
            margin: 0 !important;
            padding: 0 !important;
        }}
        div[data-testid="stElementContainer"]:has(.gen-cv-anchor) + div[data-testid="stElementContainer"] button {{
            transition: background-color 0.2s ease, color 0.2s ease, border-color 0.2s ease !important;
        }}
        div[data-testid="stElementContainer"]:has(.gen-cv-anchor) + div[data-testid="stElementContainer"] button:hover {{
            background-color: var(--gold) !important;
            color: #0B1120 !important;
            border-color: var(--gold) !important;
        }}
        div[data-testid="stElementContainer"]:has(.gen-cv-anchor) + div[data-testid="stElementContainer"] button:hover p,
        div[data-testid="stElementContainer"]:has(.gen-cv-anchor) + div[data-testid="stElementContainer"] button:hover span {{
            color: #0B1120 !important;
        }}

        @media (max-width: 768px) {{
            .block-container {{
                padding-left: 0.75rem !important;
                padding-right: 0.75rem !important;
                padding-top: 1.5rem !important;
            }}
            .hero-title {{ font-size: 1.35rem; }}
            .hero-logo {{ height: 48px !important; }}
            .hero-logo-wrap {{ justify-content: flex-start !important; margin-top: 6px; }}
            div[data-testid="stRadio"]:has([aria-label="Navigation"]) > div[role="radiogroup"] {{
                flex-wrap: wrap !important;
                gap: 12px !important;
            }}
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _get_header_logo_b64() -> str:
    for p in (
        Path(__file__).resolve().parent / "assets" / "header_logo_transparent.png",
        ASSETS_DIR / "header_logo_transparent.png",
    ):
        if p.exists():
            return base64.b64encode(p.read_bytes()).decode("ascii")
    return ""


def main() -> None:
    if "dark_mode" not in st.session_state:
        st.session_state["dark_mode"] = False

    _inject_theme_css(st.session_state["dark_mode"])

    logo_b64 = _get_header_logo_b64()
    logo_html = ""
    if logo_b64:
        img_tag = f'<img class="hero-logo" src="data:image/png;base64,{logo_b64}" alt="Rawaes Recruitment logo" />'
        if st.session_state["dark_mode"]:
            logo_html = f'<div class="hero-logo-dark-wrap">{img_tag}</div>'
        else:
            logo_html = img_tag

    h_col, l_col = st.columns([3.9, 1.5], vertical_alignment="center")
    with h_col:
        st.markdown(
            f"""
            <div class="hero-banner">
                <div class="hero-brand">{APP_BRAND_EN}</div>
                <h1 class="hero-title">{APP_TITLE}</h1>
                <p class="hero-sub">{APP_SUBTITLE}</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with l_col:
        if logo_html:
            st.markdown(f'<div class="hero-logo-wrap">{logo_html}</div>', unsafe_allow_html=True)
    st.markdown('<div class="header-divider"></div>', unsafe_allow_html=True)

    nav_tabs = ["Single applicant", "Batch (Excel)", "History", "Default Settings"]
    pending_tab = st.session_state.pop("_pending_nav_tab", None)
    if pending_tab in nav_tabs:
        st.session_state["active_nav_tab"] = pending_tab
    if "active_nav_tab" not in st.session_state or st.session_state["active_nav_tab"] not in nav_tabs:
        st.session_state["active_nav_tab"] = "Single applicant"

    nav_col, sw_col = st.columns([4.4, 1.0], vertical_alignment="center")
    with nav_col:
        active_tab = st.radio(
            "Navigation",
            nav_tabs,
            horizontal=True,
            label_visibility="collapsed",
            key="active_nav_tab",
        )
    with sw_col:
        st.markdown('<div class="theme-switch-anchor"></div>', unsafe_allow_html=True)
        toggle_lbl = "☀️" if st.session_state["dark_mode"] else "🌙"
        toggle_help = "Switch to Light Mode" if st.session_state["dark_mode"] else "Switch to Dark Mode"
        if st.button(toggle_lbl, help=toggle_help, key="theme_toggle_btn"):
            st.session_state["dark_mode"] = not st.session_state["dark_mode"]
            st.rerun()
    if active_tab == "Single applicant":
        render_cv_form()
    elif active_tab == "Batch (Excel)":
        render_batch_excel()
    elif active_tab == "History":
        render_history_tab()
    else:
        render_default_settings_tab()


if __name__ == "__main__":
    main()
