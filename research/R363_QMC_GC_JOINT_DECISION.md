# R363 — QMC-GC Joint Decision Transport (QMC-GC-JD)

**Status:** Brain implementation prepared on `brain/r363-qmc-gc-joint-decision`; no Executor validation, GPU run, or training run has started.  
**Base:** R344 QMC-GC/H6, carried forward from R361 and the R362 implementation branch.  
**Candidate:** `QMC-GC-JD`.  
**Core change:** train the existing H6 old-to-new adapter (A_g) against one class-balanced, full old+new Gaussian Mahalanobis classifier, using synthetic old-class support from stored Gaussians and current-task real features/statistics.  
**Coordinated optimization change:** combine this decision gradient with the original H6 adapter gradient using base-priority conflict projection and the existing 25% norm budget.

## 1. Research decision

Continue the same H6/R344 QMC-GC line. Do not replace BiCyc, QMC-GC, LEBT, APG, or the official Mahalanobis evaluator.

R344 QMC-GC remains the strongest established base:
- P0 30ep, three seeds: (Delta A_{last}=+0.233), (Delta A_{inc}=+0.158), (Delta F_{last}=-0.137) pp; terminal coverage 6/10.
- P3 30ep, three seeds: (Delta A_{last}=+1.727), (Delta A_{inc}=+0.823), (Delta F_{last}=-0.373) pp; terminal coverage 16/20.
- R344 did not run 200ep.

R362 QMC-GC-DS passed its 10ep seed-0 screen on P0, but failed P3: P3 (Delta A_{last}=+0.73), (Delta A_{inc}=+0.409), (Delta F_{last}=+4.14) pp, and terminal coverage 10/20. R362 is retained as a historical candidate; it is not merged or silently relabelled.

R362's objective used (i) centered relative scores over a randomly sampled subset of at most eight old classes and (ii) an old-support versus current-feature energy ranking surrogate. The important design limitation is that these are local proxies: the official evaluator does not classify over an eight-class sampled bank or optimize an unlabelled scalar old/new energy ordering. It performs one joint nearest-class decision over every seen old and new Gaussian class.

**R363 changes the training target from local score proxies to the actual joint decision problem consumed by the evaluator.** It also protects the original H6 adapter objective from first-order gradient cancellation.

## 2. Mathematical construction

Let the old stored class statistics before the current task be
[
mathcal G_c^-=mathcal N(mu_c^-,Sigma_c^-),quad c=1,ldots,C_o,
]
and let (A_phi) be the existing H6 old-to-new adapter. No new trainable module is introduced.

### 2.1 Current-task Gaussian bank

At the beginning of adapter fitting, construct current-task class statistics from the current training dataset only. For each global class label present in that dataset, use the same deterministic validation transform, original and horizontal-flip views, feature mean, and raw covariance estimator as the official `BiCyc.create_distributions()`. This computes the exact current-class Gaussian bank that the official pipeline will later append, without mutating `self.means`, `self.covs`, or the official evaluator state.

Keep only eight deterministic, evenly spaced real feature queries per current class for the adapter loss. Full class means/covariances use all current training images and their flip views. Class ordering is sorted global label order, not task position.

### 2.2 All-old-class QMC transport

For every adapter minibatch, include **all** old classes, not a random subset. For each old Gaussian, generate (N_s=64) moment-support nodes and (N_q=8) disjoint query nodes from the fixed QMC-GC design:
[
X_{c,n}^-=mu_c^-+L_c z_n,qquad L_cL_c^	op=Sigma_c^-.
]
The node subset is selected by a private deterministic generator keyed by run seed and adapter-step counter; global Torch RNG is unchanged.

Map support and queries through the existing adapter:
[
Y_{c,n}=A_phi(X_{c,n}^-).
]
Estimate differentiable transported moments:
[
hatmu_c=rac1{N_s}sum_nY_{c,n},qquad
hatSigma_c=rac1{N_s-1}sum_n(Y_{c,n}-hatmu_c)(Y_{c,n}-hatmu_c)^	op.
]
The same two-stage covariance sequence is applied as in the deployed pipeline: state-write shrinkage, evaluation shrinkage (3.0), symmetrization, and `norm_cov` when normalization is enabled. The 64-node training estimate is deliberately regularized by the official shrinkage; the actual state write still uses the unchanged full QMC-GC design. The regularized covariance is a scalar diagonal shell plus a rank-at-most-63 sample covariance, so old-class Mahalanobis scores are evaluated by the Woodbury identity using a 64×64 inverse rather than a 512×512 inverse. A focused test compares this low-rank score path against the dense official precision calculation.

### 2.3 One joint old+new Mahalanobis classifier

Construct one differentiable classifier bank:
[
mathcal B^+=
{(hatmu_c,hat P_c)}_{c=1}^{C_o}
cup
{(
u_k,P_k)}_{k=1}^{C_n},
]
where ((
u_k,P_k)) are the current-task Gaussian means and precisions from §2.1 and (hat P_c) are the differentiable transported old-class precisions.

