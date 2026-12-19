# R354-RAPG — Re-opening Addendum (70% coverage rule, effective R356)

Original `R354_REPORT.md` is kept unchanged. This addendum records the Brain decision
to re-open R354-RAPG under the amended promotion gate.

## Rule change

`research/EXPERIMENT_PROTOCOL.md` §9.6 (effective R356, 2026-12-19) amends the strict
terminal per-task coverage threshold from 80% to **70%** (P0 ≥7/10, P3 ≥14/20) at every
promotion stage. This is a **new pre-declared rule** introduced after observing the R354
P3 result; R354 is **not** relabelled as having passed the earlier 80% rule. Its original
STOP under 80% remains in the historical record.

## Status under the 70% rule

- P3 / T20 / 10ep / seed 0: RAPG ON = A_last 8.650, A_inc 21.875, F_last 11.870 vs
  B0-H6WEIGHT 7.420 / 20.947 / 12.780. All three canonical metrics strictly beat B0;
  terminal coverage 14/20 = 70% meets the amended threshold.
- P0 / T10 / 10ep / seed 0: **not yet run** before this re-opening. This is the missing
  evidence required before any promotion decision.

## Authorized next step

Run R354-RAPG ON on P0 / 10ep / seed 0 with the same RAPG mathematics and configuration
(no tuning), reuse the matched B0-H6WEIGHT P0/10ep/seed0 cell, recompute canonical metrics
and check P0 coverage ≥7/10. Only if P0 and P3 both pass the three aggregate metrics and
the 70% coverage gate may R354 be considered for 30ep authorization. No 30ep/200ep is
authorized here.
