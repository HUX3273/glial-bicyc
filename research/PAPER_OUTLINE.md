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
practice hides the dominant design variable, and that fixing it is enough to turn a
fragile result into a protocol-general one. Using a Gaussian-transport method (LEBT + APG
on a BiCyc trunk), re-implemented and re-audited at the published budget, we report four
observations on two pre-registered protocols (T10, T20) with three paired seeds and one
shared evaluator.

(1) **The protocol dependence was an index artefact, and replacing the index removes it.**
The method activates its transport at an absolute task index (t = 5), which protects 50
classes in T10 and 25 in T20 — the same number meaning a different thing. Replacing that
trigger with a class-count rule (activate once 20 class engrams exist) gives a candidate
whose three protocol means all strictly beat the protocol-matched official baseline on
**both** protocols: T10 `A_last` +1.263, `A_inc` +1.164, `F_last` −2.650; T20 +0.537,
+0.872, −1.833, with every metric moving the right way on 3/3 seeds on each protocol and
both budget ladders complete. On T20 the `A_last` margin is 3.4x the frozen reference's
(+0.537 vs +0.157) — the cell that was previously too thin to claim.

(2) **The standard criterion is two-dimensional.** Because the published forgetting
definition takes its maximum over a range that includes the final stage, the positive-part
truncation is never active and `F_last = P_w - A_last` exactly, where `P_w` is the
class-weighted mean peak accuracy (verified to 1e-14 on all audited matrices). We report
`P_w` in every table, and we mark that our candidate's `P_w` is *below* the baseline on
both protocols: it learns less overall and retains more, which is a different claim from
"better" and has to be stated.

(3) **The mechanism's contribution is attributable, on both protocols.** A control that
changes only the bidirectional-loss weight recovers most of the accuracy but *increases*
forgetting (T10 +1.92, T20 +3.57); the transport converts that into a forgetting reduction
at a small accuracy cost (T10 −4.57 `F` for 1.34 `A_inc`; T20 −5.40 for 0.65). Accuracy
comes from the loss weight, retention from the transport, at both chain lengths.

(4) **What still fails is now a measurable term, not a mystery.** Per task the criterion
is not met (6/10 tasks better on T10, 13/20 on T20). The deficit sits on the late tasks —
which are *learned* worse, not forgotten more — and a same-seed comparison against the
transport-off control measures it: the transport is worth +15.8 pp on task 0 of T20 and
costs −13.0 pp on task 19, a trade that scales with the stored fraction of the label space
(+11.1/−7.3 on T10). We close with the mechanism this implies — a transport strength
decaying with that fraction, so the plastic subspace is released as the stored class count
approaches the feature rank — stated together with its falsifier.

---

## Contributions (each mapped to an artifact)

| # | Contribution | Evidence | Grade |
|---|---|---|---|
| 1 | A protocol-agnostic activation rule (20 stored class engrams) that makes all three means strictly better than the protocol-matched official baseline on **both** pre-registered protocols, 3/3 seeds, ladder 10->30->200 complete | `final_verdict.py` P0/P3 PASS; `research/audits/FINAL_AUDIT.md`; R128, R136 | A on the P0 cells and P3 `A_inc`; B on P3 `A_last` (0.83x MDE) and P3 `F_last` (0.86x MDE) |
| 2 | `F_last = P_w - A_last` exactly; the criterion is two-dimensional and the candidate's `P_w` is *below* baseline on both protocols | R93 (1e-14 on 9 matrices); 5.6 table | A (algebraic) + A (measured) |
| 3 | Component attribution reproduced on two chain lengths: loss weight buys accuracy, transport buys retention | R70s3, R135 four-arm tables on P0 and P3 | A |
| 4 | The remaining per-task deficit is one term and is measured: same-seed transport contribution +15.8 pp on task 0 vs −13.0 pp on task 19 of T20, scaling with the stored fraction | R123, R132 | A (measured on 1 seed, same-seed design); B for the scaling law (two points) |
| 5 | A falsified prediction recorded against the authors' own extrapolation (the P0 `A_last` cost was expected to flip T20 negative; measured +0.537) | R128 | A (falsification) |
| 6 | Two falsified index-free activation rules and the conditioning measurement that explains why; a working one found later | R91, R92, R95, R96, R128 | A (falsifications) |
| 7 | Measurement-side defects found and corrected in the inherited toolchain (diagonal-mean as `A_inc`; official 200ep baseline unreadable from the batch artefact; duplicate attempts inflating a mean) | Gate 0, R121, R127 | A |

