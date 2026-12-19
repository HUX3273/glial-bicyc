#!/usr/bin/env python3
"""R354-RAPG report generator."""
import glob, json, os
import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r354_runs"
L = []
A = L.append
A("# R354 — Readout-Aligned Probe Geometry (RAPG): Stage A result")
A("")
A("**Verdict: STOP (Stage A P3 seed-0 gate FAILED on 80% terminal coverage: 14/20).** "
  "No P0, no 30ep/200ep, no parameter sweep.")
A("")
A("## Gate check (P3, seed 0, 10ep)")
A("")
A("| condition | value | required | pass |")
A("|---|---|---|---|")
A("| A_last(ON) > A_last(B0) | 8.650 > 7.420 (+1.230) | strict > | YES |")
A("| A_inc(ON) > A_inc(B0) | 21.875 > 20.947 (+0.927) | strict > | YES |")
A("| F_last(ON) < F_last(B0) | 11.870 < 12.780 (-0.910) | strict < | YES |")
A("| terminal per-task strict wins vs B0 | 14/20 = 70% | ≥16/20 (80%) | **NO** |")
A("")
A("RAPG fixes the R353 `F_last` failure (11.870 < B0 12.780) and beats B0 on all three "
  "canonical metrics, but only 14/20 tasks strictly beat B0 at the final row. Per the 80% "
  "strict terminal coverage rule (EXPERIMENT_PROTOCOL §9) the P3 gate fails; R354 is closed.")
A("")
A("## Canonical metrics (10ep, seed 0)")
A("")
try:
    cs = pd.read_csv(os.path.join(OUT, "canonical_summary.csv"))
    A("| proto | metric | ON | OFF | B0 | ON−OFF | ON−B0 |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for _, r in cs.iterrows():
        if r["protocol"] != "P3":
            continue
        if r["metric"] == "coverage":
            A(f"| P3 | coverage | {r['ON']} | - | - | - | {r['ON_minus_B0']} |")
            continue
        A(f"| P3 | {r['metric']} | {float(r['ON']):.3f} | {float(r['OFF']):.3f} | {float(r['B0']):.3f} | {float(r['ON_minus_OFF']):+.3f} | {float(r['ON_minus_B0']):+.3f} |")
except Exception as e:
    A(f"(summary read error: {e})")
A("")
A("P0 was **not run** because the Stage A P3 gate failed.")
A("")
A("## Terminal per-task differences (ON − B0, P3 task 1–20, pp)")
A("")
A("`[2.8, 1.8, 0.4, 0.8, 4.2, 2.6, 7.4, 0.6, -0.8, 4.4, -1.8, 0.4, 5.0, -2.0, -3.6, 0.2, -0.4, 1.8, 2.8, -2.0]`")
A("")
A("Strict wins: **14/20 = 70%**. Failing tasks (1-based): **9, 11, 14, 15, 17, 20**.")
A("")
A("## Identity / default-off parity")
A("")
A("- New source commit `8cdc05758d630c6c4307c2879016473ab8ba0317`; clean tree; executable manifest `84cf4433...` "
  "identical for ON and OFF.")
A("- **Default-off parity**: R354 OFF `acc_tag` SHA256 `083b862491ac...` = R351 QMC-GC P3 control; "
  "run config hash `c161a2f7...` identical.")
A("- ON `acc_tag` SHA256 `2f4226e956c9...`; run config hash `f4846639c9f1...`.")
A("- Tests: 6 R354 geometry-parity tests (distance matches Appr.eval formula; input gradient finite/nonzero) "
  "+ 112/112 full suite pass.")
A("")
A("## Probe coverage per boundary (P3, RAPG ON, geometry=mahalanobis)")
A("")
A("| task | C_old | C_valid | accepted/attempts | rho |")
A("|---|---:|---:|---:|---:|")
try:
    p = glob.glob("/data/hxz/fsccl74_h6_autoresearch/runs/R354_RAPG_on_s0/*/diag/asp_s0.jsonl")[0]
    for line in open(p):
        r = json.loads(line)
        A(f"| {r['task']} | {r['C_old']} | {r['C_valid']} | {r['accepted']}/{r['attempts']} | {r['rho']:.4f} |")
except Exception as e:
    A(f"(probe diag read error: {e})")
A("")
A("## Handoff")
A("")
A("STOP R354-RAPG. All three canonical metrics beat B0, but terminal coverage is 14/20 < 16/20. "
  "Per the 80% strict coverage rule and the no-tuning instruction, close the pixel-generation "
  "support-probe route and return to Brain.")
open(os.path.join(OUT, "R354_REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
