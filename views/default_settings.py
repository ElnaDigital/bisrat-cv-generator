"""Default CV Settings view for configuring reusable defaults across new worker CVs."""

import streamlit as st

from config import CURRENCIES, EDUCATION_LEVELS, LANGUAGE_PROFICIENCY_LEVELS, REQUIRED_SKILLS, SKILL_LEVELS
from settings_store import load_default_settings, reset_default_settings, save_default_settings
from views.worker_form import (
    COUNTRY_OPTIONS,
    NATIONALITY_OPTIONS,
    POSITION_OPTIONS,
    RELIGION_OPTIONS,
    _multi_select_with_other,
    _searchable_select_with_other,
    sync_untouched_draft_with_defaults,
)


def render_default_settings_tab() -> None:
    """Render the DEFAULT CV SETTINGS tab."""
    st.markdown("### DEFAULT CV SETTINGS")
    st.caption(
        "Configure commonly repeated values to auto-fill new CV forms. "
        "Full Name, Date of Birth, Contact Number, and all Passport details are always left empty for each worker."
    )

    if "default_settings_draft" not in st.session_state:
        st.session_state["default_settings_draft"] = load_default_settings()
    if "settings_reset_ver" not in st.session_state:
        st.session_state["settings_reset_ver"] = 0

    s = st.session_state["default_settings_draft"]
    sver = st.session_state["settings_reset_ver"]

    # 1. Applicant / Job
    with st.container(border=True):
        st.markdown("#### Applicant / Job")
        c1, c2 = st.columns(2)
        with c1:
            sc1, sc2 = st.columns([2, 1])
            with sc1:
                s["salary"] = st.text_input(
                    "Default Salary",
                    value=s.get("salary", ""),
                    placeholder="e.g. 1000",
                    key=f"def_salary_{sver}",
                )
            with sc2:
                cur_val = s.get("currency", CURRENCIES[0])
                cur_idx = CURRENCIES.index(cur_val) if cur_val in CURRENCIES else 0
                s["currency"] = st.selectbox(
                    "Default Currency",
                    CURRENCIES,
                    index=cur_idx,
                    key=f"def_currency_{sver}",
                )
        with c2:
            s["position"] = _multi_select_with_other(
                "Default Position (select one or more)",
                POSITION_OPTIONS,
                s.get("position", ""),
                f"def_pos_{sver}",
            )
            s["preferred_country"] = _searchable_select_with_other(
                "Default Preferred Country",
                COUNTRY_OPTIONS,
                s.get("preferred_country", ""),
                f"def_cnt_{sver}",
            )

    # 2. Personal Information
    with st.container(border=True):
        st.markdown("#### Personal Information")
        p1, p2 = st.columns(2)
        with p1:
            s["nationality"] = _searchable_select_with_other(
                "Default Nationality",
                NATIONALITY_OPTIONS,
                s.get("nationality", ""),
                f"def_nat_{sver}",
            )
            s["living_town"] = st.text_input(
                "Default Living Town",
                value=s.get("living_town", ""),
                placeholder="e.g. ADAMA",
                key=f"def_town_{sver}",
            )
        with p2:
            cur_rel = (s.get("religion", "") or "").strip().upper()
            rel_idx = RELIGION_OPTIONS.index(cur_rel) if cur_rel in RELIGION_OPTIONS else 0
            s["religion"] = st.selectbox(
                "Default Religion",
                RELIGION_OPTIONS,
                index=rel_idx,
                key=f"def_rel_{sver}",
            )
            s["place_of_birth"] = st.text_input(
                "Default Place of Birth",
                value=s.get("place_of_birth", ""),
                placeholder="e.g. OROMIA",
                key=f"def_pob_{sver}",
            )

    # 3. Passport notice
    st.info(
        "Passport fields (Passport Number, Date of Issue, Date of Expiry, Place of Issue) are never pre-filled "
        "by default settings and must always come from each worker's passport scan or manual entry."
    )

    # 4. Languages & Education
    with st.container(border=True):
        st.markdown("#### Languages & Education")
        prof_opts = [""] + [p["en"] for p in LANGUAGE_PROFICIENCY_LEVELS]
        edu_opts = [""] + [e["en"] for e in EDUCATION_LEVELS]
        l1, l2, l3 = st.columns(3)
        with l1:
            eng_cur = s.get("english_proficiency", "Good")
            s["english_proficiency"] = st.selectbox(
                "Default English Proficiency",
                prof_opts,
                index=prof_opts.index(eng_cur) if eng_cur in prof_opts else 0,
                key=f"def_eng_{sver}",
            )
            amh_cur = s.get("amharic_proficiency", "")
            s["amharic_proficiency"] = st.selectbox(
                "Default Amharic Proficiency",
                prof_opts,
                index=prof_opts.index(amh_cur) if amh_cur in prof_opts else 0,
                key=f"def_amh_{sver}",
            )
        with l2:
            ara_cur = s.get("arabic_proficiency", "Poor")
            s["arabic_proficiency"] = st.selectbox(
                "Default Arabic Proficiency",
                prof_opts,
                index=prof_opts.index(ara_cur) if ara_cur in prof_opts else 0,
                key=f"def_ara_{sver}",
            )
            oro_cur = s.get("oromifa_proficiency", "")
            s["oromifa_proficiency"] = st.selectbox(
                "Default Oromifa Proficiency",
                prof_opts,
                index=prof_opts.index(oro_cur) if oro_cur in prof_opts else 0,
                key=f"def_oro_{sver}",
            )
        with l3:
            edu_cur = s.get("education_level", "High School")
            s["education_level"] = st.selectbox(
                "Default Education Level",
                edu_opts,
                index=edu_opts.index(edu_cur) if edu_cur in edu_opts else 0,
                key=f"def_edu_{sver}",
            )

    # 5. Previous Employment
    with st.container(border=True):
        st.markdown("#### Previous Employment")
        s["first_time"] = st.checkbox(
            "Default to FIRST TIME (No previous employment abroad)",
            value=bool(s.get("first_time", False)),
            key=f"def_ft_{sver}",
        )

    # 6. Skills & Experiences
    with st.container(border=True):
        st.markdown("#### Skills & Experiences (Default Level)")
        skills_map = s.setdefault("skills_yes_no", {sk["en"]: "Non" for sk in REQUIRED_SKILLS})
        valid_lvls = {lvl.lower(): lvl for lvl in SKILL_LEVELS}
        sk_cols = st.columns(3)
        for idx, sk in enumerate(REQUIRED_SKILLS):
            with sk_cols[idx % 3]:
                raw_val = str(skills_map.get(sk["en"], "Non") or "Non").strip()
                if raw_val.upper() == "YES":
                    cur_val = "Expert"
                elif raw_val.upper() == "NO":
                    cur_val = "Non"
                else:
                    cur_val = valid_lvls.get(raw_val.lower(), "Non")
                skills_map[sk["en"]] = st.selectbox(
                    sk["en"],
                    SKILL_LEVELS,
                    index=SKILL_LEVELS.index(cur_val),
                    key=f"def_sk_{idx}_{sver}",
                )

    # 7. Profile Summary
    with st.container(border=True):
        st.markdown("#### Profile Summary")
        s["profile_summary"] = st.text_area(
            "Default Profile Summary (English, Arabic, or Mixed)",
            value=s.get("profile_summary", ""),
            height=95,
            placeholder="Optional reusable summary for new applicants (editable per worker)...",
            key=f"def_summary_{sver}",
        )

    # Action buttons
    b1, b2, b3 = st.columns(3)
    with b1:
        if st.button("SAVE DEFAULT SETTINGS", type="primary", use_container_width=True, key="btn_save_defaults"):
            saved = save_default_settings(s)
            st.session_state["default_settings_draft"] = saved
            sync_untouched_draft_with_defaults()
            st.session_state["default_settings_msg"] = "Default settings saved successfully."
            st.rerun()
    with b2:
        if st.button("UPDATE DEFAULT SETTINGS", use_container_width=True, key="btn_update_defaults"):
            saved = save_default_settings(s)
            st.session_state["default_settings_draft"] = saved
            sync_untouched_draft_with_defaults()
            st.session_state["default_settings_msg"] = "Default settings updated successfully."
            st.rerun()
    with b3:
        if st.button("RESET DEFAULT SETTINGS", use_container_width=True, key="btn_reset_defaults"):
            restored = reset_default_settings()
            st.session_state["default_settings_draft"] = restored
            st.session_state["settings_reset_ver"] = sver + 1
            sync_untouched_draft_with_defaults()
            st.session_state["default_settings_msg"] = "Default settings reset to initial configuration."
            st.rerun()

    msg = st.session_state.pop("default_settings_msg", None)
    if msg:
        st.success(msg)
