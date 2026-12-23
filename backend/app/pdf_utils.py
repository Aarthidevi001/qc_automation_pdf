"""Reads an Instrument Index PDF into the same Workbook shape the Excel flow uses,
remembering each cell's page and position so mismatches can be highlighted."""
import io, re
import pdfplumber, pymupdf
from openpyxl import Workbook

KEY = "Tag Number"  # common name given to the identifier column, whatever the PDF calls it
# A heading containing one of these words followed by number/name/tag identifies the row.
KEY_PATTERN = re.compile(r"^(tag|instrument|cable|jb|junction box)( tag)?( (number|name))?$")
# Different headings that mean the same field. Add new pairs here (written in normalised form).
SAME = {
    "process service description": "service", "instrument service": "service",
    "p and id number": "p and id", "p and id drawing": "p and id",
    "line number name": "line number", "manufactuer": "manufacturer", "io type": "i o type",
}
FALLBACK = {"line number": ("equipment number", "process equipment")}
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

def _norm(heading):
    h = heading.lower().replace("&", " and ")
    h = " ".join(re.sub(r"[^a-z0-9]+", " ", h).split())
    h = re.sub(r"\b(no|num|nos)\b", "number", h)
    return SAME.get(h, h)

def _is_key(h):
    return h == "tag" or (bool(KEY_PATTERN.match(h)) and h not in ("instrument", "cable", "jb", "junction box"))

def _records(data):
    """One dict per row: {normalised heading: value}. "_key" is the identifier heading."""
    records, last, titles = [], [], {}
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for n, page in enumerate(pdf.pages, 1):
            for table in page.find_tables():
                raw = [clean(c) for c in table.extract()[0]]
                head = [_norm(c) for c in raw]
                key = next((h for h in head if _is_key(h)), None)  # leftmost identifier column
                wide = (table.bbox[2] - table.bbox[0] > 0.6 * page.width  # skips title block and page frame
                        and sum(bool(h) for h in head) >= 3)
                if not key and not (last and wide):
                    continue
                body = []
                for row in table.rows[1:]:
                    rec = {h: v for h, v in zip(head, _cells(page, row)) if h}
                    if sum(bool(v) for v in rec.values()) < 2:
                        continue
                    rec["_box"] = {h: (n, c) for h, c in zip(head, row.cells) if h and c}
                    body.append(rec)
                for h, r in zip(head, raw):
                    if h: titles.setdefault(h, r)
                if key:
                    for r in body: r["_key"] = key
                    last = [r for r in body if r.get(key)]
                    records += last
                else:  # second half of the same sheet, joined by row order
                    if len(body) != len(last):
                        raise ValueError(f"Page {n}: the two halves of the sheet have different row counts.")
                    for x, y in zip(last, body):
                        box = {**x["_box"], **y.pop("_box")}
                        x.update(y); x["_box"] = box
    if not records:
        raise ValueError("No table with a Tag, Instrument, Cable or JB number/name column was found. "
                         "Scanned PDFs are not supported.")
    return records, titles

def _pid(s):
    m = re.match(r"(.*?)\s*\((\d+) of (\d+)\)", s, re.I)
    return s if not m else m[1] + (f"-{int(m[2]):02d}" if int(m[3]) > 1 else "")

def load_pdf(data):
    """Returns (workbook, marks) where marks[row_number][column] = (page, rectangle)."""
    records, titles = _records(data)
    heads = [h for h in titles if not any(h == r["_key"] for r in records)]
    used = {a for alts in FALLBACK.values() for a in alts}
    for main, alts in FALLBACK.items():
        if main not in heads and any(a in heads for a in alts):
            heads.append(main)
    heads = [h for h in heads if h not in used]
    names = [h.title().replace("P And Id", "P&ID").replace("I O", "IO").replace("Jb", "JB") for h in heads]  # same name for both files
    wb = Workbook(); ws = wb.active; ws.title = SHEET; ws.append([KEY] + names); marks = {}
    for number, rec in enumerate(records, 2):
        values, boxes = [re.sub(r"\s", "", rec[rec["_key"]])], {}
        boxes[KEY] = rec["_box"].get(rec["_key"])
        for head, name in zip(heads, names):
            source = head
            if not rec.get(source):
                source = next((a for a in FALLBACK.get(head, ()) if rec.get(a)), head)
            values.append(_pid(rec.get(source, "")))
            if source in rec["_box"]: boxes[name] = rec["_box"][source]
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

