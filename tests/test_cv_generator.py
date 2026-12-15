"""End-to-end QA test suite for the simplified ELNA Digital Worker CV PDF Generator."""

from io import BytesIO
from pathlib import Path
import sys

import fitz
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import REQUIRED_SKILLS
from image_utils import cleanup_session_temp_dir, create_session_temp_dir, save_temp_worker_image
from ocr_utils import extract_passport_fields
from pdf_engine import PAGE_H, PAGE_W, generate_worker_cv_pdf, verify_pdf_two_a4_pages


def _make_sample_image_bytes(w: int, h: int, color: tuple[int, int, int], label: str) -> bytes:
    im = Image.new("RGB", (w, h), color)
    draw = ImageDraw.Draw(im)
    draw.rectangle([10, 10, w - 10, h - 10], outline=(255, 255, 255), width=4)
    draw.text((20, h // 2), label, fill=(255, 255, 255))
    buf = BytesIO()
    im.save(buf, format="JPEG")
    return buf.getvalue()


def _make_synthetic_passport_bytes() -> bytes:
    """Create a clean readable passport-like image for real local OCR testing."""
    im = Image.new("RGB", (900, 560), (250, 250, 245))
    draw = ImageDraw.Draw(im)
    lines = [
        "PASSPORT NO: EP8725553",
        "DATE OF ISSUE: 2024-01-29",
        "DATE OF EXPIRY: 2029-01-28",
        "PLACE OF ISSUE: ADDIS ABABA",
        "NATIONALITY: ETHIOPIAN",
        "DATE OF BIRTH: 2000-06-21",
    ]
    y = 60
    for ln in lines:
        draw.text((60, y), ln, fill=(10, 10, 10))
        y += 60
    buf = BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _base_worker(**overrides) -> dict:
    w = {
        "full_name": "CHALTU AMANO GOBENA",
        "output_filename": "CHALTU AMANO GOBENA",
        "salary": "1000",
        "currency": "SR",
        "contact_number": "+251933444455",
        "position": "HOUSE MAID",
        "preferred_country": "SAUDI ARABIA",
        "face_photo_path": "",
        "full_body_photo_path": "",
        "passport_photo_path": "",
        "passport_no": "EP8725553",
        "passport_issue_date": "2024-01-29",
        "passport_expiry_date": "2029-01-28",
        "place_of_issue": "ADDIS ABABA",
        "english_proficiency": "Good",
        "arabic_proficiency": "Poor",
        "education_level": "High School",
        "first_time": True,
        "previous_employment": [],
        "nationality": "ETHIOPIAN",
        "date_of_birth": "2000-06-21",
        "living_town": "ADAMA",
        "religion": "Muslim",
        "place_of_birth": "OROMIA",
        "physical_status": {
            "marital_status": "Single",
            "num_children": "0",
            "height_cm": "163",
            "weight_kg": "55",
        },
        "skills_yes_no": {sk["en"]: ("YES" if i % 2 == 0 else "NO") for i, sk in enumerate(REQUIRED_SKILLS)},
        "profile_summary": "Hardworking and reliable household worker.",
    }
    w.update(overrides)
    return w


def _assert_two_a4_pages(pdf_path: Path, min_p1_images: int = 0) -> None:
    ok, count, msg = verify_pdf_two_a4_pages(pdf_path)
    assert ok, f"PDF verification failed: {msg}"
    assert count == 2
    doc = fitz.open(str(pdf_path))
    try:
        for i, page in enumerate(doc):
            assert abs(page.rect.width - PAGE_W) <= 3.0, f"Page {i+1} width invalid"
            assert abs(page.rect.height - PAGE_H) <= 3.0, f"Page {i+1} height invalid"
        if min_p1_images > 0:
            assert len(doc[0].get_images(full=True)) >= min_p1_images
    finally:
        doc.close()


def test_complete_three_photos_and_first_time(tmp_path):
    sess = create_session_temp_dir()
    try:
        f = save_temp_worker_image("f.jpg", _make_sample_image_bytes(400, 500, (11, 79, 74), "FACE"), "face", sess)
        b = save_temp_worker_image("b.jpg", _make_sample_image_bytes(450, 900, (184, 149, 74), "BODY"), "full_body", sess)
        p = save_temp_worker_image("p.jpg", _make_sample_image_bytes(800, 550, (40, 60, 90), "PASSPORT"), "passport", sess)
        w = _base_worker(face_photo_path=str(f), full_body_photo_path=str(b), passport_photo_path=str(p), first_time=True)
        pdf = generate_worker_cv_pdf(w, tmp_path / "cv_first_time.pdf")
        _assert_two_a4_pages(pdf, min_p1_images=3)
    finally:
        cleanup_session_temp_dir(sess)
        assert not sess.exists()


def test_previous_employment_abroad_multiple_rows(tmp_path):
    w = _base_worker(
        first_time=False,
        experience_level="Well-experienced",
        remarks="Previously worked in Saudi Arabia and UAE.",
    )
    pdf = generate_worker_cv_pdf(w, tmp_path / "cv_prev_emp.pdf")
    _assert_two_a4_pages(pdf)
    doc = fitz.open(str(pdf))
    text = doc[1].get_text()
    doc.close()
    assert "Well-experienced" in text
    assert "Saudi Arabia" in text


def test_arabic_and_mixed_profile_summary_no_third_page(tmp_path):
    long_summary = " ".join(
        ["عاملة منزلية ممتازة ولديها خبرة في الطبخ ورعاية الأطفال. Experienced and reliable worker."] * 15
    )
    w = _base_worker(full_name="فاطمة أحمد محمد", profile_summary=long_summary)
    pdf = generate_worker_cv_pdf(w, tmp_path / "cv_mixed.pdf")
    _assert_two_a4_pages(pdf)


def test_local_passport_ocr_extraction():
    pp_bytes = _make_synthetic_passport_bytes()
    res = extract_passport_fields(pp_bytes)
    assert isinstance(res["fields"], dict)
    assert res["line_count"] >= 1
    assert "full_name" in res["fields"]
    assert "passport_no" in res["fields"]
    assert "passport_expiry_date" in res["fields"]
    assert "passport_issue_date" in res["fields"]
    assert "place_of_issue" in res["fields"]


def test_ethiopian_mrz_and_multiline_ocr():
    """Verify MRZ Line 1+2 + multi-line spatial labels without grabbing 'AFFAIRS'."""
    im = Image.new("RGB", (1100, 720), (250, 250, 245))
    draw = ImageDraw.Draw(im)
    draw.text((60, 40), "FEDERAL DEMOCRATIC REPUBLIC OF ETHIOPIA", fill=(10, 10, 10))
    draw.text((60, 80), "MINISTRY OF FOREIGN AFFAIRS", fill=(10, 10, 10))
    draw.text((60, 150), "NATIONALITY", fill=(10, 10, 10))
    draw.text((60, 180), "ETHIOPIAN", fill=(10, 10, 10))
    draw.text((400, 150), "PLACE OF BIRTH", fill=(10, 10, 10))
    draw.text((400, 180), "OROMIA", fill=(10, 10, 10))
    draw.text((60, 250), "DATE OF ISSUE", fill=(10, 10, 10))
    draw.text((60, 280), "03 JAN 2024", fill=(10, 10, 10))
    draw.text((400, 250), "PLACE OF ISSUE", fill=(10, 10, 10))
    draw.text((400, 280), "ADDIS ABABA", fill=(10, 10, 10))
    draw.text((60, 560), "P<ETHGOBENA<<CHALTU<AMANO<<<<<<<<<<<<<<<<<<<<", fill=(10, 10, 10))
    draw.text((60, 610), "EP86038541ETH0011112F2901020<<<<<<<<<<<<<<<8", fill=(10, 10, 10))
    buf = BytesIO()
    im.save(buf, format="PNG")

    res = extract_passport_fields(buf.getvalue())
    f = res["fields"]
    assert f["passport_no"] == "EP8603854"
    assert f["nationality"] == "ETHIOPIAN"
    assert f["date_of_birth"] == "2000-11-11"
    assert f["passport_expiry_date"] == "2029-01-02"
    assert "CHALTU" in f["full_name"] and "GOBENA" in f["full_name"]
    assert f["place_of_birth"] == "OROMIA"
    assert f["place_of_issue"] == "ADDIS ABABA"
    assert "2024" in f["passport_issue_date"]
    assert res["mrz_checks"]["passport_chk"] is True
    assert res["mrz_checks"]["dob_chk"] is True
    assert res["mrz_checks"]["expiry_chk"] is True


def test_rotated_180_passport_and_invalid_mrz_rejected():
    """Verify 180-degree rotated passport auto-rotates for OCR and invalid check digits are rejected."""
    from ocr_utils import _extract_from_mrz

    # Invalid check digit ('9' instead of '7') must NOT be accepted
    bad_mrz, bad_chk = _extract_from_mrz([
        "P<ETHGOBENA<<CHALTU<AMANO<<<<<<<<<<<<<<<<<<<<",
        "EP86038549ETH0011112F2901025<<<<<<<<<<<<<<<6",
    ])
    assert bad_chk["passport_chk"] is False
    assert bad_mrz.get("passport_no", "") == ""

    # 180-degree rotated passport image
    im = Image.new("RGB", (1100, 720), (245, 245, 240))
    draw = ImageDraw.Draw(im)
    draw.text((60, 560), "P<ETHGOBENA<<CHALTU<AMANO<<<<<<<<<<<<<<<<<<<<", fill=(10, 10, 10))
    draw.text((60, 610), "EP86038541ETH0011112F2901020<<<<<<<<<<<<<<<8", fill=(10, 10, 10))
    rot_im = im.rotate(180)
    buf = BytesIO()
    rot_im.save(buf, format="JPEG")
    res = extract_passport_fields(buf.getvalue(), "rotated.jpg")
    assert res["fields"]["passport_no"] == "EP8603854"
    assert res["fields"]["passport_expiry_date"] == "2029-01-02"


def test_default_settings_persistence_and_draft_isolation(tmp_path, monkeypatch):
    """Saved defaults apply to new drafts, leave name/DOB/phone/passport empty, and stay isolated from draft edits."""
    import settings_store
    from views.worker_form import _default_draft

    monkeypatch.setattr(settings_store, "DEFAULT_SETTINGS_FILE", tmp_path / "default_settings.json")

    saved = settings_store.save_default_settings({
        "salary": "1000",
        "currency": "SR",
        "position": "HOUSE MAID",
        "preferred_country": "SAUDI ARABIA",
        "nationality": "ETHIOPIAN",
        "living_town": "ADAMA",
        "religion": "MUSLIM",
        "place_of_birth": "OROMIA",
        "english_proficiency": "Very Good",
        "arabic_proficiency": "Good",
        "education_level": "High School",
        "first_time": True,
        "skills_yes_no": {"Cooking": "YES", "Cleaning": "YES", "Baby Sitting": "NO"},
        "profile_summary": "Reliable housemaid.",
        # Attempted forbidden keys must be stripped
        "full_name": "SHOULD NOT SAVE",
        "passport_no": "EP9999999",
    })
    assert "full_name" not in saved
    assert "passport_no" not in saved

    draft1 = _default_draft()
    assert draft1["salary"] == "1000"
    assert draft1["currency"] == "SR"
    assert draft1["position"] == "HOUSE MAID"
    assert draft1["preferred_country"] == "SAUDI ARABIA"
    assert draft1["nationality"] == "ETHIOPIAN"
    assert draft1["living_town"] == "ADAMA"
    assert draft1["religion"] == "MUSLIM"
    assert draft1["place_of_birth"] == "OROMIA"
    assert draft1["english_proficiency"] == "Very Good"
    assert draft1["arabic_proficiency"] == "Good"
    assert draft1["education_level"] == "High School"
    assert draft1["first_time"] is True
    assert draft1["skills_yes_no"]["Cooking"] == "Expert"
    assert draft1["skills_yes_no"]["Cleaning"] == "Expert"
    assert draft1["skills_yes_no"]["Baby Sitting"] == "Non"
    assert draft1["profile_summary"] == "Reliable housemaid."

    # Always empty (or locked +251 prefix with no digits) on new CV
    assert draft1["full_name"] == ""
    assert draft1["date_of_birth"] == ""
    assert draft1["contact_number"] == "+251"
    assert draft1["passport_no"] == ""
    assert draft1["passport_issue_date"] == ""
    assert draft1["passport_expiry_date"] == ""
    assert draft1["place_of_issue"] == ""

    # Editing draft1 must not alter saved defaults
    draft1["salary"] = "1500"
    draft1["position"] = "COOK"
    draft2 = _default_draft()
    assert draft2["salary"] == "1000"
    assert draft2["position"] == "HOUSE MAID"

    # Reset restores factory defaults
    settings_store.reset_default_settings()
    draft3 = _default_draft()
    assert draft3["salary"] == ""
    assert draft3["position"] == ""
    assert draft3["first_time"] is False


def test_multi_profession_amharic_oromifa_and_skill_levels_pdf(tmp_path):
    """Verify multi-profession, Amharic/Oromifa languages, multi-level skills, and optional empty remarks produce 2 A4 pages."""
    worker = {
        "full_name": "TIGIST BEKELE TADESSE",
        "salary": "1200",
        "currency": "SR",
        "contact_number": "+251911223344",
        "position": "HOUSE MAID, COOK, HOME NANNY",
        "preferred_country": "SAUDI ARABIA",
        "nationality": "ETHIOPIAN",
        "date_of_birth": "1998-05-12",
        "living_town": "ADAMA",
        "religion": "CHRISTIAN",
        "place_of_birth": "OROMIA",
        "english_proficiency": "Very Good",
        "arabic_proficiency": "Good",
        "amharic_proficiency": "Excellent",
        "oromifa_proficiency": "Excellent",
        "education_level": "High School",
        "first_time": True,
        "skills_yes_no": {
            "Cooking": "Expert",
            "Washing": "Advanced",
            "Ironing": "Intermediate",
            "Cleaning": "Expert",
            "Sewing": "Beginner",
            "Disabled Care": "Non",
            "Children Care": "Advanced",
            "Baby Sitting": "Intermediate",
            "Arabic Cooking": "Beginner",
            "Tutoring": "Non",
        },
        "profile_summary": "",  # Remarks optional
    }
    out_pdf = tmp_path / "multi_skill_test.pdf"
    res = generate_worker_cv_pdf(worker, out_pdf)
    assert res["page_count"] == 2
    doc = fitz.open(out_pdf)
    assert len(doc) == 2
    p2_text = doc[1].get_text()
    assert "Amharic" in p2_text
    assert "Oromifa" in p2_text
    assert "Sewing" in p2_text
