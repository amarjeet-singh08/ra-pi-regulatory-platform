"""Enterprise Report Preview, Excel (.xlsx), and PDF Generation Service for RA pi.

Generates dynamic reports strictly from current database records across all 9 report types:
1. Dossier Evidence Assessment Report
2. Requirement Extraction Report
3. Regulatory Change Impact Report
4. Cross-Document Consistency Report
5. Product Registration Report
6. Deficiency Response Report
7. Document Inventory Report
8. Review Activity Report
9. Audit History Report

Also exports CTD / eCTD Dossier Index Packages.
"""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from backend.config import ROOT_DIR
from backend.db.database import rows_to_dicts, sign_file_access

REPORT_DEFINITIONS: List[Dict[str, str]] = [
    {"id": "dossier-evidence", "title": "Dossier Evidence Assessment Report", "description": "Requirements mapped to retrieved evidence excerpts, CTD sections, uncertainties, and reviewer states."},
    {"id": "requirement-extraction", "title": "Requirement Extraction Report", "description": "Extracted mandatory, conditional, and market obligations with discipline classification and review decisions."},
    {"id": "change-impact", "title": "Regulatory Change Impact Report", "description": "Proposed CMC/packaging/site changes and regulatory publication diffs paired with affected registrations and RA/QA review status."},
    {"id": "consistency", "title": "Cross-Document Consistency Report", "description": "Side-by-side cross-document discrepancy findings across batch size, shelf life, storage, and specifications."},
    {"id": "product-registration", "title": "Product Registration Report", "description": "Product portfolio, dosage forms, manufacturing sites, regulatory markets, dossier refs, and renewal dates."},
    {"id": "deficiency-response", "title": "Deficiency Response Report", "description": "Authority questions linked to CTD sections, existing evidence, missing documents, drafts, and due dates."},
    {"id": "document-inventory", "title": "Document Inventory Report", "description": "Controlled technical and regulatory document repository with format, version, SHA-256 prefix, and OCR/scan warnings."},
    {"id": "review-activity", "title": "Review Activity Report", "description": "Pending tasks, assigned reviewers, role responsibilities, review decisions, and due dates."},
    {"id": "audit-history", "title": "Audit History Report", "description": "Immutable chronological trace of user reviews, AI assessments, approvals, and configuration events."},
]


def _esc(val: Any) -> str:
    return _xml_escape(str(val if val is not None else "—"))


