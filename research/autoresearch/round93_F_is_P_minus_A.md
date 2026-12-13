# R93 — The official three-metric criterion has two degrees of freedom, not three

**Status: structural result, verified numerically on all six verified 200ep matrices.**

## The identity

Eq.(27) defines

    f_i = max(0, max_{j=i..K} a_i^(j) - a_i^(K))

The max runs over `j = i..K`, which **includes `j = K`**. Therefore

    max_{j=i..K} a_i^(j) >= a_i^(K)   for every i and every matrix,

so the positive-part truncation is **never active for F_last**. Hence

    f_i = max_j a_i^(j) - a_i^(K)

and, with class weights `n_i`,

    F_last = P_w - A_last

where `P_w = sum_i n_i * max_j a_i^(j) / sum_i n_i` is the class-weighted mean of the
per-task **peak** accuracy.

## Verification

All six verified 200ep matrices (`research/gate0/acc_tag/`), class-balanced so `P_w` is
the arithmetic mean:

| arm | F via Eq.(27) | P − A | abs diff | min per-task gap | truncation |
|---|---:|---:|---:|---:|---|
| H6-RESET s0 | 15.1800 | 15.1800 | 1.2e-14 | 0.00 | inactive |
| H6-RESET s1 | 13.8200 | 13.8200 | 1.2e-14 | 0.00 | inactive |
| H6-RESET s2 | 13.8700 | 13.8700 | 8.9e-15 | 0.00 | inactive |
| B0 s0 | 14.9900 | 14.9900 | 1.8e-15 | 0.00 | inactive |
| B0 s1 | 14.4100 | 14.4100 | 1.1e-14 | 0.00 | inactive |
| B0 s2 | 15.3400 | 15.3400 | 1.8e-15 | 0.00 | inactive |

Exact to floating point. The identity is also confirmed on the 30ep arms and on the
`B0-H6WEIGHT` control (all reported F values equal `P_end - A_last` there too).

## What follows

1. **F_last is not a retention measure in isolation.** It is the peak-to-final gap.
   A method that learns the current task better, without learning it *more durably*,
   must show a higher F_last even if its final accuracy is identical or better.

2. **The criterion is 2-dimensional.** `A_last > A_B0` and `F_last < F_B0` together are
   equivalent to `A_last > A_B0` and `P_w - A_last < P_w(B0) - A_last(B0)`, i.e. to

       A_Cand > A_B0    and    (P_w - A)_Cand < (P_w - A)_B0.

   The second condition rewards a *smaller gap*, which is not the same as better
   retention and is, in the extreme, achievable by learning less. Any reviewer who
   notices the identity will read the criterion this way, so the paper should state it
   first rather than have it raised as an objection.

3. **C18's F regression is mechanical, not a retention failure.** C18 at 30ep P0:
   peak 43.35 -> 45.13 (+1.78), final 34.30 -> 34.43 (+0.13), so the gap must rise by
   1.65, and it does (9.05 -> 10.70). The same arithmetic explains the control arm's
   +1.92 (peak +2.82, final +0.90) and the transport's -2.54 (peak -2.01, final +0.53).

4. **The project's target restated.** The mechanism should be judged on
   `(A_last, gap)` — equivalently on `(A_last, F_last)`. The transport's contribution is
   *gap reduction bought with peak*; the control's contribution is *peak bought at the
   cost of a larger gap*. That is the whole story of the attribution, in one line.

5. **Reporting change (mandatory from here on).** Every results table carries
   `A_last`, `A_inc`, `P_w`, `F_last` and the per-task peaks. Because `F_last` is a
   derived quantity, reporting `P_w` makes the trade-off auditable and prevents the
   "learned less, forgot less" reading.

## Caveat

This is an algebraic consequence of the published definition, not an empirical claim, so
it needs no seeds and no significance test. It does **not** say F is a bad metric; it says
F and A are not independent, and that a three-metric claim is really a two-metric claim.
