"""Single-page 1->2->3 Worker CV Form with sticky left photo cards, working Remove, and OCR widget sync."""

import base64
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import time
from typing import Any
import uuid
import zipfile

import openpyxl
from PIL import Image
import streamlit as st
import streamlit.components.v1 as components

from config import (
    BASE_DIR,
    CURRENCIES,
    EDUCATION_LEVELS,
    LANGUAGE_PROFICIENCY_LEVELS,
    PHYSICAL_STATUS_FIELDS,
    REQUIRED_SKILLS,
    SKILL_LEVELS,
)
from image_utils import (
    ImageValidationError,
    cleanup_session_temp_dir,
    create_session_temp_dir,
    save_temp_worker_image,
    validate_image_bytes,
)
from ocr_utils import extract_passport_smart, load_passport_image
from pdf_engine import PDFGenerationError, generate_worker_cv_pdf
from pdf_preview import render_pdf_preview_ui
from settings_store import load_default_settings

RELIGION_OPTIONS = ["", "MUSLIM", "CHRISTIAN"]
NATIONALITY_OPTIONS = [
    "", "ETHIOPIAN", "KENYAN", "UGANDAN", "FILIPINO", "INDONESIAN",
    "SRI LANKAN", "INDIAN", "BANGLADESHI", "NEPALESE", "ERITREAN", "SUDANESE", "Other...",
]
POSITION_OPTIONS = [
    "", "HOUSE MAID", "HOUSEKEEPER", "HOME NANNY", "COOK",
    "CAREGIVER", "PRIVATE DRIVER", "PRIVATE TEACHER", "CLEANER", "BABY SITTER", "Other...",
]
COUNTRY_OPTIONS = [
    "", "SAUDI ARABIA", "UAE", "QATAR", "KUWAIT",
    "BAHRAIN", "OMAN", "JORDAN", "LEBANON", "Other...",
]


def _default_draft() -> dict[str, Any]:
    defaults = load_default_settings()
    raw_skills = defaults.get("skills_yes_no", {})
    valid_lvls = {lvl.lower(): lvl for lvl in SKILL_LEVELS}
    skills = {}
    for sk in REQUIRED_SKILLS:
        rv = str(raw_skills.get(sk["en"], "Non") or "Non").strip()
        if rv.upper() == "YES":
            skills[sk["en"]] = "Expert"
        elif rv.upper() == "NO":
            skills[sk["en"]] = "Non"
        else:
            skills[sk["en"]] = valid_lvls.get(rv.lower(), "Non")
    return {
        "full_name": "",
        "output_filename": "",
        "_filename_edited": False,
        "salary": defaults.get("salary", ""),
        "currency": defaults.get("currency", CURRENCIES[0]),
        "contact_number": "+251",
        "position": defaults.get("position", ""),
        "preferred_country": defaults.get("preferred_country", ""),
        "face_photo_path": "",
        "full_body_photo_path": "",
        "passport_photo_path": "",
        "_pending_uploads": {},
        "_ocr_suggestions": None,
        "passport_no": "",
        "passport_issue_date": "",
        "passport_expiry_date": "",
        "place_of_issue": "",
        "english_proficiency": defaults.get("english_proficiency", "Good"),
        "arabic_proficiency": defaults.get("arabic_proficiency", "Poor"),
        "amharic_proficiency": defaults.get("amharic_proficiency", ""),
        "oromifa_proficiency": defaults.get("oromifa_proficiency", ""),
        "education_level": defaults.get("education_level", "High School"),
        "first_time": bool(defaults.get("first_time", False)),
        "previous_employment": [{"country": "", "position": "", "from_date": "", "to_date": ""}],
        "nationality": defaults.get("nationality", ""),
        "date_of_birth": "",
        "living_town": defaults.get("living_town", ""),
        "religion": defaults.get("religion", ""),
        "place_of_birth": defaults.get("place_of_birth", ""),
        "physical_status": {f["key"]: "" for f in PHYSICAL_STATUS_FIELDS},
        "skills_yes_no": skills,
        "profile_summary": defaults.get("profile_summary", ""),
    }


def sync_untouched_draft_with_defaults() -> None:
    """Refresh cv_draft with newly saved defaults ONLY if no worker-specific data has been entered."""
    draft = st.session_state.get("cv_draft")
    if not isinstance(draft, dict):
        return
    has_worker_data = any([
        bool((draft.get("full_name") or "").strip()),
        bool((draft.get("date_of_birth") or "").strip()),
        bool((draft.get("contact_number") or "").strip()),
        bool((draft.get("passport_no") or "").strip()),
        bool((draft.get("passport_issue_date") or "").strip()),
        bool((draft.get("passport_expiry_date") or "").strip()),
        bool((draft.get("place_of_issue") or "").strip()),
        bool(draft.get("face_photo_path")),
        bool(draft.get("full_body_photo_path")),
        bool(draft.get("passport_photo_path")),
        bool(draft.get("_pending_uploads")),
        bool(draft.get("_history_id")),
    ])
    if has_worker_data:
        return
    st.session_state["cv_draft"] = _default_draft()
    st.session_state["form_reset_ver"] = st.session_state.get("form_reset_ver", 0) + 1
    for k in list(st.session_state.keys()):
        if k.startswith(("pos_", "nat_", "rel_", "cnt_", "phys_", "sk_", "emp_")):
            st.session_state.pop(k, None)


def get_session_tmp_dir() -> Path:
    if "session_tmp_dir" not in st.session_state or not Path(st.session_state["session_tmp_dir"]).exists():
        st.session_state["session_tmp_dir"] = str(create_session_temp_dir())
    return Path(st.session_state["session_tmp_dir"])


HISTORY_DIR = BASE_DIR / "data" / "history_pdfs"
HISTORY_FILE = BASE_DIR / "data" / "history.json"


