# R364 — QMC-GC Temporal-Cycle Joint Decision (QMC-GC-TCJD)

**Status:** Brain implementation prepared on `brain/r364-qmc-gc-temporal-cycle-jd`; no Executor validation, GPU run, or training run has started.  
**Base:** R363 QMC-GC-JD, including the Stage-0 repairs from Executor branch `executor/r363-stage0-fix` at `70e1a2e188d08959b7b326bc7f01e5a6dfc24667`.  
**Candidate:** `QMC-GC-TCJD`.  
**Core bet:** retain R363's full-class joint Mahalanobis objective, but (1) correct its negative-supervision imbalance using class-wise temporal positive-support state and (2) reapply the existing BiCyc A/D cycle during the post-backbone adapter refit, where R363 currently has no cycle constraint.

## 1. R363 result and decision

R363 passed Stage 0 after two implementation repairs and reached its registered 10ep seed-0 screen. It did **not** qualify for 30ep:

| Protocol | Metric | R363 | B0-H6WEIGHT | Delta | Gate |
|---|---|---:|---:|---:|---|
| P0 | A_last | 18.96 | 17.53 | +1.43 | PASS |
| P0 | A_inc | 30.641 | 30.094 | +0.547 | PASS |
| P0 | F_last | 9.23 | 10.24 | −1.01 | PASS |
| P0 | terminal positive tasks | 8/10 | — | — | PASS |
| P3 | A_last | 8.37 | 7.42 | +0.95 | PASS |
| P3 | A_inc | 21.138 | 20.947 | +0.190 | PASS |
| P3 | F_last | 14.08 | 12.78 | +1.30 | FAIL |
| P3 | terminal positive tasks | 12/20 | — | — | FAIL |

R363 is a genuine partial improvement over R362 in P3 (F_last 16.92→14.08; coverage 10/20→12/20), but it remains below the registered gate. Do not promote R363 or relax the acceptance criteria. No R363 30ep or 200ep run exists.

The reported P0 terminal task deltas include Task 6 +4.4pp and Task 9 +1.9pp. No claim about the exact P3 per-task failure pattern is made in this design; the R364 hypothesis is based on the verified aggregate forgetting/coverage failure and the structure of R363's loss.

## 2. Source-level opportunity

R363 adds a full old+new Mahalanobis CE to the QMC-GC adapter. Its query set contains eight old synthetic QMC queries per stored class and eight current real queries per current class. The ordinary CE therefore treats every class query equally.

However, the current real data stream is temporally asymmetric: a class receives real positive labels when it is current, then receives no real positive labels in later tasks. R363's synthetic old Gaussian queries remain useful positive decision constraints, but they are not new real observations of those classes. They should not erase the historical absence of real positive reinforcement when calibrating how strongly a class should suppress other classes as a negative logit.

A second source-level gap is in the adapter refit itself. The backbone training path `distill_bidirectional()` already uses both cycles:
- `A(D(z_new)) ≈ z_new`
- `D(A(z_old)) ≈ z_old`

The post-backbone `_adapt_unrouted_quadrature()` / `_adapt_routed()` stage warm-starts A and then refits it, but its base objective is primarily the paired `A(z_old) ≈ z_new` loss plus enabled adapter terms. R363 adds joint decision training there, but does not reapply the existing A/D cycle. Thus the final adapter optimization can move A away from the inverse relation that was learned in the backbone stage.

R364 closes these two gaps inside the same adapter-training stage. It introduces no new trainable module and does not replace the QMC-GC/H6 base.

## 3. Change A — temporal-adjusted joint decision loss

### 3.1 State and stream semantics

Maintain one scalar temporal positive-support state (Q_c) for each class in the current joint classifier bank. The order is the stored old-class Gaussian order followed by the sorted current class IDs.

Only real labels from the current adapter minibatch update (Q). The old QMC synthetic queries remain positive targets in the joint CE, but do **not** count as new real positive observations for the temporal state. This distinction is deliberate: the Gaussian samples are a memory regularizer, not new observations from the old class distribution.

At the first R364 adapter boundary, initialize the old-class state at the balanced steady state of the preceding class set. New classes are appended with (Q_c=0). Thereafter, (Q) is carried forward across task boundaries and updated from observed current labels only. No task ID, task-position schedule, class-age lookup, protocol flag, or future information is used.

### 3.2 TAL update and calibrated negative weight

