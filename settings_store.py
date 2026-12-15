"""Persistent Default CV Settings store for Bisrat Travel Agency Worker CV Generator."""

import json
from typing import Any

from config import BASE_DIR, CURRENCIES, EDUCATION_LEVELS, LANGUAGE_PROFICIENCY_LEVELS, REQUIRED_SKILLS, SKILL_LEVELS

DEFAULT_SETTINGS_FILE = BASE_DIR / "data" / "default_settings.json"


def get_factory_default_settings() -> dict[str, Any]:
    """Return the clean initial default configuration (never includes worker-specific or passport-specific fields)."""
    return {
        "salary": "",
        "currency": CURRENCIES[0],  # "SR"
        "position": "",
        "preferred_country": "",
        "nationality": "",
        "living_town": "",
        "religion": "",
        "place_of_birth": "",
        "english_proficiency": "Good",
        "arabic_proficiency": "Poor",
        "amharic_proficiency": "",
        "oromifa_proficiency": "",
        "education_level": "High School",
        "first_time": False,
        "skills_yes_no": {sk["en"]: "Non" for sk in REQUIRED_SKILLS},
        "profile_summary": "",
    }


def _sanitize_settings(raw: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize loaded settings and strip any forbidden worker/passport-specific keys."""
    base = get_factory_default_settings()
    if not isinstance(raw, dict):
        return base

    prof_opts = {p["en"] for p in LANGUAGE_PROFICIENCY_LEVELS} | {""}
    edu_opts = {e["en"] for e in EDUCATION_LEVELS} | {""}

    base["salary"] = str(raw.get("salary", "") or "").strip()
    cur = str(raw.get("currency", CURRENCIES[0]) or CURRENCIES[0]).strip()
    base["currency"] = cur if cur in CURRENCIES else CURRENCIES[0]
    base["position"] = str(raw.get("position", "") or "").strip()
    base["preferred_country"] = str(raw.get("preferred_country", "") or "").strip()

    base["nationality"] = str(raw.get("nationality", "") or "").strip()
    base["living_town"] = str(raw.get("living_town", "") or "").strip()
    rel = str(raw.get("religion", "") or "").strip().upper()
    base["religion"] = rel if rel in ("", "MUSLIM", "CHRISTIAN") else ""
    base["place_of_birth"] = str(raw.get("place_of_birth", "") or "").strip()

    eng = str(raw.get("english_proficiency", base["english_proficiency"]) or "").strip()
    ara = str(raw.get("arabic_proficiency", base["arabic_proficiency"]) or "").strip()
    amh = str(raw.get("amharic_proficiency", base["amharic_proficiency"]) or "").strip()
    oro = str(raw.get("oromifa_proficiency", base["oromifa_proficiency"]) or "").strip()
    edu = str(raw.get("education_level", base["education_level"]) or "").strip()
    base["english_proficiency"] = eng if eng in prof_opts else base["english_proficiency"]
    base["arabic_proficiency"] = ara if ara in prof_opts else base["arabic_proficiency"]
    base["amharic_proficiency"] = amh if amh in prof_opts else base["amharic_proficiency"]
    base["oromifa_proficiency"] = oro if oro in prof_opts else base["oromifa_proficiency"]
    base["education_level"] = edu if edu in edu_opts else base["education_level"]

    base["first_time"] = bool(raw.get("first_time", False))

    raw_skills = raw.get("skills_yes_no", {})
    if isinstance(raw_skills, dict):
        valid_lvls = {lvl.lower(): lvl for lvl in SKILL_LEVELS}
        cleaned_skills = {}
        for sk in REQUIRED_SKILLS:
            rv = str(raw_skills.get(sk["en"], "Non") or "Non").strip()
            if rv.upper() == "YES":
                cleaned_skills[sk["en"]] = "Expert"
            elif rv.upper() == "NO":
                cleaned_skills[sk["en"]] = "Non"
            elif rv.lower() in valid_lvls:
                cleaned_skills[sk["en"]] = valid_lvls[rv.lower()]
            else:
                cleaned_skills[sk["en"]] = "Non"
        base["skills_yes_no"] = cleaned_skills

    base["profile_summary"] = str(raw.get("profile_summary", "") or "")
    return base


def load_default_settings() -> dict[str, Any]:
    """Load saved default CV settings from disk, falling back to factory defaults."""
    if not DEFAULT_SETTINGS_FILE.exists():
        return get_factory_default_settings()
    try:
        data = json.loads(DEFAULT_SETTINGS_FILE.read_text(encoding="utf-8"))
        return _sanitize_settings(data)
    except Exception:
        return get_factory_default_settings()


def save_default_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Persist sanitized default CV settings to disk."""
    clean = _sanitize_settings(settings)
    DEFAULT_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
    DEFAULT_SETTINGS_FILE.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    return clean


def reset_default_settings() -> dict[str, Any]:
    """Restore factory default CV settings and persist to disk."""
    factory = get_factory_default_settings()
    return save_default_settings(factory)
