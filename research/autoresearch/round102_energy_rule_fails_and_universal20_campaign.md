# R102 — The energy rule also fails as a *universal* trigger, and why the 30ep screen cannot decide the onset

## C25 (onset when total old-space scatter ≥ 275.25) at 30ep, seed 0

| protocol | energy trajectory (per task) | first firing | metrics | vs reference |
|---|---|---|---:|---|
| P0 | 209.4, 229.5, 244.0, 262.4, **275.2516** | task 5 | 34.30 / 46.79 / 9.05 | **bit-identical to the reference** |
| P3 | 207.8, 241.4, 270.8, **303.1** | task 4 | 21.90 / 35.53 / 10.37 | identical to onset-20 cell |
| P4 | 184.8, 197.0, 202.8, 209.1 | **never** | 45.73 / 56.93 / 9.29 | **identical to the mechanism-off reference** |

Two facts follow.

1. **At P0 and P3 the rule reproduces the cells it should** (P0 exactly, P3 equal to its
   onset-20 cell), so the implementation is correct and the anchor is exact.
2. **But it cannot reach P4.** P4's total old-space scatter peaks at 209, *below* P0's value
   at task 1 (209.4). Any threshold low enough to fire in P4 fires in P0 at task 1, which is
   the most harmful onset measured (+0.59 F at task 2 and worse at task 1). So total energy is
   not a universal trigger either — the fourth statistic to fail, after index, class count and
   per-class trace.

Why P4's energy is low despite 40 classes at task 2: its per-class scatter is 4.9 versus P0's
5.5, so energy and class count disagree across protocols. The old-knowledge "amount" simply
does not order the protocols the way the transport's reliability needs.

## The measurement problem underneath all of this

Every onset statistic has been judged on **30-epoch** runs, and 30ep is a biased instrument
for onset timing:

- the cost of an early onset is paid immediately (peak suppression, weight-norm drift during
  each constrained task);
- the benefit requires *subsequent tasks* to accumulate, i.e. it scales with the remaining
  chain, not with anything visible at the time of activation.

At 30ep, P0's "harm" is +0.59 pp at onset-20 and +0.39 at onset-30, decreasing monotonically
to −0.09 at onset-40. Under the R58 margin-reallocation result, exactly this kind of
ordering can invert at the formal budget: at 200ep a task constrained from the start is
replayed against 9 (P0) or 19 (P3) protected evaluations instead of a handful of epochs.

**Consequence: the onset question must be decided at 200ep, and a 30ep screen cannot be used
to reject an early onset.**

## The campaign that decides it (launched)

One **single, universal rule** — `onset when 20 old-class engrams exist` — applied unchanged
to all three protocols, where it lands at task 2 (P0), task 4 (P3) and task 1 (P4):

| protocol | activation task | protectable fraction | 30ep status |
|---|---:|---:|---|
| P0 | 2 / 10 | 80% | A +0.52 / I +0.57 / F +0.59 (F worse at 30ep) |
| P3 | 4 / 20 | 80% | A +0.25 / I −0.03 / F +0.09 (neutral) |
| P4 | 1 / 5 | 80% | A +1.26 / I +0.89 / F −0.78 (**all three pass**) |

Note the invariant this rule actually holds: **the same protectable fraction (80%) in every
protocol**, because the onset is expressed in classes and every protocol's onset lands at the
same fraction. That is a genuinely protocol-agnostic statement — not "task 5", not "50
classes", but "early enough that 80% of the chain remains protectable".

Runs: 200ep × 3 seeds × {P0, P3, P4} plus 200ep × 3 seeds of the official baseline on P4
(the only protocol without a formal-budget baseline). The question is binary: does the single
rule hold all three protocols' three metrics against their matched baselines at 200ep?
