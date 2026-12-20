# R362 — QMC-GC Decision-Sufficient Transport (QMC-GC-DS)

**Status:** implementation prepared on a Brain-owned branch; no GPU, training, checkpoint, or benchmark run has been started.  
**Base:** R344 QMC-GC, carried forward from the R361 executor head.  
**Single change:** replace the adapter's purely coordinate-regression training signal with a gradient-dose-matched, readout-decision objective in addition to the unchanged base adapter objective.  
**Candidate ID:** `QMC-GC-DS`.

## 1. Decision

Continue deepening QMC-GC. Do not switch to PGQ, C019, RAPG, or a new mechanism family. R344 is a useful base because its 30ep three-seed means improve all three canonical aggregate metrics on both P0 and P3, and its P3 terminal coverage is already 16/20. Its remaining registered failure is P0 coverage (6/10, below the current 7/10 threshold), with Task 6 and Task 9 as the two seed-consistent negative terminal columns.

R344 did **not** run 200ep. It was stopped before that stage because P0 failed the then-current task-coverage gate. R362 therefore targets the observed P0 task-level deficit; it does not claim any 200ep evidence.

The current source-level explanation for why QMC-GC is a promising but incomplete base is concrete:

1. QMC-GC improves how the existing old-class Gaussian is numerically pushed through the existing old-to-new map (A_g). It does not change how (A_g) is learned.
2. The adapter is still trained primarily from current-task paired features using coordinate MSE. The old Gaussian support that will later be transported and classified is not part of the adapter's training objective.
3. The deployed classifier is a normalized class-conditional Mahalanobis readout. Coordinate closeness is only an indirect surrogate for preserving its pairwise decisions.
4. R361 distinguishes the P0 failures: Task 6 is predominantly **acquisition-then-retention drift**, while Task 9 is an **acquisition-stage weakness**. One old-retention-only loss would not directly address both.

R362 adds a single decision-geometry objective to the existing QMC-GC adapter update. It leaves the QMC-GC Gaussian state recursion intact.

## 2. Evidence and corrected source interpretation

### R344 baseline evidence

The R344 QMC-GC 30ep three-seed paired deltas versus protocol/budget/seed-matched official B0 were:

| Metric delta (pp) | P0 | P3 |
|---|---:|---:|
| ΔA_last | +0.233 | +1.727 |
| ΔA_inc | +0.158 | +0.823 |
| ΔF_last | -0.137 | -0.373 |
| ΔP_w | +0.097 | +1.353 |
| Terminal positive tasks | 6/10 | 16/20 |

The four reported quantities are not four independent objectives: (P_w=A_{last}+F_{last}), so the independent aggregate performance dimensions are (A_{last}), (A_{inc}), and (F_{last}). All three must pass independently on each protocol.

P0 terminal task deltas (pp): T1 +2.03, T2 -0.43, T3 +1.10, T4 +0.23, T5 +0.30, T6 -1.63, T7 +0.43, T8 +1.73, T9 -0.93, T10 -0.50. P3 has 16/20 positive tasks. The full canonical matrices are in the R344 report assets.

### R360/R361 corrections that make a decision-space intervention implementable

R360 established that the runner calls `patch_eval_official()` before `main_incremental.main()`. The actual deployed path for the relevant runs is the superclass official evaluator: L2-normalize query and class means, then use the stored `covs_inverted` in class-specific Mahalanobis distances. The raw+Ca-gate readout described by an older class docstring is not the canonical deployed path for these runs.

This correction matters: R362 uses the **actual official normalized Mahalanobis score**, not the old raw-score/Ca-gate assumption. The R360 parity audit reported maximum differences of (3.8\times10^{-6}) (TAw) and (1.8\times10^{-6}) (tag) between the official evaluator and its canonical reconstruction.

A direct R344-source (`56bab2f7`) versus R361-base (`3d93d26f`) comparison also confirmed: `src/approach/pgq_state.py` is byte-identical; `src/approach/glia61/config.py` is byte-identical; and the runner's `patch_eval_official()` implementation is byte-identical. `bicyc_lebt.py` has later R346/R358/R359 capture and diagnostic hooks, plus optional margin/probe hooks, but their environment gates default off; the HarmonicBalance/FRI controller also defaults off (`GLIA_BH=0`). Thus the R344 QMC-GC state mechanism is retained on the R361 base, while Stage 0 still verifies every optional hook is inert in the resolved run configuration. This is why the branch continues the same algorithm instead of importing a different candidate.

R361 then withdrew the invalid cross-stage onset DiD and used fixed task columns. Its task-level findings are consistent with two distinct pressures:
- P0 Task 6: not a first-acquisition failure and not an immediate LEBT-onset collapse; the negative drift accumulates after acquisition.
- P0 Task 9: acquisition is already negative in all three seeds.
- Task 2 and Task 10 remain seed-unstable and are not assigned a single causal mechanism.

