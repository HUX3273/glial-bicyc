# R344 — Reclassify QMC-GC as a Candidate: Deterministic Gaussian Moment Transport

**Status:** Brain research decision and Executor handoff.  
**Parent evidence:** R343 Stage 1, source commit `f551ff286ca76bd6be0d065ab558b39d344a41f9`; post-run telemetry-only correction and evidence package are on Executor HEAD `d39fb64a5d9a27146d79706d431c7d0d7be01ff1`.  
**Candidate:** existing implementation variant `QMC-GC` (historical name retained to preserve code identity).  
**Brain verdict:** retire PGQ persistence as a performance candidate; promote the *shared QMC-GC transport estimator* to a new candidate hypothesis.  
**Authorization:** Stage-0 read-only source/identity audit, then a 30ep QMC-GC evaluation on P0/P3 × seeds 0/1/2, conditional on that audit. A matched P3 B0-H6WEIGHT 30ep baseline is explicitly authorized because no such registered cells exist. P0 B0-H6WEIGHT 30ep must be reused if its exact identity is verified. No 200ep is authorized.

---

## 0. Executive decision

R343 rejects the *persistence* hypothesis, not the common transport-estimator change.

PGQ and QMC-GC differ only in whether the mapped quadrature cloud is retained across boundaries. R343 found that PGQ and QMC-GC were nearly identical on canonical metrics and actual old-query all-prototype decisions. Thus carrying a non-Gaussian cloud across tasks has no replicated benefit at 10ep. PGQ should be archived as a negative result; do not continue it, increase N, or add a correction to it.

However, **both** arms used the same deterministic Gaussian design and the same Gaussian-pushforward moment estimator, and **both** improved over B0-H6WEIGHT at 10ep on the main accuracy measures. The PGQ-vs-QMC-GC contrast cannot explain or rule out that common gain: it only isolates persistence. The common factor relative to B0 is the fixed deterministic quadrature design replacing fresh random Gaussian Monte Carlo samples in the old-class transport step. This common factor has not yet been tested at 30ep.

The next scientifically disciplined step is therefore not a new loss. It is to test whether the already-observed common estimator change survives the registered 30ep budget and the strict P0/P3 acceptance gates. This preserves one mechanism per candidate and avoids stacking an unvalidated decision loss on top of an unvalidated numerical estimator.

**R344 candidate claim (to be tested, not assumed):** replacing per-class random Monte Carlo samples in H6's nonlinear Gaussian transport with a fixed, run-seed-specific, moment-whitened deterministic Gaussian cubature design improves the stability and/or accuracy of the transported old-class sufficient statistics, which then feed later H6 routing and the deployed classifier. No claim is made that the current construction has a formal QMC error bound.

## 1. R343 evidence, reconstructed from raw registered outputs

### 1.1 PGQ persistence is rejected

- All six paired protocol/seed designs had identical Z hashes, quadrature seeds, birth hashes and hop-1 hashes.
- PGQ and QMC-GC separated after hop 1, with 156 later adapt-boundary state hashes diverging. PGQ skew increased with hop, while QMC-GC skew decreased. Therefore the persistence path was active.
- Despite that mechanism activation, PGQ−QMC-GC canonical mean differences were tiny:
  - P0: (\Delta A_{last}=+0.070), (\Delta A_{inc}=+0.017), (\Delta F_{last}=-0.060).
  - P3: (\Delta A_{last}=+0.037), (\Delta A_{inc}=+0.021), (\Delta F_{last}=-0.157); the F difference is seed-2-driven.
- Corrected deployed-readout old-query all-prototype accuracy deltas were effectively zero: P0 mean +0.00040, P3 +0.00004, both with median zero. The noisy margin mean was driven by a small number of large-margin classes.
- Therefore the R343 verdict stands: **non-Gaussian cloud persistence changes state geometry but has no demonstrated old-decision or terminal-accuracy benefit.** Retire PGQ as a candidate.

### 1.2 The common QMC-GC change has a separate positive 10ep signal

The raw canonical cell table gives the following QMC-GC minus matched B0-H6WEIGHT differences (percentage points):

