# irs-tax-table-check

A golden test fixture for 2025 Form 1040 line 16, pulled straight from the IRS PDF, plus a small deterministic engine that passes every cell of it.

## Why this exists

[Luca IQ](https://www.ycombinator.com/companies/luca-iq) (YC Summer 2026, San Francisco) is an API for U.S. tax calculation and IRS e-filing for CPA firms, fintechs, and developers. Their pitch is that AI sets the inputs but a deterministic engine does the tax math, with an audit trail ([YC page](https://www.ycombinator.com/companies/luca-iq), [lucaiq.com](https://lucaiq.com)).

A deterministic tax engine is only as good as the fixtures it is checked against. The cheapest, most official fixture for a 1040 engine is the IRS Tax Table itself, but it lives inside a 126 page PDF. This repo turns it into a CSV and a test suite, and measures how much a few common implementation choices miss by.

Nothing here was run against Luca IQ's product. It is a neutral fixture any 1040 engine can use.

## The rule that trips people up

For taxable income under $100,000, line 16 has to come from the Tax Table, not the bracket formula. Each table row covers a $50 range (narrower near zero), and the printed tax is the bracket formula applied to the row's midpoint, rounded half up to whole dollars. At $100,000 and over you switch to the Tax Computation Worksheet, which applies the formula to actual income.

## What I built

- `taxtable/parse.py` reads the 2025 Tax Table (every row from $0 to $100,000, four filing statuses) and the Tax Computation Worksheet out of `raw/i1040gi.pdf`. The parser fails loudly if the rows are not one continuous range.
- `taxtable/engine.py` is a small Decimal based engine for line 16 regular tax (table midpoint rule under $100,000, worksheet at or above).
- `scripts/run_all.py` writes `data/tax_table_2025.csv` and grades six ways an engine might compute a table cell, plus the "skip the table and use the formula" shortcut on every whole dollar of income from $0 to $99,999.
- `tests/` checks the engine against all cells, the IRS worked example in the instructions, the worksheet subtraction amounts, and that this README's numbers match `results/summary.json`.

The 2025 brackets (Rev. Proc. 2024-40) are hardcoded in `taxtable/brackets.py` and confirmed against the PDF itself, since the engine reproduces every table cell and all 20 printed worksheet subtraction amounts.

## Results

| Check | Value |
|---|---|
| Tax Table rows parsed | 2,062 |
| Tax Table cells (rows x 4 statuses) | 8,248 |
| Cells missed by Decimal midpoint, round half up | 0 |
| Cells missed by Python round() on the midpoint | 3,403 |
| Cells missed by Decimal round half even | 3,403 |
| Cells missed by truncating cents | 5,581 |
| Cells missed by formula at the row's lower bound | 8,236 |
| Whole dollar incomes where the exact formula differs from the table | 83.9% |
| Largest gap between exact formula and table | $6 |
| Jump at $100,000 from table to worksheet (all statuses) | $5 |
| Worksheet subtraction amounts matched | 20 of 20 |

What this says, in plain terms.

1. The midpoint rule with half up rounding reproduces all 8,248 cells. So the table is fully explained by the brackets plus that one rounding rule.
2. Python's built in `round()` rounds halves to even. 3,403 cells (41%) come out $1 low with it, the exact same cells that Decimal `ROUND_HALF_EVEN` misses. Floating point is not the cause here, since `floor(x + 0.5)` on floats also matches every cell.
3. Skipping the table and running the formula on actual income gives a different line 16 for 83.9% of whole dollar incomes under $100,000, off by up to $6 (single filer at $48,500, table says $5,590 and the formula says $5,584).
4. The $5 jump at $100,000 is by design, not an error. The last table row is priced at its midpoint ($99,975), while the worksheet prices $100,000 exactly.

Mismatched cells for each variant are listed in `results/variant_mismatches.csv`.

## How to run

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/run_all.py
.venv/bin/python -m pytest -q
```

## Source

IRS, 2025 Instructions for Form 1040 and 1040-SR, `https://www.irs.gov/pub/irs-pdf/i1040gi.pdf`, sha256 `482e9c487c608f1bbeaceef35bc3c0933e8b35443cfff447e4279d590468364a`. IRS publications are U.S. government works and not subject to copyright.

## Limits

- Regular tax on ordinary income only. No qualified dividends and capital gains worksheet, Schedule D worksheet, AMT, Form 8615, or foreign earned income worksheet.
- Tax year 2025 only. Each year needs its own PDF and bracket file.
- The worksheet result is kept in cents. Filers may round to whole dollars, which the instructions allow.
