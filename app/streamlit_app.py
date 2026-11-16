"""Dossier Review — Pharmaceutical Submission Review

A plain, public-service style tool for checking pharmaceutical submission dossiers
against regulatory requirements.

Interface notes:
- Five sections: Workspace, Submission, Sources & Documents, Review, Reports.
- Visual patterns adapted from public-sector design systems: a task list with status
  tags (Workspace), summary lists for key-value data, a segmented step indicator,
  a phase banner for the prototype notice, and a yellow keyboard-focus state.
- Starts empty; demo data is only loaded when the user asks for it.
- Academic notice shown once per session in a dialog, re-openable from the sidebar.
- Runs fully offline; every requirement keeps its source file and page reference.
"""

from datetime import datetime
import html
from pathlib import Path
import sys
import pandas as pd
import streamlit as st

# Ensure project root is in sys.path
sys_path_root = Path(__file__).resolve().parent.parent
if str(sys_path_root) not in sys.path:
    sys.path.insert(0, str(sys_path_root))

from src.classifier import classify_requirement
from src.ctd_mapping import suggest_ctd_module
from src.data_loader import (
    REQUIRED_CHECKLIST_COLUMNS,
    REQUIRED_REGULATORY_COLUMNS,
    VALID_CATEGORIES,
    VALID_CTD_MODULES,
    VALID_PRIORITIES,
    VALID_STATUSES,
    load_dossier_checklist,
    load_gold_standard_template,
    load_regulatory_requirements,
    merge_requirements_with_checklist,
)
from src.gap_analysis import (
    compute_evidence_similarity,
    compute_gap_metrics,
    evaluate_against_gold_standard,
)
from src.pdf_processor import process_document
from src.report_generator import (
    ACADEMIC_DISCLAIMER_TEXT,
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)
from src.requirement_extractor import extract_candidate_requirements
from src.source_registry import (
    check_source_availability,
    check_source_updates,
    generate_search_query_url,
    get_cached_source_check,
    get_official_sources,
)

