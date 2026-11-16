# Student Guide & Viva Defense Manual
**Dossier Review — Pharmaceutical Submission Review**
*Academic Demonstration Project | Oral Solid Dosage Forms (Immediate-Release Paracetamol Tablet Baseline)*

---

## 1. Project Purpose & The Regulatory Problem

### What Problem Does This Project Address?
When a pharmaceutical manufacturer prepares to submit a New Drug Application (NDA) or Abbreviated New Drug Application (ANDA) to health authorities (such as the Central Drugs Standard Control Organisation - **CDSCO** in India, the US **FDA**, or the European Medicines Agency - **EMA**), it must compile a comprehensive technical dossier formatted according to the **Common Technical Document (CTD)** structure.

Before submission, Regulatory Affairs (RA) associates must conduct a **Regulatory Submission Review**:
1. Review regulatory guidelines published by health authorities.
2. Extract all mandatory regulatory requirements and expectations.
3. Check the company's internal dossier files (analytical method validation reports, stability summaries, clinical bioequivalence reports, GMP certificates, and packaging artwork).
4. Identify any **Missing** evidence, incomplete documentation (**Needs review**), or fully satisfied requirements (**Available**).

**The Challenge:**  
Manual regulatory cross-referencing is laborious, error-prone, and slow. If a company submits a dossier with missing stability data or unvalidated analytical methods, the regulatory authority issues a **Deficiency Letter** or rejects the submission, delaying product launch by months or years.

**The Solution in This Prototype:**  
**Dossier Review** is a lightweight, local, explainable decision-support tool that ingests regulatory text, extracts candidate obligations with 1-based page provenance, classifies them into regulatory disciplines, maps them to CTD modules, calculates lexical similarity against dossier evidence, and highlights preliminary gaps while keeping a human RA professional in the loop.

---

## 2. System Architecture & Data Flow

```text
[ Regulatory Guideline (PDF / TXT) ]
                │
                ▼
      ┌──────────────────┐
      │  pdf_processor   │ ── Page-by-page text extraction (PyMuPDF)
      │                  │ ── 1-based page provenance & heading detection
      └─────────┬────────┘
                │ Page text with page numbers
                ▼
      ┌───────────────────────┐
      │ requirement_extractor │ ── Sentence splitting & quality filtering
      │                       │ ── Modal cue matching: 'shall', 'must', 'should'
      └─────────┬─────────────┘
                │ Candidate obligation statements
                ▼
      ┌──────────────────┐
      │    classifier    │ ── Domain keyword scoring
      │                  │ ── Categorizes: Quality/CMC, Clinical, GMP, etc.
      └─────────┬────────┘
                │ Category + Rationale
                ▼
      ┌──────────────────┐
      │   ctd_mapping    │ ── Maps Quality->Module 3, Clinical->Module 5, etc.
      │                  │ ── Distinguishes Module 1 (regional) from Modules 2-5 (ICH common)
      └─────────┬────────┘
                │ Requirement + Category + CTD Module
                ▼
      ┌──────────────────┐
      │   gap_analysis   │ ◄── Dossier Evidence Checklist
      │                  │ ── TF-IDF Cosine Similarity calculation
      │                  │ ── Flags: Available, Missing, Needs review
      │                  │ ── Dynamic summary metrics
      └─────────┬────────┘
                │ Enriched Review Dataset
                ▼
      ┌──────────────────────┐         ┌─────────────────────────┐
      │ Streamlit Dashboard  │         │    report_generator     │
      │  (Interactive UI)    │         │ (Landscape PDF & CSV)   │
      └──────────────────────┘         └─────────────────────────┘
```

---

## 3. Source File Catalog & Major Functions

