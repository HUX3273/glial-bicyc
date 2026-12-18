# R341 — Persistent Gaussian Quadrature State: Research Reconstruction and Executor Taskbook

**Status:** Brain-proposed, not yet implemented or experimentally validated.  
**Candidate mechanism:** persistent feature-space quadrature state (PGQ); one H6-internal state-transport change, no new loss.  
**Target:** test whether preventing repeated Gaussian re-projection improves actual old-task decisions and protocol-generalized continual-learning performance.  
**No 200ep authorization is included in this taskbook.**

## 0. Executive ruling

R340 establishes a real approximation defect but not its causal importance for benchmark accuracy:

- Repeated nonlinear pushforward followed by one-Gaussian moment projection creates large, calibrated, hop-dependent distribution/moment divergence.
- The exact deployed Gaussian Mahalanobis readout scores the continuous surrogate cloud worse than the Gaussian-projected cloud.
- The relation to real terminal task accuracy is not robust: task-level effects are weak or protocol-opposed, and P3 paired improvements in closure metrics do not translate into better accuracy.
- Therefore, another closure penalty, W2 loss, cycle loss, or generic pairwise geometry term is not justified.

**Best next bet:** change only the persistent state used to transport old class distributions. At class birth, initialize a fixed deterministic quadrature cloud from the existing stored Gaussian. At every subsequent boundary, push that same cloud through the exact saved H6 map (A_{g,t}), and estimate the stored mean/covariance from the pushed cloud. Do not replace the cloud by a newly sampled Gaussian after each task. Continue to expose only the existing single-Gaussian mean/covariance interface to the unchanged H6 readout.

This is a direct closed-loop test of R340's mechanism. It adds no loss, controller, predictor, old images, or training replay. The quadrature cloud is synthetic feature-space state used only by the already-existing distribution-transport step; it must never enter CE, bidirectional distillation, adapter optimization, or backbone gradients.

The strongest falsifier is also explicit: if PGQ reduces closure divergence but does not improve actual old-class validation decisions and the canonical P0/P3 metrics, then repeated Gaussian closure is not the useful performance lever we need. Do not keep the method merely because its moment diagnostics improve.

## 1. Evidence ledger and interpretation

### 1.1 R340 facts

R340 was an offline, read-only analysis of 18 R330 run cells (P0/P3 × B0-H6WEIGHT/C016/C017 × seeds 0/1/2), using 270 task-boundary bundles / 3,780 files.

Verified facts:

1. 270/270 bundles and 3,780/3,780 files passed SHA256 and byte-count verification. For 252 later-task bundles, `stats_pre(k)==stats_post(k-1)` exactly. The 18 run identities and canonical metrics were verified.
2. The actual H6 transport is `A_g(z)=z+(MLP(z)-z)P_A` on routed tasks and unwrapped `MLP(z)` on B0 / pre-router tasks. The state covariance path uses `shrink_cov(cov,0)=cov+1e-8I`; the readout precision was reconstructed to <=1e-6.
3. One-hop non-Gaussianity exceeds the calibrated design-null for substantial old-class fractions. Repeated closure causes moment divergence beyond identity floors in every run cell; run-level correlation with remaining hops is 0.91–0.98.
4. Under the saved Gaussian readout, the continuous pushforward cloud has lower old-class margins than the projected-Gaussian cloud in 99–100% of old classes. The counterfactual readout built from continuous-cloud moments changes the margin only modestly.
5. **Crucial negative evidence:** R340 did not establish a robust relation between closure metrics and real task-terminal accuracy. P0 associations are weak; P3 associations are protocol/arm dependent; C016/C017 can reduce closure more while failing to improve accuracy. R340's Level C is a synthetic feature-space readout diagnostic, not official accuracy.
6. C022 has no R330 transport bundles or task-local adapter snapshots, so its taskwise accuracy pattern cannot be attributed to closure. Do not infer a C022 causal story from R340.

R340 verdict remains `readout_divergence_without_robust_terminal_link` / `suggestive, not validated`.

### 1.2 Earlier evidence that constrains the design

