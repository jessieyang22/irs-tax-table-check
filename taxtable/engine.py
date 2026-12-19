"""Deterministic 2025 Form 1040 line 16 tax (regular tax on ordinary income).

Rules from the 2025 Form 1040 instructions:
* Taxable income under $100,000 uses the Tax Table. Each Tax Table row covers a
  range (width $5, $10, $25, or $50) and the printed tax is the bracket formula
  applied to the MIDPOINT of the row, rounded to whole dollars, half up.
* $100,000 and over uses the Tax Computation Worksheet, which is the bracket
  formula written as income * top rate - subtraction amount, applied to the
  actual income. The result is in cents (whole-dollar rounding is optional on
  the return), so we return cents here.
"""
from decimal import Decimal as D, ROUND_HALF_UP

from .brackets import BRACKETS

CENT = D("0.01")
DOLLAR = D("1")


def formula_tax(income, status):
    """Exact bracket formula on `income` (Decimal, dollars). No rounding."""
    income = D(income)
    b = BRACKETS[status]
    tax = D(0)
    for i, (lo, rate) in enumerate(b):
        hi = b[i + 1][0] if i + 1 < len(b) else None
        if income <= lo:
            break
        top = income if hi is None else min(income, hi)
        tax += (top - lo) * rate
    return tax


def table_row(income):
    """Return (lo, hi) of the 2025 Tax Table row containing `income` (< 100,000)."""
    x = int(income)
    if x < 5:
        return 0, 5
    if x < 15:
        return 5, 15
    if x < 25:
        return 15, 25
    if x < 3000:
        lo = (x // 25) * 25
        return lo, lo + 25
    lo = (x // 50) * 50
    return lo, lo + 50


def table_tax_for_row(lo, hi, status):
    mid = (D(lo) + D(hi)) / 2
    return formula_tax(mid, status).quantize(DOLLAR, rounding=ROUND_HALF_UP)


def worksheet_subtraction(status):
    """Subtraction amounts for each Tax Computation Worksheet row (brackets at or
    above $100,000 only, matching the printed worksheet)."""
    out = []
    for lo, rate in BRACKETS[status]:
        start = max(lo, D(100000))
        if lo < D(100000):
            # only include the bracket that contains 100,000
            nxt = [l for l, _ in BRACKETS[status] if l > lo]
            if nxt and nxt[0] <= D(100000):
                continue
        sub = start * rate - formula_tax(start, status)
        out.append((lo, rate, sub.quantize(CENT)))
    return out


def tax_2025(taxable_income, status):
    """Form 1040 line 16 regular tax. Returns Decimal dollars (whole dollars from
    the Tax Table under $100,000, cents from the worksheet at or over)."""
    x = D(taxable_income)
    if x < 0:
        raise ValueError("taxable income cannot be negative")
    if x < 100000:
        lo, hi = table_row(x)
        return table_tax_for_row(lo, hi, status)
    return formula_tax(x, status).quantize(CENT, rounding=ROUND_HALF_UP)
