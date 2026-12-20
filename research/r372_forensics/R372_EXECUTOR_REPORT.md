# R372 Executor Report — QMC-GC-C003-SBGCP

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates
(8/10); P3 failed `F_last` (13.19 vs B0 12.78, +0.41) and 70% coverage (13/20). Per taskbook,
**stop and report**; no tuning, no Stage 2 30ep, no 200ep.

**Candidate identity.** Branch `brain/r372-qmc-gc-c003-sbgcp`, PR #56, exact HEAD
`2b82329ed8b23da66521f2e4ddcfa7c6ef9f1abb`, clean worktree, parent `91e770d4`. PR remains
Draft and unmerged; no historical branch modified.

## 1. Stage 0

- Focused (`tests.test_h6_sbgcp tests.test_h6_sgcp tests.test_h6_invariant_ops`): **49/49 OK**.
  Full CPU suite: **140/140 OK**.
- Config: `QMC-GC-C003-SBGCP` registered; `use_sbgcp=True`, `use_sgcp=False`,
  `disable_apg_routing=False`, `spectral_basis_mode=efm_grad`, adaptive rank 2–12, soft mask ON,
  `quadrature_state_mode=qmc_gaussian_closure`; `lambda_bi=2.95`, margin/probes OFF.
- C003 router, QMC-GC closure, LEBT and plastic/KD dual paths active. Dual gradients are
  consumed by one custom autograd backward (no hook-order dependency); spectral-block grouping,
  alignment-mode preservation, non-expansive contraction, per-sample isolation, zero-norm
  identity, fail-closed, basis-sign/rotation invariance and telemetry JSON tests pass.
- Runner seed and PGQ diagnostic allowlists both explicitly include the full candidate string.
  Zero-epoch identity probe (`env.json`, seed 0) confirmed `GLIA_H6_RUN_SEED=0`,
  `GLIA_H6_VARIANT=QMC-GC-C003-SBGCP`, and both PGQ diagnostic files exist.
- FROZEN_H6_EFF, official evaluator, B0 and `official_metrics.py` unchanged.

## 2. Stage 0→1 runtime incident (not a performance result)

The first P0 attempt was placed on GPU0 and aborted with `CUDA error: an illegal instruction was
encountered` in `torch.cov` during adapter work (rc=1, ~158s). Its log, manifest and run dir
were archived as `*_GPU0_CUDA_ERROR` and are excluded from performance evidence. P0 was rerun
on GPU3 successfully; P3 ran on GPU3 in the first wave. The R371 200ep × 3 seeds experiment
occupied GPU1/GPU2 concurrently and was not disturbed.

## 3. Stage 1 — 10ep seed0 (valid runs)

P0 `R372_SBGCP10_P0_s0` (GPU3 rerun, rc=0), P3 `R372_SBGCP10_P3_s0` (GPU3, rc=0). Baseline:
existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.96 | 17.53 | PASS (+1.43) |
| P0 | A_inc | 30.498 | 30.094 | PASS (+0.405) |
| P0 | F_last | 8.76 | 10.24 | PASS (−1.48) |
| P0 | terminal positive tasks | **8/10** | — | PASS |
| P3 | A_last | 8.62 | 7.42 | PASS (+1.20) |
| P3 | A_inc | 21.737 | 20.947 | PASS (+0.790) |
| P3 | F_last | **13.19** | 12.78 | **FAIL (+0.41)** |
| P3 | terminal positive tasks | **13/20** | — | **FAIL (<14)** |

P0 terminal deltas (pp): `[+2.9, +0.7, +3.3, +0.7, +2.9, −0.3, +5.7, +0.7, +0.8, −3.1]`
→ 8/10 positive.
P3 terminal deltas (pp): `[−1.4, +1.8, −1.0, +1.2, +4.2, +1.2, +6.2, +0.6, −2.0, +2.0,
+0.6, 0.0, +8.0, −2.8, −3.0, +2.4, +2.6, +3.0, +2.0, −1.6]` → 13/20 positive (task 12 zero).

### SBGCP diagnostics (mean over batch records)

- P0 (100 records): conflict fraction 0.517, gate mean 0.062, block count 6.0,
  plastic norm 0.0320 → 0.0318, KD norm unchanged; per-mode conflict ~0.50–0.53,
  attenuation 0.099 → 0.020 across modes.
- P3 (300 records): conflict fraction 0.515, gate mean 0.095, block count 3.93,
  plastic norm 0.0361 → 0.0359, KD norm unchanged; per-mode conflict ~0.50–0.53,
  attenuation 0.113 → 0.062 across modes.
- Zero-norm fraction 0.0 in both. The spectral-block operator activated and remained
  non-expansive, but did not clear the registered P3 gates.

## 4. Stop decision

- No threshold tuning, no baseline rerun, no shared QMC/Cholesky/C003 modification.
- Stage 2 (30ep × 3 seeds) and 200ep not started.
- Return to Brain with complete Stage 0/1 evidence and per-mode diagnostics.

## 5. Deliverables preserved

- `research/r372_forensics/`: report, Stage 0 verification, identity probe log,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/sbgcp_diagnostics.json`, manifests, launch/rerun/analysis scripts.
- Raw matrices, logs, manifests and APG/SBGCP diagnostics on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R372_SBGCP10_{P0,P3}_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r372_runs/logs/`.
- GPU0 CUDA-fault attempt archived as `*_GPU0_CUDA_ERROR`; not counted as a performance sample.
