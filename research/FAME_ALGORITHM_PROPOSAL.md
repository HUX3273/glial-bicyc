# FAMe: Functional Affine Margin Envelope for Rehearsal-Free Continual Learning

**Status:** Selected research candidate for implementation-only validation. No benchmark training is authorized yet.  
**Branch:** `brain/functional-margin-facet-memory`  
**Parent:** `executor/r376-stage0-fix`  
**Independence:** generic predictor + optimizer wrapper; no BiCyc/H6 dependency.

## 0. Executive claim — deliberately narrow

I propose **FAMe (Functional Affine Margin Envelope)**: a task-free, rehearsal-free continual learner that stores a bounded set of sparse, anchored parameter-Jacobian constraints for historical *decision margins*, then projects each new optimizer displacement into the intersection of conservative margin-preserving regions.

FAMe does not store old inputs, labels, logits, features, prototypes, task IDs, task boundaries, old model copies, or replay buffers. For each retained historical observation it stores only:
- a sparse approximation of the parameter gradient of a scalar decision margin;
- one affine intercept;
- a residual-norm bound for the discarded gradient coordinates;
- a cumulative parameter-path-length scalar;
- an optional Hessian-smoothness bound;
- a small active-set/dual statistic.

With a fixed facet budget (K) and sparse width (k), its persistent memory is (O(Kk)) values/indices plus scalar metadata, independent of stream length and independent of the full parameter count (p) (indices require (O(log p)) bits). The full gradient is computed transiently on the current sample and discarded.

**Novelty is provisional.** FAMe is not “the first no-replay method,” “the first gradient-memory method,” or “the first constrained continual learner.” OGD, SketchOGD, QGPM, Aljundi et al., DPR, and several other methods establish those ingredients. The candidate distinction is the combination of (i) samplewise anchored *signed-margin* halfspaces rather than output-gradient spans or average quadratic drift, (ii) sparse per-facet storage with an explicit residual-norm uncertainty bound, (iii) path-length-aware Taylor safety margins, and (iv) a bounded task-free active-facet set selected by the dual sensitivity of the actual update problem.

No paper-priority claim is made before full related-work review and empirical falsification.

## 1. Research motivation from prior experiments

The transferable project evidence is not a BiCyc component:
- Fisher, predictive sensitivity, and feature-space operators did not by themselves guarantee long-horizon decision retention.
- Optimizer-state retention changed dynamics but did not robustly solve long-term forgetting.
- Covariance, Gaussian transport, and cycle consistency did not imply stable decisions outside the observed support.
- R376 showed strong task-wise heterogeneity: early-task terminal performance could collapse while later-task performance improved. Mean preservation objectives can hide this tail.
- DPR demonstrates that old-class decision-margin preservation can be a useful exemplar-free target, but its mechanism is task-wise and classifier/feature-subspace based.
- SketchOGD and QGPM demonstrate that gradient information can be retained without old samples and compressed to a fixed budget, but their central object is a gradient subspace and orthogonal projection.

This motivates a sharper question:

> Can a learner retain a small, sample-free set of the *historical decision boundaries most at risk*, rather than preserve an average of all historical output changes or freeze a broad gradient subspace?

FAMe is a test of the support-facet hypothesis: a small set of fragile historical margins may dominate worst-tail forgetting.

## 2. Problem setting and exact boundary

At time (t), the learner receives only the current minibatch (B_t) and updates a predictor (z_\theta(x)\in\mathbb R^C). The first implementation assumes a fixed, known output vocabulary of size C, as in CIFAR-100. All C output coordinates exist from initialization, including classes whose labels have not yet appeared; their logits are included in every margin. The method does not know the order or content of future data and receives no task identifier, task position, boundary flag, or old dataloader. If the label universe itself is genuinely open-ended and future output coordinates do not yet exist, old-vs-new-class margins cannot be protected after old inputs disappear; that is outside the first setting.

“Rehearsal-free” means no old examples are retained or revisited. “Data-free with respect to the past” means no old dataset is accessible after its stream position has passed. Current examples are available transiently for ordinary training and for computing their own margin gradients.

