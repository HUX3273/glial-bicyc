# Results section skeleton (numbers as measured so far)

Ordered so that every claim is immediately followed by its evidence and its qualification.
Placeholders marked `[[campaign]]` are filled by the running 200ep run.


> **Baseline convention (R137).** The acceptance baseline is the **hyperparameter-matched** official
> BiCyc run (`B0-H6WEIGHT`, `lambda_bi` 2.95 — the `aligned_control` class). Every table below whose
> deltas are taken against the paper-default official run (`lambda_bi` 5.0) is labelled *reference only*
> and must not be quoted as a success margin. The acceptance table is 5.6; the verdict of record is
> produced by `final_verdict.py --baseline aligned` (default) and audited by `final_audit.py`.


## 5.1 The standard criterion has two dimensions

`F_last = P_w − A_last` exactly, because Eq.(27)'s inner max includes `j = K`, so the
positive-part truncation is never active for the final-stage forgetting (verified to 1e-14 on
nine matrices; R93). Consequence: "higher accuracy and lower forgetting" is "a smaller
peak-to-final gap", and the three-metric test is a two-metric test.

Reported table format (from here on): `A_last | A_inc | P_w | F_last` per arm per protocol per
seed, plus paired deltas and the minimum detectable effect at n=3.

## 5.2 Component attribution at the formal budget (P0) — *deltas vs paper-default, reference only*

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

## 5.4 Where the protocol dependence lives — *deltas vs paper-default, reference only*

The forgetting margin against the protocol-matched baseline is monotone in the fraction of
the chain the transport can protect `(K − onset)/K`, measured on the two pre-registered
protocols:

| protocol | K | frozen onset | protectable | ΔF_last vs official |
|---|---:|---:|---:|---:|
| P0 | 10 | 5 | 50% | −0.62 (below MDE at n=3) |
| P3 | 20 | 5 | 75% | **−1.213** (significant, 3/3) |

Two measured points plus a structural argument: when `K <= onset` the index is unreachable
and the mechanism cannot run at all, so the margin must be zero in that limit. The earlier
third point (P4, T=5) came from a diagnostic protocol introduced by the executor, never
pre-registered, and **withdrawn** (R109); its runs remain archived but are no longer cited
as acceptance evidence.

## 5.5 Making the onset protocol-independent — *screening deltas vs paper-default*

Four statistics were tested as the activation trigger; the first three are falsified:
task index (frozen), class count (no single value serves both protocols: optima 50 for P0
and 25 for P3; on the withdrawn P4 it was 40), total old-space scatter (it is budget-
dependent — 30ep task-1 energy 209 vs 200ep 59 on the same seed — so a threshold calibrated
at one budget cannot hold at another), and per-class scatter.

The surviving rule is expressed in **knowledge**, not time or composition: activate once
20 class engrams exist. Because both pre-registered protocols cover 100 classes, this rule
lands at task 2 in P0 and task 4 in P3 — i.e. the same protectable fraction (80%) in both,
which is the invariant worth stating.

Evidence at the screening budget (`[[campaign]]` for 200ep):

| protocol | onset task | ΔA_last | ΔA_inc | ΔF_last | three-metric |
|---|---:|---:|---:|---:|---|
| P3 | 4 | +2.81 | +1.24 | −1.03 | **pass** |
| P0 | 2 | +1.70 | +1.46 | +1.06 | fail on F at 30ep (the frozen reference fails it too, +0.47) |

The P0 F cell is a 30ep screen artifact, not a property of the rule: at 200ep the same rule
gives −2.650 (2.08x MDE, 3/3 seeds). This is the third measured case where a 30ep ordering
inverts at the formal budget.

## 5.6 Formal-budget results

`A_last | A_inc | P_w | F_last`, 200ep, three paired seeds. Both ladders (10 -> 30 -> 200, three
seeds per rung) are complete on both protocols.

**The acceptance baseline is the hyperparameter-matched official BiCyc** (the `hyperparameter-aligned
control` row: same trunk, protocol, budget, seeds, `lambda_bi = 2.95` aligned to the candidate). The
paper-default `lambda_bi = 5.0` row is kept as a reference point only — grading against it is easier and
was, briefly, a mistake this project made and withdrew (R137). The `paired Δ` column below is against
the *paper-default* run; the matched-baseline deltas are given underneath.

