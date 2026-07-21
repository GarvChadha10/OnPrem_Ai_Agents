"""
PDF Renderer — Enterprise Corp
Uses ReportLab Platypus (BaseDocTemplate + PageTemplate) to produce
professional, consistently formatted PDFs with:
  - Branded header on every page
  - Footer with page number + date on every page
  - Generous margins (72pt = 1 inch)
  - Clean typography (DejaVu Sans)
  - Markdown stripping for policy content
"""
import os
import re
import uuid
import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer,
    Table, TableStyle, HRFlowable, KeepTogether
)
from reportlab.platypus.frames import Frame

# ── Fonts ─────────────────────────────────────────────────────────────────────
_font_dir = os.path.join(os.path.dirname(__file__), "fonts")
pdfmetrics.registerFont(TTFont("DV", os.path.join(_font_dir, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DV-B", os.path.join(_font_dir, "DejaVuSans-Bold.ttf")))

# ── Brand colours ─────────────────────────────────────────────────────────────
BRAND_BLUE   = colors.HexColor("#1E3A5F")   # deep navy — header bar
BRAND_ACCENT = colors.HexColor("#2563EB")   # cobalt    — section titles
LIGHT_GRAY   = colors.HexColor("#F3F4F6")   # row fill
MID_GRAY     = colors.HexColor("#D1D5DB")   # borders
TEXT_DARK    = colors.HexColor("#111827")
TEXT_MUTED   = colors.HexColor("#6B7280")

# ── Page geometry ─────────────────────────────────────────────────────────────
PAGE_W, PAGE_H = A4
MARGIN_L = MARGIN_R = 1.8 * cm
MARGIN_T = 2.5 * cm   # below header bar
MARGIN_B = 2.0 * cm   # above footer bar
HEADER_H = 1.4 * cm
FOOTER_H = 0.8 * cm


# ── Markdown stripper ─────────────────────────────────────────────────────────
_MD_HEADING   = re.compile(r'^#{1,6}\s*', re.MULTILINE)
_MD_BOLD      = re.compile(r'\*\*(.*?)\*\*')
_MD_ITALIC    = re.compile(r'\*(.*?)\*')
_MD_LINK      = re.compile(r'\[(.*?)\]\(.*?\)')
_MD_CODE      = re.compile(r'`(.*?)`')
_MD_HR        = re.compile(r'^[-*_]{3,}\s*$', re.MULTILINE)
_MD_BRACKET   = re.compile(r'^\[.*?\]\s*', re.MULTILINE)   # e.g. [Source Doc]
_MD_HASH_ONLY = re.compile(r'^#+\s*$', re.MULTILINE)

def _strip_markdown(text: str) -> str:
    text = _MD_BRACKET.sub('', text)
    text = _MD_HEADING.sub('', text)
    text = _MD_BOLD.sub(r'\1', text)
    text = _MD_ITALIC.sub(r'\1', text)
    text = _MD_LINK.sub(r'\1', text)
    text = _MD_CODE.sub(r'\1', text)
    text = _MD_HR.sub('', text)
    text = _MD_HASH_ONLY.sub('', text)
    # collapse multiple blank lines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


# ── Style catalogue ────────────────────────────────────────────────────────────
def _styles():
    s = getSampleStyleSheet()
    def ps(name, **kw):
        return ParagraphStyle(name, **kw)

    return {
        "doc_title":   ps("doc_title",   fontName="DV-B", fontSize=22, textColor=colors.white,    leading=26),
        "doc_sub":     ps("doc_sub",     fontName="DV",   fontSize=10, textColor=colors.HexColor("#BFD4F2"), leading=14),
        "section":     ps("section",     fontName="DV-B", fontSize=13, textColor=BRAND_ACCENT,    leading=18, spaceBefore=12, spaceAfter=4),
        "body":        ps("body",        fontName="DV",   fontSize=10, textColor=TEXT_DARK,       leading=15, spaceBefore=4, spaceAfter=4),
        "body_small":  ps("body_small",  fontName="DV",   fontSize=9,  textColor=TEXT_MUTED,      leading=13),
        "label":       ps("label",       fontName="DV-B", fontSize=10, textColor=TEXT_DARK,       leading=14),
        "value":       ps("value",       fontName="DV",   fontSize=10, textColor=TEXT_DARK,       leading=14),
        "footer_txt":  ps("footer_txt",  fontName="DV",   fontSize=8,  textColor=TEXT_MUTED,      leading=10),
        "bullet":      ps("bullet",      fontName="DV",   fontSize=10, textColor=TEXT_DARK,       leading=15, leftIndent=12, bulletIndent=0, spaceBefore=2),
        "amount_bold": ps("amount_bold", fontName="DV-B", fontSize=11, textColor=TEXT_DARK,       leading=15),
    }


# ── Header / Footer canvas callbacks ──────────────────────────────────────────
def _make_page_frame(doc, label: str, source: str = "", generated: str = ""):
    """Returns the onPage callback — draws header + footer on every page."""

    def draw(canvas, doc):
        canvas.saveState()
        now_str = generated or datetime.datetime.now().strftime("%d %b %Y")

        # ── Header bar ────────────────────────────────────────────────
        canvas.setFillColor(BRAND_BLUE)
        canvas.rect(0, PAGE_H - HEADER_H - 5*mm, PAGE_W, HEADER_H + 5*mm, fill=1, stroke=0)

        canvas.setFont("DV-B", 14)
        canvas.setFillColor(colors.white)
        canvas.drawString(MARGIN_L, PAGE_H - HEADER_H + 1*mm, "Enterprise Corp")

        canvas.setFont("DV", 10)
        canvas.setFillColor(colors.HexColor("#BFD4F2"))
        canvas.drawString(MARGIN_L, PAGE_H - HEADER_H - 4*mm, label)

        # right side — date
        canvas.setFont("DV", 9)
        canvas.setFillColor(colors.HexColor("#93B8E0"))
        canvas.drawRightString(PAGE_W - MARGIN_R, PAGE_H - HEADER_H + 1*mm, now_str)

        # ── Thin blue separator ────────────────────────────────────────
        canvas.setStrokeColor(BRAND_ACCENT)
        canvas.setLineWidth(1.5)
        canvas.line(MARGIN_L, PAGE_H - HEADER_H - 6*mm, PAGE_W - MARGIN_R, PAGE_H - HEADER_H - 6*mm)

        # ── Footer bar ────────────────────────────────────────────────
        canvas.setStrokeColor(MID_GRAY)
        canvas.setLineWidth(0.5)
        canvas.line(MARGIN_L, FOOTER_H + 4*mm, PAGE_W - MARGIN_R, FOOTER_H + 4*mm)

        canvas.setFont("DV", 8)
        canvas.setFillColor(TEXT_MUTED)
        canvas.drawString(MARGIN_L, FOOTER_H, f"Source: {source}" if source else "Enterprise Corp — Confidential")
        canvas.drawRightString(PAGE_W - MARGIN_R, FOOTER_H, f"Page {doc.page}")

        canvas.restoreState()

    return draw


# ── Document builder helper ────────────────────────────────────────────────────
def _build_doc(out_path: str, header_label: str, source: str = "", generated: str = "") -> BaseDocTemplate:
    margin_top = HEADER_H + 1.2 * cm  # clear the header bar
    margin_bot = FOOTER_H + 1.0 * cm  # clear the footer bar

    frame = Frame(
        MARGIN_L, margin_bot,
        PAGE_W - MARGIN_L - MARGIN_R,
        PAGE_H - margin_top - margin_bot,
        id="body_frame", showBoundary=0
    )

    on_page = _make_page_frame(None, header_label, source, generated)
    template = PageTemplate(id="main", frames=[frame], onPage=on_page)

    doc = BaseDocTemplate(
        out_path, pagesize=A4,
        leftMargin=MARGIN_L, rightMargin=MARGIN_R,
        topMargin=margin_top, bottomMargin=margin_bot,
    )
    doc.addPageTemplates([template])
    return doc


# ══════════════════════════════════════════════════════════════════════════════
# POLICY PDF
# ══════════════════════════════════════════════════════════════════════════════
def render_policy_pdf(structured_data: dict, output_dir: str) -> str:
    required = {"heading", "content", "source_doc"}
    missing  = required - set(structured_data)
    if missing:
        raise ValueError(f"Policy PDF missing keys: {missing}")

    file_id  = str(uuid.uuid4())
    out_path = os.path.join(output_dir, f"{file_id}.pdf")
    st       = _styles()
    doc      = _build_doc(out_path, "Policy Document", structured_data["source_doc"])

    story = []

    # Section title
    heading = _strip_markdown(structured_data["heading"])
    story.append(Spacer(1, 4*mm))
    story.append(Paragraph(heading, st["section"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=MID_GRAY, spaceAfter=6))

    # Body — strip markdown, split into paragraphs, detect numbered lists
    raw   = _strip_markdown(structured_data["content"])
    paras = [p.strip() for p in raw.split("\n") if p.strip()]

    for line in paras:
        # numbered list item (e.g. "1. Verbal warning")
        m = re.match(r'^(\d+)\.\s+(.*)', line)
        if m:
            story.append(Paragraph(f"<seq id='ol'/>.\u00a0{m.group(2)}", st["bullet"]))
        # dash / hyphen bullet
        elif re.match(r'^[-•]\s+', line):
            text = re.sub(r'^[-•]\s+', '', line)
            story.append(Paragraph(f"• \u00a0{text}", st["bullet"]))
        else:
            story.append(Paragraph(line, st["body"]))
        story.append(Spacer(1, 2*mm))

    doc.build(story)
    return out_path


# ══════════════════════════════════════════════════════════════════════════════
# PAYSLIP PDF
# ══════════════════════════════════════════════════════════════════════════════
def render_payslip_pdf(structured_data: dict, output_dir: str) -> str:
    required = {"full_name", "month", "gross_salary", "net_salary"}
    missing  = required - set(structured_data)
    if missing:
        raise ValueError(f"Payslip PDF missing keys: {missing}")

    file_id  = str(uuid.uuid4())
    out_path = os.path.join(output_dir, f"{file_id}.pdf")
    st       = _styles()
    month    = f"{structured_data.get('month', '')} {structured_data.get('year', '')}".strip()
    doc      = _build_doc(out_path, f"Payslip — {month}")

    def currency(v):
        try:    return f"\u20b9{float(v):,.2f}"
        except: return str(v)

    story = []
    story.append(Spacer(1, 4*mm))

    # ── Title bar ─────────────────────────────────────────────────────────────
    title_data = [[
        Paragraph("<b>PAYSLIP</b>", ParagraphStyle("ps_title", fontName="DV-B", fontSize=18, textColor=BRAND_BLUE)),
        Paragraph(month, ParagraphStyle("ps_month", fontName="DV", fontSize=11, textColor=TEXT_MUTED, alignment=2))
    ]]
    title_tbl = Table(title_data, colWidths=[(PAGE_W - MARGIN_L - MARGIN_R) * 0.5] * 2)
    title_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "BOTTOM")]))
    story.append(title_tbl)
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_BLUE, spaceBefore=4, spaceAfter=6))

    # ── Employee info grid ────────────────────────────────────────────────────
    acct = f"XXXX-XXXX-{structured_data.get('bank_account_last4', '????')}"
    info = [
        [Paragraph("<b>Name</b>",        st["label"]), Paragraph(structured_data.get("full_name",   "—"), st["value"]),
         Paragraph("<b>Account</b>",     st["label"]), Paragraph(acct, st["value"])],
        [Paragraph("<b>Designation</b>", st["label"]), Paragraph(structured_data.get("designation", "—"), st["value"]),
         Paragraph("<b>Department</b>",  st["label"]), Paragraph(structured_data.get("department",  "—"), st["value"])],
    ]
    col_w = (PAGE_W - MARGIN_L - MARGIN_R) / 4
    info_tbl = Table(info, colWidths=[col_w * 0.55, col_w * 0.95, col_w * 0.55, col_w * 0.95])
    info_tbl.setStyle(TableStyle([
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("BACKGROUND",    (0,0), (-1,-1), LIGHT_GRAY),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [LIGHT_GRAY, colors.white]),
        ("BOX",           (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID",     (0,0), (-1,-1), 0.5, MID_GRAY),
    ]))
    story.append(info_tbl)
    story.append(Spacer(1, 6*mm))

    # ── Earnings & Deductions side-by-side ────────────────────────────────────
    avail_w = PAGE_W - MARGIN_L - MARGIN_R
    col_w_e = avail_w * 0.52
    col_w_d = avail_w * 0.44
    gap_w   = avail_w * 0.04

    # Earnings table
    basic = structured_data.get("basic_salary", 0)
    allowances = structured_data.get("allowances", {})
    earnings_rows = [
        [Paragraph("<b>Earnings</b>", st["label"]), Paragraph("<b>Amount</b>", ParagraphStyle("ra", fontName="DV-B", fontSize=10, alignment=2))],
        [Paragraph("Basic Salary", st["body"]), Paragraph(currency(basic), ParagraphStyle("ra2", fontName="DV", fontSize=10, alignment=2))],
    ]
    for k, v in allowances.items():
        earnings_rows.append([
            Paragraph(k.replace("_", " ").title(), st["body"]),
            Paragraph(currency(v), ParagraphStyle("ra3", fontName="DV", fontSize=10, alignment=2))
        ])
    earn_tbl = Table(earnings_rows, colWidths=[col_w_e * 0.65, col_w_e * 0.35])
    earn_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0),  BRAND_BLUE),
        ("TEXTCOLOR",     (0,0), (-1,0),  colors.white),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [colors.white, LIGHT_GRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("RIGHTPADDING",  (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID",     (0,0), (-1,-1), 0.5, MID_GRAY),
    ]))

    # Deductions table
    deductions = structured_data.get("deductions", {})
    deduct_rows = [
        [Paragraph("<b>Deductions</b>", st["label"]), Paragraph("<b>Amount</b>", ParagraphStyle("ra4", fontName="DV-B", fontSize=10, alignment=2))],
    ]
    for k, v in deductions.items():
        deduct_rows.append([
            Paragraph(k.replace("_", " ").title(), st["body"]),
            Paragraph(currency(v), ParagraphStyle("ra5", fontName="DV", fontSize=10, alignment=2))
        ])
    ded_tbl = Table(deduct_rows, colWidths=[col_w_d * 0.65, col_w_d * 0.35])
    ded_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,0),  colors.HexColor("#DC2626")),
        ("TEXTCOLOR",     (0,0), (-1,0),  colors.white),
        ("ROWBACKGROUNDS",(0,1), (-1,-1), [colors.white, LIGHT_GRAY]),
        ("TOPPADDING",    (0,0), (-1,-1), 5),
        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
        ("LEFTPADDING",   (0,0), (-1,-1), 6),
        ("RIGHTPADDING",  (0,0), (-1,-1), 6),
        ("BOX",           (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID",     (0,0), (-1,-1), 0.5, MID_GRAY),
    ]))

    # Combine side-by-side via outer Table
    combined = Table(
        [[earn_tbl, Spacer(gap_w, 1), ded_tbl]],
        colWidths=[col_w_e, gap_w, col_w_d]
    )
    combined.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "TOP")]))
    story.append(combined)
    story.append(Spacer(1, 6*mm))

    # ── Totals band ───────────────────────────────────────────────────────────
    totals_data = [[
        Paragraph(f"<b>Gross Salary</b>", ParagraphStyle("tot", fontName="DV-B", fontSize=12, textColor=BRAND_BLUE)),
        Paragraph(currency(structured_data.get("gross_salary", 0)),
                  ParagraphStyle("tot2", fontName="DV-B", fontSize=12, textColor=BRAND_BLUE, alignment=2)),
        Paragraph(f"<b>Net Salary</b>", ParagraphStyle("tot3", fontName="DV-B", fontSize=13, textColor=colors.white)),
        Paragraph(currency(structured_data.get("net_salary", 0)),
                  ParagraphStyle("tot4", fontName="DV-B", fontSize=13, textColor=colors.white, alignment=2)),
    ]]
    hw = avail_w / 2
    tot_tbl = Table(totals_data, colWidths=[hw * 0.55, hw * 0.45, hw * 0.55, hw * 0.45])
    tot_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (1,0),  LIGHT_GRAY),
        ("BACKGROUND",    (2,0), (3,0),  BRAND_BLUE),
        ("TOPPADDING",    (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
        ("LEFTPADDING",   (0,0), (-1,-1), 10),
        ("RIGHTPADDING",  (0,0), (-1,-1), 10),
        ("BOX",           (0,0), (1,0),  0.5, MID_GRAY),
        ("BOX",           (2,0), (3,0),  0.5, BRAND_BLUE),
    ]))
    story.append(tot_tbl)
    story.append(Spacer(1, 8*mm))

    # ── Disclaimer ────────────────────────────────────────────────────────────
    story.append(Paragraph(
        "This is a computer-generated payslip. For queries, contact payroll@enterprise-corp.com",
        st["body_small"]
    ))

    doc.build(story)
    return out_path


