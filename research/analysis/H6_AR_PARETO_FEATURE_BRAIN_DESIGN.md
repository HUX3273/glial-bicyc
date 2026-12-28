# C098 — Norm-Preserving Pareto Feature Merge: Brain Design

## Decision summary

C095 is closed. Its exact paired control C096 reproduces C094; the measured MRAA feature-gradient norm does not decay monotonically with old-class count. The remaining P3 failure is mixed, and the late-task interpretation matters:
- t8/t13 have positive immediate acquisition but lose relative ground during later tasks.
- t10/t14/t19 finish their own task below baseline. Their absolute accuracy can still increase during subsequent tasks, but that growth does not erase the initial gap: t10/t14 recover some relative ground; t19's relative gap remains unchanged (R=0), even though absolute accuracy may rise for both candidate and baseline.

Therefore t10/t14/t19 are primarily **under-acquisition at the task's own training boundary with incomplete downstream compensation**, not simply forgetting. The design must improve current-task learning without destroying the later-task retention behavior.

The next candidate is **C098 Norm-Preserving Pareto Feature Merge**, isolated on the clean H6-AR foundation. It does not add another loss or adjust a scalar weight. It modifies only the way the already-existing CE and KD feature gradients are combined when their directions conflict.

## 1. Correct reading of C095/C096

All values below are seed0 10ep vs B0-H6WEIGHT, diagnostic only, not Official-B0.

C096 (identical to C094):
- P0: d_A_inc +0.7561, d_A_last +1.86, d_F_last +1.75, coverage 8/10.
- P3: d_A_inc +0.9407, d_A_last +1.58, d_F_last +0.59, coverage 15/20.
- Gate failure is solely the P3 coverage shortfall (one task).

C095:
- P0: +0.7421 / +1.78 / +1.73, coverage 8/10.
- P3: +0.9505 / +1.69 / +0.70, coverage 15/20.
- The 1/sqrt(C) gradient-dilution premise is not supported: C096 unscaled analytical feature-gradient norms vary with task residuals (P3 t5 .000190, t11 .000460, t14 .000127, t17 .000428, t19 .000240). Cardinality scaling increases the force but does not create the missing coverage.

C095 versus C096 terminal effects are not uniformly positive:
- t10 +1.00pp, t14 +1.00pp, t8 +0.20pp;
- t5 -0.80pp, t19 -0.20pp;
- t13 unchanged.
Thus the multiplier moved the trajectory but did not solve the mechanism.

## 2. Failure decomposition is a two-objective problem

Using the report's definitions:
`I = candidate diagonal - baseline diagonal`
`D = candidate final - baseline final`
`R = (candidate post-diagonal change) - (baseline post-diagonal change)`
and `D = I + R`.

C096 P3:
| task | I | R | D | interpretation |
|---:|---:|---:|---:|---|
| 8 | +3.0 | -4.4 | -1.4 | acquire, then lose relative ground |
| 10 | -2.0 | +1.8 | -0.2 | acquire deficit, partial later compensation |
| 13 | +2.6 | -4.8 | -2.2 | acquire, then lose relative ground |
| 14 | -4.2 | +1.8 | -2.4 | acquisition deficit, partial later compensation |
| 19 | -3.6 | 0.0 | -3.6 | acquisition deficit, no later relative change |

A one-sided scalar increase cannot address both. The natural common variable is the shared representation gradient, where current-task CE and old-teacher KD meet. For t10/t14/t19, the immediate priority is to avoid KD cancelling useful CE descent; for t8/t13, the same directional arbitration must not discard KD's non-conflicting retention component.

## 3. Why the existing training path makes this a clean intervention

The actual APG/H6-AR path already creates separate feature views:
- `features_cls` receives the CE / anti-collapse path and APG preconditioning;
- `features_kd` receives the LEBT bidirectional KD path (identity feature-gradient path in transport-aware H6-AR).

The total loss is CE + KD + auxiliary AC. Autograd sums the CE and KD gradients at the same shared feature tensor. No directional arbitration is currently performed.

C096 APG telemetry also showed large private distiller/adapter gradients on late P3 tasks. Example first-batch profiles:
- t8 private norm sqrt(205.58^2 + 69.65^2), shared block norms 23.92 and 8.65;
- t13 private 311.68 / 108.69 versus shared 40.07 / 12.73;
- t14 private 286.90 / 113.18 versus shared 25.93 / 8.29;
- t19 private 347.00 / 192.66 versus shared 51.45 / 12.72.