def fetch_report_dataset(
    conn: sqlite3.Connection,
    organization_id: str,
    report_type: str,
    product_id: Optional[str] = None,
    base_url: str = "http://localhost:8000",
) -> Dict[str, Any]:
    """Build title, headers, rows, clickable document links, and metadata strictly from SQLite records."""
    org_row = conn.execute("SELECT name FROM organizations WHERE id = ?", (organization_id,)).fetchone()
    org_name = org_row["name"] if org_row else organization_id
    filter_clause = " AND product_id = ?" if product_id else ""
    params_p: Tuple[Any, ...] = (organization_id, product_id) if product_id else (organization_id,)
    links: Dict[str, Dict[str, str]] = {}

    def _doc_url(doc_id: Optional[str]) -> str:
        if not doc_id:
            return ""
        sig = sign_file_access(organization_id, doc_id)
        return f"{base_url.rstrip('/')}/api/documents/{doc_id}/file?org_id={organization_id}&download=1&sig={sig}"

    if report_type == "dossier-evidence":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT e.id, e.requirement_id, e.matched_document_id, r.suggested_ctd_module, r.discipline, r.requirement_text,
                       e.matched_doc_title, e.matched_doc_version, e.page_ref, e.section_ref,
                       e.assessment_status, e.uncertainty_note, e.reviewer_name
                FROM evidence_matches e
                JOIN requirements r ON r.id = e.requirement_id
                WHERE e.organization_id = ? {"AND e.product_id = ?" if product_id else ""}
                ORDER BY e.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Match ID", "Req ID", "CTD Module", "Discipline", "Matched Document", "Page & Section", "Assessment Status", "Reviewer", "Document File"]
        table_rows = []
        for idx, r in enumerate(rows):
            has_doc = bool(r.get("matched_document_id"))
            dl_lbl = f"Download ({r['matched_doc_version']})" if has_doc else "—"
            if has_doc:
                links[f"{idx},8"] = {"label": dl_lbl, "url": _doc_url(r["matched_document_id"])}
                links[f"{idx},4"] = {"label": f"{r['matched_doc_title']} ({r['matched_doc_version']})", "url": _doc_url(r["matched_document_id"])}
            table_rows.append([
                r["id"], r["requirement_id"], r["suggested_ctd_module"], r["discipline"],
                f"{r['matched_doc_title']} ({r['matched_doc_version']})", f"{r['page_ref']} · {r['section_ref']}",
                r["assessment_status"], r["reviewer_name"] or "Pending", dl_lbl,
            ])
        title = "Dossier Evidence Assessment Report"

    elif report_type == "requirement-extraction":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT id, document_id, authority_name, jurisdiction, original_section, page_ref,
                       requirement_category, discipline, suggested_ctd_module, requirement_text, review_status, reviewed_by
                FROM requirements
                WHERE organization_id = ? {filter_clause}
                ORDER BY id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Req ID", "Authority", "Category", "Discipline", "CTD Module", "Section & Page", "Requirement Text", "Review Status"]
        table_rows = []
        for idx, r in enumerate(rows):
            if r.get("document_id"):
                links[f"{idx},5"] = {"label": f"{r['original_section']} ({r['page_ref']})", "url": _doc_url(r["document_id"])}
            table_rows.append([
                r["id"], r["authority_name"], r["requirement_category"], r["discipline"],
                r["suggested_ctd_module"], f"{r['original_section']} ({r['page_ref']})", r["requirement_text"], r["review_status"],
            ])
        title = "Requirement Extraction Report"

    elif report_type == "change-impact":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT c.id, p.product_name, c.change_category, c.title, c.proposed_date,
                       c.owner_name, c.status, COALESCE(a.suggested_variation_type, 'Pending AI Assessment') AS variation_type
                FROM change_events c
                JOIN products p ON p.id = c.product_id
                LEFT JOIN regulatory_assessments a ON a.change_event_id = c.id
                WHERE c.organization_id = ? {"AND c.product_id = ?" if product_id else ""}
                ORDER BY c.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Change ID", "Product", "Category", "Change Title", "Target Date", "Candidate Variation Type", "Owner", "Status"]
        table_rows = [
            [r["id"], r["product_name"], r["change_category"], r["title"], r["proposed_date"], r["variation_type"], r["owner_name"], r["status"]]
            for r in rows
        ]
        title = "Regulatory Change Impact Report"

    elif report_type == "consistency":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT f.id, p.product_name, f.attribute_category, f.doc_a_id, f.doc_a_title, f.doc_a_value,
                       f.doc_b_id, f.doc_b_title, f.doc_b_value, f.severity, f.investigation_status
                FROM consistency_findings f
                JOIN products p ON p.id = f.product_id
                WHERE f.organization_id = ? {"AND f.product_id = ?" if product_id else ""}
                ORDER BY f.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Finding ID", "Product", "Attribute", "Document A Value", "Document B Value", "Severity", "Investigation Status"]
        table_rows = []
        for idx, r in enumerate(rows):
            if r.get("doc_a_id"):
                links[f"{idx},3"] = {"label": f"{r['doc_a_title']}: {r['doc_a_value']}", "url": _doc_url(r["doc_a_id"])}
            if r.get("doc_b_id"):
                links[f"{idx},4"] = {"label": f"{r['doc_b_title']}: {r['doc_b_value']}", "url": _doc_url(r["doc_b_id"])}
            table_rows.append([
                r["id"], r["product_name"], r["attribute_category"],
                f"{r['doc_a_title']}: {r['doc_a_value']}", f"{r['doc_b_title']}: {r['doc_b_value']}",
                r["severity"], r["investigation_status"],
            ])
        title = "Cross-Document Consistency Report"

    elif report_type == "product-registration":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT r.id, p.product_name, p.dosage_form, p.strength, r.authority_name,
                       r.application_type, r.dossier_ref, r.status, r.next_renewal_date
                FROM product_registrations r
                JOIN products p ON p.id = r.product_id
                WHERE r.organization_id = ? {"AND r.product_id = ?" if product_id else ""}
                ORDER BY r.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Reg ID", "Product", "Dosage Form & Strength", "Authority", "Application Type", "Dossier Ref", "Status", "Renewal Date"]
        table_rows = [
            [r["id"], r["product_name"], f"{r['dosage_form']} ({r['strength']})", r["authority_name"], r["application_type"], r["dossier_ref"], r["status"], r["next_renewal_date"] or "—"]
            for r in rows
        ]
        title = "Product Registration Report"

    elif report_type == "deficiency-response":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT d.id, p.product_name, d.authority_name, d.letter_reference, d.question_number,
                       d.ctd_section_ref, d.question_text, d.owner_name, d.due_date, d.status
                FROM deficiency_queries d
                JOIN products p ON p.id = d.product_id
                WHERE d.organization_id = ? {"AND d.product_id = ?" if product_id else ""}
                ORDER BY d.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Query ID", "Product", "Authority & Letter Ref", "CTD Section", "Authority Question", "Owner", "Due Date", "Status"]
        table_rows = [
            [r["id"], r["product_name"], f"{r['authority_name']} · {r['letter_reference']} ({r['question_number']})", r["ctd_section_ref"], r["question_text"], r["owner_name"], r["due_date"], r["status"]]
            for r in rows
        ]
        title = "Deficiency Response Report"

    elif report_type == "document-inventory":
        rows = rows_to_dicts(
            conn.execute(
                f"""
                SELECT d.id, d.title, d.filename, d.file_format, d.ctd_module, d.current_version,
                       d.regulatory_market, d.status, d.owner_name, d.upload_date
                FROM documents d
                WHERE d.organization_id = ? {filter_clause}
                ORDER BY d.id
                """,
                params_p,
            ).fetchall()
        )
        headers = ["Doc ID", "Document Title", "Filename", "Format", "CTD Module", "Version", "Status", "Download File"]
        table_rows = []
        for idx, r in enumerate(rows):
            dl_url = _doc_url(r["id"])
            dl_lbl = f"Download {r['filename']}"
            links[f"{idx},7"] = {"label": dl_lbl, "url": dl_url}
            links[f"{idx},2"] = {"label": r["filename"], "url": dl_url}
            table_rows.append([
                r["id"], r["title"], r["filename"], r["file_format"], r["ctd_module"], r["current_version"], r["status"], dl_lbl,
            ])
        title = "Document Inventory Report"

    elif report_type == "review-activity":
        rows = rows_to_dicts(
            conn.execute(
                """
                SELECT id, task_type, title, entity_type, entity_id, assigned_role, priority, due_date, status
                FROM tasks WHERE organization_id = ?
                ORDER BY due_date ASC
                """,
                (organization_id,),
            ).fetchall()
        )
        headers = ["Task ID", "Workflow Type", "Task Title", "Linked Record", "Assigned Role", "Priority", "Due Date", "Status"]
        table_rows = [
            [r["id"], r["task_type"], r["title"], f"{r['entity_type']} ({r['entity_id']})", r["assigned_role"], r["priority"], r["due_date"], r["status"]]
            for r in rows
        ]
        title = "Review Activity Report"

    else:  # audit-history
        rows = rows_to_dicts(
            conn.execute(
                """
                SELECT id, created_at, actor_name, actor_role, action_type, entity_type, entity_id, summary
                FROM audit_events WHERE organization_id = ?
                ORDER BY created_at DESC LIMIT 200
                """,
                (organization_id,),
            ).fetchall()
        )
        headers = ["Event ID", "Timestamp (UTC)", "Actor", "Role", "Action Type", "Entity", "Summary"]
        table_rows = [
            [r["id"], r["created_at"], r["actor_name"], r["actor_role"], r["action_type"], f"{r['entity_type']} ({r['entity_id']})", r["summary"]]
            for r in rows
        ]
        title = "Audit History Report"

    return {
        "report_type": report_type,
        "title": title,
        "organization_name": org_name,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "row_count": len(table_rows),
        "headers": headers,
        "rows": table_rows,
        "links": links,
    }


