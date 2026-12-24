<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C026's centre-mean closure did not solve terminal coverage and removed the beneficial or at least non-harmful nonlinear first-moment calibration; C027 therefore leaves Gaussian state, covariance, momentum, basis and APG weights unchanged. The untested object is the stop-gradient asymmetry of the existing BiCyc cycle objectives: A(D(z_new)) trains only outer A and D(A(z_old)) trains only outer D, so cycle stationarity is never imposed on both maps. Adapter-only two-sided cycle gradients should reduce inverse-composition error without adding any new cycle gradient to the backbone.","activation_counts":["lebt"],"effect_counters":{"two_sided_adapter_cycle.forward_new":1,"two_sided_adapter_cycle.forward_old":1,"two_sided_adapter_cycle.backward_new":1,"two_sided_adapter_cycle.backward_old":1,"two_sided_adapter_cycle.grad_nonzero_new":1,"two_sided_adapter_cycle.grad_nonzero_old":1},"falsifier":"The implementation test is invalid if enabled routed records lack two_sided_adapter_cycle.enabled=1, if forward/backward counts differ after completed batches, or if nonzero inner-gradient counters do not increase while adapter weights receive nonzero gradients. Forward values must equal the detached parent and z_new must receive no cycle gradient. The scientific benefit claim is falsified by any non-positive v3_strict signed delta, P0 coverage below 8/10, P3 below 16/20, or later strict 30ep/200ep failure. Reduced inverse-composition error is not established if cycle residuals do not decrease relative to the matched parent diagnostics."} -->

# C027 — Adapter-only two-sided BiCyc cycle gradients

- **Candidate / parent:** C027 on C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`; isolated worktree base `bf96791d7b5348b2868a6176a72c43408707b768` differs from that parent only in Controller/harness commits.
- **Chosen direction:** pivot to `E/bidirectional_cycle_consistency`; the assigned D/LEBT-basis clue was not followed because C007/C012/C017 and the repeated downstream-geometry failures do not justify another basis intervention.
- **Single mechanism:** change only the autograd connectivity of the two existing cycle losses. No loss weight, router, Gaussian moment, APG operator, optimizer state, evaluator or protocol parameter changes.

## C026 postmortem and failure model

C026 replaced the QMC first moment `E_QMC[A(X)]` by centre pushforward `A(mu)` through a rigid cloud translation. Its official 10ep seed0 result failed P0 `d_A_inc=-0.0178` and terminal coverage P0 6/10, P3 9/20, despite positive remaining deltas (P0 `d_A_last=+0.540`, `d_F_last=+1.230`; P3 `+0.430/+0.057/+1.770`). This is worse than C015's passing 10ep coverage 8/10 and 16/20. Raw terminal matrices show broad rather than single-task failure: P0 negative deltas occur on tasks 4, 5, 8 and 9; P3 has eleven negative tasks, including task 0 at -7.2 and newest task 19 at -6.0.

The evidence supports rejecting C026's centre-closure as a coverage fix; it does not prove that nonlinear pushforward means are generally harmful or that every first-moment intervention is invalid. The bundle contains real `pgq` records at all routed boundaries (9 P0 and 19 P3), but not the underlying per-class Jensen-norm JSONL, so residual magnitude and per-class activation scale cannot be independently graded from the immutable bundle. The implementation's changed outcomes are consistent with a non-inert intervention, but this diagnostic limitation must not be converted into a stronger causal claim.

The new failure-model hypothesis is distinct: the existing cycle terms are intended to constrain inverse composition, yet their detached inner maps prevent each cycle from training one of its two adapters. Repeated A-map transport can therefore remain inverse-inconsistent even when both outer-map cycle losses are small. This is a gradient-path hypothesis about A/D composition, not another covariance, mean, momentum or APG-mask hypothesis.

## Mathematical formulation

Let `D` be the new-to-old distiller, `A` the old-to-new adapter, and `W_n/W_o` the existing routed cycle weights. The parent computes

`L_n = || W_n^(1/2) [ A( stop(D(z_new)) ) - stop(z_new) ] ||^2`

`L_o = || W_o^(1/2) [ D( stop(A(z_old)) ) - stop(z_old) ] ||^2`.

Consequently `grad_D L_n = 0` and `grad_A L_o = 0`: each composition is stationary only with respect to its outer map. C027 instead computes

`L_n' = || W_n^(1/2) [ A(D(stop(z_new))) - stop(z_new) ] ||^2`

