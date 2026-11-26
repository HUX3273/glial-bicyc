"""Build tables/dpcr_reference.csv from the shipped DPCR logs.

DPCR (Cha et al., NeurIPS 2021) prints only a running `CNN: {'total': x}` line per
task; it never prints the full task x task matrix. Therefore only two metrics are
recoverable from its own log:
    A_inc  = mean over the 10 per-task totals
    A_last = the 10th total
Forget / task0-end / current-task accuracy are NOT recoverable -> left empty and
flagged, instead of being silently invented.
"""
from __future__ import annotations

import csv
import os
import re
from decimal import Decimal, ROUND_HALF_UP


def r3(x: float) -> float:
    """Half-up rounding to 3 decimals (matches the report's hand-computed means)."""
    return float(Decimal(repr(x)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELIV = os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126")
if os.path.basename(ROOT) == "ASTRO_MEM_SPECTRAL_GLIAL_20261126":
    DELIV = ROOT
LOGDIR = os.path.join(DELIV, "evidence", "dpcr")
OUT = os.path.join(DELIV, "tables", "dpcr_reference.csv")

RUNS = [
    ("200ep", "official DPCR (crop+flip)", 1993, "dpcr200_s1993.log"),
    ("200ep", "official DPCR (crop+flip)", 1994, "dpcr200_s1994.log"),
    ("30ep", "official DPCR (30ep variant)", 1993, "dpcr30_s1993.log"),
    ("30ep", "official DPCR (30ep variant)", 1994, "dpcr30_s1994.log"),
]


def totals(path: str) -> list[float]:
    txt = open(path, errors="ignore").read()
    return [float(x) for x in re.findall(r"'total': ([0-9.]+)", txt)][-10:]


rows = []
for budget, name, seed, fn in RUNS:
    vals = totals(os.path.join(LOGDIR, fn))
    assert len(vals) == 10, (fn, len(vals))
    rows.append({
        "budget": budget, "method": name, "seed": seed,
        "A_inc": r3(sum(vals) / 10), "A_last": r3(vals[-1]),
        "Forget": "", "task0_end": "",
        "source_log": f"evidence/dpcr/{fn}",
        "note": "DPCR prints only per-task totals; no task x task matrix -> Forget/task0 unavailable",
    })

# means
for budget, name in sorted({(r["budget"], r["method"]) for r in rows}):
    sel = [r for r in rows if r["budget"] == budget and r["method"] == name]
    rows.append({
        "budget": budget, "method": name + " [mean]", "seed": "",
        "A_inc": float(sum(Decimal(str(r["A_inc"])) for r in sel) / len(sel)),
        "A_last": float(sum(Decimal(str(r["A_last"])) for r in sel) / len(sel)),
        "Forget": "", "task0_end": "",
        "source_log": "; ".join(r["source_log"] for r in sel),
        "note": f"mean over {len(sel)} seeds",
    })

with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(open(OUT, encoding="utf-8").read())
