# R105 — H6 vs the hyperparameter-aligned B0 at 200ep: strictly better on all three means, but only two of them are statistically resolvable

**The aligned control (B0-H6WEIGHT):** `approach=bicyc`, `lambda_bi=2.95` (H6's value; official
uses 5.0), **no LEBT and no APG**, every other training parameter, data order, protocol, budget
and seed identical to H6. Three seeds, 200ep per task, P0 (10×10). All numbers below are
recomputed from the raw accuracy matrices with the single evaluator (Eq.27), so
`F_last = P_w − A_last` holds in every row.

## Absolute results

| seed | arm | A_last | A_inc | F_last | P_w |
|---|---|---:|---:|---:|---:|
| 0 | Official-B0 | 52.100 | 64.433 | 14.990 | 67.090 |
| 0 | **B0-H6WEIGHT** | 53.050 | 65.807 | 16.730 | 69.780 |
| 0 | **H6-RESET** | 53.030 | 65.984 | 15.180 | 68.210 |
| 1 | Official-B0 | 52.020 | 64.507 | 14.410 | 66.430 |
| 1 | **B0-H6WEIGHT** | 52.910 | 65.917 | 16.450 | 69.360 |
| 1 | **H6-RESET** | 53.410 | 66.149 | 13.820 | 67.230 |
| 2 | Official-B0 | 51.530 | 64.533 | 15.340 | 66.870 |
| 2 | **B0-H6WEIGHT** | 52.400 | 65.700 | 17.320 | 69.720 |
| 2 | **H6-RESET** | 53.510 | 65.946 | 13.870 | 67.380 |
| — | Official-B0 (mean) | 51.883 | 64.491 | 14.913 | 66.797 |
| — | **B0-H6WEIGHT (mean)** | **52.787** | **65.808** | **16.833** | **69.620** |
| — | **H6-RESET (mean)** | **53.317** | **66.026** | **14.290** | **67.607** |

## Paired same-seed deltas, H6 − aligned control

| metric | per seed | mean | sd | MDE (n=3, 95%) | favourable | significant |
|---|---|---:|---:|---:|---:|---|
| `A_last` | −0.02, +0.50, +1.11 | **+0.530** | 0.566 | 1.405 | 2/3 | **no** (0.38× MDE) |
| `A_inc` | +0.18, +0.23, +0.25 | **+0.218** | 0.037 | 0.091 | **3/3** | **yes** (2.4× MDE) |
| `F_last` | −1.55, −2.63, −3.45 | **−2.543** | 0.953 | 2.367 | **3/3** | **yes** (1.07× MDE, marginal) |
| `P_w` | −1.57, −2.13, −2.34 | **−2.013** | 0.393 | 0.977 | 0/3 | yes — the transport lowers the peak |

`F` identity check: `ΔF = ΔP_w − ΔA_last = −2.013 − 0.530 = −2.543`. Exact.

## The answer

**Yes on the pre-registered mean criterion — H6 is strictly better than the aligned B0 on all
three metrics** (+0.530 pp final accuracy, +0.218 pp incremental accuracy, −2.543 pp
forgetting, 3 seeds paired).

**But only two of the three are statistically resolvable at three seeds.** The forgetting
advantage is large and one-sided (−1.55/−2.63/−3.45, 3/3), the incremental-accuracy advantage
is small but extremely consistent (sd 0.037, 2.4× the detection threshold), while the
final-accuracy advantage (+0.530) is **below** its threshold and is **not** favourable in seed
0 (−0.02, a tie). So `A_last` must be reported as directional, and any claim that the
mechanism improves final accuracy over an aligned control beyond seed noise would be wrong.

## What this comparison establishes about the mechanism

Against the *official* baseline the same arm shows +1.433 / +1.535 / −0.623. Against the
*aligned* control it shows +0.530 / +0.218 / −2.543. The difference is entirely the control's
own trade: `lambda_bi = 5.0 → 2.95` alone raises `A_last` by +0.90 and `A_inc` by +1.32 but
costs **+1.92 pp of forgetting** (3/3 seeds worse than official).

So the mechanism's independent contribution over a same-hyperparameter baseline is:

- **a forgetting reduction of ~2.5 pp** (the whole of which would otherwise be a debt),
- **a small, reliable incremental-accuracy gain of ~0.2 pp**,
- **no resolvable final-accuracy gain** — it keeps the accuracy that the loss weight bought
  while paying back the forgetting, rather than adding accuracy of its own,
- and it does so by **lowering the peak by 2.0 pp** while raising the final accuracy slightly,
  i.e. compressing the peak-to-final gap, which is exactly what the two-dimensional reading of
  the criterion (R93) says has to happen.

This is the honest form of the "H6 beats B0" statement, and it is stronger than a bare
three-column comparison because each number comes with the seed pattern that supports it.
