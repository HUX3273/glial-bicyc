# R343 — PGQ Stage-1 Experiment Design and Executor Handoff

**Status:** Brain-authored execution contract.  
**Parent candidate:** R341 PGQ / QMC-GC, implementation commit `e254b015359a54c22e9118617e07a4a6185dce3b`, Executor integration tip `f6cd9f463a938f38452a7d7d3d6d4e17dd2f95b6`.  
**Purpose:** turn the R340 closure finding and R341 matched-state implementation into a falsifiable, correctly instrumented 10ep experiment.  
**Authorization:** Stage-0.1 readout-parity implementation/tests are authorized. The 12-run Stage-1 10ep matrix is conditionally authorized only after Stage-0.1 passes and is merged into the Executor branch. No 30ep or 200ep is authorized by this document. This R343 handoff supersedes the older R341 taskbook's automatic instruction to advance to 30ep after a non-catastrophic 10ep screen; Stage 1 now stops for Brain review.

---

## 0. Brain decision

**Retain R341 as the only active candidate. Do not alter its algorithm.** The next question is not whether to invent another protection term; it is whether retaining the non-Gaussian feature-space cloud across task boundaries produces a measurable advantage over repeatedly regenerating that cloud from the current Gaussian state.

R340 supports a real repeated-closure effect at the distribution/readout-surrogate levels, but did not establish a robust link to terminal task accuracy. It is therefore a mechanism hypothesis, not a demonstrated performance explanation. R341 is a clean matched test because PGQ and QMC-GC share the same deterministic quadrature design and differ only in whether the mapped cloud is retained.

The experiment must answer three separate questions:

1. **Persistence effect:** does PGQ outperform QMC-GC, the matched Gaussian-closure control, on actual old-class decisions?
2. **Decision relevance:** do distribution-shape changes reach actual validation decisions under the deployed H6 primary readout, rather than only improving synthetic-cloud diagnostics?
3. **Protocol robustness:** is the direction compatible across P0/T10 and P3/T20 without protocol-specific tuning?

The official B0-H6WEIGHT remains the performance acceptance baseline. QMC-GC is the mechanism control, not a replacement performance baseline. H6 is a diagnostic reference only.

## 1. Evidence basis and precise hypothesis

### 1.1 Established facts

- R340 found repeated Gaussian closure / moment divergence after nonlinear transport. It did **not** validate a robust terminal-accuracy link; its final verdict was `readout_divergence_without_robust_terminal_link`.
- R341 Stage 0 implemented PGQ and QMC-GC with the same N=10,000, S=64 whitened scrambled-Sobol design, same run-seed-derived Z, same Cholesky policy, same adapter mapping, same moment estimator and same H6 covariance processing.
- The two arms are identical at class birth and after the first map. They separate after repeated nonlinear mappings because PGQ carries the mapped cloud forward while QMC-GC regenerates from the current Gaussian.
- Stage 0 reported 66/66 tests, 12/12 matched B0-H6WEIGHT baseline identity checks and a non-training smoke. No training stage has been run.
- The resolved R341 configuration has `shrink=0`, `adaptation_strategy=full`, and `use_cov_shrinkage=false`; the state covariance discrepancy is only the existing (10^{-8}I) floor. Do not add a Bures correction or any other state reconditioning to R341.
- The R341 telemetry currently uses normalized official Mahalanobis scores for every stage. That is not the deployed primary readout once LEBT is active under the frozen `scope=full` configuration. PR #32 carries the Stage-0.1 diagnostics-only correction request; it is open at the time this document is authored.

### 1.2 Hypothesis

Let (X_{c,k}) be the synthetic feature-space cloud for class (c) after its (k)-th subsequent task-boundary transport, and let (G_{c,k}= (\mu_{c,k},\Sigma_{c,k})) be the Gaussian state stored by H6.

- QMC-GC approximates each next input cloud by drawing a new deterministic quadrature cloud from (G_{c,k}), then applying the next task-local nonlinear map (A_{g,k+1}).
- PGQ instead applies (A_{g,k+1}) to the already mapped cloud (X_{c,k}), preserving its higher-order shape through subsequent maps.

