# R101 — The onset sweep: no class count serves all protocols, and P4 becomes a pass

**Data: 9 runs, 30ep, seed 0, one evaluator, protocol-matched official baselines.**

## Δ vs the frozen reference (same protocol, same seed)

| protocol | classes/task | onset 20 | onset 30 | onset 40 | reference onset |
|---|---:|---|---|---|---|
| P0 (K=10) | 10 | **A +0.52 / I +0.57 / F +0.59** | A +0.12 / I +0.29 / F +0.39 | *running* | frozen: 50 classes (t=5) |
| P3 (K=20) | 5 | A +0.25 / I −0.03 / F **+0.09** | A +0.14 / I 0.00 / F +0.31 | A −0.19 / I −0.08 / F **+0.87** | frozen: 25 classes (t=5) |
| P4 (K=5) | 20 | A **+1.26** / I **+0.89** / F **−0.78** | A **+1.29** / I **+0.69** / F **−1.16** | identical to 30 (reaches 40 at the same task) | frozen: never fires |

Three conclusions, each forced by the numbers:

1. **P0 is monotonically harmed by earlier onset** (+0.59, +0.39, reference 0). Its optimum is
   the frozen 50 classes.
2. **P3 is harmed by later onset** (+0.09 at 20, +0.31 at 30, +0.87 at 40). Its optimum is
   the frozen 25 classes.
3. **P4 needs an early onset to work at all** and gains on all three metrics once it does.

So the per-protocol optima are 50 / 25 / 40 classes — **no single class count serves all
three**, which is exactly the index dependence the project set out to remove, now measured
rather than asserted (and consistent with R92's finding that class count is not the
estimability statistic).

## Against the protocol-matched official baselines (30ep)

| run | A_last | ΔA_last | A_inc | ΔA_inc | F_last | ΔF_last | three-metric pass |
|---|---:|---:|---:|---:|---:|---:|---|
| P4 onset 20 | 46.99 | +2.32 | 57.82 | +1.80 | 8.51 | −0.11 | **yes** |
| P4 onset 30 | 47.02 | +2.35 | 57.62 | +1.60 | 8.13 | −0.49 | **yes** |
| P4 mechanism off (R98) | 45.73 | +1.06 | 56.93 | +0.91 | 9.29 | +0.67 | no (F fails) |
| P3 onset 20 | 21.90 | +2.81 | 35.53 | +1.24 | 10.37 | −1.03 | **yes** |
| P3 onset 30 | 21.79 | +2.70 | 35.56 | +1.27 | 10.59 | −0.81 | **yes** |
| P3 onset 40 | 21.46 | +2.37 | 35.48 | +1.19 | 11.15 | −0.25 | **yes** (thin) |
| P0 onset 20 | 34.82 | +1.70 | 47.36 | +1.46 | 9.64 | +1.06 | no (F fails) |
| P0 onset 30 | 34.42 | +1.30 | 47.08 | +1.18 | 9.44 | +0.86 | no (F fails) |
| P0 reference | 34.30 | +1.18 | 46.79 | +0.89 | 9.05 | +0.47 | no (F fails at 30ep) |

**The decisive gain: P4 now passes all three.** Before the sweep, the mechanism could not run
on a five-task protocol and P4 lost on forgetting by construction (+0.67). With an onset it
that is reachable, P4 gains +2.3 pp final accuracy, +1.6-1.8 pp incremental accuracy and
0.1-0.5 pp of forgetting *against the protocol-matched official baseline*.

**P0's F failure at 30ep is not caused by the onset rule** — the frozen reference fails it
too (+0.47) at this budget; P0's F passes at 200ep (R94). So the requirement on the onset
rule is: reproduce P0's frozen behaviour, and reach P4.

## What this implies for the rule

The rule must be a *state* statistic whose values happen to place the three protocols at
their own optima. Total old-space scatter `tr(mean_i Sigma_i)` is the candidate: it is the
direct measure of "how much there is to transport", and the measured values at the three
optima are 275.25 (P0, 50 classes), 330.2 (P3, 25 classes) and ~340 at P4's task 1 — i.e. all
three sit within a factor of 1.25 of one another, unlike class counts (25/50/40) or class
fractions of the chain (50%/25%/40%). C25 implements exactly that rule, with the threshold
anchored so the verified P0 cell is reproduced; calibration runs are in flight.
