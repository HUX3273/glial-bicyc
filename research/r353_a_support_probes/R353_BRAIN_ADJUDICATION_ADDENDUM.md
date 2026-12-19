# R353 — Brain Adjudication Addendum (coverage and P_w)

Original `R353_REPORT.md` is kept unchanged. This addendum records the Brain-required
summary metrics recomputed from `outputs/canonical_cells_full.json` (P3, seed 0, 10ep).

## P_w and three-metric summary

`P_w = A_last + F_last`.

| P3 / 10ep / seed0 | A_last ↑ | A_inc ↑ | F_last ↓ | P_w |
|---|---:|---:|---:|---:|
| ASP ON | 9.220 | 21.912 | 13.020 | 22.240 |
| ASP OFF | 8.350 | 21.638 | 13.570 | 21.920 |
| B0-H6WEIGHT | 7.420 | 20.947 | 12.780 | 20.200 |
| ON − B0 | +1.800 | +0.964 | +0.240 | +2.040 |

ASP improves historical peak performance (`A_last`, `A_inc`, `P_w`) but does not
sufficiently improve final retention: `F_last` is 0.240 worse than B0.

## Terminal per-task coverage (80% strict rule, PR #44)

Last evaluation row, ON − B0, P3 task 1–20, percentage points:

```
[-2.2, -2.4, -0.6, -0.4, +4.6,
 -0.8, +9.2, +1.8, +2.2, +7.8,
 +0.4, +0.2, +4.8, -1.8, -4.0,
 +2.8, +3.8, +1.0, +10.4, -0.8]
```

Strict wins: **12/20 = 60%**. Failing tasks (1-based): **1, 2, 3, 4, 6, 14, 15, 20**.
Required by the 80% rule: ≥16/20. R353 fails both the `F_last` gate and the terminal
per-task coverage gate. Gains are concentrated in a few mid/late tasks.

## Disposition

R353-ASP is closed. No P0, 30ep, 200ep, or parameter tuning. The next candidate is
R354-RAPG (readout-aligned probe geometry), which replaces the Euclidean probe
selection/generation/acceptance geometry with the official Mahalanobis readout
geometry.