The proposed benefit is that higher-order structure created by compositions of nonlinear adapters may carry old-class support information that is erased by repeated Gaussian projection. The proposed risk is that the persistent cloud may accumulate support distortion, collapse onto a narrow manifold, or become less compatible with H6's single-Gaussian readout. R340's Level-C warning makes this risk substantive.

**Falsifiable prediction:** relative to QMC-GC, PGQ should show (a) a reproducible persistence-specific difference in cloud-shape diagnostics after at least two maps, and (b) a corresponding improvement in actual deployed-readout old-class margins and/or old-query accuracy. If only (a) occurs, the closure-to-decision bridge is falsified. If PGQ and QMC-GC perform similarly, persistence itself is not validated, even if both outperform B0.

### 1.3 What this experiment does not claim

PGQ stores persistent synthetic feature-space quadrature nodes per old class. It does not store old images, use exemplar batches, or feed old samples into CE/KD/adapter optimization. However, it is materially richer persistent state than Gaussian sufficient statistics; it is **not** memory-free or statistics-only. The Stage-0 estimate is approximately 244 MiB of raw clouds for 100 classes, before runtime overhead. All reporting must disclose this.

PGQ does not directly backpropagate through the cloud. Its updated H6 means/covariances remain part of the existing continual-learning state and may influence later H6 operations that consume that state. Do not describe the entire method as having no downstream training influence; the precise claim is that cloud mapping itself is no-grad and does not enter an optimizer/loss path.

---

## 2. Causal contrasts and comparison hierarchy

Use three distinct comparisons and never conflate them.

### 2.1 Primary mechanism contrast: PGQ minus QMC-GC

For each protocol (p\in\{P0,P3\}) and seed (s\in\{0,1,2\}), calculate:

[
\Delta^{persist}_{p,s}=M(PGQ_{p,s})-M(QMC\text{-}GC_{p,s})
]

for every relevant metric (M). This is the persistence contrast because the two arms share the same Z design within each paired seed and all other R341 settings.

This is the only comparison that supports a persistence-specific claim. Report all three seed-level paired differences, their mean and sample standard deviation. With only three seeds, do not present a p-value as decisive evidence or claim a precise population effect.

### 2.2 Performance comparison: each arm minus official B0-H6WEIGHT

For each (p,s), compare PGQ and QMC-GC independently against the exact protocol-, budget- and seed-matched official B0-H6WEIGHT result. Reuse the verified baseline identities; do not rerun B0.

PGQ-vs-B0 answers whether the candidate is moving toward the project objective. QMC-GC-vs-B0 diagnoses whether any gain is already explained by deterministic quadrature rather than persistence.

### 2.3 Diagnostic counterfactuals

- The official-normalized readout may be retained after LEBT onset only under a separate `official_counterfactual` namespace. Never mix it with primary deployed-readout margins.
- Synthetic cloud moments/shape are mechanism diagnostics, not validation accuracy.
- Old-query old-prototype accuracy is a restricted-prototype diagnostic; old-query all-prototype accuracy is the actual deployed competition for old queries. Report both and do not substitute one for the other.

---

## 3. Stage-0.1 prerequisite — deployed-readout telemetry parity

PR #32 currently requests this diagnostics-only correction. Executor must implement it on a clean branch based on the current Executor HEAD, merge the resulting code and tests into `executor/h6-autoresearch`, and return the Stage-0.1 report before launching any 10ep run.

### 3.1 Readout selection contract

Mirror the existing `src/approach/bicyc_lebt.py::Appr.eval` branch exactly:

- Official branch when LEBT is inactive **or** `lebt_scope == "train"`.
- LEBT branch otherwise (scope `full` or `readout`).

Official branch retains the current normalized-feature/normalized-mean Mahalanobis score:
[
s_c^{off}(z)=-(\hat z-\hat\mu_c)^TQ_c(\hat z-\hat\mu_c)
]
where normalization follows the actual official path.

