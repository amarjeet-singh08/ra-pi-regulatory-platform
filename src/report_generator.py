"""Report generation module for Dossier Review.
Produces clean, human-readable Excel workbooks (.xlsx), CSV tables, and
typeset landscape PDF dossier review reports with zero raw database underscores.
"""

from datetime import datetime
from io import BytesIO
import math
from pathlib import Path
from typing import Any, Dict, List, Optional
from xml.sax.saxutils import escape as xml_escape

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
import pandas as pd

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ACADEMIC_DISCLAIMER_TEXT = (
    "Academic prototype only. Results are preliminary and must be checked by a qualified "
    "regulatory affairs professional. This application does not issue official regulatory or compliance decisions."
)

EXPORT_COLUMNS = [
    "Req ID",
    "CTD Module",
    "Discipline",
    "Section",
    "Page",
    "Regulatory Requirement",
    "Submitted Evidence",
    "Status",
    "Priority",
    "Reviewer Notes",
]

_CTD_ROWS = [
    ("Module 1", "Regional Administrative & Prescribing Info"),
    ("Module 2", "CTD Summaries & Overviews (QOS)"),
    ("Module 3", "Quality / CMC (Drug Substance & Drug Product)"),
    ("Module 4", "Non-clinical Study Reports"),
    ("Module 5", "Clinical Study Reports & Bioequivalence"),
    ("Needs review", "Unassigned Module (Manual Verification)"),
]

_DISCIPLINE_ROWS = [
    ("Quality/CMC", "Specifications, stability, analytical & process"),
    ("Clinical", "Pharmacokinetics, bioequivalence & efficacy"),
    ("Non-clinical", "Pharmacology & toxicology"),
    ("Labelling", "Carton, blister & package insert text"),
    ("GMP", "Site compliance, cleaning & facility qualification"),
    ("Needs review", "Unclassified statement requiring verification"),
]


def _clean_text(value: Any, fallback: str = "") -> str:
    """Normalize dataframe values for human-facing tables without sentinel clutter."""
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    if text.lower() in {"", "nan", "none", "not detected", "not provided", "unassigned section", "—", "-"}:
        return fallback
    if text == "demo_dataset":
        return "Sample dataset"
    return text


def _clean_source_display(source_name: Any) -> str:
    """Turn internal source names into readable document descriptions without underscores."""
    raw = _clean_text(source_name, "Not specified")
    mapping = {
        "Sample dataset": "Paracetamol 500 mg sample checklist",
        "regulatory_requirements.csv (Sample)": "Paracetamol 500 mg sample checklist",
        "regulatory_requirements.csv": "Paracetamol 500 mg sample checklist",
    }
    if raw in mapping:
        return mapping[raw]
    return raw.replace("_", " ")


def _format_product_line(product_name: str, dosage_form: str, strength: str = "") -> str:
    """Combine medicinal product, strength, and dosage form concisely."""
    prod = _clean_text(product_name, "Unspecified product")
    dose = _clean_text(dosage_form, "")
    strg = _clean_text(strength, "")
    parts = [prod]
    if strg and strg.lower() not in prod.lower():
        parts.append(strg)
    if dose and dose.lower() not in prod.lower():
        return f"{' '.join(parts)} — {dose}"
    return " ".join(parts)


def _format_section_page(section: str, page: str) -> str:
    """Join section and page cleanly without repeating placeholder labels."""
    sec = _clean_text(section, "").replace("_", " ")
    pg = _clean_text(page, "")
    if sec and pg:
        return f"{sec} (p. {pg})"
    if sec:
        return sec
    if pg:
        return f"Page {pg}"
    return "—"


def _esc(text: Any) -> str:
    """Escape plain strings safely for ReportLab Paragraph XML markup."""
    return xml_escape(str(text or ""))


