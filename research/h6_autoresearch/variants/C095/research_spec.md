# C095 — MRAA-CC: Memory-Referenced Angular Anchor with Cardinality Compensation (research spec)

- **Candidate**: C095 (variant A, `variant_worktrees[0]`)
- **Task**: `evolve_C095_01_8c53af7d` (failed reference C094, sibling C093), generation 3
- **Worktree base**: `fc93a035577de87e73ad7814a860ec5af2c2dfea` (C015/C074 lineage + Executor harness sync b54ff770)
- **Scientific parent**: C094 MRAA `f8a563fabb51919a4aec17421d7b8c1c7b3e5912`
- **Ported branch**: `candidate/H6-AR-MRAA-CC` @ `26ffb626272d717d743cc2a65c8a685054663fdd`
- **Manual research**: `MR-20261228T133132Z-558498` (`binding: true`)
- **Status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)

## 1. Problem and raw observation

C094 (MRAA) was an active but incomplete retention-side candidate. On the 10ep
seed0 screen against the then-active **B0-H6WEIGHT** reference (diagnostic
screening only, not Official-B0):

- P0: d_A_last `+1.860`, d_A_inc `+0.756`, d_F_last `+1.750`, terminal coverage `8/10`.
- P3: d_A_last `+1.580`, d_A_inc `+0.941`, d_F_last `+0.590`, terminal coverage `15/20`.
- Gate verdict `ALGORITHM_GATE_FAILED`, sole reason `coverage P3 seed0 15/20 < 16/20`.

C094 evidence bundle (`autoresearch-evidence` commit
`a0d50337a1275068f99245f5f275a26adc0ee697`, `research/h6_autoresearch/candidates/C094/10ep/`):
MRAA was active on both protocols (`c094_mraa_batches` 170 P0 / 80 P3;
`c094_mraa_loss_sum` 1.503 / 3.742; `c094_mraa_pairs` 3,916,800 / 1,945,600).
Taskwise decomposition from the canonical `acc_tag` matrices (final-row terminal
minus diagonal immediate, same convention as the Brain report):

| P3 task | immediate I | terminal D | relative R = D - I |
|---:|---:|---:|---:|
| t8 | +3.0 | -1.4 | -4.4 |
| t13 | +2.6 | -2.2 | -4.8 |
| t14 | -4.2 | -2.4 | +1.8 |
| t19 | -3.6 | -3.6 | 0.0 |

The failures are heterogeneous: t8/t13 are retention-shaped (positive immediate,
negative relative retention), t14/t19 are acquisition-shaped. The Brain design
record also reports P3 old-memory geometry deteriorating as the stored old-class
set grows from 25 to 95 classes: old between/within SNR ~0.666 -> ~0.422, old
within energy ~161 -> ~1078, APG P_D trace ~30.53 -> ~11.13, while MRAA stayed
active. The manual research round identifies a concrete, testable weakness: the
C094 loss averages squared cosine-profile residuals over `B x C_old`, so its
feature gradient contains a `1/C_old` averaging factor; as old prototypes grow
and their residual directions partially cancel, the scalar loss can remain
nonzero while the aggregate feature-gradient norm decays approximately as
`1/sqrt(C_old)`. Thus "active" does not prove "sufficient protection strength".

## 2. Core scientific hypothesis

The feature-gradient norm of the class-averaged MRAA cosine-profile residual
decays approximately as `1/sqrt(C)` under weakly correlated per-prototype
contributions. This cardinality dilution, rather than absence of activation, is
a cause of the late-stream protection shortfall. Rescaling the MRAA objective by
`sqrt(C / C0)`, where `C0` is the stored old-class count at the first active MRAA
batch of the run, restores the effective feature-gradient scale to its initial
value without any protocol-specific constant, task index, epoch, or future
information. Prediction: if the hypothesis is correct, late P3 retention cells
(t8, t13) and F_last improve when the multiplier rises, without destroying
immediate acquisition; if the multiplier is over-strong (strongly correlated
prototype gradients), acquisition cells (t14, t19) degrade and the hypothesis is
rejected at that dose.

Relation to C094: identical MRAA base objective, detached targets, weight
`ANCHOR_WEIGHT = 1.0`, optimizer, clipping, APG, LEBT, transport, readout and
schedule; the only mathematical change is the state-derived scalar
`s(C) = sqrt(C / C0)` and the added direct feature-gradient telemetry. It is not
a DABC-style update-budget redistribution and not a new anchor geometry.

