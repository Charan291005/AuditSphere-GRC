"""
ReportLab PDF Generation Engine for AuditSphere.

Generates professional, publication-grade A4 PDF audit documentation:
- 7 supported report types (Executive Summary, Gap Assessment, Audit Findings,
  Risk Register, Remediation Status, Evidence Index, Complete Assessment Report).
- NumberedCanvas for dynamic two-pass 'Page X of Y' pagination.
- Running headers and footers with confidentiality and educational disclaimers.
- Enterprise light theme with maroon (#751C35) accents and dark grey typography.
- Multi-page tables with repeated headers and auto-wrapping Paragraph cells.
- Visual risk severity badges and clean metric KPI cards.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Color Palette Constants
COLOR_PRIMARY = colors.HexColor("#751C35")  # Maroon
COLOR_TEXT = colors.HexColor("#1F2937")     # Dark Charcoal Text
COLOR_MUTED = colors.HexColor("#6B7280")    # Secondary Muted Grey
COLOR_BORDER = colors.HexColor("#E5E7EB")   # Light Grey Border
COLOR_BG_LIGHT = colors.HexColor("#F9FAFB") # Table Alternating Row
COLOR_HEADER_BG = colors.HexColor("#F3F4F6")# Table Header Background
COLOR_WHITE = colors.HexColor("#FFFFFF")

# Severity Colors
SEV_CRITICAL = colors.HexColor("#751C35")
SEV_HIGH = colors.HexColor("#D9534F")
SEV_MEDIUM = colors.HexColor("#F0AD4E")
SEV_LOW = colors.HexColor("#5CB85C")
SEV_INFO = colors.HexColor("#337AB7")


class NumberedCanvas(canvas.Canvas):
    """
    Two-pass canvas that accumulates total page count and renders
    running headers, footers, and 'Page X of Y' on every page except cover.
    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: List[Dict[str, Any]] = []
        self.confidentiality = "CONFIDENTIAL"
        self.assessment_title = "AuditSphere ISMS Assessment"
        self.has_dedicated_cover = True
        self.report_status = "Draft"

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        num_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_header_footer(num_pages)
            super().showPage()
        super().save()

    def draw_header_footer(self, page_count: int) -> None:
        # Subtle diagonal watermark for Draft reports
        if (self.report_status or "").strip().upper() == "DRAFT":
            self.saveState()
            self.setFillColor(colors.Color(0.75, 0.75, 0.78, alpha=0.18))
            self.setFont("Helvetica-Bold", 68)
            self.translate(A4[0] / 2, A4[1] / 2)
            self.rotate(42)
            self.drawCentredString(0, 0, "DRAFT")
            self.restoreState()

        # If dedicated cover page, skip header/footer on page 1
        if self.has_dedicated_cover and self._pageNumber == 1:
            return

        self.saveState()
        self.setFont("Helvetica", 8)
        self.setFillColor(COLOR_MUTED)

        # Running Header
        header_y = A4[1] - 32
        self.drawString(40, header_y, "AuditSphere – ISMS Assessment Report")
        self.drawRightString(A4[0] - 40, header_y, f"{self.confidentiality.upper()} – SIMULATED AUDIT")
        self.setStrokeColor(COLOR_BORDER)
        self.setLineWidth(0.5)
        self.line(40, header_y - 4, A4[0] - 40, header_y - 4)

        # Running Footer
        footer_y = 30
        self.line(40, footer_y + 12, A4[0] - 40, footer_y + 12)
        disclaimer = "EDUCATIONAL SIMULATION ONLY – NOT AN ACCREDITED ISO/IEC 27001 AUDIT"
        self.drawString(40, footer_y, disclaimer)
        page_str = f"Page {self._pageNumber} of {page_count}"
        self.drawRightString(A4[0] - 40, footer_y, page_str)

        self.restoreState()


def _resolve_accent_color(accent_hex: Optional[str]) -> colors.Color:
    """Safely resolve a hex accent color, falling back to AuditSphere maroon."""
    if accent_hex and isinstance(accent_hex, str) and accent_hex.strip().startswith("#"):
        try:
            return colors.HexColor(accent_hex.strip())
        except Exception:
            pass
    return COLOR_PRIMARY