LEBT branch uses raw features and means, the exact `covs_inverted`, nonnegative-clamped distances, and the exact class-wise Ca gate:
[
d_c(z)=(z-\mu_c)^TQ_c(z-\mu_c),\qquad
g_c=\operatorname{clip}(1-\beta\,\operatorname{minmax}(Ca_c),0.5,1),
]
[
s_c^{LEBT}(z)=-\max(d_c(z),0)g_c,qquad
\beta=\texttt{GLIA\_ASG\_PROT}\;(default\ 0.08).
]
If early-task hybrid is configured, reproduce the exact `_evaluate_raw_gate` class range and blend weight. Do not infer the hybrid rule from the variable name; match the implementation.

The Stage-0.1 report must record `readout_kind`, `lebt_active`, `lebt_scope`, beta, hybrid task count/weight, primary per-class counts/correct/margins, old-query all-prototype and old-prototype accuracies, new-query all-prototype accuracy, and old-vs-new confusion. The official counterfactual, if retained, must be separately named.

### 3.2 Required tests and stop condition

Required parity:
1. Official telemetry predictions/margins match the official normalized calculation.
2. LEBT raw+Ca telemetry predictions match `_evaluate_raw_gate` on deterministic synthetic inputs.
3. `scope=train` selects official; `scope=full/readout` selects LEBT.
4. Non-default early-task hybrid matches the actual deployed blend.
5. True-class margin is independently recomputed and matches mean/median telemetry.
6. No parameter, buffer, Gaussian state, Ca state, or RNG mutation.
7. Only the second eval call (test loader) is recorded for each (stage, eval-task), preserving the existing call-order selection.
8. Existing 66 tests remain passing; canonical eval outputs and `acc_tag` remain unchanged.

No training or benchmark smoke is permitted during Stage-0.1. If any parity item fails, stop and return the failure; do not start Stage 1.

---

## 4. Stage-1 — authorized 10ep matrix after Stage-0.1 passes

### 4.1 Run matrix

Run exactly 12 candidate/control jobs:

| Variant | Protocol | Seeds | Total budget per task |
|---|---|---|---:|
| PGQ | P0, P3 | 0, 1, 2 | 10ep |
| QMC-GC | P0, P3 | 0, 1, 2 | 10ep |

This is (2\times2\times3=12) runs. Each is a total 10 epochs per task, not an incremental budget. Use the existing R341 implementation; no candidate code/math/config changes are authorized.

### 4.2 Frozen run identity

For all 12 runs:
- P0 is the registered canonical T10 protocol; P3 is the registered T20 protocol.
- Seeds are exactly `[0,1,2]`; no substitution or seed selection.
- N=10,000, S=64, full covariance, Bayes classifier, normalization flag on, `lambda_bi=2.95`.
- Same frozen H6 arithmetic and all unrelated flags as the verified R341 Stage-0 config.
- PGQ and QMC-GC must differ from the frozen H6 base only through `GLIA_H6_VARIANT` and the corresponding internally derived quadrature mode; do not add a new user-tuned coefficient.
- Within each protocol/seed pair, PGQ and QMC-GC must have exactly the same Z SHA256 and run-seed-derived quadrature seed.
- Reuse the exact verified B0-H6WEIGHT 10ep baseline cells. Do not rerun baselines.
- Before the first run, verify the source commit is clean, PR #32 parity fix is included, resolved configs match, and baseline identity checks still pass. Record commit, clean-tree status, source manifest hash, resolved config, protocol, seed, budget, output directory and candidate knob diff for every run.

If a required baseline identity or the code identity cannot be reproduced, stop before training and report the missing/mismatched cell. Do not silently substitute a different B0 run.

### 4.3 Run order and preservation

Recommended order is paired by protocol and seed to make operational comparison easy:
[
(P0,s0): PGQ,QMC\text{-}GC;quad
(P0,s1): PGQ,QMC\text{-}GC;quad
(P0,s2): PGQ,QMC\text{-}GC;
]
then the same sequence for P3. Any different order is acceptable if all 12 identities remain exact.

Preserve every success, failure and aborted attempt. Never rerun a poor-performing seed and retain only the better attempt. If a run fails due to infrastructure, retain the failed attempt and complete the original seed in a new attempt directory with the same code/config/seed; link both attempts in the report. If a reproducible numerical/model failure occurs, do not hide it with a retry or unregistered jitter.