| protocol | arm | A_last | A_inc | P_w | F_last | paired Δ vs paper-default |
|---|---|---:|---:|---:|---:|---|
| P0 | official B0 (default λ_bi 5.0, n=5) | 52.066 | 64.464 | 66.854 | 14.788 | — |
| P0 | **hyperparameter-aligned official (λ_bi 2.95)** | 52.787 | 65.808 | 69.620 | 16.833 | — |
| P0 | frozen H6 reference | 53.317 | 66.026 | 67.607 | 14.290 | +1.433 / +1.535 / −0.623 |
| P0 | candidate (class-count onset, 20) | 53.147 | 65.655 | 65.410 | 12.263 | +1.263 / +1.164 / −2.650 |
| P3 | official B0 (default λ_bi 5.0) | 42.697 | 56.442 | 60.893 | 18.197 | — |
| P3 | **hyperparameter-aligned official (λ_bi 2.95)** | 43.157 | 57.966 | 64.920 | 21.763 | — |
| P3 | frozen H6 reference | 42.853 | 57.434 | 59.836 | 16.983 | +0.157 / +0.992 / −1.213 |
| P3 | candidate (class-count onset, 20) | 43.233 | 57.313 | 59.597 | 16.363 | +0.537 / +0.872 / −1.833 |

**Against the matched baseline the candidate does not pass either protocol** (paired Δ, MDE ratio,
seeds passing all three):

| protocol | candidate vs matched | ratio | seeds | reference vs matched |
|---|---|---|---|---|
| P0 | **+0.360 / −0.153 / −4.570** | 0.43× / 0.38× / 2.91× | 1/3 | +0.530 / +0.218 / −2.543 (passes) |
| P3 | **+0.077 / −0.653 / −5.400** | 0.07× / 2.00× / 1.99× | 0/3 | −0.303 / −0.532 / −4.780 (fails) |

`A_inc` is negative on both; `A_last` is below the three-seed threshold on both; only `F_last` clears.
The reason the matched baseline is hard is structural: it already carries the candidate's `lambda_bi` and
no transport constraint, so its incremental accuracy is higher by construction. Any claim of success has
to come from closing that, not from the reference column above.

The `paired Δ vs paper-default` column above is a reference only. For completeness, the
paper-default deltas are: candidate +1.263/+1.164/−2.650 (P0) and +0.537/+0.872/−1.833 (P3); frozen
reference +1.433/+1.535/−0.623 (P0) and +0.157/+0.992/−1.213 (P3); aligned official itself
+0.903/+1.317/+1.920 (P0) and +0.460/+1.524/+3.567 (P3). Two readings follow from them, and from the
matched-baseline rows above:

* the candidate's `P_w` is **below** both baselines on both protocols (65.410 vs 66.854 and 69.620;
  59.597 vs 60.893 and 64.920). It learns less *and* retains more; every forgetting claim has to be
  written with that beside it.
* the candidate trades 0.17 of `A_last` and 0.37 of `A_inc` against the frozen reference for 2.03 of
  forgetting, which is a better point on the same frontier, not a strictly dominant one. Stated as a
  trade, not as an improvement over H6.

**Strength per cell against the paper-default run** (paired t, df=2, MDE = 4.303·sd/√3), kept because
it shows what the candidate does to the published-budget baseline; the matched-baseline ratios are in the
table above and are the ones that decide the claim:

| cell | Δ | sd of Δ | MDE | ratio |
|---|---:|---:|---:|---:|
| P0 A_last | +1.263 | 0.295 | 0.734 | 1.72× |
| P0 A_inc | +1.164 | 0.234 | 0.582 | 2.00× |
| P0 F_last | −2.650 | 0.513 | 1.273 | 2.08× |
| P3 A_last | +0.537 | 0.261 | 0.648 | 0.83× |
| P3 A_inc | +0.872 | 0.170 | 0.423 | 2.06× |
| P3 F_last | −1.833 | 0.854 | 2.122 | 0.86× |

The component attribution therefore reproduces on the second protocol, and it is the point of the
four-arm design: on P0 the transport gives back 1.34 of `A_inc` to buy 4.57 of `F_last`; on P3 it gives
back 0.65 to buy 5.40. The loss weight supplies the accuracy, the transport supplies the retention, at
both chain lengths. And the candidate is the only arm on either protocol whose `P_w` is *below* the
baseline — the one row that cannot be explained by either component alone.