`L_o' = || W_o^(1/2) [ D(A(z_old)) - stop(z_old) ] ||^2`.

The forward tensors are identical to the parent. Now `L_n'` differentiates through both A and D, and `L_o'` differentiates through both D and A. In Jacobian form the newly restored terms are

`grad_D L_n' = 2 J_D(stop(z_new))^T J_A(D(stop(z_new)))^T W_n r_n`

`grad_A L_o' = 2 J_A(z_old)^T J_D(A(z_old))^T W_o r_o`.

At a shared stationary point, both inner and outer adapter gradients can vanish; the parent's one-sided objective need not satisfy these inner-gradient conditions. The new-task input and both targets remain detached, so `grad_{z_new} L_n' = 0` from the cycle. Existing direct KD gradients into the backbone are unchanged; C027 adds no second stability channel to feature learning and therefore does not simply trade plasticity for stronger old-feature anchoring.

## Implementation grounding

- `src/approach/bicyc.py`: `_cycle_inner_maps` is the shared real helper. Default-off returns the original detached precomputed inner maps bit-for-bit. On H6-AR it evaluates `D(z_new.detach())` and `A(z_old)`, registers backward hooks on those exact inner tensors, and fails closed if either adapter map is non-differentiable.
- `src/approach/bicyc_lebt.py`: `_distill_routed` calls the same helper for the existing weighted residuals `r_new/r_old`; direct `L_new2old`, `L_old2new`, pair loss, routing matrices and all loss coefficients are untouched.
- `src/approach/lebt_controller.py`: task diagnostics expose actual forward/backward/nonzero-gradient counters and inner-gradient norm sums under `two_sided_adapter_cycle`.
- `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`: default-off `use_two_sided_adapter_cycle`, enabled only on registered `H6-AR`.
- `tests/test_h6_c027_two_sided_cycle.py`: default-off graph parity, forward-value equality, both restored inner gradients, absence of a new backbone cycle gradient, config scope, real caller dispatch, fail-closed behavior and genuine backward counters.

No new trainable parameters or persistent replay state are introduced. The only additional forward evaluations are the two inner adapter calls needed to construct the changed graph on the enabled path; the disabled path reuses the parent's precomputed outputs.

## Predicted effects and falsification

1. On every enabled post-task-0 batch, forward counters increase; after backward, corresponding backward and nonzero-gradient counters increase with finite positive norm sums. Missing counters invalidate the mechanism test.
2. Relative to C015, jointly trained inverse maps should reduce routed `cycle_residual_new_per_mode` and `cycle_residual_old_per_mode`, rather than merely changing a config flag. If residuals are unchanged or increase, the proposed inverse-consistency mechanism is not supported even if noise happens to improve one metric.
3. The official 10ep prediction is recovery to at least C015's P0 8/10 and P3 16/20 coverage with all six signed deltas strictly positive, without C026's newest-task collapse. Any failed strict gate condition falsifies the claimed performance benefit.
4. **Long-horizon observable:** on promoted 30ep/200ep runs, the late-to-early growth of per-mode cycle residuals should be smaller than the matched C015 trajectory, and the task-age terminal-accuracy tail should not reproduce C015's three-task coverage loss in both protocols. The final scientific criterion remains the Controller's strict 30ep and two-seed 200ep gates, not CPU tests or aggregate means alone.

## Verification and interpretation boundary

The worker packages the exact modified/new files with SHA256, overlays them on the worktree base commit in a fresh server-side temporary copy, and runs targeted CPU tests with the training interpreter. No official training or GPU experiment is launched by the worker. The Controller alone schedules 10ep P0/P3 seed0, then strict 30ep and 200ep stages on promotion.

A negative result rejects this specific two-sided adapter-cycle gradient connectivity. It does not prove that all cycle objectives or all A/D composition mechanisms are useless; conversely, passing tests establishes only correct gradient wiring, never algorithmic acceptance.
