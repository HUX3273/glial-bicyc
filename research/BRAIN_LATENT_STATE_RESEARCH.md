# Latent State Structure in Long-Horizon H6 Learning
**Research Brain memo / R329 offline diagnostic proposal**  
Date: 2026-12-17  
Base: \`executor/h6-autoresearch\` @ \`bd4126b3f92d1d2ed730575847b619507eacb7e0\`  
Branch: \`brain/latent-state-research\`

## 1. Research question and verdict

Question: does long-horizon continual-learning performance depend on a history-dependent internal state that determines which update directions remain functionally accessible to the incoming task, rather than on one static protection constraint?

**Working hypothesis (not established):** H6's long-horizon bottleneck is a coupled state of (i) task-conditioned accessible update capacity, (ii) overlap between incoming-task learning directions and old-readout-sensitive directions, and (iii) compatibility of transported old-class Gaussian statistics with the evolving representation. A fixed protection basis can preserve a local old-task geometry yet gradually restrict useful future updates or become misaligned as the representation/readout evolves.

This is not a replacement of the H6 objective. It is a proposed explanatory mechanism for why local protection can produce an early benefit and a later loss. Final target remains beating protocol-matched official BiCyc/B0 on A_last, A_inc and F_last in P0 and P3.

## 2. Selected literature: exactly ten

All ten below have accessible full text in the Undermind workspace and a peer-reviewed publication/acceptance record. They were selected for complementary causal layers, not because every method should be copied into H6.

1. **Dohare et al., “Loss of plasticity in deep continual learning,” Nature 632 (2024).** DOI: https://doi.org/10.1038/s41586-024-07711-7. Full text and code: https://github.com/shibhansh/loss-of-plasticity.  
   Question: can a network lose the ability to learn new tasks even apart from forgetting? Answer: yes; utility-tracked selective unit replacement can maintain plasticity in the tested long streams. Mathematical state: per-unit contribution-utility EMA, age/maturity, replacement accumulator. Main lesson: learning capacity is a changing state, not implied by old-task accuracy. Limit: CIFAR-100 class-incremental experiment continues training on all seen classes; it is not exemplar-free CIL. Unit replacement is not an H6 proposal.

2. **Joudaki et al., “Barriers for Learning in an Evolving World: Mathematical Understanding of Loss of Plasticity,” ICLR 2026.** Paper: https://proceedings.iclr.cc/paper_files/paper/2026/hash/511c7fd69db9f1ce7492a57285975849-Abstract-Conference.html. Code: https://github.com/ajoudaki/loss-of-plasticity.  
   Question: why can gradient descent become unable to learn after a long stream? Answer: gradient trajectories can become trapped on invariant manifolds, including frozen-unit and cloned-unit manifolds. Mathematical paradigm: gradient tangency to a manifold, \nabla L(theta) in T_theta M, with exact conditions for invariance; rank loss is a symptom, not proof of a trap. Limit: exact results require restrictive saturation/cloning conditions; it does not test H6's Gaussian readout or transport. Transfer: test whether H6's actual update vector is increasingly confined to a restricted subspace, not merely whether feature rank falls.

3. **Shan, Li & Sompolinsky, “Order parameters and phase transitions of continual learning in deep neural networks,” PNAS 123(6), e2501899123 (2026).** DOI: https://doi.org/10.1073/pnas.2501899123. Code: https://github.com/hzshan/gp_continual_learning.  
   Question: which task relations and architecture variables determine forgetting and anterograde interference? Answer: task-relation order parameters, including relevant-feature and rule similarity, predict distinct continual-learning regimes; multi-head settings exhibit phase transitions. Mathematical paradigm: statistical mechanics, overlap/order parameters and phase boundaries. Limit: symmetric task relations and simplifying width/load assumptions; multi-head theory is not exemplar-free shared-head CIL. Transfer: protocol changes may change task geometry, so T10/T20 should be compared by measured state/order parameters rather than task index.

4. **Mori, Sarao Mannelli & Mignacco, “Optimal Protocols for Continual Learning via Statistical Physics and Control Theory,” ICLR 2025.** Official proceedings: https://proceedings.iclr.cc/paper_files/paper/2025/hash/948b1c9d660d7286dd767cd07dabd487-Abstract-Conference.html.  
   Question: can task scheduling and learning-rate policies be derived from learning dynamics rather than heuristics? Answer: yes, in a solvable teacher-student model, optimal control uses the evolving overlap state and a backward costate; a focus-then-revision pattern can outperform naive interleaving. Mathematical paradigm: exact limiting ODEs plus Pontryagin optimal control. Limit: synthetic high-dimensional model, task selection/replay assumptions, and costate uses a known finite-horizon objective; no H6-ready online policy. Transfer: decisions should depend on measured current state, not a fixed task-position schedule.

5. **Anthes et al., “Keep Moving: Identifying Task-Relevant Subspaces to Maximise Plasticity for Newly Learned Tasks,” CoLLAs 2024.** Paper: https://arxiv.org/abs/2310.04741. Code: https://github.com/KietzmannLab/keep-moving.  
   Question: are all representation changes harmful to old-task function? Answer: no. Changes in the old readout-visible range can affect outputs; changes in the readout-nullspace can preserve the old mapping while leaving room for new learning. Mathematical paradigm: orthogonal range/nullspace projection; direct causal manipulation in a linear model. Limit: deep nonlinear estimate is approximate and task-gradient/data dependent; experiments mainly use task-specific heads. Transfer: adapt the functional-range diagnostic to H6's single shared Gaussian/Mahalanobis readout; because H6 scores may be quadratic, use score Jacobians (and where needed Hessian features), not a naive linear-head projection.

6. **Kim et al., “Measuring Representational Shifts in Continual Learning: A Linear Transformation Perspective,” ICML 2025, PMLR 267.** Proceedings: https://proceedings.mlr.press/v267/kim25p.html. Code: https://github.com/yjkim-stat/Measuring-Representational-Shifts-in-Continual-Learning.  
   Question: how can representation change be measured without confusing coordinate change with loss of useful information? Answer: paired features at two checkpoints can be aligned by a single linear map; the held-out alignment residual is a representation-discrepancy proxy for linear-probe forgetting. Mathematical paradigm: minimax linear alignment and a bound under explicit assumptions. Limit: estimator details are not fully specified; the map need not be orthogonal/well-conditioned; no Gaussian-moment guarantee. Transfer: fit an affine/linear map on one split, evaluate on held-out paired features, then test whether old Gaussian means/covariances transform consistently.

7. **Bonnet et al., “Bayesian continual learning and forgetting in neural networks,” Nature Communications 16, 9614 (2025).** DOI: https://doi.org/10.1038/s41467-025-64601-w. Full text available; paper declares software at a GitHub repository (the PDF text does not expose its exact URL).  
   Question: how can a learner preserve plasticity without accumulating historical constraints forever? Answer: MESU treats per-weight uncertainty as a plasticity state and uses a finite recent-data window to prevent variance collapse. Mathematical paradigm: mean-field Gaussian posterior, uncertainty-scaled gradient updates and controlled forgetting. Limit: equal-marginal-likelihood and mean-field assumptions; expensive weight sampling; CIFAR experiment uses task-specific heads, not strict exemplar-free CIL. Transfer: an internal state can govern how much parameters remain plastic, but H6 should test representation/readout accessibility rather than copy Bayesian weight sampling.

8. **Magistri et al., “EFC++: Elastic Feature Consolidation with Prototype Re-balancing for Cold Start Exemplar-free Incremental Learning,” International Journal of Computer Vision 134, 454 (2026).** DOI: https://doi.org/10.1007/s11263-026-03018-4. Accepted 2026-08-24, published 2026-09-28. Code: https://github.com/simomagi/elastic_feature_consolidation.  
   Question: how can feature drift be controlled without freezing a cold-start backbone or corrupting Gaussian prototypes? Answer: an Empirical Feature Matrix (EFM) defines a feature-space pseudo-metric; feature learning is decoupled from post-training prototype rebalancing. Mathematical paradigm: local predictive Fisher/second-order metric on feature changes plus Gaussian prototype updates. Limit: estimated old means remain imperfect; paper finds mean estimation more important than covariance estimation in its ablations; streams up to 20 steps. Transfer: separate backbone learning from classifier/statistic settlement and measure whether old-class mean error dominates covariance error. Do not duplicate EFC++ as an external H6 module.

9. **Xu & Krawczyk, “Two-Way Is Better Than One: Bidirectional Alignment with Cycle Consistency for Exemplar-Free Class-Incremental Learning,” ICLR 2026.** Proceedings: https://proceedings.iclr.cc/paper_files/paper/2026/hash/c1e16692b361782abafe936bd7ac2d75-Abstract-Conference.html. Code: https://github.com/HXuSz11/BiCyc_ICLR2026.  
   Question: how can Gaussian prototypes be transported as a backbone changes without one-way projection bias accumulating? Answer: jointly learn forward/backward maps with cycle consistency and gradient routing; the paper derives whitened cycle-error and approximate log-odds stability bounds. Mathematical paradigm: bidirectional transport, cycle consistency, Gaussian mean/covariance perturbation. Limit: current-task paired support is used to fit maps, while old Gaussian support is extrapolated; guarantees are local/on-support and rely on centered/full-rank/Gaussian assumptions. It does not explain C017's 10ep-to-30ep reversal.

10. **Kirkpatrick et al., “Overcoming catastrophic forgetting in neural networks,” PNAS 114 (2017).** DOI: https://doi.org/10.1073/pnas.1611835114. Community implementations: https://github.com/moskomule/ewc.pytorch and https://github.com/ContinualAI/avalanche.  
    Question: can old knowledge be protected without retaining old examples? Answer: approximate posterior precision via diagonal Fisher and penalize movement of important parameters. Mathematical paradigm: Laplace approximation and accumulated parameter-importance state. Limit: diagonal Gaussian approximation misses parameter correlations and can overestimate “unimportant” directions; Atari system also includes task inference and replay. Transfer: importance is a state estimate, not ground truth; accumulated protection may become overconfident.

**Not selected despite relevance:** the accepted NeurIPS 2025 “The Dual Nature of Plasticity Loss in Deep Continual Learning” is highly relevant (FTLE separates representation-collapse and chaotic-generalization failure), but its full text was not available in the workspace during this review. It is not falsely presented as fully read. The 2026 preprints on spectral collapse, optimization readiness and occupied-subspace tracking are also excluded from the peer-reviewed ten pending venue verification.

## 3. Synthesis: what the papers jointly imply

Three distinct objects must not be conflated:

- **Capacity:** how many useful directions exist in the current representation/curvature geometry.
- **Accessibility:** how much of the incoming task's update signal can actually move through those directions under H6's current operators.
- **Functional compatibility:** whether the old-class decision function and Gaussian statistics remain valid after the representation moves.

Rank alone measures neither accessibility nor functional compatibility. A Fisher importance basis alone measures old-readout sensitivity, not whether the incoming task needs those same directions. A low transport loss on current-task pairs does not prove accurate extrapolation to old-class Gaussian support.

## 4. Source audit of current H6 implementation

Inspected current \`executor/h6-autoresearch\` at R328 HEAD \`bd4126b3f92d1d2ed730575847b619507eacb7e0\`:

- \`src/approach/lebt_controller.py\`: \`build()\` constructs the old-space basis and \`P_D\); C016/C017 predictive Fisher basis is computed from stored old Gaussian means and official Mahalanobis precision matrices. \`P_D\) is a full 64x64 operator, not merely a diagonal covariance mask.
- \`src/approach/bicyc_lebt.py\`: \`_distill_routed()\` consumes the built \`P_A/P_D\) routers during bidirectional distillation; \`_adapt_routed()\` trains the old-to-new adapter on current-task paired features and applies it to stored old Gaussians.
- \`src/approach/bicyc_lebt.py\`: optional \`GLIA_DUMP_STATE_DIR\` stores task-boundary \`means\`, \`covs\`, \`covs_raw\`, and \`task_offset\`; optional \`GLIA_SAVE_MODEL_DIR\` stores model checkpoints.
- \`src/approach/bicyc_lebt_apg.py\`: APG evaluates Gaussian/Mahalanobis logits and can route feature gradients at the shared 64-D representation tensor.
- \`src/approach/h6_invariant_ops.py\`: C016 predictive Fisher is a prototype-quadrature categorical Fisher of the exact Mahalanobis readout, evaluated at stored old-class means. It does not use the incoming task's gradient covariance in its basis construction.

Important distinction: C016/C017's Fisher profile is an old-readout sensitivity estimate. It is not yet a measurement of the overlap between old-readout-sensitive directions and the current task's useful gradient directions. That missing interaction is the key offline diagnostic.

## 5. R328 interpretation

R328 reported C017 30ep screen failure on both P0 and P3 after positive 10ep screens. The C017 mechanism was active on 60/60 eligible builds and dose-conservation assertions passed. At 30ep, both protocols had lower A_last/A_inc and worse F_last than matched B0; it also underperformed C016 in the same direction. Fisher K90 was much more concentrated than covariance K90 (P0 9.87 vs 40.87; P3 8.93 vs 26.38).

This establishes a mechanism-active performance failure for the tested dose-matched Fisher-profile substitution. It does **not** establish that Fisher is generally bad, that the state hypothesis is true, or that representation rank caused the failure. The 10ep-to-30ep reversal motivates checking state trajectories before designing another constraint.

## 6. Proposed latent-state measurements

At task boundary \(t\), define:

1. Old-readout sensitivity \(F_t\): the existing predictive-Fisher/Gauss-Newton metric of the current old-class Gaussian readout in the current feature coordinates.
2. Incoming-task gradient covariance \(G_t = \mathbb E[g_t g_t^\top]\), where \(g_t=\partial L_{\mathrm{new}}/\partial z\) is computed on current-task training batches at a frozen checkpoint, with no optimizer step.
3. Readout-visible incoming-gradient fraction:
   \[
   \chi_t = \frac{\operatorname{tr}(P_{F_t}G_tP_{F_t})}
                  {\operatorname{tr}(G_t)+\epsilon}.
   \]
   Here \(P_{F_t}\) is a pre-registered top-eigenspace projector of \(F_t\); report rank sensitivity and avoid tuning the rank on final metrics.
4. Readout-nullspace accessible fraction:
   \[
   a_t = \frac{\operatorname{tr}((I-P_{F_t})G_t)}
                 {\operatorname{tr}(G_t)+\epsilon}=1-\chi_t
   \]
   for an orthogonal projector. This is an energy fraction, not a guarantee that the corresponding update improves generalization.
5. Finite-budget trainability \(q_t(k)\): on a cloned checkpoint only, apply \(k\in\{1,10,100\}\) gradient steps to a fixed current-task training subset and measure held-out current-task loss reduction. No checkpoint used for official results is modified.
6. Readout/transport mismatch \(m_t\): on a post-hoc diagnostic split, compare transported old-class Gaussian moments against old-class features extracted by the current checkpoint. Use held-out old-class test examples only for retrospective measurement; never feed them into training, candidate selection or any adaptive rule. Report mean and covariance error separately.

Also log the existing state variables: Fisher/covariance spectra, K90, P_D eigenvalues/trace, actual/expected dose, APG operator, feature PR/effective rank, Gaussian covariance condition numbers, and per-task old/new accuracy decomposition.

## 7. R329 Executor taskbook — offline only, no training candidate

**Goal:** determine whether an early state transition in \((F_t,G_t,\chi_t,a_t,q_t,m_t)\) precedes C017's 10ep-positive / 30ep-negative reversal, and whether it distinguishes C016, C017 and matched B0.

### Inputs to reuse
- R326/R327 C017 10ep and R328 C017 30ep artifacts.
- R325 C016 30ep artifacts.
- Exact P0/P3 B0-H6WEIGHT matched baseline artifacts already registered.
- Existing task-level \`acc_tag\` matrices, canonical evaluator, model checkpoints and \`GLIA_DUMP_STATE_DIR\` files where present.
- No baseline reruns. No new candidate. No 200ep.

### Analysis sequence
1. **Inventory first:** list exact checkpoint, matrix, JSONL, state-dump and config identities available for each protocol/seed/budget. Do not assume state dumps/checkpoints exist; report missing artifacts explicitly.
2. **Recompute metrics:** use the canonical official evaluator from complete task-level matrices. Confirm \`A_last\`, \`A_inc\`, \`F_last\`, and `P_w` reproduce recorded summaries. Keep P0/T10 and P3/T20 separate.
3. **Separate acquisition from retention:** from each matrix, calculate current-task/new-class acquisition and old-class retention by task boundary. Locate the earliest task where C017 diverges from matched B0 and C016. Do not infer this from aggregate A/F alone.
4. **Reconstruct old geometry:** from saved \`means/covs/covs_raw\` and JSONL, recompute Fisher and covariance spectra, K90, P_D trace/eigenvalues, dose, and their temporal changes. Confirm whether the stored Fisher basis and the basis used by P_D are the same object and in the same coordinate system.
5. **Frozen gradient probes:** only if exact checkpoint + task data + code identity are available, run forward/backward-only probes (no optimizer step) on current-task training batches to estimate \(G_t\), \(\chi_t\), \(a_t\), gradient norm/reliability, and the actual APG/LEBT routed-gradient effect. Use deterministic fixed batches and save hashes. Do not use future-task data.
6. **Trainability probes:** on cloned checkpoints only, run 1/10/100-step adaptation probes on a fixed current-task subset, with the original checkpoint untouched. Report train loss and held-out current-task loss separately. This is a diagnostic, not a benchmark run.
7. **Transport diagnostic:** if the required checkpoints and retrospective test split are available, measure old-class feature displacement and Gaussian mean/covariance mismatch. Mark this as post-hoc evaluator-only analysis; no tuning or feedback to training.
8. **Cross-run comparison:** compare trajectories across three seeds and P0/P3; with only six sequences, do not fit a high-capacity predictive model or claim a validated low-dimensional state. Use paired directionality, effect sizes, task-aligned plots, and leave-one-seed-out descriptive prediction only.
9. **Write a decision memo:** identify which of these patterns is supported:
   - A: incoming gradients increasingly overlap old-readout-sensitive/protected directions while nullspace-accessible gradient mass and finite-budget trainability decline;
   - B: accessibility remains stable but Gaussian transport mismatch grows;
   - C: both A and B;
   - D: neither; the proposed state variables fail to explain R328.

### Decision rules
- A/C: next candidate should be a single H6-internal, state-conditioned modification of the existing router that uses incoming-gradient/readout-overlap information; do not implement until the overlap is verified and the exact gradient coordinate mapping is audited.
- B: focus next on the existing transport/statistics update path, not another Fisher rank/dose sweep.
- D: reject this latent-state formulation in its current form and inspect other causes; do not force the data to fit it.

**This batch does not authorize any training, hyperparameter search, code-path modification, or 200ep run.** It is an offline diagnostic using already completed experiments and zero-update probes only.

## 8. Falsification criteria

The working hypothesis is weakened if:
- \(\chi_t\), \(a_t\), and \(q_t(k)\) do not change before performance deterioration;
- C017's later loss is not preceded by declining accessible-gradient mass or trainability;
- the same state variables do not distinguish C017 from matched B0/C016 across P0/P3;
- transport mismatch does not increase or relate to old-class retention;
- a simple task-index/current-accuracy baseline predicts equally well.

A successful association is not yet causality. A later single-factor H6 intervention must show that changing the proposed state transition changes the predicted outcome while preserving the registered P0/P3 evaluation and official metric contract.


### Coordinate-system correction for the gradient-overlap probe

The old-readout Fisher basis used by C016/C017 is built from old Gaussian means and precision matrices in the **old feature coordinates**. The incoming-task cross-entropy gradient is in the **current feature coordinates**. These vectors must not be compared directly.

For a current feature \(z_{\mathrm{new}}\), let the actual routed new-to-old map be \(D_g(z_{\mathrm{new}})\), as used by \`_distill_routed()\`. If \(J_D(z)=\partial D_g(z)/\partial z\), pull the old-readout Fisher metric into current coordinates:

\[
F_{\mathrm{new}}(z)=J_D(z)^\top F_{\mathrm{old}}J_D(z).
\]

Average this metric over deterministic current-task batches (and, where appropriate, pseudo-samples from stored old Gaussians). Then compare it with \(G_t=\mathbb E[g_{\mathrm{CE,new}}g_{\mathrm{CE,new}}^\top]\) in the same current-feature coordinates. Report both a continuous normalized overlap \(\operatorname{tr}(F_{\mathrm{new}}G_t)/[\operatorname{tr}(F_{\mathrm{new}})\operatorname{tr}(G_t)+\epsilon]\) and projector-based overlap over a pre-registered rank sweep. Do not directly compare an old-coordinate eigenvector with a new-coordinate gradient.

If the actual \(D_g\) Jacobian cannot be obtained robustly, report that overlap as unavailable rather than silently assuming coordinate identity. Also report un-routed \(D\) and routed \(D_g\) separately to identify whether the router itself changes accessibility.
