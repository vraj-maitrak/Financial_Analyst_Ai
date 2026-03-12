"""
PDF Report Generator
====================
Generates a beautiful, professional PDF executive report from a session's
dashboard data. Uses reportlab with a custom layout — no external fonts
required (uses Helvetica family which is built-in to reportlab).

Exported report includes:
  • Cover page with company branding, report date, file list
  • Executive Summary
  • KPI Cards table
  • Key Findings
  • Risks & Opportunities
  • Recommendations
  • Charts as embedded SVG-derived PNG images (rendered from chart_specs)
  • Footer with page numbers
"""

from __future__ import annotations

import io
import math
import colorsys
from datetime import datetime
from typing import List, Dict, Any, Optional

# ── reportlab imports ──────────────────────────────────────────
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm, mm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
        HRFlowable, PageBreak, KeepTogether
    )
    from reportlab.graphics.shapes import Drawing, Rect, String, Line, Wedge, Group
    from reportlab.graphics import renderPDF
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.piecharts import Pie
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


# ── Colour palette ─────────────────────────────────────────────
BRAND_VIOLET   = colors.HexColor("#7c3aed")
BRAND_BLUE     = colors.HexColor("#2563eb")
BRAND_GREEN    = colors.HexColor("#16a34a")
BRAND_AMBER    = colors.HexColor("#d97706")
BRAND_RED      = colors.HexColor("#dc2626")
BRAND_LIGHT    = colors.HexColor("#f5f3ff")
TEXT_DARK      = colors.HexColor("#1e1b4b")
TEXT_MUTED     = colors.HexColor("#6b7280")
BG_SECTION     = colors.HexColor("#f8fafc")
BORDER_COLOR   = colors.HexColor("#e2e8f0")

CHART_PALETTE  = [
    colors.HexColor("#7c3aed"), colors.HexColor("#2563eb"),
    colors.HexColor("#16a34a"), colors.HexColor("#ea580c"),
    colors.HexColor("#dc2626"), colors.HexColor("#0d9488"),
    colors.HexColor("#8b5cf6"), colors.HexColor("#0891b2"),
]

PAGE_W, PAGE_H = A4
MARGIN = 2 * cm


def _styles():
    base = getSampleStyleSheet()

    def add(name, **kw):
        if name not in base:
            base.add(ParagraphStyle(name=name, **kw))
        return base[name]

    cover_title = add("CoverTitle",
        fontName="Helvetica-Bold", fontSize=28, textColor=BRAND_VIOLET,
        spaceAfter=6, alignment=TA_CENTER, leading=34)
    cover_sub = add("CoverSub",
        fontName="Helvetica", fontSize=13, textColor=TEXT_MUTED,
        spaceAfter=4, alignment=TA_CENTER)
    cover_date = add("CoverDate",
        fontName="Helvetica", fontSize=10, textColor=TEXT_MUTED,
        spaceAfter=2, alignment=TA_CENTER)

    section_h = add("SectionH",
        fontName="Helvetica-Bold", fontSize=13, textColor=BRAND_VIOLET,
        spaceBefore=14, spaceAfter=6, leading=16,
        borderPad=4)
    body_p = add("BodyP",
        fontName="Helvetica", fontSize=9.5, textColor=TEXT_DARK,
        spaceAfter=3, leading=14, alignment=TA_JUSTIFY)
    bullet_p = add("BulletP",
        fontName="Helvetica", fontSize=9, textColor=TEXT_DARK,
        spaceAfter=2, leading=13, leftIndent=12, bulletIndent=0)
    kpi_label = add("KPILabel",
        fontName="Helvetica-Bold", fontSize=9, textColor=TEXT_MUTED,
        alignment=TA_CENTER, spaceAfter=1)
    kpi_value = add("KPIValue",
        fontName="Helvetica-Bold", fontSize=17, textColor=BRAND_VIOLET,
        alignment=TA_CENTER, spaceAfter=1)
    kpi_sub = add("KPISub",
        fontName="Helvetica", fontSize=7.5, textColor=TEXT_MUTED,
        alignment=TA_CENTER)
    risk_positive = add("RiskPos",
        fontName="Helvetica", fontSize=9, textColor=BRAND_GREEN,
        spaceAfter=2, leading=13, leftIndent=10)
    risk_negative = add("RiskNeg",
        fontName="Helvetica", fontSize=9, textColor=BRAND_RED,
        spaceAfter=2, leading=13, leftIndent=10)
    footer_style = add("FooterStyle",
        fontName="Helvetica", fontSize=7.5, textColor=TEXT_MUTED,
        alignment=TA_CENTER)

    return base


