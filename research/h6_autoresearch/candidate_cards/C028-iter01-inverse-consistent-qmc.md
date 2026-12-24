<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C027 changed the training graph of both A and D, whereas C028 leaves all learning frozen and repairs only the old-class QMC state closure. A frozen routed D supplies an inverse-consistency residual on the actual old Gaussian support; one accepted linearised Gauss-Newton correction of A(X) should reduce recursive old-class transport error without adding backbone/adapter stability pressure or replacing the nonlinear QMC moments by A(mu).","activation_counts":["pgq","lebt"],"effect_counters":{"inverse_consistent_qmc.calls":1,"inverse_consistent_qmc.accepted":1,"inverse_consistent_qmc.residual_decrease_sum":1,"inverse_consistent_qmc.correction_rms_sum":1},"falsifier":"Implementation evidence is invalid unless every enabled adaptation record has calls==n_old, finite per-class initial/final weighted residuals, and nonincreasing actual residual for every class; at least one accepted nonzero correction with positive residual_decrease_sum is required for a non-degenerate mechanism test. The claimed algorithmic benefit is falsified by any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or a later strict 30ep/200ep failure. If residuals do not decrease, or decrease without improving task-age retention, the corresponding inverse-consistency causal claim is not supported."} -->

# C028 — Frozen-D inverse-consistent QMC state closure

- **Candidate / parent:** C028 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; isolated worktree base `a1303d3558bd16ae857aa56ea02a4b8caa0cf453` is clean and has no algorithm-scope difference from C015.
- **Chosen direction:** `C/transport_composition: frozen-D inverse-consistent QMC projection`; the non-binding E/APG clue was not followed because C018/C023/C024 already isolated activity transport, activity reset and current-subspace release without recovering strict coverage.
- **Single mechanism:** correct only the detached old-class QMC cloud after its ordinary nonlinear A-map pushforward. No loss coefficient, optimizer state, APG operator, routing basis, protocol setting, evaluator or official B0 changes.

## C027 postmortem and failure model

C027 restored both inner adapter gradients in the existing cycle losses. Its official 10ep seed0 result was P0 `d_A_last=+1.320`, `d_A_inc=+0.665210`, `d_F_last=+1.160`, coverage 8/10; P3 `+0.700/+0.720532/-1.070`, coverage 12/20. Thus the specific two-sided graph failed the strict screen on P3 forgetting and terminal coverage. Relative to C015, P3 coverage fell from 16/20 to 12/20 and the F_last delta reversed sign.

The immutable terminal matrices locate the failure rather than treating the Gate text as a cause. P0 terminal deltas were `[+3.5,0,+2.3,+0.7,+2.4,+1.1,+4.9,-0.4,+0.3,-1.6]`. P3 deltas were `[-4.8,-1.8,-0.8,+1.2,+0.6,-0.4,+6.0,+1.6,-2.4,+3.0,+0.6,+0.4,+5.4,+0.8,-1.0,-0.2,-1.2,+2.8,+1.0,+3.2]`. P3 newest-task acquisition improved relative to C015 (task19 +3.2 versus -2.6), while multiple early tasks degraded. This is inconsistent with a pure plasticity deficit and motivates the working hypothesis that allowing the cycle objective to move D can disturb its new-to-old coordinate anchor. That is a causal hypothesis, not an established fact.

The C027 source snapshot verifies dispatch, but the bundled `diag_counts.json` contains only generic apg/lebt/pgq counts; it does not retain the implemented inner-gradient norms or routed per-mode residual trajectories. Therefore this postmortem does not claim that inverse residuals actually fell. The scientific conclusion is limited to rejection of this particular two-sided training graph as a strict coverage fix, not rejection of all inverse-consistency mechanisms.

C028 tests a different object: the inverse residual **on stored old-class QMC support**, with D and A held fixed after training. It neither repeats C027's parameter-gradient change nor C026's replacement of `mean(A(X))` by `A(mu)`. The ordinary nonlinear QMC cloud is the initialization and all empirical moments are recomputed after the accepted correction.

## Mathematical formulation

For one old class, let `X` be the exact deterministic QMC source cloud in the old feature frame and `Y0=A_g(X)` the parent's mapped cloud. Let `D_g` be the already trained, frozen routed new-to-old map. Using the existing old-cycle basis and nonnegative mode weights, define

`B = U_old diag(sqrt(W_cyc))`,    `R(Y) = (D_g(Y)-X) B`.

The weighted residual is `E(Y)=mean(||R(Y)||^2)`, exactly the old-support analogue of the parent's routed cycle geometry. Let `J` be the Jacobian of `D_g(Y)B` with respect to `Y` at `Y0`, `g=J^T R(Y0)`, and `h=J g`. Along `Y=Y0-eta*g`, the first-order residual is `R-eta*h`; its unique positive linearised minimiser is