## 3. Mathematical derivation

Let `z_new` (shape `[B, S]`) be the shared feature tensor carrying gradient,
`z_old = f_{t-1}(x)` the frozen pre-task features (detached), and
`mu_c` (`c = 1..C`, shape `[C, S]`) the stored old-class means (detached). With
`u_new = normalize(z_new)`, `u_old = normalize(z_old)`,
`m_c = normalize(mu_c)` (when `self.is_normalization` is true, as in H6-AR):

    s_new[i, c] = u_new_i . m_c,    s_old[i, c] = u_old_i . m_c
    delta[i, c] = s_new[i, c] - s_old[i, c]
    L_MRAA      = (1 / (B * C)) * sum_{i,c} delta[i, c]^2

C095 applies the cardinality compensation:

    C0 = C at the first LEBT-active MRAA call in the run (run-fixed)
    s(C) = sqrt(C / C0)
    L_MRAA-CC = s(C) * L_MRAA = (sqrt(C / C0) / (B * C)) * sum_{i,c} delta[i, c]^2

Why this form: write `L_MRAA = (1/B) sum_i (1/C) sum_c delta_ic^2`. Its feature
gradient is `g = (1/(B*C)) sum_{i,c} J_ic^T delta_ic`, a sum of `C` per-prototype
contributions divided by `C`. Under a weak-correlation approximation
`E||sum_c g_c||^2 ~ C * E||g_c||^2`, so `||g|| ~ sqrt(C)/C = 1/sqrt(C)`. Multiplying
the loss by `sqrt(C/C0)` makes the aggregate gradient norm approximately constant
relative to the first active task, i.e. `s(C) ||g(C)|| ~ ||g(C0)||`.

Exact analytical feature gradient used only for telemetry (no extra backward,
no graph retention), with `w_eff = weight * s(C)` and `p = 2 * w_eff / (B * C)`:

- If `normalize=True`: with `z_norm = ||z_new||` per row,
  `g_u = p * (delta @ m - (delta * s_new).sum(dim=1, keepdim=True) * u_new)`
  and `g_z = g_u / z_norm` (the radial component of `g_u` is removed by the
  cosine Jacobian).
- If `normalize=False`: `g_z = p * (delta @ m)`.

`stats` reports batch Frobenius norm `||g_z||_F` and mean per-sample norm
`mean_i ||g_z[i]||_2`, checked against PyTorch autograd in tests.

Properties:

- At first activation `C = C0`, so `s(C0) = 1` exactly; the first active task is
  identical to C094.
- With the currently configured LEBT onset, the derived values are P0 `C0 = 50`
  to `C = 90` at the last task (`sqrt(90/50) = 1.342`) and P3 `C0 = 25` to
  `C = 95` (`sqrt(95/25) = 1.949`). These are consequences of the state, never
  hard-coded literals.
- Scale-free in feature norm, invariant to duplicating old-class means in the
  base objective; no fitted coefficient.
