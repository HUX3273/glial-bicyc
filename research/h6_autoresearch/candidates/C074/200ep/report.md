# H6 200ep two-seed validation — 3e2b536147e6

- stage: `200ep`  variant: `H6-AR`  seeds: `[0, 1]`
- code SHA: `3e2b536147e670a70c746673df5307fc30363518`  branch: ``
- manifest sha256: `d459c6495caec7159ab98de3b7f348e1f41f875173a7df6f96794eb7f183ac3c`
- config sha256: `a8b73ed1144f55f67548ce3dc012058eeb3009e3c7d4436c2bc279ea9a38e54e`  result sha256: `39a5e4e5a19d34e52351d79164212d6cc0d6bd40d09dcb094e4016938b9df2b7`
- gate verdict: **ALGORITHM_GATE_FAILED**  gate rule: v3_strict_final_acceptance_v3twoseed: integrity OK AND all six (P0,P3 x A_last,A_inc,F_last) 2-seed (0,1) mean signed deltas strictly > 0 AND per-seed terminal task coverage >= 80% for seed0 and seed1 on both P0 (>=8/10) and P3 (>=16/20); any tie fails
- gate reasons: P0.d_A_last not > 0 (-0.1600); coverage P0 seed0 6/10 < 8/10 (80%); coverage P0 seed1 6/10 < 8/10 (80%); coverage P3 seed0 9/20 < 16/20 (80%); coverage P3 seed1 10/20 < 16/20 (80%)

## P0

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 53.050 | 65.807 | 16.730 | - |
| Candidate | 0 | 52.280 | 66.461 | 16.480 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 0 | -0.770 | +0.654 | +0.250 | - |
| B0-H6WEIGHT | 1 | 52.910 | 65.917 | 16.450 | - |
| Candidate | 1 | 53.360 | 67.058 | 15.050 | 6/8 |
| Paired delta (cand-B0; F=B0-cand) | 1 | +0.450 | +1.141 | +1.400 | - |
| 2-seed mean delta | mean | -0.160 | +0.897 | +0.825 | 5/8 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [6, 6]

## P3

| item | seed | A_last | A_inc | F_last | terminal coverage |
|---|---|---|---|---|---|
| B0-H6WEIGHT | 0 | 42.720 | 57.798 | 21.640 | - |
| Candidate | 0 | 43.160 | 58.185 | 16.630 | 9/16 |
| Paired delta (cand-B0; F=B0-cand) | 0 | +0.440 | +0.387 | +5.010 | - |
| B0-H6WEIGHT | 1 | 43.390 | 58.158 | 22.490 | - |
| Candidate | 1 | 43.350 | 58.325 | 17.120 | 10/16 |
| Paired delta (cand-B0; F=B0-cand) | 1 | -0.040 | +0.167 | +5.370 | - |
| 2-seed mean delta | mean | +0.200 | +0.277 | +5.190 | 10/16 |

- seed-direction consistency: A_last=mixed A_inc=same_positive F_last=same_positive
- per-seed terminal coverage: [9, 10]

## Statistical caveat
Two seeds (0, 1) satisfy the pre-registered stage-200 engineering acceptance rule.
They do **not** by themselves establish broad statistical significance or
robustness across the full random-seed distribution; every individual
seed, paired delta and complete acc_tag matrix is reported so the evidence
can be audited without hiding single-seed regressions.

---

## Read-only raw-artifact recovery addendum (2026-12-27, taskbook a819b571)

- Execution class: **read-only archival/export only**; no training, no algorithm/code edits, no GPU use.
- Comparator identity preserved: **B0-H6WEIGHT** (NOT official B0); `lambda_bi=2.95` on both candidate and baseline, P0/P3 seeds 0/1.
- Recovered authoritative 200ep artifacts already existed locally in evidence commit `7f08d218` (unpushed due to TLS), plus server `summary.json` / `b0_summary.json` / run manifests / diag telemetry; all 4 cells verified matrix-equal, finite, and canonical-metric-equal to archived values (max discrepancy < 1e-6).
- Exact paired matrix source paths and SHA-256 (canonical matrix JSON SHA-256, and raw file SHA-256 in `source_artifact_integrity.json`):
- P0 seed0 candidate `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P0_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P0_s0/summary.json` / B0-H6WEIGHT `/data/hxz/fsccl74_h6_autoresearch/runs/B0H6W_200ep_20261213/B0-H6WEIGHT-P0_s0_73c9717621cf_H6W200_20261213/b0_summary.json`
- P0 seed1 candidate `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P0_s1/attempt1/H6-RESET_s1_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P0_s1/summary.json` / B0-H6WEIGHT `/data/hxz/fsccl74_h6_autoresearch/runs/B0H6W_200ep_20261213/B0-H6WEIGHT-P0_s1_73c9717621cf_H6W200_20261213/b0_summary.json`
- P3 seed0 candidate `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s0/summary.json` / B0-H6WEIGHT `/data/hxz/fsccl74_h6_autoresearch/runs/ALIGNED200_P3_20261214/B0-H6WEIGHT-P3_s0_73c9717621cf_ALIGNP3200/b0_summary.json`
- P3 seed1 candidate `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s1/attempt1/H6-RESET_s1_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s1/summary.json` / B0-H6WEIGHT `/data/hxz/fsccl74_h6_autoresearch/runs/ALIGNED200_P3_20261214/B0-H6WEIGHT-P3_s1_73c9717621cf_ALIGNP3200/b0_summary.json`
- Derived taskwise vectors `I`, `P_C`, `P_B`, `R`, `D` (both seeds, seed mean, sign agreement, coverage) are in `taskwise_decomposition.json`; `R` is named *relative post-training advantage*, not recovery.
- Existing APG/LEBT/PGQ telemetry exported byte-for-byte under `telemetry/{P0,P3}/seed{0,1}/`; missing items listed explicitly in `telemetry_inventory.json`. R359/R346 boundary state tensors remain absent (Stage A).