| Protocol | Metric | Seed 0 | Seed 1 | Seed 2 | Mean ± sample SD |
|---|---|---:|---:|---:|---:|
| P0 | (A_{last}) | +1.65 | +1.47 | +1.64 | +1.587 ± 0.101 |
| P0 | (A_{inc}) | +0.490 | +0.575 | +0.679 | +0.581 ± 0.095 |
| P0 | (F_{last}) | −1.31 | −0.63 | −1.26 | −1.067 ± 0.379 |
| P0 | (P_w) | +0.34 | +0.84 | +0.38 | +0.520 ± 0.278 |
| P3 | (A_{last}) | +0.93 | +0.40 | +1.34 | +0.890 ± 0.471 |
| P3 | (A_{inc}) | +0.690 | +0.531 | +0.532 | +0.584 ± 0.092 |
| P3 | (F_{last}) | +0.79 | −1.19 | +0.55 | +0.050 ± 1.081 |
| P3 | (P_w) | +1.72 | −0.79 | +1.89 | +0.940 ± 1.501 |

These are 10ep screening results, not promotion evidence. In particular, P3 (F_{last}) is mixed, not improved. The 10ep final-row per-task coverage is 9/10 for P0 and 15/20 for P3; P3 is one task short of the eventual 80% gate. This is a meaningful warning, not a reason to erase the candidate before the registered 30ep test.

### 1.3 The old-query diagnostic caveat

The live Stage-1 telemetry had a trained-stage index off-by-one. The report corrected old/new all-prototype accuracy post hoc from per-class counts, but old-only restricted accuracy could not be recovered. The diagnostic implementation is now corrected on Executor HEAD `d39fb64`; its changes after the training commit `f551ff2` are limited to telemetry stage/hybrid indexing and tests, plus research artifacts. Canonical `acc_tag` and the transport algorithm were not changed by this post-run correction.

Use the corrected live telemetry for R344. Do not claim that R343's missing old-only accuracy exists, and do not infer B0 margins because B0 margin telemetry was not collected.

### 1.4 Resource evidence

QMC-GC avoided PGQ's persistent (100\times10{,}000\times64) float32 cloud (~244 MiB). R343 measured max host RSS around 3.06–3.09 GB for QMC-GC versus 3.43–3.47 GB for PGQ. QMC-GC transport wall time averaged 1.44s/boundary P0 and 1.07s/boundary P3. This is a useful resource advantage, but not itself an accuracy argument.

Source evidence:
- `research/r343_stage10/R343_STAGE1_REPORT.md`
- `research/r343_stage10/outputs/analysis/canonical_cells.csv`
- `research/r343_stage10/outputs/analysis/paired_canonical_summary.csv`
- `research/r343_stage10/outputs/analysis/per_task_terminal_summary.csv`
- `research/r343_stage10/outputs/analysis/paired_telemetry_robust.csv`
- `research/r343_stage10/outputs/analysis/identity_consistency.csv`
- `research/r343_stage10/outputs/analysis/resource_summary.csv`

## 2. Source-level mechanism and mathematical derivation

### 2.1 What exactly changes

The official BiCyc/H6 Gaussian transport samples
[
x_{c,n}\sim\mathcal N(\mu_c,\Sigma_c),\quad n=1,\ldots,N,
]
maps them through the existing task-local old-to-new adapter (A_{g,t}), and estimates the transported first two moments from (y_{c,n}=A_{g,t}(x_{c,n})).

QMC-GC instead constructs
[
x_{c,n}=\mu_c+L_c z_n,\qquad L_cL_c^\top=\Sigma_c,
]
where the same fixed, run-seed-specific design (Z=\{z_n\}_{n=1}^N\) is used for every class within a run. It then computes
[
y_{c,n}=A_{g,t}(x_{c,n}),
]
[
\widehat\mu_c=\frac1N\sum_{n=1}^N y_{c,n},\qquad
\widehat\Sigma_c=\frac1{N-1}\sum_{n=1}^N
(y_{c,n}-\widehat\mu_c)(y_{c,n}-\widehat\mu_c)^\top,
]
followed by the **unchanged** H6 covariance processing and readout inversion.