def _classify_status_style(val: Any) -> Optional[Tuple[str, str]]:
    """Return subtle (bg_hex, fg_hex) semantic styling for status and severity strings."""
    s = str(val or "").strip().lower()
    if not s:
        return None
    if any(k in s for k in ("verified", "accepted", "available", "approved", "resolved", "completed", "registered", "closed")):
        return ("#ECFDF3", "#065F46")
    if any(k in s for k in ("confirmed gap", "ocr required", "rejected", "missing", "open finding")) or s == "high":
        return ("#FEF2F2", "#991B1B")
    if any(k in s for k in ("pending", "under investigation", "awaiting", "needs", "draft", "open", "in progress", "uncertain", "variation")) or s == "medium":
        return ("#FFFBEB", "#92400E")
    return None


def _compute_summary_counts(rows: List[List[Any]]) -> Tuple[int, int, int]:
    total = len(rows)
    positive = 0
    attention = 0
    for r in rows:
        row_style = None
        for cell in r[-3:]:
            st = _classify_status_style(cell)
            if st:
                row_style = st
                if st[0] == "#FEF2F2":
                    break
        if row_style:
            if row_style[0] == "#ECFDF3":
                positive += 1
            elif row_style[0] in ("#FEF2F2", "#FFFBEB"):
                attention += 1
    return total, positive, attention


