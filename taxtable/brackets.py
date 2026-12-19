"""2025 federal ordinary income tax brackets (Rev. Proc. 2024-40, as printed in the
2025 Form 1040 instructions Tax Computation Worksheet).

Each status maps to a list of (lower_bound, rate). Tax on income x is the sum over
brackets of rate * (portion of x inside that bracket).
"""
from decimal import Decimal as D

STATUSES = ("single", "mfj", "mfs", "hoh")

BRACKETS = {
    "single": [(0, "0.10"), (11925, "0.12"), (48475, "0.22"), (103350, "0.24"),
               (197300, "0.32"), (250525, "0.35"), (626350, "0.37")],
    "mfj":    [(0, "0.10"), (23850, "0.12"), (96950, "0.22"), (206700, "0.24"),
               (394600, "0.32"), (501050, "0.35"), (751600, "0.37")],
    "mfs":    [(0, "0.10"), (11925, "0.12"), (48475, "0.22"), (103350, "0.24"),
               (197300, "0.32"), (250525, "0.35"), (375800, "0.37")],
    "hoh":    [(0, "0.10"), (17000, "0.12"), (64850, "0.22"), (103350, "0.24"),
               (197300, "0.32"), (250500, "0.35"), (626350, "0.37")],
}
BRACKETS = {s: [(D(lo), D(r)) for lo, r in b] for s, b in BRACKETS.items()}
