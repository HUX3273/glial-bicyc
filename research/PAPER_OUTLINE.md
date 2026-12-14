# Paper outline — protocol-generalization of transport-based exemplar-free CIL

**Working title.** *What a task index buys: how the activation schedule, not the
transport, controls protocol dependence in exemplar-free class-incremental learning.*

Alternative, if an empirical-systems framing fits the venue better:
*The gap, not the forgetting: a two-dimensional reading of the standard continual-learning
criterion, with a protocol-matched re-evaluation of transport-based exemplar-free CIL.*

---

## Abstract (draft, numbers final)

Exemplar-free class-incremental methods are usually validated on a single protocol
(10 tasks x 10 classes) against a baseline run under the same protocol. We show that this
practice hides the dominant design variable. Using a Gaussian-transport method (LEBT +
APG on a BiCyc trunk) re-implemented and re-audited at the published budget, we make
three observations on two pre-registered protocols (T10, T20) with three paired seeds and
one shared evaluator.

(1) **The activation schedule, not the transport, sets the protocol dependence.** The
method activates its transport at an absolute task index. In T10 that index protects 50
classes and the forgetting advantage over the protocol-matched official baseline is
0.62 pp, below the three-seed detection threshold; in T20 the same index protects 25
classes and the advantage is 1.21 pp, statistically resolvable, while the average
incremental accuracy gain is 1.00 pp (5.4x the detection threshold) on *both* protocols.
The apparent fragility of the method on T10 is an artefact of how few tasks the metric can
observe: the forgetting margin scales with the protectable fraction (K - onset)/K
(50% vs 75%).

(2) **The standard criterion is two-dimensional.** Because the published forgetting
definition takes its maximum over a range that includes the final stage, the positive-part
truncation is never active and `F_last = P_w - A_last` exactly, where `P_w` is the
class-weighted mean peak accuracy (verified to 1e-14 on all nine audited matrices).
"Higher accuracy and lower forgetting" therefore means "a smaller peak-to-final gap",
which is attainable by learning less. We report `P_w` with every table so the trade-off
is auditable, and we give the per-task identity that decomposes any margin into peak
learning and gap reduction.

(3) **The mechanism's contribution is gap compression, and it is attributable.** A
same-architecture control arm that changes only the bidirectional-loss weight recovers
63% of the final-accuracy margin and 86% of the incremental-accuracy margin, but *increases*
forgetting in 3/3 seeds; the full method converts that into a forgetting reduction. A
per-task decomposition shows 97% of the final-accuracy margin at T10 comes from tasks
learned *before* activation, which is the direct consequence of the schedule.

We then test two protocol-agnostic replacements for the absolute index (activate at the
earliest mathematically defined point; activate at a fixed number of protected classes).
Both are falsified at the screening budget, and we report the failure with the measurement
that kills them: transport quality depends on per-class statistical conditioning, not on
class count or total energy. The paper therefore contributes a diagnostic framework, a
corrected reading of the standard criterion, and a two-protocol formal verification -
not a new module.

---

## Contributions (each mapped to an artifact)

| # | Contribution | Evidence | Grade |
|---|---|---|---|
| 1 | Two-protocol formal verification at 200ep x 3 paired seeds: all three means strictly better on both protocols | R94 table; 14 run directories; one evaluator | A (means), B on the two sub-threshold cells |
| 2 | `F_last = P_w - A_last` exactly; criterion is 2-D | R93; verified 1e-14 on 9 matrices | A (algebraic) |
| 3 | Component attribution: loss weight vs transport, with 3/3 seed consistency | R70s3 control arm | A |
| 4 | Protected-fraction law: F-margin sensitivity ∝ (K - onset)/K | R86 (30ep), R94 (200ep) | A for the ordering, C for the formula |
| 5 | Per-task accounting: 97% of the T10 margin from pre-activation tasks; transport inert on 7/10 tasks | R88, R89 | A (measured), C (attribution) |
| 6 | Two falsified index-free activation rules + the conditioning measurement that explains why | R91, R92, R95, R96 | A (falsifications) |
| 7 | Measurement-side defects found and corrected in the inherited toolchain (diagonal-mean reported as A_inc; unreproducible run hash; overwritten identity files) | R85b, Gate 0 | A |

---

## Section plan

1. **Introduction** — single-protocol validation is the norm; the criterion's two
   dimensions; tease the protected-fraction law.
2. **Preliminaries and audit** — official metric definition, restated with the truncation
   result; the identity `F_last = P_w - A_last`; the evaluator contract; what we had to
   repair in the inherited evaluation path (diagonal mean mislabelled as `A_inc`, which
   inflated the reported incremental accuracy by 1.57 pp on one arm and 2.39 pp on the
   other).
3. **Protocols and controls** — T10 / T20 from one canonical class order (sha256 recorded);
   protocol-matched baselines; the 2x2 factorial (loss weight x transport) with three of
   four cells measured.
4. **Results at the formal budget** — the R94 table with per-seed values, SDs, MDEs and
   paired differences; the peak column; the per-task decomposition; the T10/T20 contrast.
5. **Why the protocols differ** — protected fraction; the inertness measurement; the
   onset-dose accounting; the conditioning measurement that explains both failed rules.
6. **The criterion** — the two-dimensional reading; the "learn less" failure mode; a
   recommended reporting standard (A_last, A_inc, P_w, per-task gaps).
7. **Limitations** — three seeds; one dataset; the two sub-threshold cells; no positive
   candidate.

---

## Reviewer objections and prepared answers

| Objection | Answer (artifact) |
|---|---|
| "Your F improvement is noise." | Correct at T10 (0.30x MDE) and we say so. At T20 it is 1.18x MDE with 3/3 favourable seeds (R94). We never claim more than that. |
| "`F_last` rewards learning less." | Exactly - and we prove it is the gap (R93), report `P_w`, and show our method's `A_last` is *not* lower on either protocol. |
| "The control arm already gets most of the accuracy." | Yes: 63% / 86% (R70s3). It also loses forgetting in 3/3 seeds, which is why the full method is needed for the three-metric criterion. |
| "T20 improvement is because T20 is easier." | The baseline is protocol-matched and re-run by us on the same class order and budget; the contrast is a *paired* difference against that baseline. |
| "Two failed candidates means the method is not understood." | Section 5 explains why both fail with the conditioning measurement, and the failures remove two plausible confounds from the main claim. |
| "Only three seeds." | We report the minimum detectable effect for every claim and mark everything below it as directional. |

---

## What is still missing before submission

1. **A positive candidate is optional but strengthens the paper.** All four tested
   candidates failed; the current contribution is analysis + verification. If C22 (fixed
   readout coverage) moves F at 30ep, it becomes the one methodological proposal and needs
   200ep x 3 seeds on both protocols.
2. **A third protocol** would test the protected-fraction law at a second K. Cheap version:
   T5 (5 tasks x 20 classes) at 30ep, one seed, to check the ordering predicted by
   (K - onset)/K.
3. **Repetition of the official baseline** beyond the paired seeds, to separate seed
   spread from run-to-run noise. Three extra baseline runs at 200ep on one protocol would
   let the MDE be replaced by an empirical noise floor.
4. **Figures**: (a) the frontier: `d_peak` vs `d_forg` scatter for baseline, control and
   method at both budgets; (b) per-task margin bars with the activation point marked;
   (c) the conditioning trajectory `tr(Sigma_old)/n_old` for both protocols overlaid with
   the tested onset rules.
