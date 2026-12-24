<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C025's support-weighted A-map momentum carry reduced coverage despite six positive aggregate deltas, so optimizer continuity is not the binding defect. The untested transport object is the nonlinear QMC first moment: E[A(X)] differs from A(mu) by a Jensen curvature residual at every boundary. Closing only this mean residual while rigidly translating the mapped cloud should reduce recursive class-centre drift without changing covariance or higher centred moments.","activation_counts":["pgq"],"effect_counters":{"mean_closure_applied_count":1,"mean_closure_nonzero_count":1},"falsifier":"The implementation test is invalid if any H6-AR post-task-0 pgq adapt record lacks mean_closure_enabled=true or mean_closure_applied_count=n_old. A nonzero mean_jensen_norm on nonlinear boundaries is required for a non-degenerate test. The scientific hypothesis is falsified if active closure fails any v3_strict 10ep signed delta or P0/P3 coverage threshold, reproduces C019/C021's early-task terminal collapse, or fails later strict 30ep/200ep gates. Affine maps must retain zero residual up to numerical precision and covariance must remain unchanged."} -->

# C026 — Centre-mean closure for composition-aware nonlinear QMC transport

- **Candidate / parent:** C026 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; isolated worktree base `4484232b57e114b8a56f11ce7272a0efdf7e00f9` contains only harness commits above that parent.
- **Chosen direction:** C / `transport_composition`, specifically the first-moment closure of repeated nonlinear A-map transport.
- **Non-inheritance:** no C025 momentum state, no C016 scalar covariance gauge, no C019/C021 covariance replacement, no LEBT/APG weight or projector change.

## Observed failure and independent postmortem

C025 was active as an implementation but failed the official 10ep seed0 screen with six positive signed deltas: P0 `+1.350/+0.458/+1.670` with coverage 6/10; P3 `+1.500/+0.858/+0.340` with coverage 14/20. Its parent C015 passed the same screen at 8/10 and 16/20. Thus the specific support-projected momentum carry did not recover coverage and degraded the P0 aggregate margins. The gate reason alone does not identify a cause; the relevant conclusion is narrower: direction-selective optimizer-state continuity is still the wrong object for this bottleneck.

C015's later 30ep failure (P0 `d_F_last=-0.43`, coverage 5/10; P3 coverage 13/20) remains unresolved. C016, C019 and C021 tested scalar, global-affine and local-Jacobian **covariance** interventions respectively and failed, with C019/C021 showing early-task support collapse. Those results warn against further covariance substitution but do not test the Jensen residual of the transported mean.

## Scientific hypothesis

For each stored old class, QMC-GC currently writes `mu_next = mean_i A(mu + Z_i L^T)`. Under nonlinear A, this includes a curvature/Jensen displacement from `A(mu)`, which is then re-Gaussianised and fed into the next boundary. Repeated closures can accumulate this first-moment displacement even when the classifier's aggregate metrics remain positive. C026 removes only this curvature-dependent mean increment, making class centres follow the composition of centre pushforwards while retaining the full nonlinear QMC covariance and all centred higher-order shape information.

This is a falsifiable transport-composition hypothesis, not a claim that the exact probabilistic mean of a nonlinear pushforward is generally `A(mu)`. The candidate deliberately tests a curvature-free closure; if the discarded Jensen term is beneficial, coverage or acquisition should degrade and the mechanism must be rejected.

## Mathematical derivation

Let `X_c = mu_c + Z L_c^T` be the fixed centred/whitened QMC design transported through the stored Gaussian and `Y_ci = A_g(X_ci)`. The parent uses

`mu_c^parent = (1/N) sum_i Y_ci = E_QMC[A(X_c)]`.

Taylor expansion around `mu_c` gives

`E[A(X)] = A(mu) + (1/2) sum_ij Sigma_ij partial_i partial_j A(mu) + O(E||X-mu||^3)`.

C026 defines the residual `r_c = A_g(mu_c) - mean_i Y_ci` and writes

