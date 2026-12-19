#!/usr/bin/env python3
"""R353 report generator."""
import json, os
import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r353_runs"
L = []
A = L.append
A("# R353 — A-Adapter Support-Pair Augmentation (ASP): Stage A result")
A("")
A("**Verdict: STOP (Stage A P3 seed-0 gate FAILED on F_last).** "
  "No P0, no 30ep/200ep, no parameter sweep.")
A("")
A("## Gate check (P3, seed 0, 10ep)")
A("")
A("| condition | value | required | pass |")
A("|---|---|---|---|")
A("| A_last(ASP) > A_last(B0) | 9.220 > 7.420 | strict > | YES |")
A("| A_inc(ASP) > A_inc(B0) | 21.912 > 20.947 | strict > | YES |")
A("| F_last(ASP) < F_last(B0) | 13.020 vs 12.780 (+0.240) | strict < | **NO** |")
A("| A_last vs same-source OFF | +0.870 | no regression > 0.5pp | YES |")
A("| A_inc vs same-source OFF | +0.274 | no regression > 0.5pp | YES |")
A("")
A("The candidate improves P3 A_last (+1.80 vs B0) and A_inc (+0.96 vs B0), and beats the "
  "same-source OFF control on both, but **F_last (13.020) is worse than B0 (12.780) by 0.240**. "
  "Per §6.2 the P3 screening gate fails; R353-ASP is closed.")
A("")
A("## Canonical metrics (10ep, seed 0)")
A("")
try:
    cs = pd.read_csv(os.path.join(OUT, "canonical_summary.csv"))
    A("| proto | metric | ON | OFF | B0 | ON−OFF | ON−B0 |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for _, r in cs.iterrows():
        if r['protocol'] != 'P3':
            continue
        A(f"| {r['protocol']} | {r['metric']} | {r['ON']:.3f} | {r['OFF']:.3f} | {r['B0']:.3f} | {r['ON_minus_OFF']:+.3f} | {r['ON_minus_B0']:+.3f} |")
    A("")
    A("P0 was **not run** because the Stage A P3 gate failed (per §6.2/§6.3).")
except Exception as e:
    A(f"(summary read error: {e})")
A("")
A("## Identity / default-off parity")
A("")
A("- New source commit `34839c7e4b2e3584a9f52cec46ea55fef16326f1` (R353 code), clean tree; "
  "executable manifest `b2c9a866...` identical for ON and OFF.")
A("- **Default-off parity confirmed at integration level**: R353-ASP OFF `acc_tag` SHA256 = "
  "`083b862491ac...` = R351 QMC-GC no-margin P3 control; run config hash `c161a2f7...` identical. "
  "The OFF path is bit-identical to the pre-R353 path.")
A("- ON `acc_tag` SHA256 = `b876e61670cb...`; run config hash `cf5136fac8b8...`.")
A("- Tests: 10 R353 tests + 106/106 full suite pass.")
A("")
A("## Probe coverage per boundary (P3, ASP ON)")
A("")
A("| task | C_old | C_valid | accepted/attempts | rho |")
A("|---|---:|---:|---:|---:|")
try:
    import glob
    p = glob.glob("/data/hxz/fsccl74_h6_autoresearch/runs/R353_ASP_on_s0/*/diag/asp_s0.jsonl")[0]
    for line in open(p):
        r = json.loads(line)
        A(f"| {r['task']} | {r['C_old']} | {r['C_valid']} | {r['accepted']}/{r['attempts']} | {r['rho']:.4f} |")
except Exception as e:
    A(f"(probe diag read error: {e})")
A("")
A("## Handoff")
A("")
A("STOP R353-ASP. P3 canonical A_last/A_inc beat B0, but F_last 13.020 > B0 12.780, so the "
  "three-metric gate fails. Per §6.2, do not run P0, 30ep, 200ep, or tune the candidate. "
  "Return to Brain.")
open(os.path.join(OUT, "R353_REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
