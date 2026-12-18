#!/usr/bin/env python3
"""Generate R343 Stage 1 report from analysis CSVs."""
import json, os
import pandas as pd

OUT="/data/hxz/fsccl74_h6_autoresearch/r343_stage10_outputs"
A=os.path.join(OUT,"analysis")
rd=lambda n: pd.read_csv(os.path.join(A,n))
p=rd("paired_canonical_deltas.csv")
s=rd("paired_canonical_summary.csv")
t=rd("paired_telemetry_robust.csv")
stage=rd("stage_telemetry_deltas.csv")
task=rd("per_task_terminal_summary.csv")
res=rd("resource_summary.csv")
ids=rd("identity_consistency.csv")
pre=json.load(open(os.path.join(OUT,"stage1_preflight.json")))
man=json.load(open(os.path.join(OUT,"stage1_run_manifest_final.json")))
L=[]
add=L.append
add("# R343 Stage 1 — PGQ / QMC-GC 10ep screening report")
add("")
add("**Status:** 12-run 10ep matrix complete (11 original successes + 1 preserved OOM failure + 1 successful retry). "
    "Stop for Brain review. **No 30ep or 200ep was started.**")
add("")
add("## 1. Identity and preflight")
add("")
add("- PR #32 (R342/R342.1) fast-forward merged `f6cd9f4..7b33695`; PR #33 (R343) merged as `7aa8f68`; "
    "Stage-0.1 diagnostics parity fix implemented as `1822527` and logged `ce6c8ad`. "
    "An unrouted-adapter `@torch.no_grad()` bug found in the first Stage-1 attempt was fixed as `f551ff286ca76bd6be0d065ab558b39d344a41f9` "
    "with wiring regression tests; all 12 valid runs use this commit.")
add("- Source tree clean at HEAD `f551ff2`; source manifest SHA256 `"+str(pre["source_manifest_sha256"])+"`.")
add("- run_config_hash: H6 base `"+str(pre["base_run_hash"][:16])+"…`; PGQ `7dc3b3a4f5148ba3…`; QMC-GC `c161a2f7f5f7d2fc…`; "
    "each differs from H6 base only by `GLIA_H6_VARIANT`.")
add("- Z identity per seed (same for PGQ and QMC-GC within a seed): " + ", ".join(
    f"s{z['seed']} seed={z['quadrature_seed']} sha={z['Z_sha256'][:12]}…" for z in pre["Z_by_seed"]) + ".")
add("- B0-H6WEIGHT 10ep baselines: 6/6 identity-verified, reused, not rerun. "
    "All 6 matched PGQ/QMC-GC pairs have identical Z SHA256, quadrature seed, and identical birth/hop-1 class hashes "
    "(`analysis/identity_consistency.csv`, all_ok=true).")
add("- Preserved aborted attempts: initial driver crash before training (`_aborted_driver_crash_20261218`), "
    "no_grad bug attempts (`_aborted_stage1_nograd_20261218`), and QMC-GC P3 s2 CUDA-OOM attempt (logs + partial run dir retained; "
    "successful retry in `runs/QMC-GC_STAGE10_R343_RETRY1`).")
add("")
add("## 2. Canonical metrics (10ep, descriptive; not promotion gates)")
add("")
add("| proto | seed | metric | B0 | PGQ | QMC-GC | PGQ−B0 | QMC-GC−B0 | PGQ−QMC-GC |")
add("|---|---:|---|---:|---:|---:|---:|---:|---:|")
for _,r in p.iterrows():
    add(f"| {r['protocol']} | {int(r['seed'])} | {r['metric']} | {r['B0']:.3f} | {r['PGQ']:.3f} | "
        f"{r['QMC_GC']:.3f} | {r['PGQ_minus_B0']:+.3f} | {r['QMC_GC_minus_B0']:+.3f} | {r['PGQ_minus_QMC_GC']:+.3f} |")
add("")
add("PGQ−QMC-GC means (sample SD): " + "; ".join(
    f"{r['protocol']} {r['metric']} {r['mean']:+.3f}±{r['sd']:.3f}" for _,r in s.iterrows()) + ".")
add("")
add("Both arms improve over B0 on P0 A_last/A_inc/F_last and on P3 A_last/A_inc; QMC-GC accounts for almost all of it "
    "(e.g. P0 A_last PGQ−B0 +1.66 vs QMC-GC−B0 +1.61; P3 +0.93 vs +0.89). The persistence-specific contrast is near zero "
    "and seed-inconsistent; P3 F_last PGQ−QMC-GC −0.157 is driven by seed 2 (−0.49).")
