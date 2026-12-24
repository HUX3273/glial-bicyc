# H6 Research Knowledge (accumulated, append-only increments)

This document records scientific knowledge, not raw experimental data.  Every
claim must distinguish verified fact, derivation, experimental observation,
hypothesis and unresolved question.  Raw matrices remain on
`autoresearch-evidence`.

## Baseline knowledge (from frozen historical candidates C001-C005)

### Verified experimental facts (historical policies, do not relabel)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed
  30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003,
  F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372,
  F_last +0.095 (coverage 13/20).  Affine anchor re-parameterization did not
  produce protocol-general long-horizon gains.
- C005 (A-map continuity / momentum-carry family, v2 policy, historical 2-seed):
  10ep PASSED (P0/P3 all six mean deltas positive, coverage 7/10 and 15/20);
  30ep FAILED confirmation: P0 mean A_last -0.290, A_inc +0.022, F_last -0.590,
  coverage 4/10 (0.40 < 0.50); P3 mean A_last +0.960, A_inc +0.358,
  F_last +0.035, coverage 13/20.  Lesson: short-horizon screening gain did not
  survive 30ep; P0 long-horizon degradation and terminal coverage loss are the
  bottleneck, not P3.
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6
  positive and no catastrophic metric threshold, but P0 coverage 50% exactly;
  demonstrates coverage/terminal stability is a recurring failure axis.
- C005 mechanism telemetry: momentum-carry counters were non-zero on all cells
  (restored buffers / optimizer steps), so activation alone is not sufficient
  evidence of benefit.

### Falsified or unsupported hypotheses
- "Re-parameterizing affine support anchors repeatedly" is not a path to
  protocol-general improvement (C001-C004).
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005).

### Unresolved scientific questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and
  F_last without terminal coverage collapse?
- How to measure composition error of Gaussian transport chains directly
  (optimizer continuity vs transport composition vs expressive basis)?
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap,
  long-horizon update-direction drift)?

### Directions worth pursuing
- A: boundary-local A-map optimizer continuity (beyond C005 carry).
- C: composition-aware Gaussian transport and moment-closure error control.
- D: discriminative LEBT/LEBT basis geometry.
- E: APG long-horizon diagnostics/interaction.
- B: affine support-extrapolation anchoring (lowest priority; family largely
  exhausted unless a materially new argument appears).

### Do not repeat
- Do not repeat plain affine anchor re-parameterization without new mechanism.
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere.
- Do not describe single-seed screening as cross-seed robustness.

## Research Brain historical synthesis (R338–R376; curated prompt-priority layer)

This section distills the earlier Brain/Executor research line into reusable priors. It is deliberately placed BEFORE the append-only candidate log because `research_memory.load_memory()` truncates each file at 24,000 characters. The full reports and raw evidence remain in their original Git branches; this is an index and decision memory, not a replacement for them.

### Foundation and what is actually established

- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive short-budget signal; no formal QMC convergence guarantee was established. Do not revive PGQ persistence or claim a theorem for the finite whitened Sobol design. See `research/R344_QMC_GC_DETERMINISTIC_TRANSPORT_CANDIDATE.md`.
- **R368 clean foundation:** QMC-GC + C003 class-centre discriminative LEBT basis + native H6 APG ON, registered as H6-AR. It is the clean source identity; do not silently substitute SGCP/ODGP/SBGCP/C019 trees or infer source identity from a PR title. Its 10ep signal was mixed: P0 A_last/A_inc/F_last deltas +1.330/+0.372/+1.290, coverage 8/10; P3 +1.420/+0.856/−0.230, coverage 12/20. It is a base for further research, not an accepted protocol-general solution. See `research/h6_autoresearch/BASE_FOUNDATION_AUDIT.md`.
- **R358 is descriptive forensic evidence, not causal proof.** At 30ep, P0 had 9 boundaries ×255 A-map steps (2,295 total), P3 19×120 (2,280); transport operations were 450 vs 950 and APG routed batches 2,040 vs 3,360. Similar total A optimization with different segmentation suggests boundary composition/reset effects deserve testing, but counts alone do not identify the cause. Never present this correlation as proof that optimizer reset, transport, or APG caused the protocol gap.
- **Long-horizon framing:** H6 repeatedly composes boundary operators over state: A-map update, Gaussian pushforward/moment closure, LEBT routing geometry and APG readout refresh. A locally good fit on current-task pairs does not guarantee a good map on old-Gaussian support; accumulated operator/composition error and fit/apply support mismatch are central hypotheses. Every candidate should predict at least one measurable long-horizon composition observable and report task-level terminal deltas, not only aggregate means. See `research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md`.

### Historical candidate outcomes that constrain new design

- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism.
- **C005 A-map momentum continuity:** nonzero restored optimizer-state/step counters proved activation, but P0 coverage collapsed to 4/10 at 30ep. Carrying momentum alone is not a long-horizon solution.
- **C007 LEBT/Fisher basis:** 10ep success did not survive 30ep P0 coverage (4/10). Generic LEBT counters were insufficient to establish that the intended basis operator was dispatched or useful.
- **C008 APG raw-displacement monotone release:** passed 10ep/30ep under the then-current gates but failed 200ep: F_last improved while A_last/A_inc regressed on both protocols. Unbounded release trades accuracy for forgetting compression; do not repeat.
- **C009 global Fisher-separability scalar APG gate:** 10ep positive signs did not survive 30ep P0 coverage (4/10); downstream APG exposure gating alone did not repair the upstream boundary/transport problem.
- **C010 overlap-aware A-map mask:** all six 10ep signed deltas positive, but P0 coverage remained 7/10 (P3 16/20); standalone overlap attenuation did not satisfy the terminal coverage target.
- **C011 rank-one skew-residual transport correction:** all six 10ep signed deltas positive, but coverage was P0 7/10 and P3 15/20. A plausible moment-closure correction and active PGQ counters are not evidence of a useful coverage effect.
- **C012 correctly dispatched whitened-centre Fisher basis + eigen-ordered QR:** mechanism-specific inspection confirmed the intended operator was active, yet 10ep deteriorated (P0 coverage 4/10, P3 8/20; A_last/A_inc negative on both). The earlier dispatch defect was real, but fixing it did not make this basis a solution. Do not repeat the basis swap as a coverage fix.
- **R367/R369/R370/R372 near-miss fusions:** QMC-GC/C003 variants with C019, ODGP or SBGCP did not close P3 F_last/coverage. Do not stack these components again without a new causal derivation.
- **R371 SGCP long-horizon result (historical 200ep ×3 seeds):** F_last gap compression was accompanied by A_last/A_inc losses and poor terminal coverage (P0 coverage 4/2/5 across seeds; P3 10/11/9). The 200ep means in the foundation audit were P0 A_last −1.247, A_inc −0.199, F_last −1.130; P3 A_last −0.220, A_inc −0.767, F_last −5.367. This is a decisive negative for SGCP as configured. Preserve its historical three-seed identity; never relabel it as the current two-seed policy.
- **R374 APG route causal control:** the three arms were not meaningfully differentiated at 30ep; do not claim causal APG attribution from that experiment. Its 200ep continuation was cancelled, so no 200ep conclusion exists.
- **R376 LBMT/RMT composition:** 30ep×3 showed strong A_last/A_inc regressions and coverage collapse on both protocols. Do not repeat that combination or infer success from its weak 10ep signal.

### Cross-experiment lessons (must shape every candidate)

1. **All three levels are distinct:** configured/present ≠ actually dispatched/active ≠ beneficial. Prove dispatch at the exact builder/consumer, then record mechanism-specific nonzero effect counters and a result consistent with the predicted causal chain. Generic `pgq/lebt/apg` counts alone are insufficient.
2. **Coverage is a binding outcome, not a cosmetic diagnostic.** Earlier candidates repeatedly improved six aggregate deltas yet failed terminal task coverage. Inspect the full final-row task delta vector and identify which tasks/classes bind; do not optimize only the mean or search_score.
3. **Short-horizon signs do not predict long-horizon survival.** C005/C007/C009 show 10ep gains can collapse at 30ep; C008 shows 30ep passage can still fail at 200ep. A candidate needs an explicit horizon-composition prediction, not an extrapolation from 10ep.
4. **Do not solve forgetting by suppressing plasticity indiscriminately.** C008/R371 show F_last can improve while A_last/A_inc deteriorate. Treat retention and acquisition as a coupled constrained problem.
5. **Separate protocol geometry from causal explanation.** P0/P3 differ in boundary count, classes per task, A-map step segmentation, transport count and APG routed exposure. These are measured differences, not permission for protocol-specific branches or hand-tuned parameters.
6. **Inspect the real canonical path and immutable identity.** Verify the runtime evaluator, source manifest, candidate SHA, exact operator dispatch and raw `acc_tag` matrix. A mode string, helper function, branch label, or generic counter is not proof of execution.
7. **Do not rerun historical candidates to make them fit a newer policy.** Preserve original seed/budget/protocol/evaluator identity; reuse verified evidence and clearly label diagnostic/counterfactual results.

### Closed directions / explicit no-repeat list

Do not repeat as standalone fixes: affine-anchor reparameterization; plain momentum carry; raw-displacement APG monotone release; global scalar separability-loss APG gating; overlap-only A-map mask; rank-one skew residual alone; whitened-centre Fisher basis/ordered-QR swap; SGCP; ODGP; SBGCP; LBMT/RMT. Re-entry requires a materially different mathematical object, a newly identified causal defect, and a falsifiable prediction that is not merely the old objective with a new coefficient.

### Highest-value unresolved scientific questions

- Which component of the composed H6 state transition causes late-task P0 support/decision drift: A-map fit/apply extrapolation, repeated Gaussian moment closure, LEBT subspace evolution, APG refresh interaction, or a non-additive interaction among them?
- Can a state-space invariant or composition-aware correction constrain the *old-support pushforward* while preserving current-task fitting and new-class acquisition?
- Which training-time sufficient-statistic observable predicts terminal task coverage before 30ep/200ep, without using task ID, future information, replay, protocol-specific settings, or held-out data in the learner?
- Does the candidate change the actual deployed class score/readout on old Gaussian support, or only an auxiliary geometry/telemetry quantity?

Primary source documents: `research/h6_autoresearch/BASE_FOUNDATION_AUDIT.md`, `research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md`, `research/h6_autoresearch/RESEARCH_DIRECTIONS.md`, `research/R344_QMC_GC_DETERMINISTIC_TRANSPORT_CANDIDATE.md`, and immutable candidate evidence on `autoresearch-evidence`.

## Knowledge increments (appended by Controller from validated agent postmortems)
