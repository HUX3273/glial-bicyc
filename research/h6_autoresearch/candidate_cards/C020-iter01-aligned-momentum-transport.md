<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"C005's unconditional A-map momentum carry is harmful when the previous terminal SGD velocity conflicts with the new boundary objective. Initializing the fresh optimizer with gamma*v, gamma=clip(cos(g_current_pair,v),0,1), preserves only locally descent-aligned continuity and exactly rejects conflicting velocity on the first update.","activation_counts":["pgq","pgq_eval","lebt","apg"],"effect_counters":{"apg":1},"falsifier":"Every adaptation must emit h6_c020_aligned_momentum with executed=1 and finite gate/update fields; later boundaries must have compatible nonzero saved momentum. A zero carry is valid only for measured conflict or degenerate norms. An always-zero gate means boundary objectives persistently conflict; an always-one gate reduces to C005 and cannot support the new gate's benefit. If the mechanism is active but any 10ep/30ep seed0 signed delta is non-positive or coverage is below P0 8/10 or P3 16/20, the claimed improvement is falsified. At 200ep, any non-positive two-seed mean delta or either seed below 80% coverage is failure."} -->

# C020 — Current-objective-aligned A-map momentum transport

- **Parent:** `7dfec3241f237c271ae61f773497d01d52c36b6f` (C015)
- **Branch:** `ar/C020-10ep`
- **Direction:** A / `a_map_continuity`
- **Implementation SHA:** pending Controller commit; this worker does not commit or launch GPU training
- **Status:** implementation prepared; official evidence pending

## Fused C019 postmortem

C019 (`77ecf575e83b`) replaced empirical nonlinear old-class covariance transport by the affine-surrogate law while preserving nonlinear mean transport. Its completed 10ep seed0 evidence decisively failed the strict screen: P0 signed deltas were `A_last=-0.250`, `A_inc=-0.676`, `F_last=-9.480` with coverage 4/10; P3 was `-1.750`, `-1.368`, `-21.470` with coverage 4/20. There is no C019 30ep, 200ep, or seed1 evidence.

The terminal task vectors show retention loss rather than uniform loss of plasticity. On P0 the first-task delta was -10.9 while the newest-task delta was +12.1; on P3 the newest-task delta was +36.2 while only four terminal tasks were non-negative. Thus C020 does not inherit or stack C019's covariance substitution and returns to the verified C015 parent.

A source audit also limits the causal conclusion. `h6_affine_support.fit_ridge_affine` fits the row-vector map `y=xW+b`, whose column-vector covariance pushforward is `W^T Sigma W`; C019 implemented `W Sigma W^T`. Its catastrophic result therefore does not cleanly falsify every affine covariance-transport law. That convention mismatch is a separate implementation defect and unresolved scientific question, not a component of C020.

C015 remains the appropriate parent: it passed 10ep seed0 with all six positive deltas and coverage 8/10, 16/20, but failed 30ep seed0 (P0 `d_F_last=-0.43`, coverage 5/10; P3 coverage 13/20). C005's unconditional momentum carry was active but likewise failed 30ep P0 coverage at 4/10. The unresolved direction-A question is therefore not whether momentum can be restored, but whether only objective-compatible momentum should cross a boundary.

## Scientific hypothesis

The terminal SGD velocity from one A-map adaptation can conflict with the next boundary's current-pair objective. C005 restored that velocity unconditionally, so a sign-conflicting inherited component could oppose the new fit from the first step and compound through the composed boundary maps. C020 tests a selective transport law: preserve the previous velocity only in proportion to its positive cosine with the new current-pair gradient, and discard it exactly when the measured alignment is non-positive.

This is a materially different mathematical object from C005: a new-boundary, current-objective descent gate rather than unconditional buffer restoration. It changes no Gaussian covariance law, QMC design, LEBT basis, APG operator, loss weight, scheduler, readout, protocol, or budget.

## Mathematical derivation

Let `v` be the previous boundary's terminal SGD momentum buffers and `g` the first current-pair MSE gradient at the new boundary, computed with `torch.autograd.grad` before the ordinary full-loss backward pass. Define

`gamma = clip(<g,v> / (||g|| ||v|| + eps), 0, 1)`,

and install `v_new = gamma*v` only when `gamma>0`. With frozen SGD momentum `mu=0.9`, the first current-pair data-gradient component becomes `g + mu*gamma*v` (up to the existing positive gradient-clipping scale). Its inherited directional term satisfies

`-mu*gamma*<g,v> <= 0`.

