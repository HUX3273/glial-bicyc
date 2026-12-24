<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C028's frozen-D Euclidean inverse projection optimizes coordinate agreement without protecting the old readout's decisions. C031 instead corrects each detached QMC pushforward by a Gauss-Newton residual built from the exact official nearest/runner-up Mahalanobis margin, and accepts a proposal only when real margin MSE strictly decreases while inverse-coordinate MSE does not increase. This should reduce recursive old-support decision damage without changing A/D training or suppressing new-task acquisition.","activation_counts":["lebt","apg","pgq"],"effect_counters":{"c031_readout_margin_qmc.calls":1,"c031_readout_margin_qmc.accepted":1,"c031_readout_margin_qmc.rejected":1,"c031_readout_margin_qmc.margin_decrease_sum":1,"c031_readout_margin_qmc.final_coordinate_mse_sum":1},"falsifier":"The implementation is inert or incomplete if any enabled routed task lacks one record per old class, outcome counters do not sum to calls, or every eligible correction is rejected/zero. Every accepted record must have strictly lower real margin MSE and no larger coordinate MSE. The algorithmic claim is falsified by any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or a later strict 30ep/200ep failure. Active accepted corrections with broad early-task loss reject this readout-margin projection rather than licensing a step-size or threshold sweep."} -->

# C031 — Readout-margin-consistent inverse QMC closure

- **Candidate / parent:** C031 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; isolated worktree HEAD `e95d0bdeeb21dac87f004414abb34dd33b61b4b1` has no algorithm-scope difference from C015.
- **Chosen direction:** `pivot: decision-aware inverse QMC state closure`; the non-binding A-map continuity clue is not followed. C005/C020/C025 momentum transport and C030's objective denominator are not inherited.
- **Single mechanism:** after the ordinary QMC-GC pushforward `Y=A(X)`, take one frozen-D Gauss–Newton correction in the exact old-readout margin geometry. Backbone and boundary A/D training, LEBT masks, APG, Gaussian moment arithmetic, evaluator and B0 remain unchanged.

## C030 postmortem and independent failure model

C030 failed the official 10ep seed0 screen. P0 signed deltas were `+1.210/+0.318020/+1.590` with coverage 6/10, below C015's 8/10. P3 deltas were `+1.500/+0.775071/-0.630` with coverage 14/20, below C015's 16/20. Thus identity-risk normalization changed the optimization dose but did not preserve terminal task coverage, and P3 forgetting moved in the wrong direction.

The immutable matrices give a more specific observation than the Gate text. Relative to C015, C030's P3 diagonal acquisition accuracy increased by 1.13 points on average, while terminal accuracy on the oldest ten tasks decreased by 0.98 points on average. P3 tasks 0, 1, 5 and 10 changed by `-2.4`, `-2.2`, `-2.4` and `-3.0` points, whereas tasks 15, 16, 18 and 19 changed by `+1.4`, `+1.8`, `+2.0` and `+1.8`. On P0, C030's late-half terminal mean was 0.68 points below C015. Improved acquisition therefore coexisted with task-age-structured retention loss; this is not a global plasticity deficit.

C030's source path changed official outcomes, but its evidence bundle contains only generic `apg/lebt/pgq` counts, not the implemented identity/relative-loss records. Consequently, nonzero normalization magnitude and low-drift amplification are not independently auditable. I reject the specific normalization as a strict improvement, but do not claim a measured relative-loss causal trajectory. C031 does not search another denominator or another A-map geometry. It addresses a different mathematical object identified after C028: an inverse residual should preserve the old readout's decisions, not merely old Euclidean coordinates.

## Scientific hypothesis and mathematical derivation

For old-space feature `x`, the official normalized Mahalanobis readout uses

`u(x)=x/||x||` when normalization is enabled, `u(x)=x` otherwise;

`d_k(x)=(u(x)-u(mu_k))^T Q_k (u(x)-u(mu_k))`,

where `mu_k` and `Q_k` are the stored old-class means and official inverted covariances. For each source QMC sample `x`, let `a` and `b` be its nearest and second-nearest old prototypes. The teacher margin is

`m(x)=d_b(x)-d_a(x) >= 0`.

C031 defines the inverse residual on the mapped cloud `Y=A(X)` by

`r(Y)=((d_b(D(Y))-d_a(D(Y)))-m(X))/s(X)`,

with `s=m` when `m>1e-12`, and `s=d_b` (or one in a fully degenerate tie) otherwise. The nearest/runner-up indices and scale are detached from the teacher. This is a dimensionless, protocol-free residual in the exact readout geometry; it introduces no softmax temperature, task index, protocol label, replay or future statistic.

Let `J` be the Jacobian of `r` with respect to `Y`. The candidate computes

`g=J^T r`, `h=J g`, `eta=(g^T g)/(h^T h)`,

using reverse-mode gradients plus forward-over-reverse JVP, then proposes `Y'=Y-eta*g`. Deterministic backtracking evaluates the actual nonlinear residual, not its Taylor approximation. A proposal is accepted only if

