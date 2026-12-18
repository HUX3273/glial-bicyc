# R343 Stage 1 — PGQ / QMC-GC 10ep screening report

**Status:** 12-run 10ep matrix complete (11 original successes + 1 preserved OOM failure + 1 successful retry). Stop for Brain review. **No 30ep or 200ep was started.**

## 1. Identity and preflight

- PR #32 (R342/R342.1) fast-forward merged `f6cd9f4..7b33695`; PR #33 (R343) merged as `7aa8f68`; Stage-0.1 diagnostics parity fix implemented as `1822527` and logged `ce6c8ad`. An unrouted-adapter `@torch.no_grad()` bug found in the first Stage-1 attempt was fixed as `f551ff286ca76bd6be0d065ab558b39d344a41f9` with wiring regression tests; all 12 valid runs use this commit.
- Source tree clean at HEAD `f551ff2`; source manifest SHA256 `9b224904f0b83ce250c20cc79b2452355f990f32ff1b9a533e9117aaf6722b9a`.
- run_config_hash: H6 base `c97379ecb865e80c…`; PGQ `7dc3b3a4f5148ba3…`; QMC-GC `c161a2f7f5f7d2fc…`; each differs from H6 base only by `GLIA_H6_VARIANT`.
- Z identity per seed (same for PGQ and QMC-GC within a seed): s0 seed=1048827032 sha=f542c7f96062…, s1 seed=217185375 sha=c0bb18f9c4aa…, s2 seed=3374000616 sha=5c58cfcaf786….
- B0-H6WEIGHT 10ep baselines: 6/6 identity-verified, reused, not rerun. All 6 matched PGQ/QMC-GC pairs have identical Z SHA256, quadrature seed, and identical birth/hop-1 class hashes (`analysis/identity_consistency.csv`, all_ok=true).
- Preserved aborted attempts: initial driver crash before training (`_aborted_driver_crash_20261218`), no_grad bug attempts (`_aborted_stage1_nograd_20261218`), and QMC-GC P3 s2 CUDA-OOM attempt (logs + partial run dir retained; successful retry in `runs/QMC-GC_STAGE10_R343_RETRY1`).

## 2. Canonical metrics (10ep, descriptive; not promotion gates)

| proto | seed | metric | B0 | PGQ | QMC-GC | PGQ−B0 | QMC-GC−B0 | PGQ−QMC-GC |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| P0 | 0 | A_last | 17.530 | 19.330 | 19.180 | +1.800 | +1.650 | +0.150 |
| P0 | 0 | A_inc | 30.094 | 30.581 | 30.583 | +0.487 | +0.490 | -0.003 |
| P0 | 0 | F_last | 10.240 | 8.760 | 8.930 | -1.480 | -1.310 | -0.170 |
| P0 | 0 | P_w | 27.770 | 28.090 | 28.110 | +0.320 | +0.340 | -0.020 |
| P0 | 1 | A_last | 17.830 | 19.300 | 19.300 | +1.470 | +1.470 | +0.000 |
| P0 | 1 | A_inc | 30.253 | 30.808 | 30.828 | +0.555 | +0.575 | -0.019 |
| P0 | 1 | F_last | 10.040 | 9.380 | 9.410 | -0.660 | -0.630 | -0.030 |
| P0 | 1 | P_w | 27.870 | 28.680 | 28.710 | +0.810 | +0.840 | -0.030 |
| P0 | 2 | A_last | 16.960 | 18.660 | 18.600 | +1.700 | +1.640 | +0.060 |
| P0 | 2 | A_inc | 29.289 | 30.040 | 29.967 | +0.751 | +0.679 | +0.072 |
| P0 | 2 | F_last | 9.900 | 8.660 | 8.640 | -1.240 | -1.260 | +0.020 |
| P0 | 2 | P_w | 26.860 | 27.320 | 27.240 | +0.460 | +0.380 | +0.080 |
| P3 | 0 | A_last | 7.420 | 8.410 | 8.350 | +0.990 | +0.930 | +0.060 |
| P3 | 0 | A_inc | 20.947 | 21.648 | 21.638 | +0.701 | +0.690 | +0.010 |
| P3 | 0 | F_last | 12.780 | 13.570 | 13.570 | +0.790 | +0.790 | +0.000 |
| P3 | 0 | P_w | 20.200 | 21.980 | 21.920 | +1.780 | +1.720 | +0.060 |
| P3 | 1 | A_last | 7.250 | 7.690 | 7.650 | +0.440 | +0.400 | +0.040 |
| P3 | 1 | A_inc | 21.204 | 21.772 | 21.735 | +0.568 | +0.531 | +0.036 |
| P3 | 1 | F_last | 13.070 | 11.900 | 11.880 | -1.170 | -1.190 | +0.020 |
| P3 | 1 | P_w | 20.320 | 19.590 | 19.530 | -0.730 | -0.790 | +0.060 |
| P3 | 2 | A_last | 7.060 | 8.410 | 8.400 | +1.350 | +1.340 | +0.010 |
| P3 | 2 | A_inc | 20.754 | 21.304 | 21.286 | +0.549 | +0.532 | +0.017 |
| P3 | 2 | F_last | 13.730 | 13.790 | 14.280 | +0.060 | +0.550 | -0.490 |
| P3 | 2 | P_w | 20.790 | 22.200 | 22.680 | +1.410 | +1.890 | -0.480 |