- **R331-A:** exact gradient decomposition showed the D/CE interaction is real but no single global Euclidean conflict scalar explains it. C017's Fisher-geometry conflict pattern differs between P0 and P3. This argues against another global scalar controller.
- **C016/C017:** changing the D-router protection profile to predictive-Fisher importance did not improve the three-metric 30ep outcome. Do not simply repeat Fisher-weighted D protection.
- **C020/C021:** posterior-KL D anchoring failed at 30ep at both the original and dose-matched levels. Do not recycle posterior KL as the next candidate.
- **C022:** angular D anchoring gave strong acquisition gains but worse F_last; its 30ep task-terminal coverage was only 5/10 on P0 and 13/20 on P3. This is a stability/plasticity trade-off, not a solution.
- **ECAF-R2/R3:** generic A-support distribution / D∘A composition objectives and pairwise old-class geometry constraints did not establish a useful retention improvement. Do not add a generic cycle or pairwise Mahalanobis loss.

### 1.3 Why PGQ is a cleaner test than another loss

PGQ changes one mathematical object: the recursion used as the source distribution at the next task boundary.

Current recursion:
[
G_{c,k}=mathcal N(mu_{c,k},Sigma_{c,k}),qquad
X_{c,k}=A_{g,k}(X),quad Xsim G_{c,k-1},
]
[
(mu_{c,k},Sigma_{c,k})=operatorname{Moments}(X_{c,k}),
]
then the next task samples again from this fitted Gaussian. Every boundary discards all higher-order information in the pushed cloud.

PGQ recursion:
[
X_{c,b}simmathcal N(mu_{c,b},Sigma_{c,b})quad	ext{(one-time deterministic quadrature at class birth)},
]
[
X_{c,k}=A_{g,k}(X_{c,k-1})quad	ext{for each later boundary},
]
[
mu_{c,k}=operatorname{mean}(X_{c,k}),qquad
Sigma^{raw}_{c,k}=operatorname{Cov}(X_{c,k}).
]
The readout still receives the existing Gaussian summary derived from these moments, with exactly the existing covariance processing. The persistent cloud is used only as the next transport input; it is not fed to any training loss.

PGQ tests whether the lost higher-order structure matters to the *closed-loop* H6 trajectory, without adding a second learning objective or changing the deployed classifier family.

## 2. Literature synthesis: what transfers and what does not

### 2.1 Nonlinear Gaussian propagation

The unscented transform / sigma-point literature [Jul00, Jul04, Wan00b] provides the mathematical basis for propagating moments through nonlinear maps using deterministic quadrature rather than local first-order linearization. It improves numerical moment propagation under finite computation; it does **not** guarantee class-label, ranking, margin, or classification-risk preservation.

Assumed-density filtering [Dar17] formalizes moment projection onto a tractable family. Repeated projection is a modeling choice, not an associative identity. Once a nonlinear map creates skewness, kurtosis, or multimodality, replacing the pushed distribution by one Gaussian removes information that later nonlinear maps can transform into first and second moments.

R340 is a project-specific empirical instance of this general issue. PGQ is not claimed to be a new filtering theorem; it is a bounded-memory test of retaining a deterministic quadrature state across the H6 transport chain.

### 2.2 Exemplar-free Gaussian learners

AdaGauss [Ryp24] is the closest implementation precedent: it stores class Gaussian statistics, fits a nonlinear adapter on current-task paired features, samples old Gaussian support, maps it, and refits moments at each task. It uses (N=10{,}000) samples in its reported setup. Its empirical gains do not isolate the effect of repeated closure, and it does not retain the pushed non-Gaussian support across stages.

BiCyc [Xu26b] learns bidirectional adapters on current-task feature pairs and transports stored Gaussian statistics by sampling and moment matching. Its decision-stability argument is conditional: score changes must remain below the existing class margin. Current-pair cycle/alignment losses do not prove that the old Gaussian support is accurately transported.