`Y_ci^C026 = Y_ci + r_c`, hence `mu_c^C026 = A_g(mu_c)`.

For every centred moment of order `k >= 2`,

`E_QMC[(Y^C026 - mean(Y^C026))^{tensor k}] = E_QMC[(Y - mean(Y))^{tensor k}]`.

In particular `Cov(Y^C026)=Cov(Y)` exactly up to floating-point roundoff. For affine `A(x)=xW^T+b`, centred QMC design makes `r_c=0` up to numerical precision, so the mechanism is affine-exact and degenerates to the parent rather than introducing an arbitrary permanent offset. Across boundaries the centre recursion becomes `mu_{t+1}=A_t(mu_t)` instead of recursively incorporating each Jensen residual.

## Implementation grounding

- `src/approach/pgq_state.py`: add `close_mapped_mean`; `QuadratureState.map_class` optionally computes the actual wrapped `A_g(mu)` and applies one rigid translation after the real QMC/PGQ map. `record_task` exposes the enable flag.
- `src/approach/bicyc_lebt.py`: the existing `_adapt_routed -> _pgq.map_class -> samples_new.mean -> self.means/covs/covs_raw` state write is retained. Aggregate real per-class counters into each `pgq` adapt record: applied/nonzero counts and Jensen norm mean/max.
- `src/approach/bicyc_lebt_apg.py`: pass the H6-native config flag when constructing the real `QuadratureState` consumer.
- `src/approach/h6_invariant_ops.py` and `src/approach/glia61/config.py`: add default-off `use_qmc_centered_mean_closure`; enable it only on the registered `H6-AR` arm.
- `tests/test_h6_c026_mean_closure.py`: affine exactness, nonlinear two-hop centre composition, covariance/centred-shape invariance, default-off parity, persistent/QMC paths, no-gradient behavior, config scope, telemetry serialization and malformed/non-finite rejection.

No training loss, optimizer, protocol, task index, future information, replay, evaluator, official B0 or protected lifecycle file is changed. The A-map remains the real LEBT-wrapped consumer; only the state write's first moment changes.

## Predicted effects and long-horizon observable

- At every adapted old-class boundary, `mean_closure_applied_count == n_old`; nonlinear maps should produce nonzero `mean_jensen_norm`, while an affine control must produce approximately zero.
- Relative to C015/C025, terminal coverage should recover to at least P0 8/10 and P3 16/20 without losing any of the six positive signed deltas. Unlike C019/C021, early-task terminal deltas must not collapse because covariance support is preserved.
- **Long-horizon prediction:** on 30ep/200ep, removing per-hop Jensen increments should prevent the task-age tail deterioration seen on C015; per-task terminal deltas should not become increasingly negative with task age, while `mean_closure_applied_count` remains equal to `n_old` and Jensen residual telemetry remains finite. This is tested by the official age-indexed terminal matrices plus per-boundary `pgq` records, never by adding accuracy to training.

## Falsification and verification plan

1. Missing enable flag, applied count different from `n_old`, all-zero nonlinear residuals, or a covariance change in the affine/nonlinear unit controls means the mechanism was not validly tested.
2. Any non-positive 10ep signed delta, P0 coverage below 8/10, P3 below 16/20, or C019/C021-like early-task collapse falsifies the claimed benefit at screening.
3. The same strict conditions at 30ep and the prescribed two-seed 200ep rules decide longer-horizon value; CPU tests and six positive means alone are not success claims.
4. The Controller alone runs official 10ep P0/P3 seed0, then 30ep seed0 only on promotion, then 200ep seeds 0/1 only on confirmation. Worker verification is limited to reproducible server CPU tests.

## Ablation and interpretation boundary

The default-off constructor is the matched ablation: identical quadrature design and mapped cloud, but no translation. The mechanism isolates first-moment closure from covariance closure by construction. A negative result rejects this centre-mean closure; it does not prove that every possible transport-composition correction is invalid, just as C025 rejects its specific momentum transport rather than all optimizer-continuity ideas.
