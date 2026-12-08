# FSCCL-68 — M07 delayed-credit and prequential diagnostics

Status: implementation candidate; CPU CI must pass before Executor validation. No GPU run is authorized or launched by Brain.

## Scope

This revision instruments the existing M07-IPW learner. It does not change the M07 action policy, contrast basis, dose, assignment probabilities, IPW formula, RLS forgetting factor, H6_eff, official benchmark, selector thresholds, or FSCCL research mainline.

## Delayed-credit accounting

The learner now persists four runtime quantities:

- `queued_actions`: applied M07 actions whose realised dose was recovered from the canonical Transition61 action and entered the one-step credit queue;
- `credited_actions`: queued actions for which the next batch's outcome proxy was consumed by the response learner;
- `right_censored_actions`: the final queued action with no subsequent observation;
- `actions_not_yet_observed`: actions still pending because the corresponding Transition61 observation was never received.

For a normally completed run, the required accounting identity is:

`queued_actions = credited_actions + right_censored_actions`

and `actions_not_yet_observed = 0`. The controller additionally requires queued actions to equal its act count before accepting a completed M07 close. This makes the expected 2229 credited + 1 right-censored pattern an observed runtime result, not an inference from row counts or absence of task-boundary exceptions.

The queue remains persistent across task boundaries; no task-boundary reset is added.

## Prequential response diagnostics

Before each weighted RLS update, M07 records the prediction made by the current model for the just-arrived proxy target. It accumulates, globally and separately for each of the three contrasts:

- sample count, target mean, prediction mean and signed prediction bias;
- unweighted MAE and RMSE;
- IPW-weighted bias, MAE and RMSE, using the same stabilized weight as the RLS update.

These are one-step-ahead, pre-update diagnostics. They are not held-out calibration, not estimates of old-task test accuracy, and not causal estimates of final A_last, A_inc, or Forget. The two channels remain explicitly named:
- `acquisition_training_proxy`;
- `old_prototype_retention_training_proxy`.

No `functional_prediction_valid` boolean is treated as a calibration result.

## Persistence and audit

At controller close, `m07_diagnostics.json` is written atomically in the run directory and binds:
- schema version;
- arm, policy class, runtime commit and config hash;
- controller act/observe/transition counts;
- delayed-credit accounting;
- response-model sample counts, parameter norms and prequential diagnostics.

The runner records its path and SHA-256 in both `summary.json` and `run_record.json`. The M07 aggregator verifies the file hash, identity binding, count agreement, credit-accounting identity, and complete finite calibration metrics before accepting the run as auditable.

Prior FSCCL-65/67 artifacts remain immutable and are not retroactively upgraded. A historical M07 run without this file must not be represented as having runtime credit/calibration evidence.

## Executor handoff

Executor owns validation design, run count, training budget, GPU/resource schedule, parallelization, and execution. Brain does not prescribe an experiment matrix.

Before any GPU validation, inspect the exact checked-out SHA and CI result. For any Executor-selected validation, report the persisted diagnostics and hash, including the actual credited/right-censored counts and per-channel/per-contrast prequential metrics, alongside the unchanged official metrics and paired SHUF evidence.

A successful diagnostics audit proves instrumentation and proxy-model observability only. It does not prove that the proxy learner improves continual-learning performance.
