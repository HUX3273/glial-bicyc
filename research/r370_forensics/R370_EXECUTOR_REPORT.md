# R370 Executor Report — QMC-GC-C003-ODGP (fixed HEAD rerun)

**Status:** `STOPPED_AFTER_STAGE_1`. After the Brain-side runner wiring fix, Stage 0 passed on
the exact fixed HEAD. Stage 1 P0 passed all four gates (8/10); P3 passed A_last/A_inc and 14/20
coverage but failed `F_last` (13.01 vs B0 12.78, +0.23). Per taskbook, **stop and report**; no
tuning, no Stage 2 30ep, no 200ep.

**Candidate identity.** Branch `brain/r370-qmc-gc-c003-odgp-handoff`, PR #55, **fixed HEAD**
`412debea62a3129b587d6ee293b1229cb132e1af` (base `ee35f1da`), clean worktree, PR Draft and
not merged. The earlier failed attempt at old HEAD `a9f4c3cb` is preserved as a fault record in
`R370_STAGE0_FAILURE_OLDHEAD.md` and server logs; its two ~8s aborted runs are not performance
samples.

---

## Stage 0 — code and identity validation (fixed HEAD)

- Focused `tests.test_h6_invariant_ops`: **33/33 OK**; full suite: **124/124 OK**.
- Config delta vs R369 (`QMC-GC-C003-C019`) is exactly `disable_apg_routing` (True → False).
  C003 router, QMC Gaussian closure, and normal APG plastic/KD-split path retained; ODGP gate
  uses C003 basis with soft spectral weights and leaves KD path identity.
- Candidate-specific runner allowlists explicitly verified:
  - seed line: `if _r341_variant in ("PGQ","QMC-GC","QMC-GC-C003-C019","QMC-GC-C003-ODGP") or ...`
  - diag line: `if _r341_variant in ("PGQ","QMC-GC","QMC-GC-C003-C019","QMC-GC-C003-ODGP"):`
- Zero-epoch identity probe (`--nepochs 0`, seed 0) generated `env.json` with
  `GLIA_H6_RUN_SEED=0` and `GLIA_H6_VARIANT=QMC-GC-C003-ODGP`; both `diag/pgq_s0.jsonl` and
  `diag/pgq_eval_s0.jsonl` were created. Probe log preserved.
- ODGP runtime checks: variant detection, C003-basis fail-closed, plastic/KD-split requirement,
  KD-hook identity, and gate telemetry present. Runner `lambda_bi=2.95`, margin/probes OFF.
- Official evaluator, B0, FROZEN_H6_EFF and metric definitions unchanged; no algorithm,
  Cholesky, C003 basis, or ODGP formula modification was made by Executor.

---

## Stage 1 — 10ep seed0 screen (fixed HEAD)

Runs: P0 `R370_ODGP10_P0_s0` (GPU1, rc=0, 795.5s), P3 `R370_ODGP10_P3_s0` (GPU2, rc=0,
1,727.4s). Baseline: existing protocol-matched official B0-H6WEIGHT 10ep seed0, not rerun.

| protocol | metric | candidate | B0 | result |
|---|---|---:|---:|---|
| P0 | A_last | 18.89 | 17.53 | PASS (+1.36) |
| P0 | A_inc | 30.483 | 30.094 | PASS (+0.390) |
| P0 | F_last | 8.79 | 10.24 | PASS (−1.45) |
| P0 | terminal positive tasks | **8/10** | — | PASS |
| P3 | A_last | 8.74 | 7.42 | PASS (+1.32) |
| P3 | A_inc | 21.724 | 20.947 | PASS (+0.777) |
| P3 | F_last | **13.01** | 12.78 | **FAIL (+0.23)** |
| P3 | terminal positive tasks | **14/20** | — | PASS |

P0 terminal deltas (pp): `[+3.0, +0.9, +3.7, +0.7, +2.3, −0.3, +5.5, +0.4, +0.2, −2.8]`
→ 8/10 positive.
P3 terminal deltas (pp): `[−1.0, +2.2, −1.0, +1.2, +3.8, +1.6, +6.4, +1.2, −1.8, +2.6,
+0.6, +0.6, +8.2, −2.8, −3.6, +2.2, +2.6, +3.0, +1.2, −0.8]` → 14/20 positive.

Relative to R369 10ep (descriptive only): P0 coverage 7/10 → 8/10; P3 coverage 14/20 unchanged,
but `F_last` 12.92 (+0.14) → 13.01 (+0.23). ODGP did not close the P3 forgetting gap in this
screen; the run is a valid performance result, unlike the earlier wiring-failure attempt.

`P_w` is derived `A_last+F_last` and is not an independent gate.

---

## Stop decision

- No tuning of ODGP gate, projection, QMC/C003 fields, no baseline rerun, no new mechanism.
- Stage 2 (30ep × 3 seeds) and Stage 3 (200ep) not started.
- Return to Brain with complete Stage 0/1 evidence.

## Deliverables preserved

- `research/r370_forensics/`: `R370_EXECUTOR_REPORT.md`, old-HEAD fault record,
  `stage0_verification.json`, `stage0_verify_fixed.py`, `identity_probe_env.json`,
  `identity_probe.log`, `outputs/stage1_results.json`, `outputs/stage1_terminal_deltas.csv`,
  `outputs/manifest_stage1*.json`, launch/analysis scripts.
- Raw matrices, logs, manifests on server:
  `/data/hxz/fsccl74_h6_autoresearch/runs/R370_ODGP10_P0_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/runs/R370_ODGP10_P3_s0/...`,
  `/data/hxz/fsccl74_h6_autoresearch/r370_runs/logs/`.
