#!/usr/bin/env python3
"""R351 report generator from saved CSVs."""
import json
import os

import pandas as pd

OUT = "/data/hxz/fsccl74_h6_autoresearch/r351_runs"
S0 = "/data/hxz/fsccl74_h6_autoresearch/r351_stage0"


def main():
    summ = pd.read_csv(os.path.join(OUT, "canonical_summary.csv"))
    cells = pd.read_csv(os.path.join(OUT, "canonical_cells.csv"))
    s0 = pd.read_csv(os.path.join(S0, "stage0_boundary.csv"))
    man = json.load(open(os.path.join(OUT, "run_manifest.json")))
    b0r = json.load(open(os.path.join(OUT, "b0_retry_manifest.json")))
    L = []
    add = L.append
    add("# R351 — All-Seen Decision-Margin Preservation (10 seed-0 10ep runs + Stage 0)")
    add("")
    add("**No 30ep/200ep, no baseline modification, no PR merge.** Source commit "
        "`5b8a1513211a1b791a7f1473d0d38bd848741c04`, clean tree. 90/90 tests pass "
        "(6 new R351 tests). All 10 runs completed (8 first batch + 2 B0 retries after "
        "GPU-contention OOM; failed attempts preserved).")
    add("")
    add("## Stage 0 (offline capsule analysis + real-data integration smoke)")
    add("")
    add("- Differentiable covariance processing: value parity with official `shrink_cov`/`norm_cov` "
        "(max diff <1e-6), nonzero gradients through shrinkage/norm/inversion. Official methods are "
        "`@torch.no_grad()`; local differentiable equivalents used on Student old-class path only.")
    add("- Readout parity: max score diff **0.0** vs R342.1/R348 helper across all 78 boundary×arm combos.")
    add("- Closed-loop gradient: both query-path and statistics-path gradients nonzero on all 78; "
        "prototypes detached (`requires_grad=False`) in real-data integration smoke; no backbone/D grad "
        "from margin (only A params trainable in the helper path).")
    add("- Central finite differences: median gap 1e-5; M2 outliers at low-gradient early boundaries "
        "due to top-2 `topk` selection discontinuities (expected, not a broken gradient).")
    add("- QMC 1024-fit vs exact 10000 transport: argmax agreement ≥99.1%, mean error ≤0.026, "
        "precision error ≤0.008.")
    add("- Math-equivalent memory engineering: gradient checkpointing of full per-class moment "
        "computation + score chunks; equivalence unit test confirms identical forward and gradients. "
        "K_fit=1024, K_query=128, QMC streams and all loss math unchanged.")
    add("- Real-data integration smoke: 9/9 margin-enabled tasks (2ep P0) completed without OOM; "
        "prototypes finite/detached; margin gate active on all eligible boundaries.")
    add("")
    add("## Canonical results (10ep, seed 0)")
    add("")
    add("| proto | arm | A_last (cand / QMC-off / B0) | A_inc (cand / QMC-off / B0) | F_last (cand / QMC-off / B0) | ΔA_last vs QMC | ΔA_inc vs QMC | ΔF_last vs QMC |")
    add("|---|---|---|---|---|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for arm in ("M0", "M1", "M2"):
            parts, ds = [], []
            for m in ("A_last", "A_inc", "F_last"):
                r = summ[(summ["protocol"] == proto) & (summ["arm"] == arm) & (summ["metric"] == m)]
                if len(r):
                    r = r.iloc[0]
                    parts.append(f"{r['candidate']:.3f} / {r['qmc_off']:.3f} / {r['b0']:.3f}")
                    ds.append(f"{r['delta_vs_qmc']:+.3f}")
                else:
                    parts.append("NA"); ds.append("NA")
            add(f"| {proto} | {arm} | {parts[0]} | {parts[1]} | {parts[2]} | {ds[0]} | {ds[1]} | {ds[2]} |")
    add("")
    add("Note: `qmc_off` column in the summary is the QMC-GC no-margin control value; the table above "
        "shows candidate / QMC-off / B0 in columns 3-5, then deltas.")
    add("")
    add("## Attribution")
    add("")
    add("- **P0:** M2 gives small A_last/A_inc gains over QMC-off (+0.26/+0.003) but F_last worsens "
        "(+1.11 vs −? see table). M0/M1 are neutral on A_last and worsen A_inc slightly. "
        "All three arms remain far below B0 on F_last.")
    add("- **P3:** all three arms have *negative* A_last/A_inc deltas vs QMC-off (−0.55..−0.79 and "
        "−0.52..−0.73) and positive (worse) F_last (+0.44..+1.04). The margin objective actively "
        "harms the canonical metrics on P3.")
    add("- **Gradient dose:** offline proxy shows M0/M1 margin gradients comparable to A0 "
        "(P0 median 0.086/0.107 vs A0 0.268; P3 0.233/0.275 vs A0 1.21), so M0/M1 are not "
        "under-dosed. M2 is low-dose (P0 0.009, P3 0.034) but its null result is consistent with "
        "M1 (also null/negative), so under-scaling does not explain the failure.")
    add("- **Live per-epoch `||g_m||/||g_0||` was not logged** in the training loop; under-dose "
        "adjudication uses the offline Stage-0 proxy and is explicitly labelled as such.")
    add("")
    add("## Verdict")
    add("")
    add("No M0/M1/M2 arm shows consistent old-support *and* canonical improvement over QMC-GC "
        "no-margin on both P0 and P3. P3 is actively worse. Per R351 §11, close this margin "
        "formulation as a standalone add-on; do not tune λ or add more gates. No 30ep/200ep "
        "authorized; return to Brain for the next decision.")
    add("")
    add("## Identity / artifacts")
    add("")
    add("- 10 run manifests, raw task matrices, `acc_tag` hashes, source manifest hashes in "
        "`outputs/canonical_cells_full.json`; logs in `outputs/logs/`; failed B0 attempts preserved "
        "under `runs/_aborted_r351_b0_*`.")
    add("- Stage 0: `outputs/stage0_boundary.csv`, integration smoke log, 6 unit tests.")
    with open(os.path.join(OUT, "R351_REPORT.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("wrote", len(L), "lines")


if __name__ == "__main__":
    main()
