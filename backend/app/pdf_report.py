from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

def build_pdf_report(differences):
    wb = Workbook(); ws = wb.active; ws.title = "Mismatches"
    ws.append(["Tag", "Field", "Input PDF value", "Output PDF value", "Input page", "Output page"])
    for d in differences:
        ws.append([d.tagNumber, d.columnName, d.originalValue, d.revisedValue or "(blank)", d.originalPage, d.revisedPage])
    for col, width in zip("ABCDEF", (18, 28, 48, 48, 12, 13)):
        ws.column_dimensions[col].width = width
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name="Arial", size=10); c.alignment = Alignment(vertical="top", wrap_text=True)
    for c in ws[1]:
        c.font = Font(name="Arial", bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F4E78")
    ws.freeze_panes = "B2"; ws.auto_filter.ref = ws.dimensions
    out = BytesIO(); wb.save(out); return out.getvalue()