### 4.4 Stage-1 stop boundary

Complete the 12-run 10ep matrix and return evidence to Brain. Do **not** start 30ep or 200ep. No automatic promotion follows a 10ep result. Stage 1 is a screening/diagnostic stage, not the scientific acceptance gate.

There is no additional numeric 10ep performance gate. Stop early only for a hard validity failure: code/config identity mismatch, telemetry parity regression, canonical evaluator failure, non-finite state/output, persistent-state activation failure, data/split leakage, or a reproducible numerical crash that makes the remaining runs invalid. A merely negative or mixed performance result is evidence, not grounds to erase or selectively rerun the matrix.

---

## 5. Required Stage-1 outputs

### 5.1 Canonical performance table

Recompute from the raw task-by-stage accuracy matrix using `src/official_metrics.py`, not harness summary aliases. For every run report:

- (A_{last}, A_{inc}, F_{last}, P_w), where (P_w=A_{last}+F_{last});
- all three seed-level values, protocol means and sample SD;
- paired per-seed deltas PGQ−B0, QMC-GC−B0, and PGQ−QMC-GC;
- raw matrix identity/hash and evaluator version;
- per-task final-row terminal accuracy and candidate-minus-B0 margins.

Do not pool P0 and P3. Do not substitute F9/F10/F19/F20 for canonical (F_{last}). At 10ep these are descriptive values, not promotion gates.

### 5.2 Actual deployed-readout diagnostics

For each evaluation stage and each validation task, aggregate from the test split only:

- primary `readout_kind` and resolved LEBT branch fields;
- per-class count/correct and true-class margin mean/median;
- old-query all-prototype accuracy;
- old-query old-prototype accuracy;
- new-query all-prototype accuracy;
- old-vs-new confusion counts;
- all-seen accuracy.

For each protocol and seed, calculate PGQ−QMC-GC differences in old-query all-prototype accuracy and class-balanced true-class margins. Compare class-balanced quantities by giving each class equal weight; also provide sample-weighted values for transparency. Do not treat per-class margins as independent observations.

The B0 comparison for accuracy must use the canonical per-task matrix. Do not claim a B0 margin comparison unless the same deployed-readout margin telemetry exists for that exact B0 run; no baseline rerun is authorized merely to obtain margins.

### 5.3 Transport/closure diagnostics

From append-only R341 task JSONL and evaluation telemetry, report:
- class birth and transport-hop counts;
- PGQ/QMC-GC Z seed and Z SHA256 per run;
- mapped cloud hashes and state hashes;
- mapped skewness/kurtosis summaries by task boundary;
- mapped moment / stored Gaussian consistency where available;
- transport wall time, per-task host RSS and CUDA allocated/peak memory;
- Cholesky jitter/fallback counts and non-finite checks.

Check the expected mechanism signature: birth and first-hop states match; subsequent mapped cloud hashes diverge. If they do not, investigate wiring/activation before interpreting performance.

**Support adequacy caveat:** equal-weight clouds and finite covariance do not prove support adequacy. Use available covariance/effective-rank/condition diagnostics if already recorded, but do not add an unregistered training-time intervention or extra memory state. If Stage-1 artifacts do not expose rank/condition, state that limitation rather than inventing a value.

### 5.4 Task-age analysis

For class (c), define diagnostic age/hops at evaluation stage (k) as:
[
h(c,k)=k-b(c),
]
where (b(c)) is its registered birth task. This is an analysis index only; it must not enter the algorithm.

For each protocol, plot or tabulate PGQ−QMC-GC changes in:
- per-class true-label margin;
- old-query all-prototype correctness;
- old-query old-prototype correctness;
- cloud skew/kurtosis summaries,

against exact hop count. Show seed-level results and equal-class-weighted aggregates. This analysis tests whether a persistence-specific effect accumulates with repeated nonlinear transport. Do not use task-age trends alone as evidence of performance improvement.

### 5.5 Cost and memory

