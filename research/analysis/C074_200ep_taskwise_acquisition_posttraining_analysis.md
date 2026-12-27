# C074 200ep taskwise analysis and H6 research direction

Date: 2026-12-27

Status: **updated after the read-only C074 200ep recovery was pushed to `autoresearch-evidence` @ `5ad619ecc3d090bd404731eb442e0368f159db5b`**. The four P0/P3 × seed0/seed1 candidate and B0-H6WEIGHT matrices, manifests, exact taskwise decomposition, integrity hashes, and existing telemetry are now independently readable on GitHub. No new training was launched.

Related report: `research/analysis/long_horizon_acquisition_backward_transfer_C074_R371_C008.md`.

## 1. Executive decision

C074 should not be described as a successful long-horizon candidate. Its 10ep screen was positive, but its 200ep aggregate and terminal task coverage deteriorated:

- P0, relative to B0-H6WEIGHT: mean ΔA_last = -0.160 pp, ΔA_inc = +0.897 pp, and ΔF_last = +0.825 pp (higher F_last is worse).
- P3: mean ΔA_last = +0.200 pp, ΔA_inc = +0.277 pp, and ΔF_last = +5.190 pp (substantially worse forgetting).
- P0 terminal task coverage: 6/10 on each of seeds 0 and 1.
- P3 terminal task coverage: 9/20 and 10/20 on seeds 0 and 1.

The important scientific observation is not that C074 solves forgetting. It is that **late-task immediate acquisition is severely impaired while some late tasks subsequently improve during training on later tasks**. Those are distinct temporal effects and should be treated as a coupled design target:

1. restore immediate acquisition of newly introduced classes/tasks;
2. preserve the favorable post-task dynamics that appear for selected late P3 tasks;
3. avoid paying for the first by globally weakening old-knowledge constraints or destroying the second.

The current evidence supports this as a research direction, not yet a causal attribution to APG, LEBT, feature drift, or the readout.

## 2. Candidate identity and what C074 actually changes

The archived candidate card identifies C074 as a child of C015, code SHA `3e2b536147e670a70c746673df5307fc30363518`, with direction “query/prototype view-convention alignment (two-view flip-consistent readout).”

The archived implementation `src/approach/h6_c074_ttfc.py` documents the mismatch:

- class prototypes are formed from pooled two-view features, `f(x)` and `f(flip(x))`;
- canonical evaluation previously scored a query with one unflipped view;
- C074 scores each query by the mean of the same Mahalanobis quadratic form over both query views:
  `0.5 * (d_c(f(x)) + d_c(f(flip(x))))`.

This is an **evaluation/readout-only** change. Its source explicitly leaves training, prototype construction, transport, covariance, and stored state unchanged. The configuration flag is `use_two_view_flip_consistent_readout`, with an environment opt-out `GLIA_H6_TTFC=0`.

Consequences for interpretation:

- C074's TTFC mechanism cannot itself explain a training-time increase in the backbone's representational capacity, because it does not change the training path.
- The observed post-task accuracy changes are properties of the full evolving learner under the TTFC readout: subsequent feature updates and evolving stored Gaussian/readout state can both contribute.
- The 200ep matrices alone do not distinguish these contributions. It would be incorrect to label the rebound “feature backward transfer” or “readout adaptation” without state-cross evaluation.

The same source snapshot contains APG's gradient preconditioner. Its operator is
`P = (I + beta K)^(-1/2) + free_gain (I - U U^T)`
(with optional historical-support contraction). In the `plastic` mode, the CE/anti-collapse feature-gradient path is routed through `P`, while the distillation path uses an identity view. This makes APG a plausible *place to investigate* current-task acquisition capacity, but the C074 accuracy tables do not prove APG caused the deficit.

## 3. Data provenance and archive status

### 3.1 Independently re-readable GitHub artifacts

On branch `autoresearch-evidence`, the following C074 10ep artifacts are present:

