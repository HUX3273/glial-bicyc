# R344 Stage 2 — QMC-GC deterministic transport, 30ep validation (stop for Brain)

**Status:** 9 new 30ep jobs complete (6 candidate + 3 matched P3 B0 baseline; 3 initial B0 attempts lost to CUDA OOM and preserved, then retried successfully). P0 B0 30ep cells reused. **No 200ep started.**

## 1. Identity and preservation

- Executor HEAD `56bab2f78020002de2ba500e3cf43c41f42ababd` for all candidate runs; source manifest SHA256 `84030c0e7d4f581fe107576692a8c3cb10e1528bb6ef92e5571c3d0e167d6ddb`; clean tree at Stage 0. PR #34 merged `d39fb64..d27b452`; Stage-0 audit `1a22bd7` + log `56bab2f` pushed.
- QMC-GC run identity: `GLIA_H6_VARIANT=QMC-GC`, N=10000, S=64, full covariance, Bayes, normalize on, `lambda_bi=2.95`, 30ep total. Same Z SHA256/quadrature seed within each paired protocol/seed. Persistent cloud count verified zero in Stage-0 audit (no state change in algorithm).
- B0 P0 30ep: 3/3 exact identity verified in R341 Stage 0 and reused, not rerun. B0 P3 30ep: 3/3 new runs via `run_b0_official.py`, arm `B0-H6WEIGHT`, official commit `73c9717621cfdb9d47d2a07b74809b1c2156a046`, `lambda_bi=2.95`, 30ep. First 3 attempts failed with CUDA OOM in 20s (logs + partial dirs preserved in `_aborted_stage2_b0_oom_20261218`); identical-config retries in `runs/B0_P3_STAGE30_R344_RETRY1` succeeded (1821.8 s each).
- Candidate matrix wall time 3583.6 s; baseline retries 1821.8 s. All logs in `outputs/logs/`.

## 2. Canonical 30ep results (recomputed with `src/official_metrics.py`)

| proto | metric | B0 mean | QMC-GC mean | delta mean ± SD | seed deltas | 3/3 positive? |
|---|---|---:|---:|---:|---|---|
| P0 | A_last | 34.327 | 34.560 | +0.233 ± 0.194 | +0.34, +0.01, +0.35 | yes |
| P0 | A_inc | 47.067 | 47.225 | +0.158 ± 0.116 | +0.286, +0.061, +0.126 | yes |
| P0 | F_last | 9.427 | 9.290 | −0.137 ± 0.680 | −0.04, +0.49, −0.86 | 2/3 lower |
| P3 | A_last | 19.910 | 21.637 | +1.727 ± 0.491 | +1.99, +1.16, +2.03 | yes |
| P3 | A_inc | 34.453 | 35.276 | +0.823 ± 0.263 | +0.521, +0.943, +1.004 | yes |
| P3 | F_last | 11.147 | 10.773 | −0.373 ± 0.724 | −1.20, +0.15, −0.07 | 2/3 lower |

## 3. R344 hard gate decision

| protocol | three aggregate metrics | per-task coverage (mean paired final-row Δ ≥ 0) | gate |
|---|---|---|---|
| P0 | PASS (A_last +0.233, A_inc +0.158, F −0.137) | **6/10** (need ≥8/10) | **FAIL** |
| P3 | PASS (A_last +1.727, A_inc +0.823, F −0.373) | **16/20** (need ≥16/20) | PASS |

P0 per-task deltas (pp): `+2.03, −0.43, +1.10, +0.23, +0.30, −1.63, +0.43, +1.73, −0.93, −0.50`.
P3 per-task deltas (pp): `+1.73, −1.73, −1.33, +2.87, +0.80, −1.93, +2.27, −0.47, +2.40, +5.13, +0.33, +0.40, +1.40, +5.73, +3.13, +1.53, +6.47, +1.27, +2.87, +1.67`.

**Protocol robustness is not demonstrated: P0 fails the frozen 80% task-coverage gate despite passing the three aggregate inequalities.** No cross-protocol averaging or retuning was applied. Per R344 §5.4/§6, QMC-GC is **not eligible for 200ep**. No 200ep was started.

## 4. Deployed-readout telemetry (candidate only, corrected stage indexing)

Readout branches behave as specified: `official_normalized_mahalanobis` before LEBT and `lebt_raw_ca_gate` after onset (beta 0.08, no hybrid in the frozen config). Mean accuracies by branch:
- P0 official: old-query all-proto 0.503, old-query old-proto 0.546, new-query all-proto 0.518, all-seen 0.508; P0 LEBT: 0.390 / 0.411 / 0.414 / 0.393.
- P3 official: 0.527 / 0.561 / 0.460 / 0.505; P3 LEBT: 0.270 / 0.281 / 0.324 / 0.274.

No B0 deployed-readout margin telemetry exists for either reused or newly run baseline; no B0 margin comparison is claimed. Raw per-class counts/correct/margins and old-vs-new confusion are in `outputs/analysis/deployed_telemetry.csv`.

## 5. Transport estimator diagnostics

- Z seed hashes per seed match Stage 0: s0 `f542c7f9…`, s1 `c0bb18f9…`, s2 `5c58cfca…`; quadrature seeds 1048827032 / 217185375 / 3374000616.
- QMC-GC persists no cloud (Stage-0 audit); each boundary regenerates the cloud from the current Gaussian and discards it. Mapped skew/kurtosis means: P0 0.039/0.043, P3 0.036/0.040.
- Transport wall time: P0 adapt ≈1.154 s/boundary, P3 ≈0.967 s/boundary; host RSS ≈3.06–3.07 GB. No non-finite states, jitter/fallback counts recorded in `outputs/analysis/transport_diagnostics.csv`.
- Optional frozen-map numerical calibration remains `NOT_AVAILABLE` (no R343 adapter/Gaussian snapshots); no claim of a formal QMC convergence advantage.

## 6. Conclusion and handoff

At 30ep, deterministic Gaussian cubature reproduces the 10ep A_last/A_inc gains with larger P3 magnitude and improved F_last on both protocol means, but **P0 task-level coverage (6/10) misses the frozen 80% gate**, so the candidate does not satisfy R344's protocol-generalized eligibility. Treat this as suggestive numerical-transport evidence, not a validated 200ep candidate. Return to Brain for the next decision; do not increase N, tune the cubature design, or add a decision loss under R344.

Evidence: `outputs/analysis/*.csv`, `stage2_gate.json`, run manifests, per-run logs, aborted-attempt dirs on the server.
