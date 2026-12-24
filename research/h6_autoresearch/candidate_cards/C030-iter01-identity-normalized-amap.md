<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C029 removed the A-map's radial supervision and suffered severe P3 composition failure. C030 retains every raw-coordinate residual but divides direct old-to-new A regression by the detached identity-map risk MSE(z_old,z_new). This makes the A objective a dimensionless unexplained-transport fraction: zero for a perfect map and one for the identity map. It should prevent feature-displacement scale from changing the effective A-map dose across protocols and budgets without creating C029's radial nullspace.","activation_counts":["lebt","apg","pgq"],"effect_counters":{"c030_identity_normalized_amap.backbone.calls":1,"c030_identity_normalized_amap.adapt.calls":1,"c030_identity_normalized_amap.backbone.non_unit_scale":1,"c030_identity_normalized_amap.adapt.non_unit_scale":1,"c030_identity_normalized_amap.adapt.relative_mse_mean":1},"falsifier":"The implementation test is invalid if any enabled routed task lacks backbone/adapt records with positive calls and finite raw, identity and relative MSE summaries, or if non_unit_scale remains zero on every eligible call (the intervention was numerically identical to the parent). The claimed algorithmic benefit is falsified by any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or a later strict 30ep/200ep failure. Active relative loss with small-drift amplification and newest-task loss identifies dose instability; active loss with broad early-task retention loss rejects this normalization hypothesis rather than licensing another scale search."} -->

# C030 — Identity-risk-normalized A-map regression

- **Candidate / parent:** C030 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; the isolated worktree base `540750deb187911386487654f3a668fbe4225f36` differs from C015 only in lifecycle harness files.
- **Chosen direction:** `pivot: scale-invariant A-map transport objective`; the non-binding affine-support-anchor clue is not followed. C001-C004's affine-anchor family is not reopened.
- **Single mechanism:** replace only direct old-to-new A-map coordinate MSE by its identity-risk-normalized form in backbone distillation and boundary adaptation. D, cycle/pair arithmetic, Gaussian state writes, QMC-GC, LEBT routing, APG, optimizer state, evaluator and B0 remain unchanged.

## C029 postmortem and independent failure model

C029 failed the official 10ep seed0 screen. P0 signed deltas were `+1.860/+0.809468/+1.410` with coverage 8/10. P3 deltas were `-0.030/+0.325840/-6.240` with coverage 8/20. Relative to C015, P3 coverage fell from 16/20 to 8/20 and the early/intermediate task losses dominated: C029-minus-C015 terminal differences include task0 `-20.4`, task9 `-19.2`, task10 `-15.0`, while tasks14/16/18 improved by `+13.6/+17.4/+13.6`. P0 did not show the same collapse. This is protocol- and task-age-structured retention damage coexisting with strong late-task acquisition, not a global plasticity deficit.

C029's target-norm spherical objective makes every positive radial rescaling of a prediction an exact zero-loss direction. The observed P3 chain is consistent with under-constrained radial/angular transport composing adversely across more boundaries; however, radial contraction is a **working hypothesis, not a measured fact**. The immutable C029 bundle contains generic apg/lebt/pgq counts but not the implemented spherical call, scale or chord records. Source identity and changed outcomes establish that the candidate path affected training, but they do not certify nonzero spherical effects or prove a radial-collapse causal mechanism. C030 therefore does not add a radial coefficient or retune C029; it returns to the C015 raw-coordinate geometry and changes a different mathematical object: the normalization of the A-map objective by the identity baseline.

## Scientific hypothesis and mathematical derivation

The parent trains the A-map on current paired features `x=z_old`, `z=z_new` with

`L_parent = MSE(A(x), z)`.

This measures absolute coordinate error. Its gradient dose relative to CE, D and cycle objectives changes with the magnitude of feature displacement, even when the *fraction* of transport error is unchanged. The effect can vary with feature scale, task composition and training budget.

C030 uses the identity map as the natural, protocol-free reference:

`d(x,z) = MSE(stop(x), stop(z))`,

`L_C030 = MSE(A(x), stop(z)) / s(x,z)`,

where `s=d` when `d>1e-12`, and `s=1` for near-zero displacement to avoid numerical amplification. The source and target are detached. The new loss has two exact reference values:

- `A(x)=z` gives `L_C030=0`;
- `A(x)=x` with non-degenerate `d` gives `L_C030=1`.