### 2.1 Scalar decision margin

For a labeled example ((x_i,y_i)), define a smooth conservative multiclass margin

\[
m_\tau(x_i,y_i;\theta)
=z_{y_i}(x_i;\theta)
-\tau\log\sum_{c\ne y_i}\exp(z_c(x_i;\theta)/\tau),
\qquad \tau>0.
\]

Because log-sum-exp upper-bounds the largest competing logit, (m_\tau\ge0) implies that the true-class logit is no smaller than every competing logit. This is a sufficient, deliberately conservative condition for a correct decision. The temperature (\tau) is part of the observable definition and must be fixed before experiments, not tuned per task.

Only examples with a nonnegative acquired margin are eligible to become protected facets. A misclassified example is not silently counted as preserved knowledge; it remains a current-learning error.

### 2.2 Local affine margin at acquisition

Immediately after the current example has been learned at parameter vector (\theta_i), compute

\[
m_i=m_\tau(x_i,y_i;\theta_i)>0,
\qquad
a_i=\nabla_\theta m_\tau(x_i,y_i;\theta_i).
\]

The first-order model is

\[
m_\tau(x_i,y_i;\theta)
\approx m_i+a_i^\top(\theta-\theta_i).
\]

The associated affine halfspace is

\[
a_i^\top\theta+b_i\ge0,
\qquad b_i=m_i-a_i^\top\theta_i.
\]

This is a sample-specific local decision constraint. It is not a Fisher score, a parameter anchor penalty, a class prototype, or a task-average loss approximation.

## 3. Sparse affine facet with an explicit error bound

Storing (a_i\in\mathbb R^p) for every retained facet would cost (O(Kp)), which is too large for many models. FAMe therefore stores a sparse approximation:

\[
\tilde a_i=Q_{16}(\operatorname{TopK}_k(a_i)),
\qquad
\epsilon_i=\|a_i-\tilde a_i\|_2.
\]

The top-(k) indices and fp16 values are retained; the full gradient is discarded. The scalar (\epsilon_i) is computed against the final stored vector, so it includes both dropped coordinates and fp16 quantization error. The affine intercept is then

\[
b_i=m_i-\tilde a_i^\top\theta_i.
\]

For any displacement (\delta=\theta-\theta_i), Cauchy–Schwarz gives the exact first-order lower bound

\[
m_i+a_i^\top\delta
\ge
m_i+\tilde a_i^\top\delta-\epsilon_i\|\delta\|_2.
\]

Thus sparse compression is not treated as harmless: its lost-gradient component becomes an explicit uncertainty penalty.

### 3.1 Nonlinear Taylor remainder and path length

Assume, conditionally, that the margin Hessian is bounded along the relevant parameter path:

\[
\|\nabla_\theta^2m_\tau(x_i,y_i;\vartheta)\|_2\le\kappa_i.
\]

Taylor's theorem gives

\[
m_\tau(x_i,y_i;\theta)
\ge
m_i+a_i^\top(\theta-\theta_i)
-\frac{\kappa_i}{2}\|\theta-\theta_i\|_2^2.
\]

FAMe stores a scalar path-length upper bound (d_i\), updated after each applied displacement (u_t) by

\[
d_i\leftarrow d_i+\|u_t\|_2.
\]

By construction, (d_i\ge\|\theta-\theta_i\|_2). Combining the sparse-gradient and Taylor bounds yields the conservative margin envelope

\[
\boxed{
\underline m_i(\theta)
=
\tilde a_i^\top\theta+b_i
-\epsilon_i d_i
-\frac{\kappa_i}{2}d_i^2
\le m_\tau(x_i,y_i;\theta).
}
\]

This is a valid lower bound only if the stated Hessian bound holds over the full path ball. A local Hessian estimate is not automatically a certificate. The synthetic tests must use cases with known (\kappa_i); neural-network experiments must distinguish certified bounds from empirical curvature estimates.

When no defensible Hessian bound is available, set (\kappa_i=0) and label the result **first-order-only**. Do not claim a nonlinear guarantee.

