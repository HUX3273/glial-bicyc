# Results section skeleton (numbers as measured so far)

Ordered so that every claim is immediately followed by its evidence and its qualification.
Placeholders marked `[[campaign]]` are filled by the running 200ep run.

## 5.1 The standard criterion has two dimensions

`F_last = P_w − A_last` exactly, because Eq.(27)'s inner max includes `j = K`, so the
positive-part truncation is never active for the final-stage forgetting (verified to 1e-14 on
nine matrices; R93). Consequence: "higher accuracy and lower forgetting" is "a smaller
peak-to-final gap", and the three-metric test is a two-metric test.

Reported table format (from here on): `A_last | A_inc | P_w | F_last` per arm per protocol per
seed, plus paired deltas and the minimum detectable effect at n=3.

## 5.2 Component attribution at the formal budget (P0)

| arm | ΔA_last | ΔA_inc | ΔF_last | reading |
|---|---:|---:|---:|---|
| weight-only control (λ_bi 2.95, no transport) | +0.903 | +1.317 | **+1.920** | most of the accuracy, all of the forgetting debt |
| full mechanism | +1.433 | +1.535 | −0.623 | pays the debt back; 3/3 seeds |

63% of the final-accuracy margin and 86% of the incremental-accuracy margin come from the loss
weight alone; 100% of the forgetting advantage comes from the transport, and the control is
worse than the official baseline on forgetting in 3/3 seeds.

## 5.3 The mechanism's influence is not where its tunable knobs are

Frozen readout composition (code): `P ≈ 0.75 I + 0.225 P_LEBT − 0.375 Q Qᵀ`, i.e. the learned
operator carries 22.5% weight. Consistent with the measured nulls:

| knob | tested | result |
|---|---|---|
| APG preconditioner normalisation (k_norm) | 10ep, 30ep | max \|Δ\| 0.10 / 0.08 pp |
| APG refresh cadence (C14, horizon) | 10ep, 30ep | ≤ 0.10 pp |
| old-readout rank coverage (C22, 16→20) | 30ep, both protocols | ≤ 0.20 pp |
| training-time routing removed (C26, readout-only) | 30ep P0 | `P_w` +0.05 pp |

## 5.4 Where the protocol dependence lives

The forgetting margin against the protocol-matched baseline is monotone in the fraction of
the chain the transport can protect `(K − onset)/K`:

| protocol | K | frozen onset | protectable | ΔF_last vs official |
|---|---:|---:|---:|---:|
| P4 | 5 | 5 | **0%** | **+0.67** (fails; method is byte-identical to the control) |
| P0 | 10 | 5 | 50% | −0.62 (below MDE at n=3) |
| P3 | 20 | 5 | 75% | **−1.213** (significant, 3/3) |

At 0% the identity is exact: `cmp` reports the two arms' raw matrices byte-identical
(sha256 `1b497a0b…`), and the LEBT diagnostic records `n_old = 0` on all five P4 tasks.

## 5.5 Making the onset protocol-independent

Four statistics were tested as the activation trigger; the first three are falsified:
task index (frozen), class count (no single value serves P0/P3/P4: optima 50/25/40), total
old-space scatter (cannot reach P4: 209 peak vs P0's 209.4 at task 1; and it is budget-
dependent — 30ep task-1 energy 209 vs 200ep 59 on the same seed), and per-class scatter.

The surviving rule is expressed in **knowledge**, not time or composition: activate once
20 class engrams exist. Because every pre-registered protocol covers 100 classes, this rule
lands at task 2 / 4 / 1 in P0 / P3 / P4 — i.e. the same protectable fraction (80%) in all
three, which is the invariant worth stating.

Evidence at the screening budget (`[[campaign]]` for 200ep):

| protocol | onset task | ΔA_last | ΔA_inc | ΔF_last | three-metric |
|---|---:|---:|---:|---:|---|
| P4 | 1 | **+2.32** | **+1.80** | **−0.11** | **pass** |
| P3 | 4 | +2.81 | +1.24 | −1.03 | **pass** |
| P0 | 2 | +1.70 | +1.46 | +1.06 | fail on F at 30ep (the frozen reference fails it too, +0.47) |

## 5.6 Formal-budget results

`[[campaign]]` — 200ep × 3 seeds × {P0, P4} + the missing official P4 baseline.

## 5.7 Honest limitations

1. Three seeds. Every claim carries its MDE; two cells (P3 `A_last` +0.157, P0 `F_last`
   −0.623) are below it and are stated as directional only.
2. Bit-reproducibility is empirical for this machine/driver/library set (R97).
3. Per-task: at P0 the late tasks 7 and 9 are *worse* than the baseline (−1.50, −1.23 pp)
   because they pay the transport's suppression cost with little remaining chain to repay it.
   Reported, not hidden; the class-count onset does not fix them, and no tested construct does.
