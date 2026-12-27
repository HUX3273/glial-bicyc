# Long-horizon acquisition vs backward transfer: C074 / R371 / C008

Date: 2026-12-27

Status: retrospective matrix analysis complete; feature-vs-readout causal localization is **not identifiable from the currently archived accuracy matrices**. This report separates what the matrices establish from what requires checkpoint-level instrumentation.

## Executive result

The three candidates share a two-process failure pattern in P3:

1. **Immediate acquisition deteriorates with task index.** C074's supplied paired values show a large, persistent immediate-accuracy deficit from T11 onward. R371's archived candidate-vs-B0 matrices show the same: mean immediate deltas are approximately -6 to -22 pp across T11-T20.
2. **Later training is often less harmful to the candidate than to B0, and sometimes improves the candidate's own accuracy.** These are distinct effects. R371's P3 candidate has a positive *relative post-training retention advantage* on T1-T19, even though its immediate acquisition is badly behind B0. C074's supplied forgetting deltas show the same broad separation. C008 has reproducible absolute post-training increases on T15-T19 in both seeds.

Therefore the most defensible working diagnosis is **late-task plasticity/acquisition collapse coexisting with a relative backward-transfer/retention advantage**. Calling the whole phenomenon "forgetting" loses the central asymmetry.

The matrices do **not** identify whether backward improvement is caused by feature representation changes, the Bayes readout state, or their interaction. No feature tensors, frozen readout snapshots, per-class Gaussian states, or cross-evaluation counterfactuals are included in these matrix artifacts.

## Definitions and decomposition

For candidate C and baseline B, task t, seed s:

- Immediate accuracy: I_C(s,t) = M_C[t,t].
- Terminal accuracy: T_C(s,t) = M_C[K,t].
- Candidate's own post-task change: P_C(s,t) = T_C(s,t) - I_C(s,t).
- Baseline's own post-task change: P_B(s,t) = T_B(s,t) - I_B(s,t).
- Relative post-training advantage: R(s,t) = P_C(s,t) - P_B(s,t).

The identity is:

  terminal delta = immediate delta + relative post-training advantage

where immediate delta = I_C - I_B and terminal delta = T_C - T_B.

R > 0 means the candidate suffers less subsequent decline (or obtains more subsequent improvement) than B0. It does **not** necessarily mean the candidate's own accuracy increased. A candidate can have R > 0 while P_C remains strongly negative.

For C074, the supplied per-task forgetting differences use the convention B0 forgetting minus candidate forgetting, so they directly represent R when forgetting is defined as immediate minus terminal and no intermediate peak correction is involved. For R371, R was calculated directly from the paired full matrices. C008's archived result contains candidate matrices and terminal deltas but not paired B0 stage matrices in the same per-seed record; its absolute P_C can be computed, but a fully paired R cannot be reconstructed from that file alone.

## C074: user-supplied 200ep results

Evidence source: complete per-task immediate/terminal/forgetting tables supplied in the conversation. The C074 raw JSON/matrix and run manifest were not found in the inspected GitHub refs during this analysis, so these numbers are treated as user-supplied evidence, not independently re-read artifacts.

### P3 immediate acquisition

From T11 through T19, immediate candidate-minus-B0 differences are negative in both seeds for every task. The deficit is large, generally around -10 to -23 pp. Examples:
- T11: -15.2 / -20.2 pp
- T15: -16.4 / -16.8 pp
- T17: -15.6 / -23.0 pp
- T18: -22.4 / -23.0 pp
- T19: -15.6 / -19.8 pp

This is an acquisition failure at the moment the task is learned, not a later forgetting-only failure.

### P3 own post-task change

Terminal minus immediate for C074:
- T15: +4.6 / +4.6 pp
- T16: +12.2 / +2.2 pp
- T17: +1.0 / +3.2 pp
- T18: +11.8 / +8.6 pp
- T19: 0 / 0 pp (last task; no subsequent tasks)

The positive change on T15-T18 is seed-consistent. T11-T14 instead decline after acquisition. Thus C074 has task-selective backward improvement, not a uniform post-task recovery.

The supplied P3 forgetting advantages (B0 forgetting minus C074 forgetting) are positive on many tasks, including T11-T14 and T16-T18. This indicates a relative post-training advantage even where C074's own accuracy still declines. The particularly large T15-T18 own increases are a stronger, separate observation.

### P0

The immediate acquisition deficit is less severe than P3, but the late-task pattern remains:
- T7 immediate deficits: -5.7 / -5.7 pp.
- T8: -4.2 / -7.7 pp.
- T9: -4.4 / -4.0 pp.
- T9 has no later recovery because it is the final task.
- Terminal weakness at T7/T9 is therefore not adequately described as ordinary forgetting.

C074 also shows fixed task-local terminal deficits at T7 and T9, with T8 mixed by seed. This suggests both an acquisition problem and a task-specific subsequent-interference problem in P0.