def get_report_styles(accent_color: Optional[colors.Color] = None) -> Dict[str, ParagraphStyle]:
    """Build and return an enterprise typography hierarchy."""
    base = getSampleStyleSheet()
    primary = accent_color or COLOR_PRIMARY

    styles = {
        "CoverTitle": ParagraphStyle(
            "CoverTitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=26,
            leading=32,
            textColor=primary,
            spaceAfter=10,
        ),
        "CoverSubtitle": ParagraphStyle(
            "CoverSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=14,
            leading=18,
            textColor=COLOR_TEXT,
            spaceAfter=25,
        ),
        "SectionHeading": ParagraphStyle(
            "SectionHeading",
            parent=base["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=15,
            leading=19,
            textColor=primary,
            spaceBefore=14,
            spaceAfter=6,
            keepWithNext=True,
        ),
        "SubSectionHeading": ParagraphStyle(
            "SubSectionHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=16,
            textColor=COLOR_TEXT,
            spaceBefore=10,
            spaceAfter=4,
            keepWithNext=True,
        ),
        "Body": ParagraphStyle(
            "ReportBody",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9,
            leading=13,
            textColor=COLOR_TEXT,
            spaceAfter=6,
        ),
        "BodyMuted": ParagraphStyle(
            "ReportBodyMuted",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=12,
            textColor=COLOR_MUTED,
            spaceAfter=4,
        ),
        "Disclaimer": ParagraphStyle(
            "ReportDisclaimer",
            parent=base["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=8,
            leading=11,
            textColor=COLOR_MUTED,
        ),
        "TableHeader": ParagraphStyle(
            "TableHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=primary,
        ),
        "TableCell": ParagraphStyle(
            "TableCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=COLOR_TEXT,
        ),
        "TableCellBold": ParagraphStyle(
            "TableCellBold",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=COLOR_TEXT,
        ),
        "BadgeCritical": ParagraphStyle(
            "BadgeCritical",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=SEV_CRITICAL,
        ),
        "BadgeHigh": ParagraphStyle(
            "BadgeHigh",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=SEV_HIGH,
        ),
        "BadgeMedium": ParagraphStyle(
            "BadgeMedium",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=SEV_MEDIUM,
        ),
        "BadgeLow": ParagraphStyle(
            "BadgeLow",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=SEV_LOW,
        ),
    }

    return styles


# =========================================================================
# Reusable ReportLab Flowable Builders
# =========================================================================

def build_section_header(title: str, styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Create a uniform section heading with a bottom border."""
    rule_color = styles["SectionHeading"].textColor or COLOR_PRIMARY
    return [
        Paragraph(title, styles["SectionHeading"]),
        HRFlowable(width="100%", thickness=1, color=rule_color, spaceAfter=8, spaceBefore=2),
    ]


def build_kpi_table(kpi_data: List[Tuple[str, str]], styles: Dict[str, ParagraphStyle]) -> Table:
    """Render a clean grid of KPI metric boxes."""
    num_cols = 4
    rows = []
    curr_row: List[Any] = []
    for label, val in kpi_data:
        cell_content = [
            Paragraph(f"<b>{val}</b>", styles["SectionHeading"]),
            Paragraph(label, styles["BodyMuted"]),
        ]
        curr_row.append(cell_content)
        if len(curr_row) == num_cols:
            rows.append(curr_row)
            curr_row = []
    if curr_row:
        while len(curr_row) < num_cols:
            curr_row.append("")
        rows.append(curr_row)

    col_w = (A4[0] - 80) / num_cols
    t = Table(rows, colWidths=[col_w] * num_cols)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return t


def build_cover_page(
    snapshot: Dict[str, Any],
    report_type: str,
    report_title: str,
    report_version: str,
    report_status: str,
    prepared_by: str,
    confidentiality: str,
    styles: Dict[str, ParagraphStyle],
) -> List[Any]:
    """Construct a cover page for Complete Assessment and Executive Summary reports."""
    asm = snapshot.get("assessment", {})
    now_str = datetime.now().strftime("%B %d, %Y")

    elements: List[Any] = [
        Spacer(1, 40),
        Paragraph("AUDITSPHERE GRC PLATFORM", styles["SubSectionHeading"]),
        Paragraph("Simulated ISO/IEC 27001:2022 Assessment Architecture", styles["BodyMuted"]),
        HRFlowable(width="100%", thickness=3, color=styles["SectionHeading"].textColor or COLOR_PRIMARY, spaceBefore=4, spaceAfter=30),
        Paragraph(report_title, styles["CoverTitle"]),
        Paragraph(f"Framework: ISO/IEC 27001:2022 | Report Type: {report_type}", styles["CoverSubtitle"]),
        Spacer(1, 20),
    ]

    # Metadata Grid
    meta_data = [
        [
            Paragraph("<b>Target Organization:</b>", styles["TableCellBold"]),
            Paragraph(asm.get("organization", "N/A"), styles["TableCell"]),
            Paragraph("<b>Report Status:</b>", styles["TableCellBold"]),
            Paragraph(f"<b>{report_status.upper()}</b>", styles["TableCellBold"]),
        ],
        [
            Paragraph("<b>Assessment Title:</b>", styles["TableCellBold"]),
            Paragraph(asm.get("title", "N/A"), styles["TableCell"]),
            Paragraph("<b>Report Version:</b>", styles["TableCellBold"]),
            Paragraph(f"v{report_version}", styles["TableCell"]),
        ],
        [
            Paragraph("<b>Industry / Sector:</b>", styles["TableCellBold"]),
            Paragraph(asm.get("industry", "N/A"), styles["TableCell"]),
            Paragraph("<b>Classification:</b>", styles["TableCellBold"]),
            Paragraph(confidentiality.upper(), styles["TableCellBold"]),
        ],
        [
            Paragraph("<b>Lead Assessor:</b>", styles["TableCellBold"]),
            Paragraph(asm.get("lead_assessor", prepared_by), styles["TableCell"]),
            Paragraph("<b>Publication Date:</b>", styles["TableCellBold"]),
            Paragraph(now_str, styles["TableCell"]),
        ],
        [
            Paragraph("<b>Assessment Scope:</b>", styles["TableCellBold"]),
            Paragraph(asm.get("scope", "Entire Information Security Management System boundary."), styles["TableCell"]),
            Paragraph("<b>Assessment Date:</b>", styles["TableCellBold"]),
            Paragraph(str(asm.get("assessment_date", "N/A")), styles["TableCell"]),
        ],
    ]

    col_widths = [110, 160, 100, 145]
    meta_table = Table(meta_data, colWidths=col_widths)
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(meta_table)

    # Disclaimer Box
    elements.extend(
        [
            Spacer(1, 40),
            Table(
                [
                    [
                        Paragraph(
                            "<b>EDUCATIONAL SIMULATION NOTICE & AUDIT DISCLAIMER</b><br/>"
                            "AuditSphere is an educational simulation platform engineered for academic and portfolio "
                            "demonstration of Governance, Risk, and Compliance workflows. This report evaluates an educational "
                            "subset of 20 ISO/IEC 27001:2022 Annex A controls and does not constitute formal certification, "
                            "accredited auditing, legal assurance, or official compliance endorsement by ISO or any accredited registrar.",
                            styles["Disclaimer"],
                        )
                    ]
                ],
                colWidths=[A4[0] - 80],
                style=[
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF2F2")),
                    ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#FCA5A5")),
                    ("TOPPADDING", (0, 0), (-1, -1), 10),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ],
            ),
            PageBreak(),
        ]
    )

    return elements


def build_executive_summary_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render Executive Summary narrative, readiness metrics, and management attention items."""
    ctrl_m = snapshot.get("control_metrics", {})
    fnd_by_sev = snapshot.get("findings_by_severity", {})
    risk_m = snapshot.get("risk_metrics", {})
    rem_m = snapshot.get("remediation_metrics", {})

    elements: List[Any] = []
    elements.extend(build_section_header("1. Executive Summary & Assessment Posture", styles))

    coverage_str = f"{ctrl_m.get('assessment_coverage_pct', 0.0):.1f}%" if ctrl_m.get("assessment_coverage_pct") is not None else "N/A"
    readiness_str = f"{ctrl_m.get('weighted_readiness_pct', 0.0):.1f}%" if ctrl_m.get("weighted_readiness_pct") is not None else "N/A"
    closure_rate = f"{rem_m.get('verified_closure_rate', 0.0):.1f}%" if rem_m.get("verified_closure_rate") is not None else "N/A"

    narrative = (
        f"This report presents the consolidated audit findings, qualitative risk evaluation, and remediation "
        f"lifecycle tracking for <b>{snapshot.get('assessment', {}).get('organization', 'the organization')}</b>. "
        f"During this assessment cycle, <b>{ctrl_m.get('assessed_controls', 0)}</b> of <b>{ctrl_m.get('applicable_controls', 0)}</b> applicable "
        f"controls were evaluated, yielding an assessment coverage of <b>{coverage_str}</b> and a weighted implementation "
        f"readiness rating of <b>{readiness_str}</b>. Assessment activities confirmed a total of <b>{len(snapshot.get('findings', []))}</b> formal findings "
        f"and evaluated <b>{len(snapshot.get('risks', []))}</b> distinct information security risks."
    )
    elements.append(Paragraph(narrative, styles["Body"]))
    elements.append(Spacer(1, 8))

    # Core Metric KPIs
    kpis = [
        ("Assessment Coverage", coverage_str),
        ("Weighted Readiness", readiness_str),
        ("Confirmed Findings", str(len(snapshot.get("findings", [])))),
        ("Critical Residual Risks", str(risk_m.get("critical_residual_risks", 0))),
        ("Active Remediations", str(rem_m.get("active_non_cancelled", 0))),
        ("Overdue Remediations", str(rem_m.get("overdue", 0))),
        ("Verified Closure Rate", closure_rate),
        ("Evidence Artifacts", str(len(snapshot.get("evidence", [])))),
    ]
    elements.append(build_kpi_table(kpis, styles))
    elements.append(Spacer(1, 10))

    # Visual Control Implementation Status Distribution Bar (Vector Chart)
    status_counts = ctrl_m.get("status_counts", {})
    bar_segments = [
        ("Implemented", status_counts.get("Implemented", 0), colors.HexColor("#15803D")),
        ("Partial", status_counts.get("Partially Implemented", 0), colors.HexColor("#D97706")),
        ("Not Impl.", status_counts.get("Not Implemented", 0), colors.HexColor("#DC2626")),
        ("Not Assessed", status_counts.get("Not Assessed", 0), colors.HexColor("#9CA3AF")),
        ("N/A", status_counts.get("Not Applicable", 0), colors.HexColor("#4B5563")),
    ]
    total_bar = sum(cnt for _, cnt, _ in bar_segments)
    if total_bar > 0:
        elements.append(Paragraph("Control Implementation Distribution", styles["SubSectionHeading"]))
        chart_w = A4[0] - 80
        drawing = Drawing(chart_w, 42)
        x_cursor = 0.0
        for lbl, cnt, col in bar_segments:
            if cnt <= 0:
                continue
            seg_w = (cnt / total_bar) * chart_w
            drawing.add(Rect(x_cursor, 20, seg_w, 16, fillColor=col, strokeColor=COLOR_WHITE, strokeWidth=0.75))
            if seg_w >= 26:
                drawing.add(String(x_cursor + seg_w / 2, 24.5, str(cnt), fontName="Helvetica-Bold", fontSize=7.5, fillColor=COLOR_WHITE, textAnchor="middle"))
            x_cursor += seg_w
        leg_x = 0.0
        for lbl, cnt, col in bar_segments:
            drawing.add(Rect(leg_x, 4, 8, 8, fillColor=col, strokeColor=None))
            text_lbl = f"{lbl}: {cnt}"
            drawing.add(String(leg_x + 11, 5, text_lbl, fontName="Helvetica", fontSize=7.2, fillColor=COLOR_TEXT))
            leg_x += 92
        elements.append(drawing)
        elements.append(Spacer(1, 10))
    else:
        elements.append(Spacer(1, 4))

    # Management Attention Callout
    elements.append(Paragraph("Key Management Attention Items", styles["SubSectionHeading"]))
    attention = snapshot.get("management_attention", {})
    attention_items = []

    for cr in attention.get("critical_residual_risks", []):
        attention_items.append(f"<b>[Critical Risk]</b> {cr.get('risk_identifier')}: {cr.get('title')} (Residual Score: {cr.get('residual_risk_score')})")
    for cf in attention.get("critical_or_high_open_findings", []):
        attention_items.append(f"<b>[{cf.get('severity')} Finding]</b> {cf.get('finding_identifier')}: {cf.get('title')} ({cf.get('status')})")
    for oa in attention.get("overdue_remediations", []):
        attention_items.append(f"<b>[Overdue Action]</b> {oa.get('remediation_identifier')}: {oa.get('action_title')} (Due: {oa.get('target_date')})")

    if attention.get("integrity_warnings_count", 0) > 0:
        attention_items.append(f"<b>[Evidence Warning]</b> {attention['integrity_warnings_count']} evidence artifact(s) have cryptographic hash discrepancies or missing files.")

    if not attention_items:
        attention_items.append("No critical residual risks, overdue actions, or high-severity unmitigated findings currently require escalation.")

    att_table_data = [[Paragraph(f"• {item}", styles["Body"])] for item in attention_items]
    t_att = Table(att_table_data, colWidths=[A4[0] - 80])
    t_att.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(t_att)
    elements.append(Spacer(1, 14))

    return elements


def build_control_assessment_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render the 20 Annex A controls detailed evaluation table."""
    elements: List[Any] = []
    elements.extend(build_section_header("2. ISO/IEC 27001:2022 Control Assessment Results", styles))

    controls = snapshot.get("controls", [])
    intro = (
        "The table below details the evaluation results across the selected 20 Annex A controls. "
        "Evaluations distinguish fully implemented controls from partial implementations, missing controls, "
        "and justified exclusions."
    )
    elements.append(Paragraph(intro, styles["Body"]))
    elements.append(Spacer(1, 8))

    # Control Table
    table_data = [
        [
            Paragraph("<b>Ref</b>", styles["TableHeader"]),
            Paragraph("<b>Control Title & Category</b>", styles["TableHeader"]),
            Paragraph("<b>Status</b>", styles["TableHeader"]),
            Paragraph("<b>Assessor Observations & Recommendations</b>", styles["TableHeader"]),
        ]
    ]

    for c in controls:
        ident = c.get("control_identifier", "")
        title = c.get("control_title", "")
        domain = c.get("category", "")
        st = c.get("status", "Not Assessed")
        obs = c.get("assessment_observation") or "No observations documented."
        rec = c.get("recommendation") or ""

        # Status badge style
        st_style = styles["TableCellBold"]
        if st == "Implemented":
            st_style = styles["BadgeLow"]
        elif st == "Partially Implemented":
            st_style = styles["BadgeMedium"]
        elif st == "Not Implemented":
            st_style = styles["BadgeHigh"]
        elif st == "Not Applicable":
            st_style = styles["BodyMuted"]

        obs_text = f"<b>Observation:</b> {obs}"
        if rec:
            obs_text += f"<br/><b>Recommendation:</b> {rec}"

        table_data.append(
            [
                Paragraph(f"<b>{ident}</b>", styles["TableCellBold"]),
                Paragraph(f"<b>{title}</b><br/><font color='grey'>{domain}</font>", styles["TableCell"]),
                Paragraph(st, st_style),
                Paragraph(obs_text, styles["TableCell"]),
            ]
        )

    col_widths = [50, 140, 85, 240]
    ctrl_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    ctrl_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(ctrl_table)
    elements.append(Spacer(1, 14))

    return elements


def build_findings_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render formal audit findings table and CCCER working papers."""
    elements: List[Any] = []
    elements.extend(build_section_header("3. Corroborated Audit Findings (CCCER)", styles))

    findings = snapshot.get("findings", [])
    if not findings:
        elements.append(Paragraph("No formal audit findings have been recorded for this assessment.", styles["BodyMuted"]))
        elements.append(Spacer(1, 14))
        return elements

    elements.append(
        Paragraph(
            "Every formal finding is structured according to the CCCER auditing methodology "
            "(Criteria, Condition, Cause, Effect, Recommendation) and mapped to supporting evidence.",
            styles["Body"],
        )
    )
    elements.append(Spacer(1, 8))

    table_data = [
        [
            Paragraph("<b>Ref & Severity</b>", styles["TableHeader"]),
            Paragraph("<b>Title & Criteria</b>", styles["TableHeader"]),
            Paragraph("<b>Condition & Effect</b>", styles["TableHeader"]),
            Paragraph("<b>Recommendation & Status</b>", styles["TableHeader"]),
        ]
    ]

    for f in findings:
        f_ref = f.get("finding_identifier", "")
        sev = f.get("severity", "Medium")
        title = f.get("title", "")
        crit = f.get("criteria", "")
        cond = f.get("condition", "")
        eff = f.get("effect", "")
        rec = f.get("recommendation", "")
        st = f.get("status", "Open")

        sev_style = styles["BadgeMedium"]
        if sev == "Critical":
            sev_style = styles["BadgeCritical"]
        elif sev == "High":
            sev_style = styles["BadgeHigh"]
        elif sev == "Low":
            sev_style = styles["BadgeLow"]

        table_data.append(
            [
                Paragraph(f"<b>{f_ref}</b><br/>{sev}", sev_style),
                Paragraph(f"<b>{title}</b><br/><font color='grey'>Criteria: {crit}</font>", styles["TableCell"]),
                Paragraph(f"<b>Condition:</b> {cond}<br/><b>Effect:</b> {eff}", styles["TableCell"]),
                Paragraph(f"{rec}<br/><b>Status:</b> {st}", styles["TableCell"]),
            ]
        )

    col_widths = [75, 140, 150, 150]
    fnd_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    fnd_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(fnd_table)
    elements.append(Spacer(1, 14))

    return elements


def build_risk_register_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render Information Security Risk Register with 3-tier scores and treatments."""
    elements: List[Any] = []
    elements.extend(build_section_header("4. Information Security Risk Register", styles))

    risks = snapshot.get("risks", [])
    if not risks:
        elements.append(Paragraph("No risks have been documented in the Risk Register.", styles["BodyMuted"]))
        elements.append(Spacer(1, 14))
        return elements

    elements.append(
        Paragraph(
            "The qualitative risk evaluation evaluates Inherent Risk (pre-control baseline), "
            "Current Residual Risk (active posture), and Target Residual Risk (post-treatment goal). "
            "Scores scale from 1 (lowest) to 25 (highest) based on a 5x5 Likelihood x Impact matrix.",
            styles["Body"],
        )
    )
    elements.append(Spacer(1, 8))

    table_data = [
        [
            Paragraph("<b>Ref & Title</b>", styles["TableHeader"]),
            Paragraph("<b>Threat & Asset</b>", styles["TableHeader"]),
            Paragraph("<b>Inherent (L x I)</b>", styles["TableHeader"]),
            Paragraph("<b>Current Residual</b>", styles["TableHeader"]),
            Paragraph("<b>Target (L x I)</b>", styles["TableHeader"]),
            Paragraph("<b>Treatment & Owner</b>", styles["TableHeader"]),
        ]
    ]

    for r in risks:
        r_ref = r.get("risk_identifier", "")
        title = r.get("title", "")
        threat = r.get("threat") or "N/A"
        asset = r.get("asset_or_process") or "N/A"

        inh_l = r.get("inherent_likelihood") or "-"
        inh_i = r.get("inherent_impact") or "-"
        inh_s = r.get("inherent_risk_score") or "-"

        cur_l = r.get("residual_likelihood") or "-"
        cur_i = r.get("residual_impact") or "-"
        cur_s = r.get("residual_risk_score") or "-"
        cur_lvl = r.get("residual_risk_level") or "Not Assessed"

        tar_l = r.get("target_likelihood") or "-"
        tar_i = r.get("target_impact") or "-"
        tar_s = r.get("target_risk_score") or "-"

        strat = r.get("treatment_strategy") or "Mitigate"
        owner = r.get("risk_owner") or "Unassigned"

        lvl_style = styles["TableCellBold"]
        if cur_lvl == "Critical":
            lvl_style = styles["BadgeCritical"]
        elif cur_lvl == "High":
            lvl_style = styles["BadgeHigh"]
        elif cur_lvl == "Medium":
            lvl_style = styles["BadgeMedium"]
        elif cur_lvl == "Low":
            lvl_style = styles["BadgeLow"]

        table_data.append(
            [
                Paragraph(f"<b>{r_ref}</b><br/>{title}", styles["TableCellBold"]),
                Paragraph(f"<b>Asset:</b> {asset}<br/><b>Threat:</b> {threat}", styles["TableCell"]),
                Paragraph(f"{inh_l} x {inh_i} = <b>{inh_s}</b>", styles["TableCell"]),
                Paragraph(f"{cur_l} x {cur_i} = <b>{cur_s}</b><br/>{cur_lvl}", lvl_style),
                Paragraph(f"{tar_l} x {tar_i} = <b>{tar_s}</b>", styles["TableCell"]),
                Paragraph(f"<b>{strat}</b><br/><font color='grey'>{owner}</font>", styles["TableCell"]),
            ]
        )

    col_widths = [115, 120, 65, 75, 65, 75]
    risk_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    risk_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(risk_table)
    elements.append(Spacer(1, 12))

    # Visual 5x5 Current Residual Risk Heatmap Matrix
    elements.append(Paragraph("Current Residual Risk Matrix (5×5 Likelihood × Impact)", styles["SubSectionHeading"]))
    heatmap_counts: Dict[Tuple[int, int], int] = {}
    unassessed_cnt = 0
    for r in risks:
        rl = r.get("residual_likelihood")
        ri = r.get("residual_impact")
        if isinstance(rl, int) and isinstance(ri, int) and 1 <= rl <= 5 and 1 <= ri <= 5:
            heatmap_counts[(rl, ri)] = heatmap_counts.get((rl, ri), 0) + 1
        else:
            unassessed_cnt += 1

    matrix_rows: List[List[Any]] = []
    matrix_styles: List[Tuple[Any, ...]] = [
        ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_WHITE),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for row_idx, lk in enumerate([5, 4, 3, 2, 1]):
        row_cells = [Paragraph(f"<b>L{lk}</b>", styles["TableCellBold"])]
        matrix_styles.append(("BACKGROUND", (0, row_idx), (0, row_idx), COLOR_HEADER_BG))
        for col_idx, imp in enumerate([1, 2, 3, 4, 5], start=1):
            score = lk * imp
            cnt = heatmap_counts.get((lk, imp), 0)
            if score >= 20:
                bg = colors.HexColor("#FEE2E2")
                fg = "#991B1B"
            elif score >= 12:
                bg = colors.HexColor("#FFEDD5")
                fg = "#9A3412"
            elif score >= 6:
                bg = colors.HexColor("#FEF3C7")
                fg = "#92400E"
            else:
                bg = colors.HexColor("#DCFCE7")
                fg = "#166534"
            cell_txt = f"<b><font color='{fg}'>{cnt}</font></b><br/><font size='6.5' color='#4B5563'>({score})</font>" if cnt > 0 else f"<font size='6.5' color='#6B7280'>{score}</font>"
            row_cells.append(Paragraph(cell_txt, styles["TableCell"]))
            matrix_styles.append(("BACKGROUND", (col_idx, row_idx), (col_idx, row_idx), bg))
        matrix_rows.append(row_cells)

    # Bottom Impact axis header row
    axis_row = [Paragraph("<b>L \\ I</b>", styles["TableCellBold"])] + [
        Paragraph(f"<b>I{imp}</b>", styles["TableCellBold"]) for imp in [1, 2, 3, 4, 5]
    ]
    matrix_rows.append(axis_row)
    matrix_styles.append(("BACKGROUND", (0, 5), (-1, 5), COLOR_HEADER_BG))

    hm_table = Table(matrix_rows, colWidths=[50, 72, 72, 72, 72, 72])
    hm_table.setStyle(TableStyle(matrix_styles))
    elements.append(hm_table)
    elements.append(
        Paragraph(
            f"Thresholds (project-defined): Low (1–5) | Medium (6–11) | High (12–19) | Critical (20–25). "
            f"Unassessed residual risks excluded from matrix: <b>{unassessed_cnt}</b>.",
            styles["BodyMuted"],
        )
    )
    elements.append(Spacer(1, 14))

    return elements


def build_remediation_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render Corrective Action tracking, root causes, and verification ledgers."""
    elements: List[Any] = []
    elements.extend(build_section_header("5. Corrective Actions and Remediation Tracker", styles))

    remediations = snapshot.get("remediations", [])
    if not remediations:
        elements.append(Paragraph("No corrective actions have been catalogued for this assessment.", styles["BodyMuted"]))
        elements.append(Spacer(1, 14))
        return elements

    elements.append(
        Paragraph(
            "In compliance with ISO/IEC 27001:2022 Clause 10.2, corrective actions address root causes to prevent recurrence. "
            "Formal closure requires independent verification confirming effective control operation.",
            styles["Body"],
        )
    )
    elements.append(Spacer(1, 8))

    table_data = [
        [
            Paragraph("<b>Ref & Title</b>", styles["TableHeader"]),
            Paragraph("<b>Owner & Priority</b>", styles["TableHeader"]),
            Paragraph("<b>Target Date & Progress</b>", styles["TableHeader"]),
            Paragraph("<b>Root Cause & Corrective Action</b>", styles["TableHeader"]),
            Paragraph("<b>Status & Verification</b>", styles["TableHeader"]),
        ]
    ]

    for rem in remediations:
        act_ref = rem.get("remediation_identifier", "")
        title = rem.get("action_title", "")
        owner = rem.get("action_owner", "Unassigned")
        prio = rem.get("action_priority", "Medium")
        t_date = rem.get("target_date", "")
        prog = rem.get("progress_percentage", 0)
        st = rem.get("status", "Open")
        rc = rem.get("root_cause") or "Root cause under investigation."
        lt_act = rem.get("long_term_corrective_action") or rem.get("action_description") or ""

        # Latest verification
        verifs = rem.get("verifications", [])
        v_res = "Not Verified"
        if verifs:
            latest_v = verifs[0]
            v_res = f"{latest_v.get('verification_result')} ({latest_v.get('verification_date')})"

        table_data.append(
            [
                Paragraph(f"<b>{act_ref}</b><br/>{title}", styles["TableCellBold"]),
                Paragraph(f"<b>{owner}</b><br/>Priority: {prio}", styles["TableCell"]),
                Paragraph(f"Target: {t_date}<br/>Progress: <b>{prog}%</b>", styles["TableCell"]),
                Paragraph(f"<b>Root Cause:</b> {rc}<br/><b>Action:</b> {lt_act}", styles["TableCell"]),
                Paragraph(f"<b>{st}</b><br/><font color='grey'>{v_res}</font>", styles["TableCell"]),
            ]
        )

    col_widths = [105, 95, 90, 135, 90]
    rem_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    rem_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(rem_table)
    elements.append(Spacer(1, 14))

    return elements


def build_evidence_index_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render the evidence repository index with SHA-256 integrity metadata."""
    elements: List[Any] = []
    elements.extend(build_section_header("6. Audit Evidence Index & Cryptographic Verification", styles))

    evidence = snapshot.get("evidence", [])
    if not evidence:
        elements.append(Paragraph("No evidence files have been registered for this assessment.", styles["BodyMuted"]))
        elements.append(Spacer(1, 14))
        return elements

    elements.append(
        Paragraph(
            "Every catalogued audit artifact undergoes SHA-256 cryptographic hash validation upon ingestion. "
            "Local file system paths are strictly excluded to protect storage isolation.",
            styles["Body"],
        )
    )
    elements.append(Spacer(1, 8))

    table_data = [
        [
            Paragraph("<b>Ref & Title</b>", styles["TableHeader"]),
            Paragraph("<b>Original Filename</b>", styles["TableHeader"]),
            Paragraph("<b>Type & Source</b>", styles["TableHeader"]),
            Paragraph("<b>Review Status</b>", styles["TableHeader"]),
            Paragraph("<b>SHA-256 Hash Digest</b>", styles["TableHeader"]),
        ]
    ]

    for ev in evidence:
        ev_ref = ev.get("evidence_identifier", "")
        title = ev.get("title", "")
        fn = ev.get("file_name", "")
        e_type = ev.get("evidence_type", "")
        dept = ev.get("source_department") or "Unspecified"
        st = ev.get("review_status", "Pending Review")
        h = ev.get("sha256_hash", "")
        h_trunc = f"{h[:16]}...{h[-8:]}" if len(h) >= 24 else h

        st_style = styles["TableCell"]
        if st == "Accepted":
            st_style = styles["BadgeLow"]
        elif st == "Rejected":
            st_style = styles["BadgeHigh"]
        elif st == "Needs Clarification":
            st_style = styles["BadgeMedium"]

        table_data.append(
            [
                Paragraph(f"<b>{ev_ref}</b><br/>{title}", styles["TableCellBold"]),
                Paragraph(fn, styles["TableCell"]),
                Paragraph(f"<b>{e_type}</b><br/><font color='grey'>{dept}</font>", styles["TableCell"]),
                Paragraph(st, st_style),
                Paragraph(f"<font face='Courier' size=6.5>{h_trunc}</font>", styles["TableCell"]),
            ]
        )

    col_widths = [115, 120, 100, 80, 100]
    ev_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    ev_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(ev_table)
    elements.append(Spacer(1, 14))

    return elements


def build_working_papers_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render formal control testing working papers (Appendix B)."""
    elements: List[Any] = []
    elements.extend(build_section_header("7. Assessment Working Papers & Control Testing Records", styles))

    tests = snapshot.get("control_tests", [])
    if not tests:
        elements.append(Paragraph("No formal control testing records have been recorded.", styles["BodyMuted"]))
        elements.append(Spacer(1, 14))
        return elements

    elements.append(
        Paragraph(
            "Working papers record audit sampling, testing procedures, expected benchmarks, "
            "and factual results establishing the empirical basis for control ratings and gap findings.",
            styles["Body"],
        )
    )
    elements.append(Spacer(1, 8))

    table_data = [
        [
            Paragraph("<b>Test Ref & Type</b>", styles["TableHeader"]),
            Paragraph("<b>Control Ref & Title</b>", styles["TableHeader"]),
            Paragraph("<b>Testing Procedure & Sample</b>", styles["TableHeader"]),
            Paragraph("<b>Observed Result</b>", styles["TableHeader"]),
            Paragraph("<b>Conclusion</b>", styles["TableHeader"]),
        ]
    ]

    for t in tests:
        t_ref = t.get("test_reference", "")
        t_type = t.get("test_type", "")
        c_ref = t.get("control_identifier", "")
        c_title = t.get("control_title", "")
        proc = t.get("testing_procedure", "")
        sample = t.get("sample_examined") or "N/A"
        obs = t.get("observed_result", "")
        conc = t.get("conclusion", "Not tested")

        conc_style = styles["TableCellBold"]
        if conc == "Pass":
            conc_style = styles["BadgeLow"]
        elif conc == "Fail":
            conc_style = styles["BadgeHigh"]
        elif conc == "Inconclusive":
            conc_style = styles["BadgeMedium"]

        table_data.append(
            [
                Paragraph(f"<b>{t_ref}</b><br/>{t_type}", styles["TableCellBold"]),
                Paragraph(f"<b>{c_ref}</b><br/>{c_title}", styles["TableCell"]),
                Paragraph(f"<b>Proc:</b> {proc}<br/><b>Sample:</b> {sample}", styles["TableCell"]),
                Paragraph(obs, styles["TableCell"]),
                Paragraph(conc, conc_style),
            ]
        )

    col_widths = [80, 115, 140, 120, 60]
    wp_table = Table(table_data, colWidths=col_widths, repeatRows=1)
    wp_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), COLOR_HEADER_BG),
                ("BOX", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [COLOR_WHITE, COLOR_BG_LIGHT]),
            ]
        )
    )
    elements.append(wp_table)
    elements.append(Spacer(1, 14))

    return elements


