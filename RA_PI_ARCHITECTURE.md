# RA π — Technical Architecture, Implementation Status & Roadmap
**Product:** RA π (`REGULATORY & PHARMA INTELLIGENCE`)  
**Version:** `2.5.0-demo` (Enterprise Technology Demonstration)

---

## 1. Technical Architecture Overview

```text
┌────────────────────────────────────────────────────────────────────────────┐
│  Frontend Shell (Next.js 16 App Router + TypeScript · SAP Horizon Theme)   │
│  - Extracted Left Crest Emblem (/assets/ra-pi-emblem.png & favicon.ico)    │
│  - Global Search · Company/Org Switcher · RBAC Account Menu · Notifications│
│  - 12 Navigable Modules (/ through /reports)                               │
└───────────────────────────────────┬────────────────────────────────────────┘
                                    │ REST JSON / Multipart / Blob Exports
                                    ▼
┌────────────────────────────────────────────────────────────────────────────┐
│  Backend API Gateway (Python FastAPI · backend/main.py + routers/)         │
│  - Tenant Isolation Guard (X-Org-Id) + Simulated 7-Role RBAC Guard         │
│  - 10-Stage Document Ingestion (PDF/Scanned/DOCX/XLSX/CSV/TXT/PNG/JPG)     │
│  - Hybrid Retrieval Service (Metadata Filter + TF-IDF + Char N-Gram)       │
│  - OpenRouter Server-Side AI Service (backend/services/openrouter_service) │
│  - ReportLab PDF + OpenPyXL Excel Export Engine                            │
└───────────────┬─────────────────────────────────────────┬──────────────────┘
                │                                         │ Server-Side HTTPS
                ▼                                         ▼
┌───────────────────────────────┐         ┌──────────────────────────────────┐
│  Relational Database          │         │  OpenRouter API Gateway          │
│  Runtime: SQLite (WAL)        │         │  /api/v1/chat/completions        │
│  Prod DDL: postgres_schema.sql│         │  Primary + Free Model Fallbacks  │
│  + pgvector vector(384)       │         │  + Offline Deterministic Fallback│
└───────────────────────────────┘         └──────────────────────────────────┘
```

### Preserved Core Engine Modules (`src/`)
All existing `src/` domain modules remain intact and reused directly by both the enterprise platform and the `22` legacy unit tests:
- `src/pdf_processor.py` — Page-by-page PDF/TXT extraction and scanned PDF warning detection
- `src/requirement_extractor.py` — Modal-cue obligation extraction
- `src/classifier.py` — Keyword-based regulatory discipline classification
- `src/ctd_mapping.py` — ICH CTD Module 1–5 mapping logic
- `src/source_registry.py` — Official CDSCO / ICH / EMA / FDA link reachability checker
- `src/gap_analysis.py` & `src/report_generator.py` — Similarity checks and checklist reporting

---

## 2. Database Schema & Production Migration Path
- **Runtime Local DB:** Normalized SQLite schema at [`backend/db/schema.sql`](backend/db/schema.sql) with `PRAGMA foreign_keys = ON` and `organization_id` isolation across products, compositions, sites, registrations, authorities, publications, versions, provisions, comparisons, CTD dossiers/sections, documents, versions, extraction records, chunks, requirements, evidence matches, consistency findings, change events, impact assessments, deficiency queries, response drafts, tasks, reviews, comments, approvals, immutable audit events, AI processing runs, source references, Copilot threads, and deadlines.
- **Production PostgreSQL + `pgvector` DDL:** Provided in [`backend/db/postgres_schema.sql`](backend/db/postgres_schema.sql) adding native `tsvector` GIN full-text index and `vector(384)` HNSW cosine index for enterprise-scale dense retrieval.

---