1. `MSE(r(Y')) < MSE(r(Y))` strictly; and
2. `MSE(D(Y')-X) <= MSE(D(Y)-X)`.

The second condition is a lexicographic safeguard against decision-equivalent inverse drift, not a second weighted loss. If no proposal satisfies both conditions, the parent cloud is retained bit-for-bit. D's parameters and `requires_grad` flags are never changed, and no gradient is requested for them.

This is materially different from C028: C028 minimized weighted Euclidean `D(Y)-X`; C031 minimizes old-readout margin mismatch and merely forbids coordinate worsening. It is also distinct from C029/C030, which changed direct A training objectives. Here the trained map and its current-task fit are untouched; only the detached Gaussian state closure is corrected.

## Causal path and non-redundancy

1. **Stability / terminal coverage:** preserving nearest/runner-up margins directly constrains the quantity that determines old-class decisions, rather than assuming Euclidean inverse consistency is decision-preserving.
2. **Plasticity:** A and D receive no new stability gradient and current-task CE/distillation losses are unchanged. There is no old-class projector, exposure reduction or replay mechanism to buy retention by suppressing learning.
3. **Protocol invariance:** margins, prototypes and precision matrices are computed from whatever old-class state is currently stored; class count and boundary count never enter a rule.
4. **Long horizon:** every accepted boundary correction must reduce real margin error without coordinate harm. The falsifiable prediction is lower accumulated early/task-age terminal loss at 30ep and two-seed 200ep, not merely a smaller numerical residual at 10ep.
5. **Non-redundancy:** this is one numerical state-closure operator. It does not stack covariance gauges/replacements, momentum carry, APG state/projector changes, cycle-gradient restoration, A-objective normalization or C028's Euclidean projection.

## Predicted effects and falsification

1. Every enabled routed task must emit `c031_readout_margin_qmc` with exactly one record per old class, complete accepted/rejected/zero outcome counters and finite margin/coordinate summaries. `accepted>0` on at least one eligible class is required for a non-inert mechanism; `accepted_fraction` exposes saturation.
2. For every accepted class, `final_margin_mse < initial_margin_mse` and `final_coordinate_mse <= initial_coordinate_mse`. Any violation is an implementation failure. `margin_decrease_sum`, `correction_rms_sum`, `scale_fallback` and nearest-margin nonnegative fractions measure actual effect rather than dispatch alone.
3. The 10ep prediction is recovery or improvement of C015's strict pass: all six signed deltas positive, P0 coverage at least 8/10 and P3 at least 16/20. In particular, P3 early tasks must not repeat C030's acquisition-plus-retention-loss tradeoff.
4. At 30ep/200ep, accepted corrections must accompany flatter task-age terminal losses. If accepted corrections reduce margin residual but coverage worsens, the decision-margin projection is rejected; if all corrections reject, the mechanism is numerically inert and must not be interpreted as a falsified theory.
5. No step-size, acceptance-threshold, covariance or APG sweep is justified by failure. Unit tests and positive aggregate metrics cannot substitute for the independent coverage Gate.

## Implementation grounding and verification

- `src/approach/lebt_controller.py`: exact readout-margin residual, frozen-input Gauss–Newton/JVP correction, real nonlinear two-condition acceptance, and per-task fail-closed diagnostic serialization.
- `src/approach/bicyc_lebt.py`: real `_adapt_routed -> QuadratureState.map_class -> post_map -> mean/covariance write` dispatch; bounded per-task/per-class counters. No model parameter or `requires_grad` flag is modified.
- `src/approach/pgq_state.py`: optional post-map callback before cloud hashes and state writes; default `None` preserves the parent path.
- `src/approach/h6_invariant_ops.py`: default-off `use_readout_margin_qmc` configuration field.
- `src/approach/glia61/config.py`: enable only registered `H6-AR`; C015, QMC controls and default config remain off.
- `tests/test_h6_c031_readout_margin_qmc.py`: numerical margin reduction, coordinate safeguard, zero residual, radial invariance, zero-Jacobian rejection, malformed input, config scope, dispatch/serialization and callback/hash ordering.

Verification used an independent server `git archive` of C015, overlaid six payload files and matched all six SHA256 hashes. Server CPU tests passed **27/27**: C031 9/9, C015 9/9 and R341 9/9. Import/dispatch and compilation checks passed for all six payload files. No worker-launched training or GPU experiment was performed. Controller alone will run the registered 10ep P0/P3 seed0 screen and any promoted stages.

## Research notes

Protocol SHA256 matched task `protocol-603da8a05f5a`; all 38 snapshot manifest files, four core hashes and `history_ref` matched snapshot `ms_208eabfec244deb4`. C030 raw matrices/report were read from immutable evidence commit `65e14b3d015de39de6c081cf659a587958e33f57`; C015 comparisons came from its registered 10ep evidence. The candidate changes no protected harness, evaluator, dataset, B0, Gate or Controller file.