Use the normalized-negative TAL recurrence with the fixed published CIFAR-100 setting:
[
lambda=0.995,qquad r=1,qquad Q_{max}=rac{lambda}{1-lambda}.
]
For the current real minibatch, let (p_c=n_c^+/B) be the positive-label fraction for class c. Let (w_c=(Q_c/Q_{max})^r). Update after computing the current batch loss:
[
Q_c^{k+1}
=
lambdaleft[
Q_c^k+p_c^k-
(1-p_c^k)rac{w_c^k}{C-1}
ight].
]
This is the normalized-negative Markov update from Temporal-Adjusted Loss; the implementation stores only Q, not the full label history.

For (r=1), the TAL frequency-alignment equation has the closed-form balanced solution:
[
rac{Q^*}{Q_{max}}=rac{1}{C+1},
qquad
alpha=rac{1}{Q^*/Q_{max}}=C+1.
]
Thus the negative logit weight is (alpha w_c). At the balanced fixed point, (alpha w_c=1) for every class, so the objective reduces exactly to vanilla CE. The coefficient is recalculated from the current seen-class count C; it is not tuned per protocol.

### 3.3 Joint loss

Let (s_{ic}=ell_c(z_i)/T) be R363's temperature-scaled official normalized-Mahalanobis score. For sample i with target y_i:
[
L_{mathrm{TCJD}}
=
rac{1}{M}sum_i
left[
logleft(
e^{s_{i y_i}}+
alphasum_{c
e y_i}w_c e^{s_{ic}}
ight)-s_{i y_i}
ight].
]
Only negative-class terms are reweighted; the true-class positive term is unchanged. Old classes with weak recent real positive reinforcement gradually exert less negative pressure on other queries, while newly reinforced classes retain stronger negative sensitivity. The old QMC queries still train their own class-positive decision term.

The temporal state update uses the real current minibatch labels, not the synthetic QMC query targets. This is the essential adaptation from TAL to R363's mixed real/synthetic support.

## 4. Change B — restore the bidirectional cycle during adapter refit

Use the existing trained `distiller_module` as (D_g), freeze its parameters, but keep its input Jacobian live. A remains the only trainable object.

For disjoint old Gaussian QMC query support (x_q^-) and current real query support (z_q^+), add:
[
L_{mathrm{cyc}}^{A}
=
left|D_g(A_g(x_q^-))-x_q^-ight|_{W_{mathrm{old}}}^{2}
+
left|A_g(D_g(z_q^+))-z_q^+ight|_{W_{mathrm{new}}}^{2}.
]
When the LEBT spectral cycle bases and weights are available, use the same `U_old/W_cyc` and `U_new/W_cyc_new` operators already used by the backbone cycle. Before router activation, use the original Euclidean BiCyc cycle geometry. The old cycle is evaluated on the disjoint QMC query slice, not the moment-estimation slice; the new cycle uses the balanced current real query bank.

The same existing `self.lambda_cycle` coefficient is used. No new cycle hyperparameter is introduced. The frozen D parameters receive no gradients, but gradients flow through D's input to A. The cycle term is added to the adapter's base loss before R363's base-priority gradient projection, so the 25% decision-gradient budget cannot cancel the combined paired-transport-plus-cycle descent direction.

This extends the existing BiCyc cycle to the final adapter refit; it does not invent another map or change the official evaluator.

## 5. Why these two changes belong together

- Temporal-adjusted negative supervision addresses *which class logits are allowed to suppress other classes* as real positive evidence becomes temporally stale.
- Adapter-stage cycle consistency addresses *whether the final old-to-new map remains mutually invertible* after the separate adapter refit.
- The first controls class-wise decision pressure; the second controls accumulated geometric distortion. They act on different failure modes of the same A_g update and are combined in one candidate rather than launched as a direction-switching sequence.
- A naive 50/50 old/new side loss is intentionally not added: it would increase the weight of current new-class queries and could intensify negative pressure on weak old classes. TAL changes the negative terms directly.

## 6. Literature

Ma and Zhu, **Temporal Imbalance of Positive and Negative Supervision in Class-Incremental Learning**, CVPR 2026, pp. 32299–32308. The paper models class-wise positive-supervision history with a decaying state and attenuates negative CE terms for classes with weak recent positive support. Its CIFAR-100 ablations support (lambda=0.995) and (r=1) as a reasonable fixed starting point; R364 does not run a hyperparameter sweep. The official implementation is public:
- Paper: https://openaccess.thecvf.com/content/CVPR2026/papers/Ma_Temporal_Imbalance_of_Positive_and_Negative_Supervision_in_Class-Incremental_Learning_CVPR_2026_paper.pdf
- Code: https://github.com/jingema99/TAL

The existing BiCyc bidirectional/cycle principle is not counted as a newly researched paper here; R364's novelty is applying that already-present constraint to the later H6 adapter-refit path where the current source does not apply it.