DABC attempted to solve this by reallocating the global clip budget equally to shared/private blocks, but it reduced the private block's postclip norm and damaged acquisition. C098 therefore leaves every private parameter gradient and the global clip untouched. It intervenes only on the CE/KD direction at the shared feature tensor.

## 4. Mathematical rule

Let `g_c` and `g_k` be the actual gradients of CE and KD with respect to the shared feature tensor, including each branch's existing APG routing.

If `<g_c,g_k> >= 0`, the original sum is already non-conflicting; C098 returns it exactly.

If `<g_c,g_k> < 0`, solve the two-objective minimum-norm convex combination:
`g_p = a*g_c + (1-a)*g_k`,
`a = (||g_k||^2 - <g_c,g_k>) / ||g_c-g_k||^2`.

At an interior optimum, projection onto the segment gives:
`<g_p,g_c-g_k> = 0`.
Because `g_p` is their convex combination, it follows:
`<g_p,g_c> = <g_p,g_k> = ||g_p||^2 > 0`.
Thus the merged direction is a common first-order descent direction for both objectives.

C098 rescales `g_p` to the original sum norm `||g_c+g_k||`. The intervention therefore preserves the combined feature-gradient norm and only changes its direction. Degenerate/near-antiparallel cases fail closed to the original sum.

The hook uses:
`g_in - g_c - g_k + g_merged`.
Any other feature gradient, including auxiliary AC, is carried through unchanged. Distiller, adapter, and classifier parameter gradients are not edited.

## 5. Why this may address both failure families

- When CE and KD conflict, the raw sum may suppress the current-task direction or point against the old-teacher direction. The Pareto direction avoids a negative first-order dot product with either objective.
- On under-acquisition tasks (t10/t14/t19), this can prevent the old-teacher objective from cancelling useful current-task CE descent.
- On relative-retention tasks (t8/t13), it can prevent CE from cancelling useful KD descent.
- When the objectives agree, it does nothing; it does not globally amplify KD or CE.
- Unlike DABC, it does not change private module update norms or the global clipping budget.
- Unlike MRAA-CC, it does not assume loss/gradient decay with class count.

This is a hypothesis, not a guaranteed improvement. A conflict may be absent, or the common descent direction may not translate to improved terminal accuracy. That is why C098 logs the actual per-batch cosine, merge coefficient, pre/post norms and both post-merge dot products.

## 6. Falsification criteria

C098 is not justified merely by nonzero activation. It must show:
1. meaningful negative CE/KD cosine incidence on the weak-task trajectories;
2. active merges have finite values, norm ratio approximately 1, and nonnegative post-merge dots against both objectives;
3. private parameter gradients remain unchanged in a synthetic integration test;
4. P0/P3 strict 10ep gates and 80% terminal coverage both pass;
5. the taskwise failures t8/t10/t13/t14/t19 improve in a pattern consistent with the measured conflict, not just aggregate fluctuation;
6. for t10/t14/t19, compare within-task epoch_end.train_acc trajectories and diagonal evaluation accuracy: the candidate must reduce the own-task under-acquisition gap, not merely gain more accuracy later;
7. for t8/t13, ensure the Pareto merge does not worsen the post-boundary relative-loss component.

If conflict incidence is low, or the active merge does not improve weak-task outcomes, close C098. Do not introduce a tuned coefficient to force more activations.

## 7. Evidence and handoff

- C095/C096 full report: https://github.com/HUX3273/glial-bicyc/blob/evidence/MRAA-CC-C095-C096-10ep/research/h6_autoresearch/MRAA_CC_C095_C096_BRAIN_REPORT.md
- C096 taskwise report: https://github.com/HUX3273/glial-bicyc/blob/evidence/MRAA-CC-C095-C096-10ep/research/h6_autoresearch/candidates/C096/10ep_full/matrices/taskwise_report.md
- C096 P3 LEBT geometry: https://github.com/HUX3273/glial-bicyc/blob/evidence/MRAA-CC-C095-C096-10ep/research/h6_autoresearch/candidates/C096/10ep_full/telemetry/P3/seed0/diag/lebt_s0.jsonl
- C096 P3 APG gradients: https://github.com/HUX3273/glial-bicyc/blob/evidence/MRAA-CC-C095-C096-10ep/research/h6_autoresearch/candidates/C096/10ep_full/telemetry/P3/seed0/diag/apg_s0.jsonl
- Executor taskbook: `research/analysis/H6_AR_PARETO_FEATURE_EXECUTOR_TASKBOOK.md`
