# C096 — MRAA-CTRL: Fixed-Unit-Cardinality Ablation Control of MRAA-CC (research spec)

- **Candidate**: C096 (variant B, `variant_worktrees[1]`)
- **Task**: `evolve_C095_01_8c53af7d` (failed reference C094, sibling C093), generation 3
- **Worktree base**: `fc93a035577de87e73ad7814a860ec5af2c2dfea`
- **Mechanism family**: same MRAA base as C094/C095; fixed unit cardinality multiplier
- **Manual research**: `MR-20261228T133132Z-558498` (`binding: true`)
- **Status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)

## 1. Problem and role of this candidate

C094 MRAA anchored the current model's cosine profile to all stored old-class
means on LEBT-active batches. It was active on P0/P3 and produced six positive
aggregate deltas at 10ep seed0 vs B0-H6WEIGHT (P0 d_A_last +1.860, d_A_inc
+0.756, d_F_last +1.750, coverage 8/10; P3 d_A_last +1.580, d_A_inc +0.941,
d_F_last +0.590, coverage 15/20; gate failed only on P3 coverage 15/20 < 16/20).
The manual research round proposes that MRAA's class-averaged feature-gradient
norm decays as `1/sqrt(C)` with old-class count C, and C095 (Candidate A) tests
the compensation `sqrt(C/C0)`.

C096 is the **paired ablation/control** requested by the operator clarification:
it keeps the exact C094 MRAA objective with the applied cardinality multiplier
**fixed at 1.0** and instruments the same run-fixed reference count `C0`, the
counterfactual `sqrt(C/C0)` multiplier, and the exact analytical
feature-gradient norm. C095 and C096 therefore share the same MRAA base and the
same telemetry definitions; the only difference is the applied scalar
(`sqrt(C/C0)` vs `1.0`). Any canonical-metric or gradient-norm difference between
the two candidates is attributable to the cardinality compensation itself.

## 2. Core scientific hypothesis (ablation / null-control hypothesis)

The null-control hypothesis is that the late-stream MRAA protection shortfall is
**not** caused by old-class cardinality dilution of the feature gradient: with
the multiplier fixed at 1.0, MRAA reproduces C094's trajectory and its measured
analytical feature-gradient norm does not fall enough with growing C to explain
the residual P3 coverage failures; equivalently, any C095 gain over C096 isolates
the effect of the `sqrt(C/C0)` compensation rather than a different base
objective or telemetry. This is a falsifiable control claim: if C096's
feature-gradient norm decays as ~`1/sqrt(C)` and C095's compensated effective
gradient stays flat while canonical metrics diverge in the predicted direction,
the control supports the dilution hypothesis; if C095 and C096 behave identically
despite the multiplier reaching ~1.95 on late P3, the compensation has no
measurable effect; if C096 reproduces C094 exactly, the control confirms that the
new telemetry instrumentation itself does not alter training.

## 3. Mathematical derivation

Same base variables as C094/C095: `z_new` (`B x S`, gradient path),
`z_old = f_{t-1}(x)` (detached), `mu_c` (`C x S`, detached stored old-class
means), `u_new = normalize(z_new)`, `u_old = normalize(z_old)`,
`m_c = normalize(mu_c)` when `is_normalization` is true:

    s_new[i, c] = u_new_i . m_c,    s_old[i, c] = u_old_i . m_c
    delta[i, c] = s_new[i, c] - s_old[i, c]
    L_MRAA      = (1 / (B * C)) * sum_{i,c} delta[i, c]^2

C096 applies:

    L_MRAA-CTRL = 1.0 * L_MRAA          (applied multiplier fixed at 1.0)
    C0          = C at the first active MRAA call in the run (run-fixed)
    s_cf(C)     = sqrt(C / C0)          (counterfactual telemetry only)
    ||g_cf||    = s_cf(C) * ||g_CTRL||  (linear counterfactual gradient norm)

The analytical gradient of the applied loss (used only for telemetry, no extra
backward) with `p = 2 * weight / (B * C)`:

- `normalize=True`: `g_u = p * (delta @ m - (delta * s_new).sum(dim=1, keepdim=True) * u_new)`,
  `g_z = g_u / ||z_new||` per row.
- `normalize=False`: `g_z = p * (delta @ m)`.

