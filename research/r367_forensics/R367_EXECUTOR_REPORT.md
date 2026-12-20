# R367 Executor Report — QMC-GC-C019 Fusion

**Status:** `STOPPED_AFTER_STAGE_1`. Stage 0 passed. Stage 1 P0 passed all four gates
(9/10 coverage); P3 reached the 70% coverage gate for the first time in this series (14/20)
and passed A_last/A_inc, but still failed `F_last` (13.58 vs B0 12.78). Per taskbook, stop;
no tuning, no Stage 2 30ep, no 200ep.

**Candidate identity.** Branch `brain/r367-qmc-gc-c019-fusion`, PR #52, exact HEAD
`e0387b2873d9f55d097a7c575c935fa79effb8c3`, clean worktree. No PR merge, no historical
branch modification, no shared QMC/Cholesky change.

---

## Stage 0 — code and identity validation

- Focused relevant module `test_h6_invariant_ops.py`: **29/29 OK**; full suite: **120/120 OK**.
  The two other modified test modules report 0 tests (no targeted cases added there).
- Config delta from `QMC-GC` to `QMC-GC-C019` is exactly one field: `disable_apg_routing`.
  `quadrature_state_mode=qmc_gaussian_closure` retained; `lambda_bi=2.95`, margin/probes OFF.
- `validate_quadrature_config("QMC-GC-C019","qmc_gaussian_closure",10000,64,"full","2","0")`
  passes; fail-closed rejection of mode `off` and missing run seed verified by unit test.
- Runtime wiring verified: C019 variant detection includes `QMC-GC-C019`; fail-closed guard
  requires `disable_apg_routing`, `apg_mode=off`, and LEBT active; `fusion_arm` set to
  `lebt_apg_identity_plastic_channel`.
- Runner registers the variant in QMC seed injection and PGQ diagnostic paths; source manifest
  and run identity record QMC mode/seed.
- Run config hash: `45a81e6a1c18`.

---

## Stage 1 — 10ep seed0 screen

Runs: P0 `R367_FUSION10_P0_s0` (GPU1, rc=0, 848.8s), P3 `R367_FUSION10_P3_s0` (GPU2, rc=0,
1,779.9s). Baseline: existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 19.24 | 17.53 | PASS (+1.71) |
| P0 | A_inc | 30.619 | 30.094 | PASS (+0.525) |
| P0 | F_last | 8.88 | 10.24 | PASS (−1.36) |
| P0 | terminal positive tasks | **9/10** | — | PASS |
| P3 | A_last | 8.39 | 7.42 | PASS (+0.97) |
| P3 | A_inc | 21.661 | 20.947 | PASS (+0.714) |
| P3 | F_last | **13.58** | 12.78 | **FAIL (+0.80)** |
| P3 | terminal positive tasks | **14/20** | — | PASS |

P0 terminal deltas (pp): `[+1.6, +0.4, +2.0, +0.8, +2.6, +2.5, +5.4, +1.8, +2.3, −2.3]`
→ 9/10 positive.
P3 terminal deltas (pp): `[−1.6, +1.4, +0.4, +1.4, +3.8, +1.2, +6.6, +1.4, −3.2, +4.4,
−1.6, +0.4, +4.2, −3.8, −2.6, +0.6, +2.8, +1.6, +2.4, −0.4]` → 14/20 positive.

Relative to R363/R365/R366 10ep (descriptive only): P3 coverage 12/20 → 13/20 → 14/20;
F_last 14.08/14.16/14.12 → 13.58; P0 coverage 8/10 → 7/10 → 9/10. The fusion improves
coverage and forgetting relative to the JD-family screens, but does not clear the registered
P3 `F_last` gate.

`P_w` is not emitted by `official_metrics.py`; derived `A_last+F_last` is not an independent gate.

---

## Stop decision

- No tuning of C019/QMC-GC fields, no new mechanism, no baseline rerun.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r367_forensics/`: `R367_EXECUTOR_REPORT.md`, `stage0_verification.json`,
  `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R367_FUSION10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R367_FUSION10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r367_runs/logs/`.