def _compute_col_weights(headers: List[str], rows: List[List[Any]]) -> List[float]:
    weights: List[float] = []
    for idx, h in enumerate(headers):
        hl = str(h).lower()
        sample_lens = [len(str(h))] + [len(str(r[idx])) for r in rows[:40] if idx < len(r)]
        avg_len = sum(sample_lens) / max(len(sample_lens), 1)
        if any(k in hl for k in ("id", "ver", "code", "format", "date", "due")) and avg_len < 18:
            w = max(13.5, min(18.0, float(max(len(str(h)), *(len(str(r[idx])) for r in rows[:20] if idx < len(r))) if rows else 13.5) + 2.0))
        elif any(k in hl for k in ("status", "severity", "ctd", "module", "discipline", "priority", "scope")):
            w = max(14.0, min(22.0, avg_len * 0.9))
        elif any(k in hl for k in ("text", "question", "summary", "value", "title", "doc", "comment", "entity")):
            w = max(24.0, min(46.0, avg_len * 0.72 + 10.0))
        else:
            w = max(15.0, min(30.0, avg_len * 0.8 + 4.0))
        weights.append(w)
    return weights


def _write_styled_excel_sheet(
    ws: Any,
    title: str,
    subtitle: str,
    headers: List[str],
    rows: List[List[Any]],
    links: Optional[Dict[str, Dict[str, str]]] = None,
) -> None:
    """Apply clean corporate formatting, semantic badges, auto-width, and dynamic row heights."""
    ws.views.sheetView[0].showGridLines = True

    navy_fill = PatternFill("solid", fgColor="1B365D")
    sub_fill = PatternFill("solid", fgColor="F1F5F9")
    kpi_fill = PatternFill("solid", fgColor="EBF4FC")
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    white_fill = PatternFill("solid", fgColor="FFFFFF")
    hairline = Side(style="thin", color="E2E8F0")
    hdr_bottom = Side(style="medium", color="0A6ED1")
    data_border = Border(left=hairline, right=hairline, top=hairline, bottom=hairline)
    hdr_border = Border(left=hairline, right=hairline, top=hairline, bottom=hdr_bottom)

    hdr_list = headers or ["Information"]
    ncols = len(hdr_list)
    last_col = get_column_letter(ncols)

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
    c1 = ws.cell(1, 1, f"RA π  |  {title}")
    c1.font = Font(name="Calibri", size=13, bold=True, color="FFFFFF")
    c1.fill = navy_fill
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 30
    for ci in range(2, ncols + 1):
        ws.cell(1, ci).fill = navy_fill

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=ncols)
    c2 = ws.cell(2, 1, subtitle)
    c2.font = Font(name="Calibri", size=9.5, color="334155")
    c2.fill = sub_fill
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 20

    total, positive, attention = _compute_summary_counts(rows)
    ws.merge_cells(start_row=3, start_column=1, end_row=3, end_column=ncols)
    c3 = ws.cell(3, 1, f"Summary:   Total Records: {total}    |    Verified / Completed: {positive}    |    Requires Review / Open: {attention}")
    c3.font = Font(name="Calibri", size=9.5, bold=True, color="1B365D")
    c3.fill = kpi_fill
    c3.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[3].height = 21

    ws.row_dimensions[4].height = 7

    weights = _compute_col_weights(hdr_list, rows)
    col_widths = [max(11.0, min(48.0, w)) for w in weights]
    for c_idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(c_idx)].width = round(width, 1)

    hdr_row = 5
    ws.row_dimensions[hdr_row].height = 26
    for idx, h in enumerate(hdr_list, start=1):
        c = ws.cell(hdr_row, idx, h)
        c.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        c.fill = navy_fill
        c.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True, indent=1)
        c.border = hdr_border

    for r_offset, row_vals in enumerate(rows, start=1):
        r_idx = hdr_row + r_offset
        max_lines = 1
        base_fill = zebra_fill if r_offset % 2 == 0 else white_fill
        for c_idx, val in enumerate(row_vals, start=1):
            text = str(val if val is not None else "—")
            col_w = max(col_widths[c_idx - 1] - 2.0, 8.0) if c_idx - 1 < len(col_widths) else 18.0
            est_lines = sum(max(1, (len(ln) + int(col_w) - 1) // int(col_w)) for ln in (text.splitlines() or [text]))
            max_lines = max(max_lines, est_lines)

            cell = ws.cell(r_idx, c_idx, text)
            cell.alignment = Alignment(horizontal="left", vertical="top", wrap_text=True, indent=1)
            cell.border = data_border

            hl = hdr_list[c_idx - 1].lower() if c_idx - 1 < len(hdr_list) else ""
            link_meta = (links or {}).get(f"{r_offset - 1},{c_idx - 1}")
            sem = _classify_status_style(text) if any(k in hl for k in ("status", "severity")) else None
            if link_meta and link_meta.get("url"):
                cell.fill = base_fill
                cell.hyperlink = link_meta["url"]
                cell.font = Font(name="Calibri", size=9.5, bold=True, underline="single", color="0A6ED1")
            elif sem:
                cell.fill = PatternFill("solid", fgColor=sem[0].lstrip("#"))
                cell.font = Font(name="Calibri", size=9.5, bold=True, color=sem[1].lstrip("#"))
            else:
                cell.fill = base_fill
                cell.font = Font(name="Calibri", size=9.5, color="1E293B", bold=(c_idx == 1))

        ws.row_dimensions[r_idx].height = min(190, max(22, max_lines * 14 + 6))

    foot_row = hdr_row + len(rows) + 2
    ws.merge_cells(start_row=foot_row, start_column=1, end_row=foot_row, end_column=ncols)
    cf = ws.cell(foot_row, 1, "RA π — Regulatory & Pharma Intelligence  |  Powered by AS WORKSTATION")
    cf.font = Font(name="Calibri", size=8.5, italic=True, color="64748B")
    cf.alignment = Alignment(horizontal="right", vertical="center")

    if rows:
        ws.auto_filter.ref = f"A{hdr_row}:{last_col}{hdr_row + len(rows)}"
    ws.freeze_panes = f"A{hdr_row + 1}"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0


def export_report_excel(dataset: Dict[str, Any]) -> bytes:
    """Export any structured report dataset as a formatted corporate .xlsx workbook."""
    wb = openpyxl.Workbook()
    ws = wb.active
    clean_sheet = "".join(ch for ch in dataset["title"] if ch not in r"[]:*?/\\")[:28].strip() or "RA Pi Report"
    ws.title = clean_sheet
    subtitle = f"Organization: {dataset['organization_name']}   |   Generated: {dataset['generated_at']}   |   Records: {dataset['row_count']}"
    _write_styled_excel_sheet(ws, dataset["title"], subtitle, dataset["headers"], dataset["rows"], links=dataset.get("links"))
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


def export_ctd_index_excel(dossier: Dict[str, Any], sections: List[Dict[str, Any]], doc_map: Dict[str, List[Dict[str, str]]]) -> bytes:
    """Export a formatted CTD / eCTD Dossier Index workbook with clickable file links."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "CTD Dossier Index"
    headers = ["Module", "Section Code", "Section Title", "Scope", "Completeness Status", "Linked Documents", "Reviewer Notes"]
    rows = []
    links: Dict[str, Dict[str, str]] = {}
    for idx, s in enumerate(sections):
        linked = doc_map.get(s["id"], [])
        if linked:
            first_doc = linked[0]
            doc_text = "; ".join(item["label"] for item in linked)
            links[f"{idx},5"] = {"label": doc_text, "url": first_doc["url"]}
        else:
            doc_text = "None linked"
        rows.append([
            f"Module {s['module_number']}",
            s["section_code"],
            s["section_title"],
            "Regional Module 1" if s["is_regional_m1"] else "ICH Common (M2–M5)",
            s["completeness_status"],
            doc_text,
            s["reviewer_comment"] or "—",
        ])
    subtitle = f"Product: {dossier['product_name']}   |   Jurisdiction: {dossier['jurisdiction_name']}   |   Sequence: {dossier['ectd_sequence']}"
    _write_styled_excel_sheet(ws, f"CTD Structure Index — {dossier['dossier_code']}", subtitle, headers, rows, links=links)
    out = BytesIO()
    wb.save(out)
    return out.getvalue()


class _RaPiPdfCanvas(canvas.Canvas):
    def __init__(self, *args, report_title: str = "", org_name: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_states = []
        self._report_title = report_title
        self._org_name = org_name

    def showPage(self):
        self._saved_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_states)
        for state in self._saved_states:
            self.__dict__.update(state)
            self._draw_chrome(total)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        w, h = landscape(A4)
        self.saveState()
        # Top subtle accent bar
        self.setStrokeColor(colors.HexColor("#1B365D"))
        self.setLineWidth(1.4)
        self.line(14 * mm, h - 10 * mm, w - 14 * mm, h - 10 * mm)
        if self._pageNumber > 1:
            self.setFont("Helvetica-Bold", 7.5)
            self.setFillColor(colors.HexColor("#1B365D"))
            self.drawString(14 * mm, h - 8.2 * mm, f"RA π  |  {self._report_title}")
            self.setFont("Helvetica", 7.5)
            self.setFillColor(colors.HexColor("#64748B"))
            self.drawRightString(w - 14 * mm, h - 8.2 * mm, self._org_name)

        # Bottom rule and attribution
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.6)
        self.line(14 * mm, 12 * mm, w - 14 * mm, 12 * mm)
        self.setFont("Helvetica", 8)
        self.setFillColor(colors.HexColor("#475569"))
        self.drawString(14 * mm, 7.8 * mm, f"RA π — Regulatory & Pharma Intelligence  ·  {self._org_name}")
        asws_logo = ROOT_DIR / "assets" / "asws-logo.png"
        right_text = f"Powered by AS WORKSTATION   |   Page {self._pageNumber} of {total_pages}"
        self.drawRightString(w - 14 * mm, 7.8 * mm, right_text)
        if asws_logo.exists():
            txt_w = self.stringWidth(right_text, "Helvetica", 8)
            self.drawImage(str(asws_logo), w - 14 * mm - txt_w - 20 * mm, 6.2 * mm, width=17 * mm, height=3.8 * mm, mask="auto", preserveAspectRatio=True)
        self.restoreState()


def export_report_pdf(dataset: Dict[str, Any]) -> bytes:
    """Export any structured report dataset to an A4 landscape PDF with proportional layout and executive summary."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=17 * mm,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#1B365D")
    accent = colors.HexColor("#0A6ED1")
    muted = colors.HexColor("#475569")

    h_style = ParagraphStyle("hdr", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=14, textColor=navy, leading=17)
    sub_style = ParagraphStyle("sub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.2, textColor=muted, leading=11)
    meta_style = ParagraphStyle("meta", parent=styles["Normal"], fontName="Helvetica", fontSize=8, textColor=colors.HexColor("#1E293B"), leading=11, alignment=2)
    th_style = ParagraphStyle("th", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.white, leading=10.5)
    td_style = ParagraphStyle("td", parent=styles["Normal"], fontName="Helvetica", fontSize=7.8, textColor=colors.HexColor("#1E293B"), leading=10.5)

    story: List[Any] = []
    emblem_path = ROOT_DIR / "assets" / "ra-pi-emblem.png"
    usable_w = landscape(A4)[0] - 28 * mm

    left_block = [
        Paragraph(_esc(dataset["title"]), h_style),
        Paragraph("RA π  ·  REGULATORY &amp; PHARMA INTELLIGENCE", sub_style),
    ]
    right_block = [
        Paragraph(f"<b>Organization:</b> {_esc(dataset['organization_name'])}", meta_style),
        Paragraph(f"<b>Generated:</b> {_esc(dataset['generated_at'])}   |   <b>Records:</b> {dataset['row_count']}", meta_style),
    ]

    if emblem_path.exists():
        img = RLImage(str(emblem_path), width=12 * mm, height=12 * mm)
        hdr_tbl = Table([[img, left_block, right_block]], colWidths=[15 * mm, usable_w - 105 * mm, 90 * mm])
    else:
        hdr_tbl = Table([[left_block, right_block]], colWidths=[usable_w - 90 * mm, 90 * mm])
    hdr_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 3 * mm))

    headers = dataset["headers"] or ["Information"]
    rows = dataset["rows"] or [["No records matching filter in current organization."]]
    total, positive, attention = _compute_summary_counts(dataset["rows"])

    kpi_tbl = Table(
        [[
            Paragraph(f"<font color='#475569' size='7.5'>TOTAL RECORDS</font><br/><b><font size='11' color='#1B365D'>{total}</font></b>", td_style),
            Paragraph(f"<font color='#065F46' size='7.5'>VERIFIED / COMPLETED</font><br/><b><font size='11' color='#065F46'>{positive}</font></b>", td_style),
            Paragraph(f"<font color='#92400E' size='7.5'>OPEN / REQUIRES REVIEW</font><br/><b><font size='11' color='#92400E'>{attention}</font></b>", td_style),
        ]],
        colWidths=[usable_w / 3.0] * 3,
    )
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#F8FAFC")),
        ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#ECFDF3")),
        ("BACKGROUND", (2, 0), (2, 0), colors.HexColor("#FFFBEB")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 4 * mm))

    weights = _compute_col_weights(headers, dataset["rows"])
    total_w = sum(weights) or 1.0
    col_widths = [max((24 * mm if i == 0 else 20 * mm), usable_w * (w / total_w)) for i, w in enumerate(weights)]
    scale = usable_w / sum(col_widths)
    col_widths = [cw * scale for cw in col_widths]

    links_map: Dict[str, Dict[str, str]] = dataset.get("links") or {}
    tbl_data = [[Paragraph(_esc(h), th_style) for h in headers]]
    extra_styles: List[Any] = []
    for r_idx, r in enumerate(rows[:150], start=1):
        row_cells = []
        for c_idx, c_val in enumerate(r):
            txt_s = _esc(c_val)[:600]
            hl = headers[c_idx].lower() if c_idx < len(headers) else ""
            link_meta = links_map.get(f"{r_idx - 1},{c_idx}")
            sem = _classify_status_style(c_val) if any(k in hl for k in ("status", "severity")) else None
            if link_meta and link_meta.get("url"):
                cell_p = Paragraph(f"<link href='{_esc(link_meta['url'])}' color='#0A6ED1'><u><b>{txt_s}</b></u></link>", td_style)
            elif sem:
                extra_styles.append(("BACKGROUND", (c_idx, r_idx), (c_idx, r_idx), colors.HexColor(sem[0])))
                cell_p = Paragraph(f"<b><font color='{sem[1]}'>{txt_s}</font></b>", td_style)
            else:
                cell_p = Paragraph(f"<b>{txt_s}</b>" if c_idx == 0 else txt_s, td_style)
            row_cells.append(cell_p)
        tbl_data.append(row_cells)

    tbl = Table(tbl_data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("LINEBELOW", (0, 0), (-1, 0), 1.5, accent),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        *extra_styles,
    ]))
    story.append(tbl)

    doc.build(
        story,
        canvasmaker=lambda *a, **kw: _RaPiPdfCanvas(*a, report_title=dataset["title"], org_name=dataset["organization_name"], **kw),
    )
    return buf.getvalue()
