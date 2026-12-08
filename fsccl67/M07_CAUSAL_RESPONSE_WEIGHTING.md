# FSCCL-67 — M07 stabilized causal-response estimation

Status: implementation candidate; CPU CI must pass before Executor validation. This document does not prescribe an experiment matrix or launch schedule.

## Why this revision is necessary

FSCCL-66 corrected the missing `propensity` field, but the M07 response learner still fitted an adaptive assignment stream as if its samples had a fixed assignment distribution. M07 adapts both:
- the selected layer contrast, using uncertainty-weighted probabilities (q_d(x,h));
- the selected sign, using a context- and model-dependent probability (p_s(x,d,h)).

The observed joint assignment propensity is therefore:

`e(d,s | x,h) = q_d(x,h) p_s(x,d,h)`

where (h) is the pre-action history available to the policy. The canonical transition field `propensity` records this joint probability, not merely the positive-sign probability.

## Estimation correction

The response models target a fixed reference assignment that selects one of three contrasts uniformly and either sign with probability 0.5:

`pi_0(d,s)=1/6`

Each delayed outcome update uses the stabilized inverse-joint-propensity weight:

`w_t = pi_0(d_t,s_t) / e(d_t,s_t | x_t,h_t)`

The weighted RLS update is:

`Pphi = P phi`

`K = w Pphi / (lambda + w phi^T Pphi)`

`theta <- theta + K (y - phi^T theta)`

`P <- (P - K phi^T P) / lambda`

The weight corrects the adaptive sampling distribution toward the fixed reference assignment. The propensity is bounded by the existing randomization floor; no propensity clipping or audit relaxation is introduced.

This supports a local training-proxy response estimate under the uniform reference assignment. It does **not** turn the targets into held-out old-task accuracy, prove final A_last/Forget causality, or establish continual-learning benefit.

## Applied-action binding and audit

The controller writes `realised_dose` by projecting the canonical seven-dimensional action in the transition onto the selected contrast. The M07 policy independently recovers the same dose from `Transition61.action` before it queues the delayed credit.

The offline audit now verifies:
- contrast dimension is one of the three supported zero-sum directions;
- positive-sign probability, realised-sign probability, dimension probability, and joint propensity factorise consistently;
- canonical `propensity` equals the joint probability;
- stabilized IPW weight matches the uniform reference assignment;
- scalar H6_eff controls remain exactly neutral;
- the recorded realised dose equals the signed requested dose and is recoverable from the canonical action;
- no unassigned layer contrast is present.

The contrast basis is defined once in `src/approach/glia61/m07_contract.py` and shared by the policy, controller, and offline audit. The new file is included in the runtime source manifest.

## Scope and limits

This is a mathematical/implementation correction inside the existing FSCCL M07 line. It does not change H6_eff, the benchmark, official metrics, selector thresholds, or FSCCL research constitution. Prior run artifacts remain immutable and cannot be retroactively upgraded by this code.

Executor owns all experiment design, resource scheduling, and execution. This handoff contains no mandated run matrix.
