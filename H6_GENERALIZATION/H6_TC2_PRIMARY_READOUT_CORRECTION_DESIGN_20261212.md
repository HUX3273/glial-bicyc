# H6-TC2 Primary Readout Correction — Design Rationale

## Research question

Does the class-conditional feature-mapping residual measured by H6-TC2 predict subsequent degradation of the *actual H6 primary classifier*, rather than a secondary official classifier?

This is a measurement-validity correction, not a new learning mechanism.

## Direct source audit

The relevant execution path is:

1. LEBT-inactive tasks: src/approach/bicyc_lebt.py::Appr.eval() delegates to the official parent eval. The H6 primary readout is therefore the official BiCyc Mahalanobis classifier on those tasks.
2. LEBT-active tasks: Appr.eval() returns _evaluate_raw_gate(). The primary logits are:
   s_c(z) = - g_c * (z - mu_c)^T Sigma_c^{-1} (z - mu_c),
   where g_c is the classwise Ca protection gate. If GLIA_EVAL_HYBRID_EARLY_TASKS is enabled, the configured early-class scores are blended with the normalized-feature Mahalanobis score.
3. After the primary output is computed, the active eval branch calls super().eval() as a secondary official-readout record.
4. The previous h6_diag.run_readout_audit() calls bayes_predictions(), which implements the parent official distance path and does not include g_c or the optional hybrid branch.

Therefore, Gate B's official acc_tag matrix is a valid exact trajectory check, but its per-class CPU readout artifact is not the H6 primary readout on LEBT-active tasks. The reported mapped-residual Spearman coefficients cannot adjudicate the H-TC2 claim about H6's primary accuracy trajectory.

## Design

The instrumentation-only correction taps the predictions already created by _evaluate_raw_gate():

- accumulate per-class counts and correct predictions from tag_preds and target;
- persist them under primary_readout/task_XX_per_class.json;
- record the Ca beta and optional hybrid settings;
- perform no additional forward, score computation, loss, optimizer operation, RNG use, or parameter/buffer mutation.

The existing official per-class audit remains untouched and serves as the primary trajectory only on LEBT-inactive tasks. On LEBT-active tasks it is explicitly secondary.

This design is preferred over another CPU shadow forward because it measures the exact predictions returned by H6's real primary eval path, including any future small implementation details in the scoring branch, and introduces no additional model forward.

## Validation design

The only valid test is three exact 30ep/task replays of the Gate B P1/P2/P3 identities, using the same profiles, seed, class orders, loader, optimizer and metrics. The full acc_tag matrix must match each original Gate B matrix exactly. A mismatch is an immediate stop and invalidates the primary-readout association analysis.

The per-class primary artifact must aggregate exactly to the task's returned acc_tag. This is a second, direct reconciliation that proves the metric tap measures the same classifier output as the official runner.

## Scientific boundary

- This correction does not support or reject H-TC2 by itself.
- The prior support residual gaps remain valid descriptive feature measurements.
- The prior per-class correlations are secondary-readout correlations and must not be described as primary H6 evidence.
- After corrected replay, negative association between residual and next-boundary accuracy delta is the predicted direction, because a more negative delta means larger forgetting.
- Even a consistent association across these three single-seed protocols is not causal proof.
- No H6 algorithm, objective, architecture, profile, or hyperparameter is changed by this work.

## Decision

Do not design a new regularizer/controller from the current Gate B association table. First obtain a readout-aligned measure. If corrected primary readout results show the same weak/no relationship, H-TC2 remains unsupported as a primary explanation. Only then should Brain return to the other H6 bottlenecks and choose a method-level hypothesis from evidence.