---

## Section plan

1. **Introduction** — single-protocol validation is the norm; restate the two-dimensional
   criterion; state the headline: one schedule fix turns a sub-threshold T20 result into a
   two-protocol pass.
2. **Preliminaries and audit** — official metric definition with the truncation result; the
   identity `F_last = P_w - A_last`; the evaluator contract; what had to be repaired in the
   inherited evaluation path.
3. **Protocols and controls** — T10 / T20 from one canonical class order (sha256 recorded);
   protocol-matched baselines; the four-arm design (official, weight-only control, frozen
   reference, candidate) and why the control's `lambda_bi` matches.
4. **Results at the formal budget** — the five-arm tables on both protocols, per-seed values,
   SDs, MDE ratios, paired differences, `P_w`; the ladder and the audit that certifies it.
5. **Why the protocols differed, and why the fix works** — protected fraction; the index
   artefact; the class-count rule; the falsified alternatives and the conditioning measurement.
6. **What remains: the transport's graded trade** — per-task tables on both protocols, the
   task-0/penultimate-task identity check, the same-seed control comparison, and the
   decaying-strength mechanism with its falsifier (an open test, not a claim).
7. **Limitations** — three seeds; one dataset; two sub-threshold cells; `P_w` below baseline;
   per-task criterion unmet.

---

## Reviewer objections and prepared answers

| Objection | Answer (artifact) |
|---|---|
| "Your F improvement is noise." | On the candidate it is 2.08x MDE on T10 and 0.86x on T20 with 3/3 favourable seeds on each; we state the T20 cell as directional and never claim more. |
| "`F_last` rewards learning less." | Exactly - and we prove it is the gap (R93), report `P_w`, and show our method's `A_last` is *not* lower on either protocol. |
| "The control arm already gets most of the accuracy." | Yes, and it loses forgetting in 3/3 seeds on both protocols (+1.92, +3.57). The candidate is the only arm whose `P_w` is below baseline, so it is not the control plus noise. |
| "T20 improvement is because T20 is easier." | The baseline is protocol-matched and re-run by us on the same class order and budget; the contrast is a *paired* difference against that baseline. |
| "Two failed candidates means the method is not understood." | Two rules were falsified and a third (class-count) succeeded; Section 5 gives the conditioning measurement that separates them, and the failures remove the confounds from the main claim. |
| "Only three seeds." | We report the minimum detectable effect for every claim and mark everything below it as directional. |

---

## What is still missing before submission

1. **C31 at 200ep.** The decaying-strength mechanism (transport blend x g(f), `cube`) is
   implemented, passes its 10ep stage as a null exactly as predicted, and is running its 30ep
   rung. If P0's late tasks move at 200ep it becomes the second methodological proposal and a
   per-task claim becomes available; if they do not, the paper states the deficit as measured
   and unexplained-in-effect. Either outcome is reportable because the falsifier was written
   first (R133).
2. **A third protocol** would test the stored-fraction scaling at a second K. Note it must be
   pre-registered; the earlier T5 (P4) was withdrawn precisely because it was not (R109).
3. **Repetition of the official baseline** beyond the paired seeds to separate seed spread from
   run-to-run noise. Bit-reproducibility (R97) already implies zero run-to-run noise for this
   pipeline, which is why the MDE is the right threshold.
4. **Figures**: (a) the frontier: `d_peak` vs `d_forg` for the four arms at both budgets;
   (b) per-task margin bars with the activation point and the transport contribution overlaid;
   (c) the transport's cost as a function of the stored fraction, from the four measured
   endpoints (+11.1/-7.3 on T10, +15.8/-13.0 on T20).