The current design is (N=10{,}000), (S=64), float32 at use time. The construction is: scrambled Sobol points (	o) inverse-normal transform (	o) centering (	o) float64 empirical-covariance whitening (	o) float32. Its seed depends only on run seed and feature dimension, not protocol, task index, class age, class count or future information. QMC-GC regenerates (X_c) from the **current stored Gaussian** at each boundary and discards the mapped cloud. It stores no persistent class particle cloud.

### 2.2 Why deterministic cubature could help—and why no QMC theorem is claimed

The design is constructed to satisfy, to numerical tolerance,
[
\frac1N\sum_n z_n\approx0,\qquad
\frac1{N-1}\sum_n z_nz_n^\top\approx I.
]
For a smooth adapter (A), a local expansion gives
[
A(\mu+Lz)=A(\mu)+J Lz
+\frac12 H[Lz,Lz]
+\frac16 T[Lz,Lz,Lz]+\cdots.
]
Matching the first two empirical moments exactly makes the constant, linear, and leading quadratic contributions to the **mean** well controlled. The leading linear contribution to the covariance is also controlled. But higher-order contributions depend on third-, fourth- and higher-order moments of (Z), which are not constrained by the current whitening step. GELU MLP adapters are nonlinear, so these terms are relevant.

There are three reasons not to overstate the numerical method:
1. (N=10{,}000) is not a power of two; SciPy's Sobol balance guarantee for a (2^m) sample count does not directly apply.
2. The inverse-normal map has tail sensitivity, and the subsequent full covariance whitening mixes coordinates. Classical low-discrepancy properties are not automatically preserved by that whitening.
3. The R340 calibration did not show a guaranteed error reduction for this exact 64D, whitened, finite-N design.

Accordingly, R344 calls this a **fixed deterministic Gaussian cubature / moment estimator**, while retaining the historical implementation ID `QMC-GC`. Do not claim a formal quasi-Monte-Carlo convergence rate, an unbiased estimator, or universal superiority to Monte Carlo. The experiment tests empirical usefulness inside H6.

### 2.3 Why this is an H6-internal change

No backbone, optimizer, loss, adapter architecture, LEBT router, APG, covariance shrinkage, classifier, or task schedule changes. The only intended mathematical change is the numerical rule used to estimate the pushforward moments of the existing stored Gaussian under the existing (A_g) map.

Those moments are not archival only: subsequent H6 task-boundary construction and deployed Gaussian/Mahalanobis readout consume them. Therefore the candidate has a plausible closed-loop route into future routing and classification, unlike a telemetry-only statistic. The causal claim still needs the 30ep experiment.

## 3. Literature synthesis and rejected alternatives