def _build_clean_export_rows(df: pd.DataFrame) -> List[Dict[str, str]]:
    """Project internal working DataFrame into concise human-readable review columns.

    Drops internal pipeline metadata (Is_Illustrative, Extraction_Method, Matched_Cues,
    Source_URL, Source_Type, Classification_Reason, CTD_Reason, etc.) and avoids underscores
    in every column header.
    """
    if df is None or df.empty:
        return []

    rows: List[Dict[str, str]] = []
    for _, row in df.iterrows():
        req_id = _clean_text(row.get("Requirement_ID"), "N/A")
        ctd = _clean_text(row.get("CTD_Module"), "Needs review")
        discipline = _clean_text(row.get("Category"), "Needs review")
        section = _clean_text(row.get("Section"), "—").replace("_", " ")
        page = _clean_text(row.get("Page"), "—")
        req_text = _clean_text(row.get("Requirement_Text"), "—")
        evidence = _clean_text(row.get("Evidence_Description"), "None provided")
        if evidence == "No dossier evidence linked":
            evidence = "None provided"
        status = _clean_text(row.get("Dossier_Status"), "Needs review")
        priority = _clean_text(row.get("Priority"), "Medium")
        notes = _clean_text(row.get("Reviewer_Notes"), "—")
        if notes in {"Pending manual review", "Awaiting manual assessment", "Pending evidence verification"}:
            notes = "Awaiting reviewer sign-off"

        rows.append({
            "Req ID": req_id,
            "CTD Module": ctd,
            "Discipline": discipline,
            "Section": section,
            "Page": page,
            "Regulatory Requirement": req_text,
            "Submitted Evidence": evidence,
            "Status": status,
            "Priority": priority,
            "Reviewer Notes": notes,
        })
    return rows


def generate_csv_report(df: pd.DataFrame) -> bytes:
    """Generate a clean UTF-8 CSV review table without internal columns or underscores."""
    if df is None or df.empty:
        return b""
    clean_rows = _build_clean_export_rows(df)
    export_df = pd.DataFrame(clean_rows, columns=EXPORT_COLUMNS)
    # UTF-8 with BOM helps Microsoft Excel preserve symbols (e.g. °C, em-dash) cleanly
    return export_df.to_csv(index=False).encode("utf-8-sig")


def _estimate_row_height(values: List[str], col_widths: List[float], min_h: float = 22.0) -> float:
    """Estimate readable Excel row height so wrapped long text does not clip."""
    max_lines = 1
    for text, width in zip(values, col_widths):
        if not text:
            continue
        chars_per_line = max(int(width * 0.92), 8)
        line_count = 0
        for para in str(text).splitlines() or [""]:
            line_count += max(1, math.ceil(len(para) / chars_per_line))
        if line_count > max_lines:
            max_lines = line_count
    return min(max(min_h, max_lines * 14.5 + 8.0), 210.0)


