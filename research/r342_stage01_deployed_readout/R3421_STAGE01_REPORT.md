# R342.1 Stage-0.1 — Deployed H6 readout telemetry parity (diagnostics only)

**Status:** complete, all parity tests pass. No training, no smoke training, no 10ep/30ep/200ep.
**Base:** Executor HEAD `7aa8f68` (PR #32 + PR #33 merged; `f6cd9f4` R341 Stage 0).
**Implementation commit:** recorded in the appended `research/ITERATION_LOG.md` entry.

## 1. What was fixed

R341 Stage 0 telemetry always used normalized official Mahalanobis scores. After LEBT activation
(`lebt_active=True`, frozen `lebt_scope=full`) the deployed primary readout is
`_evaluate_raw_gate`: raw features/means, `covs_inverted`, nonnegative-clamped distances,
per-class Ca protection gate `clip(1 - beta*minmax(Ca), 0.5, 1)` with `beta=GLIA_ASG_PROT`
(default 0.08), score `s_c = -d_c*g_c`, plus the optional early-task hybrid blend.

`src/approach/pgq_state.py` now contains a read-only `telemetry_scores(appr, ...)` selector that
mirrors `bicyc_lebt.Appr.eval` branch conditions:

- official branch (`lebt_active=False` or `lebt_scope=="train"`): normalized features/means when
  `is_normalization=True`, otherwise raw, exact `covs_inverted` Mahalanobis, score `-dist`;
- LEBT branch (`scope=full|readout`): raw features/means, clamped distances, exact local copy of
  `ca_protect_gate` (`ca_gate_telemetry`, parity-tested against the canonical function), score
  `-(dist*gate)`, and exact `_evaluate_raw_gate` hybrid range/weight when configured;
- telemetry records `readout_kind`, `lebt_active`, `lebt_scope`, `beta`, `hybrid_tasks`,
  `hybrid_weight`, `pred_sha256`, per-class count/correct/mean/median margin, old-query all-prototype
  accuracy, old-query old-prototype accuracy (restricted to old prototypes with the same primary
  readout formula), new-query all-prototype accuracy, all-seen accuracy and old-vs-new confusion;
- the existing second-call (test loader) split selection is unchanged; no official counterfactual
  is mixed into primary fields.

No PGQ/QMC-GC state code, Z design, adapter, backbone, losses, optimizers, LEBT/APG, covariance
state, canonical evaluator, `acc_tag`, or B0 artifact was changed. No Bures correction or extra
QMC arm was added.

## 2. Parity evidence (`outputs/stage01_tests.log`)

**74/74 tests OK** (66 pre-existing + 8 new R342.1 parity tests):

| # | Required check | Result |
|---|---|---|
| 1 | Official branch telemetry predictions/margins match official normalized calculation | OK |
| 2 | LEBT raw+Ca telemetry predictions match `_evaluate_raw_gate` on a deterministic batch; canonical `tag` accuracy equals telemetry prediction accuracy | OK |
| 3 | `scope=train` selects official; `scope=full` and `readout` select LEBT raw+Ca | OK |
| 4 | Non-default hybrid (`GLIA_EVAL_HYBRID_EARLY_TASKS=1`, weight 0.4) matches `_evaluate_raw_gate` | OK |
| 5 | True-class margin independently recomputed matches telemetry mean/median | OK |
| 6 | No mutation of means/covs/covs_inverted/Ca/model params/buffers/RNG | OK |
| 7 | Only the second eval call (test loader) per `(stage, eval_task)` is recorded | OK |
| 8 | Official `eval` output unchanged before/after telemetry | OK |

## 3. State-consistency note

Resolved R341 config: `N=10000`, `S=64`, `shrink=0`, `adaptation_strategy=full`,
`use_cov_shrinkage=false`, no other covariance hook. PGQ cloud vs stored covariance discrepancy
is only the existing `1e-8 I` state floor; no Bures reconditioning was added. Sobol design uses
N=10000 (non-power-of-two) with full whitening; no theoretical QMC rate is claimed. The matched
PGQ/QMC-GC control and run-seed-derived designs remain the planned contrast.

## 4. Stop boundary

Stage 0.1 changed diagnostics only and passed all parity/regression tests. **No training was
started.** Per R343 §4, the 12-run 10ep matrix is conditionally authorized after Stage 0.1 passes
and is merged; this report records that prerequisite. No 30ep or 200ep is authorized.

Evidence: `code_diff.patch`, `source_hashes.json`, `outputs/stage01_tests.log`.