The counterfactual multiplier is the ratio C095 would apply at the same state;
reporting it lets C095/C096 be compared on identical task boundaries without
recomputing state from logs. No cardinality factor enters the C096 loss, so the
first and all later active batches are mathematically identical to C094.

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_c096_mraa_control.py` (new) | `flag_enabled` (`GLIA_H6_C096=0` kill switch; requires both `use_mraa_anchor` and `use_mraa_cardinality_control`), `memory_referenced_anchor_control(z_new, z_old, old_means, normalize, weight=1.0, reference_classes=None)` returning `(loss, stats)`; validation, detached targets, fixed-scale cosine-profile MSE, counterfactual scale and exact analytical feature-gradient norm telemetry |
| `src/approach/bicyc_lebt.py` | import module; new `Appr._c096_mraa_control_term(t, z_new, z_old)` with flag/old-class guards, per-task stats accumulator, run-fixed `_c096_mraa_reference_classes` captured once, exception safety; called once in `_distill_routed` after `L_engram`; `kd = kd + _mraa_ctrl_term` |
| `src/approach/bicyc_lebt_apg.py` | task-end `h6_c096_mraa_control` telemetry flush via `_apg_emit` with raw/effective loss, fixed/counterfactual scale, reference count, feature-gradient norm means; accumulator reset |
| `src/approach/h6_invariant_ops.py` | appended-last flags `use_mraa_anchor: bool = False` and `use_mraa_cardinality_control: bool = False` |
| `src/approach/glia61/config.py` | enables both flags on registered `H6-AR`; identical alias `H6-AR-MRAA-CTRL`; ids list updated |
| `src/approach/pgq_state.py` | registers `H6-AR-MRAA-CTRL` to `qmc_gaussian_closure` |
| `tests/test_h6_c096_mraa_control.py` | 16 contract tests (V1-V12 below) |

Telemetry fields (task-end `h6_c096_mraa_control` event, aggregated into
`diag_counts`): `c096_mraa_batches`, `c096_mraa_samples`, `c096_mraa_pairs`,
`c096_mraa_loss_sum`, `c096_mraa_absdiff_sum`, `c096_mraa_absdiff_max`,
`c096_mraa_active`, `c096_mraa_counterfactual_scale_sum`,
`c096_mraa_reference_classes`, `c096_mraa_effective_loss_sum`,
`c096_mraa_feature_grad_norm_sum`,
`c096_mraa_feature_grad_norm_per_sample_sum`,
`c096_mraa_feature_grad_norm_counterfactual_sum`, plus task-end means
`c096_mraa_loss_mean`, `c096_mraa_absdiff_mean`,
`c096_mraa_effective_loss_mean`, `c096_mraa_counterfactual_scale_mean`,
`c096_mraa_feature_grad_norm_mean`,
`c096_mraa_feature_grad_norm_per_sample_mean`,
`c096_mraa_feature_grad_norm_counterfactual_mean`.

## 5. Invariants

- Applied cardinality multiplier is exactly `1.0` for every batch; `loss` equals
  `ANCHOR_WEIGHT * raw cosine-profile MSE` and equals `mraa_effective_loss`.
- Flag off: `_c096_mraa_control_term` returns `None` before touching tensors;
  parent loss path is bit-identical.
- Targets `z_old` and old-class means are detached; gradient flows only through
  `z_new`.
- `ANCHOR_WEIGHT = 1.0`; no task-index, task-position, epoch, protocol literal,
  dataset literal, future information or external controller.
- `C0` captured once at first active call and held for the run; task change
  resets per-task stats but keeps `C0`.
- Exceptions and non-finite losses skip the auxiliary term; active only in
  `_distill_routed` (LEBT-active tasks) where stored old means exist.
- Clipping, optimizer, learning rate, APG, LEBT routing, Gaussian transport,
  readout and schedule are unchanged.

## 6. Verification Contract (implemented in `tests/test_h6_c096_mraa_control.py`)

- V1 flag gating requires both `use_mraa_anchor` and
  `use_mraa_cardinality_control`; `GLIA_H6_C096=0` kill switch.
- V2 exact fixed-scale cosine-profile formula and stats.
- V3 applied multiplier fixed at 1.0 even when `reference_classes=2` and `C=8`;
  counterfactual scale reported as `sqrt(8/2)=2.0`; counterfactual gradient norm
  equals applied norm times 2.0.
- V4 analytical feature-gradient norm and per-sample norm match autograd in both
  normalized and raw modes.
- V5 zero loss / zero absdiff when `z_new == z_old`.
- V6 gradient flows only through `z_new`; `z_old` / `old_means` grads None.
- V7 positive-rescaling invariance with `normalize=True` (contrast raw mode).
- V8 invariance to duplicating old-class means (fixed scale).
- V9 reference count must be positive; shape validation.
- V10 `H6-AR` carries both flags; `H6-AR-MRAA-CTRL` exact clone; PGQ mapping and
  quadrature validation resolve aliases.
- V11 hook returns None when flag off; inert without stored old classes;
  per-task accumulation/reset; run-fixed `C0` held across tasks (means 3 -> 12
  gives cumulative counterfactual scale 1.0 + 2.0 = 3.0 while effective loss
  remains equal to raw loss and reference stays 3).
- V12 source dispatch: `_distill_routed` calls
  `_c096_mraa_control_term(t, z_new, z_old)` and adds it to `kd`;
  `bicyc_lebt_apg` emits `h6_c096_mraa_control`.

## 7. Falsification / decision criteria

- **Inert**: `c096_mraa_batches == 0` or `c096_mraa_loss_sum == 0` on every task.
- **Control reproduction**: C096 should reproduce C094's 10ep seed0 canonical
  metrics (same objective, same seed, same base source semantics); a large
  deviation would indicate an implementation or instrumentation error rather
  than an algorithmic effect.
- **Dilution falsifier**: if C096's analytical feature-gradient norm does not
  decay with growing C, the `1/sqrt(C)` premise is wrong; if C095's compensated
  effective gradient does not recover relative to C096, compensation is not
  restoring gradient strength.
- **Metric discrimination**: if C095 and C096 canonical metrics are identical
  despite the counterfactual multiplier reaching ~1.95 on late P3, the
  compensation has no measurable effect at this dose.
- **Gate / stop policy**: any protocol failing strict metrics or coverage
  (< 8/10 P0, < 16/20 P3) stops C096; no coefficient tuning, no 30ep/200ep
  without a separate Brain decision.

## 8. Experiment plan (Controller-owned; Worker runs no GPU training)

1. **Stage 0 CPU**: 16 C096 tests, `test_h6_ar_foundation.py`, related
   regression modules, config/alias/PGQ identity, run-fixed reference check.
2. **Stage 1 10ep seed0 P0/P3**: `v3_strict` vs matched active baseline
   (B0-H6WEIGHT diagnostic screening; Official-B0 identity caveat Controller-
   owned). Expected control outcome: reproduces C094's 10ep metrics.
3. **Paired readout**: compare C095 vs C096 per task on raw/effective loss,
   counterfactual scale, analytical feature-gradient norm and per-sample norm,
   plus canonical metrics and t8/t13/t14/t19 decomposition.
4. No Worker GPU training; formal scheduling/gates/evidence Controller-owned.

## 9. Manual research requirements — item-by-item response and §5C conflict statement

- **R1 (DABC stop; no radius tuning)**: respected; C096 does not touch clipping
  or DABC.
- **R2 (decompose C094; find actionable feature)**: C096 is the control arm for
  the cardinality-dilution feature; it reproduces C094 while measuring the same
  gradient-norm observables as C095.
- **R3 (MRAA-CC formula)**: C096 is the explicit fixed-multiplier ablation of
  that formula; the counterfactual multiplier is recorded but not applied.
- **R4 (direct gradient telemetry)**: implemented with the same analytical
  cosine-Jacobian formula and autograd checks as C095, with separate `c096_*`
  counters and explicit counterfactual gradient norm.
- **R5 (Executor taskbook Stage 0/Stage 1/stop)**: followed; baseline identity
  caveat recorded; no 30ep/200ep.
- **R6 / §5C conflict statement**: the operator clarification for
  `MR-20261228T133132Z-558498` explicitly directs Candidate B to be an
  ablation/control of the same MRAA-CC mechanism (compensation factor fixed to
  1 / telemetry-only reproduction of C094) rather than an unrelated new
  algorithm, because the Brain recommends not designing another parallel
  algorithm before C095's gradient telemetry and taskwise results are read. This
  conflicts with the general §3 requirement that A and B represent different
  core scientific hypotheses/mechanisms. We follow the binding manual
  requirement and state the conflict explicitly: C096 shares the MRAA base with
  C095 by design and differs only in the applied cardinality multiplier (1.0 vs
  `sqrt(C/C0)`) and paired telemetry; it is a controlled ablation, not an
  independent algorithm. C095 and C096 nevertheless have distinct falsifiable
  hypothesis statements and distinct implementations/worktrees, and can be
  independently scheduled and compared. If the Controller requires strict §3
  independence, this pair should be treated as C095 plus its control rather than
  as two unrelated algorithms.

## 10. Candidate card body

C096 = MRAA-CTRL: fixed-unit-cardinality ablation control for C095 MRAA-CC. It
keeps the exact C094 MRAA cosine-profile anchor with the applied multiplier
fixed at 1.0, and records the same run-fixed reference class count `C0`, the
counterfactual `sqrt(C/C0)` multiplier, raw/effective loss and exact analytical
feature-gradient norm as C095. The pair isolates the effect of cardinality
compensation from base objective and telemetry differences; C096 is a control,
not an unrelated second algorithm, per binding manual research
`MR-20261228T133132Z-558498`.