For any `c>0`, `(x,A(x),z) -> (cx,cA(x),cz)` leaves the loss unchanged, whereas raw MSE scales by `c^2`. Unlike C029, positive radial error is still penalized and produces a nonzero radial gradient; there is no readout-induced nullspace. The operation changes per-batch gradient dose and cross-batch weighting, not the forward A-map, its perfect-fit solution, or any state-write arithmetic.

This differs from C005/C013's class-count or feature-second-moment scaling: the denominator is the actual observed old/new displacement, i.e. the risk of doing nothing. It introduces no loss weight, task index, protocol label, fixed epoch rule, replay or future statistic.

## Causal path and non-redundancy

1. **Protocol invariance:** expressing A error relative to the identity baseline removes a pure feature-scale degree of freedom using only the current pair.
2. **Stability:** recursive old-Gaussian transport is supervised in units of required movement, preventing large raw displacement alone from increasing A's effective dose and crowding out the D/cycle anchors.
3. **Plasticity:** all coordinate residuals and current targets remain present; the mechanism neither suppresses CE nor buys retention through a spherical nullspace or stronger old-class projection.
4. **Long horizon:** per-task raw/identity/relative MSE records test whether unnormalized A dose grows relative to identity risk. The falsifiable prediction is a stable relative-loss trajectory and a flatter early/task-age terminal-loss pattern than C015/C029, followed by strict 30ep and two-seed 200ep gates.
5. **Non-redundancy:** this is one scalar normalization of the existing A regression in its two real training locations. It does not inherit C027 cycle gradients, C028 inverse projection, C029 spherical geometry, covariance replacements, APG interventions or momentum transport.

## Predicted effects and falsification

1. Every enabled routed task must emit both `backbone` and `adapt` records under `c030_identity_normalized_amap`, with positive `calls`, finite loss summaries and `c030_diag_complete=true`. Across eligible calls, `non_unit_scale>0` is required; zero everywhere means numerical identity with the parent. `identity_fallback` exposes any near-zero-displacement degeneracy.
2. The 10ep prediction is preservation or improvement of C015's strict pass: all six signed deltas positive, P0 coverage at least 8/10 and P3 at least 16/20. In particular, P3 must not reproduce C029's early/intermediate task collapse or newest-only gains.
3. At 30ep/200ep, relative MSE must accompany improved task-age terminal retention rather than only a changed aggregate. Any strict gate failure rejects the claimed benefit; unit tests cannot substitute.
4. If small `identity_mse` coincides with large gradient dose, newest-task degradation or A_inc loss, the normalization is destabilizing low-drift batches. If the loss is active but broad old-task retention worsens, identity-risk normalization is not a sufficient transport correction and must not be retuned as a new candidate.

## Implementation grounding and verification

- `src/approach/h6_invariant_ops.py`: default-off `use_identity_normalized_amap`; detached identity-risk normalization, exact perfect/identity references, near-zero fallback, finite/shape guards and scalar diagnostics.
- `src/approach/bicyc_lebt.py`: direct-A loss replacement in `_distill_routed` and `_adapt_routed`; bounded per-task/per-phase counters. Raw cycle/QMC values and D loss remain unchanged; incompatible GLIA40/RMAR paths fail closed.
- `src/approach/lebt_controller.py`: actual `c030_identity_normalized_amap` records enter the runner's per-task LEBT JSONL, with fail-closed completeness checks for enabled routed tasks.
- `src/approach/glia61/config.py`: enable only registered `H6-AR`; C015, QMC controls and default config remain off.
- `tests/test_h6_c030_identity_normalized_amap.py`: perfect/identity values, common-scale invariance, retained radial gradient, detached source/target, exact gradient scale, near-zero fallback, malformed input, config scope, bounded telemetry and real-call-path checks.

Verification requires an independent server checkout based on C015, payload SHA256 comparison, CPU unit tests for C030 plus C015 and R341 regressions, and a minimal import/dispatch smoke. No worker-launched training or GPU experiment is permitted. Controller alone will run the registered 10ep P0/P3 seed0 screen and any promoted stages.

## Research notes

Protocol SHA256 matched task `protocol-603da8a05f5a`; all 37 snapshot manifest files, four core hashes and `history_ref` matched snapshot `ms_eda3790920950480`. C029 raw evidence was read from immutable commit `b7df2119730fd683f93db29dd9ceb31278064c4f`. The candidate changes no protected harness, evaluator, dataset, B0, Gate or Controller file.