This is why the proposed loss has both an old-decision preservation term and an old-vs-new acquisition separation term, inside one adapter objective.

## 3. Mathematical design

Let the old stored class statistics before the current task be
\[
\mathcal{G}_c^- = \mathcal{N}(\mu_c^-,\Sigma_c^-),\qquad c\in\mathcal{C}_{old},
\]
and let \(A_\phi\) be the existing H6 old-to-new adapter map. No new map or network is introduced.

For each minibatch, sample a uniform subset of at most 8 old classes. Draw 288 distinct nodes from the fixed 10,000-node QMC-GC bank with a private deterministic generator keyed by run seed and global adapter-step count; split them into disjoint \(Z_s\) (256 nodes) and \(Z_q\) (32 nodes):
\[
X_{c,s}=\mu_c^-+L_c Z_s^\top,\qquad
X_{c,q}=\mu_c^-+L_c Z_q^\top,\qquad L_cL_c^\top=\Sigma_c^-.
\]
The old Gaussian support is ephemeral and exists only inside this adapter step. It is not an image buffer, a persistent particle state, or stored old-feature replay. The 288-node minibatch subset is a reproducible subsample of the QMC-GC bank, not a separately whitened cubature rule; no standalone quadrature-convergence claim is made for this loss. The original full 10,000-node deterministic design remains the state-write estimator.

Map the support:
\[
Y_{c,s}=A_\phi(X_{c,s}),\qquad Y_{c,q}=A_\phi(X_{c,q}).
\]
Estimate differentiable transported moments from (Y_{c,s}):
\[
\widehat\mu_c=\frac1{N_s}\sum_nY_{c,s,n},\qquad
\widehat\Sigma_c=\frac1{N_s-1}\sum_n
(Y_{c,s,n}-\widehat\mu_c)(Y_{c,s,n}-\widehat\mu_c)^\top.
\]
The student precision is reconstructed by the same two-stage covariance processing used by the deployed classifier: the existing state-write shrinkage, then the official evaluation shrinkage (3.0), symmetrization, and (norm\_cov) when normalization is enabled. Unlike the base helper functions, the new training copy is differentiable through the covariance and matrix inverse.

### 3.1 Old-class relative-score preservation

Let \(s^-(x)\in\mathbb{R}^{M}\) be the official normalized Mahalanobis score vector over the sampled old classes, computed from the pre-task means and precision matrices. Let \(s^+(A_\phi(x))\) be the same score vector after transporting the sampled Gaussian statistics through \(A_\phi\).

Define \(H=I-\frac1M\mathbf{1}\mathbf{1}^\top\). The centered score vector removes query-wise common offsets; its pairwise differences determine the old-class ranking. The loss is
\[
L_{rel}=\mathbb{E}_{x\sim\mathcal{G}_{old}}
\left[
\frac{\|H(s^+(A_\phi(x))-s^-(x))\|_2^2}
{\operatorname{RMS}(Hs^-(x))^2+\epsilon}
\right].
\]
The implementation uses the teacher score spread per query with a numerical floor of one Mahalanobis score unit. This makes the loss insensitive to global score units while preventing near-flat teacher score vectors from exploding the gradient.

This is the R344 §7 future direction—centered relative-score consistency on old Gaussian support—now grounded in the corrected R360 deployed-readout path. It preserves the teacher's *relative old-class decisions*, not necessarily the unknown true old labels. It is not claimed to be a uniform argmax guarantee: the guarantee would require a pointwise score-error bound below half the teacher top-two margin, which the minibatch mean-square objective does not establish.

### 3.2 Old-vs-new acquisition separation

Let \(e^+(x)=\max_{c\in\mathcal{C}_{old}}s_c^+(x)\), the strongest old-class compatibility under the transported Gaussian bank. For an old Gaussian query \(x_o\) and a current-task feature \(z_n\), define
\[
L_{rank}=\mathbb{E}_{x_o,z_n}
\left[
\operatorname{softplus}\left(
\frac{e^+(z_n)-e^+(A_\phi(x_o))}{\tau}
\right)
\right],
\]
where \(\tau\) is the detached global spread of the teacher old-class scores (floored at one score unit).

Minimizing this pairwise ranking loss makes old Gaussian support more compatible with the old-class bank than current-task features. It directly targets the old-vs-new competition that can block acquisition, without requiring a task ID, a task-specific class rule, or a new-class prototype reference in old coordinates. Current-task features are detached; only the existing adapter receives gradients.

This is deliberately a **binary old-vs-new boundary surrogate**, not a substitute for the new-class classifier and not a claim to optimize within-new-class discrimination. The backbone's existing current-task classification objective remains untouched.

