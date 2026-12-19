"""Parse the IRS 2025 Tax Table + worksheet and grade several ways an engine
might compute Form 1040 line 16 against them. Writes data/ and results/."""
import csv
import hashlib
import json
import math
import sys
from decimal import Decimal as D, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from taxtable.brackets import BRACKETS, STATUSES  # noqa: E402
from taxtable.engine import formula_tax, table_row, table_tax_for_row, tax_2025, worksheet_subtraction  # noqa: E402
from taxtable.parse import parse_tax_table, parse_worksheet  # noqa: E402

PDF = ROOT / "raw" / "i1040gi.pdf"


def float_formula(x, status):
    tax = 0.0
    b = [(float(lo), float(r)) for lo, r in BRACKETS[status]]
    for i, (lo, r) in enumerate(b):
        hi = b[i + 1][0] if i + 1 < len(b) else math.inf
        if x <= lo:
            break
        tax += (min(x, hi) - lo) * r
    return tax


# Each variant takes (lo, hi, status) for a table row and returns whole dollars.
VARIANTS = {
    "decimal_midpoint_half_up": lambda lo, hi, s: int(table_tax_for_row(lo, hi, s)),
    "float_midpoint_python_round": lambda lo, hi, s: round(float_formula((lo + hi) / 2, s)),
    "float_midpoint_floor_plus_half": lambda lo, hi, s: math.floor(float_formula((lo + hi) / 2, s) + 0.5),
    "decimal_midpoint_half_even": lambda lo, hi, s: int(formula_tax(D(lo + hi) / 2, s).quantize(D(1), rounding=ROUND_HALF_EVEN)),
    "decimal_midpoint_truncate": lambda lo, hi, s: int(formula_tax(D(lo + hi) / 2, s)),
    "formula_at_row_lower_bound": lambda lo, hi, s: int(formula_tax(D(lo), s).quantize(D(1), rounding=ROUND_HALF_UP)),
}


def main():
    sha = hashlib.sha256(PDF.read_bytes()).hexdigest()
    rows, skipped = parse_tax_table(PDF)
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "data" / "tax_table_2025.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["at_least", "less_than", *STATUSES])
        w.writerows(rows)

    cells = len(rows) * len(STATUSES)
    variant_stats, mism_rows = {}, []
    for name, fn in VARIANTS.items():
        bad = 0
        maxdiff = 0
        for r in rows:
            lo, hi = r[0], r[1]
            for j, s in enumerate(STATUSES):
                got, want = fn(lo, hi, s), r[2 + j]
                if got != want:
                    bad += 1
                    maxdiff = max(maxdiff, abs(got - want))
                    mism_rows.append([name, lo, hi, s, want, got, got - want])
        variant_stats[name] = {"mismatched_cells": bad, "max_abs_diff_dollars": maxdiff}
    with open(ROOT / "results" / "variant_mismatches.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["variant", "at_least", "less_than", "status", "irs_table", "variant_value", "diff"])
        w.writerows(mism_rows)

    # Skipping the table entirely: exact formula on every whole-dollar income.
    skip = {"cases": 0, "differs": 0, "max_abs_diff_dollars": 0.0, "max_case": None}
    by_status = {}
    for j, s in enumerate(STATUSES):
        d_s = 0
        for r in rows:
            lo, hi, want = r[0], r[1], r[2 + j]
            for x in range(lo, hi):
                exact = formula_tax(D(x), s).quantize(D(1), rounding=ROUND_HALF_UP)
                diff = float(abs(exact - want))
                skip["cases"] += 1
                if diff:
                    skip["differs"] += 1
                    d_s += 1
                if diff > skip["max_abs_diff_dollars"]:
                    skip["max_abs_diff_dollars"] = diff
                    skip["max_case"] = {"income": x, "status": s, "irs_table": want, "exact_formula": int(exact)}
        by_status[s] = d_s
    skip["share_differs_pct"] = round(100 * skip["differs"] / skip["cases"], 1)
    skip["differs_by_status"] = by_status

    # Seam at $100,000: last table cell vs worksheet at exactly 100,000.
    seam = {}
    for j, s in enumerate(STATUSES):
        last = rows[-1][2 + j]
        ws = float(tax_2025(100000, s))
        seam[s] = {"table_99999": last, "worksheet_100000": ws, "jump_dollars": round(ws - last, 2)}

    # Worksheet subtraction amounts: derived from brackets vs printed.
    printed = parse_worksheet(PDF)
    ws_check = {"amounts": 0, "match": 0}
    for s in STATUSES:
        derived = [float(sub) for _, _, sub in worksheet_subtraction(s)]
        got = [p[2] for p in printed[s]]
        ws_check["amounts"] += len(got)
        if len(derived) != len(got):
            raise ValueError(f"{s}: worksheet has {len(got)} rows, brackets give {len(derived)}")
        ws_check["match"] += sum(1 for a, b in zip(derived, got) if abs(a - b) < 0.005)

    half_cent_rows = sum(
        1 for r in rows for s in STATUSES
        if formula_tax(D(r[0] + r[1]) / 2, s) % 1 == D("0.5")
    )

    summary = {
        "source_pdf": "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf",
        "source_sha256": sha,
        "table_rows": len(rows),
        "table_cells": cells,
        "skipped_tokens": len(skipped),
        "cells_ending_in_50_cents_before_rounding": half_cent_rows,
        "variants": variant_stats,
        "skip_table_exact_formula": skip,
        "seam_at_100k": seam,
        "worksheet_subtraction_check": ws_check,
    }
    (ROOT / "results" / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
