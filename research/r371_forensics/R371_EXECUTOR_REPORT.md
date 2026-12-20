# R371 Executor Report — QMC-GC-C003-SGCP

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates
(8/10); P3 passed A_last/A_inc and 14/20 coverage but failed `F_last` (12.84 vs B0 12.78,
+0.06 — the narrowest gap in this series). Per taskbook, **stop and report**; no tuning,
no Stage 2 30ep, no 200ep.

## 1. Branch / identity

- Brain-provided branch `brain/r371-qmc-gc-c003-sgcp` did not exist on GitHub; Executor
  implemented the candidate from the fixed R370 HEAD `412debea62a3129b587d6ee293b1229cb132e1af`
  on branch `executor/r371-qmc-gc-c003-sgcp`, final HEAD
  `91e770d405b23bce40eca71f30a82d5a5b7e99e3`. No PR was created (Brain did not provide one).
- R370 branch/PR #55 and all historical artifacts untouched; not merged.
- Candidate `QMC-GC-C003-SGCP`. QMC-GC + C003 + LEBT/KD retained; ODGP gate/telemetry/config
  removed; C019 APG-off config not used.

## 2. Algorithm / code path

- `src/approach/apg_geometry.py`: added `sgcp_route_gradients()` and
  `SplitGradientConflictProtection(torch.autograd.Function)`. Forward returns two identity
  views; the single backward receives plastic and KD gradients atomically, computes the
  per-sample weighted signed cosine in C003's old discriminative basis, and contracts only
  the conflicting plastic component. `Q_i = I - rho_i U diag(w~) U^T` is symmetric PSD with
  eigenvalues in [0,1]; KD gradient is returned unchanged.
- `src/approach/bicyc_apg.py`: for `QMC-GC-C003-SGCP`, `_route_features()` obtains C003
  `U_old`/`_e_old`, validates rank/basis/weights, and applies the custom Function. Generic
  APG operator routing is not used for this candidate; LEBT KD path remains identity.
- Gradient source mapping: plastic = `criterion(features_cls, targets)` plus AC and any
  existing CE-path plastic losses; KD = `distill_bidirectional(..., features=features_kd)`.
  No loss weights, optimizer or clipping order changed.
- Telemetry keys `sgcp_*` are emitted through the existing APG batch diagnostic path;
  `sgcp_*` prefix was added to the emitted-key filter.

## 3. Stage 0

- Focused SGCP tests: **10/10 OK**; focused invariant tests: **29/29 OK**; full CPU suite:
  **130/130 OK**.
- Math tests covered: no conflict identity, full conflict old-component removal, partial
  bounded contraction, soft-weight zero-direction invariance, per-sample isolation, zero-norm
  identity, invalid basis/weight fail-closed, KD unchanged, combined gradient, and branch-order
  independence / gradient isolation. Real multi-output autograd was exercised via
  `SplitGradientConflictProtection.apply(...)` and two-loss backward.
- Candidate-specific runner allowlists verified: both `GLIA_H6_RUN_SEED` and PGQ diagnostic
  path tuples explicitly include `QMC-GC-C003-SGCP`.
- Zero-epoch identity probe generated `env.json` with `GLIA_H6_RUN_SEED=0` and
  `GLIA_H6_VARIANT=QMC-GC-C003-SGCP`; `diag/pgq_s0.jsonl` and `pgq_eval_s0.jsonl` exist.
- Config: `use_sgcp=True`, `disable_apg_routing=False`, `spectral_basis_mode=efm_grad`,
  adaptive rank 2–12, soft mask ON, `quadrature_state_mode=qmc_gaussian_closure`;
  `lambda_bi=2.95`, margin/probes OFF. Official evaluator, B0, FROZEN_H6_EFF and
  `official_metrics.py` unchanged.

## 4. Stage 1 — 10ep seed0

Runs: P0 `R371_SGCP10_P0_s0` (GPU1, rc=0), P3 `R371_SGCP10_P3_s0` (GPU2, rc=0). Baseline:
existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.93 | 17.53 | PASS (+1.40) |
| P0 | A_inc | 30.483 | 30.094 | PASS (+0.390) |
| P0 | F_last | 8.81 | 10.24 | PASS (−1.43) |
| P0 | terminal positive tasks | **8/10** | — | PASS |
| P3 | A_last | 8.71 | 7.42 | PASS (+1.29) |
| P3 | A_inc | 21.680 | 20.947 | PASS (+0.733) |
| P3 | F_last | **12.84** | 12.78 | **FAIL (+0.06)** |
| P3 | terminal positive tasks | **14/20** | — | PASS |

P0 terminal deltas (pp): `[+3.0, +0.5, +3.5, +0.9, +2.3, −0.5, +6.1, +0.5, +0.9, −3.2]`
→ 8/10 positive.
P3 terminal deltas (pp): `[+0.2, +1.6, −0.8, +1.2, +4.0, +2.6, +6.4, +1.6, −3.0, +3.0,
−0.2, +0.6, +7.8, −2.8, −3.4, +2.4, +2.2, +3.0, +1.4, −2.0]` → 14/20 positive.

SGCP runtime diagnostics (mean over batch records): P0 conflict fraction 0.536, gate mean
0.199, plastic norm 0.0320 → 0.0318, KD norm unchanged 0.0263; P3 conflict fraction 0.530,
gate mean 0.239, plastic norm 0.0362 → 0.0359, KD norm unchanged 0.0722; zero-norm fraction
0.0 in both. The mechanism activated substantially and remained non-expansive, but did not
clear the registered P3 `F_last` gate.

Relative to R369/R370: P3 `F_last` gap 12.92 (+0.14) → 13.01 (+0.23) → 12.84 (+0.06),
coverage 14/20 → 14/20 → 14/20; P0 coverage 7/10 → 8/10 → 8/10.

## 5. Stop decision

- No threshold tuning, no baseline rerun, no shared QMC/Cholesky/C003 modification.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## 6. Deliverables preserved

- `research/r371_forensics/`: report, Stage 0 verification, identity probe log, SGCP tests,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/sgcp_diagnostics.json`, manifests, launch/analysis scripts.
- Raw matrices, logs, manifests, APG/SGCP diagnostics on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r371_runs/logs/`.
