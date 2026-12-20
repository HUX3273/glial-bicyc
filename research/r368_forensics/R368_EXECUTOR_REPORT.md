# R368 Executor Report — QMC-GC × C003 Fusion

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed after branch sync. Stage 1 P0 passed all
four gates (8/10); P3 passed A_last/A_inc but failed `F_last` (13.01 vs B0 12.78, +0.23) and
70% coverage (12/20). Per authorization, **stop and report**; no tuning, no Stage 2 30ep, no
200ep.

## Branch sync

- PR #53 HEAD `9d34e7922d8ceb5624f56233f35b0e2d0632cb87`, base `b2587831`.
- Synced with executor HEAD `7987b14c1f284ebdb8123e7b0ff2b9bfa88dd227` by merging into an
  isolated `executor/r368-synced` branch; only `ITERATION_LOG.md` conflicted. The conflict was
  resolved append-only, preserving both the R367 result entry and the R368 design entry in
  chronological order. Synced HEAD `f8810ceb5d13c65b8c550cb571865185001a3fe9`, pushed to
  `executor/r368-synced`. PR #53 remains open draft and **not merged**; R367 artifacts untouched.

---

## Stage 0 — code and identity validation

- Focused `tests.test_h6_invariant_ops`: **29/29 OK**; full suite: **120/120 OK**.
- Config delta from `C003` to `QMC-GC-C003` is exactly one field: `quadrature_state_mode`.
  C003 router flags retained (`spectral_basis_mode=efm_grad`, adaptive rank, soft spectral mask),
  QMC Gaussian closure active, and normal transport-aware APG path retained
  (`disable_apg_routing=False`; no C019 APG-off).
- `validate_quadrature_config("QMC-GC-C003","qmc_gaussian_closure",10000,64,"full","2","0")`
  passes; fail-closed rejection of mode `off` and missing run seed verified.
- Runner registers the variant for QMC seed injection and PGQ diagnostics; `lambda_bi=2.95`,
  margin/probes OFF. Official evaluator, B0, FROZEN_H6_EFF and metric definitions unchanged.

---

## Stage 1 — 10ep seed0 screen

Runs: P0 `R368_C00310_P0_s0` (GPU1, rc=0, 870.0s), P3 `R368_C00310_P3_s0` (GPU2, rc=0,
2,030.5s). Baseline: existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.86 | 17.53 | PASS (+1.33) |
| P0 | A_inc | 30.466 | 30.094 | PASS (+0.373) |
| P0 | F_last | 8.95 | 10.24 | PASS (−1.29) |
| P0 | terminal positive tasks | **8/10** | — | PASS |
| P3 | A_last | 8.84 | 7.42 | PASS (+1.42) |
| P3 | A_inc | 21.803 | 20.947 | PASS (+0.856) |
| P3 | F_last | **13.01** | 12.78 | **FAIL (+0.23)** |
| P3 | terminal positive tasks | **12/20** | — | **FAIL (<14)** |

P0 terminal deltas (pp): `[+3.2, +0.5, +3.1, +0.9, +2.7, −0.7, +4.8, +0.9, +1.2, −3.3]`
→ 8/10 positive.
P3 terminal deltas (pp): `[−0.4, +1.4, −1.2, +1.4, +4.6, +0.6, +6.8, +1.8, −0.8, +4.0,
−0.6, −0.4, +8.6, −3.6, −2.8, +2.2, +2.0, +2.2, +4.4, −1.8]` → 12/20 positive.

Relative to R367 10ep (descriptive only): P3 `F_last` gap narrowed from +0.80 to +0.23, but
terminal coverage fell from 14/20 to 12/20; P0 coverage 9/10 → 8/10, both still passing.

`P_w` is derived `A_last+F_last` and is not an independent gate.

---

## Stop decision

- No tuning of C003/QMC-GC fields, no new mechanism, no baseline rerun.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r368_forensics/`: `R368_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R368_C00310_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R368_C00310_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r368_runs/logs/`.