Report actual peak host RSS and CUDA memory, per-task transport wall time, total run time, and failures. Compare PGQ with QMC-GC. Explicitly state the persistent synthetic feature-state memory cost; do not describe PGQ as memory-free or statistics-only.

---

## 6. Interpretation and Brain decision tree after Stage 1

Executor returns the complete evidence package; Brain decides whether to authorize 30ep. Apply these interpretations:

| Observed pattern | Brain interpretation |
|---|---|
| PGQ differs from QMC-GC in cloud shape after repeated hops, and improves actual old-query margins/accuracy in both P0 and P3 | Persistence mechanism receives positive preliminary support; consider 30ep. |
| PGQ changes cloud shape but actual old-query decisions do not improve | Closure-to-decision bridge not supported; do not promote based on synthetic diagnostics. |
| PGQ and QMC-GC perform similarly, while both differ from B0 | No persistence-specific benefit established; deterministic quadrature / integration change is a plausible explanation. |
| PGQ improves actual old-query decisions but canonical A_last/A_inc/F_last move inconsistently | Local retention signal is insufficient; inspect plasticity/old-new confusion, but do not add another mechanism to this candidate. |
| P0 and P3 show opposing PGQ−QMC-GC directions | Protocol robustness is not supported; no cross-protocol averaging or protocol-specific tuning. |
| PGQ cloud shape/metrics do not separate after repeated hops | Intended persistence mechanism may not be active or may be numerically neutral; inspect identity and state recursion before any promotion. |
| PGQ exhibits non-finite state, reproducible rank collapse or severe resource failure | Treat as a candidate failure; preserve artifacts and do not mask with unregistered jitter/noise. |

With three seeds, these are directional, replicated-screen interpretations—not population-level statistical proof. If the effect is small or seed-inconsistent, a later offline frozen-map independent-scramble sensitivity analysis may be proposed. Do not add independent scramble training arms to this 12-run matrix.

**No 30ep authorization is implied.** Brain will review the 10ep evidence and issue a separate decision. The 200ep gate remains the frozen protocol: on each of P0 and P3 separately, 30ep three-metric means must strictly beat B0-H6WEIGHT and the final-30ep paired per-task coverage must be at least 80% (P0 ≥8/10; P3 ≥16/20). No 200ep without a separate Brain authorization.

---

## 7. Executor deliverables and handoff

### Before Stage 1
1. Implement PR #32 Stage-0.1 telemetry correction without changing PGQ/QMC-GC state transport or canonical eval.
2. Run the focused parity tests plus the full existing 66-test suite.
3. Merge the diagnostics-only fix into `executor/h6-autoresearch`.
4. Append one factual Stage-0.1 entry to `research/ITERATION_LOG.md`; provide code diff, tests, source hashes and parity report.
5. Verify the final Executor HEAD and clean source identity.

If Stage-0.1 passes, proceed with the 12 authorized 10ep runs in §4. Do not wait for a second Brain message for this same 10ep matrix.

### After Stage 1
Return:
- one concise verdict per protocol;
- the full canonical metrics/per-task table;
- PGQ−QMC-GC paired-seed contrasts;
- deployed-readout parity identity and diagnostics;
- transport/closure/task-age summaries;
- resource/memory report;
- all run identities, raw-matrix hashes, source manifests, logs and failed attempts;
- a factual append-only ITERATION_LOG entry.

Then stop. No 30ep, 200ep, new mechanism, hyperparameter search, candidate promotion, or protocol change is authorized.

---

## 8. Explicit non-changes

Do not modify:
- PGQ/QMC-GC mathematical state recursion, N, S, Z generation, seed derivation, Cholesky policy or covariance processing;
- H6 adapter, backbone, optimizer, CE/KD/cycle/pair losses, router, LEBT controller, APG or classifier;
- canonical evaluation, `acc_tag`, `src/official_metrics.py`, B0 or existing baseline artifacts;
- protocol definitions, seed set, candidate registry, 80% gate or 200ep acceptance rule;
- task schedules, class order, replay behavior, or any protocol-specific parameter.

No Bures correction, Gaussian mixture, extra loss, controller, damage predictor, adaptive N, extra QMC training arm, or new mechanism family is part of R343.
