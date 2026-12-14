# ELNA Digital — Professional Worker CV Generator

A production-oriented Python & Streamlit web application for recruitment agencies to register domestic and employment candidates, manage three independent candidate photographs (face, full-body, passport scan), and generate **strictly 2-page A4 bilingual (English/Arabic) PDF CVs**.

## Key Features
- **Strict 2-Page A4 PDF Engine (ReportLab + Arabic BiDi + PyMuPDF Verification)**:
  - **Page 1**: Company branding header, Face Photo, General Information, Profession checkboxes, Personal Information, Passport Details, Full-Body Photo (contain/fit, never stretched), and Passport Scan.
  - **Page 2**: Education Level, Language Proficiency table, Experience Level & Years, Skills Rating table, and controlled Remarks box (English, Arabic, or mixed) that never overflows to a 3rd page.
  - Every generated PDF is programmatically verified to open cleanly and contain **exactly 2 A4 pages**.
- **3 Independent Photograph Processors**:
  - Face/Profile Photo (crop, zoom, rotate, position)
  - Full-Body Photo (aspect-ratio preserved, contain/fit)
  - Passport Scan (rotate, zoom, readability enhancement)
- **Worker Management & CV History**:
  - SQLite persistence (`data/elna_cv.db`), search by name/passport/code, filter by nationality/profession, edit without duplicates, versioned CV history, and SQLite backup download.
- **Role-Based Access & Customizable Branding**:
  - Administrator & Recruitment Agent roles.
  - Editable office name (EN/AR), logo, contact info, colors, currency, and default lists in **Settings**.

## Setup Instructions

```bash
# 1. Create and activate virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the application
streamlit run app.py
```

### Demo Accounts
- **Administrator**: `admin` / `admin123`
- **Recruitment Agent**: `agent` / `agent123`

*(Change default passwords in production via Settings -> User Management.)*

## Running Automated QA Tests

```bash
pytest -v
```

## Deployment Notes
- **Local / VPS**: Run behind a reverse proxy (Nginx/Caddy) with HTTPS: `streamlit run app.py --server.port 8501 --server.address 0.0.0.0`.
- **Streamlit Community Cloud**: Ensure a Unicode Arabic TTF font (e.g. `DejaVuSans.ttf` or `NotoSansArabic-Regular.ttf`) is available on the Linux host or placed in `assets/fonts/`.
- **Data & Backups**: Persist `data/` across deployments and schedule regular backups of `data/elna_cv.db`.
