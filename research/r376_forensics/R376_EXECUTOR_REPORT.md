# R376 Executor Report — QMC-GC-C016-RMT-LBMT

**Status:** `STAGE 0/1/2 COMPLETE; STAGE 2 FALSIFIES THE CANDIDATE; STOPPED BEFORE 200ep`.
PR #60 (`brain/r376-qmc-gc-lbmt-readout-margin-balance`) remains Draft and unmerged.
No coefficient sweep, no ablation, no next candidate, no 200ep run was started.

## 1. Branch, source identity, and the one Stage 0 implementation fix

- Brain branch/PR head: `a96bfcb7a1f7fde28a7800100fad6abb2df226dc` (PR #60, base R375
  `71da5015ddd77b5835c348161c8c5ac52d322582`).
- **Stage 0 failure on the Brain head:** `python -m py_compile` failed with
  `SyntaxError: '[' was never closed` at `src/approach/glia61/config.py:372`
  (`candidate_h6_config_ids()` return literal had lost its closing `]`; R375 had it).
  This is a one-character mechanical typo with no algorithmic content.
- **Executor fix:** commit `ad137371a1f37a85d02e3715cf90184cb2f39c4d` on branch
  `executor/r376-stage0-fix` appends only the missing `]` (`1 insertion, 1 deletion`).
  All subsequent checks and all 8 training runs executed at `ad13737` on server worktree
  `/data/hxz/fsccl74_h6_autoresearch/repo_r376` (clean). Brain branch was not modified.
- After the fix: `py_compile` rc=0; targeted
  `tests.test_h6_margin_transport tests.test_h6_readout_moment tests.test_h6_invariant_ops`
  **43/43 OK**; full CPU suite **134/134 OK**.

### Stage 0 verification (`outputs/stage0_static.json`, `outputs/stage0_verification.json`)

- Candidate registered; config = QMC-GC closure, C016 `mahalanobis_predictive_fisher`
  basis, adaptive rank 2–12, soft spectral mask, RMT on, LBMT on, native APG on
  (`disable_apg_routing=False`), SGCP/SBGCP/joint/decision-transport off.
  Config diff vs R375 `QMC-GC-C016-RMT` is exactly `use_long_horizon_margin_transport`.
- `validate_quadrature_config` returns `qmc_gaussian_closure`, run seed derived from run
  seed; runner seed and PGQ-diag allowlists include `QMC-GC-C016-RMT-LBMT`; `lambda_bi=2.95`.
- Source contract: LBMT called on the live `A_g`/`D_g` cycle; dose reference is
  `L_new2old.detach()`; combined D anchor is `0.5 * (L_new2old + _lbmt)`; state/probes reset
  in `build()`; fail-closed reference-coverage and live-probe checks present; margin module
  imports only `torch`/`typing` (no replay/images); evaluator/readout untouched (9 changed
  files vs R375, none of `bicyc.py`, `official_metrics.py`, `main_incremental.py`).
- Gradient locality (controller method on realistic A/D MLPs, 12 classes, S=16, normalized
  readout): loss finite; adapter grad norm 5.746, distiller grad norm 6.543, both finite and
  non-zero; `means`/`precision`/`margin_ref` require_grad=False and receive no grad;
  competitor indices detached; identity map loss 2.2e-11; first-call dose scale matches
  `dose_ref/raw` exactly (scaled = 3.0); class-permutation equivariance and K=4 no-self
  competitor checks pass (unit tests).
- Zero-epoch identity probe (P0, seed 0): variant `QMC-GC-C016-RMT-LBMT`, run seed 0,
  `lambda_bi=2.95`, QMC-GC closure / run seed 0, runtime commit `ad13737`, source manifest
  `a9b38d17…` (53 files); `pgq_s0.jsonl` and `pgq_eval_s0.jsonl` created; rc=0.
  `FSCCL74_IDENTITY_WARN` (`run_config_hash` recompute 63aa763b vs recorded 6f27919e) is
  the same pre-existing advisory schema issue seen in R374 (candidate key
  `GLIA_H6_VARIANT` recorded; identity of record is frozen base hash + candidate key +
  manifest + runtime commit, all matching). Under `--nepochs 0` the task-5 `glial_diag`
  record is skipped with the caught message `R375 live loss probe r375_ang_raw is
  missing/non-finite` because no training batch ran; this is expected for the zero-epoch
  probe and did not occur in any real-training run.

