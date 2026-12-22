"""Reads an Instrument Index PDF into the same Workbook shape the Excel flow uses,
remembering each cell's page and position so mismatches can be highlighted."""
import io, re
import pdfplumber, pymupdf
from openpyxl import Workbook

COLUMNS = {  # common name: (heading in the input index, heading in the SPI report)
    "Tag Number": ("TAG NUMBER", "Instrument Name"),
    "Instrument Type Description": ("INSTRUMENT TYPE DESCRIPTION", "Instrument Type Description"),
    "Service": ("PROCESS SERVICE DESCRIPTION", "Instrument Service"),
    "P&ID No": ("P&ID NUMBER", "P&ID Drawing"),
    "Line / Equipment": ("LINE NUMBER", "Line Number (Name)"),
    "IO Type": ("IO TYPE", "I/O Type"),
    "Manufacturer": ("MANUFACTUER", "Manufacturer"),
    "Model": ("MODEL", "Model"),
    "Remarks": ("REMARKS", "Remarks"),
}
FALLBACK = {"LINE NUMBER": "EQUIPMENT NUMBER", "Line Number (Name)": "Process Equipment"}
SHEET = "Instrument Index"
clean = lambda s: " ".join((s or "").split())

def _cells(page, row):
    """Cell texts. A word belongs to the cell it STARTS in, so long text that spills
    over a border is not cut or mixed into the next column."""
    words = page.extract_words(use_text_flow=True, keep_blank_chars=True)
    out = []
    for c in row.cells:
        if not c:
            out.append(""); continue
        x0, top, x1, bottom = c
        out.append(clean(" ".join(w["text"] for w in words
                   if x0 - 1 <= w["x0"] < x1 - 1 and top <= (w["top"] + w["bottom"]) / 2 < bottom)))
    return out

def _records(data):
    records, last = [], []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            for table in page.find_tables():
                head = [clean(c) for c in table.extract()[0]]
                main = "TAG NUMBER" in head or "Instrument Name" in head
                if not main and "I/O Type" not in head:
                    continue
                body = []
                for row in table.rows[1:]:
                    rec = dict(zip(head, _cells(page, row)))
                    rec["_box"] = {h: (n, c) for h, c in zip(head, row.cells) if c}
                    body.append(rec)
                if main:
                    last = [r for r in body if r.get("TAG NUMBER") or r.get("Instrument Name")]
                    records += last
                else:  # second half of the same sheet, joined by row order
                    body = [r for r in body if r.get("From")]
                    if len(body) != len(last):
                        raise ValueError(f"Page {n}: the two halves of the sheet have different row counts.")
                    for a, b in zip(last, body):
                        box = {**a["_box"], **b.pop("_box")}
                        a.update(b); a["_box"] = box
    if not records:
        raise ValueError("No instrument index table found. Scanned or different-format PDFs are not supported.")
    return records

def _pid(s):
    m = re.match(r"(.*?)\s*\((\d+) of (\d+)\)", s, re.I)
    return s if not m else m[1] + (f"-{int(m[2]):02d}" if int(m[3]) > 1 else "")

def load_pdf(data):
    """Returns (workbook, marks) where marks[row_number][column] = (page, rectangle)."""
    wb = Workbook(); ws = wb.active; ws.title = SHEET; ws.append(list(COLUMNS)); marks = {}
    for number, rec in enumerate(_records(data), 2):
        side = 0 if "TAG NUMBER" in rec else 1
        values, boxes = [], {}
        for name, heads in COLUMNS.items():
            head = heads[side]
            if not rec.get(head) and rec.get(FALLBACK.get(head)):
                head = FALLBACK[head]
            value = rec.get(head, "")
            if name == "Tag Number": value = re.sub(r"\s", "", value)
            if name == "P&ID No": value = _pid(value)
            values.append(value)
            if head in rec["_box"]: boxes[name] = rec["_box"][head]
        ws.append(values); marks[number] = boxes
    return wb, marks

def highlight(data, differences, marks, side):
    """side is 'original' or 'revised'. Each yellow mark's note shows the other file's value."""
    doc = pymupdf.open(stream=data, filetype="pdf")
    for d in differences:
        number = d.originalRow if side == "original" else d.revisedRow
        mark = marks.get(number, {}).get(d.columnName)
        if not mark: continue
        page = doc[mark[0] - 1]
        note = page.add_highlight_annot(pymupdf.Rect(mark[1]) * page.derotation_matrix)
        other = f"Input: {d.originalValue}" if side == "revised" else f"Output: {d.revisedValue or '(blank)'}"
        note.set_info(title=f"{d.tagNumber} - {d.columnName}", content=other); note.update()
    return doc.tobytes(deflate=True)
