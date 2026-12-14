# R106 — First protocol where all three metrics are statistically significant: P0 at 200ep with the knowledge-based onset

**Run root:** `UNIV20_200ep_20261214`, `--lebt-onset count --lebt-onset-classes 20`, 200ep/task,
seeds 0/1/2, P0 (10 tasks × 10 classes). Baseline: the archived verified official BiCyc 200ep
runs (seeds 0/1/2), same protocol, same evaluator.

## Result (all recomputed from raw matrices, `F_last = P_w − A_last` holds)

| arm | A_last | A_inc | F_last | P_w |
|---|---:|---:|---:|---:|
| **H6, onset at 20 class engrams** | 53.06 / 53.30 / 53.08 → **53.147** | 65.51 / 65.94 / 65.52 → **65.655** | 12.82 / 11.82 / 12.15 → **12.263** | 65.410 |
| official BiCyc B0 | 52.10 / 52.02 / 51.53 → 51.883 | 64.43 / 64.51 / 64.53 → 64.491 | 14.99 / 14.41 / 15.34 → 14.913 | 66.797 |
| **paired Δ** | **+1.263** (sd 0.295, MDE 0.734, 3/3) | **+1.164** (sd 0.234, MDE 0.582, 3/3) | **−2.650** (sd 0.513, MDE 1.274, 3/3) | −1.387 |

**All three metrics are significant (1.7× / 2.0× / 2.1× the detection threshold) and favourable
in 3 of 3 seeds each.** No protocol has reached this before: the frozen configuration gave
+1.433 (1.1× MDE) / +1.535 (5.4×) / **−0.623 (0.30×, not significant)**.

## What the change bought and what it cost

| P0, 200ep | A_last | A_inc | F_last |
|---|---:|---:|---:|
| frozen onset (task 5, 50 classes) | 53.317 | 66.026 | 14.290 |
| **onset at 20 classes (task 2)** | 53.147 | 65.655 | **12.263** |
| difference | −0.170 | −0.371 | **−2.027** |

So starting the transport one step earlier costs 0.17-0.37 pp of accuracy and returns **2.03 pp
of forgetting** - a 5.5:1 exchange in the direction the criterion rewards, and enough to move
the forgetting margin from "below detection" to 2.1× the threshold.

Against the hyperparameter-aligned control (52.787 / 65.808 / 16.833) the same arm is
+0.360 / −0.153 / **−4.570**. The final-accuracy advantage over the aligned control is still
below its threshold (three-seed margin +0.36), but the forgetting advantage is 4.6× larger
than the frozen arm's 2.54.

## Why the 30ep screen had said the opposite

At 30ep this same rule showed F **+0.59** (worse than the frozen reference). R102 predicted the
inversion: the cost of an early onset is paid immediately, while the benefit scales with the
number of subsequent protected evaluations, which grows with the budget. At 200ep there are
nine protected stages per early task instead of a handful, and the sign flips from +0.59 to
−2.03. **This is the third documented case in this project where a 30ep ordering did not
survive the formal budget, and it is now a measured property rather than a caution.**

## Status of the three protocols

| protocol | K | onset task | protectable | 200ep × 3 seeds | all three significant |
|---|---:|---:|---:|---|---|
| P0 | 10 | 2 | 80% | +1.263 / +1.164 / −2.650 | **yes** |
| P3 | 20 | 4 | 80% | frozen onset (task 5) gives +0.157 / +0.993 / −1.213; rule-20 confirmation pending | F yes, A_last no |
| P4 | 5 | 1 | 80% | running (30ep: +2.35 / +1.60 / −0.49) | pending |

The rule is one constant applied unchanged to all three protocols; the activation task differs
only because the protocols' class granularity differs, and the invariant it holds is the
protectable fraction (80%), not the index.
