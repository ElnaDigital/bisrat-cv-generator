"""Local Passport OCR with OpenCV preprocessing, PDF support, and ICAO 9303 MRZ check-digit validation."""

from io import BytesIO
import json
import os
import re
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageOps
from rapidocr_onnxruntime import RapidOCR

_OCR_ENGINE: RapidOCR | None = None

_COUNTRY_TO_NATIONALITY = {
    "ETH": "ETHIOPIAN",
    "KEN": "KENYAN",
    "UGA": "UGANDAN",
    "PHL": "FILIPINO",
    "IDN": "INDONESIAN",
    "LKA": "SRI LANKAN",
    "IND": "INDIAN",
    "BGD": "BANGLADESHI",
    "NPL": "NEPALESE",
    "PAK": "PAKISTANI",
    "EGY": "EGYPTIAN",
    "SDN": "SUDANESE",
    "ERI": "ERITREAN",
    "TZA": "TANZANIAN",
    "RWA": "RWANDAN",
    "GHA": "GHANAIAN",
    "NGA": "NIGERIAN",
    "VNM": "VIETNAMESE",
    "MMR": "MYANMAR",
}

_NOISE_WORDS = {
    "MINISTRY", "FOREIGN", "AFFAIRS", "PASSPORT", "REPUBLIC", "FEDERAL",
    "DEMOCRATIC", "IMMIGRATION", "CITIZENSHIP", "SERVICE", "AUTHORITY",
    "DATE", "ISSUE", "EXPIRY", "BIRTH", "PLACE", "NATIONALITY", "SURNAME",
    "GIVEN", "NAMES", "SEX", "TYPE", "CODE", "COUNTRY", "HOLDER", "SIGNATURE",
}

_DATE_REGEX = re.compile(
    r"\b(\d{4}[-/.]\d{2}[-/.]\d{2}|\d{2}[-/.]\d{2}[-/.]\d{4}|\d{1,2}\s*[A-Z]{3}(?:\s*/\s*[A-Z]{3})?\s*\d{2,4})\b",
    re.I,
)

_MONTHS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