## 2. Stage 1 — 10ep no-collapse screen (seed 0)

Baseline reused: exact matched B0-H6WEIGHT 10ep seed0 canonical cells (P0 17.530 /
30.094 / 10.240; P3 7.420 / 20.947 / 12.780). No R375 control baseline exists on the
server (R375 was never executed), so no R375 comparison is claimed.

| protocol | cand A_last | cand A_inc | cand F_last | ΔA_last | ΔA_inc | ΔF_last | P_w (Δ) | diag (Δ) | coverage |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 s0 | 17.850 | 30.255 | 10.460 | +0.320 | +0.162 | +0.220 | 28.31 (+0.54) | 28.17 (+0.40) | 4/10 |
| P3 s0 | 7.210 | 20.277 | 14.470 | −0.210 | −0.671 | +1.690 | 21.68 (+1.48) | 21.42 (+1.51) | 10/20 |

- **Screen result: PASS** (neither protocol has both ΔA_last and ΔA_inc below −2pp;
  implementation live and finite). F_last/coverage are context only at Stage 1, but both
  were already unfavourable (P3 F_last +1.69, coverage 10/20).
- Both runs rc=0, identity checks all pass (variant, seed, lambda_bi=2.95, QMC-GC mode/seed,
  runtime commit `ad13737`, manifest `a9b38d17…`, run_config_hash `6f27919e…`, base hash
  `2d93f81d…`). Logs contain only the benign identity recompute warning.
- **Live LBMT diagnostics** (`outputs/stage1_diag_summary.json`):
  - P0 eligible tasks 5–9: `lbmt_active=true`, `lbmt_n_classes` 50→90 (= n_old),
    `lbmt_n_competitors=4`, `lbmt_diag_complete=true`, `r375_diag_complete=true`,
    `old_basis_src=mahalanobis_predictive_fisher`; 170 batches/task (17×10, reset per task).
  - P3 eligible tasks 5–19: n_classes 25→95, K=4, all complete; 80 batches/task (8×10).
  - LBMT scale mean 27.4 (P0) / 28.1 (P3), max 33.8 / 52.4 (cap 1e4 → no saturation);
    all probes finite; first eligible task t=5 verified directly.

## 3. Stage 2 — 30ep × seeds 0/1/2 (six runs, all rc=0)

Matched B0-H6WEIGHT 30ep baselines reused from `canonical_cells_full_30ep.json`.
Per-run identity all pass; run_config_hash `6f27919e…`, base hash `2d93f81d…`,
source manifest `a9b38d17…`, runtime commit `ad13737`.

### Canonical metrics (candidate − B0)

| protocol | metric | mean Δ | std Δ | per-seed Δ (s0, s1, s2) | verdict |
|---|---|---:|---:|---|---|
| P0 | A_last | **−1.100** | 0.095 | −1.160, −1.150, −0.990 | all 3 seeds negative |
| P0 | A_inc | −0.033 | 0.075 | +0.026, −0.117, −0.006 | flat |
| P0 | F_last | **+2.807** | 0.712 | +3.350, +3.070, +2.000 | all worse |
| P0 | ΔP_w | +1.707 | 0.618 | +2.190, +1.920, +1.010 | peak higher |
| P0 | Δdiagonal | +1.750 | 0.567 | +2.190, +1.950, +1.110 | current-task accuracy higher |
| P0 | coverage | 4 / 6 / 6 | — | threshold 8/10 | **FAIL** |
| P3 | A_last | **−2.280** | 0.200 | −2.450, −2.060, −2.330 | all 3 seeds negative |
| P3 | A_inc | **−1.549** | 0.331 | −1.681, −1.171, −1.794 | all 3 seeds negative |
| P3 | F_last | **+2.987** | 0.247 | +3.260, +2.780, +2.920 | all worse |
| P3 | ΔP_w | +0.707 | 0.111 | +0.810, +0.720, +0.590 | peak higher |
| P3 | Δdiagonal | +0.620 | 0.352 | +0.990, +0.290, +0.580 | current-task accuracy higher |
| P3 | coverage | 8 / 10 / 8 | — | threshold 16/20 | **FAIL** |

