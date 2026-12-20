# R369 Executor Report — QMC-GC-C003-C019 Triple Fusion

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates
(7/10, exactly at threshold); P3 passed A_last/A_inc and reached 14/20 coverage, but failed
`F_last` (12.92 vs B0 12.78, +0.14 — the narrowest gap in this fusion series). Per taskbook,
**stop and report**; no tuning, no Stage 2 30ep, no 200ep.

**Candidate identity.** Branch `brain/r369-qmc-gc-c003-c019-triple-fusion`, PR #54, exact HEAD
`aa3aec3279a61031cbc8e90cf5070d87e73d92f6`, clean worktree, base `557af114`. PR remains Draft
and not merged; no algorithm/history modification.

---

## Stage 0 — code and identity validation

- Focused `tests.test_h6_invariant_ops`: **29/29 OK**; full suite: **120/120 OK**.
- Config delta from `C003` to `QMC-GC-C003-C019` is exactly two fields:
  `quadrature_state_mode` and `disable_apg_routing`. Three-path identity verified:
  C003 router (`efm_grad`, adaptive rank, soft spectral mask) ON; QMC Gaussian closure ON;
  C019 APG identity path ON (`disable_apg_routing=True`), with LEBT transport retained.
- `validate_quadrature_config("QMC-GC-C003-C019","qmc_gaussian_closure",10000,64,"full","2","0")`
  passes; fail-closed rejection of mode `off` verified.
- Runtime wiring verified: C019 detection includes the triple variant; fail-closed guard requires
  active `disable_apg_routing`, `apg_mode=off` and LEBT active; `fusion_arm` set to
  `lebt_apg_identity_plastic_channel`.
- Runner registers the triple variant for QMC seed injection and PGQ diagnostics; `lambda_bi=2.95`,
  margin/probes OFF. Official evaluator, B0, FROZEN_H6_EFF and metric definitions unchanged.

---

## Stage 1 — 10ep seed0 screen

Runs: P0 `R369_TRIPLE10_P0_s0` (GPU1, rc=0, 808.4s), P3 `R369_TRIPLE10_P3_s0` (GPU2, rc=0,
1,938.4s). Baseline: existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.91 | 17.53 | PASS (+1.38) |
| P0 | A_inc | 30.524 | 30.094 | PASS (+0.430) |
| P0 | F_last | 8.94 | 10.24 | PASS (−1.30) |
| P0 | terminal positive tasks | **7/10** | — | PASS (at threshold) |
| P3 | A_last | 8.99 | 7.42 | PASS (+1.57) |
| P3 | A_inc | 21.827 | 20.947 | PASS (+0.879) |
| P3 | F_last | **12.92** | 12.78 | **FAIL (+0.14)** |
| P3 | terminal positive tasks | **14/20** | — | PASS |

P0 terminal deltas (pp): `[+2.9, 0.0, +3.9, +0.6, +2.6, −0.5, +5.6, +0.5, +1.1, −2.9]`
→ 7/10 positive.
P3 terminal deltas (pp): `[+0.2, +1.4, −1.0, +1.6, +3.8, +0.8, +6.6, +1.8, −3.0, +4.2,
+1.2, 0.0, +8.2, −3.2, −2.8, +3.2, +3.2, +2.8, +3.8, −1.4]` → 14/20 positive.

Relative to R367/R368 10ep (descriptive only): P3 `F_last` gap 13.58 (+0.80) → 13.01
(+0.23) → 12.92 (+0.14), with coverage 14/20 → 12/20 → 14/20; P0 coverage 9/10 → 8/10
→ 7/10, all passing. The triple composition narrows the P3 forgetting gap but does not clear
the registered hard gate.

`P_w` is derived `A_last+F_last` and is not an independent gate.

---

## Stop decision

- No tuning of QMC/C003/C019 fields, no baseline rerun, no new mechanism.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r369_forensics/`: `R369_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R369_TRIPLE10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R369_TRIPLE10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r369_runs/logs/`.
