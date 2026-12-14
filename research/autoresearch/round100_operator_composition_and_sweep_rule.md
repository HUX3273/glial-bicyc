# R100 — Where the mechanism's influence actually is, and the pre-registered sweep rule

## The operator composition (code fact)

`bicyc_lebt_apg._current_operator()` builds the readout operator in this order:

```
P  = P_LEBT                                  # inherited spectral operator
P  = (1 - task_mix) P + task_mix P_task      # task_proj > 0
P  = (1 - b) I + b P                          # b = GLIA_APG_BLEND = 0.10
P  = (1 - m) P + m (I - r Q Q^T)              # m = OLD_MIX = 0.75, r = OLD_PROJ = 0.5
```

Substituting the frozen values:

```
P ≈ 0.25 * (0.1 I + 0.9 P_LEBT) + 0.75 * (I - 0.5 Q Q^T)
  = 0.75 I + 0.225 P_LEBT - 0.375 Q Q^T
```

So the **learned** part of the readout carries weight **0.225**, while a fixed identity term
(0.75) and a fixed rank-16 old-direction projection (0.375, `OLD_K = 16`) dominate.

## What this explains, exactly

| observation | explanation |
|---|---|
| k_norm null at 10ep and 30ep (max \|Δ\| 0.10) | it acts inside a 0.225-weight term |
| C14 refresh-cadence null at 10ep and 30ep | same |
| C22 old-rank coverage (16→20) null | same term, and the rank only changes inside a damped projection |
| transport inert on 7 of 10 tasks (R89) | the readout is 75% identity; old classes are carried mostly by the fixed `Q Q^T` term, not by the learned operator |
| the mechanism's measurable effect comes from the transport path | the only non-damped pathway is `adapt_distributions` moving the stored old Gaussians |

This is a structural explanation, not a narrative: any candidate that modifies the *learned
operator* can move the metrics by at most 0.225 of its nominal size, which is why a series of
otherwise reasonable knobs produced |Δ| ≤ 0.2 pp. It also says where a real lever must act:
either the damped composition itself, or the transport of the stored statistics.

## The live question, and the pre-registered decision rule

`SWEEP_ONSET_20261214` (9 runs, 30ep, seed 0) measures the class-count onset at
{20, 30, 40} on P0 / P3 / **P4**. The point of including P4 is that it is the only protocol
where the mechanism currently never runs (protected fraction 0%, F margin +0.67 = worse than
the protocol-matched official baseline).

Decision rule, fixed **before** the results are read:

1. **A rule is adopted only if it improves F_last on P4** (from +0.67 towards and past 0)
   while **not degrading P3's F below the reference within noise** (P3 is the only protocol
   where the F advantage is statistically established, so it must not be traded away).
2. If no single class count satisfies both, then class count is not the right statistic
   (consistent with R92) and the onset rule moves to the measured SNR (C24 instrumentation,
   committed as `be73d07`), calibrated so that P0's verified onset (t=5, `n_old=50`) sits at
   the threshold.
3. A protocol F-degradation larger than the reference's own seed spread (P3 30ep sd 0.79,
   P0 30ep sd 0.37) counts as degradation; smaller is noise.

Rule 1 is the user's own objective restated operationally: the mechanism must reach the
short protocol, because on short protocols it is currently identical to the weight-only
control and therefore loses on forgetting by construction.