def build_limitations_section(snapshot: Dict[str, Any], styles: Dict[str, ParagraphStyle]) -> List[Any]:
    """Render formal assessment limitations and statutory disclaimers."""
    elements: List[Any] = []
    elements.extend(build_section_header("8. Assessment Limitations & Non-Accreditation Notice", styles))

    limitations = [
        "<b>Educational Simulation Boundary:</b> AuditSphere is designed solely as an educational and portfolio demonstration application. It does not provide certified conformity assessments or regulatory assurance.",
        "<b>Annex A Subset Scope:</b> This assessment evaluates a targeted educational selection of 20 Annex A controls. Clauses 4 through 10 of ISO/IEC 27001 (Context, Leadership, Planning, Support, Operation, Performance Evaluation, Improvement) are simulated within the application modules and must be independently audited for formal certification.",
        "<b>Non-Legal Admissibility:</b> SHA-256 cryptographic hashes verify file artifact integrity against local tampering; they do not constitute qualified electronic signatures under eIDAS or legal digital signature regimes.",
        "<b>Assessment Date Point-in-Time:</b> Findings, risks, and readiness ratings reflect the specific evidence and operational state observed during the recorded assessment window and do not guarantee ongoing future compliance.",
    ]

    for lim in limitations:
        elements.append(Paragraph(f"• {lim}", styles["Body"]))
        elements.append(Spacer(1, 4))

    elements.append(Spacer(1, 14))
    return elements


