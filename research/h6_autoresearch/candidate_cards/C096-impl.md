# C096 — MRAA-CTRL: Fixed-Unit-Cardinality Ablation Control of MRAA-CC (implementation card)

- **cid**: C096
- **variant_key**: B (`variant_worktrees[1]`)
- **task**: `evolve_C095_01_8c53af7d` (generation 3)
- **worktree base**: `fc93a035577de87e73ad7814a860ec5af2c2dfea`
- **mechanism family**: MRAA base (C094); paired control for C095 MRAA-CC
- **manual research**: `MR-20261228T133132Z-558498` (binding)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Role and core hypothesis

C096 is the paired ablation/control requested by the operator clarification for
this manual research round: instead of designing an unrelated second algorithm,
Candidate B keeps the exact C094 MRAA objective with the applied cardinality
multiplier fixed at 1.0, while recording the same run-fixed reference class
count `C0`, the counterfactual `sqrt(C/C0)` multiplier, raw/effective loss and
exact analytical feature-gradient norm as C095. The control hypothesis is that
C094's late retention shortfall is not caused by old-class cardinality dilution
of the MRAA feature gradient; C096 reproduces C094's trajectory and exposes
whether the uncompensated gradient norm actually decays with growing C. Any
metric or gradient-norm difference between C095 and C096 isolates the effect of
the `sqrt(C/C0)` compensation.

## Mathematical mechanism

```
u_new = normalize(z_new)             # z_new = shared features (gradient path)
u_old = normalize(z_old)             # old_model(images), detached
m_c   = normalize(mu_c)              # stored old-class means, detached
s_new[i,c] = u_new_i . m_c,  s_old[i,c] = u_old_i . m_c
L_MRAA     = (1/(B*C)) * sum_{i,c} (s_new[i,c] - s_old[i,c])^2
L_CTRL     = 1.0 * L_MRAA            # applied multiplier fixed at 1.0
C0         = stored old-class count at first active MRAA call (run-fixed)
s_cf(C)    = sqrt(C / C0)            # counterfactual telemetry only
```

The applied loss is identical to C094 (weight `ANCHOR_WEIGHT = 1.0`). The
analytical feature gradient uses the cosine normalization Jacobian in
`torch.no_grad` (no extra backward, no graph retention) and is checked against
PyTorch autograd in both normalized and raw modes. Counterfactual gradient norm
is `s_cf(C) * ||g_applied||`.

## Code changes

- `src/approach/h6_c096_mraa_control.py` (new): `flag_enabled` (`GLIA_H6_C096=0`
  kill switch; requires `use_mraa_anchor` and `use_mraa_cardinality_control`),
  `memory_referenced_anchor_control` with validation, detached targets,
  fixed-scale cosine-profile MSE, counterfactual scale and analytical
  feature-gradient norm telemetry.
- `src/approach/bicyc_lebt.py`: import; `Appr._c096_mraa_control_term` with
  run-fixed `_c096_mraa_reference_classes`, per-task stats accumulator and
  exception safety; call after `L_engram` in `_distill_routed`; add to `kd`.
- `src/approach/bicyc_lebt_apg.py`: task-end `h6_c096_mraa_control` telemetry
  flush via `_apg_emit` and accumulator reset.
- `src/approach/h6_invariant_ops.py`: appended-last `use_mraa_anchor` and
  `use_mraa_cardinality_control` flags (default False).
- `src/approach/glia61/config.py`: both flags enabled on registered `H6-AR`;
  identical alias `H6-AR-MRAA-CTRL`; ids list updated.
- `src/approach/pgq_state.py`: alias mapped to `qmc_gaussian_closure`.
- `tests/test_h6_c096_mraa_control.py`: 16 tests (flag gating, exact fixed-scale
  formula, fixed-vs-counterfactual scale, autograd match in normalized and raw
  modes, zero condition, gradient path, rescaling invariance, class-count
  averaging, validation, config/alias/PGQ identity, hook accumulation/reset with
  run-fixed reference, source dispatch/telemetry).

## Manual research response and §5C conflict

- **R1** DABC stop: respected; no clipping change.
- **R2** C094 decomposition: C096 is the control arm for the cardinality-
  dilution feature and measures the same observables as C095.
- **R3** MRAA-CC formula: C096 applies it with multiplier fixed at 1.0 and
  records the counterfactual multiplier.
- **R4** direct gradient telemetry: same analytical formula, separate `c096_*`
  counters, explicit counterfactual gradient norm.
- **R5** Stage 0 CPU validation; Stage 1 10ep seed0 P0/P3 Controller-scheduled;
  B0-H6WEIGHT vs Official-B0 caveat recorded.
- **R6 / §5C conflict**: the operator clarification explicitly directs Candidate
  B to be an ablation/control of the same MRAA-CC mechanism (compensation fixed
  to 1 / telemetry-only reproduction of C094) rather than an unrelated new
  algorithm. This conflicts with the general §3 requirement that A and B have
  different core scientific hypotheses/mechanisms. We follow the binding manual
  requirement and state the conflict explicitly: C096 shares the MRAA base with
  C095 by design and differs only in the applied cardinality multiplier (1.0 vs
  `sqrt(C/C0)`) and paired telemetry; it is a controlled ablation, not an
  independent algorithm. The two still have distinct hypothesis statements,
  implementations and worktrees and can be scheduled independently.

## Verification summary

Local AST: all 7 changed Python files parse OK. Local CPU unit tests:
`test_h6_c096_mraa_control` 16/16 OK (rc=0, torch 2.15.0+cpu). Server CPU
independent fresh-directory verification (12 payload files, SHA256 mismatches 0,
remote AST rc=0, dirs removed): r1 `test_h6_c096_mraa_control` 16/16 OK,
15-module regression 108 tests 107 pass + 1 pre-existing foundation-config
failure reproduced on pristine base; r2 extended 29-module regression 166 tests
165 pass + the same single pre-existing failure. Evidence:
`_evidence_evolve_C095_01_8c53af7d/server_test_C096_r{1,2}.json`. No GPU training
was run by Worker.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Fixed-unit-cardinality MRAA control (applied multiplier 1.0) reproduces C094 and provides the paired uncompensated reference: its analytical feature-gradient norm and counterfactual sqrt(C/C0) scale let C095's compensated effective gradient and canonical metrics be compared against an identical MRAA base.", "falsifier": "c096_mraa_batches == 0 or c096_mraa_loss_sum == 0 on every task (inert); or C096 fails to reproduce C094-like behavior; or its analytical feature-gradient norm does not decay with C; or C095 and C096 metrics are identical despite counterfactual scale ~1.95 late in P3.", "activation_counts": ["apg", "lebt"], "effect_counters": {"c096_mraa_batches": 1.0, "c096_mraa_pairs": 1.0, "c096_mraa_loss_sum": 1e-09, "c096_mraa_effective_loss_sum": 1e-09, "c096_mraa_feature_grad_norm_sum": 1e-09, "c096_mraa_counterfactual_scale_sum": 1.0}} -->

## Falsifier summary

Inert; control-reproduction failure; analytical feature-gradient norm does not
decay with C; C095/C096 metrics identical despite counterfactual scale ~1.95
late in P3; or any strict gate failure (six signed deltas <= 0 or coverage
< 8/10 P0 / < 16/20 P3). Formal Gate verdicts are Controller-owned.