# ── Header / Footer callback ──────────────────────────────────

def _make_page_callback(report_title: str, total_pages_holder: list):
    def _on_page(canvas, doc):
        canvas.saveState()
        w, h = A4
        # Header gradient bar
        canvas.setFillColor(BRAND_VIOLET)
        canvas.rect(0, h - 18 * mm, w, 18 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(MARGIN, h - 12 * mm, report_title)
        canvas.setFont("Helvetica", 9)
        canvas.drawRightString(w - MARGIN, h - 12 * mm,
                               f"Page {doc.page}")

        # Footer
        canvas.setFillColor(BORDER_COLOR)
        canvas.rect(0, 0, w, 10 * mm, fill=1, stroke=0)
        canvas.setFillColor(TEXT_MUTED)
        canvas.setFont("Helvetica", 7.5)
        canvas.drawCentredString(w / 2, 3.5 * mm,
            f"Generated by Financial Analyst AI  •  {datetime.now().strftime('%d %b %Y %H:%M')}"
            f"  •  Confidential")
        canvas.restoreState()
    return _on_page


# ── Chart renderers ───────────────────────────────────────────

def _make_bar_chart(items: List[Dict], width: float = 12 * cm, height: float = 6 * cm) -> Optional[Drawing]:
    """Horizontal bar chart from breakdown items."""
    if not items:
        return None
    try:
        d = Drawing(width, height)
        n = min(len(items), 10)
        bar_h = min(height / (n + 2), 18)
        y_start = height - bar_h
        max_val = max(it["value"] for it in items[:n]) or 1
        max_bar_w = width - 4 * cm

        for i, item in enumerate(items[:n]):
            y = y_start - i * (bar_h + 3)
            val = item["value"]
            bw = (val / max_val) * max_bar_w
            color = CHART_PALETTE[i % len(CHART_PALETTE)]

            # Background track
            d.add(Rect(3.2 * cm, y, max_bar_w, bar_h - 2,
                       fillColor=colors.HexColor("#f1f5f9"), strokeColor=None))
            # Bar fill
            d.add(Rect(3.2 * cm, y, bw, bar_h - 2,
                       fillColor=color, strokeColor=None))
            # Category label
            d.add(String(0, y + (bar_h - 4) / 2,
                         str(item["category"])[:22],
                         fontName="Helvetica", fontSize=7.5,
                         fillColor=TEXT_DARK))
            # Value label
            d.add(String(3.2 * cm + bw + 3, y + (bar_h - 4) / 2,
                         str(item.get("formatted", f"{val:.0f}")),
                         fontName="Helvetica-Bold", fontSize=7.5,
                         fillColor=color))
        return d
    except Exception:
        return None


def _make_pie_chart(items: List[Dict], width: float = 10 * cm, height: float = 7 * cm) -> Optional[Drawing]:
    """Pie chart from breakdown items."""
    if not items or len(items) < 2:
        return None
    try:
        d = Drawing(width, height)
        pie = Pie()
        pie.x = int(width * 0.28)
        pie.y = int(height * 0.07)
        pie.width = int(height * 0.82)
        pie.height = int(height * 0.82)
        values_list = [max(it["value"], 0.001) for it in items[:8]]
        pie.data = values_list
        pie.labels = None
        for i in range(len(values_list)):
            pie.slices[i].fillColor = CHART_PALETTE[i % len(CHART_PALETTE)]
            pie.slices[i].strokeColor = colors.white
            pie.slices[i].strokeWidth = 1.5
        d.add(pie)

        # Legend
        lx = int(width * 0.70)
        for i, item in enumerate(items[:8]):
            ly = int(height * 0.85) - i * 13
            d.add(Rect(lx, ly, 8, 8,
                       fillColor=CHART_PALETTE[i % len(CHART_PALETTE)],
                       strokeColor=None))
            label = f"{str(item['category'])[:16]} ({item.get('percentage','?')}%)"
            d.add(String(lx + 11, ly + 1, label,
                         fontName="Helvetica", fontSize=6.8,
                         fillColor=TEXT_DARK))
        return d
    except Exception:
        return None


# ── KPI card table ────────────────────────────────────────────

def _kpi_table(kpis: List[Dict], styles) -> Table:
    COLS = 3
    rows = []
    row = []
    for i, kpi in enumerate(kpis):
        icon = kpi.get("icon", "")
        label_text = f"{icon} {kpi.get('label', '')}"
        value_text = kpi.get("value", "—")
        sub_text   = kpi.get("sublabel", "") or kpi.get("source", "")

        cell_content = [
            Paragraph(label_text, styles["KPILabel"]),
            Paragraph(value_text, styles["KPIValue"]),
            Spacer(1, 2),
            Paragraph(sub_text[:50], styles["KPISub"]),
        ]
        row.append(cell_content)
        if len(row) == COLS:
            rows.append(row)
            row = []
    if row:
        while len(row) < COLS:
            row.append(Spacer(1, 1))
        rows.append(row)

    col_w = (PAGE_W - 2 * MARGIN) / COLS
    t = Table(rows, colWidths=[col_w] * COLS, repeatRows=0)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_LIGHT),
        ("GRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROUNDEDCORNERS", [4]),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    return t