def generate_excel_report(
    df: pd.DataFrame,
    product_name: str = "Unspecified Product",
    dosage_form: str = "Unspecified Dosage Form",
    strength: str = "",
    regulatory_scope: str = "Not specified",
    dossier_reference: str = "",
    source_filename: str = "",
    metrics: Optional[Dict[str, Any]] = None,
    output_path: Optional[Path] = None,
) -> bytes:
    """Generate a formatted multi-sheet Excel (.xlsx) workbook structured for human review.

    Sheet 1 ('Dossier Review'): Metadata header, live COUNTIF summary strip, formatted
    10-column working table with AutoFilter, freeze panes, dynamic row heights,
    and Excel dropdown validation for Status and Priority.
    Sheet 2 ('CTD Summary'): Live COUNTIFS rollups across CTD Modules 1-5 and Disciplines.
    """
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Dossier Review"
    ws.views.sheetView[0].showGridLines = True

    # Subtle institutional palette (restrained slate-navy & grey)
    navy_hex = "1B365D"
    slate_fill = PatternFill("solid", fgColor="F2F5F9")
    zebra_fill = PatternFill("solid", fgColor="F9FBFD")
    white_fill = PatternFill("solid", fgColor="FFFFFF")
    head_fill = PatternFill("solid", fgColor=navy_hex)
    summary_fill = PatternFill("solid", fgColor="EEF2F7")

    status_styles = {
        "Available": (PatternFill("solid", fgColor="E6F4EA"), Font(name="Calibri", size=10, bold=True, color="137333")),
        "Missing": (PatternFill("solid", fgColor="FCE8E6"), Font(name="Calibri", size=10, bold=True, color="A50E0E")),
        "Needs review": (PatternFill("solid", fgColor="FEF7E0"), Font(name="Calibri", size=10, bold=True, color="B06000")),
    }

    thin_line = Side(style="thin", color="CBD5E1")
    navy_line = Side(style="medium", color=navy_hex)
    grid_border = Border(left=thin_line, right=thin_line, top=thin_line, bottom=thin_line)

    title_font = Font(name="Calibri", size=14, bold=True, color=navy_hex)
    label_font = Font(name="Calibri", size=10, bold=True, color=navy_hex)
    val_font = Font(name="Calibri", size=10, color="111827")
    head_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    cell_font = Font(name="Calibri", size=10, color="111827")
    id_font = Font(name="Calibri", size=10, bold=True, color=navy_hex)
    note_font = Font(name="Calibri", size=9, italic=True, color="475569")

    # Title row
    ws.merge_cells("A1:J1")
    ws["A1"] = "Pharmaceutical Submission — Dossier Gap Review"
    ws["A1"].font = title_font
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28
    for col_idx in range(1, 11):
        ws.cell(row=1, column=col_idx).border = Border(bottom=navy_line)

    # Submission metadata rows
    product_display = _format_product_line(product_name, dosage_form, strength)
    source_display = _clean_source_display(source_filename)
    ref_display = _clean_text(dossier_reference, "Not assigned")
    date_display = datetime.now().strftime("%d %b %Y")

    ws.merge_cells("A2:B2")
    ws.merge_cells("C2:E2")
    ws.merge_cells("G2:J2")
    ws.merge_cells("A3:B3")
    ws.merge_cells("C3:E3")
    ws.merge_cells("G3:J3")

    meta_cells = [
        (2, 1, "Medicinal Product", True),
        (2, 3, product_display, False),
        (2, 6, "Authority", True),
        (2, 7, _clean_text(regulatory_scope, "Not specified"), False),
        (3, 1, "Source Document", True),
        (3, 3, f"{source_display} (Ref: {ref_display})" if ref_display != "Not assigned" else source_display, False),
        (3, 6, "Review Date", True),
        (3, 7, date_display, False),
    ]
    for r, c, txt, is_lbl in meta_cells:
        cell = ws.cell(row=r, column=c, value=txt)
        cell.font = label_font if is_lbl else val_font
        cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)

    for r in (2, 3):
        ws.row_dimensions[r].height = 21
        for c in range(1, 11):
            cell = ws.cell(row=r, column=c)
            cell.border = grid_border
            if c in (1, 2, 6):
                cell.fill = slate_fill
            else:
                cell.fill = white_fill

    ws.row_dimensions[4].height = 8

    clean_rows = _build_clean_export_rows(df)
    start_row = 8
    last_row = start_row + max(len(clean_rows), 1) - 1

    # Row 5: Live Excel Formula Summary Strip
    ws.row_dimensions[5].height = 22
    summary_pairs = [
        (1, "Total Items", True),
        (2, f"=COUNTA(A{start_row}:A{last_row})" if clean_rows else 0, False),
        (3, "Available", True),
        (4, f'=COUNTIF(H{start_row}:H{last_row},"Available")' if clean_rows else 0, False),
        (5, "Missing", True),
        (6, f'=COUNTIF(H{start_row}:H{last_row},"Missing")' if clean_rows else 0, False),
        (7, "Needs Review", True),
        (8, f'=COUNTIF(H{start_row}:H{last_row},"Needs review")' if clean_rows else 0, False),
    ]
    for col_idx, val, is_lbl in summary_pairs:
        cell = ws.cell(row=5, column=col_idx, value=val)
        cell.fill = summary_fill if is_lbl else white_fill
        cell.border = grid_border
        if is_lbl:
            cell.font = label_font
            cell.alignment = Alignment(horizontal="left", vertical="center")
        else:
            cell.font = Font(name="Calibri", size=11, bold=True, color=navy_hex)
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.number_format = "#,##0"

    ws.merge_cells("I5:J5")
    ws["I5"] = "Editable workbook — formulas update automatically"
    ws["I5"].font = note_font
    ws["I5"].fill = summary_fill
    ws["I5"].alignment = Alignment(horizontal="center", vertical="center")
    ws["I5"].border = grid_border
    ws["J5"].border = grid_border

    ws.row_dimensions[6].height = 8

    # Column configuration
    col_widths = [16, 13, 14, 22, 10, 46, 40, 14, 10, 34]
    center_cols = {2, 5, 8, 9}
    for idx, width in enumerate(col_widths, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    # Row 7: Table Headers
    ws.row_dimensions[7].height = 25
    for idx, heading in enumerate(EXPORT_COLUMNS, start=1):
        cell = ws.cell(row=7, column=idx, value=heading)
        cell.fill = head_fill
        cell.font = head_font
        cell.border = grid_border
        cell.alignment = Alignment(
            horizontal="center" if idx in center_cols else "left",
            vertical="center",
            wrap_text=True,
        )

    # Data rows
    if not clean_rows:
        ws.merge_cells(f"A{start_row}:J{start_row}")
        empty_cell = ws.cell(row=start_row, column=1, value="No requirements loaded for review.")
        empty_cell.font = note_font
        empty_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[start_row].height = 26
        closing_row = start_row + 2
    else:
        for row_offset, item in enumerate(clean_rows):
            r_num = start_row + row_offset
            row_fill = white_fill if row_offset % 2 == 0 else zebra_fill
            row_vals = [item[col] for col in EXPORT_COLUMNS]
            ws.row_dimensions[r_num].height = _estimate_row_height(row_vals, col_widths)

            for c_idx, val in enumerate(row_vals, start=1):
                cell = ws.cell(row=r_num, column=c_idx, value=val)
                cell.border = grid_border
                cell.fill = row_fill
                cell.font = id_font if c_idx == 1 else cell_font
                cell.alignment = Alignment(
                    horizontal="center" if c_idx in center_cols else "left",
                    vertical="top",
                    wrap_text=True,
                )

                if c_idx == 8 and val in status_styles:
                    s_fill, s_font = status_styles[val]
                    cell.fill = s_fill
                    cell.font = s_font
                    cell.alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)

        # In-sheet dropdown controls for live manual review in Excel
        dv_status = DataValidation(type="list", formula1='"Available,Missing,Needs review"', allow_blank=False)
        dv_prio = DataValidation(type="list", formula1='"High,Medium,Low"', allow_blank=False)
        ws.add_data_validation(dv_status)
        ws.add_data_validation(dv_prio)
        dv_status.add(f"H{start_row}:H{last_row}")
        dv_prio.add(f"I{start_row}:I{last_row}")

        ws.auto_filter.ref = f"A7:J{last_row}"
        closing_row = last_row + 2

    ws.freeze_panes = "A8"

    # Closing scope & attribution line
    ws.merge_cells(f"A{closing_row}:J{closing_row}")
    footer_cell = ws.cell(
        row=closing_row,
        column=1,
        value=f"Notice: {ACADEMIC_DISCLAIMER_TEXT}   |   Dossier Review   |   Powered by AS WORKSTATION",
    )
    footer_cell.font = note_font
    footer_cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[closing_row].height = 24

    # Print layout setup
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.print_title_rows = "7:7"

    # ------------------------------------------------------------------
    # Sheet 2: CTD Summary (Live COUNTIF/COUNTIFS Rollups)
    # ------------------------------------------------------------------
    ws2 = wb.create_sheet("CTD Summary")
    ws2.views.sheetView[0].showGridLines = True

    ws2.merge_cells("A1:F1")
    ws2["A1"] = "CTD Module & Discipline Coverage Summary"
    ws2["A1"].font = title_font
    ws2["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws2.row_dimensions[1].height = 26
    for col_idx in range(1, 7):
        ws2.cell(row=1, column=col_idx).border = Border(bottom=navy_line)

    ws2_widths = [18, 42, 12, 12, 12, 14]
    for idx, width in enumerate(ws2_widths, start=1):
        ws2.column_dimensions[get_column_letter(idx)].width = width

    def _write_summary_table(
        start_r: int,
        first_col_title: str,
        rows_spec: List[tuple],
        source_col_letter: str,
    ) -> int:
        ws2.row_dimensions[start_r].height = 23
        headers = [first_col_title, "Scope", "Total", "Available", "Missing", "Needs Review"]
        for c_i, h_text in enumerate(headers, start=1):
            c = ws2.cell(row=start_r, column=c_i, value=h_text)
            c.fill = head_fill
            c.font = head_font
            c.border = grid_border
            c.alignment = Alignment(
                horizontal="center" if c_i >= 3 else "left",
                vertical="center",
            )

        first_data_r = start_r + 1
        for offset, (key_name, desc) in enumerate(rows_spec):
            rr = first_data_r + offset
            ws2.row_dimensions[rr].height = 21
            r_fill = white_fill if offset % 2 == 0 else zebra_fill

            ws2.cell(row=rr, column=1, value=key_name).font = id_font
            ws2.cell(row=rr, column=2, value=desc).font = cell_font

            if clean_rows:
                ws2.cell(
                    row=rr,
                    column=3,
                    value=f"=COUNTIF('Dossier Review'!${source_col_letter}${start_row}:${source_col_letter}${last_row},A{rr})",
                )
                ws2.cell(
                    row=rr,
                    column=4,
                    value=f'=COUNTIFS(\'Dossier Review\'!${source_col_letter}${start_row}:${source_col_letter}${last_row},A{rr},\'Dossier Review\'!$H${start_row}:$H${last_row},"Available")',
                )
                ws2.cell(
                    row=rr,
                    column=5,
                    value=f'=COUNTIFS(\'Dossier Review\'!${source_col_letter}${start_row}:${source_col_letter}${last_row},A{rr},\'Dossier Review\'!$H${start_row}:$H${last_row},"Missing")',
                )
                ws2.cell(
                    row=rr,
                    column=6,
                    value=f'=COUNTIFS(\'Dossier Review\'!${source_col_letter}${start_row}:${source_col_letter}${last_row},A{rr},\'Dossier Review\'!$H${start_row}:$H${last_row},"Needs review")',
                )
            else:
                for cc in range(3, 7):
                    ws2.cell(row=rr, column=cc, value=0)

            for cc in range(1, 7):
                cell = ws2.cell(row=rr, column=cc)
                cell.fill = r_fill
                cell.border = grid_border
                if cc >= 3:
                    cell.font = cell_font
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                else:
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        tot_r = first_data_r + len(rows_spec)
        ws2.row_dimensions[tot_r].height = 22
        ws2.cell(row=tot_r, column=1, value="Total")
        ws2.cell(row=tot_r, column=2, value="All tracked requirements")
        for cc in range(3, 7):
            col_ltr = get_column_letter(cc)
            ws2.cell(row=tot_r, column=cc, value=f"=SUM({col_ltr}{first_data_r}:{col_ltr}{tot_r - 1})")
        for cc in range(1, 7):
            cell = ws2.cell(row=tot_r, column=cc)
            cell.fill = summary_fill
            cell.font = label_font
            cell.border = grid_border
            if cc >= 3:
                cell.number_format = "#,##0"
                cell.alignment = Alignment(horizontal="center", vertical="center")
            else:
                cell.alignment = Alignment(horizontal="left", vertical="center")
        return tot_r

    end_ctd_row = _write_summary_table(3, "CTD Module", _CTD_ROWS, "B")
    _write_summary_table(end_ctd_row + 3, "Discipline", _DISCIPLINE_ROWS, "C")

    ws2.page_setup.orientation = ws2.ORIENTATION_LANDSCAPE
    ws2.page_setup.paperSize = ws2.PAPERSIZE_A4
    ws2.sheet_properties.pageSetUpPr.fitToPage = True
    ws2.page_setup.fitToWidth = 1
    ws2.page_setup.fitToHeight = 1

    buf = BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()
    buf.close()

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(xlsx_bytes)

    return xlsx_bytes


class _NumberedCanvas(canvas.Canvas):
    """Two-pass ReportLab canvas rendering crisp running headers and Page X of Y footers."""

    def __init__(self, *args, header_title: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[dict] = []
        self._header_title = header_title

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_chrome(total_pages)
            super().showPage()
        super().save()

    def _draw_chrome(self, total_pages: int):
        page_w, page_h = self._pagesize
        margin_x = 36

        # Subtle running header on continuation pages only
        if self._pageNumber > 1 and self._header_title:
            self.saveState()
            self.setFont("Helvetica", 7.5)
            self.setFillColor(colors.HexColor("#4B5563"))
            self.drawString(margin_x, page_h - 24, self._header_title)
            self.drawRightString(page_w - margin_x, page_h - 24, "Dossier Gap Review Report")
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(margin_x, page_h - 28, page_w - margin_x, page_h - 28)
            self.restoreState()

        # Quiet running footer on every page
        self.saveState()
        self.setStrokeColor(colors.HexColor("#CBD5E1"))
        self.setLineWidth(0.5)
        self.line(margin_x, 30, page_w - margin_x, 30)

        self.setFont("Helvetica", 7.5)
        self.setFillColor(colors.HexColor("#4B5563"))
        self.drawString(
            margin_x,
            19,
            "Dossier Review  |  Pharmaceutical Submission Review (Local Academic Prototype)",
        )
        self.drawRightString(
            page_w - margin_x,
            19,
            f"Powered by AS WORKSTATION   ·   Page {self._pageNumber} of {total_pages}",
        )
        self.restoreState()


def generate_pdf_report(
    df: pd.DataFrame,
    product_name: str = "Paracetamol",
    dosage_form: str = "Immediate-release oral tablet",
    regulatory_scope: str = "India — CDSCO",
    metrics: Optional[Dict[str, Any]] = None,
    output_path: Optional[Path] = None,
    strength: str = "",
    dossier_reference: str = "",
    source_filename: str = "",
) -> bytes:
    """Generate a clean, editorial landscape A4 PDF dossier gap-review report."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=36,
        rightMargin=36,
        topMargin=42,
        bottomMargin=42,
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#1B365D")
    ink = colors.HexColor("#111827")
    muted = colors.HexColor("#4B5563")
    hairline = colors.HexColor("#CBD5E1")
    soft_tint = colors.HexColor("#F8FAFC")
    head_tint = colors.HexColor("#EEF2F7")

    eyebrow_style = ParagraphStyle(
        "Eyebrow",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=10,
        textColor=muted,
        spaceAfter=2,
    )
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16.5,
        leading=20,
        textColor=navy,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=12,
        textColor=muted,
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        leading=14,
        textColor=navy,
        spaceBefore=8,
        spaceAfter=5,
    )
    meta_lbl_style = ParagraphStyle(
        "MetaLbl",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
        textColor=navy,
    )
    meta_val_style = ParagraphStyle(
        "MetaVal",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
        textColor=ink,
    )
    cell_style = ParagraphStyle(
        "TblCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=9.8,
        textColor=ink,
    )
    cell_bold_style = ParagraphStyle(
        "TblCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.8,
        leading=9.8,
        textColor=navy,
    )
    cell_num_style = ParagraphStyle(
        "TblNum",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.8,
        leading=9.8,
        textColor=ink,
        alignment=1,
    )
    cell_num_bold_style = ParagraphStyle(
        "TblNumBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.8,
        leading=9.8,
        textColor=navy,
        alignment=1,
    )
    hdr_style = ParagraphStyle(
        "TblHdr",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
    )
    hdr_center_style = ParagraphStyle(
        "TblHdrC",
        parent=hdr_style,
        alignment=1,
    )
    note_style = ParagraphStyle(
        "ScopeNote",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=muted,
    )

    product_line = _format_product_line(product_name, dosage_form, strength)
    date_long = datetime.now().strftime("%d %B %Y")

    # Derive readable source label even if source_filename argument was omitted
    inferred_src = source_filename
    if not inferred_src and df is not None and not df.empty and "Source_File" in df.columns:
        inferred_src = str(df["Source_File"].iloc[0])
    source_line = _clean_source_display(inferred_src)
    ref_line = _clean_text(dossier_reference, "Not assigned")
    authority_line = _clean_text(regulatory_scope, "Not specified")

    story = []

    # 1. Institutional Document Masthead
    story.append(Paragraph("PHARMACEUTICAL SUBMISSION REVIEW", eyebrow_style))
    story.append(Paragraph("Dossier Gap Review Report", title_style))
    story.append(
        Paragraph(
            f"{_esc(product_line)}   |   Date of review: {_esc(date_long)}",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=navy, spaceBefore=0, spaceAfter=10))

    # 2. Submission Particulars Block (768 pt)
    profile_data = [
        [
            Paragraph("Medicinal Product", meta_lbl_style),
            Paragraph(_esc(product_line), meta_val_style),
            Paragraph("Regulatory Authority", meta_lbl_style),
            Paragraph(_esc(authority_line), meta_val_style),
        ],
        [
            Paragraph("Source Document", meta_lbl_style),
            Paragraph(_esc(source_line), meta_val_style),
            Paragraph("Dossier Reference", meta_lbl_style),
            Paragraph(_esc(ref_line), meta_val_style),
        ],
    ]
    profile_table = Table(profile_data, colWidths=[104, 280, 104, 280])
    profile_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), soft_tint),
        ("BACKGROUND", (2, 0), (2, -1), soft_tint),
        ("BACKGROUND", (1, 0), (1, -1), colors.white),
        ("BACKGROUND", (3, 0), (3, -1), colors.white),
        ("BOX", (0, 0), (-1, -1), 0.6, hairline),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, hairline),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(profile_table)
    story.append(Spacer(1, 10))

    # 3. Executive Summary: Status Totals + CTD Module Breakdown Side by Side (768 pt)
    safe_df = df if df is not None else pd.DataFrame()
    tot_count = len(safe_df)
    status_col = safe_df["Dossier_Status"] if ("Dossier_Status" in safe_df.columns and tot_count) else pd.Series(dtype=str)
    avail_count = int((status_col == "Available").sum()) if tot_count else 0
    miss_count = int((status_col == "Missing").sum()) if tot_count else 0
    rev_count = int((status_col == "Needs review").sum()) if tot_count else 0

    if metrics:
        tot_count = int(metrics.get("total_candidates", tot_count))
        avail_count = int(metrics.get("available_count", avail_count))
        miss_count = int(metrics.get("missing_count", miss_count))
        rev_count = int(metrics.get("needs_review_count", rev_count))

    left_tbl_data = [
        [Paragraph("Overall Review Status", hdr_style), Paragraph("Count", hdr_center_style)],
        [Paragraph("Available (Evidence confirmed)", cell_style), Paragraph(str(avail_count), cell_num_style)],
        [Paragraph("Missing (Gap identified)", cell_style), Paragraph(f"<font color='#991B1B'><b>{miss_count}</b></font>", cell_num_style)],
        [Paragraph("Needs review (Verification pending)", cell_style), Paragraph(f"<font color='#92400E'><b>{rev_count}</b></font>", cell_num_style)],
        [Paragraph("<b>Total Requirements</b>", cell_bold_style), Paragraph(str(tot_count), cell_num_bold_style)],
    ]
    left_tbl = Table(left_tbl_data, colWidths=[240, 80])
    left_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("BACKGROUND", (0, -1), (-1, -1), head_tint),
        ("BOX", (0, 0), (-1, -1), 0.6, hairline),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, hairline),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    ctd_tbl_data = [
        [
            Paragraph("CTD Module Coverage", hdr_style),
            Paragraph("Total", hdr_center_style),
            Paragraph("Available", hdr_center_style),
            Paragraph("Missing", hdr_center_style),
            Paragraph("Review", hdr_center_style),
        ]
    ]
    for mod_name, short_desc in _CTD_ROWS:
        if tot_count and "CTD_Module" in safe_df.columns:
            mod_sub = safe_df[safe_df["CTD_Module"] == mod_name]
        else:
            mod_sub = pd.DataFrame()
        m_tot = len(mod_sub)
        if mod_name == "Needs review" and m_tot == 0:
            continue
        m_av = int((mod_sub["Dossier_Status"] == "Available").sum()) if (m_tot and "Dossier_Status" in mod_sub.columns) else 0
        m_ms = int((mod_sub["Dossier_Status"] == "Missing").sum()) if (m_tot and "Dossier_Status" in mod_sub.columns) else 0
        m_rv = int((mod_sub["Dossier_Status"] == "Needs review").sum()) if (m_tot and "Dossier_Status" in mod_sub.columns) else 0
        ctd_label = "Unassigned" if mod_name == "Needs review" else mod_name
        short_lbl = short_desc.split(" (")[0]
        ctd_tbl_data.append([
            Paragraph(f"<b>{_esc(ctd_label)}</b> — {_esc(short_lbl)}", cell_style),
            Paragraph(str(m_tot), cell_num_style),
            Paragraph(str(m_av), cell_num_style),
            Paragraph(str(m_ms), cell_num_style),
            Paragraph(str(m_rv), cell_num_style),
        ])

    right_tbl = Table(ctd_tbl_data, colWidths=[170, 66, 66, 66, 66])
    right_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, soft_tint]),
        ("BOX", (0, 0), (-1, -1), 0.6, hairline),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, hairline),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    exec_wrap = Table([[left_tbl, "", right_tbl]], colWidths=[320, 14, 434])
    exec_wrap.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(exec_wrap)
    story.append(Spacer(1, 10))

    # 4. Detailed Requirement Traceability Register (768 pt)
    story.append(Paragraph("Requirement Traceability & Evidence Register", section_style))

    col_widths = [78, 76, 82, 196, 166, 66, 104]
    table_data = [[
        Paragraph("Req ID", hdr_style),
        Paragraph("CTD / Discipline", hdr_style),
        Paragraph("Section & Page", hdr_style),
        Paragraph("Regulatory Requirement", hdr_style),
        Paragraph("Submitted Evidence", hdr_style),
        Paragraph("Status & Priority", hdr_style),
        Paragraph("Reviewer Notes", hdr_style),
    ]]

    clean_rows = _build_clean_export_rows(safe_df)
    if not clean_rows:
        table_data.append([
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
            Paragraph("No requirement records loaded.", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
            Paragraph("—", cell_style),
        ])
    else:
        for item in clean_rows:
            ctd_disp = "Unassigned" if item["CTD Module"] == "Needs review" else item["CTD Module"]
            ctd_cell = (
                f"<b>{_esc(ctd_disp)}</b><br/>"
                f"<font color='#4B5563'>{_esc(item['Discipline'])}</font>"
            )
            sec_page_cell = _esc(_format_section_page(item["Section"], item["Page"]))

            stat = item["Status"]
            if stat == "Available":
                stat_color = "#166534"
            elif stat == "Missing":
                stat_color = "#991B1B"
            else:
                stat_color = "#92400E"
            stat_cell = (
                f"<font color='{stat_color}'><b>{_esc(stat)}</b></font><br/>"
                f"<font color='#4B5563'>{_esc(item['Priority'])}</font>"
            )

            table_data.append([
                Paragraph(_esc(item["Req ID"]), cell_bold_style),
                Paragraph(ctd_cell, cell_style),
                Paragraph(sec_page_cell, cell_style),
                Paragraph(_esc(item["Regulatory Requirement"]), cell_style),
                Paragraph(_esc(item["Submitted Evidence"]), cell_style),
                Paragraph(stat_cell, cell_style),
                Paragraph(_esc(item["Reviewer Notes"]), cell_style),
            ])

    req_table = Table(table_data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    req_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, soft_tint]),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#94A3B8")),
        ("LINEBELOW", (0, 0), (-1, -2), 0.4, hairline),
        ("LINEBEFORE", (1, 1), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(req_table)
    story.append(Spacer(1, 8))

    # 5. Restrained Scope Note & Reviewer Sign-Off Box (Zero Underscores!)
    disc_table = Table(
        [[Paragraph(f"<b>Scope Notice:</b> {_esc(ACADEMIC_DISCLAIMER_TEXT)}", note_style)]],
        colWidths=[768],
    )
    disc_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), soft_tint),
        ("BOX", (0, 0), (-1, -1), 0.6, hairline),
        ("LINEBEFORE", (0, 0), (0, -1), 2.5, navy),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("RIGHTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    sign_data = [
        [
            Paragraph("Verified By", meta_lbl_style),
            Paragraph("", meta_val_style),
            Paragraph("Signature", meta_lbl_style),
            Paragraph("", meta_val_style),
        ],
        [
            Paragraph("Role / Department", meta_lbl_style),
            Paragraph("", meta_val_style),
            Paragraph("Verification Date", meta_lbl_style),
            Paragraph("", meta_val_style),
        ],
    ]
    sign_table = Table(sign_data, colWidths=[118, 266, 118, 266], rowHeights=[22, 22])
    sign_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), soft_tint),
        ("BACKGROUND", (2, 0), (2, -1), soft_tint),
        ("BOX", (0, 0), (-1, -1), 0.6, hairline),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, hairline),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))

    story.append(KeepTogether([disc_table, Spacer(1, 8), sign_table]))

    header_context = f"{product_line}  |  {authority_line}"
    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: _NumberedCanvas(
            *args, header_title=header_context, **kwargs
        ),
    )
    pdf_bytes = buffer.getvalue()
    buffer.close()

    if output_path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(pdf_bytes)

    return pdf_bytes
