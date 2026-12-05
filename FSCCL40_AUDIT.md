# FSCCL-40 Pre-Run Audit (2026-12-06)

Worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl40`
Branch: `fsccl40`
Base commit: `c6a2960` (FSCCL-20 final)
Implementation commit: `ebaf2e1`

## 1. State observation path

- `StateObserver` is built once per training batch in `Glia40Controller.observe()`.
- The action for batch `t` is computed from the complete state vector produced by batch `t-1`; `act()` no longer rebuilds a partial state with `feature_mean=None`.
- The 32-d state includes update norm, feature norm/drift, prototype cosine/distance, gradient conflict, per-layer conflict, sentinel margin/relation, and previous action coordinates.
- `DoseBalancer` now preserves the four `layer_scales` instead of dropping them while balancing the three scalar channels.
- Exact realised update norm is computed from the parameter delta between consecutive `observe()` calls. The APG profile metric is only populated on profile batches and is not used as a dense state input.

## 2. Cross-task memory

- `on_task_boundary()` resets only the fast trace/previous-feature anchor.
- Slow EMA state and slow functional memory survive the boundary; the boundary event logs `slow_state_norm`.
- Task index is logged only for diagnostics and is not part of the policy input.

## 3. Outcome / reward separation

`StateObserver.outcome()` records separate components:

1. acquisition progress;
2. retention proxy from the old-prototype margin;
3. update efficiency;
4. action regularisation;
5. total scalar (diagnostic only).

Policies that need multi-objective or distributional signals use the component vector, not only the scalar. The scalar is still logged but is not presented as a measurement of historical functional damage.

## 4. H6 runtime hooks

- `LayerwiseGradientProbe` registers real forward hooks on `layer1..layer4` and activation-gradient hooks only when the activation requires grad. Prototype construction under `torch.no_grad()` is skipped instead of crashing.
- `prepare_gradients()` obtains real CE and KD gradients with two retained `torch.autograd.grad` calls; `apply_layer_scales()` scales parameter gradients before `optimizer.step()`.
- R35/R40 sample-level distillation weights are mean-one normalised in `sample_distill_weights()`; the weighted MSE path is used only for `weighted_distill=True`.
- H6 without `GLIA_FSCCL40_ARM` keeps the original path.

## 5. R27 and implementation corrections

- R27 now uses adjacent `+,-` pairs for the same control dimension and updates the local effect from the pair difference, not a single signed outcome.
- Removed the stale `last_x` assignment in R26.
- R33 layer scales are retained and applied; they are mean-one normalised and cannot become an extra global LR budget.

## 6. Smoke runs (not results)

All on GPU0, 1 epoch/task, 2 tasks, real CIFAR-100 train-val:

| arm | result | observed diagnostics |
|---|---|---|
| R33 | exit 0 | layer conflict nonzero at task1; `layer_scales` non-null; `update_norm` nonzero |
| R35 | exit 0 | weighted-distill path executed |
| R40 | exit 0 | integrated path executed |

Example R33 task1 step: `layer_conflict_mean=0.0522`, `layer_scales=[1.014, 1.033, 0.965, 0.987]`, `update_norm=6.5e-5`.

## 7. Remaining caveats before 200ep

- `R00Shuffled` uses a seeded approximate action bank with `eps=0.12`; it is distribution-matched only approximately, not calibrated from each dynamic arm's realised action distribution.
- R38 transport is refreshed at adaptation/task boundaries, not every batch.
- R40 ablations are implemented but have not yet been run.
- The 10ep stage is a screening stage; no mechanism is claimed to pass the final 200ep criterion yet.
