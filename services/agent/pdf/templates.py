import os
import uuid
import asyncio
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
# Fonts are loaded using reportlab standard fonts (Helvetica)

def _get_temp_path() -> str:
    return os.path.join("/tmp", f"{uuid.uuid4().hex}.pdf")

def _render_payslip(data: dict) -> str:
    out_path = _get_temp_path()
    doc = SimpleDocTemplate(out_path, pagesize=letter)
    styles = getSampleStyleSheet()
    
    # Custom styles
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=18, spaceAfter=20)
    normal_style = ParagraphStyle('CustomNormal', parent=styles['Normal'], fontSize=11, spaceAfter=10)
    
    elements = []
    
    elements.append(Paragraph(f"Payslip - {data.get('month', 'Unknown')}", title_style))
    elements.append(Paragraph(f"Employee Name: {data.get('full_name', 'N/A')}", normal_style))
    elements.append(Paragraph(f"Salary Band: {data.get('salary_band', 'N/A')}", normal_style))
    elements.append(Paragraph(f"Bank Account (Last 4): {data.get('bank_account_last4', 'N/A')}", normal_style))
    elements.append(Spacer(1, 20))
    
    # Salary breakdown table
    table_data = [
        ["Description", "Amount"]
    ]
    
    def format_currency(amt):
        try:
            return f"₹{int(amt):,}"
        except:
            return f"₹{amt}"
            
    table_data.append(["Gross Salary", format_currency(data.get('gross_salary', 0))])
    
    deductions = data.get('deductions', {})
    for k, v in deductions.items():
        table_data.append([f"Deduction: {k}", f"-{format_currency(v)}"])
        
    table_data.append(["Net Salary", format_currency(data.get('net_salary', 0))])
    
    t = Table(table_data, colWidths=[300, 150])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (1,0), colors.HexColor("#f3f4f6")),
        ('TEXTCOLOR', (0,0), (-1,0), colors.black),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
        ('FONTSIZE', (0,0), (-1,-1), 11),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('LINEBELOW', (0,0), (-1,-1), 1, colors.HexColor("#e5e7eb")),
        ('FONTNAME', (0,-1), (1,-1), 'Helvetica-Bold'),
        ('LINEABOVE', (0,-1), (1,-1), 2, colors.HexColor("#9ca3af")),
    ]))
    
    elements.append(t)
    
    doc.build(elements)
    return out_path

def _render_policy(data: dict) -> str:
    out_path = _get_temp_path()
    doc = SimpleDocTemplate(out_path, pagesize=letter)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=18, spaceAfter=20)
    normal_style = ParagraphStyle('CustomNormal', parent=styles['Normal'], fontSize=11, spaceAfter=10)
    footer_style = ParagraphStyle('CustomFooter', parent=styles['Italic'], fontSize=9, textColor=colors.gray)
    
    elements = []
    
    elements.append(Paragraph(data.get('heading', 'HR Policy'), title_style))
    
    content = data.get('content', '')
    for para in content.split('\n\n'):
        if para.strip():
            elements.append(Paragraph(para.strip(), normal_style))
            
    elements.append(Spacer(1, 40))
    elements.append(Paragraph(f"Source: {data.get('source_doc', 'Company Intranet')}", footer_style))
    
    doc.build(elements)
    return out_path

def _render_leave_receipt(data: dict) -> str:
    out_path = _get_temp_path()
    doc = SimpleDocTemplate(out_path, pagesize=letter)
    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=18, spaceAfter=20)
    normal_style = ParagraphStyle('CustomNormal', parent=styles['Normal'], fontSize=11, spaceAfter=10)
    
    elements = []
    
    elements.append(Paragraph("Leave Request Receipt", title_style))
    
    elements.append(Paragraph(f"Ticket ID: {data.get('ticket_id', 'N/A')}", normal_style))
    elements.append(Paragraph(f"Leave Type: {str(data.get('leave_type', '')).title()}", normal_style))
    elements.append(Paragraph(f"Dates: {data.get('dates', 'N/A')} ({data.get('days_requested', 0)} days)", normal_style))
    elements.append(Paragraph(f"Reason: {data.get('reason', 'N/A')}", normal_style))
    elements.append(Paragraph(f"Status: {str(data.get('status', 'N/A')).title()}", normal_style))
    
    doc.build(elements)
    return out_path

# Async wrappers
async def render_payslip_pdf(structured_data: dict) -> str:
    return await asyncio.to_thread(_render_payslip, structured_data)

async def render_policy_pdf(structured_data: dict) -> str:
    return await asyncio.to_thread(_render_policy, structured_data)

async def render_leave_receipt_pdf(structured_data: dict) -> str:
    return await asyncio.to_thread(_render_leave_receipt, structured_data)