**Where that leaves the claim.** Against the matched baseline the candidate improves the `A_last` cell
on P3 relative to the frozen reference (−0.303 → +0.077) and the `F_last` cell on both protocols, but it
remains short on `A_inc` at both chain lengths (−0.153, −0.653). The change is therefore a real but
partial protocol-generalization: it fixes the direction on the cell that was impossible for the
reference and leaves the incremental-accuracy gap open. It does not support a success statement yet.

## 5.7 The remaining gap is a single term, and it is the transport — *deltas vs paper-default*

Per-task comparison against the official baseline at 200ep P0 separates the two arms that differ only
in the transport switch, so the difference between their profiles *is* the transport's contribution:

| task | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| control (no transport) ΔA | −2.93 | −0.37 | −1.07 | +1.00 | +0.50 | +1.20 | +1.33 | +1.97 | +3.97 | +3.43 |
| candidate (transport on) ΔA | +8.20 | +5.80 | +4.00 | +1.13 | +2.20 | +0.27 | −1.03 | −2.20 | −1.87 | −3.87 |
| **transport contribution** | **+11.13** | +6.17 | +5.07 | +0.13 | +1.70 | −0.93 | −2.37 | −4.17 | **−5.83** | **−7.30** |

The last task cannot be forgotten, so its −7.30 pp is pure plasticity cost: the transport is a
monotonically increasing trade along the chain, buying retention where few classes are stored and
paying it back in plasticity where many are. Two consequences that bound the claim:

* lowering the distillation weight is **not** the remedy — the control already sits at the same
  `lambda_bi` (2.95) and still learns the last two tasks 3.4–4.0 pp better than official;
* the deficit is **absent at 30ep**. At 30ep the same candidate is better on 9 of 10 tasks
  (including every late task) and worse on forgetting (+1.06). The plasticity cost, like the
  plasticity exchange in the frozen reference, only appears at the formal budget. Any screen that
  judged this candidate on its 30ep mean would have discarded it on a direction that reverses.

**Same-seed confirmation on P3.** The aligned control's P3 seed 2 finished, so the comparison no longer
has to cross seeds: same seed, same official baseline, only the transport switch differs. Task 0: the
transport is worth **+15.80 pp**; task 19: it costs **−13.00 pp**. The same two numbers on P0 are +11.13
and −7.30, so the trade scales with the number of stored classes, not with the protocol label. That is the
plastic-subspace saturation account, measured twice.

**On the longer protocol the same thing is larger, not different.** At P3 the transition sits at task 13
(not 6) and the final task is learned 11.13 pp worse than the baseline (−3.87 on P0); 13/20 tasks are
better on accuracy and 15/20 on forgetting. The deficit tracks the stored fraction at the end of the
chain (0.95 on P3 vs 0.90 on P0), which is the model's own prediction. One internal check worth stating:
task 0's `ΔA` and `ΔF` cancel exactly (+9.733 / −9.733), which is only possible if both arms' task-0 peak
is identical — as it must be, since the mechanism is inactive during task 0. That cancellation validates
the matrix extraction and the `F = peak − final` algebra on real data.

The mechanism that follows from this is a transport strength which decays with the stored fraction
of the label space, `P_eff = (1 − b·g(f)) I + b·g(f) P`, `f = n_old/(n_old+n_new)`, with `g` chosen so
that it releases the plastic subspace only as the stored class count approaches the feature rank
(`g = 1 − f³`, 0.875 at f=0.5 and 0.271 at f=0.9). It is under test; its pre-registered falsifier is
that tasks 7–9 do not move.

## 5.8 Honest limitations

1. Three seeds. Every claim carries its MDE; two cells (P3 `A_last` +0.157, P0 `F_last`
   −0.623) are below it and are stated as directional only.
2. Bit-reproducibility is empirical for this machine/driver/library set (R97).
3. Per-task: at P0 the late tasks 6–9 are *worse* than the baseline (−1.03, −2.20, −1.87,
   −3.87 pp) because they pay the transport's suppression cost with little remaining chain to
   repay it. §5.7 measures that cost and attributes it; the class-count onset does not fix it, and
   the decaying-strength mechanism that should is not yet decided at the formal budget. The mean
   criterion passes while the per-task criterion does not (6/10 on accuracy, 9/10 on forgetting,
   which is the ceiling since the last task cannot be forgotten). Both are reported.
