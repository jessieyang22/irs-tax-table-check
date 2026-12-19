"""Parse the 2025 Tax Table and Tax Computation Worksheet out of the IRS
2025 Form 1040 instructions PDF (i1040gi.pdf)."""
import re

import pymupdf

NUM = re.compile(r"^\d{1,3}(,\d{3})*$")
STATUS_ORDER = ("single", "mfj", "mfs", "hoh")


def _num(tok):
    return int(tok.replace(",", ""))


def find_table_pages(doc):
    pages = []
    for i, p in enumerate(doc):
        t = p.get_text()
        if "Your tax is" in t and ("Tax Table" in t):
            pages.append(i)
    return pages


def parse_tax_table(pdf_path):
    """Return (rows, skipped) where rows = [(lo, hi, single, mfj, mfs, hoh)] and
    skipped = list of numeric tokens that were not part of any row (page
    numbers, header repeats). Raises if the rows are not one continuous range
    from 0 to 100,000."""
    doc = pymupdf.open(pdf_path)
    tokens = []
    for i in find_table_pages(doc):
        text = doc[i].get_text()
        segs = text.split("Your tax is")[1:]
        for seg in segs:
            if "Sample Table" in seg:
                continue
            seg = seg.split("$100,000 or over")[0]
            for line in seg.splitlines():
                tok = line.strip()
                if NUM.match(tok):
                    tokens.append(_num(tok))
    rows, skipped = [], []
    expect = 0
    i = 0
    while i < len(tokens) and expect < 100000:
        t = tokens[i]
        if t != expect:
            skipped.append(t)
            i += 1
            continue
        # header repeat: "4,000" then row "4,000 4,050"
        if i + 1 < len(tokens) and tokens[i + 1] == expect:
            skipped.append(t)
            i += 1
            continue
        lo, hi = tokens[i], tokens[i + 1]
        vals = tokens[i + 2:i + 6]
        if not (hi > lo and hi - lo in (5, 10, 25, 50)):
            raise ValueError(f"bad row width at {lo}: {tokens[i:i+6]}")
        rows.append((lo, hi, *vals))
        expect = hi
        i += 6
    if expect != 100000:
        raise ValueError(f"table ended at {expect}, not 100,000")
    return rows, skipped


WS_ROW = re.compile(
    r"(?:At least|Over) \$([\d,]+)[^\n]*?\n.*?×\s*(\d+)%.*?\$\s*([\d,]+\.\d\d)",
    re.S,
)


def parse_worksheet(pdf_path):
    """Return {status: [(lower_bound, rate_pct, subtraction_amount)]} from the
    Tax Computation Worksheet pages."""
    doc = pymupdf.open(pdf_path)
    text = ""
    for p in doc:
        t = p.get_text()
        if "Tax Computation Worksheet" in t and "Section A" in t:
            text += t
            # section D continues on the next page
            text += doc[p.number + 1].get_text()
            break
    sections = re.split(r"Section [ABCD]", text)[1:]
    if len(sections) != 4:
        raise ValueError(f"expected 4 worksheet sections, got {len(sections)}")
    out = {}
    for status, sec in zip(STATUS_ORDER, sections):
        out[status] = [(_num(a), int(r), float(s.replace(",", "")))
                       for a, r, s in WS_ROW.findall(sec)]
    return out