- `research/h6_autoresearch/candidates/C074/10ep/result.json`
- `research/h6_autoresearch/candidates/C074/10ep/report.md`
- `research/h6_autoresearch/candidates/C074/10ep/manifest.json`
- full source snapshot under `research/h6_autoresearch/candidates/C074/10ep/source_snapshot/`

The 10ep manifest records:
- code SHA `3e2b536147e670a70c746673df5307fc30363518`;
- frozen H6 base hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`;
- canonical evaluator `src/official_metrics.py`, SHA-256 `cca7a43b3ef96a07ab9abd70d6a7f8593d982d3818cdb955fe892cceacffa5a4`;
- one screening seed (seed 0), so it is not cross-seed evidence.

The 10ep paired results against B0-H6WEIGHT were:
| Protocol | Candidate A_last | B0-H6WEIGHT A_last | ΔA_last | ΔA_inc | ΔF_last | terminal coverage |
|---|---:|---:|---:|---:|---:|---:|
| P0 | 19.520 | 17.530 | +1.990 | +0.767 | +1.740 | 8/10 |
| P3 | 9.200 | 7.420 | +1.780 | +0.924 | +0.680 | 16/20 |

These values are an early screen, not evidence that C074 remains beneficial at 200ep.

### 3.2 200ep records and the current evidence gap

The user supplied C074 200ep taskwise tables for P0/P3, seeds 0/1, with B0-H6WEIGHT as the comparator. The server-side Stage A audit independently located the P3 run roots and confirmed the summary cells:

- P3 seed 0: A_last 43.16, A_inc 58.1853, F_last 16.63.
- P3 seed 1: A_last 43.35, A_inc 58.3249, F_last 17.12.

The same audit found no R359/R346 boundary tensors in either P3 run; `GLIA_R359_STATE_DIR` and `GLIA_H6_CAPSULE_DIR` were unset. The audit is archived at `research/diagnostics/stage_a_artifact_audit_20261227.md` on branch `executor/h6-autoresearch`, commit `bb9fd6674145526f25d207b1a5467bead3b2b170`.

**Recovery is now complete and the 4/4 pairings are RESOLVED.** The evidence bundle is `research/h6_autoresearch/candidates/C074/200ep/` on `autoresearch-evidence` @ `5ad619ecc3d090bd404731eb442e0368f159db5b`. Candidate matrices match each run's `summary.json`; B0-H6WEIGHT matrices match `b0_summary.json` and `b0_200ep.json`; candidate/control `lambda_bi` is 2.95 in all four pairs; recomputed canonical metrics differ by less than 1e-6. The baseline remains B0-H6WEIGHT, not official B0. See `manifest.json`, `source_artifact_integrity.json`, and `per_seed/`.

## 4. C074 taskwise temporal decomposition

For task (t), seed (s), candidate (C), and matched B0-H6WEIGHT control (B), define:

- Immediate gap: (I_{s,t}=a^C_{t,t}-a^B_{t,t}).
- Candidate own post-task change: (P^C_{s,t}=a^C_{K,t}-a^C_{t,t}).
- Baseline own post-task change: (P^B_{s,t}=a^B_{K,t}-a^B_{t,t}).
- Relative post-training advantage: (R_{s,t}=P^C_{s,t}-P^B_{s,t}).
- Terminal gap: (D_{s,t}=a^C_{K,t}-a^B_{K,t}=I_{s,t}+R_{s,t}).

A positive (P^C) means the candidate's own accuracy rises after task (t). A positive (R) means the candidate's subsequent trajectory is more favorable than B0's; it does not necessarily mean candidate accuracy rises.

### 4.1 P3 immediate acquisition: T11–T19

Conversation-supplied candidate-minus-B0-H6WEIGHT immediate gaps (pp):

| Task | Seed 0 | Seed 1 | Mean |
|---|---:|---:|---:|
| T11 | -5.8 | -4.0 | -4.9 |
| T12 | -15.2 | -20.2 | -17.7 |
| T13 | -10.6 | -13.2 | -11.9 |
| T14 | -14.6 | -12.0 | -13.3 |
| T15 | -13.8 | -9.6 | -11.7 |
| T16 | -16.4 | -16.8 | -16.6 |
| T17 | -17.8 | -12.0 | -14.9 |
| T18 | -15.6 | -23.0 | -19.3 |
| T19 | -22.4 | -23.0 | -22.7 |

All 18 seed-task cells are negative. The mean immediate gap over T11–T19 is **-14.78 pp**. The largest discontinuity is between T11 (-4.9 pp) and T12 (-17.7 pp); the deficit then remains severe through T19. This is a large task-acquisition deficit at the diagonal evaluation point, before any later tasks can interfere with the newly learned task. It therefore cannot be explained as ordinary subsequent forgetting alone.

### 4.2 P3 candidate own post-task change

Conversation-supplied terminal-minus-immediate changes (pp):

| Task | Seed 0 | Seed 1 | Mean |
|---|---:|---:|---:|
| T11 | -15.8 | -19.2 | -17.5 |
| T12 | -5.4 | -2.8 | -4.1 |
| T13 | -6.0 | -0.6 | -3.3 |
| T14 | -4.4 | -1.2 | -2.8 |
| T15 | +0.8 | -2.6 | -0.9 |
| T16 | +4.6 | +4.6 | +4.6 |
| T17 | +12.2 | +2.2 | +7.2 |
| T18 | +1.0 | +3.2 | +2.1 |
| T19 | +11.8 | +8.6 | +10.2 |

The sign transition is at **T16**, not T15: T15 is mixed across seeds and has mean -0.9 pp; T16–T19 rise in both seeds. The strongest mean increase is T19 (+10.2 pp), followed by T17 (+7.2 pp). T11–T14 decline in both seeds. Across T11–T19, mean candidate own post-task change is **-0.50 pp**, not positive; this average hides the sharp task-selective late increase.

### 4.3 P0 late-task acquisition

The supplied P0 immediate candidate-minus-B0-H6WEIGHT gaps include:
- T7: -5.7 / -5.7 pp (seeds 0/1);
- T8: -4.2 / -7.7 pp;
- T9: -4.4 / -4.0 pp.

This is a weaker but directionally similar late-task acquisition deficit than P3. The supplied terminal results show persistent task-local weakness at T7 and T9, while T8 is seed-dependent. Exact full P0 vectors are not reproduced here because the complete 10x10 raw matrices are not archived in the inspected GitHub refs.

### 4.4 Relative post-training advantage is not the same as own recovery

The earlier supplied forgetting-difference table reported positive B0-H6WEIGHT-minus-C074 forgetting differences on many P3 tasks, including T11–T14 and T16–T18. This is evidence for a favorable *relative* subsequent trajectory on those tasks, even where C074's own accuracy still declines (T11–T14). For T15–T18, the positive (P^C) values provide the stronger observation: C074's own task accuracy actually increases during later-task training.

The exact per-task (R_{s,t}) values are now computed from the recovered candidate and B0-H6WEIGHT matrices and stored in `taskwise_decomposition.json`. Across P3 T11–T19, mean R values are +1.5, +11.6, +13.6, +8.2, +8.0, +17.7, +7.9, +6.8, and +16.0 pp respectively. All nine tasks have positive R in both seeds. This does **not** mean own recovery for T11–T15: their candidate own post-change is still negative on average.



### 4.5 What the recovered training telemetry adds

The 200ep logs contain 8,000 APG batch records per P3 seed, plus task-boundary support-refresh, separability, and TTFC events. They do not contain the missing R359/R346 feature/readout checkpoints or the directional CE/KD gradient cosines.

- APG is active from the later-task regime. On P3 T11–T20, each seed has 400 batch records per task. The CE feature-gradient norm after APG is consistently about 0.815–0.898 of its pre-APG norm; KD/distillation feature-gradient norms are unchanged, as expected for the `plastic` route.
- The batchwise APG operator has a stable spectral envelope in this regime: typical `P_min_eig` is about 0.60 (occasionally about 0.66), `P_max_eig` about 0.988, trace about 59/64, and Frobenius norm about 7.4–7.5. The operator is not progressively collapsing in scalar magnitude as task index rises. Meanwhile `K_trace` grows substantially, but this does not imply stronger contraction because the observed `P` spectrum remains stable.
- The APG separability telemetry is mostly inactive/small on late tasks: `sep_loss` is generally near zero and `exposure_gain` remains near 1 (with isolated nonzero events). This is not evidence of a large separability gate throttling all late tasks.
- The historical-support prior is active: by late P3 boundaries, support rank reaches 16, `support_trace_fraction_last` is roughly 0.18–0.19, and mean `pold_weight` is roughly 0.51–0.56. This quantifies contraction of the free-gain term along supported old directions, but does not reveal whether it overlaps new-task innovation directions.
- LEBT records show `old_basis_src=whitened_centers_fisher`, `glial_mode=off` and zero glial writes. The old between/within SNR trends down from roughly 0.31–0.34 around T11 to roughly 0.19–0.20 by T19; old-basis rank varies by seed/task and reaches 12 in the later range. This is a real changing support-geometry signal, not proof that it causes acquisition loss.
- TTFC changes a nontrivial share of predictions by late tasks (roughly 17–19% of query decisions in the task-end counters). This confirms the readout intervention is active, but its taskwise causal contribution is still not isolated.

**Interpretation:** the simplest “APG just keeps shrinking the CE gradient more and more as the stream grows” explanation is not supported by the recorded scalar telemetry. A directional mismatch remains possible, but must be measured. The more concrete next question is whether the growing/reshaping old-support geometry used by LEBT and APG's support prior overlaps with current-task discriminative innovation in the feature space. The logs lack (G_{new}), (U_{old})-projection of new gradients, and gradient direction cosines, so this cannot be answered retrospectively from C074 alone.

## 5. What the C074 evidence rules in and rules out

### Supported

1. **Late acquisition is the first visible failure.** P3 T11–T19 immediate accuracy is 9/9 tasks below B0-H6WEIGHT in both seeds, with a mean gap of -14.78 pp.
2. **Later training is not uniformly destructive.** Candidate-own accuracy rises in both seeds on T16–T19; T11–T14 falls in both seeds, while T15 is seed-mixed.
3. **P3 and P0 differ in severity.** P0's reported late immediate deficits are roughly -4 to -8 pp, whereas P3's are roughly -10 to -23 pp.
4. **C074's 200ep aggregate outcome is not a win.** Its terminal task coverage is only 60% on P0 and 45–50% on P3; P3 F_last is +5.190 pp worse than B0-H6WEIGHT on the reported mean comparison.

### Not supported

1. The data do not prove that APG caused the immediate acquisition collapse.
2. The data do not prove that LEBT caused the later improvement.
3. The data do not distinguish backbone feature change from Gaussian/readout-state change.
4. The fact that a task improves after T15 does not mean all future training is beneficial; T11–T14 are counterexamples.
5. C074 is not evidence that TTFC alone solves long-horizon learning. TTFC is readout-only, and the 200ep aggregate metrics regress relative to the baseline on important dimensions.

## 6. Cross-candidate context

The previous C074/R371/C008 report established a similar P3 split across different candidates:

- R371 P3: paired matrices show late immediate acquisition deficits (T11–T20), while relative post-training advantage (R) is positive on T1–T19.
- C008 P3: candidate-own post-task increases occur on T16–T19 in both seeds, but its archived per-seed record lacks the paired B0 stage matrix needed to calculate (R).
- C074 P3: recovered matrices show T11–T19 immediate deficits in both seeds, and candidate-own post-task increases on T16–T19 in both seeds.

This convergence makes the **acquisition-vs-subsequent-trajectory separation** a stronger research target than any single candidate's aggregate forgetting score. However, C074 and C008 are not independent causal replications of the same mechanism; their candidate mechanisms and baselines differ.

## 7. Main research direction: acquisition-compatible H6 plasticity

### Research question

Can H6 recover the discriminative information of the current task at its own acquisition boundary, without suppressing the later cross-task updates that appear to improve selected P3 tasks?

This is not a request to reduce all protection or to increase all plasticity. It is a *directional allocation* problem inside H6's existing gradient-routing geometry.

### Why APG is the first internal locus to investigate (not yet blame)

The archived APG code applies a matrix preconditioner to the CE/anti-collapse feature-gradient path. In the `plastic` mode, the KD path is left as an identity gradient path. The operator is built from an activity covariance (K), with a contraction on the dominant activity subspace and a positive gain on its complement. This geometry can, in principle, preserve historically active directions while also changing the amount and orientation of current-task discriminative learning.

As the number of learned classes grows, the relevant question is not simply whether APG's total gradient norm is smaller. It is whether the APG-transformed current-task discriminative gradient retains enough component in directions that improve the new classes' decision margins *after accounting for old-class support*. A scalar gradient norm or aggregate APG exposure cannot answer this.

### Working hypothesis H-Acquisition/Transfer Compatibility

The current APG geometry may not distinguish:
- directions that are high-activity but still necessary to separate the current task's new classes;
- directions that are genuinely redundant for current-task discrimination;
- directions whose later evolution helps the newly acquired task through cross-task representation changes.

If the operator contracts useful current-task discriminative components along with historically active components, the immediate diagonal accuracy can collapse. Later task updates may move the representation/readout into a more favorable configuration, producing the observed delayed improvement. This is a plausible explanation, not an established cause.

### Proposed H6-native mathematical object

At a task boundary or during current-task learning, define a current-task discriminative gradient covariance/Fisher (G_{mathrm{new}}) from the already available current-task CE gradients or class-conditional feature statistics. Let (U_{mathrm{old}}) represent the *supported* old-class discriminative directions already used by APG/LEBT, not the raw span of all old class means. Form the innovation component:

[
G_{mathrm{new}perp} =
(I-U_{mathrm{old}}U_{mathrm{old}}^	op)
G_{mathrm{new}}
(I-U_{mathrm{old}}U_{mathrm{old}}^	op).
]

The research object is whether APG's existing operator can be re-expressed as a **support-aware, current-task discriminative preconditioner** that protects well-supported old directions but does not attenuate the current-task innovation component. The update must remain an H6-internal modification of the APG operator, use only current and stored H6 statistics, and avoid task index, task count, protocol labels, replay, future information, or a separate controller.

This is a research construction, not a final implementation formula. Before implementing it, verify the actual rank/conditioning of (G_{mathrm{new}perp}), its relation to the existing APG (K) eigenspaces, and whether the apparent late-task diagonal loss tracks its suppression. If the innovation component is nearly zero, the proposal is not viable in that form.

### Preserve the delayed benefit as an explicit constraint

A candidate should not be considered promising merely because its immediate diagonal accuracy improves. Its taskwise objective must include both:
- (I_{s,t}): immediate acquisition gap versus matched B0;
- (R_{s,t}): relative post-training advantage versus matched B0.

The development target is to improve (I) on late P3 tasks while avoiding a material loss in the positive (R) pattern. The 200ep taskwise evaluation must report the distribution of per-task deltas, not just A_last/A_inc/F_last. Use seed-paired changes and taskwise seed variation to decide whether a negative task is a meaningful regression or within stochastic noise.

## 8. Next research sequence

1. **Use the now-archived matrices as the fixed C074 taskwise reference.** The 4/4 candidate/B0-H6WEIGHT pairings are resolved; no C074 retraining is needed.
2. **Read APG telemetry carefully, without overclaiming.** The 200ep logs show stable APG spectral bounds and a consistent 10–18% reduction in CE feature-gradient norm, while the KD feature-gradient norm is unchanged. This establishes that APG is active, but scalar attenuation alone does not explain the sharp T11→T12 acquisition drop. Directional overlap with current-task discriminative gradients remains unmeasured.
3. **Audit the old-support geometry before changing APG.** LEBT logs show a falling old between/within SNR and changing old-basis rank as classes accumulate; APG support refresh also contracts part of the free-gain term. Test whether new-task discriminative directions overlap the supported old subspace. Do not weaken protection globally.
4. **Only after that audit, design one H6-internal candidate** that improves immediate task acquisition while preserving positive relative post-training advantage. Keep optimizer, data order, budget, TTFC, and unrelated H6 components unchanged for the first candidate.
4. **Screen on P0 and P3 at 10ep, then 30ep, before any 200ep authorization.** Evaluate per-task diagonal acquisition and terminal taskwise accuracy in addition to canonical metrics. A candidate that improves immediate acquisition but destroys the favorable P3 post-task trajectory is not a successful direction.
5. **If the APG audit does not support the hypothesis, do not force the APG candidate.** Use the same decomposition to investigate LEBT's task-boundary transport and Gaussian/readout consistency as alternative loci. Do not switch mechanisms merely because APG is the first plausible component.

## 9. Required reporting table for the next candidate

For each protocol, seed, and task, report:

| Quantity | Definition | Why it matters |
|---|---|---|
| Immediate gap (I) | candidate diagonal - matched B0 diagonal | current-task acquisition |
| Candidate post-change (P^C) | candidate final row - candidate diagonal | own subsequent trajectory |
| Baseline post-change (P^B) | B0 final row - B0 diagonal | baseline's own trajectory |
| Relative advantage (R) | (P^C-P^B) | candidate-specific subsequent benefit |
| Terminal gap (D) | candidate final row - B0 final row | final per-task outcome |
| Seed spread | paired seed0/seed1 differences | stochastic uncertainty |
| APG retained innovation | energy of (G_{mathrm{new}perp}) after APG (P) | mechanism-linked acquisition diagnostic |

Also retain the full canonical matrix, evaluator SHA, candidate source manifest, baseline identity, and run config for every cell.

## 10. Final decision

**Mainline: acquisition-compatible plasticity inside H6, with APG as the first hypothesis to audit, not a pre-judged culprit.** The goal is to recover late-task immediate discrimination while preserving delayed cross-task facilitation. Do not return to generic anti-forgetting tuning, do not tune TTFC as if it were a training mechanism, and do not start another 200ep run until the existing C074 200ep matrices and telemetry have been recovered and the APG acquisition audit has identified a concrete, measurable failure mode.

### Provenance references

- C074 10ep result: `research/h6_autoresearch/candidates/C074/10ep/result.json`, branch `autoresearch-evidence`.
- C074 10ep report and manifest: same directory, branch `autoresearch-evidence`.
- C074 source snapshot: same directory, especially `src/approach/h6_c074_ttfc.py`, `src/approach/apg_geometry.py`, `src/approach/bicyc_apg.py`, and `src/approach/h6_invariant_ops.py`.
- C074 candidate card: `research/h6_autoresearch/candidate_cards/C074.md`, branch `autoresearch-live`.
- Stage A historical snapshot audit: `research/diagnostics/stage_a_artifact_audit_20261227.md`, branch `executor/h6-autoresearch`.
- C074 200ep recovered taskwise decomposition: `research/h6_autoresearch/candidates/C074/200ep/taskwise_decomposition.json`, branch `autoresearch-evidence`.
- C074 200ep telemetry inventory: `research/h6_autoresearch/candidates/C074/200ep/telemetry_inventory.json`, branch `autoresearch-evidence`.
- C074 raw-artifact recovery taskbook: `research/diagnostics/C074_200ep_raw_artifact_export_taskbook.md`, branch `research/long-horizon-acquisition-vs-backward-transfer`.
- Cross-candidate acquisition/backward-transfer analysis: `research/analysis/long_horizon_acquisition_backward_transfer_C074_R371_C008.md`, branch `research/long-horizon-acquisition-vs-backward-transfer`.
