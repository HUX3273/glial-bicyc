# R104 — C26 at 30ep: the training-time constraint is *not* what produces the peak cost

**Result (P0, 30ep, seed 0, `--lebt-scope readout`):**

| arm | A_last | A_inc | F_last | P_w |
|---|---:|---:|---:|---:|
| C26 readout-only transport | 33.81 | 46.75 | 9.11 | 42.92 |
| frozen reference (full LEBT/APG) | 34.30 | 46.79 | 9.05 | 42.87 |
| difference | **−0.49** | −0.04 | +0.06 | **+0.05** |

## What this does to the hypothesis

The pre-registered prediction was that removing the training-time routing would recover the
peak (+2.5 pp of `P_w`) while keeping the retention benefit. It did neither: `P_w` moved by
**+0.05 pp**, i.e. the peak cost is *not* produced by constraining feature learning during the
task. Final accuracy fell by 0.49 pp and forgetting was unchanged.

So the two halves are not "cost in the loss, benefit in the statistics". Where the peak cost
actually comes from is still unidentified — the remaining candidates are the transported
readout itself (`_evaluate_raw_gate`, which is still on in this arm) and the adapter's
transport of the stored Gaussians.

## Honest caveat, and why I am not over-reading it

At 30ep the transport has five protection instances at most, and the 2.01 pp peak cost was
measured at 200ep. R102 established that 30ep is a biased instrument for exactly this kind of
question (cost immediate, benefit scales with the remaining chain). So this result rules out
"the loss path alone explains the cost" only weakly. It is recorded as **null at 30ep**, C26
does not advance in the ladder, and it is not claimed to be refuted at the formal budget.

## What it leaves standing

| candidate | status |
|---|---|
| C18 earliest onset | falsified (F +2.12 vs B0) |
| C21 fixed protected-class onset | falsified (P3 worse on all three) |
| C25 total-energy onset | falsified as universal (cannot reach P4) |
| C22 old-readout rank coverage | null |
| k_norm, C14 refresh | null |
| C13 dimensionless distillation | null / wrong principle |
| **C26 readout-only scope** | **null at 30ep, not advanced** |
| **universal onset at 20 class engrams** | **at the formal budget now** |

The universal onset rule remains the only candidate with a measured win on the previously
failing protocol (P4: +2.35 / +1.60 / −0.49 against its matched baseline at 30ep), and its
open question is whether it costs P0 anything at 200ep. That run decides the objective.