EFC++ [Mag25, IJCV] separates feature-drift regularization from prototype rebalancing. Its EFM is a predictive-sensitivity metric averaged over current-task inputs; it is not a direct old-posterior or old-margin preservation guarantee. Its oracle analysis identifies old-mean estimation as a major bottleneck. This supports the need to distinguish feature sensitivity, state estimation, and decision quality rather than treating them as one metric.

ADC [Gos24, CVPR] uses current images perturbed toward stored old prototypes to estimate drift. It is useful evidence that current-task support may not cover old-class neighborhoods, but it requires image-gradient attacks and does not fit the strict feature-state-only PGQ mechanism.

### 2.3 Decision fidelity versus moment fidelity

The moment-bound literature [Fri11b] establishes that first two moments alone can be consistent with substantially different Bayes errors. QDA error bounds [Kab24] target the decision rule under a specified true Gaussian, but require class parameters that H6 does not know for old tasks.

DPR [Zhu26] is a recent preprint, not peer-reviewed evidence. It preserves centered old-class relative logits on current-task inputs and separately transports Gaussian statistics. Its key lesson is that decision fidelity is a different target from moment fidelity. Its support is still current-task inputs, its readout is a calibrated linear head rather than H6's Gaussian Mahalanobis classifier, and the combined ablation does not establish that the decision term transfers to H6.

Keep Moving [Ant23b, CoLLAs] decomposes feature changes into readout-visible and readout-null components. It gives causal evidence in a linear model and approximate evidence in a deep network. The functional subspace is readout-dependent and data-dependent; it is not interchangeable with H6's LEBT spectral masks or APG activity covariance.

**Implication for this experiment:** PGQ should not claim that improved moments guarantee improved decisions. The taskbook therefore adds evaluation-only measurements on actual old validation samples. Those measurements are not used for optimization or selection of training batches; they test whether the synthetic R340 signal bridges to the deployed classifier.

### 2.4 Plasticity and task protocol

Loss of plasticity work [Doh24, Nature] shows that continual optimization can lose the capacity to learn new tasks, but its continual-backpropagation reinitialization is a separate mechanism family and is not compatible with this single H6 state-update experiment.

Optimal protocol theory [Mor24] shows that task similarity and the evolving learning state can change the stability/plasticity optimum. Its teacher–student assumptions and task-selection controller do not transfer as a direct CIFAR-100 formula. For PGQ, the practical implication is only that P0 and P3 must be evaluated separately; no protocol-specific coefficient or task-indexed schedule is allowed.

## 3. Source-grounded H6 implementation path

Verified on Executor HEAD `df4a865674f4e839f3251ed3bc43925a60f36481`:

- `src/approach/bicyc.py:339` — task loop calls backbone training, then `adapt_distributions` for old classes, then `create_distributions` for new classes, then rebuilds `covs_inverted`.
- `src/approach/bicyc.py:549` — `create_distributions` estimates new class means/covariances from current-task training images (and flips), then appends them.
- `src/approach/bicyc.py:595` — official baseline adapter path samples `self.N` points from each stored Gaussian and maps them through the adapter.
- `src/approach/bicyc_lebt.py:996` — H6 override `_adapt_routed`; it fits the task-local adapter on current-task paired features and then performs the actual old-Gaussian transport.
- `src/approach/bicyc_lebt.py:1199` — current H6 state write samples `self.N` points from each old Gaussian, applies `A_g), then stores sample mean/covariance.
- `src/approach/bicyc.py:681` — deployed Bayes evaluation uses `covs_inverted) and Mahalanobis distance; keep this readout unchanged.
- `src/approach/bicyc.py` constructor default is `N=10000), `S=64), `adaptation_strategy="full"`, `normalize=False`; actual resolved run config must still be verified and recorded.
- The readout path uses `argmin) Mahalanobis distance; do not add log-determinants, class priors, softmax calibration, or a new classifier family in this candidate.

The H6 path inherits new-class creation from the official class. Therefore the implementation needs a H6-local initialization hook after new classes are appended, and a H6-local persistent-state transport path inside `_adapt_routed`. Do not modify the official B0 implementation.

## 4. Candidate definition — Persistent Gaussian Quadrature (PGQ)

### 4.1 State

For each class c, retain a fixed `N × S` float32 tensor (X_c) on CPU. It is a synthetic quadrature representation of the current class state, not an image or a stored training feature exemplar.

- (N) must equal the resolved H6 `self.N` (expected 10,000); (S) must equal 64.
- Generate one deterministic standard-normal quadrature matrix (Zinmathbb R^{N	imes S}) per run using a scrambled Sobol design, inverse-normal transform, centering and whitening so its empirical mean is zero and unbiased covariance is identity within numerical tolerance.
- The Sobol seed is derived only from the run seed and feature dimension. It must not depend on task index, protocol ID, class age, or future information. Use a local generator / SobolEngine; do not advance global training RNG.
- At class birth, initialize (X_c=mu_c+ZL_c^	op), where (L_c) is the exact Cholesky factor of the already stored class covariance using the existing safe-Cholesky convention.
- Keep the quadrature cloud in float32 on CPU; move one class cloud to the active device for the existing adapter forward, then move the mapped cloud back to CPU. Do not keep all old clouds on GPU.
- The persistent cloud is the transport state. The Gaussian mean/covariance remains the only state consumed by the existing readout.

Memory estimate at 100 classes, N=10,000, S=64, float32: 256,000,000 bytes (~244 MiB), plus one shared (Z) (~2.44 MiB). Record measured host/GPU memory and transport wall-time. Do not silently reduce N.

### 4.2 PGQ update

For every old class c at task boundary k:

1. Load its persistent (X_{c,k-1}).
2. Compute (X_{c,k}=A_{g,k}(X_{c,k-1})) using the exact task-local routed adapter, in eval mode and under `torch.no_grad()`.
3. Compute (mu_{c,k}) and unbiased (Sigma^{raw}_{c,k}) from (X_{c,k}).
4. Apply the existing state write unchanged: `shrink_cov`, optional diagonalization (though the registered run should be full covariance), optional enabled H6 covariance hook, and the existing `covs_raw` update semantics.
5. Store (X_{c,k}) as the persistent cloud for the next task.
6. Rebuild `covs_inverted` through the existing code path. No readout changes.

At new-class birth, after inherited `create_distributions` appends its mean/covariance, initialize that class's (X_c) from the new Gaussian using the same (Z). Do not use old images, old feature exemplars, or class-specific learned parameters.

### 4.3 Matched QMC-GC control

Add one non-candidate control mode, `qmc_gaussian_closure`, to isolate persistence from the QMC estimator:

- It uses the exact same (Z), N, Cholesky convention, adapter, moment estimator, covariance processing and readout as PGQ.
- At each task boundary it regenerates (X_{c,k-1}=mu_{c,k-1}+ZL_{c,k-1}^	op) from the *currently stored single Gaussian*, maps that cloud through (A_{g,k}), computes moments, and discards the cloud.
- PGQ and QMC-GC differ only in whether the pushed quadrature cloud is retained or replaced by a Gaussian reconstruction before the next map.
- This is a diagnostic control, not a second candidate. It is needed because otherwise QMC-vs-Monte-Carlo integration quality would be confounded with persistent-vs-projected state.

The official B0-H6WEIGHT remains the formal performance baseline and must be reused by exact identity when available. Do not retrain a baseline merely to create a QMC control.

### 4.4 Strict non-changes

Do not change:

- backbone architecture, optimizer, learning rates, losses, adapter architecture, LEBT (P_A/P_D), APG, readout, covariance shrinkage, task order, data loader, epochs, or class weighting;
- any CE / bidirectional / cycle / pair / APG / glial loss or gradient;
- `self.N`, except that the resolved config must be verified as 10,000;
- task IDs, task positions, class-age schedules, protocol-specific constants, fixed epoch windows, future information;
- old image replay, old feature exemplars, or any PGQ use in a training loss.

The only algorithmic difference between PGQ and QMC-GC is persistence of the quadrature cloud across task boundaries.

## 5. Required implementation and diagnostic tests

Before any training:

1. **Identity test:** task-0 PGQ initialization and QMC-GC initialization produce the same cloud hashes and moments for each class.
2. **Moment test:** empirical mean/covariance of (Z) are zero/identity within a predeclared numerical tolerance; report exact errors and SHA256.
3. **Affine test:** for random well-conditioned affine (A(z)=Wz+b), the PGQ mapped cloud's moments agree with analytic (Wmu+b), (WSigma W^	op) within finite-quadrature tolerance. Include a rank-deficient / near-singular stress case that must fail closed rather than silently jitter beyond the existing safe-Cholesky policy.
4. **State-write parity:** PGQ and QMC-GC must produce identical state after an identity adapter to numerical tolerance.
5. **Mechanism test:** for a fixed nonlinear GELU MLP, PGQ and QMC-GC must agree at the first hop (same initial cloud) and separate after at least two hops; record (Deltamu,DeltaSigma), Bures/W2, skew/kurtosis and hashes.
6. **No-training-path test:** assert no persistent cloud tensor requires gradients; no call path from PGQ state enters CE, KD, adapter optimizer, or backbone optimizer. PGQ mapping must be under `no_grad`.
7. **RNG isolation:** PGQ/QMC generation must not alter global CPU/CUDA RNG state; identical run seed/config yields identical quadrature hash.
8. **Serialization / integrity:** include quadrature seed, N, S, dtype, cloud count, state hashes and per-task hashes in append-only diagnostics. If checkpoint resume is supported, persist the cloud; otherwise fail closed on unsupported mid-run resume.
9. **Regression:** official H6 path with PGQ disabled must be bitwise/metric-equivalent to the frozen path. Do not modify B0.

No train run until all tests pass and the exact resolved configuration is recorded.

## 6. Actual-decision diagnostics — evaluation only

R340's Level C is synthetic. To bridge it to the deployed classifier, add optional evaluation-only telemetry to the same candidate/control code path:

- For each evaluation sample, compute the exact existing Mahalanobis scores (s_c=-d_c).
- Record true-class score margin (m_y=s_y-max_{c
e y}s_c), correct/incorrect count, and mean/median margin by true class.
- Report old-class-only accuracy, all-seen accuracy, old-vs-new confusion, and per-class margins at each task boundary.
- Do not store images or feature vectors; only aggregate counts/moments/margins. Do not backpropagate, update BN, change model state, or feed these diagnostics to any optimizer/controller.
- The canonical task-level accuracy matrix and official A_last/A_inc/F_last remain the acceptance metrics. Per-class telemetry is explanatory only.

This is the decisive bridge: if PGQ's synthetic closure metrics improve but actual old-class margins/accuracy do not, the closure hypothesis is falsified as a useful performance mechanism.

## 7. Experimental schedule and promotion tree

### Stage 0 — implementation/preflight

- Implement PGQ and QMC-GC on a clean branch based on the current Executor HEAD.
- Record exact code diff; only H6 state transport + new-class quadrature initialization + evaluation-only telemetry may differ.
- Verify run config: P0/P3, seeds 0/1/2, N=10,000, S=64, full covariance, Bayes classifier, normalization flag, `lambda_bi=2.95), exact H6 base config, and all unrelated H6 flags identical to B0-H6WEIGHT.
- Verify official B0-H6WEIGHT 10ep and 30ep baselines by commit/source-manifest/config/protocol/seed. Reuse exact identities. If any required baseline cell is absent or not identity-matched, stop and report the missing cell; do not rerun it without Brain authorization.
- Run tests 1–9 and one task-0/one-boundary non-training smoke only.