add("")
add("## 3. Deployed-readout diagnostics")
add("")
add("Stage-0.1 parity was verified before training. Live telemetry used `readout_kind=official_normalized_mahalanobis` "
    "pre-LEBT and `lebt_raw_ca_gate` after onset (`beta=0.08`, no hybrid in these runs). A post-hoc analysis correction "
    "was required because the live telemetry used `stage=len(task_offset)-1`, marking every seen class as old; old/new "
    "all-prototype accuracies were recomputed from saved per-class counts using the correct trained-task index. "
    "Restricted old-prototype accuracy is **not recoverable** from the saved per-class counts and is reported as unavailable "
    "for Stage 1; the live telemetry stage index is fixed in diagnostics code after these runs.")
add("")
add("| proto | metric | n | mean Δ(PGQ−QMC-GC) | median | q25..q75 | frac positive |")
add("|---|---|---:|---:|---:|---|---:|")
for _,r in t.iterrows():
    add(f"| {r['protocol']} | {r['metric']} | {int(r['n'])} | {r['mean']:+.5f} | {r['median']:+.5f} | "
        f"{r['q25']:+.5f}..{r['q75']:+.5f} | {r['frac_positive']:.2f} |")
add("")
add("Old-query all-prototype accuracy deltas are ≈0.0004 (P0) and ≈0.00004 (P3) with medians 0 and ~40–43% positive seeds; "
    "class-balanced true-class margin deltas are noisy (P0 mean +0.11, median ~0; P3 mean +5.02, median +0.58, max 39), "
    "consistent with a few high-margin classes rather than a broad decision improvement. "
    "No B0 margin comparison is claimed: no B0 deployed-readout margin telemetry exists and no baseline rerun is authorized.")
add("")
add("## 4. Mechanism signature and task-age")
add("")
add("Birth and hop-1 class-hash dictionaries match in all 6 protocol/seed pairs; 156 adapt boundaries at hop≥2 have "
    "diverging state hashes, confirming the persistence mechanism is active. Mapped cloud skewness grows with stage for PGQ "
    "(P0 seed0 0.072→0.114) while QMC-GC decreases (0.072→0.057) — the intended non-Gaussian structure is retained, "
    "but it does not translate into a consistent old-query decision gain. Per-stage paired telemetry deltas are in "
    "`analysis/stage_telemetry_deltas.csv`; per-class hop-level values in `analysis/hop_class_diagnostics.csv`.")
add("")
add("## 5. Resource and run outcomes")
add("")
add("| proto | variant | boundaries | mean transport wall (s) | max host RSS (MB) |")
add("|---|---|---:|---:|---:|")
for _,r in res.iterrows():
    add(f"| {r['protocol']} | {r['variant']} | {int(r['n_boundaries'])} | {r['transport_wall_mean']:.2f} | {r['host_rss_max']:.0f} |")
add("")
add("Persistent cloud memory: 100×10000×64 float32 = 256,000,000 B (~244 MiB) plus 2.56 MB design; "
    "CUDA max allocated ≈1.4–1.7 GB. PGQ transport was not slower than QMC-GC in this implementation "
    "(P0 0.92 vs 1.44 s/boundary; P3 0.96 vs 1.07 s/boundary). Total matrix wall time 3603.6 s plus retry ~1800 s.")
add("")
add("## 6. 10ep verdict and handoff")
add("")
add("- **P0:** PGQ and QMC-GC both beat B0 on A_last/A_inc/F_last; PGQ−QMC-GC is +0.07 A_last, +0.02 A_inc, "
    "−0.06 F_last (mixed seeds). Persistence-specific benefit not established.")
add("- **P3:** both arms beat B0 on A_last/A_inc; F_last mixed; PGQ−QMC-GC +0.04 A_last, +0.02 A_inc, −0.16 F_last "
    "(seed-2 outlier). Persistence-specific benefit not established; no protocol-opposed canonical direction, but no positive decision bridge.")
add("- Under R343 §6 this is the pattern 'PGQ changes cloud shape but actual old-query decisions do not improve': "
    "**closure-to-decision bridge not supported at 10ep**. No promotion is implied. Executor returns the evidence and stops; "
    "30ep and 200ep remain unauthorized.")
add("")
add("Evidence: `outputs/analysis/*.csv`, `stage1_analysis.json`, `mechanism_signature.json`, run manifests, "
    "preflight, and per-run logs (`outputs/logs/`).")
out=os.path.join(OUT,"R343_STAGE1_REPORT.md")
open(out,"w",encoding="utf-8").write("\n".join(L)+"\n")
print("wrote",out,len(L),"lines")
