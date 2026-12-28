# Brain Research Decision — C093/C094 → C095 MRAA-CC

## Decision

- **C093 DABC: reject and close.** It was strongly active and obeyed its global norm bound, yet P0/P3 acquisition and terminal coverage collapsed. The norm-dominance premise was not sufficient to justify reallocation.
- **C094 MRAA: retain as a useful base, not a promoted candidate.** It improved all six aggregate signed deltas vs B0-H6WEIGHT, but P3 terminal coverage was 15/20 and the two main retention cells t8/t13 remained negative at terminal.
- **C095 MRAA-CC: next falsifiable candidate.** Keep the C094 memory-referenced angular anchor and add a mathematically derived square-root compensation for growth in the number of old prototypes. This directly tests whether averaging over an expanding old-class set dilutes the feature-gradient signal.

All C093/C094 numbers below are seed0 10ep comparisons against **B0-H6WEIGHT**, not Official-B0. They are diagnostic screening evidence only.

## 1. What C093 falsified

C093 DABC P0: d_A_inc -1.9737, d_A_last -2.32, d_F_last +0.38, terminal coverage 1/10.
C093 DABC P3: d_A_inc -3.1964, d_A_last -2.43, d_F_last +1.29, terminal coverage 6/20.

Mechanism activation was not the problem:
- P0 2,230 batch traces, 1,530 private-dominant balanced clips; 9/10 tasks triggered.
- P3 1,870 traces, 1,520 balanced clips; 19/20 tasks triggered.
- Maximum global post-norm stayed <=1.
- Shared post-norm was driven to approximately 0.7071 in balanced mode; shared scaling relative to the global reference reached 15.82x in P3.

The intervention changed the update budget as designed but hurt acquisition. Therefore:
1. private-block norm dominance is not evidence of harmful directional interference;
2. increasing shared-block update magnitude can damage the shared representation;
3. do not tune DABC radii or revive it without a new, independent directional-conflict result.

## 2. What C094 established — and did not

C094 MRAA:
- P0: d_A_inc +0.7561, d_A_last +1.86, d_F_last +1.75, coverage 8/10.
- P3: d_A_inc +0.9407, d_A_last +1.58, d_F_last +0.59, coverage 15/20.
- MRAA was active for 850 P0 batches and 1,200 P3 batches.

Taskwise decomposition clarifies the residual:
- P3 t8: immediate I=+3.0, relative post-diagonal R=-4.4, terminal D=-1.4.
- P3 t13: I=+2.6, R=-4.8, D=-2.2.
- P3 t14: I=-4.2, R=+1.8, D=-2.4.
- P3 t19: I=-3.6, R=0, D=-3.6.
So t8/t13 are still retention-shaped failures; t14/t19 are acquisition-shaped. One scalar anchor cannot be presumed to solve both.

The C094 mechanism anchors the current model's cosine profile to all old-class means on the **current task's input batch** against the pre-task model. It does not replay or directly measure old-task examples. A nonzero task-end loss and nonzero batch count prove execution, not that the feature-gradient norm remains sufficiently strong as the prototype set grows.

## 3. New cross-task evidence: memory growth and old geometry

C094 P3 LEBT task-boundary telemetry:

| task | old classes C | between/within SNR | within energy | P_D trace |
|---:|---:|---:|---:|---:|
| 5 | 25 | 0.66625 | 160.79 | 30.53 |
| 6 | 30 | 0.47560 | 397.99 | 25.60 |
| 7 | 35 | 0.47730 | 511.32 | 20.03 |
| 8 | 40 | 0.44813 | 586.73 | 13.44 |
| 9 | 45 | 0.41496 | 654.37 | 13.48 |
| 10 | 50 | 0.44308 | 682.40 | 12.22 |
| 13 | 65 | 0.44006 | 786.21 | 12.40 |
| 16 | 80 | 0.41512 | 932.72 | 12.51 |
| 19 | 95 | 0.42234 | 1078.25 | 11.13 |