## 4. Constrained update: preserve the retained margin envelope

Let (u_t^0) be the actual proposed parameter displacement from the ordinary optimizer. For the first implementation use plain SGD so that the proposal is unambiguous.

For each retained facet (i\), the next displacement must satisfy

\[
\tilde a_i^\top(\theta+u)+b_i
\ge
\epsilon_i(d_i+\|u\|_2)
+\frac{\kappa_i}{2}(d_i+\|u\|_2)^2.
\]

The update is

\[
\boxed{
u_t^*
=
\arg\min_u\frac12\|u-u_t^0\|_2^2
\quad\text{s.t. the above inequality for every retained facet.}
}
\]

The feasible set is convex: each left-minus-right constraint is a concave function of (u), and its superlevel set is convex. It is representable as a second-order-cone / convex quadratic-conic problem by introducing (r\ge\|u\|_2).

The zero update is feasible whenever all retained lower bounds are currently nonnegative. Therefore the constrained projection does not need a task-specific protection schedule. If the candidate update is already safe, it is unchanged.

### 4.1 Stability/plasticity property

For the Euclidean projection of (u_t^0=-\eta g_t) onto a convex feasible set containing zero, the projection variational inequality gives

\[
g_t^\top u_t^*\le-\frac{1}{\eta}\|u_t^*\|_2^2.
\]

If the current loss has (L)-Lipschitz gradient, then

\[
L_t(\theta_t+u_t^*)
\le L_t(\theta_t)
-\left(\frac1\eta-\frac L2\right)\|u_t^*\|_2^2.
\]

Thus for (0<\eta<2/L), the current smooth loss decreases unless the projection returns zero. This does **not** guarantee that every historical example is preserved: it guarantees the conservative lower-bound condition only for retained facets, and only under valid curvature bounds.

## 5. Bounded active-facet memory

The candidate pool consists of:
- the current retained set of at most (K) facets;
- newly acquired positive-margin facets from the current minibatch.

No sample, label, logit, feature, task ID, or model snapshot enters persistent memory.

### 5.1 Normalization

Scale each facet by a positive factor so that dual multipliers are comparable, e.g.

\[
c_i=\|\tilde a_i\|_2+\epsilon_i+\varepsilon_0,
\quad
(\tilde a_i,b_i,\epsilon_i,\kappa_i)
\leftarrow
(\tilde a_i,b_i,\epsilon_i,\kappa_i)/c_i.
\]

The same positive scaling preserves the feasible set.

### 5.2 Dual-pressure active-set rule

Solve the constrained update over the small candidate pool and obtain its dual multipliers (\lambda_i\). Keep at most (K) facets using the deterministic lexicographic priority:

1. constraints with positive dual multipliers before inactive constraints;
2. among active constraints, larger normalized dual multiplier first;
3. fill remaining slots with the smallest certified normalized slack distance

\[
\rho_i=
\frac{\underline m_i(\theta)}
{\|\tilde a_i\|_2+\epsilon_i+\varepsilon_0}.
\]

This is a support-facet heuristic, not an exact coreset theorem. It is falsifiable: if evicted facets later dominate offline forgetting, the bounded active-set hypothesis fails.

A future improvement may test conic redundancy certificates, but the first implementation must not add extra selection controllers or task-age schedules.

### 5.3 Memory and compute

For fixed (K,k), persistent FAMe state is

\[
O(Kk)\text{ sparse values and indices}+O(K)\text{ scalars}.
\]

Approximate bytes per facet with int32 indices, fp16 values and four fp32 scalars:

\[
6k+16\text{ bytes},
\]

excluding container overhead and the model/optimizer. For example, (K=64,k=256) is about 98 KiB for sparse entries and scalars, before metadata. This estimate must be checked against actual serialized bytes.

The full current-example gradient is still computed transiently, so memory compression does not imply a reduction in backpropagation cost. The projection solve is over at most (K+|B_t|) constraints and must exploit sparse dot products.

## 6. What is and is not guaranteed

Conditional guarantee for a retained facet:

