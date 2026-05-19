from io import BytesIO
from decimal import Decimal
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
import openpyxl
from openpyxl.styles import Font, Alignment, PatternFill
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow


def _fmt(d: Decimal) -> str:
    return f"{d:,.2f}"


def _pdf_table(data: list[list], col_widths=None) -> Table:
    t = Table(data, colWidths=col_widths or [350, 120])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8f9fa")]),
    ]))
    return t


def balance_sheet_pdf(report: BalanceSheet) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Balance Sheet — as of {report.as_of}", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Assets", styles["Heading2"]),
    ]
    data = [["Account", "Balance"]]
    for r in report.assets:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Assets", _fmt(report.total_assets)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Liabilities", styles["Heading2"]))
    data = [["Account", "Balance"]]
    for r in report.liabilities:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Liabilities", _fmt(report.total_liabilities)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Equity", styles["Heading2"]))
    data = [["Account", "Balance"]]
    for r in report.equity:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Equity", _fmt(report.total_equity)])
    elements.append(_pdf_table(data))
    doc.build(elements)
    return buf.getvalue()


def income_statement_pdf(report: IncomeStatement) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Income Statement — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
        Paragraph("Revenue", styles["Heading2"]),
    ]
    data = [["Account", "Amount"]]
    for r in report.revenue:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Revenue", _fmt(report.total_revenue)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph("Expenses", styles["Heading2"]))
    data = [["Account", "Amount"]]
    for r in report.expenses:
        data.append([f"{r.account_code} {r.account_name}", _fmt(r.balance)])
    data.append(["Total Expenses", _fmt(report.total_expenses)])
    elements.append(_pdf_table(data))
    elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Net Income: {_fmt(report.net_income)}", styles["Heading2"]))
    doc.build(elements)
    return buf.getvalue()


def trial_balance_pdf(report: TrialBalance) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Trial Balance — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
    ]
    data = [["Account Code", "Account Name", "Debit", "Credit"]]
    for r in report.rows:
        data.append([r.account_code, r.account_name, _fmt(r.total_debit), _fmt(r.total_credit)])
    data.append(["", "Totals", _fmt(report.total_debit), _fmt(report.total_credit)])
    t = Table(data, colWidths=[80, 250, 80, 80])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
    ]))
    elements.append(t)
    doc.build(elements)
    return buf.getvalue()


def cash_flow_pdf(report: CashFlow) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"Cash Flow Statement — {report.start} to {report.end}", styles["Title"]),
        Spacer(1, 12),
    ]
    for section in (report.operating, report.investing, report.financing):
        elements.append(Paragraph(f"{section.category.title()} Activities", styles["Heading2"]))
        data = [["Account", "Net Amount"]]
        for r in section.rows:
            data.append([f"{r.account_code} {r.account_name}", _fmt(r.net_amount)])
        data.append([f"Net {section.category.title()}", _fmt(section.total)])
        elements.append(_pdf_table(data))
        elements.append(Spacer(1, 10))
    elements.append(Paragraph(f"Net Change in Cash: {_fmt(report.net_change)}", styles["Heading2"]))
    doc.build(elements)
    return buf.getvalue()


def _header_row(ws, values, fill_color="2c3e50"):
    fill = PatternFill(fill_type="solid", fgColor=fill_color)
    for col, v in enumerate(values, 1):
        cell = ws.cell(row=1, column=col, value=v)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")


def balance_sheet_excel(report: BalanceSheet) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Balance Sheet"
    ws.append([f"Balance Sheet as of {report.as_of}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Section", "Account Code", "Account Name", "Balance"])
    for r in report.assets:
        ws.append(["Asset", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Assets", float(report.total_assets)])
    for r in report.liabilities:
        ws.append(["Liability", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Liabilities", float(report.total_liabilities)])
    for r in report.equity:
        ws.append(["Equity", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Equity", float(report.total_equity)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def income_statement_excel(report: IncomeStatement) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Income Statement"
    ws.append([f"Income Statement {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Section", "Account Code", "Account Name", "Amount"])
    for r in report.revenue:
        ws.append(["Revenue", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Revenue", float(report.total_revenue)])
    for r in report.expenses:
        ws.append(["Expense", r.account_code, r.account_name, float(r.balance)])
    ws.append(["", "", "Total Expenses", float(report.total_expenses)])
    ws.append(["", "", "Net Income", float(report.net_income)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def trial_balance_excel(report: TrialBalance) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Trial Balance"
    ws.append([f"Trial Balance {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Account Code", "Account Name", "Debit", "Credit"])
    for r in report.rows:
        ws.append([r.account_code, r.account_name, float(r.total_debit), float(r.total_credit)])
    ws.append(["", "Totals", float(report.total_debit), float(report.total_credit)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def cash_flow_excel(report: CashFlow) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cash Flow"
    ws.append([f"Cash Flow Statement {report.start} to {report.end}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["Category", "Account Code", "Account Name", "Net Amount"])
    for section in (report.operating, report.investing, report.financing):
        for r in section.rows:
            ws.append([section.category, r.account_code, r.account_name, float(r.net_amount)])
        ws.append(["", "", f"Net {section.category}", float(section.total)])
    ws.append(["", "", "Net Change in Cash", float(report.net_change)])
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


REPORT_EXPORTERS = {
    ("balance-sheet", "pdf"): balance_sheet_pdf,
    ("balance-sheet", "excel"): balance_sheet_excel,
    ("income-statement", "pdf"): income_statement_pdf,
    ("income-statement", "excel"): income_statement_excel,
    ("trial-balance", "pdf"): trial_balance_pdf,
    ("trial-balance", "excel"): trial_balance_excel,
    ("cash-flow", "pdf"): cash_flow_pdf,
    ("cash-flow", "excel"): cash_flow_excel,
}
