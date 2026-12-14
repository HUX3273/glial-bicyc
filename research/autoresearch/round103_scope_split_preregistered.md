# R103 — Splitting the mechanism: is the peak cost the price of the retention benefit, or are they separable?

**Candidate C26, implemented (`--lebt-scope readout`), pre-registered before any run.**

## What the data says about the two halves

At 200ep on P0, the same-seed decomposition (R68/R88) is:

| arm | Δpeak | Δforg | ΔA_last |
|---|---:|---:|---:|
| weight-only control (λ_bi 2.95) | **+2.82** | **+1.92** | +0.90 |
| full H6 (control + LEBT/APG) | **+0.81** | **−0.62** | +1.43 |
| difference = transport's own contribution | **−2.01** | **−2.54** | +0.53 |

The transport buys 2.54 pp of forgetting at a cost of 2.01 pp of peak. Mechanically the two
halves live in different places:

- the **cost** is paid during the task, by `_distill_routed` constraining feature learning to
  the routed spectral directions;
- the **benefit** is produced by `_adapt_routed` moving the *stored* old-class Gaussians and
  by the transported readout in `_evaluate_raw_gate`, both of which act on old knowledge, not
  on how the current task is learned.

If that division is right, then running the transport with the training-time routing left on
the official path should **keep the forgetting reduction and drop the peak cost**.

## The change (single branch of one mechanism)

`GLIA_LEBT_SCOPE ∈ {full, readout}`. With `readout`:

| path | behaviour |
|---|---|
| `_distill_bidirectional_raw` | official path (unchanged arithmetic) |
| `adapt_distributions` | routed: old Gaussians transported (`_adapt_routed`) |
| `eval` | transported readout (`_evaluate_raw_gate`) |

`full` is the frozen behaviour, and with the key absent the run config is bit-identical to
the frozen base (base hash `2d93f81d...` verified).

## Pre-registered prediction and its two failure modes

| outcome | Δpeak | Δforg | reading |
|---|---|---|---|
| **separable (predicted)** | ≈ +2.5 (no suppression) | ≈ −2.2 (benefit kept) | ΔA_last ≈ +3.6, far above the current +1.43 |
| **inseparable** | ≈ +2.8 | ≈ +1.9 (benefit lost) | the retention requires the training-time constraint; the trade-off is irreducible |
| **partial** | between | between | the halves are coupled through the adapter's training signal |

The test is cheap (30ep, seed 0, three protocols) and the two extreme outcomes are 4-5 pp
apart, i.e. twenty times the three-seed detection threshold. There is no ambiguity to argue
about afterwards.

## Why this matters more than another onset rule

Every onset rule tested so far has been forced to choose between protecting early (good for
short protocols: P4 gains +2.35/+1.60/−0.49) and not suppressing the peak (necessary for
T10's forgetting metric, where an early full-strength transport costs +0.59 pp). If the peak
cost is separable from the retention benefit, that choice disappears: the mechanism can run
from the first task that has any old knowledge, in every protocol, with no onset rule at all -
which is exactly the "no dependence on task index, task count or protocol" objective.

If it is not separable, then the objective cannot be met by an activation rule, and the
correct conclusion is that the method's protocol dependence is *structural* - also a result,
and one the paper can state with a measured mechanism rather than a narrative.

## Status

Implemented at `GLIA_LEBT_SCOPE`; not yet run - all seven usable GPUs are occupied by the
universal-onset campaign at the formal budget (`UNIV20_200ep_20261214`), which takes priority
because it decides whether the current rule already satisfies the objective.
