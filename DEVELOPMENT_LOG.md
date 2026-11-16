# Development Log: Genuine Implementation Decisions & Test Records
**Project:** AI-Assisted Regulatory Intelligence and Gap Analysis System for Pharmaceutical Regulatory Submissions
**Workspace:** `e:\Pharmacy Practice`

---

## Phase 1: Environment & Dependency Setup
- **Inspection:** Inspected workspace; determined empty workspace on start.
- **Python Environment:** Python 3.14.6 with pip 26.1.2 on Windows.
- **Dependency Installation:** Installed required packages: `streamlit`, `pandas`, `pymupdf` (PyMuPDF 1.28.2), `scikit-learn` (1.9.1), `reportlab` (5.0.1), and `pytest` (9.1.1).
- **Import Verification:** Verified that `streamlit`, `pandas`, `fitz` (`pymupdf`), `sklearn`, `reportlab`, and `pytest` import without errors.

---

## Phase 2: Schema Design & Baseline Datasets
- **`data/regulatory_requirements.csv`:** Created with required columns (`Requirement_ID`, `Authority`, `Document`, `Document_Version_or_Date`, `Section`, `Page`, `Requirement_Text`, `Category`, `CTD_Module`, `Source_File`, `Source_URL`, `Source_Type`, `Is_Illustrative`, `Extraction_Method`). Populated 8 curated solid oral dosage demonstration rows covering Quality/CMC, Clinical, GMP, Labelling, and Non-clinical. Marked all records `Is_Illustrative = True`.
- **`data/demo_dossier_checklist.csv`:** Created with columns (`Requirement_ID`, `Evidence_Description`, `Dossier_Status`, `Priority`, `Reviewer_Notes`). Populated with the four project guide examples plus extended oral tablet evidence.
- **`data/gold_standard_template.csv`:** Created template with unassigned template rows. Designed evaluator to state *"Validation metrics not calculated"* unless genuine verified rows are provided.
- **`data/raw_regulatory_documents/`:** Created synthetic multi-page guideline PDF `sample_oral_guidance.pdf` (pages 1, 2, 3), plain text guideline `sample_oral_guidance.txt`, and blank/scanned simulation PDF `scanned_simulation.pdf`.

---

## Phase 3: Core Module Implementation
- **`src/data_loader.py`:** Implemented file loader with column verification, fallback defaults, and table merging.
- **`src/pdf_processor.py`:** Implemented PyMuPDF page-by-page extraction, 1-based page number retention, whitespace normalization, abbreviation-protected sentence segmentation, heading detection, and scanned image empty PDF detection (character threshold < 50 chars).
- **`src/requirement_extractor.py`:** Implemented modal cue matching (`shall`, `must`, `should`, `submit`, `demonstrate`, etc.), length filtering, and alphanumeric sentence deduplication.
- **`src/classifier.py`:** Implemented domain keyword scoring across Quality/CMC, Clinical, Non-clinical, Labelling, GMP. Implemented tie-breaking and conservative fallback to `Needs review`.
- **`src/ctd_mapping.py`:** Implemented rule-based CTD module suggestions: Quality -> Module 3, Clinical -> Module 5, Non-clinical -> Module 4, Labelling -> Module 1, Summaries -> Module 2, and uncertain cases -> Needs review.
- **`src/gap_analysis.py`:** Implemented scikit-learn TF-IDF cosine similarity evidence comparison, dynamic summary count calculation, and ground-truth comparison logic.
- **`src/report_generator.py`:** Implemented landscape ReportLab PDF generation with table cell wrapping, summary cards, and mandatory academic disclaimer.

---

## Phase 4: Automated Testing & Verification
- **Test Suite:** Created 3 test files (`tests/test_pdf_processor.py`, `tests/test_rules.py`, `tests/test_gap_analysis.py`) containing 18 test cases.
- **Test Execution 1:** Ran `pytest tests -v`: 18 passed in 13.75s.
- **Test Execution 2:** Re-ran `pytest tests -v`: 18 passed in 2.13s.
- **Report Verification:** Executed standalone script generating `reports/sample_demo_report.pdf` (6,892 bytes) and `reports/sample_demo_report.csv` (5,966 bytes).

---

## Phase 5: UI/UX Elevation (Apple Design Integration)
- **Design Review:** Consulted `skills/apple-design/SKILL.md` for principles on typography, hierarchy, translucent materials, restraint, feedback, and agency.
- **`app/streamlit_app.py`:**
  - Upgraded styling with clean CSS design tokens (SF Pro / system font stack, tight title tracking, slate card borders, soft status badges).
  - Added horizontal **6-Stage Workflow Stepper** showing active and completed stages.
  - Added **Dossier Readiness Score Progress Bar** computed dynamically from data.
  - Added live keyword filter/search across requirements.
  - Added **Comparative Inspector Workbench** with split-screen requirement vs. dossier evidence review.
  - Maintained full human-in-the-loop override capabilities.

---

## Phase 6: Documentation & Educational Artifacts
- **`README.md`:** Comprehensive project documentation with architecture, data schemas, installation, and viva walkthrough.
- **`STUDENT_GUIDE.md`:** Created viva defense manual including problem statement, system data flow, function catalog, design trade-offs, test results, limitations, and 10 viva questions with model answers.

---

## Phase 7: High-Contrast Color Palette & Enterprise Bar Redesign
- **Issue Diagnosis:** Identified that Streamlit defaulting to user browser Dark Mode caused unstyled text elements to clash with card backgrounds, producing illegible or invisible text.
- **`.streamlit/config.toml` Created:** Locked in an explicit, professional scientific light theme (`base = "light"`, `backgroundColor = "#f8fafc"`, `secondaryBackgroundColor = "#ffffff"`, `textColor = "#0f172a"`, `primaryColor = "#1e40af"`).
- **Contrast Ratios Enforced:** Configured WCAG AAA compliant text contrast:
  - Slate 900 (`#0f172a`) for all primary text and headers.
  - Slate 700 (`#334155`) for readable descriptive text.
  - Slate 600 (`#475569`) for captions.
- **Multi-Segment Evidentiary Readiness Bar:** Replaced simple progress bar with a Linear/Stripe-style 3-segment visual bar:
  - Green segment for `Available` percentage.
  - Amber segment for `Needs review` percentage.
  - Red segment for `Missing` percentage.
  - Accompanied by a structured color legend and exact item counts.
- **Workflow Stepper Nodes:** Upgraded to high-contrast chips: solid Cobalt (`#1e40af`) for active, Mint Green for completed, and Slate for upcoming.
- **Verification:** Streamlit recompiled cleanly and health endpoint responded HTTP 200 on port 8501. All 18 pytest unit tests passed in 1.90s.
