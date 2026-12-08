# FSCCL-68 — Executor handoff

**Branch:** `fsccl68-m07-credit-calibration`  
**PR:** https://github.com/HUX3273/glial-bicyc/pull/13  
**Exact tested code head:** `781bcedefeaf31d79b3284851166660c71165dc6`  
**Base:** `fsccl67-m07-ipw-causal-audit`  
**Validation status:** push CPU workflow #252 passed on the exact tested code head (70 tests + 14 subtests); no GPU experiment was run by Brain.

## Purpose

This revision makes M07's one-step delayed credit and response-model prediction quality observable in real runs. It does not alter the M07 policy or its action distribution.

## Before any validation

1. Inspect PR #13 and check out the exact code head above (or a later explicitly reviewed SHA). The PR head may be newer only by documentation commits.
2. Confirm the source tree is clean and the runtime manifest includes the changed M07 policy/controller sources.
3. Confirm the CPU contract workflow passed for the exact code.
4. Do not reuse or retrofit FSCCL-67 run artifacts. They predate the runtime diagnostics and remain immutable.

## Executor-owned decisions

Executor independently decides whether and how to validate this instrumentation, including run count, training budget, GPU selection, resource schedule, and parallelization. This handoff does not prescribe a matrix or launch command.

## Required evidence from any selected validation

For every M07 run, preserve and report:

- `m07_diagnostics.json` and its SHA-256 from `run_record.json`;
- `credit_accounting.queued_actions`, `credited_actions`, `right_censored_actions`, and `actions_not_yet_observed`;
- agreement among act, observe, transition, queued, credited and right-censored counts;
- prequential unweighted and IPW-weighted bias / MAE / RMSE for acquisition and old-prototype-retention proxies, globally and by contrast;
- runtime commit, config hash, policy identity, source manifest and official `acc_tag` metrics;
- paired SHUF evidence under the unchanged selector.

A normal completed run should satisfy `queued_actions = credited_actions + right_censored_actions` and `actions_not_yet_observed = 0`. With a one-step queue, a final unpaired action is expected to be right-censored; the exact count must come from the artifact, not be assumed.

## Interpretation boundary

Prequential scores are one-step-ahead predictions of current training-batch proxies. They are not held-out calibration, old-task test accuracy, or causal estimates of final continual-learning metrics. Passing this instrumentation gate does not itself authorize 30ep/200ep or establish a mechanism gain. The official BiCyc floor and paired SHUF mechanism comparison remain distinct evaluation questions.