# ── Main export function ───────────────────────────────────────

def generate_pdf_report(
    dashboard: Dict[str, Any],
    top_kpis: List[Dict],
    session_files: List[Dict],
    session_id: str = "",
) -> bytes:
    """
    Build and return a PDF report as raw bytes.

    Parameters
    ----------
    dashboard     : the 'dashboard' dict from the /analyze response
    top_kpis      : the 'top_kpis' list from the /analyze response
    session_files : list of {filename, row_count, columns} from session
    session_id    : session identifier (shown in the report footer)
    """
    if not REPORTLAB_AVAILABLE:
        raise ImportError(
            "reportlab is not installed. Run: pip install reportlab"
        )

    buf = io.BytesIO()
    report_title = "Financial Analysis Report"
    styles = _styles()
    total_pages = [0]

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=2.6 * cm,
        bottomMargin=1.6 * cm,
        title=report_title,
        author="Financial Analyst AI",
    )

    page_cb = _make_page_callback(report_title, total_pages)
    story: List = []

    # ── 1. COVER PAGE ─────────────────────────────────────────
    story.append(Spacer(1, 3 * cm))
    story.append(Paragraph("📊 Financial Analysis Report", styles["CoverTitle"]))
    story.append(Spacer(1, 6 * mm))

    now = datetime.now().strftime("%d %B %Y, %H:%M")
    story.append(Paragraph(f"Generated: {now}", styles["CoverDate"]))
    if session_id:
        story.append(Paragraph(f"Session: {session_id[:16]}...", styles["CoverDate"]))

    story.append(Spacer(1, 10 * mm))

    # Files uploaded
    if session_files:
        story.append(Paragraph("Files Analysed", styles["SectionH"]))
        file_rows = [["#", "Filename", "Rows", "Columns"]]
        for i, f in enumerate(session_files, 1):
            file_rows.append([
                str(i),
                str(f.get("filename", ""))[:55],
                str(f.get("row_count", "—")),
                str(len(f.get("columns", []))),
            ])
        ft = Table(file_rows,
                   colWidths=[1*cm, 9*cm, 2*cm, 2*cm])
        ft.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_VIOLET),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.4, BORDER_COLOR),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, BG_SECTION]),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(ft)

    story.append(PageBreak())

    # ── 2. EXECUTIVE SUMMARY ──────────────────────────────────
    exec_overview = dashboard.get("executive_overview", "")
    if exec_overview:
        story.append(Paragraph("Executive Summary", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        story.append(Paragraph(exec_overview, styles["BodyP"]))
        story.append(Spacer(1, 6 * mm))

    # ── 3. KPI CARDS ─────────────────────────────────────────
    kpis_to_show = dashboard.get("auto_kpis", top_kpis or [])
    if kpis_to_show:
        story.append(Paragraph("Key Performance Indicators", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        story.append(_kpi_table(kpis_to_show, styles))
        story.append(Spacer(1, 8 * mm))

    # ── 4. KEY FINDINGS ──────────────────────────────────────
    key_findings = dashboard.get("key_findings", [])
    if key_findings:
        story.append(Paragraph("Key Findings", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        for finding in key_findings:
            bullet_text = f"• {finding}"
            story.append(Paragraph(bullet_text, styles["BulletP"]))
        story.append(Spacer(1, 6 * mm))

    # ── 5. CHARTS ─────────────────────────────────────────────
    chart_specs = dashboard.get("chart_specs", [])
    rendered_charts = 0

    for spec in chart_specs:
        ctype = spec.get("type", "")
        data  = spec.get("data", {})
        title = spec.get("title", "Chart")

        if ctype == "text_note":
            story.append(Paragraph(f"ℹ️ {title}", styles["SectionH"]))
            story.append(Paragraph(data.get("message", ""), styles["BodyP"]))
            continue

        breakdown = data.get("breakdown", [])
        if not breakdown:
            continue

        hint = data.get("chart_hint", "bar")
        d = None
        if hint == "pie" and len(breakdown) <= 8:
            d = _make_pie_chart(breakdown)
        else:
            d = _make_bar_chart(breakdown)

        if d:
            story.append(KeepTogether([
                Paragraph(title, styles["SectionH"]),
                HRFlowable(width="100%", thickness=1,
                           color=BORDER_COLOR, spaceAfter=4),
                d,
                Spacer(1, 6 * mm),
            ]))
            rendered_charts += 1

    # ── 6. RISKS & OPPORTUNITIES ─────────────────────────────
    risks = dashboard.get("risks_opportunities", [])
    if risks:
        story.append(Paragraph("Risks & Opportunities", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        for item in risks:
            is_pos = any(k in item.lower() for k in
                         ["opportunity", "✅", "strong", "positive"])
            sty = "RiskPos" if is_pos else "RiskNeg"
            story.append(Paragraph(f"• {item}", styles[sty]))
        story.append(Spacer(1, 6 * mm))

    # ── 7. RECOMMENDATIONS ────────────────────────────────────
    recs = dashboard.get("recommendations", [])
    if recs:
        story.append(Paragraph("Recommendations", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        rec_data = [[Paragraph(f"<b>{i}.</b>", styles["BodyP"]),
                     Paragraph(r, styles["BodyP"])]
                    for i, r in enumerate(recs, 1)]
        rt = Table(rec_data, colWidths=[0.7 * cm, PAGE_W - 2 * MARGIN - 0.7 * cm])
        rt.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, BG_SECTION]),
        ]))
        story.append(rt)
        story.append(Spacer(1, 6 * mm))

    # ── 8. OBSERVATIONS ───────────────────────────────────────
    obs = dashboard.get("observations", [])
    if obs:
        story.append(Paragraph("Observations", styles["SectionH"]))
        story.append(HRFlowable(width="100%", thickness=1.5,
                                color=BRAND_VIOLET, spaceAfter=6))
        for o in obs:
            story.append(Paragraph(f"• {o}", styles["BulletP"]))

    # ── Build ─────────────────────────────────────────────────
    doc.build(story, onFirstPage=page_cb, onLaterPages=page_cb)
    return buf.getvalue()


def is_available() -> bool:
    return REPORTLAB_AVAILABLE