Per-seed absolute canonical metrics:

| run | A_last | A_inc | F_last | B0 A_last | B0 A_inc | B0 F_last | coverage |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 s0 | 32.94 | 46.773 | 12.48 | 34.10 | 46.748 | 9.13 | 4/10 |
| P0 s1 | 33.57 | 47.537 | 12.82 | 34.72 | 47.654 | 9.75 | 6/10 |
| P0 s2 | 33.17 | 46.792 | 11.40 | 34.16 | 46.798 | 9.40 | 6/10 |
| P3 s0 | 17.69 | 33.274 | 14.46 | 20.14 | 34.955 | 11.20 | 8/20 |
| P3 s1 | 17.99 | 33.120 | 13.93 | 20.05 | 34.291 | 11.15 | 10/20 |
| P3 s2 | 17.21 | 32.319 | 14.01 | 19.54 | 34.113 | 11.09 | 8/20 |

The identity `ΔF_last = ΔP_w − ΔA_last` holds exactly for every run
(e.g. P0 s0: +3.35 = +2.19 − (−1.16); P3 s0: +3.26 = +0.81 − (−2.45)).
The candidate raises the historical peak/current-task diagonal but loses more at the
terminal point: terminal accuracy falls, forgetting rises.

### Task-level negative tail and trajectories

Per-task terminal delta (`candidate terminal − B0 terminal`, pp; full per-seed table in
`outputs/stage2_terminal_deltas.csv`, means in `outputs/stage2_*_records.json`):

- **P0** task means (s0/s1/s2 mean):
  t0 **−13.27** (all 3 negative), t1 −5.47 (3/3), t2 −1.90 (3/3), t3 +0.27 (1/3),
  t4 −2.00 (3/3), t5 +4.17 (0/3), t6 +0.57 (1/3), t7 +2.27 (0/3), t8 +1.20 (0/3),
  t9 +3.17 (0/3). Tasks with mean<0: `{0,1,2,4}`; 9/30 task-seed cells below −2pp;
  worst cell task0 s0 −16.1pp.
- **P3** task means:
  t0 **−24.27** (3/3), t1 −4.53 (3/3), t2 −4.47 (3/3), t3 −4.53 (3/3), t4 −2.27 (2/3),
  t5 −5.00 (3/3), t6 −1.20, t7 −0.60, t8 −7.33 (3/3), t9 −7.93 (3/3),
  t10 +4.13, t11 +1.40, t12 +1.53, t13 +0.40, t14 +5.33, t15 −1.60, t16 +0.27,
  t17 +1.07, t18 −0.53, t19 +4.53. Tasks with mean<0: 12/20; 26/60 cells below −2pp;
  worst cell task0 s0 −25.6pp.
- Diagonal trajectory deltas confirm the split: P0 tasks 5–9 gain +1.9 to +5.4pp diagonal
  (LBMT-era tasks), while task0 diagonal is identical to B0 (84.3/84.5/84.0 P0;
  89.6/91.6/90.8 P3) but its **terminal** accuracy collapses (P0 task0 36–40 vs B0 50–52;
  P3 task0 22.6–25.8 vs B0 44.8–50.8). So the negative tail did not shrink — it worsened
  and is concentrated in the earliest tasks, while later-task acquisition improved.

### LBMT / RMT diagnostics (all 6 runs)

- Activation/finiteness: every eligible task (P0 5 per run; P3 15 per run) has
  `lbmt_active=true`, `lbmt_diag_complete=true`, `r375_diag_complete=true`,
  `old_basis_src=mahalanobis_predictive_fisher`, `lbmt_n_classes = n_old` (P0 50→90,
  P3 25→95), `lbmt_n_competitors=4`; all required probes finite; no `glial-diag dump failed`
  in any training log; no CUDA/OOM faults.
- Task-local reset: `lbmt_loss_scale.*.n` is exactly 510 batches per task for P0 (17×30)
  and 240 for P3 (8×30), identical across eligible tasks (no cumulative leakage).
