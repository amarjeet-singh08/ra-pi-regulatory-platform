# RA π (RA PI) — Regulatory & Pharma Intelligence
**Pharmaceutical Regulatory & eCTD Platform · Regulatory and Pharmacy Intelligence (`v2.5.0`)**  
**Developer Organization: AS WORKSTATION**

- **Live Web Application:** https://ra-pi-app-production.up.railway.app
- **Public Pharmaceutical Regulatory Guides:**
  - [Solutions Hub](https://ra-pi-app-production.up.railway.app/solutions/)
  - [ICH M4 eCTD Dossier Modules 1–5 Checklist](https://ra-pi-app-production.up.railway.app/solutions/ectd-dossier/)
  - [ICH Q1A(R2) Zone IVb Stability & CTD Module 3.2.P.8](https://ra-pi-app-production.up.railway.app/solutions/zone-ivb-stability/)
  - [ICH M7 Nitrosamine Risk Assessment (Steps 1–3)](https://ra-pi-app-production.up.railway.app/solutions/nitrosamine-assessment/)
  - [Schedule M, EU GMP, OOS & CAPA Lifecycle](https://ra-pi-app-production.up.railway.app/solutions/gmp-oos-capa/)

See [RA_PI_ARCHITECTURE.md](./RA_PI_ARCHITECTURE.md) for architecture details and production roadmap.

### Quick Start — RA π Enterprise Platform (Next.js + FastAPI)
- **One-Click Windows Launcher:** Double-click `run_ra_pi.bat` (installs dependencies if needed, starts FastAPI `:8000` and Next.js `:3000`, and opens `http://localhost:3000`).
```powershell
Copy-Item .env.example .env   # Add your OPENROUTER_API_KEY
.\venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
cd frontend && npm install && cd ..
.\run_ra_pi.bat               # Or: .\start_ra_pi.ps1
```
- **Enterprise Web Portal:** `http://localhost:3000`
- **FastAPI REST API & OpenAPI Docs:** `http://localhost:8000/docs`
- **Automated Verification Suite:** `python -m pytest tests -v` (24 tests)
- **Workspace Security & RBAC:** Starts clean with zero preloaded sample data. Single initial Administrator account (`AS WORKSTATION` / `AS@WS`) creates team accounts, assigns roles/passwords, and configures **AS WORKSTATION** organization settings; uploaded files undergo magic-byte validation, filename sanitization, and SHA-256 verification. **Powered by AS WORKSTATION**.

---

## Original Dossier Review Workbench Summary (Legacy Preserved Core)
**Academic Prototype | Small, Local Submission Review Workbench (Version 2.0)**

---

## Project Purpose & Scope
**Dossier Review** is an academic prototype designed for reviewing pharmaceutical regulatory submissions (specifically solid oral dosage forms, such as immediate-release Paracetamol tablets). It provides a calm, professional, public-service style evidence review tool built on transparent text processing and conservative regulatory rules.

The system performs:
1. **Regulatory Ingestion:** Parsing machine-readable regulatory guidelines (searchable PDF and TXT formats) with page-by-page tracking.
2. **Candidate Obligation Extraction:** Identifying candidate obligation statements using visible modal cues (`shall`, `must`, `should`, `submit`, `demonstrate`).
3. **Discipline Classification:** Grouping requirements into five core regulatory disciplines: **Quality/CMC**, **Clinical**, **Non-clinical**, **Labelling**, and **GMP** (or **Needs review** when ambiguous).
4. **CTD Module Mapping:** Conservatively mapping requirements to Common Technical Document (CTD) Modules 1 through 5, explicitly distinguishing **Module 1 (Region-Specific National Jurisdiction)** from **Modules 2–5 (ICH Common Technical Document)**.
5. **Dossier Evidence Comparison:** Comparing requirements against submitted dossier evidence descriptions using scikit-learn TF-IDF text similarity as a supporting wording comparison tool (not a compliance score).
6. **Human-in-the-Loop Review:** Allowing a qualified reviewer to correct classifications, modules, and statuses with inline audit notes.
7. **Traceable Report Generation:** Exporting multi-page landscape ReportLab PDF dossiers and machine-readable CSV datasets containing full provenance.

---

## Important Academic & Regulatory Notice
> **Academic Prototype Notice:**  
> This software is an educational prototype developed for pharmaceutical regulatory submission review demonstrations.
> Results are preliminary and must be checked by a qualified regulatory affairs professional. This application does not issue official regulatory or compliance decisions.

---

## Information Architecture & Guided Flow — Five Sections
The application implements five focused sections connected by a synced top institutional navbar, SUGAM-style sidebar navigation, and a guided 4-step workflow (`1. Submission -> 2. Documents -> 3. Review -> 4. Reports`) with automatic step progression on submission and explicit skip/back options:

1. **Workspace:**
   - Displays a concise prototype notice strip and **Review Workflow** table (`1. Submission`, `2. Sources & documents`, `3. Requirement review`, `4. Reports`) with status tags (`Not started`, `Completed`, `Not ready`, `Needs review`, `Reviewed`, `Ready`) and **Start** / **Open** actions. Starts empty without auto-loading sample data.
   - When active, renders **Submission Summary**, **Processed documents**, synced sidebar **Active Submission** summary box, and bottom-right footer tag **Powered by AS WORKSTATION**.
2. **Submission (Step 1):**
   - Product profile form: Product name, Dosage form, Strength, Route of administration, Therapeutic indication (optional), Regulatory authority (CDSCO, EMA, FDA), Application type, and Dossier reference (optional).
   - Submitting via **Save & continue** saves details and advances automatically to **Sources & Documents** (`Step 2 of 4`); **Skip step** bypasses optional entry.
3. **Sources & Documents (Step 2):**
   - Presents **Sample Dataset** (**Load sample & continue**) and **Document Upload** (`PDF or TXT`, optional CSV dossier checklist, bundled `sample_oral_guidance.pdf` checkbox, and **Extract & continue**) alongside **Skip step** and **Back**.
   - Collapsible **Official regulatory sources** expander provides the health authority directory (`cdsco.gov.in`, `admin.ich.org`, `ema.europa.eu`, `fda.gov`), domain search, and **Check link status** check.
4. **Review (Step 3):**
   - Displays a top 4-card integer count summary (**Total Requirements**, **Available**, **Missing**, **Needs Review**) and two tabs:
     - **Requirements & Inspector:** Filter controls, 6-column table (`ID`, `Discipline`, `CTD module`, `Priority`, `Status`, `Page`), dark-navy **Requirement Inspection** panel, **Compare wording (TF-IDF)** cosine similarity helper, override controls, and decision actions.
     - **CTD Modules (M1–M5):** Structured **CTD Module Summary (M1–M5)** matrix (Regional Module 1 vs Global Modules 2–5), **Discipline Breakdown**, and **Items Requiring Attention**.
   - Includes a collapsible **Status glossary** expander.
5. **Reports (Step 4):**
   - **Submission Summary** displaying product metadata and requirement counts.
   - **Download PDF** (`Dossier-Review-Report.pdf`, A4 landscape ReportLab report with CTD summary, traceability register, and reviewer sign-off block), **Download Excel (.xlsx)** (`Dossier-Review-Checklist.xlsx`, multi-sheet `Dossier Review` + `CTD Summary` workbook with live Excel formulas, dropdown validations, and zero internal metadata columns), **Download plain CSV** (`Dossier-Review-Table.csv`, 10 clean columns), **Back to review**, **New review**, and **Methodology** technical note.

---

## Technical Architecture & Dependencies
- **Language:** Python 3.10+
- **Framework:** Streamlit (runs via `python -m streamlit run app/streamlit_app.py`)
- **Design System:** Indian pharmaceutical regulatory portal layout inspired by CDSCO SUGAM, Pharmacy Council of India (PCI), and Department of Pharmaceuticals (GIGW / NIC clarity, `#FFFFFF` canvas, `#0D3B66` institutional navy masthead/navbar, `#1D5FA8` active accents, restrained tricolour hairline rule, and explicit independent academic prototype branding without government seals).
- **PDF Extraction:** PyMuPDF (`fitz`) for 1-based page-by-page text parsing and image-only scanned document detection.
- **Text Comparison:** scikit-learn (`TfidfVectorizer` / cosine similarity).
- **Report Generation:** ReportLab (PDF) and openpyxl (multi-sheet `.xlsx` checklist workbook).
- **Test Framework:** pytest (22 passing unit tests).
- **Zero Cloud Services:** 100% local-first, offline-capable architecture requiring no cloud backends, databases, or API keys.

---

## Directory Structure

```text
Pharmacy Practice/
├── app/
│   └── streamlit_app.py            # Main five-section Streamlit application
├── src/
│   ├── __init__.py                 # Package init
│   ├── classifier.py               # Keyword-based discipline classification
│   ├── ctd_mapping.py              # ICH CTD Module 1-5 mapping logic
│   ├── data_loader.py              # CSV loaders, schemas, and table merging
│   ├── gap_analysis.py             # Dynamic metrics & TF-IDF similarity matcher
│   ├── pdf_processor.py            # PyMuPDF parser & scanned document detector
│   ├── report_generator.py         # CSV & ReportLab PDF report generation
│   ├── requirement_extractor.py    # Modal cue requirement extractor
│   └── source_registry.py          # Authoritative sources catalogue & availability checker
├── data/
│   ├── regulatory_requirements.csv # Preloaded illustrative requirements
│   ├── demo_dossier_checklist.csv  # Hypothetical evidence checklist
│   ├── gold_standard_template.csv  # Ground-truth benchmark template
│   └── raw_regulatory_documents/   # Machine-readable test documents
├── tests/
│   ├── test_gap_analysis.py        # Gap metrics, similarity, and report tests
│   ├── test_pdf_processor.py       # Page numbering and scanned PDF tests
│   ├── test_rules.py               # Classification and CTD mapping tests
│   └── test_source_registry.py     # Source catalogue and availability tests
├── .streamlit/
│   └── config.toml                 # Locked high-contrast theme configuration
├── .gitignore                      # Git exclusion rules (venv, caches, zips)
├── requirements.txt                # Runtime Python dependencies
├── requirements-dev.txt            # Development & testing dependencies
├── STUDENT_GUIDE.md                # Viva walkthrough and oral defense questions
├── UI_UX_DECISIONS.md              # Design system tokens and accessibility audit
└── README.md                       # Comprehensive project documentation
```

---

## Installation & Running

### 1. Environment Setup
```powershell
# Open terminal in project directory
cd "E:\Pharmacy Practice"

# Optional: Set up virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install runtime dependencies
pip install -r requirements.txt

# Install test dependencies (for running tests)
pip install -r requirements-dev.txt
```

### 2. Launch Application
```powershell
python -m streamlit run app/streamlit_app.py
```
Open **http://localhost:8501** in your web browser.

### 3. Run Automated Tests
```powershell
python -m pytest tests -v
```

---

## Data Integrity & Academic Safety
- **Modal Notice:** The academic disclaimer appears automatically upon initial visit in a focused modal dialog (`@st.dialog`) and can be revisited at any time via the sidebar action.
- **Authoritative Links:** Links in the registry point directly to genuine official portals at `cdsco.gov.in`, `admin.ich.org`, `ema.europa.eu`, and `fda.gov`.
- **Honest Connectivity:** The **Check source availability** tool tests actual HTTP status with a 3-second timeout and reports exact status codes without fabricating updates.
- **Example Data Transparency:** Built-in demonstration records are tagged with `Is_Illustrative = True` and displayed with clear demo notices.
- **Conservative Status Defaults:** Missing evidence is never inferred from keyword absence alone; unverified items default to *Needs review*.
