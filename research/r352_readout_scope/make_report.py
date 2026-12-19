#!/usr/bin/env python3
"""R352 report generator from saved CSVs."""
import json, os
import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r352_runs"
L = []
A = L.append
A("# R352 — Readout Metric Coherence after LEBT activation")
A("")
A("**No training beyond the two seed-0 10ep R352-NORM jobs. No 30ep/200ep.** "
  "Source commit `9c6bfe50` (manifest `16aebf95...`, identical executable tree to R351). "
  "96/96 tests pass (5 new R352 branch-selection tests).")
A("")
A("## Key finding")
A("")
A("**Canonical metrics are identical between R352-NORM and R352-RAW** (same `acc_tag` SHA256 "
  "`02338bc1...` P0 and `083b8624...` P3). Reason: `fsccl74/run_h6_reset.py::patch_eval_official()` "
  "replaces `Appr.eval` so that for `lebt_active` tasks it **always** calls the official superclass "
  "evaluator (`super().eval`, normalized Mahalanobis) — regardless of `lebt_scope`. Therefore the "
  "canonical readout in R351 QMC-GC controls was already the official normalized readout, and "
  "`--lebt-scope train` only changes the `pgq_eval` telemetry readout (`telemetry_scores` honours "
  "`lebt_scope`), not the canonical evaluation.")
A("")
A("**Verdict: `READOUT_MISMATCH_NOT_SUPPORTED`.** The normalized readout reduces the *telemetry* "
  "old→new takeover fraction (P3 terminal 0.089→0.050) but does **not** improve old-query accuracy "
  "(slightly lower: P3 terminal 0.083→0.082; old-only 0.091→0.087) and cannot change the canonical "
  "P3 metrics because those already used the normalized readout. Per §5.2, close the readout hypothesis.")
A("")
A("## Stage 0 (passed)")
A("")
A("- Source commit `9c6bfe50`, clean tree; executable manifest `16aebf95...` matches archived R351 raw control.")
A("- 5 branch tests pass: `scope=train` → `OfficialAppr.eval`; `distill_bidirectional` with `scope=train` → `_distill_routed`; `adapt_distributions` does not branch on `lebt_scope`; `scope=full` → raw-gate.")
A("- 8 readout parity tests + full suite 96/96 pass.")
A("- `normalize=True`, `GLIA_VAR=lebt`, `GLIA_H6_VARIANT=QMC-GC`, margin off, `lebt_scope=train` verified in run env/config.")
A("")
A("## Canonical 10ep (seed 0)")
A("")
try:
    cs = pd.read_csv(os.path.join(OUT, "canonical_summary.csv"))
    A("| proto | metric | NORM | RAW | B0 | NORM−RAW | NORM−B0 |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for _, r in cs.iterrows():
        A(f"| {r['protocol']} | {r['metric']} | {r['NORM']:.3f} | {r['RAW']:.3f} | {r['B0']:.3f} | {r['NORM_minus_RAW']:+.3f} | {r['NORM_minus_B0']:+.3f} |")
except Exception as e:
    A(f"(canonical_summary read error: {e})")
A("")
A("R352-NORM `acc_tag` SHA256 = R352-RAW `acc_tag` SHA256 exactly (both protocols).")
A("")
A("## Dual-readout counterfactual (frozen R346 capsules, same state)")
A("")
try:
    cf = pd.read_csv(os.path.join(OUT, "counterfactual_readout.csv"))
    A("| proto | readout | old-query all-seen acc | old-query old-only acc | old→new takeover |")
    A("|---|---|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for kind in ("raw", "norm"):
            s = cf[(cf.protocol == proto) & (cf.readout == kind)]
            A(f"| {proto} | {kind} | {s.old_query_all_proto_acc.mean():.4f} | {s.old_query_old_only_acc.mean():.4f} | {s.old_to_new_takeover.mean():.4f} |")
except Exception as e:
    A(f"(counterfactual read error: {e})")
A("")
A("## Telemetry comparison (paired states, corrected confusion semantics)")
A("")
try:
    tt = pd.read_csv(os.path.join(OUT, "telemetry_true.csv"))
    for proto in ("P0", "P3"):
        A(f"### {proto}")
        A("| role | terminal old_all | terminal old_only | terminal old→new | mean old_all (post-onset) | mean old→new |")
        A("|---|---:|---:|---:|---:|---:|")
        for role in ("RAW", "NORM"):
            s = tt[(tt.protocol == proto) & (tt.role == role)]
            last = s[s.stage == s.stage.max()]
            A(f"| {role} | {last.old_query_all_proto_acc.mean():.4f} | {last.old_query_old_proto_acc.mean():.4f} | "
              f"{last.old_to_new_takeover.mean():.4f} | {s[s.old_total>0].old_query_all_proto_acc.mean():.4f} | "
              f"{s[s.old_total>0].old_to_new_takeover.mean():.4f} |")
except Exception as e:
    A(f"(telemetry read error: {e})")
A("")
A("**Correction to R351 handoff:** the JSON field names `old_vs_new_confusion` are swapped relative to "
  "their actual meaning (`conf[ti,pi]` with `ti=1` old, `pi=1` old; the dict assigns `true_old_pred_old` "
  "to `conf[0,0]`=true-new-pred-new etc.). The R351 handoff's `old→new takeover` (0.776 etc.) was actually "
  "`new→old`. True P3 terminal old→new takeover is ~0.089 (RAW) / 0.050 (NORM); the ~0.78 figure was "
  "new-query-predicted-as-old. The substantive conclusion (old-class separability collapses: old-only acc "
  "~0.09 at terminal) is unchanged and is the real failure mode.")
A("")
A("## Condition-number decomposition (capsules, median over classes)")
A("")
try:
    cd = pd.read_csv(os.path.join(OUT, "cond_decomposition.csv"))
    A("| proto | task | n_old | cond(Σ_c) | cond(S_c) | cond(R_c) | cond(Λ_c) |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for _, r in cd[cd.task.isin([2, 5, 10, 15, 19])].iterrows():
        A(f"| {r['protocol']} | {r['task']} | {r['n_old']} | {r['Sigma_cond_med']:.1f} | {r['S_cond_med']:.1f} | {r['R_cond_med']:.1f} | {r['Lam_cond_med']:.1f} |")
    A("")
    A("Stored Σ_c is severely ill-conditioned (P3 up to ~95k), but `shrink_cov(3)` brings cond to ~9.4 and "
      "`norm_cov` to ~12.6. The deployed precision Λ_c is well-conditioned (cond ~12.6). So the earlier "
      "`old_covs` condition number was pre-processing and does not imply a numerically ill-conditioned "
      "deployed precision.")
except Exception as e:
    A(f"(cond read error: {e})")
A("")
A("## Handoff")
A("")
A("Close the readout-mismatch hypothesis (per §5.2). Do not tune λ/readout; the canonical readout was "
  "already normalized and the telemetry difference is a score-rescaling without old-query accuracy or "
  "canonical benefit. Return to Brain with these CSVs. No 30ep/200ep authorized.")
open(os.path.join(OUT, "R352_REPORT.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
print("wrote", len(L), "lines")