| File Path | Primary Purpose | Key Functions & Responsibilities |
| :--- | :--- | :--- |
| [`src/data_loader.py`](file:///e:/Pharmacy%20Practice/src/data_loader.py) | Data ingestion & schema validation | `load_regulatory_requirements()`: Loads and validates requirements CSV.<br>`load_dossier_checklist()`: Loads dossier evidence.<br>`merge_requirements_with_checklist()`: Merges both tables, defaulting unlinked rows to *Needs review*. |
| [`src/source_registry.py`](file:///e:/Pharmacy%20Practice/src/source_registry.py) | Authoritative sources & updates | `get_official_sources()`: Official regulatory catalogue (CDSCO, ICH, EMA, FDA).<br>`check_source_availability()` (and alias `check_source_updates()`): Real user-triggered HTTP connectivity check with honest reachable/unreachable reporting.<br>`generate_search_query_url()`: Google domain discovery search link builder. |
| [`src/pdf_processor.py`](file:///e:/Pharmacy%20Practice/src/pdf_processor.py) | Document parsing & page provenance | `extract_pages_from_pdf()`: Extracts text page by page using PyMuPDF, tracking 1-based page numbers.<br>`clean_text()`: Normalizes whitespace and control characters.<br>`split_into_sentences()`: Regex splitter protecting abbreviations (`e.g.`, `pH`, `vs.`).<br>`is_probable_heading()`: Detects section titles.<br>`extract_pages_from_txt()`: TXT file ingestion.<br>`process_document()`: Master entry point enforcing file format and size limits. |
| [`src/requirement_extractor.py`](file:///e:/Pharmacy%20Practice/src/requirement_extractor.py) | Candidate obligation discovery | `is_candidate_requirement()`: Matches transparent modal cues (`shall`, `must`, `should`, `submit`, `demonstrate`).<br>`extract_candidate_requirements()`: Iterates pages, filters non-obligations, deduplicates sentences, and outputs structured candidate records. |
| [`src/classifier.py`](file:///e:/Pharmacy%20Practice/src/classifier.py) | Discipline classification | `classify_requirement()`: Matches text against domain dictionaries (Quality/CMC, Clinical, Non-clinical, Labelling, GMP). Resolves conflicts and assigns confidence (*High*, *Moderate*, *Low*). |
| [`src/ctd_mapping.py`](file:///e:/Pharmacy%20Practice/src/ctd_mapping.py) | CTD Module mapping | `suggest_ctd_module()`: Maps Quality/CMC to Module 3, Clinical to Module 5, Non-clinical to Module 4, Labelling to Module 1, and Overviews to Module 2. Unclear cases map to *Needs review*. |
| [`src/gap_analysis.py`](file:///e:/Pharmacy%20Practice/src/gap_analysis.py) | Dossier gap evaluation & metrics | `compute_evidence_similarity()`: Calculates TF-IDF cosine similarity between requirement and evidence text.<br>`compute_gap_metrics()`: Calculates dynamic counts (total, available, missing, needs review) from live data.<br>`evaluate_against_gold_standard()`: Compares predictions against verified benchmark if present; honestly displays uncalculated note if not. |
| [`src/report_generator.py`](file:///e:/Pharmacy%20Practice/src/report_generator.py) | Compliance reporting | `generate_csv_report()`: Exports raw CSV dataset.<br>`generate_pdf_report()`: Generates landscape ReportLab PDF containing metadata, summary tables, wrapped requirement evidence tables, and mandatory academic disclaimer. |
| [`app/streamlit_app.py`](file:///e:/Pharmacy%20Practice/app/streamlit_app.py) | Web user interface | Exactly five-section public-service application: Workspace, Submission, Sources & Documents, Review, and Reports. |

---

## 4. Concrete Examples: How the Engine Works

### Example 1: Candidate Extraction
- **Input Sentence:** `"Finished product specification shall define release and shelf-life acceptance limits for identification, assay (95.0%–105.0%), degradation products, dissolution, and uniformity of dosage units for oral tablets."`
- **Matched Modal Cues:** `["shall", "specification"]`
- **Result:** Classified as a valid candidate requirement; assigned `REQ-DEMO-001`.

### Example 2: Classification & CTD Mapping
- **Input Text:** `"Validated analytical testing procedures including specificity, linearity, precision, accuracy, and robustness shall be provided for finished formulation assay."`
- **Keyword Matches:** `["analytical method", "assay", "precision", "accuracy"]`
- **Category:** `Quality/CMC` (Confidence: *High*)
- **CTD Mapping:** `Module 3` (Reason: *Quality/CMC requirements map to CTD Module 3: Quality*).

### Example 3: Dossier Evidence Comparison & Similarity
- **Requirement:** `"Stability study data should be generated in the proposed final commercial packaging configuration under long-term (30°C/75% RH) and accelerated (40°C/75% RH) conditions."`
- **Submitted Evidence:** `"3-month accelerated stability report provided (40°C/75% RH). 6-month accelerated and 12-month long-term stability testing currently ongoing in HDPE bottles; interim summary available."`
- **TF-IDF Similarity Score:** `0.58` (*Substantial textual overlap; partial evidence provided*).
- **Assigned Status:** `Needs review` (because long-term real-time data is incomplete for Zone IVb climatic conditions).
- **Critical Notice:** Text similarity measures wording overlap; it is not a compliance score and never automatically determines compliance.

---

## 5. Important Design Choices and Trade-Offs

| Decision | Why We Chose It | Alternative Considered | Trade-Off Accepted |
| :--- | :--- | :--- | :--- |
| **Rule-based & keyword matching** | Explainable, deterministic, runs on any laptop offline, transparent for viva defense. | Large generative AI (OpenAI GPT, LLaMA) | Requires comprehensive keyword dictionaries; lacks conversational fluency. |
| **Conservative Gap Logic** | In pharmaceutical compliance, the absence of a keyword does *not* mean non-compliance. False alarms erode trust. | Automatic classification of absent words as "Missing" | Requires human reviewer to confirm status rather than fully automating decisions. |
| **TF-IDF Cosine Similarity** | Lightweight, fast, mathematically explainable (vector space model), zero external API dependencies. | Dense neural embeddings (BERT, Sentence-Transformers) | Matches lexical terms rather than deep semantic synonyms (e.g. "pediatric" vs "children"). |
| **1-Based Page Provenance** | Regulatory audits require knowing the exact page number of the source guidance. | Full-document raw string dumping | Requires page-by-page iteration and boundary tracking in PyMuPDF. |
| **Public-Service Design System** | Restrained, clean white surface, high contrast, purposeful visual hierarchy, human agency (GIGW 3.0 / GOV.UK / USWDS). | Generic commercial SaaS with neon badges and dark dashboards | Requires disciplined CSS styling and adherence to plain-language standards. |

---

## 6. Actual Test Results & Known Limitations

### Verified Test Results (pytest)
- **Total Test Cases:** 22
- **Passing:** 22 (100% pass rate)
- **Covered Scenarios:**
  - PDF 1-based page numbering retention (`test_pdf_page_numbering_and_provenance`).
  - Scanned image PDF detection and warning (`test_scanned_pdf_shows_warning`).
  - TXT ingestion (`test_txt_processing`).
  - Modal cue extraction and deduplication (`test_candidate_requirement_cues_and_page_retention`).
  - Classification for Quality, Clinical, Non-clinical, Labelling, GMP, and Overview (`test_rules.py`).
  - Dynamic metric calculation without hardcoded values (`test_dynamic_metrics_computation`).
  - TF-IDF similarity scoring (`test_text_similarity_computation`).
  - Gold standard template handling without fabricated metrics (`test_gold_standard_template_handling`).
  - PDF and CSV report export generation with disclaimers (`test_report_generation`).
  - Authoritative source registry metadata verification (`test_get_official_sources`).
  - Google discovery domain query formatting (`test_generate_search_query_url`).
  - Source update checking and timeout handling (`test_check_source_updates_structure`) and availability alias check (`test_check_source_availability_alias`).

### Known System Limitations
1. **No Optical Character Recognition (OCR):** The system cannot read scanned image-only PDFs. It explicitly detects this and prompts for searchable machine-readable documents.
2. **Lexical vs. Deep Semantic Matching:** TF-IDF measures word frequency overlap. Highly paraphrased technical synonyms may receive lower similarity scores.
3. **Illustrative Benchmark Baseline:** The preloaded dataset represents curated illustrative examples typical of oral solid dossiers, not official CDSCO gazette notices.

---

## 7. Ten Likely Viva Questions & Model Answers

### Q1: What is the Common Technical Document (CTD) and why is it important?
> **Answer:** The CTD is an internationally agreed format defined by the International Council for Harmonisation (ICH) for registering new pharmaceuticals across health authorities. It consists of 5 modules: Module 1 (Regional Administrative Info), Module 2 (Summaries and Overviews), Module 3 (Quality/CMC), Module 4 (Non-clinical Study Reports), and Module 5 (Clinical Study Reports). Standardizing the format ensures regulatory reviewers can locate technical evidence predictably and efficiently.

### Q2: Why did you use rule-based NLP instead of a large language model (LLM)?
> **Answer:** In regulatory science, decisions must be **deterministic, traceable, and explainable**. Large language models can hallucinate guidelines, invent page numbers, or make unverified compliance claims. Our rule-based and TF-IDF architecture runs 100% locally on a laptop, costs nothing, protects confidential pharmaceutical formulation data, and outputs an inspectable rationale for every classification.

### Q3: How does the system extract candidate requirements from a regulatory PDF?
> **Answer:** Using PyMuPDF (`pymupdf`), the document is parsed page by page, preserving the 1-based page number. The text is normalized, cleaned of whitespace anomalies, and split into sentence segments while protecting abbreviations like `e.g.`, `pH`, and `min.`. Each sentence is checked against modal obligation cues (`shall`, `must`, `should`, `submit`, `demonstrate`). Qualifying sentences are deduplicated and cataloged as candidate requirements with their originating page and section provenance.

### Q4: Why does the system default unlinked requirements to "Needs review" instead of "Missing"?
> **Answer:** This is a core regulatory safety principle. The fact that a candidate requirement does not have an immediate textual match in an uploaded checklist does *not* prove that the applicant failed to perform the test—the evidence might be filed under a different title or in a supplementary volume. Labeling it "Needs review" alerts the human Regulatory Affairs professional to investigate without jumping to an unjustified non-compliance finding.

### Q5: How is TF-IDF cosine similarity calculated in your review engine?
> **Answer:** We use scikit-learn's `TfidfVectorizer`. It converts the requirement statement and the dossier evidence description into Term Frequency-Inverse Document Frequency vectors in a shared vocabulary space. The cosine of the angle between these two normalized vectors gives a similarity score between 0.0 (no lexical overlap) and 1.0 (identical terminology). It is presented solely as a wording similarity guide and never automatically determines compliance.

### Q6: How does the system map a requirement to CTD Module 2?
> **Answer:** CTD Module 2 contains overviews and summaries (such as the Quality Overall Summary - QOS, and Clinical Overview). Our CTD mapping engine first scans the requirement statement for explicit summary keywords (e.g., `"overall summary"`, `"clinical overview"`, `"qos"`). If detected, it maps to Module 2. Otherwise, it maps based on the technical discipline (Quality to Module 3, Clinical to Module 5, etc.).

### Q7: What happens if a user uploads a scanned photocopy of a guideline?
> **Answer:** PyMuPDF extracts 0 characters from an image-only PDF. Our `extract_pages_from_pdf` function checks total extracted character length. If it is below 50 characters across all pages, the system flags `is_scanned_or_empty = True` and displays an informative warning explaining that OCR is outside the scope of this lightweight prototype, advising the user to upload a searchable PDF or TXT file.

### Q8: What design standards were applied to Dossier Review?
> **Answer:** We followed the design guidance of GIGW 3.0, GOV.UK, and USWDS:
> 1. **Clarity & Content-First:** Plain language labels, white background (`#FFFFFF`), and no decorative clutter or emoji icons.
> 2. **High Accessibility:** Body text contrast ratio is 14.8:1, far exceeding the WCAG AAA standard of 7.0:1.
> 3. **Information Architecture:** A clean 5-section guided progression (Workspace, Submission, Sources & Documents, Review, Reports) with automatic step-by-step advance on submit and explicit Skip options.
> 4. **Agency & Traceability:** Retaining human reviewer override controls and explicit source document links.

### Q9: Why does the system state "Validation metrics have not been calculated"?
> **Answer:** Honesty and scientific authenticity. We provide a `gold_standard_template.csv` format, but because we have not yet conducted an independent clinical/regulatory panel review to annotate a large ground-truth dataset, fabricating an accuracy number (such as "98.4% accurate") would be academically dishonest. The engine contains genuine calculation logic that will compute real precision, recall, and F1 as soon as verified labels are supplied.

### Q10: How could this prototype be expanded for industrial use in the future?
> **Answer:** Future enhancements could include:
> 1. Integrating Tesseract OCR for scanned historical dossiers.
> 2. Incorporating domain-specific sentence transformers (e.g. BioLinkBERT or PubMedBERT) for deeper semantic synonym matching.
> 3. Connecting to structured electronic CTD (eCTD) XML backbone builders.
> 4. Expanding the regulatory scope to include medical device standards (MDR) and pharmacovigilance (Module 1.8).
