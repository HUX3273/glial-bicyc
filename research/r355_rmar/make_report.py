#!/usr/bin/env python3
"""R355-RMAR report generator."""
import glob, json, os
import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r355_runs"
L = []
A = L.append
A("# R355 — Readout-Metric Adapter Regression (RMAR): Stage A result")
A("")
A("**Verdict: STOP — FAIL_P0_GATE / FAIL_P3_GATE (both protocols fail all three metrics and coverage).** "
  "No 30ep/200ep, no tuning.")
A("")
A("## Gate check (10ep, seed 0)")
A("")
A("| protocol | condition | RMAR | B0-H6WEIGHT | Δ | pass |")
A("|---|---|---:|---:|---:|---|")
A("| P0 | A_last | 10.130 | 17.530 | -7.400 | NO |")
A("| P0 | A_inc | 26.967 | 30.094 | -3.127 | NO |")
A("| P0 | F_last | 29.890 | 10.240 | +19.650 | NO |")
A("| P0 | terminal coverage | 2/10 | - | - | NO (need 8/10) |")
A("| P3 | A_last | 3.740 | 7.420 | -3.680 | NO |")
A("| P3 | A_inc | 16.859 | 20.947 | -4.089 | NO |")
A("| P3 | F_last | 41.860 | 12.780 | +29.080 | NO |")
A("| P3 | terminal coverage | 2/20 | - | - | NO (need 16/20) |")
A("")
A("RMAR catastrophically degrades both protocols: final-row accuracy collapses on almost all "
  "previous tasks while the newest task is learned much more strongly. The candidate fails every "
  "aggregate inequality and the 80% terminal coverage gate on both P0 and P3.")
A("")
A("## Canonical metrics (10ep, seed 0)")
A("")
try:
    cs = pd.read_csv(os.path.join(OUT, "canonical_summary.csv"))
    A("| proto | metric | RMAR | B0 | RMAR−B0 |")
    A("|---|---|---:|---:|---:|")
    for _, r in cs.iterrows():
        if r["metric"] == "coverage":
            A(f"| {r['protocol']} | coverage | {r['RMAR']} | - | need {r['RMAR_minus_B0']} |")
        else:
            A(f"| {r['protocol']} | {r['metric']} | {float(r['RMAR']):.3f} | {float(r['B0']):.3f} | {float(r['RMAR_minus_B0']):+.3f} |")
except Exception as e:
    A(f"(summary read error: {e})")
A("")
A("## Per-task terminal deltas (RMAR − B0, pp)")
A("")
A("- **P0** (task 1–10): `[-23.9, -9.1, -16.2, -8.0, -23.4, -12.1, -9.1, -8.4, +5.5, +30.7]` — 2/10 strict wins (tasks 9, 10).")
A("- **P3** (task 1–20): `[-17.8, -7.2, -3.8, -2.4, -1.6, -7.0, -3.8, -1.8, -7.4, -15.6, -13.6, -1.8, -4.4, -10.0, -8.6, -6.4, -7.4, -3.4, +3.2, +47.2]` — 2/20 strict wins (tasks 19, 20).")
A("")
A("## Identity")
A("")
A("- Source commit `13eb94b4c5ad1aec4de3c3407a91b0286544f70e` (R355 code); clean tree; executable manifest `a4205971...`.")
A("- RMAR ON run config hash `f2a0f187...`; P0 `acc_tag` SHA256 `633be5a64e58...`, P3 `0819675d8d33...`.")
A("- Pre-onset rows 0–4 of both protocols are **bit-identical** to the R351 QMC-GC no-margin control, confirming RMAR only acts in the routed path from task 5.")
A("- RMAR active at tasks 5–9 (P0) and 5–19 (P3); precision bank valid (P0 qbar eig_min 0.31–0.34, cond_max ≤4.75; P3 eig_min 0.16–0.20, cond_max ≤8.7).")
A("- Tests: 7 R355 tests + 119/119 full suite pass (official precision parity, isotropic identity, normalization parity, pairwise algebra/permutation, gradient/finite-difference, no state/RNG mutation, default-off).")
A("")
A("## Handoff")
A("")
A("STOP R355-RMAR. Both P0 and P3 fail all three canonical metrics and the 80% terminal coverage gate. "
  "Per the promotion rule, no 30ep/200ep and no parameter sweep. Return to Brain.")
open(os.path.join(OUT, "R355_REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