For any query (z), its score for class (j) is exactly the deployed normalized Mahalanobis score:
[
ell_j(z)=-
(ar z-armu_j)^	op P_j(ar z-armu_j),
]
where bars denote L2 normalization iff the official evaluator's normalization flag is enabled. Higher scores are better.

There are two query populations, both scored against the **same complete (C_o+C_n) class bank**:

1. **Old synthetic queries:** (A_phi(X_{c,q}^-)), with their Gaussian class index (c) as the target.
2. **Current real queries:** balanced current-task feature queries (z_{k,r}), with their observed current global class label as the target.

Each class contributes exactly eight queries. The loss is the class-balanced joint cross-entropy:
[
L_{JD}=rac{1}{C_o+C_n}
sum_{j=1}^{C_o+C_n}
rac{1}{8}sum_{r=1}^{8}
-lograc{exp(ell_j(z_{j,r})/	au)}
{sum_{m=1}^{C_o+C_n}exp(ell_m(z_{j,r})/	au)}.
]
The dimensionless temperature (	au) is the median per-query standard deviation of the complete class-score vector, detached and floored at one Mahalanobis score unit. This makes the soft objective numerically scale-aware without a protocol- or task-specific temperature.

This directly optimizes the evaluator's old-vs-old and bidirectional old/new competition in a single objective. New-vs-new scores remain present as fixed context from the current-task Gaussian bank; (A_g) does not update the current backbone or new-class statistics. It replaces R362's separate old-relative-score and unlabelled old/new energy-ranking terms. Old support is ephemeral and generated from stored Gaussian sufficient statistics; no old images, labels, or persistent replay are introduced.

### 2.4 Conflict-projected gradient synthesis

Let (L_{base}) be the complete existing H6 adapter loss (coordinate pair objective and any currently enabled default terms), and let
[
g_b=
abla_phi L_{base},qquad g_d=
abla_phi L_{JD}.
]
If (g_b^	op g_d<0), project the decision gradient onto the orthogonal complement of the base gradient:
[
g_d^perp=g_d-rac{g_d^	op g_b}{|g_b|_2^2}g_b.
]
Otherwise set (g_d^perp=g_d). Then use
[
g_{update}=g_b+
0.25rac{|g_b|_2}{|g_d^perp|_2+epsilon}g_d^perp.
]
Thus the new decision gradient has at most 25% of the base-gradient norm. More importantly, when conflict projection is active,
[
g_b^	op g_{update}=|g_b|_2^2.
]
The new objective therefore cannot cancel the original H6 objective's first-order descent direction. The ordinary H6 adapter clipping and optimizer remain unchanged.

## 3. Why this is the preferred R363 bet

1. **Correct decision domain:** every old class and every current class appears in the same classifier. No eight-class local bank or surrogate ranking stands in for the actual global competition.
2. **Both sides receive direct supervision:** old Gaussian support is trained to remain correctly classified against new classes; current real features are trained to remain correctly classified against transported old classes. The old/new balance is class-based, not sample-count-based.
3. **No teacher-error lock-in:** unlike R362's relative teacher-score preservation, synthetic old queries carry their stored Gaussian class identity. The objective trains the class-conditional distribution under the final readout rather than preserving every old score relation, including possible teacher mistakes.
4. **Base-objective safety:** conflict projection guarantees that the decision term cannot reverse the base adapter gradient's first-order descent direction.
5. **Protocol-general inputs:** current labels, class counts, and stored class Gaussians are the only class information used. There is no task index, task-position schedule, protocol ID, future information, or manually tuned protocol parameter.
6. **H6 continuity:** only the existing adapter training objective changes. QMC-GC state recursion, official evaluator, backbone training, LEBT/APG routing, optimizer, learning rate, and ordinary gradient clipping remain unchanged.

### Literature inspiration

Zhang et al., **Learnability-Driven Knowledge Assimilation for Class-Incremental Semantic Segmentation**, ICML 2026, PMLR 306, identify low-margin regions as especially sensitive to second-order perturbations and class confusion, and motivate allocating learning pressure to actual competing decisions. R363 transfers only this general principle: optimize the real ground-truth-vs-strongest-competitor decision through the deployed classifier. It does not import segmentation-specific pixelwise schedules, decoupling modules, or auxiliary controllers. The segmentation setting is not treated as direct performance evidence for BiCyc/CIFAR-100.  
Paper: https://proceedings.mlr.press/v306/zhang26jo.html

## 4. Implementation identity

Branch: `brain/r363-qmc-gc-joint-decision`  
Parent: R362 Brain branch HEAD `117a722c2a9de29a10d0d6d4fce9a71b251d11c9` (R361-based).  
Candidate ID: `QMC-GC-JD`  
State mode: `qmc_gaussian_closure`  
Baseline alignment: `lambda_bi=2.95`.