## 7. Implementation identity

Branch: `brain/r364-qmc-gc-temporal-cycle-jd`  
Base: `executor/r363-stage0-fix` at `70e1a2e188d08959b7b326bc7f01e5a6dfc24667`.  
Variant: `QMC-GC-TCJD`.  
QMC state: `qmc_gaussian_closure`.  
Baseline: official `B0-H6WEIGHT`, `lambda_bi=2.95`.

Changed files:
- `src/approach/h6_qmc_joint_decision.py`: TAL state/update/loss, balanced fixed-point calibration, bidirectional adapter cycle on old QMC and current real support.
- `src/approach/bicyc_lebt.py`: passes real current labels, frozen routed/unrouted D_g, and existing spectral cycle weights through both adapter paths; cycle enters the base loss before gradient projection.
- `src/approach/h6_invariant_ops.py`: two R364 flags.
- `src/approach/glia61/config.py`: `QMC-GC-TCJD` registration.
- `src/approach/pgq_state.py`: candidate-to-QMC mode registration.
- `fsccl74/run_h6_reset.py`: seed/diagnostic identity registration.
- `tests/test_h6_qmc_joint_decision.py`: TAL balanced fixed point equals CE; old Q decays/new Q grows under real stream exposure; Q carries forward when classes are appended; cycle gradients reach A but not frozen D.

R363's `QMC-GC-JD` flags remain unchanged and false for both R364-specific additions. R363 remains a separate historical candidate. No Executor branch has been modified by Brain.

## 8. Executor taskbook

### Stage 0 — correctness and identity (no training)

1. Checkout `brain/r364-qmc-gc-temporal-cycle-jd` at its exact current HEAD and require a clean worktree.
2. Run the focused suite:
   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_qmc_joint_decision.py' -v
   ```
3. Run the complete lightweight suite:
   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -v
   ```
4. Verify `QMC-GC-TCJD` resolves to QMC-GC state, joint decision on, temporal adjustment on, adapter cycle on, R362 loss off, `lambda_bi=2.95`, and unrelated candidate arms off.
5. Verify the temporal Q vector starts with the previous seen-class count, appends only new classes, survives task boundaries, and uses the current real batch labels mapped through `current.class_ids`. Confirm synthetic old QMC query targets do not update Q.
6. Verify the TAL balanced fixed point produces exactly vanilla CE (within fp32 tolerance), and verify old-class negative weights decay while newly observed classes gain negative sensitivity.
7. Verify D_g is the trained distiller, its parameters are frozen, and the input Jacobian remains live. Confirm both routed and unrouted paths apply the two cycle directions on the correct old/new support and use the existing spectral cycle weights when present.
8. Confirm the cycle loss is included in the base loss before the 25% JD gradient projection; no gradient reaches the backbone, stored Gaussian state, or D parameters.
9. Confirm R363 `QMC-GC-JD` still has both R364 flags off and retains its previous objective path.
10. Confirm the runtime manifest/config hash records `QMC-GC-TCJD`, QMC seed, `lambda_bi=2.95`, and all effective switches. No GPU training if any correctness or identity check fails.

### Stage 1 — 10ep screen

Only after Stage 0 passes:
- 10ep, seed 0, P0 and P3.
- Pair against exact protocol/budget/seed official B0-H6WEIGHT (`lambda_bi=2.95`); reuse exact existing baseline identities.
- Use `src/official_metrics.py` on the raw stage×task matrix.

Each protocol must independently pass all registered gates:
- (A_{last}(candidate)>A_{last}(B0))
- (A_{inc}(candidate)>A_{inc}(B0))
- (F_{last}(candidate)<F_{last}(B0))
- terminal positive-task coverage ≥70% (P0 ≥7/10; P3 ≥14/20), with strictly positive per-task terminal deltas.

If either protocol fails, stop and report. Do not tune (lambda), r, cycle weight, QMC node count, or any other parameter in this candidate.

### Stage 2 — 30ep

Only if both protocols pass Stage 1, run 30ep with seeds 0,1,2 on P0 and P3. Apply the registered three-aggregate-metric and 70% coverage rules independently to each protocol. No cross-protocol averaging.

### Stage 3 — 200ep

Not authorized. Only after both protocols pass Stage 2 may Executor return results to Research Brain for explicit authorization. No automatic 200ep.

## 9. Falsification

R364 is falsified as a protocol-generalization candidate if either P0 or P3 fails any registered Stage-1 gate, or if either protocol fails its Stage-2 gate. A positive P0 result cannot compensate for P3 failure. If it passes, proceed under the existing ladder; attribution and ablation come only after a performance-positive candidate exists.