### 3.3 One decision-geometry objective and gradient dose

The single new objective is
\[
L_{DS}=L_{rel}+L_{rank}.
\]
The existing adapter loss \(L_{base}\) (including the original H6 coordinate-pair objective and any frozen default terms) remains intact. Instead of adding incomparable scalar loss units with an arbitrary coefficient, the implementation combines gradients:
\[
g_b=\nabla_\phi L_{base},\qquad
g_d=\nabla_\phi L_{DS},\qquad
\alpha=0.25\frac{\|g_b\|_2}{\|g_d\|_2+\epsilon},
\qquad
g_{update}=g_b+\alpha g_d.
\]
Thus the new decision gradient has 25% of the existing adapter-gradient norm before the existing H6 gradient clip. This is a fixed global dose, not a protocol/task-dependent schedule. The original optimizer, learning rate, gradient clipping, adapter architecture, backbone loss, APG, LEBT routing, and QMC-GC moment write remain unchanged.

## 4. Why this is the best next modification

- **It attacks the right mismatch.** QMC-GC improves Gaussian pushforward moment estimation; the adapter still learns from pointwise coordinate alignment. R362 trains that same adapter against the classifier that consumes those moments.
- **It is directly connected to the two observed P0 failure modes.** (L_{rel}) targets cumulative old-task decision drift (Task 6); (L_{rank}) targets current-task features being too compatible with old classes during acquisition (Task 9).
- **It retains QMC-GC's successful parts.** The 10,000-node state design, seed derivation, Gaussian closure, Cholesky convention, state write, covariance processing and readout are unchanged.
- **It is protocol-general by construction.** Old classes are sampled uniformly; there is no task index, class-age weighting, protocol identity, fixed task schedule, future information, or P0/P3-specific coefficient.
- **It is smaller than replacing the classifier or adding a new controller.** No new trainable parameters, replay buffer, old images, auxiliary model, task head, or readout calibration are introduced.

### Relevant new literature (not a repeat of the earlier R344 bibliography)

1. **AdaGauss, NeurIPS 2024** — Rypeść et al., *Task-recency bias strikes back: Adapting covariances in Exemplar-Free Class Incremental Learning*. It motivates treating old-class covariance as a moving object and links representation collapse to recency bias. R344 already transports covariance; R362 does not duplicate AdaGauss's anti-collapse module, because H6 already has its own feature-training losses and the current failure is task-level decision balance. Paper: https://proceedings.neurips.cc/paper_files/paper/2024/hash/73ba81c7b25134a559c8a9c39ec1a4c3-Abstract-Conference.html ; code: https://github.com/grypesc/AdaGauss
2. **DPCR, ICML 2025** — He et al., *Semantic Shift Estimation via Dual-Projection and Classifier Reconstruction for Exemplar-Free Class-Incremental Learning*. Its distinction between semantic shift and new-task-induced decision bias supports optimizing the deployed decision boundary rather than only feature coordinates. R362 borrows the problem framing, not DPCR's dual projection or ridge classifier replacement. Paper: https://proceedings.mlr.press/v267/he25d.html ; code: https://github.com/RHe502/ICML25-DPCR
3. **EFCIL-PCDS, CVPR 2026** — Zhang et al., *Exemplar-Free Class Incremental Learning via Preserving Class-Discriminative Structure*. Its intra-class/inter-class split is especially useful: APR corrects old prototypes using displacement patterns, while SCC stabilizes relationships between current-task samples and old prototypes. QMC-GC already updates intra-class Gaussian moments; R362's relative-score term protects old-class geometry. Its old-vs-new ranking term is inspired by SCC's principle of stabilizing relations between current-task samples and old prototypes, but uses a pairwise Mahalanobis-energy ranking rather than SCC's cosine-vector temporal consistency; it imports neither APR nor a separate module. The paper's motivation is transferable, but its backbone/benchmark setting is not treated as direct evidence for this ResNet BiCyc setup. Code: https://github.com/lambor9973/cds
4. **BiCyc, ICLR 2026** remains the method foundation: its adapter is trained by feature MSE, its bidirectional alignment/cycle terms remain unchanged, and Corollary 2 relates small transport errors to Bayes-margin stability under stated assumptions. R362 complements that indirect feature-error route by training the same A_g against the actual code-deployed normalized Mahalanobis score differences on Gaussian support. It is not a replacement for BiCyc or an extra cycle loss. Paper: https://proceedings.iclr.cc/paper_files/paper/2026/file/c1e16692b361782abafe936bd7ac2d75-Paper-Conference.pdf

## 5. Implementation in the Brain branch

Branch: `brain/r362-qmc-gc-decision-transport`, based on executor head `3d93d26ffcd7c8eab3e79905b1e583b8a482e344`.