## R371 SGCP: paired full-matrix decomposition

Source: `research/r371_forensics/outputs/results_200ep.json` on branch `ar/base`. This artifact contains candidate and B0 matrices for each seed, enabling exact decomposition.

### P3: immediate deficit, followed by broad relative retention advantage

Mean candidate-minus-B0 immediate deltas across seeds 0/1/2, T1-T20 (pp):

`[0.00, +0.27, +0.20, -0.93, +0.20, -4.33, -9.47, -2.67, -5.33, -6.60, -6.13, -14.40, -11.73, -15.73, -10.07, -14.33, -18.27, -21.53, -21.67, -15.20]`

Mean terminal deltas:

`[+14.67, +9.27, +6.80, +7.73, +8.27, +1.27, +2.40, +0.60, +5.33, +3.20, -3.80, -6.00, +1.60, -3.80, -1.40, -4.00, -7.47, -16.53, -7.33, -15.20]`

Mean relative post-training advantage R:

`[+14.67, +9.00, +6.60, +8.67, +8.07, +5.60, +11.87, +3.27, +10.67, +9.80, +2.33, +8.40, +13.33, +11.93, +8.67, +10.33, +10.80, +5.00, +14.33, 0.00]`

The decisive point is that R is positive on every task that has a subsequent training interval (T1-T19), while immediate acquisition becomes severely negative in the later tasks. For T17-T19, the candidate's own post-task changes are +9.27, +0.27, +9.07 pp on average, while B0 changes are -1.53, -4.73, -5.27 pp. This is direct evidence for candidate-specific backward improvement on T17/T19 and reduced subsequent damage on T18.

This is a much sharper interpretation than "R371 forgets less": it has an acquisition deficit that worsens late, plus a post-task dynamic that is substantially more favorable than B0.

### P0

Mean immediate deltas:

`[0.00, -0.43, -0.70, -0.43, +0.13, -3.40, -3.33, -5.63, -7.87, -3.50]`

Mean terminal deltas:

`[+0.83, -2.07, +0.90, -1.17, +1.93, +0.80, +0.27, -7.17, -3.30, -3.50]`

Mean relative post-training advantage R:

`[+0.83, -1.63, +1.60, -0.73, +1.80, +4.20, +3.60, -1.53, +4.57, 0.00]`

P0 is not the same broad pattern as P3. Immediate acquisition is already weak around T6-T10, but relative post-training advantage is mixed; T8 remains a clear negative case. This protocol dependence matters: the backward-improvement signature is much more systematic in P3.

## C008 H6-AR: candidate-only post-task dynamics

Source: `research/h6_autoresearch/candidates/C008/200ep/result.json` on branch `autoresearch-evidence`. This file contains the full candidate stage-by-task matrices, but its per-seed entries do not contain the B0 stage-by-task matrix; the stored `terminal_deltas` are not enough to reconstruct B0's immediate diagonal. Thus this section reports candidate own post-task changes only, not paired R.

P3 candidate mean terminal-minus-immediate changes across seeds 0/1:

`[-32.10, -47.70, -42.30, -20.80, -23.50, -21.20, -10.30, -25.20, -13.70, -15.90, -16.70, -5.50, -1.70, -5.30, +1.60, +3.20, +7.30, +5.80, +9.30, 0.00]`

The late-task pattern is consistent across seeds:
- T16: +3.2 / +3.2 pp
- T17: +10.8 / +3.8 pp
- T18: +2.4 / +9.2 pp
- T19: +9.2 / +9.4 pp
- T20: 0 / 0 pp

C008 therefore independently confirms that late-task accuracy can rise during subsequent task training, but without paired B0 intermediate matrices it cannot quantify how much of this is candidate-specific backward transfer rather than the baseline's own post-task trajectory.

P0 candidate own post-task changes are mostly negative, with only T9 showing a small mean positive change (+0.3 pp). This again makes the P3 effect protocol-specific.

## Cross-algorithm synthesis

| Candidate | Protocol | Late immediate acquisition | Candidate own post-task increase | Paired relative post-task advantage |
|---|---|---|---|---|
| C074 | P0 | Local deficits T7-T9 | Not a broad pattern | User-supplied forgetting deltas; task-dependent |
| C074 | P3 | Severe T11-T19 deficits | T15-T18, both seeds positive | User-supplied forgetting deltas mostly positive |
| R371 | P0 | T6-T10 increasingly weak | Only isolated increase | Mixed; T8 negative |
| R371 | P3 | T11-T20 increasingly weak | T17 and T19, all seeds positive; T18 small/mixed | Positive T1-T19 |
| C008 | P0 | Full candidate matrix shows late decline | Essentially absent | Not reconstructable from archived per-seed record |
| C008 | P3 | Candidate matrix has very weak late diagonal | T16-T19, both seeds positive | Not reconstructable from archived per-seed record |

