# C095 — MRAA-CC: Memory-Referenced Angular Anchor with Cardinality Compensation (implementation card)

- **cid**: C095
- **variant_key**: A (`variant_worktrees[0]`)
- **task**: `evolve_C095_01_8c53af7d` (generation 3)
- **worktree base**: `fc93a035577de87e73ad7814a860ec5af2c2dfea`
- **parent**: C094 MRAA `f8a563fabb51919a4aec17421d7b8c1c7b3e5912`
- **ported branch**: `candidate/H6-AR-MRAA-CC` @ `26ffb626272d717d743cc2a65c8a685054663fdd`
- **manual research**: `MR-20261228T133132Z-558498` (binding)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

C094 MRAA was active on every LEBT-active cell (P0 170 batches, P3 80 batches)
and produced six positive aggregate deltas, but P3 terminal coverage was 15/20
(threshold 16/20) and late retention cells t8/t13 remained negative. The MRAA
loss averages squared cosine-profile residuals over `B x C_old`; under weakly
correlated per-prototype contributions its feature-gradient norm decays
approximately as `1/sqrt(C)`. C095 tests whether this cardinality dilution is
an actionable cause: it records the stored old-class count `C0` at the first
active MRAA batch of the run and rescales the existing MRAA loss by
`sqrt(C/C0)`. No protocol literal, tuned coefficient, task index, epoch or
future information is used.

## Mathematical mechanism

```
u_new = normalize(z_new)             # z_new = shared features (gradient path)
u_old = normalize(z_old)             # old_model(images), detached
m_c   = normalize(mu_c)              # stored old-class means, detached
s_new[i,c] = u_new_i . m_c,  s_old[i,c] = u_old_i . m_c
L_MRAA     = (1/(B*C)) * sum_{i,c} (s_new[i,c] - s_old[i,c])^2
s(C)       = sqrt(C / C0)
L_MRAA-CC  = s(C) * L_MRAA
```

Properties: `s(C0) = 1` so the first active batch is identical to C094; P3
old-class growth 25 -> 95 gives `sqrt(95/25) = 1.949`; P0 50 -> 90 gives
`sqrt(90/50) = 1.342`; `C0` is captured from state, never hard-coded. The
analytical feature-gradient norm is computed from the cosine Jacobian in
`torch.no_grad` (no extra backward, no graph retention) and compared against
PyTorch autograd in tests; it reports batch Frobenius norm, mean per-sample norm,
raw loss, effective loss, current old-class count, reference count and scale.

## Code changes

- `src/approach/h6_c094_mraa.py` (new): `flag_enabled` (`GLIA_H6_C094=0` kill
  switch), `memory_referenced_anchor` with validation, detached targets,
  cosine-profile MSE, `sqrt(n_old/n_ref)` multiplier, raw/effective loss,
  analytical feature-gradient norm telemetry.
- `src/approach/bicyc_lebt.py`: import; `Appr._c094_mraa_term(t, z_new, z_old)`
  with run-fixed `_c095_mraa_reference_classes`, per-task stats accumulator and
  exception safety; call after `L_engram` in `_distill_routed`; add to `kd`.
- `src/approach/bicyc_lebt_apg.py`: task-end `h6_c094_mraa` telemetry flush via
  `_apg_emit` and accumulator reset.
- `src/approach/h6_invariant_ops.py`: appended-last `use_mraa_anchor` and
  `use_mraa_cardinality_compensation` flags (default False).
- `src/approach/glia61/config.py`: both flags enabled on registered `H6-AR`;
  identical aliases `H6-AR-MRAA` and `H6-AR-MRAA-CC`; ids list updated.
- `src/approach/pgq_state.py`: both aliases mapped to `qmc_gaussian_closure`.
- `tests/test_h6_c094_mraa.py`: 15 tests (flag gating, exact formula, autograd
  match, zero condition, gradient path, rescaling invariance, class-count
  averaging, cardinality scale formula, validation, config/alias/PGQ identity,
  hook accumulation/reset/reference invariance, source dispatch/telemetry).

## Manual research response

- **R1** DABC is stopped; C095 does not touch clipping, block budgets or radii.
- **R2** C094 taskwise decomposition is recorded; C095 targets the specific
  cardinality-dilution hypothesis and checks t8/t13/t14/t19 separately.
- **R3** Exact `sqrt(C/C0)` formula implemented; no tuned coefficient or
  protocol-specific parameter; first active batch identical to C094.
- **R4** Direct analytical feature-gradient telemetry implemented and verified
  against autograd; raw vs effective loss distinguished.
- **R5** Stage 0 CPU validation performed; Stage 1 10ep seed0 P0/P3 is
  Controller-scheduled; B0-H6WEIGHT vs Official-B0 identity caveat recorded.
- **R6** C095 is the requested faithful port of branch `26ffb626`; C096 is the
  requested paired ablation/control. The tension with general A/B independence
  is explicitly stated in C096 §5C and bundle `research_notes`.

## Verification summary

Local AST: all 7 changed Python files parse OK. Local CPU unit tests:
`test_h6_c094_mraa` 15/15 OK (rc=0, torch 2.15.0+cpu). Server CPU independent
fresh-directory verification (12 payload files, SHA256 mismatches 0, remote AST
rc=0, dirs removed): r1 `test_h6_c094_mraa` 15/15 OK, 15-module regression 108
tests 107 pass + 1 pre-existing foundation-config failure reproduced on pristine
base; r2 extended 29-module regression 166 tests 165 pass + the same single
pre-existing failure. Evidence: `_evidence_evolve_C095_01_8c53af7d/server_test_C095_r{1,2}.json`.
No GPU training was run by Worker.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The class-averaged MRAA cosine-profile residual has a feature-gradient norm that decays approximately as 1/sqrt(C) with stored old-class count C; a state-derived multiplier sqrt(C/C0) with run-fixed first-active reference C0 restores the effective gradient strength and should improve late-stream retention without protocol-specific constants.", "falsifier": "c094_mraa_batches == 0 or c094_mraa_loss_sum == 0 on every task (inert); or active MRAA-CC telemetry yet any of the six P0/P3 10ep/30ep signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or retention cells t8/t13 and F_last fail to improve while aggregates move; or acquisition cells degrade under the multiplier.", "activation_counts": ["apg", "lebt"], "effect_counters": {"c094_mraa_batches": 1.0, "c094_mraa_pairs": 1.0, "c094_mraa_loss_sum": 1e-09, "c095_mraa_effective_loss_sum": 1e-09, "c095_mraa_feature_grad_norm_sum": 1e-09, "c095_mraa_cardinality_scale_sum": 1.0}} -->

## Falsifier summary

Inert (term never fires); active but non-binding at 10ep seed0 (any signed
delta <= 0 or coverage below 8/10 P0 / 16/20 P3); wrong side (aggregates move
but t8/t13 retention or F_last does not improve); over-constraint (immediate
acquisition cells t14/t19 degrade); gradient-level falsification (analytical
gradient norm does not decay with C in the fixed-scale control or compensation
does not restore it); or long-horizon gate failure after a 10ep pass. Formal
Gate verdicts are Controller-owned.
