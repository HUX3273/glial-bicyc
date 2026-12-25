# C044 — Polyak-Ruppert Iterate Averaging of the Boundary Transport Adapter (EMA-AG)

## Scientific Hypothesis

At every H6 boundary, the old-to-new transport adapter `A_g` is fitted by a short
constant-learning-rate SGD run starting from the backbone-trained warm start (at 10ep:
`nepochs//2 = 5` epochs, about 95 steps on P0 and 45 on P3 with batch 256). The final
iterate is applied to every stored old-class QMC cloud through a nonlinear MLP, and those
maps compose across boundaries (up to 9 hops on P0, 19 on P3). Mini-batch gradient noise
gives the last iterate stationary excess variance proportional to the step size; under
repeated composition these per-boundary map errors accumulate and drift old-class means
and covariances. C015 sits exactly at the 10ep coverage threshold and its 30ep within-class
trace grew 2.2x (P0) / 6.1x (P3) while between-class scatter stayed nearly flat. C042
showed that changing the adapter objective trades P0 A_last for F_last and loses coverage
(7/10, 15/20); C041's feature repulsion also lost coverage. I hypothesise that averaging
the adapter iterates within the boundary fit (Polyak-Ruppert tail exponential moving
average, `beta = 0.95`) lowers transport-map estimator variance for the same objective and
reduces cumulative old-class drift, improving terminal coverage under both protocols
without perturbing backbone features or newborn class prototypes.

## Mechanism and Mathematics

Let the parent boundary objective be
`L_t(theta) = E||A_theta(z^-) - z^+||^2 + alpha L_ac + lambda_s L_support`, exactly
unchanged. SGD produces `theta_k = theta_{k-1} - eta g_k(theta_{k-1})`, `k=1..K`.
C044 maintains a shadow state initialized at the warm start,

`theta_bar_0 = theta_0`, `theta_bar_k = beta theta_bar_{k-1} + (1 - beta) theta_k`,
`beta = 0.95` (`1/(1-beta)=20` effective steps),

updating after every `optimizer.step()`, and after the final step installs
`theta_bar_K` into the boundary-local adapter before QMC transport. Near a local optimum
the last iterate obeys `theta_k - theta* = (1-eta H)(theta_{k-1}-theta*) + eta xi_k`;
averaging the last `W=(1+beta)/(1-beta)=39` approximately stationary iterates reduces
single-iterate variance by roughly `(1-beta)/(1+beta) ~ 0.026` at the cost of a small
bias `O((1-beta)||theta_k-theta_{k-1}||)`. Because the average is computed only inside the
current boundary fit over one objective and one task's pairs, it introduces no cross-task
optimizer carry, task index, protocol flag, extra data or label dependence. Backbone
parameters, pair loss, `loss_ac`, affine support anchor, clipping, LR schedule, data order,
QMC clouds and moment formulas are bit-identical to the parent; only old-class transport is
affected.

## Difference from Closed Historical Mechanisms

- Not C042 pure-transport adapter: the objective is unchanged; C044 averages iterates
  rather than deleting `loss_ac`.
- Not C020/C023/C025/C027/C037 boundary momentum/curvature carry: no optimizer state is
  carried across tasks; each boundary starts a fresh parent optimizer from the warm start
  and only averages its own iterates before applying the map.
- Not C019/C021/C026/C032/C033/C038/C039 covariance/moment closures: no stored moment,
  cloud, `C_slow` or covariance formula is edited; effect is mediated by the fitted
  `A_g(theta_bar)`.
- Not C016/C036 scalar/readout gauges; no evaluator or protected file changes.
- Not C041 angular feature repulsion: backbone feature training and newborn prototypes are
  untouched.

## Boundary Telemetry

Every active boundary emits `c044_ema_transport_adapter` into `apg_s<seed>.jsonl` via
`_apg_emit` with `phase` (`unrouted`/`routed`), `ema_decay`, `ema_steps`, `active`,
`param_rel_distance` (measured before installing the average), `max_tensor_rel_distance`,
`c044_boundaries_active` and `c044_total_ema_steps`. Zero-step or installation failure
emits `active=0` and leaves adapter state unchanged.

## Changed Files

- `src/approach/h6_invariant_ops.py` (config fields + EMA state helpers)
- `src/approach/bicyc_lebt.py` (boundary EMA helpers, integration in both adaptation paths)
- `src/approach/glia61/config.py` (`H6-AR` enablement, decay 0.95)
- `tests/test_h6_c044_ema_adapter.py` (9 verification-contract tests)
- `research/h6_autoresearch/variants/C044/` (four research files)
- `research/h6_autoresearch/candidate_cards/C044-impl.md`

## Readout and Gate Predictions (Controller-scheduled)

- 10ep seed0 `v3_strict`: all six signed canonical deltas > 0; coverage P0 >= 8/10 and
  P3 >= 16/20; retention-limited old tasks (P0 t5, P3 t8/t13) should benefit from reduced
  composed-map variance, while newest-task peaks remain exactly at C015 values.
- 30ep seed0 and 200ep seeds `[0,1]` only if promoted: lower hop-dependent drift with
  positive deltas and per-seed coverage >=80%.
- Falsified if active EMA telemetry shows non-zero iterate distances yet 10ep coverage
  remains below thresholds or any signed delta is non-positive, or if bias from averaging
  worsens held-out transport error. Formal experiments are Controller-owned; no GPU
  training was run by Worker.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Short constant-LR boundary adapter fits leave the final SGD iterate with gradient noise that compounds across H6 boundary compositions; within-boundary Polyak-Ruppert exponential averaging of adapter parameters yields a lower-variance map for the same objective and reduces cumulative old-class transport drift, improving terminal coverage on P0/P3 without changing backbone features or newborn prototypes.", "falsifier": "EMA active with ema_steps > 0 and non-zero param_rel_distance on every boundary, but 10ep coverage remains below P0 8/10 or P3 16/20 or any signed canonical delta is non-positive, or old-class drift is unchanged relative to C015.", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

## Engineering Verification Summary

- Local AST parse OK for all modified Python files; `scientific_fields.json` validated.
- Local CPU dry-run (torch 2.15 with only a `torchmetrics` import stub): 9/9 new tests OK.
- Server CPU verification (fresh candidate-specific remote directory, independent base
  archive + payload SHA256 manifest, `jittor_env`, `CUDA_VISIBLE_DEVICES=''`) is logged in
  `_evidence_evolve_C043_01_bbe3977b/server_test_C044_*.json`; no formal training/GPU use
  or protected-file edits occurred.