PGQ−QMC-GC means (sample SD): P0 A_inc +0.017±0.049; P0 A_last +0.070±0.075; P0 F_last -0.060±0.098; P0 P_w +0.010±0.061; P3 A_inc +0.021±0.014; P3 A_last +0.037±0.025; P3 F_last -0.157±0.289; P3 P_w -0.120±0.312.

Both arms improve over B0 on P0 A_last/A_inc/F_last and on P3 A_last/A_inc; QMC-GC accounts for almost all of it (e.g. P0 A_last PGQ−B0 +1.66 vs QMC-GC−B0 +1.61; P3 +0.93 vs +0.89). The persistence-specific contrast is near zero and seed-inconsistent; P3 F_last PGQ−QMC-GC −0.157 is driven by seed 2 (−0.49).

## 3. Deployed-readout diagnostics

Stage-0.1 parity was verified before training. Live telemetry used `readout_kind=official_normalized_mahalanobis` pre-LEBT and `lebt_raw_ca_gate` after onset (`beta=0.08`, no hybrid in these runs). A post-hoc analysis correction was required because the live telemetry used `stage=len(task_offset)-1`, marking every seen class as old; old/new all-prototype accuracies were recomputed from saved per-class counts using the correct trained-task index. Restricted old-prototype accuracy is **not recoverable** from the saved per-class counts and is reported as unavailable for Stage 1; the live telemetry stage index is fixed in diagnostics code after these runs.

| proto | metric | n | mean Δ(PGQ−QMC-GC) | median | q25..q75 | frac positive |
|---|---|---:|---:|---:|---|---:|
| P0 | new_query_all_proto_acc_corrected | 30 | +0.00040 | +0.00000 | -0.00100..+0.00200 | 0.40 |
| P0 | old_class_margin_mean | 30 | +0.11265 | +0.00002 | +0.00000..+0.43291 | 0.57 |
| P0 | old_query_all_proto_acc_corrected | 30 | +0.00040 | +0.00000 | +0.00000..+0.00082 | 0.43 |
| P3 | new_query_all_proto_acc_corrected | 60 | +0.00227 | +0.00000 | -0.00200..+0.00450 | 0.38 |
| P3 | old_class_margin_mean | 60 | +5.02157 | +0.57706 | +0.00000..+3.29782 | 0.68 |
| P3 | old_query_all_proto_acc_corrected | 60 | +0.00004 | +0.00000 | -0.00067..+0.00126 | 0.42 |

Old-query all-prototype accuracy deltas are ≈0.0004 (P0) and ≈0.00004 (P3) with medians 0 and ~40–43% positive seeds; class-balanced true-class margin deltas are noisy (P0 mean +0.11, median ~0; P3 mean +5.02, median +0.58, max 39), consistent with a few high-margin classes rather than a broad decision improvement. No B0 margin comparison is claimed: no B0 deployed-readout margin telemetry exists and no baseline rerun is authorized.

## 4. Mechanism signature and task-age

Birth and hop-1 class-hash dictionaries match in all 6 protocol/seed pairs; 156 adapt boundaries at hop≥2 have diverging state hashes, confirming the persistence mechanism is active. Mapped cloud skewness grows with stage for PGQ (P0 seed0 0.072→0.114) while QMC-GC decreases (0.072→0.057) — the intended non-Gaussian structure is retained, but it does not translate into a consistent old-query decision gain. Per-stage paired telemetry deltas are in `analysis/stage_telemetry_deltas.csv`; per-class hop-level values in `analysis/hop_class_diagnostics.csv`.

## 5. Resource and run outcomes

| proto | variant | boundaries | mean transport wall (s) | max host RSS (MB) |
|---|---|---:|---:|---:|
| P0 | PGQ | 57 | 0.92 | 3434 |
| P0 | QMC-GC | 57 | 1.44 | 3088 |
| P3 | PGQ | 117 | 0.96 | 3474 |
| P3 | QMC-GC | 117 | 1.07 | 3065 |

Persistent cloud memory: 100×10000×64 float32 = 256,000,000 B (~244 MiB) plus 2.56 MB design; CUDA max allocated ≈1.4–1.7 GB. PGQ transport was not slower than QMC-GC in this implementation (P0 0.92 vs 1.44 s/boundary; P3 0.96 vs 1.07 s/boundary). Total matrix wall time 3603.6 s plus retry ~1800 s.

## 6. 10ep verdict and handoff

- **P0:** PGQ and QMC-GC both beat B0 on A_last/A_inc/F_last; PGQ−QMC-GC is +0.07 A_last, +0.02 A_inc, −0.06 F_last (mixed seeds). Persistence-specific benefit not established.
- **P3:** both arms beat B0 on A_last/A_inc; F_last mixed; PGQ−QMC-GC +0.04 A_last, +0.02 A_inc, −0.16 F_last (seed-2 outlier). Persistence-specific benefit not established; no protocol-opposed canonical direction, but no positive decision bridge.
- Under R343 §6 this is the pattern 'PGQ changes cloud shape but actual old-query decisions do not improve': **closure-to-decision bridge not supported at 10ep**. No promotion is implied. Executor returns the evidence and stops; 30ep and 200ep remain unauthorized.

Evidence: `outputs/analysis/*.csv`, `stage1_analysis.json`, `mechanism_signature.json`, run manifests, preflight, and per-run logs (`outputs/logs/`).
