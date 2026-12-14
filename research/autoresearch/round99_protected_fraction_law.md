# R99 — The protected-fraction law is monotone in K, with an exact zero at the degenerate end

**Status: three protocols, three arms each, all protocol-matched, one evaluator.**

## The three points

| protocol | K | onset | protectable fraction `(K-onset)/K` | arm | A_last | A_inc | F_last | Δ vs official B0 (A_last / A_inc / F_last) |
|---|---:|---:|---:|---|---:|---:|---:|---|
| P4 | 5 | 5 | **0%** | H6-RESET | 45.73 | 56.93 | 9.29 | **+1.06 / +0.91 / +0.67** |
| P4 | 5 | 5 | 0% | B0-H6WEIGHT | 45.73 | 56.93 | 9.29 | identical (byte-identical matrix) |
| P4 | 5 | 5 | 0% | Official-B0 | 44.67 | 56.02 | 8.62 | — |
| P0 | 10 | 5 | **50%** | H6-RESET | 53.32 | 66.03 | 14.29 | **+1.43 / +1.54 / −0.62** |
| P0 | 10 | 5 | 50% | Official-B0 | 51.88 | 64.49 | 14.91 | — |
| P3 | 20 | 5 | **75%** | H6-RESET | 42.85 | 57.44 | 16.98 | **+0.16 / +0.99 / −1.21** |
| P3 | 20 | 5 | 75% | Official-B0 | 42.70 | 56.44 | 18.20 | — |

All three protocols use the same canonical class order, the same 30/200-epoch conventions
per their stage, the same evaluator, and baselines launched by the same code path.

## The law

The forgetting margin against the protocol-matched baseline is monotone in the fraction of
tasks that the transport can protect:

| protectable fraction | F margin | criterion outcome |
|---|---:|---|
| 0% (P4) | **+0.67** (worse) | fails: the weight-only arm always loses on forgetting |
| 50% (P0) | −0.62 | passes the mean, below the detection threshold at n=3 |
| 75% (P3) | **−1.21** | passes and is statistically resolvable (1.18x MDE, 3/3 seeds) |

And the zero endpoint is exact: at 0% the full method and the weight-only control are
**byte-identical**, so the margin cannot be anything but the weight-only margin (+0.67).

## Why this is the paper's central result

1. It explains a fact that would otherwise look like method fragility: the same method is
   "not better on T10's forgetting metric" and "clearly better on T20's" for a reason that
   has nothing to do with T20 being easier - the metric simply observes 15 protected tasks
   instead of 5, and 0 instead of 5 in the degenerate case.
2. It predicts failure before running: P4 was run *because* the law says the mechanism is
   unreachable there, and the prediction held to the byte.
3. It converts the project's negative candidate results into a positive statement about
   *which* construct matters: not the cadence, the rank, the coverage or the exact onset
   value (all tested null or falsified), but the number of tasks the mechanism is allowed to
   act on, which is set by the onset index relative to K.

## What it does not do

It does not give a protocol-agnostic activation rule. The two index-free rules tested both
failed (R91 earliest-defined onset: F +2.12 vs B0; R95 fixed protected-class count: P3 worse
on all three). So the law explains the dependence and measures it; it does not yet remove it.
That is stated as the paper's open problem, not hidden.
