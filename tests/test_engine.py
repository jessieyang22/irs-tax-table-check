import csv
import json
import sys
from decimal import Decimal as D
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from taxtable.brackets import STATUSES  # noqa: E402
from taxtable.engine import table_row, tax_2025, worksheet_subtraction  # noqa: E402
from taxtable.parse import parse_tax_table, parse_worksheet  # noqa: E402

PDF = ROOT / "raw" / "i1040gi.pdf"
ROWS, SKIPPED = parse_tax_table(PDF)


def test_table_is_continuous_0_to_100k():
    assert ROWS[0][0] == 0 and ROWS[-1][1] == 100000
    for a, b in zip(ROWS, ROWS[1:]):
        assert a[1] == b[0]
    assert len(ROWS) == 2062


def test_skipped_tokens_are_only_headers_and_page_numbers():
    for t in SKIPPED:
        assert t % 1000 == 0 or 60 <= t <= 90, t


def test_engine_matches_every_table_cell():
    bad = []
    for r in ROWS:
        for j, s in enumerate(STATUSES):
            for x in (r[0], r[1] - 1):
                if tax_2025(x, s) != r[2 + j]:
                    bad.append((x, s, r[2 + j], tax_2025(x, s)))
    assert bad == []


def test_irs_worked_example():
    # 2025 i1040 Tax Table example, MFJ with taxable income 25,300 owes 2,562
    assert tax_2025(25300, "mfj") == 2562
    assert table_row(25300) == (25300, 25350)


def test_worksheet_subtraction_amounts_match_pdf():
    printed = parse_worksheet(PDF)
    for s in STATUSES:
        derived = [float(x[2]) for x in worksheet_subtraction(s)]
        got = [p[2] for p in printed[s]]
        assert len(got) == 5
        assert derived == got, s


def test_worksheet_cents_and_rejects_negative():
    assert tax_2025(150000, "single") == D("150000") * D("0.24") - D("7153")
    try:
        tax_2025(-1, "single")
    except ValueError:
        pass
    else:
        raise AssertionError


def test_csv_written_by_run_matches_parse():
    with open(ROOT / "data" / "tax_table_2025.csv") as f:
        rows = [tuple(int(v) for v in r) for r in list(csv.reader(f))[1:]]
    assert rows == ROWS