**Cross-algorithm finding:** P3 exposes a repeatable split between poor late immediate acquisition and favorable later-task dynamics. C074 makes the own-accuracy recovery especially visible; R371 proves the relative post-training advantage against paired B0 matrices; C008 independently repeats the candidate-own recovery pattern.

## What can and cannot be inferred about feature representation vs readout

### What is supported

The observed improvement occurs after the task's own training stage. It is therefore a *cross-task temporal effect* in the complete learner. Since the BiCyc/H6 classifier uses evolving feature and stored Gaussian/readout state, either side—or their interaction—can change the task's predictions.

R371's P3 decomposition rules out a simplistic "candidate just forgets less at every stage" explanation: the immediate deficit and post-task advantage have different task-index profiles.

### What is not identified

Accuracy matrices alone cannot tell whether a later accuracy increase is caused by:
- a feature extractor change that makes old task examples more separable;
- changes to stored class means/covariances/precision or score normalization;
- changes to APG/readout alignment or feature projection;
- interactions, e.g. representation drift that happens to align with the evolving Gaussian readout.

In particular, the fact that C074 has lower F_last does not prove a readout-only mechanism. F_last is a scalar summary of the accuracy trajectory, not a decomposition of model state.

The C008 config lineage identifies H6-AR as a composition including QMC-GC and C003-style spectral routing with native APG enabled, but this still does not establish which component caused any observed backward improvement.

## Decisive feature/readout counterfactual

The next experiment should be an **offline checkpoint-cross evaluation**, not another algorithm candidate.

For selected tasks (P3 T11-T19; specifically T15-T18 for C074, T17/T19 for R371, T16-T19 for C008), save or recover:
- `F_t`: feature extractor/backbone state immediately after task t;
- `F_T`: final feature extractor state after task T;
- `R_t`: the complete task-t evaluation/readout state immediately after task t, including class means, covariances/precisions, normalization/temperature, and any APG-induced transform actually used by official eval;
- `R_T`: the same state at final training.

Evaluate the *same fixed task-t test examples* in a 2×2 factorial:

| Feature state | Readout state | Meaning |
|---|---|---|
| F_t | R_t | Immediate checkpoint reference |
| F_T | R_t | Feature-only change under frozen immediate readout |
| F_t | R_T | Readout-only change under frozen immediate features |
| F_T | R_T | Actual final checkpoint |

Use logits/margins and per-example predictions, not only accuracy. For a Bayes Gaussian readout, the readout snapshot must include all stored means/covariances/precision and normalization constants, not just classifier weights. If APG changes the feature transform used by eval, record that transform separately and include a fifth controlled swap or fold it explicitly into the feature side—never silently classify it as a readout change.

A symmetric factorial decomposition can quantify:
- feature main effect: average of the two feature swaps;
- readout main effect: average of the two readout swaps;
- interaction: whether the joint F_T/R_T gain exceeds the sum of isolated swaps.

This is the minimum counterfactual that can distinguish representation improvement from readout-state improvement without training a new model.

### Controls

1. Run identical cross-evaluation on paired B0 checkpoints at the same task boundaries.
2. Verify exact test-set identity, class order, normalization, and evaluation implementation.
3. Include a frozen-feature / refreshed-readout control and frozen-readout / refreshed-feature control.
4. Report per-task and per-seed effects, including logit margin and calibration, not only accuracy.
5. If old checkpoints are unavailable, do not infer the answer from final checkpoints. Add lightweight checkpoint snapshots to a future diagnostic run; this is an instrumentation run, not an algorithm promotion experiment.

## Interpretation for algorithm development

Do not respond to this finding by increasing a generic anti-forgetting coefficient. The evidence points first to **late-task acquisition/plasticity loss**: immediate task performance is already poor before any subsequent-task interference can occur.

The next algorithmic target should be to restore late-task immediate acquisition while preserving the P3 relative post-task advantage. That is a constrained two-objective problem:
- improve I_C - I_B for late tasks;
- do not destroy R = (T_C-I_C) - (T_B-I_B).

Only after the cross-evaluation identifies whether the recovery comes mainly from F, R, or their interaction should the next H6-internal modification be chosen.

## Provenance and limits

- R371 full matrices: `research/r371_forensics/outputs/results_200ep.json`, branch `ar/base`.
- C008 full candidate matrices: `research/h6_autoresearch/candidates/C008/200ep/result.json`, branch `autoresearch-evidence`.
- C074: all numeric tables used here were supplied in the conversation. The expected C074 200ep artifact was not found at the inspected paths/refs; its raw matrices, manifest, and checkpoint availability remain unverified in GitHub.
- Baselines for C008/R371 are the archived B0-H6WEIGHT controls, not silently relabelled as official B0.
- This is retrospective analysis only. No training run was launched and no production Worker/Executor configuration was changed.