### Stage 1 — 10ep screen

Run PGQ and QMC-GC for P0/P3 × seeds 0/1/2 (12 runs total). No 200ep.

Report:
- canonical three metrics and paired deltas vs the exact B0-H6WEIGHT 10ep baseline;
- PGQ vs QMC-GC paired deltas;
- per-task terminal accuracy;
- per-class true-label margins / old-only accuracy;
- closure metrics and QMC calibration;
- per-task runtime and memory;
- all run identities and source hashes.

10ep is not the final scientific gate. Do not require all three metrics to beat B0 here. Stop only for code/identity/metric errors, non-finite or singular-state failures, a clearly catastrophic old-class collapse, or failure of the intended persistent-state mechanism to activate. Otherwise advance both arms to 30ep.

### Stage 2 — 30ep screen

Run PGQ and QMC-GC for P0/P3 × seeds 0/1/2 (12 runs total), total epoch budget 30 per task, not 10+30.

Reuse the exact 30ep B0-H6WEIGHT runs if identities match. Recompute all metrics with `src/official_metrics.py`.

For each protocol separately, report:
- (A_{last}, A_{inc}, F_{last}, P_w), per seed, mean, sample SD and paired deltas vs B0;
- all per-task terminal accuracy margins for all three seeds;
- coverage (Coverage[p]) defined in `EXPERIMENT_PROTOCOL.md`;
- old-class-only and all-seen accuracy, per-class true-label margins and old-vs-new confusion;
- PGQ vs QMC-GC paired comparisons;
- closure and distribution diagnostics, QMC sampling calibration, memory and runtime.

