# R98 — Byte-identical: on a five-task protocol the full method *is* the weight-only control

**Status: verified. This is the strongest single piece of evidence in the project.**

## Measurement

Protocol P4 (5 tasks x 20 classes), 30 epochs per task, seed 0, same data, same order,
same machine, same evaluator. Two arms:

| arm | configuration | A_last | A_inc | F_last | acc_tag sha256 |
|---|---|---:|---:|---:|---|
| H6-RESET | LEBT + APG active from their onset indices | 45.73 | 56.93 | 9.29 | `1b497a0bdad6798271faa70dca2f…` |
| B0-H6WEIGHT | `lambda_bi = 2.95`, **no** LEBT/APG | 45.73 | 56.93 | 9.29 | `1b497a0bdad6798271faa70dca2f…` |

`cmp` reports the raw accuracy matrices **byte-identical**. The three metrics agree to every
printed digit because they are computed from the same matrix.

## Why they are identical

The config sets `GLIA_LEBT_START_TASK = 5` and `GLIA_APG_START_TASK = 6`. Tasks are
0-indexed, so a 5-task protocol has indices 0..4: **neither onset is ever reached**. The
LEBT diagnostic confirms it independently — all five records have `lebt_n_old = 0`, i.e.
`build()` was never called, the adapter was never trained, the transport never ran.

So the identity is not an empirical coincidence that a seed could break. It is structural:
when the protocol is shorter than the onset index, the mechanism cannot execute, and the
"full method" is arithmetically the same program as the control.

## What it proves, and what it does not

**Proves.** The mechanism's contribution is exactly zero whenever the chain is shorter than
the onset index, with no warning, no error and no configuration change required. Any claim
about the method's behaviour on short protocols is a claim about `lambda_bi`, not about the
transport. The onset index is therefore not an implementation detail: it is the switch that
decides whether the paper's method exists at all on a given protocol.

**Does not prove.** That the same holds at 10 tasks (it does not - T10 reaches the onset at
task 5 and the transport is demonstrably active, R96/R88) nor that the transport is useless
in general (at T20 it produces a statistically resolvable 1.21 pp forgetting reduction, R94).

## Relation to the protected-fraction law

The law says the forgetting margin scales with the fraction of tasks that can be protected,
`(K - onset)/K`. P4 is its degenerate limit: `(5 - 5)/5 = 0`, so the predicted margin is
exactly zero, and it is exactly zero - bitwise. The law is therefore not just monotone in
the right direction; its zero is exact.

| protocol | K | onset | protectable fraction | measured F margin vs official B0 |
|---|---:|---:|---:|---:|
| P4 | 5 | 5 | 0% | 0.00 (identical to the control) |
| P0 | 10 | 5 | 50% | -0.62 pp (below MDE at n=3) |
| P3 | 20 | 5 | 75% | **-1.21 pp (significant, 3/3 seeds)** |

Three protocols, three different protectable fractions, and the measured forgetting margin
increases with the fraction, with an exact zero at the degenerate end.

## Consequence for how the method must be reported

A protocol-agnostic claim for this method requires that its activation condition be stated
relative to the *information available*, not to an index. The two index-free replacements
tested here failed (R91: earliest defined onset; R95: fixed protected-class count), which
means the correct replacement is still open - but the P4 result makes it impossible to argue
that the point is academic. Without such a rule, the method's own description is incomplete:
it does not say what it does on a five-task protocol, and the honest answer today is
"nothing".