# =========================================================================
# Main Report Generation Dispatcher
# =========================================================================

def generate_pdf_report(
    snapshot: Dict[str, Any],
    report_type: str,
    report_title: str,
    report_version: str = "1.0",
    report_status: str = "Draft",
    prepared_by: str = "Lead Assessor",
    confidentiality: str = "Confidential",
    included_sections: Optional[List[str]] = None,
    accent_color: Optional[str] = None,
) -> bytes:
    """
    Assemble and render the specified report type into A4 PDF byte stream.
    Supports all 7 official report types, honors optional included_sections
    and accent_color settings, and applies a DRAFT watermark when status is Draft.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=40,
        rightMargin=40,
        topMargin=50,
        bottomMargin=50,
    )

    resolved_accent = _resolve_accent_color(
        accent_color or snapshot.get("settings", {}).get("default_accent_color")
    )
    styles = get_report_styles(accent_color=resolved_accent)
    story: List[Any] = []

    # Dedicated cover page for Complete Assessment and Executive Summary
    has_dedicated_cover = report_type in ("Complete Assessment Report", "Executive Summary Report")

    if has_dedicated_cover:
        story.extend(
            build_cover_page(
                snapshot=snapshot,
                report_type=report_type,
                report_title=report_title,
                report_version=report_version,
                report_status=report_status,
                prepared_by=prepared_by,
                confidentiality=confidentiality,
                styles=styles,
            )
        )
    else:
        # Compact header banner for focused reports
        story.extend(
            [
                Paragraph("AUDITSPHERE GRC PLATFORM", styles["SubSectionHeading"]),
                Paragraph(report_title, styles["CoverTitle"]),
                Paragraph(
                    f"Report Type: <b>{report_type}</b> | Version: <b>v{report_version}</b> | Status: <b>{report_status.upper()}</b> | Classification: <b>{confidentiality.upper()}</b>",
                    styles["BodyMuted"],
                ),
                HRFlowable(width="100%", thickness=2, color=resolved_accent, spaceBefore=4, spaceAfter=14),
            ]
        )

    def _want(section_key: str) -> bool:
        if not included_sections:
            return True
        return section_key in included_sections

    # Route content based on report type and optional included_sections
    if report_type == "Executive Summary Report":
        if _want("Executive Summary"):
            story.extend(build_executive_summary_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "ISMS Gap Assessment Report":
        if _want("Executive Summary"):
            story.extend(build_executive_summary_section(snapshot, styles))
        if _want("Control Assessments"):
            story.extend(build_control_assessment_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "Audit Findings Report":
        if _want("Audit Findings"):
            story.extend(build_findings_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "Risk Register Report":
        if _want("Risk Register"):
            story.extend(build_risk_register_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "Remediation Status Report":
        if _want("Remediation Tracker"):
            story.extend(build_remediation_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "Evidence Index":
        if _want("Evidence Index"):
            story.extend(build_evidence_index_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    elif report_type == "Complete Assessment Report":
        # Comprehensive 8-section complete report (toggled by included_sections if provided)
        if _want("Executive Summary"):
            story.extend(build_executive_summary_section(snapshot, styles))
        if _want("Control Assessments"):
            story.extend(build_control_assessment_section(snapshot, styles))
        if _want("Audit Findings"):
            story.extend(build_findings_section(snapshot, styles))
        if _want("Risk Register"):
            story.extend(build_risk_register_section(snapshot, styles))
        if _want("Remediation Tracker"):
            story.extend(build_remediation_section(snapshot, styles))
        if _want("Evidence Index"):
            story.extend(build_evidence_index_section(snapshot, styles))
        if _want("Working Papers"):
            story.extend(build_working_papers_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    else:
        # Fallback to executive summary
        story.extend(build_executive_summary_section(snapshot, styles))
        story.extend(build_limitations_section(snapshot, styles))

    # Build canvas with custom headers and page numbering
    def canvas_factory(*args: Any, **kwargs: Any) -> NumberedCanvas:
        c = NumberedCanvas(*args, **kwargs)
        c.confidentiality = confidentiality
        c.assessment_title = snapshot.get("assessment", {}).get("title", "AuditSphere Assessment")
        c.has_dedicated_cover = has_dedicated_cover
        c.report_status = report_status
        return c

    doc.build(story, canvasmaker=canvas_factory)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