_NUM_CONFUSION = str.maketrans({"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "G": "6", "B": "8"})
_ALPHA_CONFUSION = str.maketrans({"0": "O", "1": "I", "5": "S", "8": "B"})


def _get_ocr() -> RapidOCR:
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def load_passport_image(raw_bytes: bytes, filename: str = "") -> Image.Image:
    """Load JPG/PNG/WebP or page 1 of a PDF passport scan with EXIF orientation applied."""
    if filename.lower().endswith(".pdf") or raw_bytes[:4] == b"%PDF":
        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        try:
            page = doc[0]
            pix = page.get_pixmap(matrix=fitz.Matrix(220 / 72.0, 220 / 72.0), alpha=False)
            return Image.open(BytesIO(pix.tobytes("png"))).convert("RGB")
        finally:
            doc.close()
    img = Image.open(BytesIO(raw_bytes))
    img.load()
    return ImageOps.exif_transpose(img).convert("RGB")


def preprocess_for_ocr(pil_img: Image.Image) -> np.ndarray:
    """Create an enhanced copy for OCR (upscale, denoise, CLAHE contrast) without altering original."""
    rgb = np.array(pil_img)
    h, w = rgb.shape[:2]
    if max(h, w) < 1400:
        scale = 1600.0 / max(h, w)
        rgb = cv2.resize(rgb, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    # Mild edge-preserving bilateral denoise
    denoised = cv2.bilateralFilter(rgb, d=5, sigmaColor=35, sigmaSpace=35)

    # CLAHE on L-channel for crisp contrast on faded/uneven scans
    lab = cv2.cvtColor(denoised, cv2.COLOR_RGB2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_eq = clahe.apply(l_ch)
    enhanced = cv2.cvtColor(cv2.merge((l_eq, a_ch, b_ch)), cv2.COLOR_LAB2RGB)
    return enhanced


def _mrz_check_digit(field: str) -> int:
    """Compute ICAO 9303 Mod-10 check digit with weights 7, 3, 1."""
    weights = (7, 3, 1)
    total = 0
    for idx, ch in enumerate(field):
        if "0" <= ch <= "9":
            val = ord(ch) - ord("0")
        elif "A" <= ch <= "Z":
            val = ord(ch) - ord("A") + 10
        elif ch == "<":
            val = 0
        else:
            return -1
        total += val * weights[idx % 3]
    return total % 10


def _validate_mrz_numeric(raw_val: str, raw_chk: str) -> tuple[str, bool]:
    """Validate a numeric MRZ field against its check digit, resolving O/0 and I/1 only if check passes."""
    if _mrz_check_digit(raw_val) == (ord(raw_chk) - ord("0") if raw_chk.isdigit() else -1):
        return raw_val, True
    fixed_val = raw_val.translate(_NUM_CONFUSION)
    fixed_chk = raw_chk.translate(_NUM_CONFUSION)
    if fixed_chk.isdigit() and _mrz_check_digit(fixed_val) == int(fixed_chk):
        return fixed_val, True
    return "", False


def _parse_mrz_date(yymmdd: str, is_expiry: bool = False) -> str:
    if not re.fullmatch(r"\d{6}", yymmdd):
        return ""
    yy, mm, dd = int(yymmdd[0:2]), int(yymmdd[2:4]), int(yymmdd[4:6])
    if not (1 <= mm <= 12 and 1 <= dd <= 31):
        return ""
    if is_expiry:
        yyyy = 2000 + yy if yy <= 50 else 1900 + yy
    else:
        yyyy = 2000 + yy if yy <= 28 else 1900 + yy
    return f"{yyyy:04d}-{mm:02d}-{dd:02d}"


def _extract_from_mrz(lines: list[str]) -> tuple[dict[str, str], dict[str, bool]]:
    """Parse TD3 2-line MRZ with ICAO 9303 check-digit validation."""
    out: dict[str, str] = {}
    checks: dict[str, bool] = {"mrz_found": False, "passport_chk": False, "dob_chk": False, "expiry_chk": False}
    cleaned = [re.sub(r"\s+", "", ln.upper()).replace("○", "O").replace("〇", "O") for ln in lines]
    mrz_lines = [ln for ln in cleaned if len(ln) >= 32 and "<" in ln]

    for ln in mrz_lines:
        # Line 1: P<ETHLASTNAME<<FIRSTNAME<MIDDLE<<<<
        m1 = re.match(r"^P[A-Z0-9<]([A-Z0-9]{3})([A-Z0-9<]{5,})", ln)
        if m1 and "<" in m1.group(2):
            checks["mrz_found"] = True
            country_code = m1.group(1).translate(_ALPHA_CONFUSION)
            raw_name = m1.group(2).translate(_ALPHA_CONFUSION)
            parts = raw_name.split("<<", 1) if "<<" in raw_name else raw_name.split("<", 1)
            surname = parts[0].replace("<", " ").strip()
            given = parts[1].replace("<", " ").strip() if len(parts) > 1 else ""
            full_name = " ".join(p for p in (given, surname) if p).strip()
            if full_name:
                out["full_name"] = re.sub(r"\s+", " ", full_name)
            if country_code in _COUNTRY_TO_NATIONALITY and not out.get("nationality"):
                out["nationality"] = _COUNTRY_TO_NATIONALITY[country_code]

        # Line 2: 9-char passport + 1 chk + 3 nat + 6 dob + 1 chk + 1 sex + 6 exp + 1 chk
        if len(ln) >= 28 and not ln.startswith("P<"):
            pp_raw = ln[0:9]
            pp_chk = ln[9:10]
            nat_raw = ln[10:13].translate(_ALPHA_CONFUSION)
            dob_raw = ln[13:19]
            dob_chk = ln[19:20]
            exp_raw = ln[21:27]
            exp_chk = ln[27:28]

            # Passport check digit validation
            pp_chk_fixed = pp_chk.translate(_NUM_CONFUSION)
            if pp_chk_fixed.isdigit() and _mrz_check_digit(pp_raw) == int(pp_chk_fixed):
                out["passport_no"] = pp_raw.replace("<", "").strip()
                checks["passport_chk"] = True
                checks["mrz_found"] = True

            if nat_raw in _COUNTRY_TO_NATIONALITY:
                out["nationality"] = _COUNTRY_TO_NATIONALITY[nat_raw]

            dob_val, dob_ok = _validate_mrz_numeric(dob_raw, dob_chk)
            if dob_ok:
                parsed_dob = _parse_mrz_date(dob_val, is_expiry=False)
                if parsed_dob:
                    out["date_of_birth"] = parsed_dob
                    checks["dob_chk"] = True

            exp_val, exp_ok = _validate_mrz_numeric(exp_raw, exp_chk)
            if exp_ok:
                parsed_exp = _parse_mrz_date(exp_val, is_expiry=True)
                if parsed_exp:
                    out["passport_expiry_date"] = parsed_exp
                    checks["expiry_chk"] = True

    return out, checks


def _normalize_date_str(raw: str) -> str:
    s = re.sub(r"\s+", " ", raw.strip().upper())
    m1 = re.fullmatch(r"(\d{4})[-/.](\d{2})[-/.](\d{2})", s)
    if m1:
        return f"{m1.group(1)}-{m1.group(2)}-{m1.group(3)}"
    m2 = re.fullmatch(r"(\d{2})[-/.](\d{2})[-/.](\d{4})", s)
    if m2:
        return f"{m2.group(3)}-{m2.group(2)}-{m2.group(1)}"
    m3 = re.fullmatch(r"(\d{1,2})\s*([A-Z]{3})(?:\s*/\s*[A-Z]{3})?\s*(\d{2,4})", s)
    if m3 and m3.group(2) in _MONTHS:
        dd = int(m3.group(1))
        mm = _MONTHS[m3.group(2)]
        yr = int(m3.group(3))
        if yr < 100:
            yr = 2000 + yr if yr <= 50 else 1900 + yr
        if 1 <= dd <= 31:
            return f"{yr:04d}-{mm:02d}-{dd:02d}"
    return raw.strip()


def _clean_value(val: str) -> str:
    val = re.sub(r"[^\x20-\x7E]", " ", val)
    val = re.sub(r"\s+", " ", val).strip(" :.-/")
    if not val:
        return ""
    words = [w for w in val.split() if w.upper() not in _NOISE_WORDS]
    return " ".join(words).strip()


def _find_nearby_value(boxes: list[dict[str, Any]], label_re: re.Pattern, value_mode: str = "text") -> str:
    for i, b in enumerate(boxes):
        txt = b["text"]
        m = label_re.search(txt)
        if not m:
            continue

        after = txt[m.end():].strip(" :.-")
        if value_mode == "date":
            dm = _DATE_REGEX.search(after)
            if dm:
                return _normalize_date_str(dm.group(1))
        elif after and len(_clean_value(after)) >= 2:
            return _clean_value(after)

        bx_cx, bx_cy, bx_h = b["cx"], b["cy"], max(12.0, b["h"])
        candidates = []
        for j, nb in enumerate(boxes):
            if j == i:
                continue
            dy = nb["cy"] - bx_cy
            dx = nb["cx"] - bx_cx
            same_row_right = abs(dy) <= bx_h * 0.9 and dx > 0
            below = 0 < dy <= bx_h * 5.5 and abs(dx) <= max(240.0, b["w"] * 1.8)
            if same_row_right or below:
                candidates.append((dy if dy > 0 else 0.0, abs(dx), nb["text"]))

        candidates.sort(key=lambda x: (x[0], x[1]))
        for _, _, cand_txt in candidates:
            if value_mode == "date":
                dm = _DATE_REGEX.search(cand_txt)
                if dm:
                    return _normalize_date_str(dm.group(1))
            else:
                cleaned = _clean_value(cand_txt)
                if cleaned and len(cleaned) >= 2 and not label_re.search(cand_txt):
                    return cleaned
    return ""


def _run_ocr_boxes(np_img: np.ndarray) -> tuple[list[dict[str, Any]], list[str]]:
    ocr = _get_ocr()
    result, _ = ocr(np_img)
    boxes: list[dict[str, Any]] = []
    if result:
        for item in result:
            if len(item) >= 2 and isinstance(item[1], str):
                coords = item[0]
                txt = item[1].strip()
                if not txt:
                    continue
                xs = [pt[0] for pt in coords]
                ys = [pt[1] for pt in coords]
                boxes.append({
                    "text": txt,
                    "cx": sum(xs) / 4.0,
                    "cy": sum(ys) / 4.0,
                    "w": max(xs) - min(xs),
                    "h": max(ys) - min(ys),
                })
        boxes.sort(key=lambda b: (round(b["cy"] / 15.0), b["cx"]))
    return boxes, [b["text"] for b in boxes]


def extract_passport_fields(image_bytes: bytes, filename: str = "") -> dict[str, Any]:
    """Run local OCR with preprocessing, orientation check, and ICAO MRZ check-digit validation."""
    pil_img = load_passport_image(image_bytes, filename)
    proc_np = preprocess_for_ocr(pil_img)
    boxes, lines = _run_ocr_boxes(proc_np)
    mrz, mrz_checks = _extract_from_mrz(lines)

    # Auto-detect 90/180/270 rotation if no MRZ was found on initial pass
    if not mrz_checks["mrz_found"]:
        for angle in (180, 90, 270):
            rot_pil = pil_img.rotate(-angle, expand=True)
            rot_np = preprocess_for_ocr(rot_pil)
            r_boxes, r_lines = _run_ocr_boxes(rot_np)
            r_mrz, r_checks = _extract_from_mrz(r_lines)
            if r_checks["mrz_found"] or len(r_lines) > len(lines) + 3:
                boxes, lines, mrz, mrz_checks = r_boxes, r_lines, r_mrz, r_checks
                proc_np = rot_np
                break

    # Dedicated bottom-35% high-contrast MRZ strip pass if MRZ still incomplete
    if not (mrz_checks["passport_chk"] and mrz_checks["expiry_chk"]):
        h_p = proc_np.shape[0]
        mrz_crop = proc_np[int(h_p * 0.65):, :]
        _, mrz_strip_lines = _run_ocr_boxes(mrz_crop)
        strip_mrz, strip_checks = _extract_from_mrz(mrz_strip_lines)
        for k, v in strip_mrz.items():
            if v and not mrz.get(k):
                mrz[k] = v
        for k, v in strip_checks.items():
            mrz_checks[k] = mrz_checks.get(k, False) or v

    extracted: dict[str, str] = {
        "full_name": mrz.get("full_name", ""),
        "passport_no": mrz.get("passport_no", ""),
        "passport_issue_date": "",
        "passport_expiry_date": mrz.get("passport_expiry_date", ""),
        "place_of_issue": "",
        "nationality": mrz.get("nationality", ""),
        "date_of_birth": mrz.get("date_of_birth", ""),
        "place_of_birth": "",
    }

    full_text = "\n".join(lines)

    if not extracted["passport_no"]:
        m_pp = re.search(r"PASSPORT\s*(?:NO\.?|NUMBER)?\s*[:\-]?\s*([A-Z]{1,3}\d{5,10}|\d{6,10})", full_text, re.I)
        if m_pp:
            extracted["passport_no"] = m_pp.group(1).strip().upper()

    if not extracted["full_name"]:
        surname = _find_nearby_value(boxes, re.compile(r"SURNAME", re.I), "text")
        given = _find_nearby_value(boxes, re.compile(r"GIVEN\s*NAME", re.I), "text")
        if surname or given:
            extracted["full_name"] = " ".join(p for p in (given, surname) if p).strip()

    extracted["passport_issue_date"] = _find_nearby_value(
        boxes, re.compile(r"(?:DATE\s*OF\s*ISS\w*|ISSUED\s*ON|ISSUE\s*DATE)", re.I), "date"
    )
    if not extracted["passport_issue_date"]:
        all_dates = [_normalize_date_str(m.group(1)) for m in _DATE_REGEX.finditer(full_text)]
        dob = extracted["date_of_birth"]
        exp = extracted["passport_expiry_date"]
        for d in all_dates:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and d != dob and d != exp:
                if (not dob or d > dob) and (not exp or d < exp):
                    extracted["passport_issue_date"] = d
                    break

    if not extracted["passport_expiry_date"]:
        extracted["passport_expiry_date"] = _find_nearby_value(
            boxes, re.compile(r"(?:DATE\s*OF\s*EXP\w*|EXPIRY\s*DATE|VALID\s*UNTIL)", re.I), "date"
        )
    if not extracted["date_of_birth"]:
        extracted["date_of_birth"] = _find_nearby_value(
            boxes, re.compile(r"(?:DATE\s*OF\s*BIRTH|BIRTH\s*DATE|DOB)", re.I), "date"
        )

    extracted["place_of_issue"] = _find_nearby_value(
        boxes, re.compile(r"(?:PLACE\s*OF\s*ISS\w*|ISSUING\s*(?:OFFICE|AUTH\w*)|AUTHORITY|ISSUED\s*AT)", re.I), "text"
    )
    extracted["place_of_birth"] = _find_nearby_value(
        boxes, re.compile(r"(?:PLACE\s*OF\s*BIRTH|BIRTH\s*PLACE)", re.I), "text"
    )
    if not extracted["nationality"]:
        nat = _find_nearby_value(boxes, re.compile(r"NATIONALITY", re.I), "text")
        if nat:
            extracted["nationality"] = nat

    return {
        "fields": extracted,
        "mrz_checks": mrz_checks,
        "raw_text": full_text,
        "line_count": len(lines),
    }


def extract_passport_with_gemini(image_bytes: bytes, filename: str = "", api_key: str = "") -> dict[str, Any]:
    """Extract passport fields using Google Gemini 3.5 Flash Lite multimodal vision."""
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        raise ValueError("Gemini API key is not configured.")

    from google import genai
    from google.genai import types

    pil_img = load_passport_image(image_bytes, filename)
    buf = BytesIO()
    pil_img.save(buf, format="JPEG", quality=92)

    prompt = (
        "Read this passport information page carefully (including the 2-line MRZ at the bottom). "
        "Return ONLY a JSON object with these exact string keys: "
        "full_name, passport_no, passport_issue_date, passport_expiry_date, "
        "place_of_issue, nationality, date_of_birth, place_of_birth. "
        "Rules: "
        "1) Format all dates as YYYY-MM-DD when complete. "
        "2) Never invent or guess unreadable or missing values — return empty string '' for any uncertain field. "
        "3) Do not confuse Date of Birth, Date of Issue, and Date of Expiry. "
        "4) For nationality, return the nationality (e.g. ETHIOPIAN), not ministry/header text."
    )

    client = genai.Client(api_key=key)
    last_err = None
    resp = None
    for model_name in ("gemini-3.5-flash-lite", "gemini-2.5-flash"):
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.0,
                ),
            )
            break
        except Exception as exc:
            last_err = exc
    if resp is None:
        raise RuntimeError(f"Gemini vision failed: {last_err}")

    data = json.loads(resp.text or "{}")
    fields = {
        k: str(data.get(k) or "").strip()
        for k in (
            "full_name", "passport_no", "passport_issue_date", "passport_expiry_date",
            "place_of_issue", "nationality", "date_of_birth", "place_of_birth",
        )
    }
    return {
        "fields": fields,
        "mrz_checks": {"gemini_ai": True},
        "raw_text": resp.text or "",
        "line_count": len(fields),
    }


def extract_passport_smart(image_bytes: bytes, filename: str = "", api_key: str = "") -> dict[str, Any]:
    """Combined OCR: runs local RapidOCR + ICAO MRZ validation, and merges Gemini 3.5 Flash Lite when key is present."""
    local_res = extract_passport_fields(image_bytes, filename)
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if not key:
        return local_res

    try:
        ai_res = extract_passport_with_gemini(image_bytes, filename, key)
    except Exception:
        # Silently fall back to local OCR if Gemini quota/network fails
        return local_res

    merged = dict(local_res["fields"])
    ai_fields = ai_res["fields"]
    mrz_checks = local_res.get("mrz_checks", {})

    for k, ai_val in ai_fields.items():
        if not ai_val:
            continue
        # Preserve MRZ check-digit validated fields; let Gemini fill blanks or non-MRZ fields
        is_mrz_verified = (
            (k == "passport_no" and mrz_checks.get("passport_chk"))
            or (k == "date_of_birth" and mrz_checks.get("dob_chk"))
            or (k == "passport_expiry_date" and mrz_checks.get("expiry_chk"))
        )
        if not merged.get(k) or not is_mrz_verified:
            merged[k] = ai_val

    return {
        "fields": merged,
        "mrz_checks": {**mrz_checks, "gemini_ai": True},
        "raw_text": local_res["raw_text"],
        "line_count": local_res["line_count"],
    }