Files added/changed:
- `src/approach/h6_qmc_joint_decision.py`: current-task Gaussian support builder (with global RNG preservation), all-old-class QMC moment transport, Woodbury-exact old-class Mahalanobis scores, full old+new joint CE, and conflict-projected gradient synthesis.
- `src/approach/bicyc_lebt.py`: activates the joint objective in both unrouted and routed QMC-GC adapter paths; builds current-task statistics once per task, not once per minibatch.
- `src/approach/h6_invariant_ops.py`: adds the candidate config flag.
- `src/approach/glia61/config.py`: registers `QMC-GC-JD`.
- `fsccl74/run_h6_reset.py`: records QMC-GC seed/state identity and diagnostics for this candidate.
- `tests/test_h6_qmc_joint_decision.py`: candidate registration, finite full-class loss, live adapter gradients, private-RNG isolation, and conflict-projection descent property.

R362's `QMC-GC-DS` remains a separate registered historical variant but is not active in `QMC-GC-JD`. PR #48 remains unmerged and is not to be merged as part of this handoff. No source change has been made to the Executor branch.

## 5. Executor taskbook

### Stage 0 — correctness and identity (no training)

1. Checkout `brain/r363-qmc-gc-joint-decision` at its exact current HEAD and require a clean worktree.
2. Run the focused test:
   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -p 'test_h6_qmc_joint_decision.py' -v
   ```
3. Run the complete lightweight suite:
   ```bash
   PYTHONPATH=src python -m unittest discover -s tests -v
   ```
4. Verify `--h6-variant QMC-GC-JD` resolves to:
   - `quadrature_state_mode=qmc_gaussian_closure`;
   - `use_qmc_joint_decision_loss=True`;
   - `use_qmc_decision_transport_loss=False`;
   - `lambda_bi=2.95);
   - all unrelated optional candidate switches off.
5. Verify both routed and unrouted adapter paths call the same joint objective and that the first task (no old classes) follows the untouched base-loss backward path.
6. On a deterministic small fixture, compare `build_current_task_support`'s class means/raw covariances against the official `create_distributions` computation using the same transform and original+flip views. Require numerical parity within floating-point tolerance. This is implementation parity, not a performance gate.
7. Verify no global Torch RNG consumption, no backbone/current-feature gradient, no gradient to stored old statistics, and that all old classes plus all current classes are represented in the joint logits. Confirm the conflict-projection property numerically.
8. Verify runtime identity contains candidate ID, source manifest, QMC mode, and run seed. Do not launch GPU training if any correctness/identity item fails.

### Stage 1 — 10ep screen

Run `QMC-GC-JD` at 10ep, seed 0 only, on P0 and P3. Pair each with the exact protocol/budget/seed official B0-H6WEIGHT baseline (`lambda_bi=2.95)); reuse an existing baseline only when its identity is exact.

Each protocol must independently pass all of:
- canonical (A_{last}(candidate)>A_{last}(B0));
- canonical (A_{inc}(candidate)>A_{inc}(B0));
- canonical (F_{last}(candidate)<F_{last}(B0));
- terminal positive-task coverage ≥70% (P0 ≥7/10; P3 ≥14/20), with strict positive per-task terminal deltas.

Use `src/official_metrics.py` on the raw stage×task accuracy matrix. Do not substitute harness `forget`, `forg_tag`, F9/F10/F19/F20, or another evaluator. If either protocol fails, stop and report; do not tune this candidate in place.

### Stage 2 — 30ep promotion screen

Only if both P0 and P3 pass Stage 1, run 30ep with fixed seeds 0,1,2 on both protocols. Compare seed-by-seed with exact B0-H6WEIGHT and apply the registered rules independently to P0 and P3:
- three-seed mean (A_{last}) strictly greater than B0;
- three-seed mean (A_{inc}) strictly greater than B0;
- three-seed mean (F_{last}) strictly less than B0;
- terminal mean paired delta strictly positive on at least 70% of tasks (P0 ≥7/10; P3 ≥14/20).

Report (P_w=A_{last}+F_{last}) alongside (F_{last}), all per-task terminal deltas, all canonical matrices, per-seed metrics, and source identities. No cross-protocol averaging. If either protocol fails, no 200ep.

### Stage 3 — 200ep

**Not authorized by this taskbook.** If and only if both protocols pass Stage 2, return the complete result to Research Brain for an explicit 200ep decision. No 200ep run may start automatically.

## 6. Falsification and risks

The R363 performance hypothesis is falsified if the candidate fails either protocol's 10ep screen or either protocol's 30ep aggregate/coverage gates. Do not retune the gradient fraction, QMC node counts, or query counts inside this candidate after seeing the result.

Main risks:
- 64 QMC moment nodes per old class are a regularized training estimator, not the 10,000-node state-write estimator; the official covariance shrinkage stabilizes the resulting precision but cannot eliminate sampling error.
- The Gaussian support may not fully represent multimodal old-class features.
- The current-task Gaussian bank adds one deterministic current-data feature pass per task; this increases adapter-preparation cost but avoids repeatedly rebuilding current statistics per minibatch.
- The decision objective may still compete with H6's coordinate transport objective. The projection protects the latter's first-order descent direction, but does not guarantee better final test accuracy.

No attribution/ablation campaign is required before the performance screen. If R363 produces a clear performance gain, then investigate which part of the joint objective contributes and whether the support/query budget can be reduced without losing the gain.