# ══════════════════════════════════════════════════════════════════════════════
# LEAVE RECEIPT PDF
# ══════════════════════════════════════════════════════════════════════════════
def render_leave_receipt_pdf(structured_data: dict, output_dir: str) -> str:
    required = {"ticket_id", "employee_name", "leave_type", "days_requested", "status"}
    missing  = required - set(structured_data)
    if missing:
        raise ValueError(f"Leave receipt PDF missing keys: {missing}")

    file_id  = str(uuid.uuid4())
    out_path = os.path.join(output_dir, f"{file_id}.pdf")
    st       = _styles()
    doc      = _build_doc(out_path, "Leave Request Receipt")

    status   = str(structured_data.get("status", "")).strip()
    status_color = {
        "pending approval": colors.HexColor("#D97706"),
        "approved":         colors.HexColor("#059669"),
        "rejected":         colors.HexColor("#DC2626"),
    }.get(status.lower(), colors.HexColor("#6B7280"))

    story = []
    story.append(Spacer(1, 4*mm))

    # ── Title + status badge ───────────────────────────────────────────────────
    badge_style = ParagraphStyle("badge", fontName="DV-B", fontSize=10,
                                 textColor=colors.white, backColor=status_color,
                                 borderPadding=(3, 6, 3, 6))
    header_data = [[
        Paragraph("<b>Leave Request Receipt</b>",
                  ParagraphStyle("lr_h", fontName="DV-B", fontSize=16, textColor=BRAND_BLUE)),
        Paragraph(status.title(), badge_style)
    ]]
    header_tbl = Table(header_data, colWidths=[(PAGE_W - MARGIN_L - MARGIN_R) * 0.65,
                                               (PAGE_W - MARGIN_L - MARGIN_R) * 0.35])
    header_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("ALIGN", (1,0), (1,0), "RIGHT")]))
    story.append(header_tbl)
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_BLUE, spaceBefore=4, spaceAfter=8))

    # ── Details grid ──────────────────────────────────────────────────────────
    dates = (f"{structured_data.get('start_date', '—')} → {structured_data.get('end_date', '—')}"
             if structured_data.get('start_date') else structured_data.get('dates', '—'))

    rows = [
        ("Ticket ID",         structured_data.get("ticket_id", "—")),
        ("Employee Name",     structured_data.get("employee_name", "—")),
        ("Leave Type",        str(structured_data.get("leave_type", "—")).title()),
        ("Dates",             dates),
        ("Duration",          f"{structured_data.get('days_requested', '—')} working day(s)"),
        ("Reason",            structured_data.get("reason", "—")),
        ("Approving Manager", structured_data.get("manager_name", "—")),
    ]

    avail_w = PAGE_W - MARGIN_L - MARGIN_R
    detail_data = []
    for label, value in rows:
        detail_data.append([
            Paragraph(f"<b>{label}</b>", st["label"]),
            Paragraph(str(value), st["value"])
        ])

    detail_tbl = Table(detail_data, colWidths=[avail_w * 0.32, avail_w * 0.68])
    detail_tbl.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [LIGHT_GRAY, colors.white]),
        ("TOPPADDING",     (0,0), (-1,-1), 7),
        ("BOTTOMPADDING",  (0,0), (-1,-1), 7),
        ("LEFTPADDING",    (0,0), (-1,-1), 8),
        ("RIGHTPADDING",   (0,0), (-1,-1), 8),
        ("BOX",            (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID",      (0,0), (-1,-1), 0.5, MID_GRAY),
        ("VALIGN",         (0,0), (-1,-1), "TOP"),
    ]))
    story.append(detail_tbl)
    story.append(Spacer(1, 8*mm))

    story.append(Paragraph(
        "This is an auto-generated acknowledgement. Approval is subject to manager and HR review.",
        st["body_small"]
    ))

    doc.build(story)
    return out_path