## 3. Completed Features (Verified in This Build)
1. **Product Identity & Brand Logos:** Transparent brand emblem (`assets/ra-pi-emblem.png`, `assets/favicon.ico`) and **ASWS** badge (`assets/asws-logo.png`) used across header, login screen, PDF reports, and browser favicon.
2. **SAP Fiori / Horizon Enterprise Application Shell:** Collapsible left navigation rail with groups and tooltips, top global search, organization switcher, notifications popover, help & settings dialogs, password-authenticated login gate (single default Administrator account `AS WORKSTATION` + Admin user/role provisioning), and bottom strip with `Powered by AS WORKSTATION`.
3. **All 12 Navigable Functional Modules:**
   - **01 Workspace:** Live KPI drill-down tiles, product portfolio, pending tasks, consistency alerts, deadlines, recent docs, audit activity.
   - **02 Product & Registration Management:** Searchable registry, create/edit product, 10-tab detail object workspace, add registrations.
   - **03 Regulatory Intelligence Hub:** 8 regulatory authorities, live HTTP official portal verifier, publications register, import comparative document, AI Regulatory Change Detection side-by-side clause comparison.
   - **04 Document & Dossier Management:** Real 10-stage upload pipeline for PDF, Scanned PDF warning, DOCX, XLSX, CSV, TXT, PNG, JPG, SHA-256 checksums, table extraction, and multi-version control (`Current` / `Superseded`).
   - **05 CTD / eCTD Dossier Workspace:** Selectable regional Module 1 configurator (India CDSCO, US FDA, EU EMA, WHO PQ), expandable M1–M5 tree, section-document linking, reviewer comments, `.xlsx` dossier index export.
   - **06 AI Requirement Extraction:** OpenRouter + rule extraction from processed docs or pasted excerpts; Accept, Edit, Reject, Uncertain, Reassessment workflows.
   - **07 AI Evidence Intelligence & Consistency:** Hybrid retrieval with exact doc/version/page/section provenance across 7 human-controlled assessment states + side-by-side cross-document discrepancy scanning & resolution.
   - **08 RA π AI Copilot:** OpenRouter RAG assistant with product/doc/source filters, conversation history, suggested prompts, 7-section structured answers strictly bound to retrieved citations, copy & feedback controls.
   - **09 Change Impact & Variation Management:** Change registration across all 9 change types + AI Impact Assessment (affected regs, CTD sections, evidence, tasks) + manual RA/QA review gate.
   - **10 Deficiency & Response Management:** Multi-question authority letter parser, evidence linking, AI draft responses, status workflow, and draft revision history.
   - **11 Workflow & Audit:** Task creation/approval queue, 7-role RBAC permission enforcement (`403` on unauthorized roles), immutable audit log, AI telemetry table.
   - **12 Reports & Analytics:** Live preview + PDF and Excel `.xlsx` exports across all 9 enterprise report suites.
4. **OpenRouter Server-Side AI Integration:** Configured via `.env` / `.env.example` using verified free models (`nvidia/nemotron-3-ultra-550b-a55b:free` + free fallback chain) and deterministic offline demonstration fallback when unavailable.

---

## 4. Simulated Features & Pending Production Integrations
- **Simulated Authentication & Multi-Tenancy:** Role-switching Login Screen simulates enterprise SSO/SAML across 7 RBAC roles for demonstration convenience without external identity provider integration.
- **Simulated Regulatory Dataset & Amendments:** Preloaded comparative regulatory scenarios (e.g., CDSCO oral solid comparative v2.0, IPC revision scenarios, fictional product brands like `Dolomax Demo`) are explicitly tagged as demonstration data; real health authority notifications require official regulatory RSS/scraper feeds or licensed regulatory databases.
- **Image-Only Scanned PDF & Artwork OCR:** System accurately detects image-only scans and image files with clear warnings, whereas production optical character recognition requires integrating an enterprise OCR engine (e.g., Tesseract / Azure Document Intelligence).
- **CTD Structure vs Validated eCTD Publishing:** Module 05 demonstrates ICH CTD/eCTD folder & M1 configurability rather than generating XML `index.xml` / STF sequence backbone validation compliant with ICH eCTD v3.2.2/v4.0 gateway submissions.

---

## 5. Known Limitations & Next Production-Development Steps
1. Migrate SQLite persistence cleanly to managed PostgreSQL 16 + `pgvector` using `backend/db/postgres_schema.sql` and Alembic migrations.
2. Integrate enterprise OIDC / SAML 2.0 SSO, electronic signature audit hashing (21 CFR Part 11), and encrypted S3/Blob object storage with virus scanning.
3. Add Celery/Redis asynchronous worker queues + Tesseract/cloud OCR for high-volume scanned dossiers.
4. Execute formal GxP Computer System Validation (CSV / IQ-OQ-PQ) prior to regulated production use.

---

## 6. Installation & Startup Instructions
```powershell
# 1. Configure Environment (never commit .env!)
Copy-Item .env.example .env
# Edit .env and insert your OPENROUTER_API_KEY

# 2. Install Python Backend Dependencies & Run Automated Tests
.\venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
.\venv\Scripts\python.exe -m pytest tests -v

# 3. Install Frontend Dependencies & Launch Both Servers
cd frontend
npm install
cd ..
.\run_ra_pi.bat    # Or double-click run_ra_pi.bat in Windows Explorer (alternative: .\start_ra_pi.ps1)
```
- **Frontend Enterprise Portal:** `http://localhost:3000`
- **Backend FastAPI OpenAPI Docs:** `http://localhost:8000/docs`