`eta* = <R,h>/<h,h> = (g^T g)/(h^T h)`.

The implementation computes `g` by reverse mode and `h` by forward-over-reverse JVP, never materialising the `(N*S)^2` Jacobian. It evaluates the true nonlinear residual at `Y0-eta*g`. The proposal is accepted only on a strict actual decrease; otherwise eta is halved deterministically (at most six backtracks), and if no decrease is found the exact parent cloud `Y0` is retained. Zero residual, zero gradient or zero tangent fail closed to the parent. This safeguard constrains numerical inverse projection, not accuracy or protocol behavior.

The accepted cloud then follows the existing state write: `mu_new=mean(Y)`, `Sigma_raw_new=cov(Y)`, existing shrinkage and `covs_raw` synchronization. D's parameters receive no gradient and no optimizer step; A and the backbone are already frozen at this boundary. No new trainable parameter, old image, exemplar or external controller is introduced.

## Causal path and non-redundancy

1. **Target mechanism:** support-specific inverse inconsistency in recursive Gaussian transport, rather than a generic downstream covariance/projector perturbation.
2. **Stability:** reducing actual `D_g(A_g(X))-X` on old supports should reduce class-dependent displacement and shape errors before they become the next boundary's Gaussian state.
3. **Plasticity:** the current-task training gradients and newly born class distributions are untouched; the mechanism does not buy retention by adding old-feature gradient suppression.
4. **Protocol invariance:** X, D_g, U_old and W_cyc are all current-run H6 state. There is no task index, task count, protocol label, epoch schedule or P0/P3 parameter.
5. **Non-redundancy:** this is one numerical projection with one causal object. It does not combine a second APG, momentum, covariance-gauge or cycle-gradient intervention.

## Predicted effects and falsification

1. Every enabled post-task-0 boundary must log `calls==n_old`; every class has finite initial/final residual and `final<=initial`. At least one accepted nonzero correction and positive aggregate residual decrease are required for a non-degenerate mechanism test.
2. Relative to matched C015 diagnostics, accepted corrections should lower old-support routed inverse residuals without changing current-batch losses or adapter parameters. No decrease means the numerical mechanism failed; a decrease without accuracy benefit rejects the proposed causal relevance.
3. At 10ep the prediction is preservation or improvement of C015's strict pass: all six signed deltas positive, P0 coverage at least 8/10 and P3 at least 16/20. Any failed condition falsifies the claimed benefit; CPU tests cannot substitute for this.
4. **Long-horizon observable:** on promoted 30ep/200ep runs, cumulative per-class inverse-residual decrease should accompany less task-age-dependent terminal loss than C015's 30ep trajectory (P0 5/10 and P3 13/20), rather than an early-only coverage gain. Final claims remain subject to strict 30ep and two-seed 200ep Controller gates.
5. A rejected/no-op pattern localizes an inert or ill-conditioned D inverse; accepted residual reduction with broad terminal regressions would indicate that the trained D is not a valid old-support inverse teacher, not that the numerical projection failed.

## Implementation grounding

- `src/approach/h6_invariant_ops.py`: default-off `use_inverse_consistent_qmc`; differentiable weighted residual, J^T R, JVP, linearised step, true-residual acceptance and per-class telemetry.
- `src/approach/pgq_state.py`: optional `post_map(X,Y)` inside the real `QuadratureState.map_class`, before mapped hashes/persistent state writes. Default None preserves the original path; C028 uses QMC-GC only.
- `src/approach/bicyc_lebt.py`: `_adapt_routed` constructs the existing routed D from `distiller_module`, freezes its parameters, applies the correction to each detached QMC cloud, then retains the existing empirical mean/covariance writes. Per-class and aggregate records enter the real PGQ adaptation record.
- `src/approach/lebt_controller.py`: cumulative calls/acceptance/residual/decrease/displacement counters enter LEBT diagnostics.
- `src/approach/glia61/config.py`: enables only registered `H6-AR`; C015/QMC controls and default config remain off.
- `tests/test_h6_c028_inverse_consistent_qmc.py`: linear-step and weighted-residual checks, nonlinear acceptance, zero-residual/zero-Jacobian fallback, frozen parameters, invalid-input behavior, config scope, real caller dispatch and source/hash ordering.

## Verification and interpretation boundary

The worker packages every modified/new tracked payload with relative paths and SHA256, overlays it on the isolated worktree base commit in a fresh server-side temporary copy, and runs targeted CPU tests using the training interpreter. No worker training, official experiment or long GPU allocation is permitted. The Controller alone schedules the registered 10ep P0/P3 seed0 screen and any promoted stages.

A unit-test pass establishes implementation readiness only. A Gate result is not a causal explanation; the per-class residual records and raw canonical matrices must jointly decide whether inverse-consistent state closure was active and scientifically useful.