- `src/approach/h6_qmc_decision_transport.py`: differentiable score construction, Gaussian support sampling, relative-score/ranking loss, and 1:0.25 gradient-dose combiner.
- `src/approach/bicyc_lebt.py`: invoke the objective in both unrouted and routed QMC-GC adapter paths. Other variants are inert.
- `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`, `src/approach/pgq_state.py`: register one candidate flag and QMC-GC closure mode.
- `fsccl74/run_h6_reset.py`: record candidate identity, quadrature seed and mode.
- `tests/test_h6_qmc_decision_transport.py`: registration, finite differentiable loss, RNG isolation, gradient-dose and inert single-old-class tests.

No source changes were made to the executor branch. No GPU or training process has been started. The helper is designed to fail closed on missing precision state, wrong QMC mode, non-finite covariance/precision/loss, or insufficient quadrature nodes.

## 6. Executor experiment taskbook

### Stage 0 — code and identity validation (no training)

1. Check out `brain/r362-qmc-gc-decision-transport` at the exact PR/branch commit; require a clean worktree.
2. Run:
   - `PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_qmc_decision_transport.py' -v`
   - `PYTHONPATH=src python -m unittest discover -s tests -v` (the existing lightweight suite, including PGQ, H6 config, and official-metric tests).
   - the existing lightweight source/runner identity checks.
3. Verify effective candidate identity is exactly `h6_variant=QMC-GC-DS`, `quadrature_state_mode=qmc_gaussian_closure`, `lambda_bi=2.95`, IUSM off, and all margin/ASP/RMAR/C020-C023 knobs off.
4. Confirm the new loss is invoked only in adapter training, and both routed and unrouted branches use the same (A_g). Confirm no new global RNG consumption and no gradient reaches the backbone or old stored statistics.
5. Do not add offline calibration/kill tests as a prerequisite. These checks are numerical/code correctness, not another research gate.

### Stage 1 — 10ep screen (current registered rule)

Run QMC-GC-DS at 10ep, **seed 0 only**, on P0 and P3. Pair with the exact protocol/budget/seed B0-H6WEIGHT ((\lambda_{bi}=2.95)); reuse an existing baseline only if its identity is exact.

The existing `EXPERIMENT_PROTOCOL.md` 10ep rule remains in force: each protocol must independently show strictly positive terminal margin on at least 70% of tasks (P0 ≥7/10, P3 ≥14/20) and strictly beat B0 on all three canonical aggregate metrics (A_{last}, A_{inc}, F_{last}). No substitution of harness `forget` or `forg_tag` for canonical (F_{last}).

If Stage 1 passes on both protocols, proceed to Stage 2. If not, stop and return the complete result; do not change the loss weight or sample counts in place.

### Stage 2 — 30ep promotion screen

Run QMC-GC-DS at 30ep with fixed seeds 0,1,2 on P0 and P3, paired seed-by-seed with exact B0-H6WEIGHT. Reuse the R344 QMC-GC record for descriptive comparison. If its active source path cannot be shown equivalent to the present default-off QMC-GC path, do not call it a strict causal control; this does not block the B0-referenced candidate decision.

Each protocol must independently pass:
- mean paired (A_{last}(candidate)>A_{last}(B0));
- mean paired (A_{inc}(candidate)>A_{inc}(B0));
- mean paired (F_{last}(candidate)<F_{last}(B0));
- terminal positive-task coverage ≥70%: P0 ≥7/10, P3 ≥14/20, with Δ terminal accuracy strictly >0.

No cross-protocol averaging. Report (P_w=A_{last}+F_{last}) alongside (F_{last}), plus full canonical matrices and per-task deltas. If either protocol fails any gate, no 200ep.

### Stage 3 — 200ep

Only after both protocols pass the 30ep gate, return to Brain for a 200ep authorization decision. If authorized, use 200ep × seeds 0,1,2 in the same P0/P3 protocols. Do not start 200ep automatically from this taskbook.

## 7. Falsification and risk

The performance hypothesis is falsified if the 10ep screen fails either protocol, or the 30ep three-seed aggregate/coverage gates fail. No post-hoc coefficient or sample-count tuning is allowed inside this candidate.

The central scientific risk is that the old Gaussian teacher posterior is only a pseudo-label distribution: preserving it may preserve its own historical mistakes. The second risk is that old-vs-new energy ranking may push old Gaussians too far from the new task and damage old-class geometry. The relative-score term and 25% gradient dose limit, but do not eliminate, that risk. A successful 30ep result would justify deeper task-level attribution and later ablation; attribution is not a precondition for the performance-first test.

**Expected result:** better P0 terminal coverage through fewer Task-6-like retention failures and Task-9-like old-class absorption, while preserving R344's P3 gains. This is a falsifiable hypothesis, not a claimed result.