- Class-loss dispersion (mean across seeds, full table `outputs/stage2_lbmt_by_task.csv`):
  - P0 t5→t9: mean 0.0031→0.0343, std 0.0025→0.0230, max 0.0122→0.1069; std/mean
    0.65–0.81, max/mean 3.17–3.92.
  - P3 t5→t19: mean 0.0047→0.0318, std 0.0037→0.0257, max 0.0160→0.1370; std/mean
    0.68–0.81, max/mean 3.19–3.89.
  - Concentration (`max ≈ 3–4× mean`, `std ≈ 0.7× mean`) persists and absolute loss grows
    as old classes accumulate; the variance term did not collapse it. Without an executed
    R375 control no "lower than R375" claim is made.
- Dose scales: LBMT scale mean 28.1–50.5 across runs, per-task means 19–66, global max
  84.5 (cap 1e4 → no saturation, no non-finite). RMT reference loss mean 0.45 (P0) /
  1.42–1.52 (P3); LBMT scaled mean 0.32–0.33 (P0) / 0.67–0.95 (P3), so the combined
  `0.5*(RMT+LBMT)` stays on the RMT reference scale (≈0.87× P0, 0.74–0.82× P3).
  `lbmt_margin_abs_error` stays 0.003–0.008.

## 4. Decision (taskbook §7)

**R376-LBMT is NOT supported and is stopped at Stage 2.** It fails the falsification
criteria on every substantive axis:

1. Task-level negative tail and coverage do **not** improve vs matched B0 — coverage is
   4/6/6 (P0, need 8/10) and 8/10/8 (P3, need 16/20), and the worst degradation is the
   earliest task (t0 −13.3pp mean P0, −24.3pp P3, all seeds negative).
2. Aggregate accuracy degrades on both protocols: P0 A_last −1.10pp (all seeds),
   A_inc flat; P3 A_last −2.28pp and A_inc −1.55pp (all seeds).
3. The only gains are peak/diagonal (P0 +1.71/+1.75, P3 +0.71/+0.62) and they are more
   than offset by worse F_last (+2.81pp P0, +2.99pp P3); `ΔF = ΔP_w − ΔA_last` confirms
   this is a higher-peak/more-forgetting trade, not better retention.

No 200ep, no coefficient sweep, no ablation, no new candidate; PR #60 not merged.
Per taskbook, all results and exact source identity are returned to Brain.

**Important attribution limitation:** no executed R375 (`QMC-GC-C016-RMT`) baseline
exists on the server (only B0-H6WEIGHT was available/reused), so the deltas above measure
the combined R375+LBMT stack against B0, not an isolated LBMT effect. Isolating R375 vs
LBMT would require an R375 control run, which was not authorized in this taskbook.

## 5. Deliverables

- `research/r376_forensics/R376_EXECUTOR_REPORT.md` (this report)
- `research/r376_forensics/stage0_verify.py`; `runs/analyze_r376.py`,
  `runs/launch_stage1_10ep.py`, `runs/launch_stage2_30ep.py`
- `research/r376_forensics/outputs/`: `stage0_static.json`, `stage0_verification.json`,
  `stage1_records.json`, `stage1_summary.json`, `stage1_diag_summary.json`,
  `stage1_terminal_deltas.csv`, `stage1_lbmt_by_task.csv`, `stage2_records.json`,
  `stage2_summary.json`, `stage2_diag_summary.json`, `stage2_terminal_deltas.csv`,
  `stage2_lbmt_by_task.csv`, manifests (Stage 1/2)
- `research/r376_forensics/identity_probe/` (runtime identity, env, config hashes,
  source manifest, summary, pgq/lebt diag for zero-epoch probe)
- `research/r376_forensics/logs/` (py_compile, targeted/full tests, identity probe,
  Stage 1/2 run logs)
- Server: `/data/hxz/fsccl74_h6_autoresearch/repo_r376` (HEAD `ad13737`),
  `r376_runs/` (scripts, manifests, outputs, logs), `runs/R376_LBMT10_*` and
  `runs/R376_30ep_*`.

Source identity: fix HEAD `ad137371a1f37a85d02e3715cf90184cb2f39c4d`, Brain base
`a96bfcb7a1f7fde28a7800100fad6abb2df226dc`, base config hash
`2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`, run config hash
`6f27919efd81f4a9b3343c99501582155fa26526a2d4860af81db9ebcc371aad`, source manifest
`a9b38d171687f2e3575f5ceb5ffc25f529f6e10dd818abeb7c8f2742763128e1`.