**200ep eligibility is unchanged and strict:** on both P0 and P3, PGQ must pass the three-metric G30 gate and the 80% per-task terminal-accuracy coverage gate (P0 >=8/10, P3 >=16/20). Equality counts only for the per-task coverage statistic; the three aggregate metric inequalities remain strict. If either protocol fails either gate, no 200ep.

### Stage 3 — Brain review only

Executor does not start 200ep under this taskbook. Return the full Stage-2 evidence to Brain.

Brain's promotion decision will consider:
1. Did PGQ reduce closure divergence relative to QMC-GC beyond the calibrated numerical/sampling floor?
2. Did actual old-class margins and old-only accuracy improve, not merely synthetic margins?
3. Did the full canonical metrics and 80% coverage pass separately on P0/P3?
4. Did the effect survive the QMC-GC control, showing it is persistence rather than QMC integration quality?
5. Did the effect remain stable without protocol-specific tuning?

If PGQ reduces closure but not actual old-task accuracy, reject the mechanism for the mainline. If PGQ improves actual old decisions but not global old-vs-new performance, report the remaining failure as cross-task routing/calibration; do not add another mechanism in this candidate. If PGQ fails to reduce closure relative to QMC-GC, implementation or hypothesis is falsified. If it passes all gates, Brain may issue a separate 200ep authorization.

## 8. Risks and pre-registered falsifiers

| Risk | Falsifier / interpretation |
|---|---|
| The Gaussian projection is beneficial regularization rather than harmful approximation | PGQ reduces closure but worsens actual old margins/accuracy; reject PGQ. |
| R340 synthetic continuous cloud is not representative of old test features | PGQ changes synthetic metrics but not actual per-class margins; reject the closure-to-decision bridge. |
| QMC accuracy, not persistence, explains any effect | PGQ and QMC-GC perform similarly; no persistence-specific claim. |
| Persistent cloud is numerically or memory unstable | Non-finite moments, Cholesky fallback beyond existing policy, excessive memory/time; stop. |
| Current-task adapter extrapolation remains the dominant error | PGQ improves transport moments but not actual old-class decisions; return to support/decision fidelity research, not another closure penalty. |
| Protocol effects are different | P0 and P3 disagree; no cross-protocol averaging or protocol-specific retuning. |

## 9. Brain conclusion

PGQ is the best next *single-mechanism falsifiable test* because it directly removes the repeated Gaussian projection identified by R340 while leaving the adapter, backbone, losses, readout and task schedule unchanged. It is intentionally a risky test: R340's Level C result warns that the continuous cloud may be harder for the current Gaussian readout than its projected counterpart. That warning is not a reason to avoid the experiment; it is the reason to measure real old-class decisions and to refuse promotion on moment diagnostics alone.

No additional loss, controller, Gaussian mixture classifier, old-image replay, feature replay into training, or task-specific schedule is authorized.