- If prototype gradient contributions are strongly correlated, the `sqrt(C)`
  growth assumption fails and the compensation can be too strong; this is why
  acquisition cells and the 10ep coverage gate are binding falsifiers.

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_c094_mraa.py` (new) | `flag_enabled` (`GLIA_H6_C094=0` kill switch), `memory_referenced_anchor(z_new, z_old, old_means, normalize, weight=1.0, reference_classes=None)` returning `(loss, stats)`; validation, detached targets, cosine-profile MSE, `sqrt(n_old/n_ref)` multiplier, raw vs effective loss, exact analytical feature-gradient norm telemetry |
| `src/approach/bicyc_lebt.py` | import module; new `Appr._c094_mraa_term(t, z_new, z_old)` with flag/old-class guards, per-task stats accumulator, run-fixed `_c095_mraa_reference_classes` captured once, exception safety; called once in `_distill_routed` after `L_engram`; `kd = kd + _mraa_term` |
| `src/approach/bicyc_lebt_apg.py` | task-end `h6_c094_mraa` telemetry flush via `_apg_emit` with raw/effective loss, scale, reference count, feature-gradient norm means; accumulator reset |
| `src/approach/h6_invariant_ops.py` | appended-last flags `use_mraa_anchor: bool = False` and `use_mraa_cardinality_compensation: bool = False` |
| `src/approach/glia61/config.py` | enables both flags on the registered `H6-AR` entry; identical aliases `H6-AR-MRAA` and `H6-AR-MRAA-CC`; ids list updated |
| `src/approach/pgq_state.py` | registers `H6-AR-MRAA` and `H6-AR-MRAA-CC` to `qmc_gaussian_closure` |
| `tests/test_h6_c094_mraa.py` | 15 contract tests (V1-V12 below) |

Telemetry fields (task-end `h6_c094_mraa` event, aggregated into `diag_counts`):
`c094_mraa_batches`, `c094_mraa_samples`, `c094_mraa_pairs`,
`c094_mraa_loss_sum`, `c094_mraa_absdiff_sum`, `c094_mraa_absdiff_max`,
`c094_mraa_active`, `c095_mraa_cardinality_scale_sum`,
`c095_mraa_reference_classes`, `c095_mraa_effective_loss_sum`,
`c095_mraa_feature_grad_norm_sum`,
`c095_mraa_feature_grad_norm_per_sample_sum`, plus task-end means
`c094_mraa_loss_mean`, `c094_mraa_absdiff_mean`,
`c095_mraa_effective_loss_mean`, `c095_mraa_cardinality_scale_mean`,
`c095_mraa_feature_grad_norm_mean`,
`c095_mraa_feature_grad_norm_per_sample_mean`.

## 5. Invariants

- Flag off: `_c094_mraa_term` returns `None` before touching tensors; parent loss
  path is bit-identical.
- Targets `z_old` and old-class means are detached; gradient flows only through
  `z_new` (shared feature tensor).
- `ANCHOR_WEIGHT = 1.0` fixed a priori; no task-index, task-position, epoch,
  protocol literal, dataset literal, future information or external controller.
- `C0` is captured once at the first active MRAA call and stays fixed for the
  entire run; later growth of the stored old-class set changes `C` only.
- Exceptions and non-finite losses skip the auxiliary term (never kill training).
- Active only inside `_distill_routed` (LEBT-active tasks) where stored old means
  exist; pre-LEBT path untouched.
- Only the routed `kd` term is changed; clipping, optimizer, learning rate,
  APG, LEBT routing, Gaussian transport, readout and schedule are unchanged.

## 6. Verification Contract (implemented in `tests/test_h6_c094_mraa.py`)

- V1 flag gating and `GLIA_H6_C094=0` kill switch.
- V2 exact cosine-profile formula, stats, raw loss.
- V3 analytical feature-gradient norm and per-sample norm match PyTorch autograd.
- V4 zero loss / zero absdiff when `z_new == z_old`.
- V5 gradient flows only through `z_new`; `z_old` / `old_means` grads are None.
- V6 positive-rescaling invariance with `normalize=True` (contrast raw mode).
- V7 invariance to duplicating old-class means.
- V8 cardinality scale equals `sqrt(C/C0)` (C=8, C0=2 -> loss 2x raw, scale 2.0)
  and rejects non-positive reference count.
- V9 shape validation on mismatched sample/feature dims or empty old means.
- V10 `H6-AR` carries both flags; `H6-AR-MRAA` and `H6-AR-MRAA-CC` are exact
  clones; PGQ mapping and quadrature validation resolve all aliases.
- V11 hook returns None when flag off; inert without stored old classes; per-task
  stats accumulation/reset; reference count captured once and held across tasks
  (means 3 -> 12 gives cumulative scale 1.0 + 2.0 = 3.0 while reference stays 3).
- V12 source dispatch: `_distill_routed` calls `_c094_mraa_term(t, z_new, z_old)`
  and adds `_mraa_term` to `kd`; `bicyc_lebt_apg` emits `h6_c094_mraa`.

Stage 0 server CPU verification additionally covers the H6-AR foundation test,
related regression modules, config identity, PGQ alias resolution, and the
invariance of the run-fixed reference class count across tasks.

## 7. Falsification / failure conditions and stop policy

- **Inert**: `c094_mraa_batches == 0` or `c094_mraa_loss_sum == 0` on every task.
- **Active but non-binding**: active telemetry on all cells yet any of the six
  P0/P3 signed deltas `<= 0` or terminal coverage `< 8/10` (P0) / `< 16/20` (P3).
- **Wrong-side / over-constraint**: late retention cells t8/t13 and F_last do
  not improve while aggregates move, or immediate acquisition cells t14/t19
  degrade because the compensation over-strengthens the anchor.
- **Gradient-level falsification**: measured analytical MRAA feature-gradient
  norm does not decay with growing `C` in the uncompensated reference (C096) or
  the compensated effective gradient does not recover strength; then the
  cardinality-dilution explanation is insufficient.
- **Stop condition (manual requirement)**: if either protocol fails any strict
  metric or coverage gate, stop C095; do not tune the multiplier in place, do not
  run 30ep/200ep, and do not promote. A 10ep pass is only screening; 30ep/200ep
  require a separate Brain decision.

## 8. Experiment plan (Controller-owned; Worker runs no GPU training)

1. **Stage 0 CPU**: new MRAA tests (15), `test_h6_ar_foundation.py`, related
   regression modules, config identity, PGQ alias, reference-count invariance.
2. **Stage 1 10ep seed0 P0/P3**: `v3_strict` against the matched active baseline
   (currently B0-H6WEIGHT; diagnostic screening only until Controller confirms
   Official-B0 identity). Required: six signed deltas strictly `> 0` and terminal
   coverage `>= 8/10` (P0) and `>= 16/20` (P3).
3. **Read first**: full `acc_tag` matrices and taskwise decomposition on
   t8/t13/t14/t19; `h6_c094_mraa` telemetry per task (`C`, `C0`, scale, raw and
   effective loss, analytical feature-gradient norm, per-sample norm); old-class
   SNR / within energy / P_D trace; canonical metrics and coverage.
4. **No Worker GPU training**; formal stage scheduling, gates, evidence and
   promotion are Controller-owned.

## 9. Manual research requirements — item-by-item response

- **R1 (DABC stop; no radius tuning)**: accepted. C095 is not DABC and does not
  touch gradient clipping, block budgets or radii. It changes only the MRAA
  scalar's cardinality scaling.
- **R2 (decompose C094; find actionable training-dynamics feature)**: accepted.
  The spec records the C094 taskwise decomposition (t8/t13 retention-shaped,
  t14/t19 acquisition-shaped) and targets the specific hypothesis that MRAA's
  class-averaged feature-gradient strength dilutes with old-class cardinality.
- **R3 (MRAA-CC formula and properties)**: implemented exactly:
  `L_MRAA-CC = sqrt(C/C0) * L_MRAA`; `C0` captured on first activation; first
  active batch identical to C094; P3 25->95 gives ~1.949; no tuned parameter,
  task index, epoch or future information; original MRAA target, optimizer, lr,
  clipping, APG, LEBT and Gaussian transport unchanged.
- **R4 (direct gradient telemetry)**: implemented analytically via the cosine
  normalization Jacobian without extra backward or graph retention; tests compare
  analytical norm to autograd; telemetry records batch Frobenius norm, per-sample
  mean norm, raw loss, effective loss, current old-class count, reference count
  and multiplier.
- **R5 (Executor taskbook Stage 0/Stage 1/stop conditions; baseline identity)**:
  followed. Stage 0 CPU validation is run on the server in a fresh per-candidate
  directory; Stage 1 10ep seed0 P0/P3 is Controller-scheduled; the
  B0-H6WEIGHT vs Official-B0 identity caveat is recorded and not altered.
- **R6 (no parallel algorithm; operator clarification)**: Candidate A is the
  requested faithful port of `candidate/H6-AR-MRAA-CC` @ `26ffb626` onto the
  assigned worktree base `fc93a035`; Candidate B (C096) is the requested paired
  ablation/control of the same MRAA-CC mechanism (fixed unit multiplier,
  telemetry-only reproduction of C094) rather than an unrelated algorithm. The
  resulting tension with the general A/B independence requirement is stated
  explicitly in C096's §5C response and in both bundle `research_notes`.

## 10. Candidate card body

C095 = MRAA-CC: memory-referenced angular anchor with cardinality compensation.
C094 MRAA anchored the current model's cosine profile to all stored old-class
means on LEBT-active batches, but its `1/(B*C)` class average dilutes the
feature-gradient norm as the old-class set grows. C095 multiplies the existing
MRAA loss by `sqrt(C/C0)`, with `C0` the stored old-class count at the first
active batch of the run, and adds exact analytical feature-gradient telemetry
(no extra backward) to directly test whether the compensation restores effective
gradient strength. First activation is identical to C094; the only changed
mechanism is the state-derived cardinality scale; no protocol literal, tuned
coefficient, task index or protected file is touched.