# ══════════════════════════════════════════════════════════════════════════════
# TICKET RECEIPT PDF
# ══════════════════════════════════════════════════════════════════════════════
def render_ticket_receipt_pdf(structured_data: dict, output_dir: str) -> str:
    required = {"ticket_id", "type"}
    missing = required - set(structured_data)
    if missing:
        raise ValueError(f"Ticket receipt PDF missing keys: {missing}")

    file_id = str(uuid.uuid4())
    out_path = os.path.join(output_dir, f"{file_id}.pdf")
    st = _styles()
    
    is_access = structured_data.get("type") == "it_access_request_receipt"
    title = "IT Access Request Receipt" if is_access else "IT Ticket Receipt"
    doc = _build_doc(out_path, title)

    status = str(structured_data.get("status", "open")).strip()
    status_color = {
        "open": colors.HexColor("#3B82F6"),
        "in_progress": colors.HexColor("#D97706"),
        "resolved": colors.HexColor("#059669"),
        "dismissed": colors.HexColor("#6B7280"),
    }.get(status.lower(), colors.HexColor("#6B7280"))

    story = []
    story.append(Spacer(1, 4*mm))

    # Title + status badge
    badge_style = ParagraphStyle("badge", fontName="DV-B", fontSize=10, textColor=colors.white, backColor=status_color, borderPadding=(3, 6, 3, 6))
    header_data = [[
        Paragraph(f"<b>{title}</b>", ParagraphStyle("tr_h", fontName="DV-B", fontSize=16, textColor=BRAND_BLUE)),
        Paragraph(status.replace("_", " ").title(), badge_style)
    ]]
    header_tbl = Table(header_data, colWidths=[(PAGE_W - MARGIN_L - MARGIN_R) * 0.65, (PAGE_W - MARGIN_L - MARGIN_R) * 0.35])
    header_tbl.setStyle(TableStyle([("VALIGN", (0,0), (-1,-1), "MIDDLE"), ("ALIGN", (1,0), (1,0), "RIGHT")]))
    story.append(header_tbl)
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_BLUE, spaceBefore=4, spaceAfter=8))

    # Details grid
    if is_access:
        rows = [
            ("Ticket ID", structured_data.get("ticket_id", "—")),
            ("Access Type", str(structured_data.get("access_type", "—")).title()),
            ("System Name", structured_data.get("system_name", "—")),
            ("Justification", structured_data.get("justification", "—")),
            ("Urgency", str(structured_data.get("urgency", "—")).title()),
        ]
    else:
        rows = [
            ("Ticket ID", structured_data.get("ticket_id", "—")),
            ("Category", str(structured_data.get("category", "—")).title()),
            ("Issue Summary", structured_data.get("issue_summary", "—")),
            ("Severity", str(structured_data.get("severity", "—")).title()),
        ]

    avail_w = PAGE_W - MARGIN_L - MARGIN_R
    detail_data = []
    for label, value in rows:
        detail_data.append([
            Paragraph(f"<b>{label}</b>", st["label"]),
            Paragraph(str(value), st["value"])
        ])

    detail_tbl = Table(detail_data, colWidths=[avail_w * 0.32, avail_w * 0.68])
    detail_tbl.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [LIGHT_GRAY, colors.white]),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("BOX", (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID", (0,0), (-1,-1), 0.5, MID_GRAY),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(detail_tbl)
    story.append(Spacer(1, 8*mm))
    story.append(Paragraph("This is an auto-generated acknowledgement.", st["body_small"]))

    doc.build(story)
    return out_path


# ══════════════════════════════════════════════════════════════════════════════
# ASSET SUMMARY PDF
# ══════════════════════════════════════════════════════════════════════════════
def render_asset_summary_pdf(structured_data: dict, output_dir: str) -> str:
    required = {"full_name", "user_id"}
    missing = required - set(structured_data)
    if missing:
        raise ValueError(f"Asset Summary PDF missing keys: {missing}")

    file_id = str(uuid.uuid4())
    out_path = os.path.join(output_dir, f"{file_id}.pdf")
    st = _styles()
    doc = _build_doc(out_path, "IT Asset Summary")

    story = []
    story.append(Spacer(1, 4*mm))

    # Title
    story.append(Paragraph("<b>IT Asset Summary</b>", ParagraphStyle("as_h", fontName="DV-B", fontSize=18, textColor=BRAND_BLUE)))
    story.append(HRFlowable(width="100%", thickness=1.5, color=BRAND_BLUE, spaceBefore=4, spaceAfter=8))

    # Basic Info
    info_data = [
        [Paragraph("<b>Employee</b>", st["label"]), Paragraph(structured_data.get("full_name", "—"), st["value"])],
        [Paragraph("<b>User ID</b>", st["label"]), Paragraph(structured_data.get("user_id", "—"), st["value"])],
        [Paragraph("<b>VPN Access</b>", st["label"]), Paragraph("Enabled" if structured_data.get("vpn_access") else "Disabled", st["value"])],
        [Paragraph("<b>Last Updated</b>", st["label"]), Paragraph(structured_data.get("last_updated", "—"), st["value"])],
    ]
    avail_w = PAGE_W - MARGIN_L - MARGIN_R
    info_tbl = Table(info_data, colWidths=[avail_w * 0.32, avail_w * 0.68])
    info_tbl.setStyle(TableStyle([
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [LIGHT_GRAY, colors.white]),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING", (0,0), (-1,-1), 8),
        ("BOX", (0,0), (-1,-1), 0.5, MID_GRAY),
        ("INNERGRID", (0,0), (-1,-1), 0.5, MID_GRAY),
        ("VALIGN", (0,0), (-1,-1), "TOP"),
    ]))
    story.append(info_tbl)
    story.append(Spacer(1, 8*mm))

    # Hardware
    hw = structured_data.get("assigned_hardware", [])
    if hw:
        story.append(Paragraph("Hardware", st["section"]))
        hw_data = [[Paragraph("<b>Type</b>", st["label"]), Paragraph("<b>Model</b>", st["label"]), Paragraph("<b>Serial</b>", st["label"]), Paragraph("<b>Issued</b>", st["label"])]]
        for item in hw:
            hw_data.append([
                Paragraph(item.get("type", "—"), st["value"]),
                Paragraph(item.get("model", "—"), st["value"]),
                Paragraph(item.get("serial", "—"), st["value"]),
                Paragraph(item.get("issued_date", "—"), st["value"])
            ])
        hw_tbl = Table(hw_data, colWidths=[avail_w*0.25, avail_w*0.35, avail_w*0.2, avail_w*0.2])
        hw_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), LIGHT_GRAY),
            ('LINEBELOW', (0,0), (-1,-1), 0.5, MID_GRAY),
            ("TOPPADDING", (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ]))
        story.append(hw_tbl)
        story.append(Spacer(1, 8*mm))

    # Software
    sw = structured_data.get("software_licenses", [])
    if sw:
        story.append(Paragraph("Software Licenses", st["section"]))
        sw_data = [[Paragraph("<b>Name</b>", st["label"]), Paragraph("<b>License Type</b>", st["label"]), Paragraph("<b>Expiry</b>", st["label"])]]
        for item in sw:
            sw_data.append([
                Paragraph(item.get("name", "—"), st["value"]),
                Paragraph(item.get("license_type", "—"), st["value"]),
                Paragraph(item.get("expiry", "—"), st["value"])
            ])
        sw_tbl = Table(sw_data, colWidths=[avail_w*0.5, avail_w*0.25, avail_w*0.25])
        sw_tbl.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), LIGHT_GRAY),
            ('LINEBELOW', (0,0), (-1,-1), 0.5, MID_GRAY),
            ("TOPPADDING", (0,0), (-1,-1), 6),
            ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ]))
        story.append(sw_tbl)

    doc.build(story)
    return out_path