If (i) the Hessian bound (\kappa_i) is valid along the full path, (ii) the sparse residual norm (\epsilon_i) is computed correctly, and (iii) the constrained update is solved to tolerance, then enforcing (\underline m_i(\theta_{t+1})\ge0) implies (m_\tau(x_i,y_i;\theta_{t+1})\ge0) for that retained observation.

No guarantee is made for:
- facets discarded by the active-set budget;
- observations that were misclassified when they left the stream;
- unseen future classes not present in the margin definition;
- arbitrary nonlinear networks without a valid Hessian bound;
- adversarial streams requiring more than (K) independent decision facets.

For class-incremental learning with a fixed known label universe, future-class logits are included in the margin from the beginning, even before those classes are observed. If the label universe itself grows and new output coordinates are created later, old-vs-new-class protection is impossible without additional assumptions or old-input information. Do not claim support for open-world class discovery.

## 7. Prior-art boundary

FAMe must be compared against:
- OGD (Farajtabar et al.): stores old output-gradient directions and projects future updates orthogonally; memory grows with retained directions.
- SketchOGD (Wright et al.): fixed-size online sketch of correct-class logit gradients, no old samples; projects updates away from the sketched span.
- QGPM (ICLR 2026): quantized gradient-subspace memory with quantization-aware projection and sparse sketching.
- Aljundi et al. (NeurIPS 2019): fixed-size subset of historical loss constraints, but the operational memory is a replay buffer of old ((x,y)) examples.
- Evron et al. (ICML 2023): sequential max-margin projections onto current-task feasible sets; no bounded retained set of historical sample facets is specified.
- DPR (2026 preprint): exemplar-free pairwise old-class logit-margin preservation via a classifier-derived feature subspace and current-task feature drift; task-wise, not samplewise margin-Jacobian memory.
- AFCS (this repository's earlier candidate): fixed-rank sketch of affine output-Jacobian rows with aggregate quadratic energy; retained as an internal baseline, not the selected novelty claim.
- ALASSO: one-sided parameter-space quadratic surrogate, not an output-margin halfspace.

The defensible candidate distinction is **samplewise affine margin facets with sparse residual and path-length uncertainty bounds, retained by a bounded dual-pressure active set and enforced as hard update constraints**. Every component has prior art; the claimed novelty is the exact combination and its conditional safety analysis. It must be withdrawn if a direct prior-art match is found.

## 8. Falsifiable predictions

FAMe should advance only if all are supported:

1. On a linear fixed-output model with jointly feasible tasks and exact gradients, the hard margin projection preserves every retained margin and converges to a feasible point.
2. On nonlinear synthetic networks with known Hessian bounds, the conservative envelope never exceeds the true margin and the bound remains informative over realistic path lengths.
3. Sparse residual bounds predict when a facet becomes too uncertain; increasing (k) should monotonically tighten the bound.
4. At matched memory, FAMe improves worst-decile and worst-task retention over SGD, SketchOGD/QGPM-style subspace protection and AFCS, without collapsing current-task plasticity.
5. The dual-pressure active set retains the facets responsible for future worst-tail failures better than random, recent-only and smallest-margin-only selection.
6. The active set remains fixed at (K), and exact serialized memory is independent of stream length.
7. If the method only improves mean accuracy while worst-decile retention remains poor, the core hypothesis fails.

## 9. Stop conditions

Stop without CIFAR training if:
- the dense margin gradient and sparse reconstruction/residual audit disagree;
- the curvature lower bound fails on a synthetic path where its assumptions hold;
- the SOCP/QP solution violates any retained constraint beyond tolerance;
- the update projection loses descent despite a feasible zero update and a valid smoothness step size;
- active-set eviction causes rapid forgetting even in low-rank/low-facet synthetic settings;
- the sparse residual bound becomes so large that the feasible update collapses at practical (k);
- memory grows with the number of stream examples;
- the implementation stores any old input, label, feature, logit, model checkpoint, or task metadata.

## 10. Decision

Proceed to standalone implementation and synthetic falsification only. No CIFAR-100, Tiny-ImageNet, or long-horizon benchmark is authorized until Brain reviews the Stage 0/1 report.