Hence the inherited component cannot ascend the measured current-pair objective on that first step. `gamma=0` exactly restores the fresh-momentum first update; `gamma=1` coincides with C005 only on that boundary. Later updates retain the untouched SGD recurrence, clipping, learning rate, weight decay, and MultiStepLR.

This certificate is deliberately local: it covers only the first batch's current-pair data term, not the auxiliary losses, weight decay, later batches, old-Gaussian support, or canonical metrics. Those remain empirical questions.

## Implementation and code path

- `src/approach/h6_amap_momentum_transport.py`: `BoundaryMomentumTransport` captures finite shape-compatible terminal SGD buffers, computes the joint first-gradient alignment, installs only `gamma*v`, and records gate/update/capture evidence. It never loads optimizer groups or scheduler state.
- `src/approach/bicyc_lebt.py`: wire the helper into both deployed paths, `_adapt_unrouted_quadrature` and `_adapt_routed`. The gate uses the existing first `loss_cur` graph with `retain_graph=True`; ordinary full-loss backward/clipping/step remains unchanged. Terminal buffers are captured after adaptation.
- `src/approach/bicyc_lebt_apg.py`: require one executed record per enabled adaptation and emit `h6_c020_aligned_momentum` to the official `apg_s<seed>.jsonl`. Fields include route, alignment dot/cosine/norms, gain, installed norm/buffers, real optimizer steps, pair loss, parameter update norm, terminal capture norm, and cumulative applied events.
- `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`: add an off-by-default switch and enable it only on the stable `H6-AR` arm; retain C015's QMC-GC, separability APG, support calibration, and LEBT configuration.
- `tests/test_h6_c020_aligned_momentum.py`: nine CPU tests for aligned updates, conflict rejection, zero norms, incompatible state, finite capture, scheduler/group preservation, graph safety, H6-AR-only registration, and both dispatch paths.

The generic `apg` count is only the Guard-available activation counter. Scientific mechanism evidence is the serialized event's gate and effect fields, not that generic count.

## Predicted effects and long-horizon observable

- **P0/P3 10ep:** if conflicting cross-boundary velocity is a binding defect, preserve C015's six strictly positive signed deltas and coverage at least 8/10 and 16/20. No protocol-specific setting or prediction is used by the learner.
- **30ep/200ep:** improved retention should appear on older terminal tasks rather than reproduce C019's newest-task-only gain. Boundary alignment should be finite and nonconstant; aligned boundaries should have positive installed norms and measured conflicts exact zero carry. Current-pair loss/update norms must remain finite and should not show systematic fitting suppression.
- **Composition observable:** compare boundary `alignment_cos`, `installed_norm`, `a_parameter_update_norm`, and full terminal task-delta vectors against C015/C005. The intended sign is fewer conflict-driven updates and improved old-task terminal coverage at matched budget, not merely a larger aggregate score.
- **Plasticity risk:** the gate may be too permissive after the first batch or too restrictive when boundary gradients are persistently conflicting. `A_inc` and newest-task deltas are checked alongside retention; no F-only improvement is accepted.

## Falsification and ablation

1. Missing event, `executed!=1`, non-finite fields, no real steps, or a later boundary lacking compatible captured momentum is an implementation/dispatch failure.
2. Zero carry without measured conflict/degenerate norms is invalid. Always-zero alignment supports persistent objective conflict but falsifies usefulness of continuity; always-one makes the test equivalent to C005 and cannot establish the new gate's benefit.
3. Any non-positive signed delta or coverage below P0 8/10 or P3 16/20 at 10ep/30ep seed0 falsifies the claimed improvement.
4. At 200ep, any non-positive two-seed mean signed delta or either seed below 80% terminal coverage on either protocol is failure.
5. **Ablation:** clear `_h6_c020_momentum_state` before each adaptation while keeping the same code and measurements; this removes only transported momentum. Setting `gamma=1` recovers the C005-like unconditional control for a separate registered comparison, not an additional experiment in this candidate.

## Verification plan

Worker-side checks are `py_compile`, the nine CPU unit tests, mechanism-block JSON parsing, `git diff --check`, and an exact changed-files/protected-path audit. The Controller alone runs the prescribed 10ep P0/P3 seed0 screen, then 30ep seed0 and 200ep seeds 0/1 only on promotion. Accuracy is interpreted only after serialized dispatch/effect records and C015 parent diagnostics are confirmed. No local test is presented as algorithmic validation or long-horizon/cross-seed evidence.

## Evidence and verdict

- **Official matrices/metrics:** pending Controller Verify.
- **Verdict:** pending.
- **Rollback boundary:** remove the H6-AR-only switch and the two helper integrations; all parent algorithm paths otherwise remain unchanged.