def _load_history() -> list[dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_to_history(draft: dict[str, Any], pdf_src: Path) -> None:
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    items = _load_history()

    hist_id = draft.get("_history_id") or uuid.uuid4().hex[:10]
    dest_pdf = HISTORY_DIR / f"{hist_id}.pdf"
    dest_pdf.write_bytes(pdf_src.read_bytes())

    clean_draft = {k: v for k, v in draft.items() if not k.startswith("_")}
    clean_draft["_history_id"] = hist_id

    # Persist uploaded photos & passport scan so History -> Edit never loses them
    media_dir = HISTORY_DIR / hist_id
    media_dir.mkdir(parents=True, exist_ok=True)
    for role, path_key in [
        ("face", "face_photo_path"),
        ("full_body", "full_body_photo_path"),
        ("passport", "passport_photo_path"),
    ]:
        src_val = clean_draft.get(path_key) or ""
        if src_val and Path(src_val).exists():
            src_p = Path(src_val)
            dest_img = media_dir / f"{role}{src_p.suffix or '.jpg'}"
            if src_p.resolve() != dest_img.resolve():
                dest_img.write_bytes(src_p.read_bytes())
            clean_draft[path_key] = str(dest_img)

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    existing = next((x for x in items if x["id"] == hist_id), None)
    if existing:
        existing["full_name"] = draft.get("full_name", "")
        existing["nationality"] = draft.get("nationality", "")
        existing["position"] = draft.get("position", "")
        existing["updated_at"] = now_str
        existing["pdf_path"] = str(dest_pdf)
        existing["draft"] = clean_draft
    else:
        items.insert(
            0,
            {
                "id": hist_id,
                "full_name": draft.get("full_name", ""),
                "nationality": draft.get("nationality", ""),
                "position": draft.get("position", ""),
                "created_at": now_str,
                "updated_at": now_str,
                "pdf_path": str(dest_pdf),
                "draft": clean_draft,
            },
        )
    HISTORY_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


def clear_form_and_temp(keep_media_and_passport: bool = False) -> None:
    old_draft = st.session_state.get("cv_draft") or {}
    preserved: dict[str, Any] = {}
    if keep_media_and_passport:
        for k in (
            "passport_photo_path",
            "face_photo_path",
            "full_body_photo_path",
            "_pending_uploads",
            "passport_no",
            "passport_issue_date",
            "passport_expiry_date",
            "place_of_issue",
        ):
            if k in old_draft:
                preserved[k] = old_draft[k]
    else:
        cleanup_session_temp_dir(st.session_state.get("session_tmp_dir"))
        st.session_state["session_tmp_dir"] = str(create_session_temp_dir())

    new_draft = _default_draft()
    if keep_media_and_passport:
        new_draft.update(preserved)
    st.session_state["cv_draft"] = new_draft
    st.session_state["generated_pdf_path"] = None
    st.session_state["focus_section"] = None
    st.session_state["scroll_to_anchor"] = None
    st.session_state["submit_missing"] = []
    st.session_state["show_missing_red"] = False
    st.session_state["confirm_clear_all"] = False
    st.session_state["ocr_status_report"] = None
    st.session_state["ocr_overwrite_warnings"] = []
    st.session_state["form_reset_ver"] = st.session_state.get("form_reset_ver", 0) + 1
    for k in list(st.session_state.keys()):
        if k.startswith(("pos_", "nat_", "rel_", "cnt_", "phys_", "sk_", "emp_")):
            st.session_state.pop(k, None)
    if not keep_media_and_passport:
        for role in ("passport", "face", "full_body"):
            st.session_state[f"show_prev_{role}"] = False
            st.session_state[f"up_ver_{role}"] = st.session_state.get(f"up_ver_{role}", 0) + 1


def _get_draft() -> dict[str, Any]:
    if "cv_draft" not in st.session_state:
        st.session_state["cv_draft"] = _default_draft()
    return st.session_state["cv_draft"]


def _normalize_ethiopian_phone(raw: str) -> str:
    val = (raw or "").strip()
    if not val or val in ("+", "+2", "+25", "+251"):
        return "+251"
    if val.startswith("+251"):
        return val
    if val.startswith("251"):
        return "+" + val
    if val.startswith("0"):
        return "+251" + val[1:]
    return "+251" + val.lstrip("+")


def _lock_phone_prefix(widget_key: str) -> None:
    st.session_state[widget_key] = _normalize_ethiopian_phone(st.session_state.get(widget_key, ""))


def _searchable_select_with_other(label: str, options: list[str], current_val: str, key: str) -> str:
    cur = (current_val or "").strip()
    if cur in options:
        idx = options.index(cur)
        sel = st.selectbox(label, options, index=idx, key=f"{key}_sel")
        if sel == "Other...":
            return st.text_input(f"Custom {label}", value="", key=f"{key}_custom")
        return sel
    else:
        idx = options.index("Other...")
        sel = st.selectbox(label, options, index=idx, key=f"{key}_sel")
        if sel == "Other...":
            return st.text_input(f"Custom {label}", value=cur, key=f"{key}_custom")
        return sel


def _multi_select_with_other(label: str, options: list[str], current_val: str, key: str) -> str:
    clean_opts = [o for o in options if o]
    base_opts = [o for o in clean_opts if o != "Other..."]
    parts = [p.strip() for p in (current_val or "").split(",") if p.strip()]
    known = {p for p in parts if p in base_opts}
    custom_parts = [p for p in parts if p not in base_opts]

    st.markdown(f'<div style="font-size:0.84rem;font-weight:600;margin-bottom:4px;">{label}</div>', unsafe_allow_html=True)
    out: list[str] = []
    other_checked = False
    with st.container(border=True):
        cols = st.columns(2)
        for idx, opt in enumerate(clean_opts):
            with cols[idx % 2]:
                if opt == "Other...":
                    other_checked = st.checkbox(
                        "Other",
                        value=bool(custom_parts),
                        key=f"{key}_chk_other",
                    )
                else:
                    if st.checkbox(opt, value=(opt in known), key=f"{key}_chk_{idx}"):
                        out.append(opt)
        if other_checked:
            custom_txt = st.text_input(
                "Custom profession(s)",
                value=", ".join(custom_parts),
                placeholder="Type custom profession(s), comma-separated",
                key=f"{key}_mcustom",
            )
            if custom_txt.strip():
                out.extend([c.strip() for c in custom_txt.split(",") if c.strip()])
    return ", ".join(out)


def _compute_category_progress(draft: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
    """Compute classified progress across 5 mandatory categories totaling 100% (Remarks is optional)."""
    pending = set(draft.get("_pending_uploads", {}).keys())
    phys = draft.get("physical_status", {}) or {}
    categories = [
        (
            "Photos",
            20,
            [
                bool(draft.get("passport_photo_path")) or ("passport" in pending),
                bool(draft.get("face_photo_path")) or ("face" in pending),
                bool(draft.get("full_body_photo_path")) or ("full_body" in pending),
            ],
        ),
        (
            "Job",
            25,
            [
                bool(draft.get("full_name", "").strip()),
                len(draft.get("contact_number", "").strip()) > 4,
                bool(draft.get("salary", "").strip()),
                bool(draft.get("position", "").strip()),
                bool(draft.get("preferred_country", "").strip()),
            ],
        ),
        (
            "Passport",
            20,
            [
                bool(draft.get("passport_no", "").strip()),
                bool(draft.get("passport_issue_date", "").strip()),
                bool(draft.get("passport_expiry_date", "").strip()),
                bool(draft.get("place_of_issue", "").strip()),
            ],
        ),
        (
            "Personal",
            20,
            [
                bool(draft.get("nationality", "").strip()),
                bool(draft.get("date_of_birth", "").strip()),
                bool(draft.get("living_town", "").strip()),
                bool(draft.get("religion", "").strip()),
                bool(draft.get("place_of_birth", "").strip()),
            ],
        ),
        (
            "Physical",
            15,
            [
                bool(str(phys.get(f["key"], "")).strip())
                for f in PHYSICAL_STATUS_FIELDS
            ],
        ),
    ]

    total_pct = 0.0
    total_done = 0
    total_items = 0
    breakdown: list[dict[str, Any]] = []
    for name, weight, checks in categories:
        done = sum(1 for ok in checks if ok)
        count = len(checks)
        total_done += done
        total_items += count
        total_pct += weight * (done / count) if count else 0.0
        breakdown.append({"name": name, "done": done, "total": count, "complete": done == count})

    if total_done == total_items:
        pct = 100
    elif total_done == 0:
        pct = 0
    else:
        pct = min(99, max(1, int(round(total_pct))))
    return pct, breakdown


def _compute_completion(draft: dict[str, Any]) -> tuple[int, list[dict[str, str]]]:
    """Compute completion percentage across all classified categories."""
    pct, _ = _compute_category_progress(draft)
    required_checks = [
        ("Full Name", bool(draft.get("full_name", "").strip()), "applicant", "sec_applicant"),
    ]
    missing_req = [
        {"label": lbl, "section": sec, "anchor": anchor}
        for lbl, ok, sec, anchor in required_checks
        if not ok
    ]
    return pct, missing_req


def _make_thumb_b64(img: Image.Image) -> str:
    thumb = img.copy()
    thumb.thumbnail((80, 80), Image.Resampling.LANCZOS)
    if thumb.mode != "RGB":
        thumb = thumb.convert("RGB")
    buf = BytesIO()
    thumb.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _render_circular_progress(placeholder, pct: int, title: str, sub: str) -> None:
    """Render an inline SVG circular progress ring inside a Streamlit placeholder."""
    r = 18
    circ = 2 * 3.14159 * r
    offset = circ * (1.0 - max(0, min(100, pct)) / 100.0)
    stroke_col = "#10B981" if pct >= 100 else "var(--teal)"
    placeholder.markdown(
        f"""
        <div class="ocr-ring-box">
            <svg width="46" height="46" viewBox="0 0 46 46">
                <circle cx="23" cy="23" r="{r}" fill="none" stroke="var(--border-color)" stroke-width="4" />
                <circle cx="23" cy="23" r="{r}" fill="none" stroke="{stroke_col}" stroke-width="4"
                        stroke-dasharray="{circ:.2f}" stroke-dashoffset="{offset:.2f}"
                        stroke-linecap="round" transform="rotate(-90 23 23)"
                        style="transition: stroke-dashoffset 0.3s ease;" />
                <text x="23" y="27" text-anchor="middle" font-size="11" font-weight="700" fill="var(--text-main)">{pct}%</text>
            </svg>
            <div>
                <div class="ocr-ring-msg">{title}</div>
                <div class="ocr-ring-sub">{sub}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_pdf_blur_modal(placeholder, pct: int, title: str, sub: str) -> None:
    """Render a centered blurred-backdrop circular progress modal during PDF generation."""
    r = 34
    circ = 2 * 3.14159 * r
    offset = circ * (1.0 - max(0, min(100, pct)) / 100.0)
    stroke_col = "#10B981" if pct >= 100 else "var(--teal)"
    placeholder.markdown(
        f"""
        <div class="pdf-blur-overlay">
            <div class="pdf-blur-modal">
                <svg width="88" height="88" viewBox="0 0 88 88">
                    <circle cx="44" cy="44" r="{r}" fill="none" stroke="var(--border-color)" stroke-width="6" />
                    <circle cx="44" cy="44" r="{r}" fill="none" stroke="{stroke_col}" stroke-width="6"
                            stroke-dasharray="{circ:.2f}" stroke-dashoffset="{offset:.2f}"
                            stroke-linecap="round" transform="rotate(-90 44 44)"
                            style="transition: stroke-dashoffset 0.35s ease;" />
                    <text x="44" y="50" text-anchor="middle" font-size="18" font-weight="800" fill="var(--text-main)">{pct}%</text>
                </svg>
                <div class="pdf-blur-title">{title}</div>
                <div class="pdf-blur-sub">{sub}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_compact_photo_uploader(
    draft: dict[str, Any],
    role: str,
    label: str,
    path_key: str,
    allow_pdf: bool = False,
) -> tuple[bytes | None, str]:
    """Render uploader that stays minimized until Preview is clicked (no individual Clear button)."""
    active_bytes: bytes | None = None
    active_name = ""
    prev_key = f"show_prev_{role}"
    ver_key = f"up_ver_{role}"
    if prev_key not in st.session_state:
        st.session_state[prev_key] = False
    if ver_key not in st.session_state:
        st.session_state[ver_key] = 0

    types = ["jpg", "jpeg", "png", "webp", "pdf"] if allow_pdf else ["jpg", "jpeg", "png", "webp"]
    up_key = f"up_{role}_{st.session_state[ver_key]}"
    had_up_key = f"had_up_{role}_{st.session_state[ver_key]}"
    uploaded = st.file_uploader(
        label,
        type=types,
        key=up_key,
    )
    if uploaded is not None:
        st.session_state[had_up_key] = True
        raw = uploaded.getvalue()
        try:
            if uploaded.name.lower().endswith(".pdf"):
                img_test = load_passport_image(raw, uploaded.name)
                buf = BytesIO()
                img_test.save(buf, format="JPEG", quality=92)
                draft["_pending_uploads"][role] = {"filename": uploaded.name.replace(".pdf", ".jpg"), "bytes": buf.getvalue(), "orig_bytes": raw, "orig_name": uploaded.name}
            else:
                validate_image_bytes(uploaded.name, raw)
                draft["_pending_uploads"][role] = {"filename": uploaded.name, "bytes": raw, "orig_bytes": raw, "orig_name": uploaded.name}
        except Exception as exc:
            st.error(str(exc))
    elif st.session_state.get(had_up_key):
        # User clicked 'x' on the uploader: remove completely from pending uploads, path, and preview
        draft.get("_pending_uploads", {}).pop(role, None)
        draft[path_key] = ""
        st.session_state[prev_key] = False
        st.session_state[had_up_key] = False
        if role == "passport":
            st.session_state["ocr_status_report"] = None
            st.session_state["ocr_overwrite_warnings"] = []

    pending = draft.get("_pending_uploads", {}).get(role)
    existing_p = Path(draft[path_key]) if draft.get(path_key) and Path(draft[path_key]).exists() else None

    preview_img = None
    if pending:
        active_bytes = pending.get("orig_bytes", pending["bytes"])
        active_name = pending.get("orig_name", pending["filename"])
        preview_img = validate_image_bytes(pending["filename"], pending["bytes"])
    elif existing_p:
        active_bytes = existing_p.read_bytes()
        active_name = existing_p.name
        preview_img = Image.open(existing_p)

    if preview_img is not None:
        thumb_b64 = _make_thumb_b64(preview_img)
        st.markdown(
            f"""
            <div class="mini-thumb-row" title="Click Preview to view full image">
                <img class="mini-thumb-img" src="data:image/jpeg;base64,{thumb_b64}" alt="{label}" />
                <span class="mini-thumb-meta">{active_name}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        btn_lbl = "Hide Preview" if st.session_state[prev_key] else "Preview"
        if uploaded is None and existing_p is not None:
            pb1, pb2 = st.columns([1.4, 1.0])
            with pb1:
                if st.button(btn_lbl, key=f"prev_btn_{role}", use_container_width=True):
                    st.session_state[prev_key] = not st.session_state[prev_key]
                    st.rerun()
            with pb2:
                if st.button("Remove", key=f"rm_saved_{role}", use_container_width=True):
                    draft.get("_pending_uploads", {}).pop(role, None)
                    draft[path_key] = ""
                    st.session_state[prev_key] = False
                    if role == "passport":
                        st.session_state["ocr_status_report"] = None
                        st.session_state["ocr_overwrite_warnings"] = []
                    st.rerun()
        else:
            if st.button(btn_lbl, key=f"prev_btn_{role}", use_container_width=True):
                st.session_state[prev_key] = not st.session_state[prev_key]
                st.rerun()

        if st.session_state[prev_key]:
            st.image(preview_img, use_container_width=True)

    return active_bytes, active_name


def _commit_photos(draft: dict[str, Any]) -> None:
    session_dir = get_session_tmp_dir()
    for role, path_key in [
        ("face", "face_photo_path"),
        ("full_body", "full_body_photo_path"),
        ("passport", "passport_photo_path"),
    ]:
        pending = draft.get("_pending_uploads", {}).get(role)
        if pending:
            saved = save_temp_worker_image(
                pending["filename"],
                pending["bytes"],
                role=role,
                session_dir=session_dir,
            )
            draft[path_key] = str(saved)
    draft["_pending_uploads"] = {}


def _apply_ocr_result(draft: dict[str, Any], res: dict[str, Any]) -> None:
    """Apply OCR-extracted fields without silently overwriting existing manual values."""
    sugg = res.get("fields", {})
    field_map = [
        ("full_name", "Full Name"),
        ("passport_no", "Passport Number"),
        ("passport_issue_date", "Date of Issue"),
        ("passport_expiry_date", "Date of Expiry"),
        ("place_of_issue", "Place of Issue"),
        ("nationality", "Nationality"),
        ("date_of_birth", "Date of Birth"),
        ("place_of_birth", "Place of Birth"),
    ]
    extracted_labels, missing_labels, skipped_manual = [], [], []
    for fkey, flabel in field_map:
        val = (sugg.get(fkey) or "").strip()
        if not val:
            missing_labels.append(flabel)
            continue
        existing_val = (draft.get(fkey) or "").strip()
        if existing_val and existing_val.lower() != val.lower():
            skipped_manual.append(f"{flabel} (kept '{existing_val}', OCR read '{val}')")
        else:
            draft[fkey] = val
            extracted_labels.append(flabel)
            if fkey == "full_name" and not draft["_filename_edited"]:
                draft["output_filename"] = val
            if fkey == "nationality":
                st.session_state.pop("nat_sel", None)
                st.session_state.pop("nat_custom", None)

    st.session_state["ocr_overwrite_warnings"] = skipped_manual
    st.session_state["ocr_status_report"] = {"extracted": extracted_labels, "missing": missing_labels}
    st.session_state["form_reset_ver"] = st.session_state.get("form_reset_ver", 0) + 1


def _render_progress_card(progress_slot, draft: dict[str, Any]) -> int:
    pct, cat_breakdown = _compute_category_progress(draft)
    cat_pills = " · ".join(
        f'<span style="color:{"#16A34A" if c["complete"] else "var(--text-muted)"};font-weight:{"700" if c["complete"] else "500"};">{c["name"]} {c["done"]}/{c["total"]}</span>'
        for c in cat_breakdown
    )
    progress_slot.markdown(
        f"""
        <div class="sticky-progress">
            <div class="progress-card">
                <div class="progress-header">
                    <span class="progress-title">CV Completion Status</span>
                    <span class="progress-pct">{pct}% Complete</span>
                </div>
                <div class="progress-track">
                    <div class="progress-fill" style="width: {pct}%;"></div>
                </div>
                <div style="margin-top:5px;font-size:0.74rem;line-height:1.3;">{cat_pills}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    return pct


def render_cv_form() -> None:
    draft = _get_draft()
    focus_sec = st.session_state.get("focus_section")

    # Top guidance + Start new applicant + CLEAR ALL row (perfectly aligned)
    g_col, s_col, c_col = st.columns([2.6, 1.2, 1.0], vertical_alignment="center")
    with g_col:
        st.caption("Fill one applicant, then **Generate CV**. Use **Start new applicant** or **CLEAR ALL** to reset.")
    with s_col:
        st.markdown('<div class="start-new-anchor"></div>', unsafe_allow_html=True)
        if st.button("Start new applicant", type="primary", use_container_width=True):
            clear_form_and_temp()
            st.rerun()
    with c_col:
        if st.button("CLEAR ALL", use_container_width=True, key="global_clear_all_btn"):
            st.session_state["confirm_clear_all"] = True

    # Global CLEAR ALL confirmation prompt & success message
    if st.session_state.get("clear_success_msg"):
        st.success(st.session_state.pop("clear_success_msg"))

    if st.session_state.get("confirm_clear_all"):
        with st.container(border=True):
            st.warning("Are you sure you want to clear all filled form fields? (Uploaded photos and passport details will be kept.)")
            cc1, cc2, _ = st.columns([1.2, 1.0, 2.8])
            with cc1:
                if st.button("Confirm Clear All", type="primary", use_container_width=True, key="confirm_clear_yes"):
                    clear_form_and_temp(keep_media_and_passport=True)
                    st.session_state["clear_success_msg"] = "Filled form fields cleared (uploaded photos and passport details kept)."
                    st.rerun()
            with cc2:
                if st.button("Cancel", use_container_width=True, key="confirm_clear_no"):
                    st.session_state["confirm_clear_all"] = False
                    st.rerun()

    # Main 2-column workspace (wider left column so all 3 uploaders show Drag & Drop + Upload)
    left_col, right_col = st.columns([1.25, 2.0], gap="large")

    # LEFT COLUMN (sticky: Progress bar + Passport & Photos aligned to equal left width)
    with left_col:
        st.markdown('<div class="sticky-left-col"></div>', unsafe_allow_html=True)
        progress_slot = st.empty()
        initial_pct = _render_progress_card(progress_slot, draft)

        with st.container(border=True):
            st.markdown('<div id="sec_passport_photo"></div>', unsafe_allow_html=True)
            st.markdown("#### 1) Passport")
            passport_bytes, passport_name = _render_compact_photo_uploader(
                draft, role="passport", label="Upload passport scan (JPG, PNG, WEBP, PDF)", path_key="passport_photo_path", allow_pdf=True
            )
            if passport_bytes is not None:
                st.markdown('<div class="ocr-btn-anchor"></div>', unsafe_allow_html=True)
                ocr_slot = st.empty()
                if ocr_slot.button("Read passport & auto-fill", use_container_width=True, key="btn_local_ocr"):
                    try:
                        api_key = st.session_state.get("gemini_api_key", "") or os.environ.get("GEMINI_API_KEY", "")
                        if not api_key:
                            try:
                                api_key = st.secrets.get("GEMINI_API_KEY", "")
                            except Exception:
                                api_key = ""
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            fut = pool.submit(extract_passport_smart, passport_bytes, passport_name, api_key)
                            pct_now = 18
                            while not fut.done():
                                if pct_now < 40:
                                    msg, sub = "Reading passport...", "Correcting orientation & contrast"
                                elif pct_now < 72:
                                    msg, sub = "Extracting passport data...", "Scanning MRZ & document text"
                                else:
                                    msg, sub = "Verifying fields...", "Validating MRZ check digits"
                                _render_circular_progress(ocr_slot, pct_now, msg, sub)
                                time.sleep(0.22)
                                if pct_now < 94:
                                    pct_now = min(94, pct_now + 6)
                            res = fut.result()
                        _apply_ocr_result(draft, res)
                        _render_circular_progress(ocr_slot, 100, "Completed!", "Passport fields mapped")
                        time.sleep(0.55)
                        ocr_slot.empty()
                        st.rerun()
                    except Exception as exc:
                        ocr_slot.empty()
                        st.error(f"OCR failed: {exc}")

            # OCR Review Status Summary
            ocr_rep = st.session_state.get("ocr_status_report")
            if ocr_rep:
                if not ocr_rep["missing"]:
                    st.success("Passport information extracted successfully.")
                else:
                    st.warning("Some passport details could not be read. Please complete the highlighted fields manually.")
                if ocr_rep["extracted"]:
                    st.caption(f"**Extracted:** {', '.join(ocr_rep['extracted'])}")
                if ocr_rep["missing"]:
                    st.caption(f"**Manual entry needed:** {', '.join(ocr_rep['missing'])}")

            for warn_msg in st.session_state.get("ocr_overwrite_warnings", []):
                st.info(f"Manual value preserved — {warn_msg}")

            st.markdown('<div id="sec_photos" style="margin-top:2px;"></div>', unsafe_allow_html=True)
            st.markdown("#### 2) Photos")
            ph1, ph2 = st.columns(2, gap="small")
            with ph1:
                _render_compact_photo_uploader(draft, role="face", label="Face photo", path_key="face_photo_path")
            with ph2:
                _render_compact_photo_uploader(draft, role="full_body", label="Full-body photo", path_key="full_body_photo_path")

    # RIGHT COLUMN: 3) DETAILS (8 bordered accordion expanders)
    fver = st.session_state.get("form_reset_ver", 0)
    with right_col:
        st.markdown("### 3) Details")
        out_fname = st.text_input(
            "Output file name",
            value=draft["output_filename"],
            placeholder="defaults to the full name",
            key=f"out_fname_{fver}",
        )
        if out_fname != draft["output_filename"]:
            draft["output_filename"] = out_fname
            draft["_filename_edited"] = bool(out_fname.strip())

        # 1. Applicant / Job
        st.markdown('<div id="sec_applicant"></div>', unsafe_allow_html=True)
        show_red = bool(st.session_state.get("show_missing_red", False))
        with st.expander("Applicant / Job", expanded=(focus_sec == "applicant" or True)):
            a1, a2 = st.columns(2)
            with a1:
                new_name = st.text_input("FULL NAME *", value=draft["full_name"], placeholder="e.g. CHALTU AMANO GOBENA", key=f"full_name_{fver}")
                if new_name != draft["full_name"]:
                    draft["full_name"] = new_name
                    if not draft["_filename_edited"]:
                        draft["output_filename"] = new_name.strip()

                sc1, sc2 = st.columns([2, 1])
                with sc1:
                    draft["salary"] = st.text_input("SALARY", value=draft["salary"], placeholder="1000", key=f"salary_{fver}")
                with sc2:
                    cur_idx = CURRENCIES.index(draft["currency"]) if draft["currency"] in CURRENCIES else 0
                    draft["currency"] = st.selectbox("CURRENCY", CURRENCIES, index=cur_idx, key=f"currency_{fver}")
                phone_key = f"phone_{fver}"
                raw_phone = st.text_input(
                    "PHONE NUMBER (auto +251)",
                    value=draft["contact_number"] or "+251",
                    placeholder="+251933444455",
                    key=phone_key,
                    on_change=_lock_phone_prefix,
                    args=(phone_key,),
                )
                draft["contact_number"] = _normalize_ethiopian_phone(raw_phone)
            with a2:
                draft["position"] = _multi_select_with_other(
                    "POSITION (select one or more)", POSITION_OPTIONS, draft["position"], f"pos_{fver}"
                )
                draft["preferred_country"] = _searchable_select_with_other(
                    "PREFERRED COUNTRY (type to search)", COUNTRY_OPTIONS, draft["preferred_country"], f"cnt_{fver}"
                )

        # 2. Passport details
        st.markdown('<div id="sec_passport_details"></div>', unsafe_allow_html=True)
        with st.expander("Passport details (auto from OCR - editable)", expanded=(focus_sec == "passport_details" or True)):
            p1, p2 = st.columns(2)
            with p1:
                draft["passport_no"] = st.text_input("NUMBER", value=draft["passport_no"], placeholder="EP8725553", key=f"pp_no_{fver}")
                draft["passport_expiry_date"] = st.text_input("DATE OF EXPIRY", value=draft["passport_expiry_date"], placeholder="2029-01-28", key=f"pp_exp_{fver}")
            with p2:
                draft["passport_issue_date"] = st.text_input("DATE OF ISSUE", value=draft["passport_issue_date"], placeholder="2024-01-29", key=f"pp_iss_{fver}")
                draft["place_of_issue"] = st.text_input("PLACE OF ISSUE", value=draft["place_of_issue"], placeholder="ADDIS ABABA", key=f"pp_poi_{fver}")

        # 3. Languages & education
        with st.expander("Languages & education", expanded=(focus_sec == "languages")):
            prof_opts = [p["en"] for p in LANGUAGE_PROFICIENCY_LEVELS]
            prof_opts_opt = [""] + prof_opts
            edu_opts = [e["en"] for e in EDUCATION_LEVELS]
            le1, le2 = st.columns(2)
            with le1:
                draft["english_proficiency"] = st.selectbox(
                    "ENGLISH", prof_opts, index=prof_opts.index(draft["english_proficiency"]) if draft["english_proficiency"] in prof_opts else 2, key=f"eng_{fver}"
                )
                amh_cur = draft.get("amharic_proficiency", "")
                draft["amharic_proficiency"] = st.selectbox(
                    "AMHARIC", prof_opts_opt, index=prof_opts_opt.index(amh_cur) if amh_cur in prof_opts_opt else 0, key=f"amh_{fver}"
                )
                draft["education_level"] = st.selectbox(
                    "EDUCATION LEVEL", edu_opts, index=edu_opts.index(draft["education_level"]) if draft["education_level"] in edu_opts else 3, key=f"edu_{fver}"
                )
            with le2:
                draft["arabic_proficiency"] = st.selectbox(
                    "ARABIC", prof_opts, index=prof_opts.index(draft["arabic_proficiency"]) if draft["arabic_proficiency"] in prof_opts else 3, key=f"ara_{fver}"
                )
                oro_cur = draft.get("oromifa_proficiency", "")
                draft["oromifa_proficiency"] = st.selectbox(
                    "OROMIFA", prof_opts_opt, index=prof_opts_opt.index(oro_cur) if oro_cur in prof_opts_opt else 0, key=f"oro_{fver}"
                )

        # 4. Previous employment abroad
        with st.expander("Previous employment abroad", expanded=(focus_sec == "employment")):
            draft["first_time"] = st.checkbox("FIRST TIME (No previous employment abroad)", value=bool(draft.get("first_time", False)), key=f"ft_{fver}")
            if not draft["first_time"]:
                emp_list = draft.setdefault("previous_employment", [])
                if not emp_list:
                    emp_list.append({"country": "", "position": "", "from_date": "", "to_date": ""})
                for idx, rec in enumerate(emp_list):
                    ec1, ec2, ec3, ec4, ec5 = st.columns([1.4, 1.4, 1.0, 1.0, 0.5])
                    rec["country"] = ec1.text_input("COUNTRY", value=rec.get("country", ""), key=f"emp_c_{idx}_{fver}")
                    rec["position"] = ec2.text_input("POSITION", value=rec.get("position", ""), key=f"emp_p_{idx}_{fver}")
                    rec["from_date"] = ec3.text_input("FROM", value=rec.get("from_date", ""), key=f"emp_f_{idx}_{fver}")
                    rec["to_date"] = ec4.text_input("TO", value=rec.get("to_date", ""), key=f"emp_t_{idx}_{fver}")
                    with ec5:
                        st.write("")
                        if len(emp_list) > 1 and st.button("Remove", key=f"rm_emp_{idx}"):
                            emp_list.pop(idx)
                            st.rerun()
                if st.button("Add employment record"):
                    emp_list.append({"country": "", "position": "", "from_date": "", "to_date": ""})
                    st.rerun()

        # 5. Personal data
        st.markdown('<div id="sec_personal"></div>', unsafe_allow_html=True)
        with st.expander("Personal data", expanded=(focus_sec == "personal" or True)):
            pd1, pd2 = st.columns(2)
            with pd1:
                draft["nationality"] = _searchable_select_with_other(
                    "NATIONALITY (type to search)", NATIONALITY_OPTIONS, draft["nationality"], f"nat_{fver}"
                )
                draft["date_of_birth"] = st.text_input("DATE OF BIRTH", value=draft["date_of_birth"], placeholder="2000-06-21", key=f"dob_{fver}")
                draft["living_town"] = st.text_input("LIVING TOWN", value=draft["living_town"], placeholder="ADAMA", key=f"town_{fver}")
            with pd2:
                cur_rel = (draft["religion"] or "").strip().upper()
                if cur_rel and cur_rel not in RELIGION_OPTIONS:
                    cur_rel = "MUSLIM" if "MUSLIM" in cur_rel and "NON" not in cur_rel else "CHRISTIAN"
                draft["religion"] = st.selectbox(
                    "RELIGION",
                    RELIGION_OPTIONS,
                    index=RELIGION_OPTIONS.index(cur_rel) if cur_rel in RELIGION_OPTIONS else 0,
                    key=f"rel_sel_{fver}",
                )
                draft["place_of_birth"] = st.text_input("PLACE OF BIRTH", value=draft["place_of_birth"], placeholder="OROMIA", key=f"pob_{fver}")

        # 6. Physical & status
        phys = draft.setdefault("physical_status", {})
        any_phys_missing = any(not str(phys.get(f["key"], "")).strip() for f in PHYSICAL_STATUS_FIELDS)
        with st.expander("Physical & status", expanded=(focus_sec == "physical" or (show_red and any_phys_missing))):
            ps1, ps2 = st.columns(2)
            for idx, field in enumerate(PHYSICAL_STATUS_FIELDS):
                col = ps1 if idx % 2 == 0 else ps2
                k = field["key"]
                with col:
                    if field["type"] == "select":
                        opts = field["options"]
                        cur = phys.get(k, "")
                        phys[k] = st.selectbox(
                            field["en"].upper(), opts, index=opts.index(cur) if cur in opts else 0, key=f"phys_{k}_{fver}"
                        )
                    else:
                        phys[k] = st.text_input(
                            field["en"].upper(), value=phys.get(k, ""), placeholder=field.get("placeholder", ""), key=f"phys_{k}_{fver}"
                        )

        # 7. Skills & experiences
        with st.expander("Skills & experiences", expanded=True):
            skills_map = draft.setdefault("skills_yes_no", {})
            valid_lvls = {lvl.lower(): lvl for lvl in SKILL_LEVELS}
            s_cols = st.columns(3)
            for idx, sk in enumerate(REQUIRED_SKILLS):
                with s_cols[idx % 3]:
                    raw_cur = str(skills_map.get(sk["en"], "Non") or "Non").strip()
                    if raw_cur.upper() == "YES":
                        cur = "Expert"
                    elif raw_cur.upper() == "NO":
                        cur = "Non"
                    else:
                        cur = valid_lvls.get(raw_cur.lower(), "Non")
                    skills_map[sk["en"]] = st.selectbox(
                        sk["en"].upper(),
                        SKILL_LEVELS,
                        index=SKILL_LEVELS.index(cur),
                        key=f"sk_{idx}_{fver}",
                    )

        # 8. Profile summary / Remarks (Optional)
        st.markdown('<div id="sec_summary"></div>', unsafe_allow_html=True)
        with st.expander("Profile summary / Remarks (Optional)", expanded=(focus_sec == "summary")):
            draft["profile_summary"] = st.text_area(
                "Profile summary / Remarks (Optional — English, Arabic, or Mixed)",
                value=draft["profile_summary"],
                height=110,
                placeholder="Optional remarks or professional summary...",
                key=f"summary_{fver}",
            )

    # Live field styling (fade green when filled, fade red when Generate CV clicked with empty fields)
    pending_up = set(draft.get("_pending_uploads", {}).keys())
    has_passport = bool(draft.get("passport_photo_path")) or ("passport" in pending_up)
    has_face = bool(draft.get("face_photo_path")) or ("face" in pending_up)
    has_body = bool(draft.get("full_body_photo_path")) or ("full_body" in pending_up)
    field_states = {
        "Passport Scan": has_passport,
        "Face Photo": has_face,
        "Full-Body Photo": has_body,
        "FULL NAME *": bool(draft["full_name"].strip()),
        "SALARY": bool(draft["salary"].strip()),
        "PHONE NUMBER (auto +251)": len(draft["contact_number"].strip()) > 4,
        "POSITION (select one or more)": bool(draft["position"].strip()),
        "PREFERRED COUNTRY (type to search)": bool(draft["preferred_country"].strip()),
        "NUMBER": bool(draft["passport_no"].strip()),
        "DATE OF ISSUE": bool(draft["passport_issue_date"].strip()),
        "DATE OF EXPIRY": bool(draft["passport_expiry_date"].strip()),
        "PLACE OF ISSUE": bool(draft["place_of_issue"].strip()),
        "NATIONALITY (type to search)": bool(draft["nationality"].strip()),
        "DATE OF BIRTH": bool(draft["date_of_birth"].strip()),
        "LIVING TOWN": bool(draft["living_town"].strip()),
        "RELIGION": bool(draft["religion"].strip()),
        "PLACE OF BIRTH": bool(draft["place_of_birth"].strip()),
        "MARITAL STATUS": bool(str(phys.get("marital_status", "")).strip()),
        "NO. OF CHILDREN": bool(str(phys.get("num_children", "")).strip()),
        "HEIGHT (CM)": bool(str(phys.get("height_cm", "")).strip()),
        "WEIGHT (KG)": bool(str(phys.get("weight_kg", "")).strip()),
    }
    uploader_label_map = {
        "Upload passport scan (JPG, PNG, WEBP, PDF)": has_passport,
        "Face photo": has_face,
        "Full-body photo": has_body,
    }
    uploader_json = json.dumps(uploader_label_map)
    unfilled_fields = [k for k, ok in field_states.items() if not ok]
    states_json = json.dumps(field_states)
    show_red_js = "true" if st.session_state.get("show_missing_red") else "false"
    scroll_first_missing_js = "true" if st.session_state.pop("scroll_to_first_missing", False) else "false"

    # Smooth-scroll + sticky left column + live green/red field state styling
    scroll_anchor = st.session_state.pop("scroll_to_anchor", None)
    scroll_js = ""
    if scroll_anchor:
        scroll_js = f"""
        setTimeout(function() {{
            const el = doc.getElementById("{scroll_anchor}");
            if (el) {{ el.scrollIntoView({{ behavior: "smooth", block: "center" }}); }}
        }}, 120);
        """
    components.html(
        f"""
        <script>
        (function() {{
            const doc = window.parent.document;
            const states = {states_json};
            const upStates = {uploader_json};
            const showRed = {show_red_js};
            const scrollMissing = {scroll_first_missing_js};
            {scroll_js}
            function applyLayoutAndFieldStates() {{
                const marker = doc.querySelector('.sticky-left-col');
                if (marker) {{
                    const col = marker.closest('[data-testid="stColumn"]') || marker.closest('.stColumn');
                    if (col) {{
                        if (window.parent.innerWidth > 768) {{
                            col.style.position = 'sticky';
                            col.style.top = '46px';
                            col.style.alignSelf = 'flex-start';
                        }} else {{
                            col.style.position = 'static';
                            col.style.top = 'auto';
                        }}
                    }}
                }}
                let firstMissingEl = null;
                doc.querySelectorAll('div[data-testid="stFileUploader"]').forEach(function(u) {{
                    const lbl = u.querySelector('label');
                    if (!lbl) return;
                    const txt = lbl.innerText.trim();
                    if (!(txt in upStates)) return;
                    const dz = u.querySelector('[data-testid="stFileUploaderDropzone"]');
                    if (!dz) return;
                    dz.classList.remove('field-filled-input', 'field-missing-input');
                    if (upStates[txt]) {{
                        dz.classList.add('field-filled-input');
                    }} else if (showRed) {{
                        dz.classList.add('field-missing-input');
                        if (!firstMissingEl) firstMissingEl = u;
                    }}
                }});
                doc.querySelectorAll('div[data-testid="stTextInput"], div[data-testid="stTextArea"], div[data-testid="stSelectbox"], div[data-testid="stMultiSelect"]').forEach(function(w) {{
                    const lbl = w.querySelector('label');
                    if (!lbl) return;
                    const txt = lbl.innerText.trim();
                    if (!(txt in states)) return;
                    const targets = w.querySelectorAll('div[data-baseweb="input"], div[data-baseweb="base-input"], input, textarea, div[data-baseweb="select"] > div, div[role="group"]');
                    targets.forEach(function(target) {{
                        target.classList.remove('field-filled-input', 'field-missing-input');
                        if (states[txt]) {{
                            target.classList.add('field-filled-input');
                        }} else if (showRed) {{
                            target.classList.add('field-missing-input');
                            if (!firstMissingEl) firstMissingEl = w;
                        }}
                    }});
                }});
                if (scrollMissing && firstMissingEl) {{
                    firstMissingEl.scrollIntoView({{ behavior: "smooth", block: "center" }});
                }}
            }}
            setTimeout(applyLayoutAndFieldStates, 60);
        }})();
        </script>
        """,
        height=0,
    )

    # Update sticky completion bar NOW that all inputs have updated draft (only re-render if changed)
    pct = _render_progress_card(progress_slot, draft) if _compute_category_progress(draft)[0] != initial_pct else initial_pct

    # Bottom Generate Bar — Generate CV aligned on RIGHT with small output text underneath
    st.divider()
    out_name = draft.get("output_filename", "").strip() or draft.get("full_name", "").strip() or "worker_cv"
    _, gen_col = st.columns([2.8, 1.2])
    with gen_col:
        st.markdown('<div class="gen-cv-anchor"></div>', unsafe_allow_html=True)
        generate_clicked = st.button("Generate CV", type="primary", use_container_width=True)
        st.caption(f"Output: `{out_name}.pdf` (2 A4 pages · {pct}%)")

    if generate_clicked:
        if unfilled_fields:
            st.session_state["show_missing_red"] = True
            st.session_state["scroll_to_first_missing"] = True
            st.session_state["submit_missing"] = unfilled_fields
            st.rerun()
        else:
            st.session_state["show_missing_red"] = False
            st.session_state["submit_missing"] = []
            modal_slot = st.empty()
            try:
                _render_pdf_blur_modal(modal_slot, 20, "Preparing Photos...", "Optimizing uploaded images")
                _commit_photos(draft)
                time.sleep(0.25)
                _render_pdf_blur_modal(modal_slot, 55, "Building 2-Page A4 PDF...", "Formatting Rawaes bilingual layout")
                pdf_out = get_session_tmp_dir() / "generated_cv.pdf"
                generate_worker_cv_pdf(draft, pdf_out)
                _render_pdf_blur_modal(modal_slot, 85, "Saving to History...", "Verifying 2 A4 pages")
                _save_to_history(draft, pdf_out)
                time.sleep(0.2)
                _render_pdf_blur_modal(modal_slot, 100, "Completed!", "Redirecting to PDF preview...")
                time.sleep(0.6)
                modal_slot.empty()
                st.session_state["generated_pdf_path"] = str(pdf_out)
                st.session_state["scroll_to_anchor"] = "pdf_preview_section"
                st.rerun()
            except PDFGenerationError as exc:
                modal_slot.empty()
                st.error(f"PDF generation failed: {exc}")
            except Exception as exc:
                modal_slot.empty()
                st.error(f"Unexpected error: {exc}")

    if st.session_state.get("show_missing_red") and unfilled_fields:
        st.error(f"Please complete all unfilled fields ({len(unfilled_fields)} remaining, highlighted in red): {', '.join(unfilled_fields)}")

    gen_path = st.session_state.get("generated_pdf_path")
    if gen_path and Path(gen_path).exists():
        st.divider()
        st.markdown('<div id="pdf_preview_section"></div>', unsafe_allow_html=True)
        st.subheader("PDF Preview (Actual 2-Page A4 Output)")
        render_pdf_preview_ui(
            Path(gen_path),
            download_filename=out_name,
            on_back_to_edit=None,
            key_prefix="cv_prev",
        )


def _build_sample_excel_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Applicants"
    headers = [
        "full_name", "salary", "currency", "contact_number", "position", "preferred_country",
        "nationality", "date_of_birth", "religion", "marital_status", "num_children",
        "height_cm", "weight_kg", "passport_no", "passport_issue_date", "passport_expiry_date",
        "education_level", "english_proficiency", "arabic_proficiency", "remarks",
    ]
    ws.append(headers)
    ws.append([
        "CHALTU AMANO GOBENA", "1000", "SAR", "+251933444455", "HOUSE MAID", "SAUDI ARABIA",
        "ETHIOPIAN", "2000-06-21", "Muslim", "Single", "0",
        "163", "55", "EP8725553", "2024-01-29", "2029-01-28",
        "High school", "Good", "Poor", "Reliable and experienced domestic worker.",
    ])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def render_batch_excel() -> None:
    """Batch (Excel) tab for importing applicants from .xlsx and exporting 2-page A4 PDFs."""
    st.subheader("Batch from Excel")
    st.caption("Upload an Excel (.xlsx) sheet with one applicant per row to generate 2-page A4 PDFs in bulk.")

    st.download_button(
        "Download Sample Excel Template (.xlsx)",
        data=_build_sample_excel_bytes(),
        file_name="applicants_template.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

    xlsx_file = st.file_uploader("Upload applicants.xlsx", type=["xlsx"], key="batch_xlsx_up")
    if xlsx_file is None:
        return

    try:
        wb = openpyxl.load_workbook(BytesIO(xlsx_file.getvalue()), data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 2:
            st.warning("The uploaded Excel file has no applicant rows.")
            return

        headers = [str(h or "").strip().lower().replace(" ", "_") for h in rows[0]]
        records: list[dict[str, Any]] = []
        for raw_row in rows[1:]:
            if not any(raw_row):
                continue
            row_dict = {headers[i]: (str(raw_row[i]).strip() if i < len(raw_row) and raw_row[i] is not None else "") for i in range(len(headers))}
            if row_dict.get("full_name"):
                records.append(row_dict)

        st.info(f"**{len(records)}** applicant row(s) detected.")
        if records:
            st.dataframe(records, use_container_width=True)

            if st.button("Generate all", type="primary"):
                batch_dir = get_session_tmp_dir() / "batch_pdfs"
                batch_dir.mkdir(parents=True, exist_ok=True)
                zip_buf = BytesIO()
                prog = st.progress(0, text="Generating batch PDFs...")
                with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
                    for idx, rec in enumerate(records):
                        worker_data = _default_draft()
                        worker_data.update(rec)
                        safe_name = rec["full_name"].replace("/", "_").replace("\\", "_")
                        pdf_path = batch_dir / f"{safe_name}.pdf"
                        generate_worker_cv_pdf(worker_data, pdf_path)
                        zf.write(pdf_path, arcname=f"{safe_name}.pdf")
                        prog.progress((idx + 1) / len(records), text=f"Generated {idx + 1} of {len(records)}...")
                st.success(f"Generated {len(records)} two-page A4 PDF(s)!")
                st.download_button(
                    "Download All PDFs (.zip)",
                    data=zip_buf.getvalue(),
                    file_name="bisrat_worker_cvs.zip",
                    mime="application/zip",
                    type="primary",
                )
    except Exception as exc:
        st.error(f"Could not read Excel file: {exc}")


@st.cache_data(max_entries=30, show_spinner=False)
def _read_history_pdf_cached(pdf_path_str: str, mtime: float) -> bytes:
    return Path(pdf_path_str).read_bytes()


def _delete_history_item(hist_id: str) -> None:
    items = _load_history()
    remaining = [x for x in items if x.get("id") != hist_id]
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text(json.dumps(remaining, ensure_ascii=False, indent=2), encoding="utf-8")
    pdf_file = HISTORY_DIR / f"{hist_id}.pdf"
    if pdf_file.exists():
        pdf_file.unlink(missing_ok=True)
    media_dir = HISTORY_DIR / hist_id
    if media_dir.exists():
        shutil.rmtree(media_dir, ignore_errors=True)


def _delete_all_history() -> None:
    HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_FILE.write_text("[]", encoding="utf-8")
    if HISTORY_DIR.exists():
        shutil.rmtree(HISTORY_DIR, ignore_errors=True)
        HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def _build_history_zip(items: list[dict[str, Any]]) -> bytes:
    buf = BytesIO()
    seen_names: dict[str, int] = {}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in items:
            pdf_p = Path(item.get("pdf_path", ""))
            if not pdf_p.exists():
                continue
            base = (item.get("full_name") or "worker").strip().replace("/", "_").replace("\\", "_") or "worker"
            cnt = seen_names.get(base, 0) + 1
            seen_names[base] = cnt
            fname = f"{base}.pdf" if cnt == 1 else f"{base}_{cnt}.pdf"
            zf.writestr(fname, _read_history_pdf_cached(str(pdf_p), pdf_p.stat().st_mtime))
    return buf.getvalue()


def render_history_tab() -> None:
    """History tab showing all generated CVs with date filters, Download All, Edit, Download PDF, and Delete."""
    st.subheader("Generated CVs History")

    if st.session_state.get("hist_msg"):
        st.success(st.session_state.pop("hist_msg"))

    fc1, fc2 = st.columns([2.0, 1.2])
    with fc1:
        name_q = st.text_input("Search by Name", placeholder="e.g. CHALTU or ELSABET", key="hist_name_q")
    with fc2:
        date_filter = st.selectbox(
            "Filter by Date",
            ["All", "Today", "Last 7 Days", "Last 30 Days", "This Year"],
            key="hist_date_filter",
        )

    items = _load_history()
    if not items:
        st.info("No CVs generated yet. Create and generate a CV in the Single applicant tab to see it here.")
        return

    now = datetime.now(timezone.utc)
    filtered = []
    for item in items:
        if name_q.strip() and name_q.strip().lower() not in (item.get("full_name") or "").lower():
            continue
        try:
            dt = datetime.strptime(item.get("updated_at", item.get("created_at", "")), "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        except ValueError:
            dt = now
        if date_filter == "Today" and dt.date() != now.date():
            continue
        if date_filter == "Last 7 Days" and (now - dt) > timedelta(days=7):
            continue
        if date_filter == "Last 30 Days" and (now - dt) > timedelta(days=30):
            continue
        if date_filter == "This Year" and dt.year != now.year:
            continue
        filtered.append(item)

    bar1, bar2, bar3 = st.columns([2.0, 1.2, 1.0], vertical_alignment="center")
    with bar1:
        st.caption(f"Showing **{len(filtered)}** of **{len(items)}** record(s)")
    with bar2:
        if filtered:
            st.download_button(
                "Download All (.zip)",
                data=_build_history_zip(filtered),
                file_name="bisrat_history_cvs.zip",
                mime="application/zip",
                key="hist_dl_all_zip",
                type="primary",
                use_container_width=True,
            )
    with bar3:
        st.markdown('<div class="danger-btn-anchor"></div>', unsafe_allow_html=True)
        if st.button("Delete All", key="hist_del_all_btn", use_container_width=True):
            st.session_state["confirm_hist_del_all"] = True

    if st.session_state.get("confirm_hist_del_all"):
        with st.container(border=True):
            st.warning("Are you sure you want to delete ALL saved CV history records?")
            da1, da2, _ = st.columns([1.2, 1.0, 2.8])
            with da1:
                if st.button("Confirm Delete All", type="primary", use_container_width=True, key="hist_del_all_yes"):
                    _delete_all_history()
                    st.session_state["confirm_hist_del_all"] = False
                    st.session_state["hist_msg"] = "All history records deleted."
                    st.rerun()
            with da2:
                if st.button("Cancel", use_container_width=True, key="hist_del_all_no"):
                    st.session_state["confirm_hist_del_all"] = False
                    st.rerun()

    for item in filtered:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([2.3, 0.85, 1.1, 0.85], vertical_alignment="center")
            with c1:
                st.markdown(f"**{item.get('full_name') or 'Unnamed'}**")
                st.caption(
                    f"Nationality: {item.get('nationality') or '—'} · "
                    f"Position: {item.get('position') or '—'} · "
                    f"Updated: `{item.get('updated_at', '')}`"
                )
            with c2:
                if st.button("Edit", key=f"hist_edit_{item['id']}", use_container_width=True):
                    loaded = _default_draft()
                    loaded.update(item.get("draft", {}))
                    loaded["_pending_uploads"] = {}
                    loaded["_ocr_suggestions"] = None
                    st.session_state["cv_draft"] = loaded
                    st.session_state["generated_pdf_path"] = item.get("pdf_path")
                    st.session_state["show_missing_red"] = False
                    st.session_state["form_reset_ver"] = st.session_state.get("form_reset_ver", 0) + 1
                    st.session_state["_pending_nav_tab"] = "Single applicant"
                    for k in list(st.session_state.keys()):
                        if k.startswith(("pos_", "nat_", "rel_", "cnt_", "phys_", "sk_", "emp_")):
                            st.session_state.pop(k, None)
                    st.rerun()
            with c3:
                pdf_p = Path(item.get("pdf_path", ""))
                if pdf_p.exists():
                    st.download_button(
                        "Download PDF",
                        data=_read_history_pdf_cached(str(pdf_p), pdf_p.stat().st_mtime),
                        file_name=f"{(item.get('full_name') or 'worker').replace(' ', '_')}.pdf",
                        mime="application/pdf",
                        key=f"hist_dl_{item['id']}",
                        type="primary",
                        use_container_width=True,
                    )
            with c4:
                st.markdown('<div class="danger-btn-anchor"></div>', unsafe_allow_html=True)
                if st.button("Delete", key=f"hist_del_{item['id']}", use_container_width=True):
                    _delete_history_item(item["id"])
                    st.session_state["hist_msg"] = f"Deleted {item.get('full_name') or 'record'} from history."
                    st.rerun()