# Page configuration
st.set_page_config(
    page_title="Dossier Review — Pharmaceutical Submission Review",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Indian Pharmaceutical Regulatory Portal design system CSS.
# Synthesized from official Indian e-governance guidelines (GIGW / UX4G) and
# public regulatory portals (CDSCO SUGAM, PCI, Department of Pharmaceuticals),
# modernized for desktop/laptop clarity while clearly marked as an academic prototype.
DOSSIER_REVIEW_CSS = """
<style>
:root {
    --font: "Noto Sans", "Segoe UI", system-ui, -apple-system, Roboto, Arial, sans-serif;
    --ink: #0b0c0c;
    --ink-2: #334155;
    --muted: #475569;
    --line: #94a3b8;
    --line-soft: #cbd5e1;
    --line-hair: #e2e8f0;
    --quiet: #f4f6f9;
    --surface-blue: #eef4fb;
    --table-head: #e8eef5;
    --brand: #0d3b66;
    --brand-mid: #164b7d;
    --brand-bar: #1d5fa8;
    --brand-gold: #f59e0b;
    --link: #1d5fa8;
    --primary: #0d3b66;
    --primary-hover: #092b4c;
    --primary-edge: #061c33;
    --secondary: #f1f5f9;
    --secondary-hover: #e2e8f0;
    --secondary-edge: #94a3b8;
    --focus: #ffdd00;
}

* { box-sizing: border-box; }

html, body, .stApp {
    font-family: var(--font);
    color: var(--ink);
}

.stMarkdown, p, label, li {
    font-family: var(--font);
}

/* Keep Streamlit's Material Symbols icon font intact (prevents raw ligature text). */
[data-testid="stIconMaterial"],
.material-symbols-rounded,
.material-symbols-outlined,
[class*="material-symbols"],
[data-testid="stSidebarCollapseButton"] span,
button[kind="headerNoPadding"] span {
    font-family: "Material Symbols Rounded", "Material Symbols Outlined" !important;
    font-style: normal;
    text-transform: none;
    letter-spacing: normal;
    white-space: nowrap;
    direction: ltr;
    display: inline-block;
    line-height: 1;
}

.stApp {
    background: #ffffff !important;
    overflow-x: hidden !important;
}

header[data-testid="stHeader"] {
    background: transparent !important;
    height: 2.3rem !important;
}

.stAppDeployButton,
[data-testid="stToolbarActions"] {
    display: none !important;
}

.main .block-container,
[data-testid="stMainBlockContainer"] {
    max-width: 1120px;
    padding-top: 2.35rem;
    padding-bottom: 2.5rem;
    padding-left: 1.5rem;
    padding-right: 1.5rem;
}

@media (max-width: 768px) {
    .main .block-container,
    [data-testid="stMainBlockContainer"] {
        padding-left: 0.85rem;
        padding-right: 0.85rem;
    }
}

.sr-only {
    position: absolute !important;
    width: 1px; height: 1px;
    margin: -1px; padding: 0;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    border: 0;
}

/* ---------- Indian Regulatory Portal Masthead (GIGW / SUGAM style) ---------- */
.portal-chrome {
    border: 1px solid var(--line-soft);
    border-bottom: none;
    background: #ffffff;
}

.gov-tricolour-strip {
    height: 4px;
    width: 100%;
    background: linear-gradient(
        90deg,
        #d97706 0%, #d97706 33.33%,
        #ffffff 33.33%, #ffffff 66.66%,
        #15803d 66.66%, #15803d 100%
    );
    border-bottom: 1px solid var(--line-hair);
}

.gigw-utility-bar {
    background: var(--quiet);
    border-bottom: 1px solid var(--line-hair);
    padding: 0.34rem 1rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.35rem 1rem;
    font-size: 0.78rem;
    line-height: 1.35;
    color: var(--muted);
}

.util-left {
    font-weight: 600;
    color: var(--ink-2);
}

.util-right {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.45rem 0.75rem;
}

.util-link {
    color: var(--link) !important;
    text-decoration: underline !important;
    font-weight: 600;
}

.util-sep {
    color: var(--line);
}

.util-chip {
    background: #e2e8f0;
    color: #1e293b;
    padding: 0.08rem 0.45rem;
    font-size: 0.74rem;
    font-weight: 700;
    border-radius: 2px;
}

.gov-masthead {
    background: #ffffff;
    padding: 0.8rem 1rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.75rem 1rem;
}

.masthead-brand {
    display: flex;
    align-items: center;
    gap: 0.85rem;
    min-width: 0;
}

.masthead-mark {
    flex-shrink: 0;
    width: 40px;
    height: 40px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--surface-blue);
    border: 1px solid #bfdbfe;
    border-radius: 3px;
}

.masthead-titles {
    min-width: 0;
}

.gov-brand {
    color: var(--brand);
    font-size: 1.38rem;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.01em;
}

.gov-brand-sub {
    color: var(--muted);
    font-size: 0.86rem;
    line-height: 1.35;
    margin-top: 0.1rem;
}

.masthead-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
}

.meta-pill {
    display: inline-block;
    padding: 0.28rem 0.65rem;
    font-size: 0.78rem;
    font-weight: 700;
    line-height: 1.25;
    border-radius: 2px;
    white-space: nowrap;
}

.meta-pill.workflow {
    background: var(--surface-blue);
    color: var(--brand);
    border: 1px solid #bfdbfe;
}

.meta-pill.scope {
    background: var(--quiet);
    color: var(--ink-2);
    border: 1px solid var(--line-soft);
}

/* ---------- Horizontal Top Navy Navigation Bar ---------- */
.st-key-top_portal_nav {
    background: var(--brand) !important;
    border: 1px solid var(--brand) !important;
    border-radius: 0 !important;
    padding: 0 !important;
    margin: 0 0 1rem 0 !important;
}

.st-key-top_portal_nav [data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: wrap !important;
    gap: 0 !important;
    align-items: stretch !important;
}

.st-key-top_portal_nav [data-testid="stColumn"] {
    width: auto !important;
    flex: 1 1 auto !important;
    min-width: max-content !important;
    padding: 0 !important;
}

.st-key-top_portal_nav div.stButton > button {
    min-height: 2.5rem !important;
    padding: 0.45rem 0.85rem !important;
    border-radius: 0 !important;
    border: none !important;
    border-bottom: 3px solid transparent !important;
    box-shadow: none !important;
    font-size: 0.87rem !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
}

.st-key-top_portal_nav div.stButton > button p {
    white-space: nowrap !important;
}

.st-key-top_portal_nav button[kind="secondary"],
.st-key-top_portal_nav [data-testid="stBaseButton-secondary"] {
    background: var(--brand) !important;
    border: none !important;
    border-bottom: 3px solid transparent !important;
    color: #dbeafe !important;
}

.st-key-top_portal_nav button[kind="secondary"] p,
.st-key-top_portal_nav [data-testid="stBaseButton-secondary"] p {
    color: #dbeafe !important;
    font-weight: 600 !important;
}

.st-key-top_portal_nav button[kind="secondary"]:hover,
.st-key-top_portal_nav [data-testid="stBaseButton-secondary"]:hover {
    background: var(--brand-mid) !important;
    border: none !important;
    border-bottom: 3px solid transparent !important;
    color: #ffffff !important;
}

.st-key-top_portal_nav button[kind="secondary"]:hover p,
.st-key-top_portal_nav [data-testid="stBaseButton-secondary"]:hover p {
    color: #ffffff !important;
}

.st-key-top_portal_nav button[kind="primary"],
.st-key-top_portal_nav button[kind="primary"]:hover,
.st-key-top_portal_nav button[kind="primary"]:focus,
.st-key-top_portal_nav [data-testid="stBaseButton-primary"],
.st-key-top_portal_nav [data-testid="stBaseButton-primary"]:hover,
.st-key-top_portal_nav [data-testid="stBaseButton-primary"]:focus {
    background: var(--brand-bar) !important;
    border: none !important;
    border-bottom: 3px solid var(--brand-gold) !important;
    color: #ffffff !important;
}

.st-key-top_portal_nav button[kind="primary"] p,
.st-key-top_portal_nav button[kind="primary"]:hover p,
.st-key-top_portal_nav [data-testid="stBaseButton-primary"] p,
.st-key-top_portal_nav [data-testid="stBaseButton-primary"]:hover p {
    color: #ffffff !important;
    font-weight: 700 !important;
}

.st-key-top_portal_nav div.stButton > button:active {
    transform: none !important;
}

.st-key-top_portal_nav div.stButton > button:focus-visible {
    background: var(--focus) !important;
    border-bottom: 3px solid var(--ink) !important;
    color: var(--ink) !important;
}

.st-key-top_portal_nav div.stButton > button:focus-visible p {
    color: var(--ink) !important;
}

/* ---------- Breadcrumbs, Page heading & Step indicator ---------- */
.breadcrumb-row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.45rem 1rem;
    padding: 0.25rem 0 0.65rem 0;
    margin: 0 0 0.85rem 0;
    border-bottom: 1px solid var(--line-hair);
    font-size: 0.84rem;
}

.breadcrumb-nav {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem;
    color: var(--muted);
}

.bc-link {
    color: var(--link);
    font-weight: 600;
}

.bc-sep {
    color: var(--line);
}

.bc-current {
    color: var(--ink);
    font-weight: 700;
}

.step-badge-pill {
    display: inline-block;
    background: var(--surface-blue);
    color: var(--brand);
    border: 1px solid #bfdbfe;
    padding: 0.18rem 0.6rem;
    font-size: 0.78rem;
    font-weight: 700;
    border-radius: 2px;
    white-space: nowrap;
}

.step-ind {
    display: flex;
    flex-wrap: wrap;
    gap: 6px 10px;
    margin: 0 0 0.9rem 0;
}

.step-seg {
    flex: 1 1 120px;
    border-top: 6px solid var(--line-hair);
    padding-top: 0.32rem;
    font-size: 0.84rem;
    line-height: 1.3;
    color: var(--muted);
    white-space: nowrap;
}

.step-seg.done {
    border-top-color: #15803d;
    color: var(--ink);
    font-weight: 600;
}

.step-seg.current {
    border-top-color: var(--brand-bar);
    color: var(--brand);
    font-weight: 700;
}

.page-title {
    font-size: 1.85rem;
    font-weight: 700;
    line-height: 1.18;
    color: var(--brand);
    margin: 0 0 0.35rem 0;
}

.page-intro {
    font-size: 0.98rem;
    line-height: 1.5;
    color: var(--ink-2);
    max-width: 68ch;
    margin: 0 0 1.15rem 0;
}

@media (max-width: 640px) {
    .page-title { font-size: 1.5rem; }
}

/* ---------- Portal Notice / Circular & Flash Banner ---------- */
.portal-notice {
    border: 1px solid #bfdbfe;
    border-left: 4px solid var(--brand-bar);
    background: var(--surface-blue);
    padding: 0.68rem 0.95rem;
    margin: 0 0 1.15rem 0;
    font-size: 0.9rem;
    line-height: 1.48;
    color: var(--ink);
    border-radius: 2px;
}

.flash {
    border: 1px solid #bbf7d0;
    border-left: 5px solid #15803d;
    background: #f0fdf4;
    padding: 0.65rem 0.95rem;
    margin: 0 0 1.15rem 0;
    font-size: 0.92rem;
    line-height: 1.45;
    color: var(--ink);
    border-radius: 2px;
}

/* ---------- Panels & Institutional Card Headers ---------- */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff;
    border: 1px solid var(--line-soft) !important;
    border-radius: 2px !important;
    box-shadow: none !important;
    margin-bottom: 1.15rem;
}

.panel-head {
    background: var(--table-head);
    border-bottom: 1px solid var(--line-soft);
    border-left: 4px solid var(--brand);
    padding: 0.55rem 0.85rem;
    margin: 0 0 0.85rem 0;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.35rem 0.75rem;
}

.panel-head.navy {
    background: var(--brand);
    border-left: 4px solid var(--brand-gold);
    border-bottom-color: var(--brand);
}

.panel-head-title {
    font-size: 1.02rem;
    font-weight: 700;
    color: var(--brand);
    line-height: 1.3;
}

.panel-head.navy .panel-head-title {
    color: #ffffff;
}

.panel-head-sub {
    font-size: 0.8rem;
    color: var(--muted);
    font-weight: 600;
}

.panel-head.navy .panel-head-sub {
    color: #dbeafe;
}

.section-subtitle {
    font-size: 1.08rem;
    font-weight: 700;
    line-height: 1.3;
    color: var(--brand);
    margin: 0 0 0.45rem 0;
}

.section-subtitle.small {
    font-size: 0.98rem;
}

hr.rule {
    border: 0;
    border-top: 1px solid var(--line-hair);
    margin: 0.85rem 0;
}

/* ---------- KPI Integer Count Strip (Review / Summary) ---------- */
.kpi-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.75rem;
    margin: 0 0 1.1rem 0;
}

@media (max-width: 768px) {
    .kpi-strip {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

.kpi-card {
    background: #ffffff;
    border: 1px solid var(--line-soft);
    border-top: 4px solid var(--brand);
    border-radius: 2px;
    padding: 0.65rem 0.85rem;
}

.kpi-card.green { border-top-color: #15803d; }
.kpi-card.red { border-top-color: #b91c1c; }
.kpi-card.amber { border-top-color: #b45309; }

.kpi-label {
    font-size: 0.82rem;
    font-weight: 600;
    color: var(--muted);
    margin-bottom: 0.2rem;
}

.kpi-val {
    font-size: 1.55rem;
    font-weight: 700;
    color: var(--ink);
    line-height: 1.15;
}

/* ---------- Task list (Workspace) ---------- */
.st-key-task_list {
    border: 1px solid var(--line-soft);
    border-top: 3px solid var(--brand);
    background: #ffffff;
    padding: 0 !important;
    margin-bottom: 1.25rem;
}

.st-key-task_list .panel-head {
    margin: 0 !important;
}

.st-key-task_list [data-testid="stHorizontalBlock"] {
    border-bottom: 1px solid var(--line-hair);
    padding: 0.8rem 0.9rem !important;
    align-items: center !important;
}

.st-key-task_list [data-testid="stHorizontalBlock"]:last-child {
    border-bottom: none;
}

.task-name {
    font-size: 1.02rem;
    font-weight: 700;
    color: var(--brand);
    line-height: 1.35;
}

.task-hint {
    font-size: 0.88rem;
    color: var(--muted);
    margin-top: 0.15rem;
    line-height: 1.4;
    overflow-wrap: anywhere;
}

.task-tag-wrap {
    text-align: right;
}

@media (max-width: 640px) {
    .task-tag-wrap { text-align: left; }
}

/* ---------- Status tags ---------- */
.tag, .status-badge {
    display: inline-block;
    padding: 0.18rem 0.55rem;
    font-size: 0.8rem;
    font-weight: 700;
    line-height: 1.3;
    white-space: nowrap;
    border-radius: 2px;
}

.tag-green, .status-available { background: #dcfce7; color: #166534; border: 1px solid #bbf7d0; }
.tag-red, .status-missing { background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; }
.tag-yellow, .status-review { background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }
.tag-blue { background: #dbeafe; color: #1e40af; border: 1px solid #bfdbfe; }
.tag-grey, .status-neutral { background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }

/* ---------- Institutional Regulatory Tables & Deficiency Cards ---------- */
.portal-table-wrap {
    width: 100%;
    overflow-x: auto;
    border: 1px solid var(--line-soft);
    border-radius: 2px;
    margin-bottom: 0.9rem;
}

.portal-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.88rem;
    background: #ffffff;
}

.portal-table th {
    background: var(--table-head);
    color: var(--brand);
    font-weight: 700;
    text-align: left;
    padding: 0.55rem 0.7rem;
    border-bottom: 2px solid var(--line-soft);
    white-space: nowrap;
}

.portal-table td {
    padding: 0.52rem 0.7rem;
    border-bottom: 1px solid var(--line-hair);
    color: var(--ink);
    vertical-align: middle;
}

.portal-table tr:last-child td {
    border-bottom: none;
}

.portal-table td.num, .portal-table th.num {
    text-align: center;
    font-weight: 600;
}

.def-card {
    background: #ffffff;
    border: 1px solid var(--line-soft);
    border-left: 4px solid #b45309;
    border-radius: 2px;
    padding: 0.55rem 0.75rem;
    margin-bottom: 0.55rem;
}

.def-card.missing {
    border-left-color: #b91c1c;
}

.def-card-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.35rem 0.5rem;
    margin-bottom: 0.25rem;
    font-size: 0.84rem;
    font-weight: 700;
    color: var(--brand);
}

.def-card-body {
    font-size: 0.86rem;
    line-height: 1.4;
    color: var(--ink-2);
    overflow-wrap: anywhere;
}

/* ---------- Tabs (Review Sub-views) ---------- */
[data-baseweb="tab-list"] {
    gap: 0.35rem;
    border-bottom: 2px solid var(--line-soft);
    margin-bottom: 0.75rem;
}

[data-baseweb="tab"] {
    background: var(--quiet) !important;
    border: 1px solid var(--line-soft) !important;
    border-bottom: none !important;
    border-radius: 2px 2px 0 0 !important;
    padding: 0.45rem 0.95rem !important;
    font-weight: 600 !important;
    color: var(--ink-2) !important;
}

[data-baseweb="tab"][aria-selected="true"] {
    background: #ffffff !important;
    color: var(--brand) !important;
    font-weight: 700 !important;
    border-top: 3px solid var(--brand) !important;
}

/* ---------- Summary list ---------- */
.summary-list {
    margin: 0 0 0.85rem 0;
}

.sl-row {
    display: flex;
    gap: 1rem;
    padding: 0.52rem 0;
    border-bottom: 1px solid var(--line-hair);
    font-size: 0.92rem;
    line-height: 1.45;
}

.sl-key {
    flex: 0 0 32%;
    font-weight: 700;
    color: var(--brand);
}

.sl-val {
    flex: 1 1 auto;
    min-width: 0;
    color: var(--ink);
    overflow-wrap: anywhere;
}

.sl-note {
    font-size: 0.82rem;
    color: var(--muted);
    margin-top: 0.1rem;
}

@media (max-width: 640px) {
    .sl-row { flex-direction: column; gap: 0.1rem; }
}

/* ---------- Sidebar: SUGAM-inspired Portal Navigation ---------- */
[data-testid="stSidebar"] {
    background: var(--quiet) !important;
    border-right: 1px solid var(--line-soft);
    overflow-x: hidden !important;
}

[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    gap: 0.5rem;
    overflow-x: hidden !important;
}

[data-testid="stSidebarCollapseButton"] {
    overflow: hidden !important;
}

.side-label {
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--brand);
    margin: 0.4rem 0 0.2rem 0;
}

.side-box {
    background: #ffffff;
    border: 1px solid var(--line-soft);
    border-top: 3px solid var(--brand);
    padding: 0.55rem 0.7rem;
    border-radius: 2px;
    margin-bottom: 0.5rem;
}

[data-testid="stSidebar"] [data-testid="stRadioGroup"],
[data-testid="stSidebar"] [role="radiogroup"] {
    width: 100% !important;
    gap: 0 !important;
    border: 1px solid var(--line-soft);
    background: #ffffff;
}

[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div,
[data-testid="stSidebar"] [role="radiogroup"] > div {
    width: 100% !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"],
[data-testid="stSidebar"] [role="radiogroup"] > label {
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    margin: 0 !important;
    padding: 0.55rem 0.65rem 0.55rem 0.75rem !important;
    border-bottom: 1px solid var(--line-hair) !important;
    border-left: 4px solid transparent !important;
    border-radius: 0 !important;
    cursor: pointer !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {
    display: none !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover,
[data-testid="stSidebar"] [role="radiogroup"] > label:hover {
    background: var(--surface-blue) !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"],
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) {
    border-left-color: var(--brand) !important;
    background: var(--surface-blue) !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p,
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:checked) p {
    color: var(--brand) !important;
    font-weight: 700 !important;
}

[data-testid="stSidebar"] [data-testid="stRadioOption"]:has(input:focus-visible),
[data-testid="stSidebar"] [role="radiogroup"] > label:has(input:focus-visible) {
    background: var(--focus) !important;
    box-shadow: inset 0 -3px 0 var(--ink) !important;
}

[data-testid="stSidebar"] [data-testid="stRadioGroup"] p,
[data-testid="stSidebar"] [role="radiogroup"] p {
    font-size: 0.92rem !important;
    color: var(--ink) !important;
    margin: 0 !important;
}

.side-summary .sl-row {
    flex-direction: column;
    gap: 0;
    padding: 0.35rem 0;
    font-size: 0.82rem;
}

.side-summary .sl-key {
    font-weight: 700;
    color: var(--muted);
}

/* ---------- Buttons ---------- */
div.stButton > button,
div.stDownloadButton > button,
div.stLinkButton > a {
    height: auto !important;
    min-height: 2.5rem !important;
    padding: 0.48rem 0.95rem !important;
    white-space: normal !important;
    border-radius: 2px !important;
    font-weight: 600 !important;
    transition: none !important;
}

div.stButton > button p,
div.stButton > button span,
div.stDownloadButton > button p,
div.stLinkButton > a p,
[data-testid="stCheckbox"] label p {
    white-space: normal !important;
    overflow: visible !important;
    text-overflow: clip !important;
    line-height: 1.3 !important;
}

button[kind="primary"],
[data-testid="stBaseButton-primary"] {
    background: var(--primary) !important;
    border: 1px solid var(--primary) !important;
    color: #ffffff !important;
    box-shadow: 0 2px 0 var(--primary-edge) !important;
}

button[kind="primary"] p,
button[kind="primary"] span,
button[kind="primary"] div,
[data-testid="stBaseButton-primary"] p {
    color: #ffffff !important;
    font-weight: 600 !important;
}

button[kind="primary"]:hover,
[data-testid="stBaseButton-primary"]:hover {
    background: var(--primary-hover) !important;
    border-color: var(--primary-hover) !important;
}

button[kind="secondary"],
[data-testid="stBaseButton-secondary"],
div.stLinkButton > a {
    background: var(--secondary) !important;
    border: 1px solid var(--line-soft) !important;
    color: var(--ink) !important;
    box-shadow: 0 2px 0 var(--secondary-edge) !important;
}

button[kind="secondary"]:hover,
[data-testid="stBaseButton-secondary"]:hover,
div.stLinkButton > a:hover {
    background: var(--secondary-hover) !important;
    border-color: var(--line) !important;
}

div.stButton > button:active,
div.stDownloadButton > button:active,
div.stLinkButton > a:active {
    transform: translateY(2px);
    box-shadow: none !important;
}

div.stButton > button:disabled {
    background: #f4f6f9 !important;
    border-color: var(--line-hair) !important;
    box-shadow: none !important;
    color: #64748b !important;
}

div.stButton > button:disabled p { color: #64748b !important; }

/* High-visibility keyboard focus */
div.stButton > button:focus-visible,
div.stDownloadButton > button:focus-visible,
div.stLinkButton > a:focus-visible {
    outline: 3px solid transparent !important;
    background: var(--focus) !important;
    border-color: var(--focus) !important;
    box-shadow: 0 2px 0 var(--ink) !important;
    color: var(--ink) !important;
}

div.stButton > button:focus-visible p,
div.stDownloadButton > button:focus-visible p,
div.stLinkButton > a:focus-visible p {
    color: var(--ink) !important;
}

/* ---------- Containers & Form fields ---------- */
[data-testid="stForm"],
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stVerticalBlockBorderWrapper"] > div {
    border-radius: 2px !important;
    border-color: var(--line-soft) !important;
}

[data-testid="stWidgetLabel"] p {
    font-weight: 600;
    font-size: 0.92rem;
    color: var(--brand);
}

[data-testid="stTextInputRootElement"],
div[data-baseweb="base-input"],
div[data-baseweb="input"],
div[data-baseweb="input"] > div,
div[data-baseweb="select"] > div,
div[data-baseweb="textarea"] {
    border-radius: 2px !important;
    border-color: #64748b !important;
    background: #ffffff !important;
}

div[data-baseweb="input"] input,
div[data-baseweb="textarea"] textarea {
    background: #ffffff !important;
    color: var(--ink) !important;
}

div[data-baseweb="base-input"]:focus-within,
div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within,
div[data-baseweb="textarea"]:focus-within {
    border-color: var(--ink) !important;
    box-shadow: 0 0 0 3px var(--focus) !important;
}

[data-testid="stFileUploaderDropzone"] {
    border-radius: 2px !important;
    background: var(--quiet) !important;
    border: 1px dashed var(--brand-bar) !important;
}

/* ---------- Expanders styled like plain disclosure links ---------- */
[data-testid="stExpander"] details {
    border: 1px solid var(--line-soft) !important;
    border-radius: 2px !important;
    background: #ffffff;
}

[data-testid="stExpander"] summary p {
    color: var(--brand);
    font-weight: 700;
    text-decoration: underline;
    text-underline-offset: 3px;
}

/* ---------- Tables ---------- */
[data-testid="stDataFrame"] {
    border: 1px solid var(--line-soft);
    border-radius: 2px;
}

/* ---------- Review inspector ---------- */
.req-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 0.5rem;
}

.req-id {
    font-size: 1.08rem;
    font-weight: 700;
    color: var(--brand);
}

.inspector-quote {
    border: 1px solid var(--line-hair);
    border-left: 4px solid var(--brand);
    background: var(--quiet);
    padding: 0.7rem 0.95rem;
    margin: 0 0 0.85rem 0;
    font-size: 0.94rem;
    line-height: 1.5;
    color: var(--ink);
    overflow-wrap: anywhere;
}

.evidence-box {
    border: 1px solid var(--line-soft);
    background: #fafbfd;
    padding: 0.75rem 0.9rem;
    margin-bottom: 0.75rem;
    border-radius: 2px;
}

.evidence-title {
    font-weight: 700;
    font-size: 0.92rem;
    margin-bottom: 0.3rem;
    color: var(--brand);
}

.evidence-text {
    font-size: 0.9rem;
    line-height: 1.45;
    color: var(--ink-2);
    overflow-wrap: anywhere;
}

.inset {
    border: 1px solid #bfdbfe;
    border-left: 4px solid var(--brand-bar);
    background: var(--surface-blue);
    padding: 0.55rem 0.85rem;
    margin: 0.5rem 0;
    font-size: 0.88rem;
    color: var(--ink);
}

/* ---------- Footer ---------- */
.gov-footer {
    border-top: 3px solid var(--brand);
    background: var(--quiet);
    margin-top: 2rem;
    padding: 0.75rem 0.9rem;
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 0.5rem 1rem;
    font-size: 0.82rem;
    color: var(--muted);
}

.footer-credit {
    margin-left: auto;
    font-size: 0.82rem;
    font-weight: 700;
    color: var(--brand);
    background: #ffffff;
    border: 1px solid var(--line-soft);
    padding: 0.22rem 0.65rem;
    border-radius: 2px;
    white-space: nowrap;
}

@media (prefers-reduced-motion: reduce) {
    div.stButton > button:active,
    div.stDownloadButton > button:active,
    div.stLinkButton > a:active {
        transform: none;
    }
}
</style>
"""
st.markdown(DOSSIER_REVIEW_CSS, unsafe_allow_html=True)


# Initialize Session State
def init_app_state():
    """Initialize session state parameters for Dossier Review.
    Starts with a clean, empty state. Does NOT auto-load example demo data.
    """
    if "submission_started" not in st.session_state:
        st.session_state["submission_started"] = False
    if "working_df" not in st.session_state:
        st.session_state["working_df"] = pd.DataFrame()
    if "product_name" not in st.session_state:
        st.session_state["product_name"] = ""
    if "dosage_form" not in st.session_state:
        st.session_state["dosage_form"] = ""
    if "strength" not in st.session_state:
        st.session_state["strength"] = ""
    if "route_of_admin" not in st.session_state:
        st.session_state["route_of_admin"] = ""
    if "indication" not in st.session_state:
        st.session_state["indication"] = ""
    if "regulatory_jurisdiction" not in st.session_state:
        st.session_state["regulatory_jurisdiction"] = "India — CDSCO (Central Drugs Standard Control Organization)"
    if "submission_type" not in st.session_state:
        st.session_state["submission_type"] = "Generic / Abbreviated Application"
    if "dossier_reference" not in st.session_state:
        st.session_state["dossier_reference"] = ""
    if "reference_framework" not in st.session_state:
        st.session_state["reference_framework"] = "ICH Common Technical Document (CTD) Hierarchy (Modules 1–5)"
    if "source_filename" not in st.session_state:
        st.session_state["source_filename"] = ""
    if "active_mode" not in st.session_state:
        st.session_state["active_mode"] = "None"
    if "selected_req_id" not in st.session_state:
        st.session_state["selected_req_id"] = None
    if "doc_history" not in st.session_state:
        st.session_state["doc_history"] = []
    if "source_check_data" not in st.session_state:
        st.session_state["source_check_data"] = get_cached_source_check()
    if "main_nav" not in st.session_state:
        st.session_state["main_nav"] = "Workspace"
    if "notice_acknowledged" not in st.session_state:
        st.session_state["notice_acknowledged"] = False
    if "flash_message" not in st.session_state:
        st.session_state["flash_message"] = None


init_app_state()


def reset_submission_state():
    """Reset the active review session while keeping the modal notice acknowledged."""
    st.session_state["submission_started"] = False
    st.session_state["working_df"] = pd.DataFrame()
    st.session_state["product_name"] = ""
    st.session_state["dosage_form"] = ""
    st.session_state["strength"] = ""
    st.session_state["route_of_admin"] = ""
    st.session_state["indication"] = ""
    st.session_state["regulatory_jurisdiction"] = "India — CDSCO (Central Drugs Standard Control Organization)"
    st.session_state["submission_type"] = "Generic / Abbreviated Application"
    st.session_state["dossier_reference"] = ""
    st.session_state["source_filename"] = ""
    st.session_state["active_mode"] = "None"
    st.session_state["selected_req_id"] = None
    st.session_state["doc_history"] = []
    st.session_state["flash_message"] = "Workspace cleared."
    st.session_state["nav_target"] = "Workspace"
    st.rerun()


STEP_LABELS = ["Submission", "Documents", "Review", "Reports"]


def short_authority_label(jurisdiction: str) -> str:
    """Return compact regulatory authority display label from full dropdown value."""
    return jurisdiction.split(" (")[0] if jurisdiction else "Not selected"


def panel_header_html(title: str, subtitle: str = "", navy: bool = False) -> str:
    """Build an institutional section panel header bar (CDSCO SUGAM / NIC card style)."""
    cls = "panel-head navy" if navy else "panel-head"
    sub_html = f'<span class="panel-head-sub">{html.escape(subtitle)}</span>' if subtitle else ""
    return f'<div class="{cls}"><span class="panel-head-title">{html.escape(title)}</span>{sub_html}</div>'


def render_workflow_steps(current_step: int):
    """Render a segmented 4-step indicator (pattern adapted from USWDS).

    A segment is marked done only when that step really has data behind it,
    so the indicator never shows invented progress.
    """
    done_flags = [
        st.session_state["submission_started"],
        not st.session_state["working_df"].empty,
        current_step > 3,
        False,
    ]
    parts = []
    for num, (label, is_done) in enumerate(zip(STEP_LABELS, done_flags), start=1):
        if num == current_step:
            cls, state = "step-seg current", "current step"
        elif is_done:
            cls, state = "step-seg done", "completed"
        else:
            cls, state = "step-seg", "not completed"
        parts.append(
            f'<li class="{cls}"><span class="sr-only">Step {num}, {state}: </span>{num}. {label}</li>'
        )
    st.markdown(
        f'<ol class="step-ind" aria-label="Progress" style="list-style:none;padding:0;">{"".join(parts)}</ol>',
        unsafe_allow_html=True,
    )


def render_page_heading(
    title: str,
    intro: str = "",
    step: int | None = None,
    breadcrumbs: list[str] | None = None,
):
    """Render government-portal breadcrumbs, step pill/bar, main page h1, and intro."""
    crumbs = breadcrumbs or ["Home", "Workspace"]
    bc_parts = []
    for i, item in enumerate(crumbs):
        if i > 0:
            bc_parts.append('<span class="bc-sep" aria-hidden="true">/</span>')
        cls = "bc-current" if i == len(crumbs) - 1 else "bc-link"
        bc_parts.append(f'<span class="{cls}">{html.escape(item)}</span>')
    badge_html = (
        f'<span class="step-badge-pill">Step {step} of 4</span>'
        if step
        else ""
    )
    bc_html = (
        '<div class="breadcrumb-row">'
        f'<nav class="breadcrumb-nav" aria-label="Breadcrumb">{"".join(bc_parts)}</nav>'
        f'{badge_html}'
        '</div>'
    )
    st.markdown(bc_html, unsafe_allow_html=True)

    if step:
        render_workflow_steps(step)

    intro_html = f'<p class="page-intro">{html.escape(intro)}</p>' if intro else ""
    st.markdown(
        f'<div role="heading" aria-level="1" class="page-title">{html.escape(title)}</div>{intro_html}',
        unsafe_allow_html=True,
    )


def status_tag(status: str) -> str:
    """Return an HTML status tag; the label text always carries the meaning, not just colour."""
    css = {
        "Available": "tag-green",
        "Missing": "tag-red",
        "Needs review": "tag-yellow",
        "Verified": "tag-green",
        "Gap identified": "tag-red",
        "Pending review": "tag-yellow",
        "No items": "tag-grey",
    }.get(status, "tag-grey")
    return f'<span class="tag {css}">{html.escape(status)}</span>'


def summary_list_html(rows, extra_class: str = "") -> str:
    """Build a key/value summary list. Values are escaped here."""
    body = "".join(
        f'<div class="sl-row"><div class="sl-key">{html.escape(str(k))}</div>'
        f'<div class="sl-val">{html.escape(str(v))}</div></div>'
        for k, v in rows
    )
    return f'<div class="summary-list {extra_class}">{body}</div>'


# Modal Academic Notice Dialog via st.dialog
@st.dialog("Academic notice")
def render_notice_modal():
    """Display the required academic prototype disclaimer in a modal dialog."""
    st.markdown(
        """
        Dossier Review demonstrates preliminary pharmaceutical submission checks in an offline academic environment.

        - Independent academic prototype; not affiliated with CDSCO, PCI, or any government ministry.
        - Reference datasets and keyword rules are for demonstration only.
        - Classifications, CTD mappings, and statuses require manual regulatory verification.
        - Text similarity measures word overlap only and does not determine compliance.
        - All documents remain on this local workstation.
        """
    )
    if st.button("Acknowledge", type="primary", use_container_width=True):
        st.session_state["notice_acknowledged"] = True
        st.rerun()


# Trigger dialog once per session on first visit
if not st.session_state.get("notice_acknowledged", False):
    render_notice_modal()


# Sidebar Navigation (Exactly Five Sections)
NAV_SECTIONS = [
    "Workspace",
    "Submission",
    "Sources & Documents",
    "Review",
    "Reports"
]

with st.sidebar:
    st.markdown('<div class="side-label">Navigation</div>', unsafe_allow_html=True)

    # Programmatic navigation override (shared between sidebar and top horizontal navbar)
    target_nav = st.session_state.get("nav_target", None)
    if target_nav and target_nav in NAV_SECTIONS:
        st.session_state["main_nav"] = target_nav
        st.session_state["nav_target"] = None

    active_section = st.radio(
        "Navigation",
        NAV_SECTIONS,
        key="main_nav",
        label_visibility="collapsed"
    )

    # Active submission summary (only real values; nothing shown before a submission starts)
    st.markdown('<div class="side-label" style="margin-top:0.9rem;">Active Submission</div>', unsafe_allow_html=True)
    if st.session_state["submission_started"]:
        side_rows = [
            ("Product", st.session_state["product_name"] or "Not specified"),
            ("Authority", short_authority_label(st.session_state["regulatory_jurisdiction"])),
            ("Source", st.session_state["active_mode"] if st.session_state["active_mode"] != "None" else "Pending"),
        ]
        st.markdown(
            f'<div class="side-box">{summary_list_html(side_rows, "side-summary")}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="side-box"><div style="font-size:0.84rem;color:#475569;">No active submission. Start in Submission or load a guideline in Sources &amp; Documents.</div></div>',
            unsafe_allow_html=True,
        )

    # Re-open the academic notice
    if st.button("Academic notice", use_container_width=True):
        render_notice_modal()


# Indian Pharmaceutical Regulatory Portal Header:
# 1) Slender tricolour hairline + utility notice bar
# 2) Clean masthead (independent academic identification)
# 3) Horizontal interactive deep-navy section navigation synced with sidebar
_step_by_section = {
    "Workspace": "Overview",
    "Submission": "Step 1 of 4",
    "Sources & Documents": "Step 2 of 4",
    "Review": "Step 3 of 4",
    "Reports": "Step 4 of 4",
}
_wf_badge = _step_by_section.get(active_section, "Active")
if not st.session_state["working_df"].empty:
    _wf_badge += f" · {len(st.session_state['working_df'])} requirements"
_scope_badge = f"Authority: {short_authority_label(st.session_state['regulatory_jurisdiction'])}"

# Minimal geometric pharmaceutical ledger mark (independent prototype icon, zero official govt seals)
_PORTAL_SVG = (
    '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0d3b66" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>'
    '<path d="M9 7h6"/><path d="M9 11h6"/><path d="M9 15h4"/>'
    '</svg>'
)

st.markdown(
    '<div class="portal-chrome" role="banner">'
    '<div class="gov-tricolour-strip" aria-hidden="true"></div>'
    '<div class="gigw-utility-bar">'
    '<span class="util-left">Dossier Review · Local academic prototype (non-official)</span>'
    '<span class="util-right">'
    '<a class="util-link" href="#main-content">Skip to main content</a>'
    '<span class="util-sep" aria-hidden="true">|</span>'
    '<span>ICH CTD (M1–M5)</span>'
    '</span>'
    '</div>'
    '<div class="gov-masthead">'
    '<div class="masthead-brand">'
    f'<div class="masthead-mark">{_PORTAL_SVG}</div>'
    '<div class="masthead-titles">'
    '<div class="gov-brand">Dossier Review</div>'
    '<div class="gov-brand-sub">Pharmaceutical Submission Review</div>'
    '</div>'
    '</div>'
    '<div class="masthead-meta">'
    f'<span class="meta-pill workflow">{html.escape(_wf_badge)}</span>'
    f'<span class="meta-pill scope">{html.escape(_scope_badge)}</span>'
    '</div>'
    '</div>'
    '</div>',
    unsafe_allow_html=True,
)

with st.container(key="top_portal_nav"):
    nav_cols = st.columns(len(NAV_SECTIONS))
    for col, sec_name in zip(nav_cols, NAV_SECTIONS):
        with col:
            is_cur = sec_name == active_section
            if st.button(
                sec_name,
                key=f"top_nav_{sec_name}",
                type="primary" if is_cur else "secondary",
                use_container_width=True,
            ):
                if not is_cur:
                    st.session_state["nav_target"] = sec_name
                    st.rerun()

st.markdown('<div id="main-content"></div>', unsafe_allow_html=True)

flash_msg = st.session_state.pop("flash_message", None)
if flash_msg:
    st.markdown(f'<div class="flash" role="status">{html.escape(flash_msg)}</div>', unsafe_allow_html=True)


# ==============================================================================
# SECTION 1: WORKSPACE
# ==============================================================================
if active_section == "Workspace":
    df = st.session_state["working_df"]
    started = st.session_state["submission_started"]
    metrics = compute_gap_metrics(df) if not df.empty else {
        "total_candidates": 0, "available_count": 0, "missing_count": 0, "needs_review_count": 0
    }

    render_page_heading(
        "Workspace",
        "Submission review workflow.",
        breadcrumbs=["Home", "Workspace"],
    )

    step1_done = started
    step2_done = not df.empty
    avail = int(metrics["available_count"])
    rev = int(metrics["needs_review_count"])
    miss = int(metrics["missing_count"])

    if not step2_done:
        notice_html = (
            '<div class="portal-notice">'
            '<strong>Notice:</strong> Local academic prototype. '
            'Begin in <b>1. Submission</b> or load documents in <b>2. Sources &amp; documents</b>.'
            '</div>'
        )
    else:
        notice_html = (
            '<div class="portal-notice">'
            f'Tracking <b>{int(metrics["total_candidates"])}</b> requirements for '
            f'<b>{html.escape(st.session_state["product_name"] or "Unspecified product")}</b> '
            f'({avail} Available, {miss} Missing, {rev} Needs review).'
            '</div>'
        )
    st.markdown(notice_html, unsafe_allow_html=True)

    if not step2_done:
        step3_tag = '<span class="tag tag-grey">Not ready</span>'
        step4_tag = '<span class="tag tag-grey">Not ready</span>'
    else:
        step3_tag = '<span class="tag tag-green">Reviewed</span>' if rev == 0 else '<span class="tag tag-yellow">Needs review</span>'
        step4_tag = '<span class="tag tag-blue">Ready</span>'

    tasks = [
        {
            "key": "ws_step1",
            "title": "1. Submission",
            "hint": (
                f"{st.session_state['product_name'] or 'Unspecified product'} · {st.session_state['dosage_form'] or 'Unspecified dosage form'}"
                if step1_done else "Product name, dosage form, strength, and authority."
            ),
            "tag": '<span class="tag tag-green">Completed</span>' if step1_done else '<span class="tag tag-grey">Not started</span>',
            "btn_label": "Edit" if step1_done else "Start",
            "btn_type": "secondary" if step1_done else "primary",
            "target": "Submission",
            "disabled": False,
        },
        {
            "key": "ws_step2",
            "title": "2. Sources & documents",
            "hint": (
                f"{st.session_state['source_filename']} · {len(df)} requirements"
                if step2_done else "Sample dataset or guideline PDF/TXT upload."
            ),
            "tag": '<span class="tag tag-green">Completed</span>' if step2_done else '<span class="tag tag-grey">Not started</span>',
            "btn_label": "Change" if step2_done else ("Start" if step1_done else "Open"),
            "btn_type": "primary" if (step1_done and not step2_done) else "secondary",
            "target": "Sources & Documents",
            "disabled": False,
        },
        {
            "key": "ws_step3",
            "title": "3. Requirement review",
            "hint": (
                f"{avail} Available · {miss} Missing · {rev} Needs review"
                if step2_done else "Disciplines, CTD modules (M1–M5), and evidence verification."
            ),
            "tag": step3_tag,
            "btn_label": "Open",
            "btn_type": "primary" if step2_done else "secondary",
            "target": "Review",
            "disabled": not step2_done,
        },
        {
            "key": "ws_step4",
            "title": "4. Reports",
            "hint": "Download PDF report and Excel workbook.",
            "tag": step4_tag,
            "btn_label": "Open",
            "btn_type": "secondary",
            "target": "Reports",
            "disabled": not step2_done,
        },
    ]

    with st.container(key="task_list"):
        st.markdown(panel_header_html("Review Workflow", "4 Steps"), unsafe_allow_html=True)
        for task in tasks:
            col_t, col_s, col_a = st.columns([3.2, 1.3, 1.4], vertical_alignment="center")
            with col_t:
                st.markdown(
                    f'<div class="task-name">{html.escape(task["title"])}</div>'
                    f'<div class="task-hint">{html.escape(task["hint"])}</div>',
                    unsafe_allow_html=True,
                )
            with col_s:
                st.markdown(f'<div class="task-tag-wrap">{task["tag"]}</div>', unsafe_allow_html=True)
            with col_a:
                if st.button(
                    task["btn_label"],
                    key=task["key"],
                    type=task["btn_type"],
                    disabled=task["disabled"],
                    use_container_width=True,
                ):
                    st.session_state["nav_target"] = task["target"]
                    st.rerun()

    if started:
        with st.container(border=True):
            st.markdown(panel_header_html("Submission Summary", st.session_state["active_mode"]), unsafe_allow_html=True)
            profile_rows = [
                ("Product", st.session_state["product_name"] or "Not specified"),
                ("Dosage form", st.session_state["dosage_form"] or "Not specified"),
                ("Strength", st.session_state["strength"] or "Not specified"),
                ("Route", st.session_state["route_of_admin"] or "Not specified"),
                ("Authority", st.session_state["regulatory_jurisdiction"]),
                ("Application type", st.session_state["submission_type"]),
                ("Dossier reference", st.session_state["dossier_reference"] or "Not assigned"),
                ("Source mode", st.session_state["active_mode"]),
            ]
            if not df.empty:
                profile_rows.append(
                    ("Requirements", f"{metrics['total_candidates']} total ({avail} Available, {rev} Needs review, {miss} Missing)")
                )
            st.markdown(summary_list_html(profile_rows), unsafe_allow_html=True)

            history = st.session_state.get("doc_history", [])
            if history:
                st.markdown('<div class="section-subtitle small" style="margin-top:0.4rem;">Processed documents</div>', unsafe_allow_html=True)
                doc_rows = [
                    (
                        item.get("filename", "Source"),
                        f"{item.get('pages', 0)} pages · {item.get('requirements', 0)} requirements · {item.get('status', 'Processed')} ({item.get('processed_time', '')})",
                    )
                    for item in history
                ]
                st.markdown(summary_list_html(doc_rows), unsafe_allow_html=True)

            col_rst, _ = st.columns([1.6, 4.4])
            with col_rst:
                if st.button("Reset workspace", type="secondary", use_container_width=True):
                    reset_submission_state()


# ==============================================================================
# SECTION 2: SUBMISSION
# ==============================================================================
elif active_section == "Submission":
    render_page_heading(
        "Submission",
        "Product formulation details and target regulatory authority.",
        step=1,
        breadcrumbs=["Home", "Workspace", "Submission"],
    )

    with st.container(border=True):
        st.markdown(panel_header_html("Product & Authority Details", "Step 1 of 4"), unsafe_allow_html=True)
        col1, col2 = st.columns(2)

        with col1:
            prod_input = st.text_input(
                "Product name",
                value=st.session_state["product_name"],
                placeholder="Paracetamol",
            )

            dosage_options = [
                "Immediate-release oral tablet",
                "Modified-release oral tablet",
                "Hard gelatin oral capsule",
                "Oral suspension / solution",
                "Parenteral injection / infusion",
                "Topical semi-solid ointment / cream"
            ]
            current_dosage_idx = dosage_options.index(st.session_state["dosage_form"]) if st.session_state["dosage_form"] in dosage_options else 0
            dosage_input = st.selectbox("Dosage form", dosage_options, index=current_dosage_idx)

            strength_input = st.text_input(
                "Strength",
                value=st.session_state["strength"],
                placeholder="500 mg",
            )

            route_input = st.text_input(
                "Route of administration",
                value=st.session_state["route_of_admin"],
                placeholder="Oral",
            )

        with col2:
            indication_input = st.text_input(
                "Therapeutic indication (optional)",
                value=st.session_state["indication"],
                placeholder="Analgesic and antipyretic",
            )

            jurisdiction_options = [
                "India — CDSCO (Central Drugs Standard Control Organization)",
                "European Union — EMA (Reference)",
                "United States — FDA (Reference)",
                "Other jurisdiction"
            ]
            current_jur_idx = jurisdiction_options.index(st.session_state["regulatory_jurisdiction"]) if st.session_state["regulatory_jurisdiction"] in jurisdiction_options else 0
            jurisdiction_input = st.selectbox(
                "Regulatory authority",
                jurisdiction_options,
                index=current_jur_idx,
            )

            submission_types = [
                "Generic / Abbreviated Application",
                "New Chemical Entity (NCE)",
                "Post-Approval Variation",
                "Preliminary Gap Audit"
            ]
            current_subtype_idx = submission_types.index(st.session_state["submission_type"]) if st.session_state["submission_type"] in submission_types else 0
            subtype_input = st.selectbox(
                "Application type",
                submission_types,
                index=current_subtype_idx,
            )

            ref_input = st.text_input(
                "Dossier reference (optional)",
                value=st.session_state["dossier_reference"],
                placeholder="DOS-2026-001",
            )

        st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

        col_sub_act1, col_sub_act2, _ = st.columns([2.2, 1.5, 2.5], vertical_alignment="center")
        with col_sub_act1:
            if st.button("Save & continue", type="primary", use_container_width=True):
                st.session_state["product_name"] = prod_input.strip()
                st.session_state["dosage_form"] = dosage_input
                st.session_state["strength"] = strength_input.strip()
                st.session_state["route_of_admin"] = route_input.strip()
                st.session_state["indication"] = indication_input.strip()
                st.session_state["regulatory_jurisdiction"] = jurisdiction_input
                st.session_state["submission_type"] = subtype_input
                st.session_state["dossier_reference"] = ref_input.strip()
                st.session_state["submission_started"] = True
                st.session_state["flash_message"] = "Submission details saved."
                st.session_state["nav_target"] = "Sources & Documents"
                st.rerun()
        with col_sub_act2:
            if st.button("Skip step", type="secondary", use_container_width=True):
                st.session_state["flash_message"] = "Skipped to documents."
                st.session_state["nav_target"] = "Sources & Documents"
                st.rerun()


# ==============================================================================
# SECTION 3: SOURCES & DOCUMENTS
# ==============================================================================
elif active_section == "Sources & Documents":
    render_page_heading(
        "Sources & documents",
        "Load the sample dataset or upload a regulatory document.",
        step=2,
        breadcrumbs=["Home", "Workspace", "Sources & Documents"],
    )

    with st.container(border=True):
        st.markdown(panel_header_html("Sample Dataset", "8 records"), unsafe_allow_html=True)
        col_ex1, col_ex2 = st.columns([4, 2.2], vertical_alignment="center")
        with col_ex1:
            st.write("Paracetamol 500 mg immediate-release tablet (8 requirements and checklist statuses).")
        with col_ex2:
            load_example_clicked = st.button("Load sample & continue", type="primary", use_container_width=True)

    with st.container(border=True):
        st.markdown(panel_header_html("Document Upload", "PDF or TXT"), unsafe_allow_html=True)
        st.caption("Extract requirements from searchable PDF or TXT documents. Image-only scans are unsupported.")

        col_u1, col_u2 = st.columns(2)
        with col_u1:
            st.markdown('<div class="section-subtitle small">1. Regulatory guideline</div>', unsafe_allow_html=True)
            uploaded_guideline = st.file_uploader(
                "Guideline document (PDF or TXT)",
                type=["pdf", "txt"],
            )
            sample_bundle_checkbox = st.checkbox("Use bundled sample (sample_oral_guidance.pdf)", value=False)

        with col_u2:
            st.markdown('<div class="section-subtitle small">2. Dossier checklist (optional)</div>', unsafe_allow_html=True)
            uploaded_checklist = st.file_uploader(
                "Dossier checklist (CSV, optional)",
                type=["csv"],
                help="Unmatched requirements default to Needs review.",
            )

        st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

        col_act1, col_act2, col_act3 = st.columns([2, 1.2, 1.2], vertical_alignment="center")
        with col_act1:
            process_clicked = st.button("Extract & continue", type="primary", use_container_width=True)
        with col_act2:
            skip_doc_clicked = st.button("Skip step", type="secondary", use_container_width=True)
        with col_act3:
            back_sub_clicked = st.button("Back", type="secondary", use_container_width=True)

        if back_sub_clicked:
            st.session_state["nav_target"] = "Submission"
            st.rerun()

        if skip_doc_clicked:
            st.session_state["flash_message"] = (
                "Proceeding with loaded requirements."
                if not st.session_state["working_df"].empty
                else "Skipped document upload. No records loaded."
            )
            st.session_state["nav_target"] = "Review"
            st.rerun()

        if load_example_clicked:
            req_df, _ = load_regulatory_requirements()
            chk_df, _ = load_dossier_checklist()
            merged = merge_requirements_with_checklist(req_df, chk_df)
            st.session_state["working_df"] = merged
            st.session_state["source_filename"] = "regulatory_requirements.csv (Sample)"
            st.session_state["active_mode"] = "Sample dataset"
            st.session_state["submission_started"] = True
            if not merged.empty:
                st.session_state["selected_req_id"] = merged["Requirement_ID"].iloc[0]
            if not st.session_state["product_name"]:
                st.session_state["product_name"] = "Paracetamol"
                st.session_state["dosage_form"] = "Immediate-release oral tablet"
                st.session_state["strength"] = "500 mg"
                st.session_state["route_of_admin"] = "Oral"
                st.session_state["indication"] = "Analgesic and antipyretic"
                st.session_state["dossier_reference"] = "SAMPLE-PAR-2026-01"

            existing_demo = [h for h in st.session_state["doc_history"] if "regulatory_requirements.csv" in h["filename"]]
            if not existing_demo:
                st.session_state["doc_history"].insert(0, {
                    "filename": "regulatory_requirements.csv",
                    "processed_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    "pages": "N/A",
                    "requirements": len(merged),
                    "status": "Loaded"
                })

            st.session_state["flash_message"] = f"Loaded {len(merged)} sample requirements."
            st.session_state["nav_target"] = "Review"
            st.rerun()

        if process_clicked:
            target_bytes = None
            target_name = None

            if uploaded_guideline is not None:
                target_bytes = uploaded_guideline.getvalue()
                target_name = uploaded_guideline.name
            elif sample_bundle_checkbox:
                sample_path = Path(__file__).resolve().parent.parent / "data" / "raw_regulatory_documents" / "sample_oral_guidance.pdf"
                if sample_path.exists():
                    target_bytes = sample_path.read_bytes()
                    target_name = "sample_oral_guidance.pdf"
                else:
                    st.error("Bundled guideline file not found.")

            if not target_bytes or not target_name:
                st.warning("Upload a PDF or TXT file, or select the bundled sample.")
            else:
                with st.spinner(f"Parsing {target_name}..."):
                    pages_data, metadata, error = process_document(target_bytes, target_name)

                    if error:
                        st.error(error)
                        if metadata.get("is_scanned_or_empty"):
                            st.warning("No extractable text found. Scanned image PDFs are not supported.")
                    else:
                        candidates = extract_candidate_requirements(
                            pages_data,
                            source_filename=target_name,
                            authority_name=st.session_state["regulatory_jurisdiction"],
                            id_prefix="REQ-EXT"
                        )

                        if not candidates:
                            st.warning("No requirement cues ('shall', 'must', 'should', etc.) detected in this document.")
                        else:
                            cand_df = pd.DataFrame(candidates)
                            for idx, row in cand_df.iterrows():
                                text = row["Requirement_Text"]
                                cat, _, cat_rsn = classify_requirement(text)
                                ctd, _, ctd_rsn = suggest_ctd_module(cat, text)
                                cand_df.at[idx, "Category"] = cat
                                cand_df.at[idx, "CTD_Module"] = ctd
                                cand_df.at[idx, "Classification_Reason"] = cat_rsn
                                cand_df.at[idx, "CTD_Reason"] = ctd_rsn

                            if uploaded_checklist:
                                try:
                                    chk_df = pd.read_csv(uploaded_checklist).fillna("Not provided")
                                    working = merge_requirements_with_checklist(cand_df, chk_df)
                                except Exception as exc:
                                    st.warning(f"Checklist CSV could not be read ({exc}); defaulting status to Needs review.")
                                    working = cand_df
                                    working["Dossier_Status"] = "Needs review"
                                    working["Evidence_Description"] = "Not provided"
                                    working["Priority"] = "Medium"
                                    working["Reviewer_Notes"] = "Pending manual review"
                            else:
                                working = cand_df
                                working["Dossier_Status"] = "Needs review"
                                working["Evidence_Description"] = "Not provided"
                                working["Priority"] = "Medium"
                                working["Reviewer_Notes"] = "Pending evidence verification"

                            st.session_state["working_df"] = working
                            st.session_state["source_filename"] = target_name
                            st.session_state["active_mode"] = "Uploaded document"
                            st.session_state["submission_started"] = True
                            st.session_state["selected_req_id"] = working["Requirement_ID"].iloc[0]

                            st.session_state["doc_history"].insert(0, {
                                "filename": target_name,
                                "processed_time": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "pages": len(pages_data),
                                "requirements": len(working),
                                "status": "Processed"
                            })

                            st.session_state["flash_message"] = (
                                f"Extracted {len(working)} requirements from {target_name} ({len(pages_data)} pages)."
                            )
                            st.session_state["nav_target"] = "Review"
                            st.rerun()

    with st.expander("Official regulatory sources", expanded=False):
        sources = get_official_sources()
        table_rows = [
            {
                "Source": s["source"],
                "Authority": s["authority"],
                "Jurisdiction": s["jurisdiction"],
                "Version / date": s["version_date"],
                "Status": s["source_status"],
                "URL": s["url"],
            }
            for s in sources
        ]
        st.dataframe(
            pd.DataFrame(table_rows),
            column_config={
                "URL": st.column_config.LinkColumn("Link", display_text="Open")
            },
            use_container_width=True,
            hide_index=True,
        )

        st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

        col_srch1, col_srch2, col_srch3 = st.columns([2, 3, 1.5], vertical_alignment="bottom")
        with col_srch1:
            search_domain = st.selectbox(
                "Domain",
                ["cdsco.gov.in", "admin.ich.org", "ema.europa.eu", "fda.gov"],
                index=0,
            )
        with col_srch2:
            search_terms = st.text_input(
                "Search terms",
                value="solid oral dosage specification",
                placeholder="tablet dissolution stability",
            )
        with col_srch3:
            search_url = generate_search_query_url(search_domain, search_terms)
            st.link_button("Search", search_url, use_container_width=True)

        st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

        col_chk1, col_chk2 = st.columns([2, 5], vertical_alignment="center")
        with col_chk1:
            check_clicked = st.button("Check link status", type="secondary", use_container_width=True)
        with col_chk2:
            st.caption("Checks HTTP status of listed authority URLs.")

        if check_clicked:
            with st.spinner("Checking source URLs..."):
                st.session_state["source_check_data"] = check_source_availability(timeout_sec=3.0)

        cached_chk = st.session_state.get("source_check_data")
        if cached_chk:
            checked_at = html.escape(str(cached_chk["checked_at"]))
            reachable = int(cached_chk["reachable_count"])
            total_src = int(cached_chk["total_sources"])
            unreachable = int(cached_chk["unreachable_count"])
            st.markdown(
                f'<div class="inset"><b>Availability check:</b> {checked_at} · '
                f'Reachable {reachable}/{total_src} · Unreachable {unreachable}.</div>',
                unsafe_allow_html=True,
            )
            chk_rows = [
                {
                    "Source": r["source"],
                    "Status": r["status"],
                    "Last-Modified": r["last_modified"],
                    "Details": r["details"],
                }
                for r in cached_chk["results"]
            ]
            st.dataframe(pd.DataFrame(chk_rows), use_container_width=True, hide_index=True)


# ==============================================================================
# SECTION 4: REVIEW
# ==============================================================================
elif active_section == "Review":
    render_page_heading(
        "Requirement review",
        "Review disciplines, CTD module assignments, and dossier evidence.",
        step=3,
        breadcrumbs=["Home", "Workspace", "Review"],
    )

    df = st.session_state["working_df"]

    if df.empty:
        with st.container(border=True):
            st.markdown(panel_header_html("No Requirements Loaded", "Step 2 Required"), unsafe_allow_html=True)
            st.write("Load the sample dataset or upload a guideline document first.")
            col_e1, col_e2, _ = st.columns([2.2, 1.6, 2.2], vertical_alignment="center")
            with col_e1:
                if st.button("Go to documents", type="primary", use_container_width=True):
                    st.session_state["nav_target"] = "Sources & Documents"
                    st.rerun()
            with col_e2:
                if st.button("Skip step", type="secondary", use_container_width=True):
                    st.session_state["nav_target"] = "Reports"
                    st.rerun()
    else:
        rev_metrics = compute_gap_metrics(df)
        st.markdown(
            '<div class="kpi-strip">'
            '<div class="kpi-card navy">'
            '<div class="kpi-label">Total Requirements</div>'
            f'<div class="kpi-val">{int(rev_metrics["total_candidates"])}</div>'
            '</div>'
            '<div class="kpi-card green">'
            '<div class="kpi-label">Available</div>'
            f'<div class="kpi-val">{int(rev_metrics["available_count"])}</div>'
            '</div>'
            '<div class="kpi-card red">'
            '<div class="kpi-label">Missing</div>'
            f'<div class="kpi-val">{int(rev_metrics["missing_count"])}</div>'
            '</div>'
            '<div class="kpi-card amber">'
            '<div class="kpi-label">Needs Review</div>'
            f'<div class="kpi-val">{int(rev_metrics["needs_review_count"])}</div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        tab_inspect, tab_ctd = st.tabs(["Requirements & Inspector", "CTD Modules (M1–M5)"])

        with tab_inspect:
            with st.container(border=True):
                st.markdown(panel_header_html("Requirements Table", f"{len(df)} records"), unsafe_allow_html=True)

                search_query = st.text_input(
                    "Search",
                    placeholder="Requirement text or ID",
                )

                col_f1, col_f2, col_f3 = st.columns(3)
                with col_f1:
                    cat_filter = st.selectbox("Discipline", ["All disciplines"] + VALID_CATEGORIES)
                with col_f2:
                    ctd_filter = st.selectbox("CTD module", ["All modules"] + VALID_CTD_MODULES)
                with col_f3:
                    status_filter = st.selectbox("Status", ["All statuses"] + VALID_STATUSES)

                col_f4, col_f5 = st.columns([3.5, 2], vertical_alignment="center")
                with col_f4:
                    needs_attention_only = st.checkbox("Attention required (Missing or Needs review)", value=False)
                with col_f5:
                    clear_filters = st.button("Reset filters", use_container_width=True)

                filtered_df = df.copy()
                if not clear_filters:
                    if search_query:
                        filtered_df = filtered_df[
                            filtered_df["Requirement_Text"].str.contains(search_query, case=False, na=False) |
                            filtered_df["Requirement_ID"].str.contains(search_query, case=False, na=False)
                        ]
                    if cat_filter != "All disciplines":
                        filtered_df = filtered_df[filtered_df["Category"] == cat_filter]
                    if ctd_filter != "All modules":
                        filtered_df = filtered_df[filtered_df["CTD_Module"] == ctd_filter]
                    if status_filter != "All statuses":
                        filtered_df = filtered_df[filtered_df["Dossier_Status"] == status_filter]
                    if needs_attention_only:
                        filtered_df = filtered_df[filtered_df["Dossier_Status"].isin(["Missing", "Needs review"])]

                st.caption(f"Showing {len(filtered_df)} of {len(df)} records")

                display_columns = ["Requirement_ID", "Category", "CTD_Module", "Priority", "Dossier_Status", "Page"]
                present_cols = [c for c in display_columns if c in filtered_df.columns]
                renamed_view = filtered_df[present_cols].rename(columns={
                    "Requirement_ID": "ID",
                    "Category": "Discipline",
                    "CTD_Module": "CTD module",
                    "Priority": "Priority",
                    "Dossier_Status": "Status",
                    "Page": "Page",
                })
                st.dataframe(renamed_view, use_container_width=True, height=240, hide_index=True)

            with st.container(border=True):
                st.markdown(
                    panel_header_html(
                        "Requirement Inspection",
                        "Reviewer Decision",
                        navy=True,
                    ),
                    unsafe_allow_html=True,
                )

                if filtered_df.empty:
                    st.info("No requirements match the current filters.")
                else:
                    id_list = filtered_df["Requirement_ID"].tolist()
                    current_selected = st.session_state.get("selected_req_id")
                    idx_default = id_list.index(current_selected) if current_selected in id_list else 0

                    active_req_id = st.selectbox(
                        "Requirement ID",
                        id_list,
                        index=idx_default,
                    )
                    st.session_state["selected_req_id"] = active_req_id

                    active_row = df[df["Requirement_ID"] == active_req_id].iloc[0]
                    row_raw_idx = df[df["Requirement_ID"] == active_req_id].index[0]
                    cur_stat = str(active_row.get("Dossier_Status", "Needs review"))

                    col_insp1, col_insp2 = st.columns([3, 2])

                    with col_insp1:
                        meta_rows = [
                            ("Discipline", f"{active_row.get('Category', 'Needs review')} — {active_row.get('Classification_Reason', 'Rule assignment')}"),
                            ("CTD module", f"{active_row.get('CTD_Module', 'Needs review')} — {active_row.get('CTD_Reason', 'CTD mapping rule')}"),
                            ("Priority", str(active_row.get("Priority", "Medium"))),
                            ("Traceability", f"{active_row.get('Source_File', 'N/A')} · Page {active_row.get('Page', 'Not detected')} · {active_row.get('Section', 'Unassigned section')}"),
                        ]
                        insp_html = "".join([
                            '<div class="req-head">',
                            f'<span class="req-id">{html.escape(str(active_row["Requirement_ID"]))}</span>',
                            status_tag(cur_stat),
                            '</div>',
                            f'<div class="inspector-quote">{html.escape(str(active_row["Requirement_Text"]))}</div>',
                            summary_list_html(meta_rows),
                        ])
                        st.markdown(insp_html, unsafe_allow_html=True)

                        source_url = active_row.get("Source_URL", "")
                        if source_url and str(source_url).startswith("http"):
                            st.link_button("Source document link", source_url)

                    with col_insp2:
                        ev_text = html.escape(str(active_row.get("Evidence_Description", "No dossier evidence linked.")))
                        st.markdown(
                            '<div class="evidence-box">'
                            '<div class="evidence-title">Dossier evidence</div>'
                            f'<div class="evidence-text">{ev_text}</div>'
                            '</div>',
                            unsafe_allow_html=True,
                        )

                        if st.button("Compare wording (TF-IDF)", type="secondary", use_container_width=True):
                            score, reason = compute_evidence_similarity(
                                active_row["Requirement_Text"],
                                str(active_row.get("Evidence_Description", "")),
                            )
                            st.markdown(
                                f'<div class="inset"><b>Word similarity:</b> {score:.2f} — {html.escape(reason)} '
                                '<div class="sl-note">Text overlap score only; does not determine compliance.</div></div>',
                                unsafe_allow_html=True,
                            )

                    st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

                    col_rev1, col_rev2 = st.columns([2, 3])
                    with col_rev1:
                        new_status = st.selectbox(
                            "Verification status",
                            VALID_STATUSES,
                            index=VALID_STATUSES.index(cur_stat) if cur_stat in VALID_STATUSES else 2,
                            key=f"rev_status_{active_req_id}",
                        )
                    with col_rev2:
                        new_notes = st.text_area(
                            "Reviewer notes",
                            value=str(active_row.get("Reviewer_Notes", "")),
                            height=82,
                            placeholder="Review rationale or follow-up action",
                            key=f"rev_notes_{active_req_id}",
                        )

                    with st.expander("Edit discipline, CTD module, priority, or evidence", expanded=False):
                        col_ov1, col_ov2 = st.columns(2)
                        with col_ov1:
                            new_category = st.selectbox(
                                "Discipline",
                                VALID_CATEGORIES,
                                index=VALID_CATEGORIES.index(active_row.get("Category", "Needs review")) if active_row.get("Category") in VALID_CATEGORIES else 5,
                                key=f"rev_cat_{active_req_id}",
                            )
                            new_ctd = st.selectbox(
                                "CTD module",
                                VALID_CTD_MODULES,
                                index=VALID_CTD_MODULES.index(active_row.get("CTD_Module", "Needs review")) if active_row.get("CTD_Module") in VALID_CTD_MODULES else 5,
                                key=f"rev_ctd_{active_req_id}",
                            )
                            new_priority = st.selectbox(
                                "Priority",
                                VALID_PRIORITIES,
                                index=VALID_PRIORITIES.index(active_row.get("Priority", "Medium")) if active_row.get("Priority") in VALID_PRIORITIES else 1,
                                key=f"rev_prio_{active_req_id}",
                            )
                        with col_ov2:
                            evidence_desc_input = st.text_area(
                                "Evidence description",
                                value=str(active_row.get("Evidence_Description", "")),
                                height=135,
                                key=f"rev_ev_{active_req_id}",
                            )

                    st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

                    col_rbtn1, col_rbtn2 = st.columns(2, vertical_alignment="center")
                    with col_rbtn1:
                        save_go_clicked = st.button("Save & continue", type="primary", use_container_width=True)
                    with col_rbtn2:
                        save_stay_clicked = st.button("Save decision", type="secondary", use_container_width=True)

                    col_rbtn3, col_rbtn4 = st.columns(2, vertical_alignment="center")
                    with col_rbtn3:
                        skip_rep_clicked = st.button("Skip step", type="secondary", use_container_width=True)
                    with col_rbtn4:
                        back_doc_clicked = st.button("Back", type="secondary", use_container_width=True)

                    if save_stay_clicked or save_go_clicked:
                        df.at[row_raw_idx, "Evidence_Description"] = evidence_desc_input
                        df.at[row_raw_idx, "Dossier_Status"] = new_status
                        df.at[row_raw_idx, "Category"] = new_category
                        df.at[row_raw_idx, "CTD_Module"] = new_ctd
                        df.at[row_raw_idx, "Priority"] = new_priority
                        df.at[row_raw_idx, "Reviewer_Notes"] = new_notes
                        st.session_state["working_df"] = df
                        if save_go_clicked:
                            st.session_state["flash_message"] = (
                                f"Saved {active_req_id} ({new_status}). Proceeding to reports."
                            )
                            st.session_state["nav_target"] = "Reports"
                        else:
                            st.session_state["flash_message"] = f"Saved {active_req_id} ({new_status})."
                        st.rerun()

                    if skip_rep_clicked:
                        st.session_state["flash_message"] = "Skipped to reports."
                        st.session_state["nav_target"] = "Reports"
                        st.rerun()

                    if back_doc_clicked:
                        st.session_state["nav_target"] = "Sources & Documents"
                        st.rerun()

        with tab_ctd:
            with st.container(border=True):
                st.markdown(
                    panel_header_html(
                        "CTD Module Summary (M1–M5)",
                        "Regional M1 · Global M2–M5",
                    ),
                    unsafe_allow_html=True,
                )
                st.caption("Rule-based assignment to Common Technical Document modules.")

                ctd_specs = [
                    ("Module 1", "Regional Administrative & Prescribing Information", "National / CDSCO Scope"),
                    ("Module 2", "Common Technical Document Summaries (QOS & Overviews)", "ICH CTD"),
                    ("Module 3", "Quality / CMC (Drug Substance & Drug Product)", "ICH CTD"),
                    ("Module 4", "Non-clinical Study Reports", "ICH CTD"),
                    ("Module 5", "Clinical Study Reports & Bioequivalence", "ICH CTD"),
                    ("Needs review", "Unassigned Module (Manual Review Required)", "Rule Fallback"),
                ]

                ctd_rows_html = []
                for mod_name, scope_desc, fw_label in ctd_specs:
                    mod_sub = df[df["CTD_Module"] == mod_name]
                    m_tot = len(mod_sub)
                    m_avail = int((mod_sub["Dossier_Status"] == "Available").sum()) if m_tot else 0
                    m_miss = int((mod_sub["Dossier_Status"] == "Missing").sum()) if m_tot else 0
                    m_rev = int((mod_sub["Dossier_Status"] == "Needs review").sum()) if m_tot else 0
                    if m_tot == 0:
                        m_status = "No items"
                    elif m_miss > 0:
                        m_status = "Gap identified"
                    elif m_rev > 0:
                        m_status = "Pending review"
                    else:
                        m_status = "Verified"

                    ctd_rows_html.append(
                        "<tr>"
                        f"<td><strong>{html.escape(mod_name)}</strong></td>"
                        f"<td>{html.escape(scope_desc)}<div class=\"sl-note\">{html.escape(fw_label)}</div></td>"
                        f'<td class="num">{m_tot}</td>'
                        f'<td class="num">{m_avail}</td>'
                        f'<td class="num">{m_miss}</td>'
                        f'<td class="num">{m_rev}</td>'
                        f"<td>{status_tag(m_status)}</td>"
                        "</tr>"
                    )

                ctd_table_html = (
                    '<div class="portal-table-wrap">'
                    '<table class="portal-table">'
                    '<thead><tr>'
                    '<th scope="col">CTD Module</th>'
                    '<th scope="col">Scope & Description</th>'
                    '<th scope="col" class="num">Total</th>'
                    '<th scope="col" class="num">Available</th>'
                    '<th scope="col" class="num">Missing</th>'
                    '<th scope="col" class="num">Needs review</th>'
                    '<th scope="col">Status</th>'
                    '</tr></thead>'
                    f'<tbody>{"".join(ctd_rows_html)}</tbody>'
                    '</table>'
                    '</div>'
                )
                st.markdown(ctd_table_html, unsafe_allow_html=True)

            col_gap1, col_gap2 = st.columns([1.1, 1.3], vertical_alignment="top")
            with col_gap1:
                with st.container(border=True):
                    st.markdown(panel_header_html("Discipline Breakdown", "By Category"), unsafe_allow_html=True)
                    cat_rows_html = []
                    for cat_name in VALID_CATEGORIES:
                        cat_sub = df[df["Category"] == cat_name]
                        c_tot = len(cat_sub)
                        c_avail = int((cat_sub["Dossier_Status"] == "Available").sum()) if c_tot else 0
                        c_miss = int((cat_sub["Dossier_Status"] == "Missing").sum()) if c_tot else 0
                        c_rev = int((cat_sub["Dossier_Status"] == "Needs review").sum()) if c_tot else 0
                        cat_rows_html.append(
                            "<tr>"
                            f"<td><strong>{html.escape(cat_name)}</strong></td>"
                            f'<td class="num">{c_tot}</td>'
                            f'<td class="num">{c_avail}</td>'
                            f'<td class="num">{c_miss}</td>'
                            f'<td class="num">{c_rev}</td>'
                            "</tr>"
                        )
                    cat_table_html = (
                        '<div class="portal-table-wrap">'
                        '<table class="portal-table">'
                        '<thead><tr>'
                        '<th scope="col">Discipline</th>'
                        '<th scope="col" class="num">Total</th>'
                        '<th scope="col" class="num">Available</th>'
                        '<th scope="col" class="num">Missing</th>'
                        '<th scope="col" class="num">Review</th>'
                        '</tr></thead>'
                        f'<tbody>{"".join(cat_rows_html)}</tbody>'
                        '</table>'
                        '</div>'
                    )
                    st.markdown(cat_table_html, unsafe_allow_html=True)

            with col_gap2:
                with st.container(border=True):
                    attn_df = df[df["Dossier_Status"].isin(["Missing", "Needs review"])]
                    st.markdown(
                        panel_header_html(
                            "Items Requiring Attention",
                            f"{len(attn_df)} open",
                        ),
                        unsafe_allow_html=True,
                    )
                    if attn_df.empty:
                        st.markdown(
                            '<div class="flash">All requirements are marked Available.</div>',
                            unsafe_allow_html=True,
                        )
                    else:
                        def_cards = []
                        for _, arow in attn_df.iterrows():
                            st_str = str(arow.get("Dossier_Status", "Needs review"))
                            card_cls = "def-card missing" if st_str == "Missing" else "def-card"
                            raw_txt = str(arow.get("Requirement_Text", "")).strip()
                            short_txt = f"{raw_txt[:145]}..." if len(raw_txt) > 145 else raw_txt
                            def_cards.append(
                                f'<div class="{card_cls}">'
                                '<div class="def-card-head">'
                                f'<span>[{html.escape(str(arow.get("Requirement_ID", "N/A")))}] · {html.escape(str(arow.get("CTD_Module", "Needs review")))} · {html.escape(str(arow.get("Priority", "Medium")))}</span>'
                                f'{status_tag(st_str)}'
                                '</div>'
                                f'<div class="def-card-body">{html.escape(short_txt)}</div>'
                                '</div>'
                            )
                        st.markdown("".join(def_cards), unsafe_allow_html=True)
                        st.caption("Select an item in Requirements & Inspector to inspect full wording or update status.")

        with st.expander("Status glossary", expanded=False):
            st.markdown(
                """
                - **Available:** Dossier evidence documented and confirmed.
                - **Missing:** Required dossier evidence not found.
                - **Needs review:** Pending manual verification against submission files.
                """
            )


# ==============================================================================
# SECTION 5: REPORTS
# ==============================================================================
elif active_section == "Reports":
    render_page_heading(
        "Reports",
        "Summary counts and downloadable review files.",
        step=4,
        breadcrumbs=["Home", "Workspace", "Reports"],
    )

    df = st.session_state["working_df"]

    if df.empty:
        with st.container(border=True):
            st.markdown(panel_header_html("No Requirements Loaded", "Step 2 Required"), unsafe_allow_html=True)
            st.write("Load sample data or upload a guideline document first.")
            col_re1, col_re2, _ = st.columns([2.2, 1.8, 2], vertical_alignment="center")
            with col_re1:
                if st.button("Go to documents", type="primary", use_container_width=True):
                    st.session_state["nav_target"] = "Sources & Documents"
                    st.rerun()
            with col_re2:
                if st.button("Go to submission", type="secondary", use_container_width=True):
                    st.session_state["nav_target"] = "Submission"
                    st.rerun()
    else:
        metrics = compute_gap_metrics(df)

        with st.container(border=True):
            st.markdown(panel_header_html("Submission Summary", "Export Files", navy=True), unsafe_allow_html=True)
            gen_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            prod_str = st.session_state["product_name"] or "Not specified"
            dosage_str = st.session_state["dosage_form"] or "Not specified"
            strength_str = st.session_state["strength"] or "Not specified"

            summary_rows = [
                ("Product", f"{prod_str} ({dosage_str}, {strength_str})"),
                ("Authority", st.session_state["regulatory_jurisdiction"]),
                ("Framework", st.session_state["reference_framework"]),
                ("Timestamp", gen_time_str),
                ("Source document", st.session_state["source_filename"]),
                (
                    "Requirements",
                    f"{metrics['total_candidates']} total — Available {metrics['available_count']}, "
                    f"Missing {metrics['missing_count']}, Needs review {metrics['needs_review_count']}",
                ),
            ]
            st.markdown(summary_list_html(summary_rows), unsafe_allow_html=True)

            st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

            col_d1, col_d2 = st.columns(2)
            with col_d1:
                st.markdown('<div class="section-subtitle small">PDF report</div>', unsafe_allow_html=True)
                st.write("A4 landscape review report with CTD summary, traceability register, and sign-off block.")
                pdf_bytes = generate_pdf_report(
                    df,
                    product_name=st.session_state["product_name"] or "Unspecified Product",
                    dosage_form=st.session_state["dosage_form"] or "Unspecified Dosage Form",
                    strength=st.session_state["strength"],
                    regulatory_scope=st.session_state["regulatory_jurisdiction"],
                    dossier_reference=st.session_state["dossier_reference"],
                    source_filename=st.session_state["source_filename"],
                    metrics=metrics,
                )
                st.download_button(
                    label="Download PDF",
                    data=pdf_bytes,
                    file_name="Dossier-Review-Report.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )

            with col_d2:
                st.markdown('<div class="section-subtitle small">Excel workbook</div>', unsafe_allow_html=True)
                st.write("Multi-sheet Excel review checklist with live formulas, dropdowns, and CTD rollups.")
                xlsx_bytes = generate_excel_report(
                    df,
                    product_name=st.session_state["product_name"] or "Unspecified Product",
                    dosage_form=st.session_state["dosage_form"] or "Unspecified Dosage Form",
                    strength=st.session_state["strength"],
                    regulatory_scope=st.session_state["regulatory_jurisdiction"],
                    dossier_reference=st.session_state["dossier_reference"],
                    source_filename=st.session_state["source_filename"],
                    metrics=metrics,
                )
                st.download_button(
                    label="Download Excel (.xlsx)",
                    data=xlsx_bytes,
                    file_name="Dossier-Review-Checklist.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="primary",
                    use_container_width=True,
                )
                csv_bytes = generate_csv_report(df)
                st.download_button(
                    label="Download plain CSV",
                    data=csv_bytes,
                    file_name="Dossier-Review-Table.csv",
                    mime="text/csv",
                    type="secondary",
                    use_container_width=True,
                )

            st.markdown('<hr class="rule"/>', unsafe_allow_html=True)

            col_rf1, col_rf2, _ = st.columns([1.8, 1.8, 3], vertical_alignment="center")
            with col_rf1:
                if st.button("Back to review", type="secondary", use_container_width=True):
                    st.session_state["nav_target"] = "Review"
                    st.rerun()
            with col_rf2:
                if st.button("New review", type="secondary", use_container_width=True):
                    reset_submission_state()

        with st.expander("Methodology", expanded=False):
            st.markdown(
                """
                1. **Document parsing:** Extracts page-indexed text from searchable PDF or TXT files via PyMuPDF.
                2. **Requirement detection:** Identifies regulatory cues (*shall*, *must*, *should*, *submit*, *demonstrate*).
                3. **Discipline & CTD mapping:** Assigns disciplines and CTD Modules 1–5 using keyword rules.
                4. **Word similarity check:** Computes TF-IDF cosine similarity for wording comparison.
                5. **Reviewer verification:** Disciplines, CTD modules, statuses, and notes remain editable before export.
                """
            )


st.markdown(
    '<div class="gov-footer">'
    '<span>Dossier Review · Pharmaceutical Submission Review · Local academic prototype</span>'
    '<span class="footer-credit">Powered by AS WORKSTATION</span>'
    '</div>',
    unsafe_allow_html=True,
)