The old within-class energy expands substantially while between/within SNR declines. This is not a simple rank-collapse story: the reported rank remains low and P_D trace contracts, while the old memory's within energy grows. C095 does not claim to fix this entire geometry process; it tests one concrete weakness in the MRAA force that could leave that process under-constrained.

## 4. C095 derivation

Let C be the number of stored old-class means and let
`delta[i,c] = cos(z_new[i], mu_c) - cos(z_old[i], mu_c)`.

C094 uses:
`L = (1/(B*C)) * sum_{i,c} delta[i,c]^2`.

The feature gradient contains an average over C prototype contributions. Under a weak-correlation approximation, the norm of the sum of C contributions grows like sqrt(C), while the averaging denominator grows like C. Thus the aggregate feature-gradient norm can decay approximately as 1/sqrt(C), even while the scalar mean-squared residual stays nonzero.

C095 captures C0 from the first active MRAA batch in each run and uses:
`L_CC = sqrt(C/C0) * L`.

This has no fitted coefficient:
- at C=C0, scale is exactly 1 (same first active task as C094);
- at P3's observed 25→95 old-class growth, scale reaches sqrt(95/25) ≈ 1.949;
- at P0, C0 is captured from its own first active state; no protocol literal is used;
- the multiplier is a function of current state cardinality only, not task index, epoch, or future data.

This compensation is exact only under the stated weak-correlation scaling approximation. Strongly correlated prototype-gradient contributions may make it too aggressive. C095 must therefore pass acquisition and terminal coverage gates; the derivation is a testable hypothesis, not a guarantee.

## 5. Expected diagnostic outcomes

The run must report per task:
- old class count C and fixed run reference C0;
- scale sqrt(C/C0);
- raw MRAA loss and effective compensated loss;
- exact analytical MRAA feature-gradient norm (batch Frobenius and mean per-sample norm), checked against autograd in CPU tests. This avoids treating loss magnitude as a proxy for the actual feature-gradient force.
- immediate acquisition I, terminal delta D, and relative post-diagonal component R;
- old SNR, between/within energy, P_D trace;
- all canonical metrics and terminal coverage.

Interpretation:
- If late-task retention improves as the multiplier rises while immediate acquisition stays intact, this supports the cardinality-dilution hypothesis.
- If acquisition falls (especially t14/t19) without meaningful t8/t13 retention repair, the compensation is over-strong or the hypothesis is wrong; stop.
- If the multiplier is correct but the effect is absent, the class-averaging dilution explanation is insufficient; do not simply increase a coefficient.

## 6. Source evidence

- C093/C094 report: https://github.com/HUX3273/glial-bicyc/blob/evidence/DABC-C093-C094-10ep/research/h6_autoresearch/DABC_C093_C094_BRAIN_REPORT.md
- C094 taskwise decomposition: https://github.com/HUX3273/glial-bicyc/blob/evidence/DABC-C093-C094-10ep/research/h6_autoresearch/candidates/C094/10ep_full/matrices/taskwise_decomposition.json
- C094 LEBT telemetry: https://github.com/HUX3273/glial-bicyc/blob/evidence/DABC-C093-C094-10ep/research/h6_autoresearch/candidates/C094/10ep_full/telemetry/P3/seed0/diag/lebt_s0.jsonl
- C094 MRAA events: https://github.com/HUX3273/glial-bicyc/blob/evidence/DABC-C093-C094-10ep/research/h6_autoresearch/candidates/C094/10ep_full/telemetry/P3/seed0/diag/apg_s0.jsonl
- Executor instructions: `research/analysis/H6_AR_MRAA_CC_EXECUTOR_TASKBOOK.md`

## 7. Decision boundary

C095 is a new 10ep seed0 screen only. The active harness baseline is currently B0-H6WEIGHT, not Official-B0. Do not treat the diagnostic run as formal promotion. No 30ep or 200ep until the Brain reviews the full 10ep evidence and explicitly authorizes the next stage.
