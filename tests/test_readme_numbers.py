"""Fails if the README's results table drifts from results/summary.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def readme_table():
    out = {}
    for line in (ROOT / "README.md").read_text().splitlines():
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) == 2 and parts[0] not in ("Check", "---"):
            out[parts[0]] = parts[1]
    return out


def test_readme_numbers_match_results():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    v = s["variants"]
    seam = {x["jump_dollars"] for x in s["seam_at_100k"].values()}
    assert len(seam) == 1
    expected = {
        "Tax Table rows parsed": f"{s['table_rows']:,}",
        "Tax Table cells (rows x 4 statuses)": f"{s['table_cells']:,}",
        "Cells missed by Decimal midpoint, round half up": f"{v['decimal_midpoint_half_up']['mismatched_cells']:,}",
        "Cells missed by Python round() on the midpoint": f"{v['float_midpoint_python_round']['mismatched_cells']:,}",
        "Cells missed by Decimal round half even": f"{v['decimal_midpoint_half_even']['mismatched_cells']:,}",
        "Cells missed by truncating cents": f"{v['decimal_midpoint_truncate']['mismatched_cells']:,}",
        "Cells missed by formula at the row's lower bound": f"{v['formula_at_row_lower_bound']['mismatched_cells']:,}",
        "Whole dollar incomes where the exact formula differs from the table": f"{s['skip_table_exact_formula']['share_differs_pct']}%",
        "Largest gap between exact formula and table": f"${s['skip_table_exact_formula']['max_abs_diff_dollars']:.0f}",
        "Jump at $100,000 from table to worksheet (all statuses)": f"${seam.pop():.0f}",
        "Worksheet subtraction amounts matched": f"{s['worksheet_subtraction_check']['match']} of {s['worksheet_subtraction_check']['amounts']}",
    }
    assert readme_table() == expected


def test_readme_prose_numbers_match():
    s = json.loads((ROOT / "results" / "summary.json").read_text())
    text = (ROOT / "README.md").read_text()
    pct = round(100 * s["variants"]["float_midpoint_python_round"]["mismatched_cells"] / s["table_cells"])
    assert f"({pct}%)" in text
    mc = s["skip_table_exact_formula"]["max_case"]
    assert f"${mc['income']:,}" in text and f"${mc['irs_table']:,}" in text and f"${mc['exact_formula']:,}" in text
    assert s["source_sha256"] in text