The research review focused on full objectives and assumptions, not only abstracts. Relevant workspace: [R344 Decision-Sufficient Closed-Loop H6](https://app.undermind.ai/projects/abde021c-42e5-4e65-9061-2d9ae18ccb36?path=%2F07%20Glial%20State%20Attention%2FR344%20Decision-Sufficient%20Closed-Loop%20H6).

- **BiCyc** [Xu26b] gives a conditional score-stability argument from small Gaussian statistic errors and empirical end-to-end gains, but its adapter is fitted on current-task pairs and its old Gaussian support is used after fitting. Its theorem does not establish that the pair losses control old-support extrapolation or that moment error mediates accuracy.
- **EFC/EFC++** [Mag24, Mag25] use classifier-sensitive feature geometry and Gaussian prototype rebalancing. EFC++'s EFM is evaluated on current-task inputs; its prototype update weights current examples by similarity to old prototypes. It demonstrates useful feature-space and prototype interventions in its own EFCIL setup, but not exact deployed-score preservation on H6's old Gaussian support.
- **DPR** [Zhu26] derives an exact centered-relative-logit identity for a frozen, bias-free linear old-class head:
  [
  \sum_{i<j}(\Delta\ell_i-\Delta\ell_j)^2/K
  =\|W_c\Delta f\|_2^2.
  ]
  It is a valuable decision-level idea, but the derivation is not for H6's class-specific quadratic Mahalanobis scores with Ca gating. Its regularizer is evaluated on current-task inputs, not old Gaussian support, and the manuscript is a preprint. Do not copy its (V)-subspace penalty into H6 and claim a theorem.
- **Dohare et al.** [Doh24] show loss of plasticity and continual backpropagation, but their CIFAR-100 class-incremental experiment trains on all previously seen class data. That is not the strict exemplar-free BiCyc protocol and does not establish plasticity loss in H6's ResNet-32. It is motivation for a future diagnostic, not authorization for unit resets.
- **Hess et al.** [Hes23] argue that optimization trajectory can matter even with a good joint objective, but their preregistered GEM/A-GEM combinations were inconsistent and sometimes collapsed on natural-image benchmarks. This is not a justification for adding generic gradient projection to H6.
- **WiMoT** [Yan26] gives exact replay-free moment transport and a historical loss because its representation changes are affine over a frozen feature basis. Its exactness does not extend to H6's nonlinear (A_g) without additional approximations.
- **FeCAM** [Gos23] supports class-conditional Mahalanobis scoring with a frozen backbone; it does not show that modifying nonlinear transport improves decisions.

The review's most promising *future* direction is a decision-sufficient score-consistency objective on synthetic old Gaussian support, not another moment loss. But it is not ready to stack onto R344: the deployed H6 score includes raw-feature Mahalanobis distance and a class-wise Ca gate; new-class reference scores would need to be constructed in old space using the existing (D_g); and differentiating through all transported class covariances/inverses is computationally and numerically nontrivial. If QMC-GC fails at 30ep, Brain should design a separate R345 offline kill test for this idea before any training. Do not combine it with QMC-GC now.

## 4. Stage-0 — read-only preflight and code-path equivalence

Executor is authorized to do this immediately. No training, optimizer, backward, benchmark smoke or baseline run during Stage-0.

### 4.1 Pin current source identity

- Start from current `executor/h6-autoresearch` HEAD `d39fb64a5d9a27146d79706d431c7d0d7be01ff1` unless it has moved; if it has moved, report the new SHA and ask Brain before using it.
- Verify clean tree and compute source manifest SHA256.
- Confirm the code delta from Stage-1 training commit `f551ff286ca76bd6be0d065ab558b39d344a41f9` to current HEAD affects only telemetry indexing/hybrid telemetry tests and research artifacts. Confirm no change to `make_quadrature_design`, `cloud_from_gaussian`, `map_class`, the QMC moment estimator, H6 adapter optimization, or canonical evaluator.
- Preserve the Stage-1 source identity and manifests; do not rewrite old evidence.

### 4.2 Verify the only training-path difference from B0 is the sample rule

Inspect and report the exact call graph for:
- pre-LEBT/unrouted transport: `bicyc_lebt.Appr._adapt_unrouted_quadrature` versus `bicyc.Appr.adapt_distributions`;
- active LEBT/routed transport: `bicyc_lebt.Appr._adapt_routed` with and without `self._pgq`;
- the exact point where `QMC-GC` replaces `_safe_mvn(...).sample((N,))` with `QuadratureState.map_class`.

The comparison must establish that adapter architecture/warm start, optimizer, scheduler, number of adapter epochs, loss, gradient clipping, (A_g) router, covariance estimator, shrinkage/diagonal handling, `covs_raw` behavior, and state-write ordering are unchanged. If any additional training-path difference exists, stop and report it before training; do not patch it silently.

### 4.3 Verify QMC-GC has no persistent cloud state

For a synthetic class birth and two consecutive map calls:
- `mode == qmc_gaussian_closure`;
- `len(state.clouds) == 0) at all times;
- the same run-specific (Z) hash is used;
- each map regenerates (X_c) from the supplied current ((\mu_c,\Sigma_c));
- the mapped cloud is discarded after moment estimation;
- no global RNG, model parameter, buffer, optimizer or gradient state is mutated by the cubature mapping.

Run the focused tests and existing suite. Stage-1 had 76/76 tests after telemetry correction; preserve that result and add only a test if the source audit exposes a missing invariant. No unnecessary code refactor.

### 4.4 Optional frozen-map numerical calibration (diagnostic, not a new gate)

Inspect whether R343 run artifacts contain task-local (A_g)/adapter and pre-transport Gaussian snapshots. If they do, use a preregistered, performance-blind subset spanning early/middle/late task ages and both P0/P3 to compare:
- the current N=10,000 deterministic design;
- independent N=10,000 deterministic scrambles (at least 16);
- independent N=10,000 Gaussian Monte Carlo replicates;
- a high-sample Monte Carlo reference for the same frozen (A_g,\mu,\Sigma).

Report relative mean error, covariance Frobenius error, readout-score error under the deployed H6 score, and variability across designs. Use identical frozen inputs and maps for every estimator. This is an offline numerical audit only; do not use old images, retrain adapters, or tune N. If the needed adapter/statistic artifacts were not saved, report `NOT_AVAILABLE`; do not reconstruct or invent them, and do not block Stage-1-to-Stage-2 progression solely because those optional artifacts are missing.

### 4.5 Baseline availability audit

The registered baseline registries contain P0 B0-H6WEIGHT 30ep seeds 0/1/2, but **no P3 B0-H6WEIGHT 30ep seed 0/1/2 cells**. This is confirmed across `BASELINE_REGISTRY.csv`, `CANDIDATE_REGISTRY.csv`, and `EXPERIMENT_REGISTRY.csv`.

- Reuse the three P0 B0-H6WEIGHT 30ep runs only after verifying their exact protocol, budget, seed, resolved config, source identity, raw matrix and canonical evaluator identity.
- P3 B0-H6WEIGHT 30ep seeds 0/1/2 are missing. R344 explicitly authorizes these three matched baseline runs, using the same clean source commit and frozen H6WEIGHT configuration as the QMC-GC candidate runs, except the QMC-GC variant is off.
- If any P0 baseline identity is not verifiable, stop before candidate training and return the discrepancy. Do not rerun P0 automatically.

Stage-0 report must contain the clean source SHA, manifest hash, call-graph/parity result, tests, optional calibration availability/result, and exact baseline cell status. If the code-path audit finds an unregistered difference, stop for Brain review.

## 5. Stage-2 — 30ep QMC-GC candidate validation

After Stage-0 passes, Executor is authorized to run the following **nine** jobs. No additional approval is needed for this exact matrix.

### 5.1 Matrix

| Role | Variant | Protocol | Seeds | Runs |
|---|---|---|---|---:|
| Candidate | QMC-GC | P0 | 0, 1, 2 | 3 |
| Candidate | QMC-GC | P3 | 0, 1, 2 | 3 |
| Missing matched baseline | B0-H6WEIGHT | P3 | 0, 1, 2 | 3 |
| Reused baseline | B0-H6WEIGHT | P0 | 0, 1, 2 | 0 new |

Total new jobs: **9** (6 candidate + 3 missing baseline). Budget is **30 epochs total per task**, not 10+30 and not resumed from Stage-1 checkpoints. Reuse the exact P0 30ep B0-H6WEIGHT baseline cells; do not rerun them if identity passes.

### 5.2 Frozen conditions

- Protocols exactly P0/T10 and P3/T20.
- Seeds exactly `[0,1,2]`.
- Total 30 epochs per task.
- QMC-GC uses the already registered R341 configuration: N=10,000, S=64, full covariance, Bayes classifier, normalization flag on, `lambda_bi=2.95`, and all other frozen H6 settings unchanged.
- The QMC-GC run differs from the matched B0-H6WEIGHT config only by the existing registered `GLIA_H6_VARIANT=QMC-GC` and its internally validated quadrature mode. Do not change N, Z generation, seed derivation, Cholesky policy, adapter, loss, router, covariance processing or readout.
- Use the same clean source commit and environment for new P3 B0 and QMC-GC P3 runs. Reuse P0 baseline only if its recorded identity is exact and canonical recomputation succeeds.
- Candidate and baseline run seeds are paired by protocol and seed. Keep all logs, outputs, failures and retries; no seed replacement or best-attempt selection.
- Do not launch PGQ, any decision-loss arm, MC training control, hyperparameter search, or a new protocol.

### 5.3 Run order and failure handling

Recommended paired order: P0 seed0 candidate; P0 seed1; P0 seed2; then P3 seed0 B0 and QMC-GC; P3 seed1 B0 and QMC-GC; P3 seed2 B0 and QMC-GC. Any order is acceptable if identities are exact and the P3 baseline/candidate pairs share seed/config/budget.

A CUDA OOM or infrastructure failure must be preserved. Retry only the same protocol/seed/config/commit in a new attempt directory after resource conditions are resolved. A reproducible numerical failure is a candidate result, not grounds to silently add jitter or alter N.

### 5.4 Canonical metrics and hard 30ep gate

Recompute from raw task-by-stage accuracy matrices with `src/official_metrics.py`; do not trust aliases or summary-only metrics.

For **each** protocol independently, report all three seed values, mean, sample SD and paired differences against protocol-matched B0-H6WEIGHT. The 30ep eligibility gate is strict:
[
A_{last}(QMC\text{-}GC)>A_{last}(B0),\
A_{inc}(QMC\text{-}GC)>A_{inc}(B0),\
F_{last}(QMC\text{-}GC)<F_{last}(B0).
]
All three inequalities must hold on the 3-seed paired mean for both P0 and P3.

Also compute the frozen final-row per-task coverage gate from the three paired seed matrices:
- P0: at least 8/10 tasks with mean (QMC\text{-}GC-B0\ge0).
- P3: at least 16/20 tasks with mean (QMC\text{-}GC-B0\ge0).
Equality counts only for coverage; aggregate metric inequalities remain strict.

(P_w=A_{last}+F_{last}) is reported but is not an extra gate. Do not use F9/F10/F19/F20 as a substitute for canonical (F_{last}). Do not pool P0 and P3.

### 5.5 Deployed-readout and transport diagnostics

Use the corrected telemetry on the current code:
- actual branch `official_normalized_mahalanobis` before LEBT and `lebt_raw_ca_gate` after LEBT (or exact hybrid only if the frozen config explicitly activates it);
- corrected trained-stage indexing, class ranges, per-class counts/correct, old-query all-prototype accuracy, old-query old-prototype accuracy, new-query all-prototype accuracy, class-balanced true-class margins and old-vs-new confusion;
- verify telemetry predictions exactly match the actual primary `Appr.eval` predictions on a fixed deterministic batch; telemetry must not mutate state or alter canonical outputs.

Report diagnostics descriptively. Do not invent B0 margin comparisons if the reused P0 baseline and new P3 baseline do not have identical deployed-readout telemetry. The hard promotion gates remain the canonical metrics and task coverage above.

For the transport estimator, report Z hash/seed, birth and mapped state hashes, number of map calls, jitter/fallback, finite checks, mean/covariance estimates, transport time, host RSS and CUDA memory. Confirm QMC-GC clouds are regenerated and discarded; persistent cloud count must remain zero. If frozen-map calibration is available, report its result alongside the end-to-end results, but do not retrofit a new N or design.

### 5.6 Stop boundary

After all nine new jobs and the full evidence package are complete, stop and return to Brain. Do not start 200ep, even if every 30ep gate passes. Brain will make a separate promotion decision.

## 6. Decision tree after 30ep

| Result | Brain decision |
|---|---|
| QMC-GC passes all three aggregate metrics and 80% coverage separately on P0 and P3 | Candidate is eligible for a separate 200ep authorization; still no automatic promotion. |
| Aggregate metrics pass but P3 coverage is below 16/20 | No 200ep; QMC-GC has not demonstrated task-level protocol robustness. |
| A_last/A_inc improve but F_last fails on either protocol | No 200ep; retention/plasticity trade-off remains unresolved. |
| P0 passes and P3 fails, or vice versa | No protocol-specific retuning; reject cross-protocol generalization for this candidate. |
| QMC-GC does not reproduce its 10ep A_last/A_inc gains at 30ep | Close the candidate; do not increase N or tune the design. |
| Offline calibration shows no numerical advantage but 30ep canonical gates pass | Report the method as an empirically useful deterministic transport rule, not as a proven lower-error QMC estimator. |
| Numerical calibration and canonical results both fail | Reject the estimator hypothesis. |
| Source-path equivalence fails or a hidden training-path difference is found | Invalidate causal attribution; stop and return to Brain before any run. |

## 7. Future hypothesis only — not part of R344 execution

If QMC-GC fails, the next research branch should revisit decision-sufficient transport rather than another particle representation. The best candidate is a single old-Gaussian-support **centered relative-score consistency** objective for the actual deployed H6 readout.

For old support points (u_{ck}\sim\mathcal N(\mu_c^-,\Sigma_c^-)), let (s^-(u)) be the old-space score vector and (s^+(A_g(u))) the new-space score vector under the actual deployed raw-Mahalanobis-plus-Ca-gate readout. With (H=I-\mathbf1\mathbf1^\top/C_{seen}), a possible objective is
[
L_{DS}=\frac1{C_oK}\sum_{c\in C_o}\sum_{k=1}^K
\left\|H\left(s^+(A_g(u_{ck}))-
\operatorname{stopgrad}(s^-(u_{ck}))\right)\right\|_2^2.
]
If the centered score vectors agree exactly, all pairwise score differences and the argmax agree at those support points. If the reference top-two margin is (gamma), a pointwise bound (|H(s^+-s^-)|_\infty<\gamma/2) is sufficient to preserve the argmax there. Minimizing average squared error does not establish this uniform bound, nor does it prove the old-space reference decisions are true labels.

This idea is not ready for training because:
- the actual H6 score has a class-wise Ca gate and uses class-specific covariance inverses; do not substitute the full Gaussian score with log-determinant/prior terms;
- new classes need an old-space reference score, likely estimated by passing current-task features through the existing (D_g);
- the student score depends on transported means/covariances and their inverses, so a differentiable implementation must specify whether gradients pass through the moment and inverse-covariance path;
- the support-node budget and covariance rank must be sufficient, otherwise the loss is ill-conditioned or expensive;
- a reference-score consistency objective preserves the model's old pseudo-decisions, not necessarily the unknown true old labels.

Before any training, this would require a frozen-map, adapter-only offline kill test on a saved boundary checkpoint: compare the existing adapter objective with the same objective plus (L_{DS}), use independent held-out old-Gaussian draws, recompute the exact deployed score after transport, and test score agreement, old pseudo-label accuracy, old/new margins and current-task held-out accuracy. If it does not improve held-out score agreement without harming current-task performance, kill it. This is a future R345 design direction only; no code or experiments are authorized by this section.

## 8. Explicit non-changes

Do not:
- continue PGQ or retain its persistent cloud;
- change QMC-GC N, S, Z design, whitening, seed derivation, Cholesky, sample weights or moment estimator;
- add decision-preserving loss, Fisher, Jacobian, EWC, gradient projection, unit reset, controller or new trainable module;
- change H6 backbone, adapter architecture, (A_g/D_g) routing, optimizer, CE/KD/cycle/pair losses, APG, LEBT, Ca gate, covariance processing, classifier or evaluation;
- use old images, replay, external anchors, task ID, task position, fixed epoch schedule or protocol-specific parameters;
- rerun P0 baseline cells whose exact identities are verified;
- launch 200ep without a separate Brain authorization.

## 9. Executor deliverables

Before Stage-2:
1. Stage-0 source identity and code-path audit report.
2. Exact P0/P3 baseline-cell identity table.
3. Focused tests and full test suite result.
4. Optional frozen-map cubature calibration result or explicit `NOT_AVAILABLE`.
5. A clean commit and source manifest hash.

After Stage-2:
1. All nine run manifests and resolved configs.
2. Raw accuracy matrices and SHA256 hashes.
3. Canonical evaluator recomputation and per-seed/mean/SD table.
4. P0/P3 final-row per-task coverage table and 80% decision.
5. Correct deployed-readout telemetry and parity evidence.
6. Transport estimator diagnostics, memory/runtime and all failure/retry artifacts.
7. Append-only factual `research/ITERATION_LOG.md` entry and registry updates.
8. One concise conclusion per protocol and a stop for Brain review.

**No 200ep, no new loss, no hyperparameter search, no protocol modification is authorized by R344.**
