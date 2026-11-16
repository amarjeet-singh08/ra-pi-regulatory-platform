"""Unit tests for gap analysis logic, dynamic metrics, and report generation."""

from io import BytesIO
from pathlib import Path
import openpyxl
import pandas as pd
import pymupdf
import pytest
from src.data_loader import (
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
from src.report_generator import (
    ACADEMIC_DISCLAIMER_TEXT,
    generate_csv_report,
    generate_excel_report,
    generate_pdf_report,
)


def test_load_demo_requirements_and_checklist():
    """Verify loading and schema integrity of preloaded demonstration CSV files."""
    req_df, req_err = load_regulatory_requirements()
    assert req_err is None
    assert len(req_df) >= 4
    assert "Requirement_ID" in req_df.columns
    assert "Is_Illustrative" in req_df.columns
    assert bool(req_df["Is_Illustrative"].iloc[0]) is True

    chk_df, chk_err = load_dossier_checklist()
    assert chk_err is None
    assert len(chk_df) >= 4
    assert "Dossier_Status" in chk_df.columns


def test_merge_and_conservative_status():
    """Verify that merging preserves status and that unlinked requirements default to 'Needs review'."""
    req_df, _ = load_regulatory_requirements()
    chk_df, _ = load_dossier_checklist()
    merged = merge_requirements_with_checklist(req_df, chk_df)
    
    assert not merged.empty
    assert "Dossier_Status" in merged.columns
    
    # Test an artificial unlinked requirement
    custom_req = pd.DataFrame([{
        "Requirement_ID": "REQ-UNLINKED-999",
        "Requirement_Text": "Some orphan requirement.",
        "Category": "Quality/CMC",
        "CTD_Module": "Module 3",
        "Source_File": "test.pdf",
        "Page": "1",
        "Section": "Not detected",
        "Authority": "Scope",
        "Document": "test",
        "Document_Version_or_Date": "2026",
        "Source_URL": "Not provided",
        "Source_Type": "Uploaded",
        "Is_Illustrative": False,
        "Extraction_Method": "Cue"
    }])
    unlinked_merged = merge_requirements_with_checklist(custom_req, chk_df)
    assert unlinked_merged.iloc[0]["Dossier_Status"] == "Needs review"


def test_dynamic_metrics_computation():
    """Verify that dashboard counts are dynamically computed from data, not hardcoded."""
    sample_df = pd.DataFrame([
        {"Requirement_ID": "1", "Category": "Quality/CMC", "CTD_Module": "Module 3", "Dossier_Status": "Available", "Priority": "High"},
        {"Requirement_ID": "2", "Category": "Clinical", "CTD_Module": "Module 5", "Dossier_Status": "Needs review", "Priority": "High"},
        {"Requirement_ID": "3", "Category": "GMP", "CTD_Module": "Module 3", "Dossier_Status": "Missing", "Priority": "Low"},
    ])
    metrics = compute_gap_metrics(sample_df)
    
    assert metrics["total_candidates"] == 3
    assert metrics["available_count"] == 1
    assert metrics["needs_review_count"] == 1
    assert metrics["missing_count"] == 1
    assert metrics["potential_gaps_count"] == 2
    assert metrics["category_counts"]["Quality/CMC"] == 1
    assert metrics["category_counts"]["Clinical"] == 1
    assert metrics["module_counts"]["Module 3"] == 2


def test_text_similarity_computation():
    """Verify TF-IDF cosine similarity computation."""
    req = "Finished product specification must define release limits for assay and dissolution."
    evi = "Finished tablet specification sheet provides release limits for HPLC assay and dissolution testing."
    score, reason = compute_evidence_similarity(req, evi)
    
    assert score > 0.3
    assert "similarity" in reason.lower()


def test_gold_standard_template_handling():
    """Verify that unverified gold standard template returns clear uncalculated message without fabricating numbers."""
    gold_df, err = load_gold_standard_template()
    assert err is None
    
    dummy_work_df = pd.DataFrame([
        {"Requirement_Text": "Random statement", "Category": "Quality/CMC"}
    ])
    res = evaluate_against_gold_standard(dummy_work_df, gold_df)
    assert res["calculated"] is False
    assert "Validation metrics not calculated" in res["message"]


def test_report_generation():
    """Verify CSV, Excel (.xlsx), and PDF reports use clean headers with zero underscores."""
    req_df, _ = load_regulatory_requirements()
    chk_df, _ = load_dossier_checklist()
    merged = merge_requirements_with_checklist(req_df, chk_df)
    metrics = compute_gap_metrics(merged)

    # CSV report (clean curated headers, zero underscores, no internal flags)
    csv_bytes = generate_csv_report(merged)
    assert len(csv_bytes) > 0
    assert b"REQ-DEMO-001" in csv_bytes
    header_line = csv_bytes.decode("utf-8-sig").splitlines()[0]
    assert "_" not in header_line
    assert "Is_Illustrative" not in header_line
    assert "Extraction_Method" not in header_line

    # Excel (.xlsx) report
    xlsx_bytes = generate_excel_report(
        merged,
        product_name="Paracetamol",
        dosage_form="Immediate-release oral tablet",
        strength="500 mg",
        regulatory_scope="India — CDSCO",
        dossier_reference="SAMPLE-PAR-2026-01",
        source_filename="regulatory_requirements.csv (Sample)",
        metrics=metrics,
    )
    assert len(xlsx_bytes) > 0
    wb = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=False)
    assert wb.sheetnames == ["Dossier Review", "CTD Summary"]
    ws = wb["Dossier Review"]
    xl_headers = [ws.cell(row=7, column=c).value for c in range(1, 11)]
    assert xl_headers[0] == "Req ID"
    assert all("_" not in str(h) for h in xl_headers)
    assert str(ws["B5"].value).startswith("=COUNTA(")
    assert str(ws["D5"].value).startswith("=COUNTIF(")
    ws2 = wb["CTD Summary"]
    assert str(ws2["C4"].value).startswith("=COUNTIF(")
    wb.close()

    # PDF report
    pdf_bytes = generate_pdf_report(
        merged,
        product_name="Paracetamol",
        dosage_form="Immediate-release oral tablet",
        strength="500 mg",
        regulatory_scope="India — CDSCO",
        dossier_reference="SAMPLE-PAR-2026-01",
        source_filename="regulatory_requirements.csv (Sample)",
        metrics=metrics,
    )
    assert len(pdf_bytes) > 0
    assert pdf_bytes.startswith(b"%PDF")
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf_doc:
        full_text = "\n".join(page.get_text("text") for page in pdf_doc)
    assert "_" not in full_text
    assert "Dossier Gap Review Report" in full_text
    assert "Powered by AS WORKSTATION" in full_text
    assert "Page 1 of" in full_text
