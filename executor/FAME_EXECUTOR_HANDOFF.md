# Executor Task Book — FAMe Synthetic Mechanism Falsification

**Status:** Standalone implementation and synthetic tests only. No benchmark training.  
**Branch:** `brain/functional-margin-facet-memory`  
**Specification:** `research/FAME_ALGORITHM_PROPOSAL.md`

## Mission

Implement FAMe as a generic optimizer-side continual-learning method, independent of BiCyc/H6. Validate the affine margin facets, sparse residual bound, path-length/Taylor lower bound, convex constrained update, and fixed-size active set. Do not integrate with the CIFAR BiCyc runner yet.

## Hard boundaries

- No old inputs, labels, logits, features, dataloaders, model snapshots, generators, replay, task IDs, task positions or task-boundary flags in persistent FAMe state.
- Current minibatch data may be used transiently to train and compute its own margin gradient.
- No BiCyc/H6 code or modules.
- Do not modify official baselines, metrics, data, splits or existing results.
- Do not start CIFAR/Tiny-ImageNet training before Brain approval.
- Keep the complete dense gradient only inside the test harness for exact error audits; never in FAMe state.

## Stage 0 — Identity and isolation

1. Confirm branch, clean worktree, parent commit and source manifest.
2. Record Python/PyTorch/CUDA versions, device and precision.
3. Confirm the package imports no BiCyc/H6 modules.
4. Record the exact margin observable and temperature used by each test.
5. Add deterministic CPU tests before any GPU benchmark code.

## Stage 1 — Core implementation

### A. Smooth margin and gradient

Implement
\[
m_\tau=z_y-\tau\log\sum_{c\ne y}\exp(z_c/\tau).
\]
Use numerically stable log-sum-exp. Compute (m_i) and (a_i=\nabla_\theta m_i) after the current example/minibatch update. Do not retain the input or label after the gradient has been converted to the facet state.

### B. Sparse gradient facet

Implement global top-(k) absolute-value sparsification:
\[
\tilde a_i=Q_{16}(\operatorname{TopK}_k(a_i)),\qquad
\epsilon_i=\|a_i-\tilde a_i\|_2.
\]
Store only sparse indices/values, (b_i=m_i-\tilde a_i^\top\theta_i), (\epsilon_i), (d_i=0), and declared (\kappa_i). The residual norm must be computed against the final stored fp16 sparse vector, so it includes dropped coordinates and quantization error.

### C. Path-length lower bound

Implement
\[
\underline m_i(\theta)
=\tilde a_i^\top\theta+b_i-\epsilon_i d_i-\frac{\kappa_i}{2}d_i^2.
\]
After an applied displacement (u), update (d_i\leftarrow d_i+\|u\|_2). The path length must use the actual applied displacement, not the raw gradient.

### D. Convex constrained projection

Solve
\[
\min_u\frac12\|u-u_0\|_2^2
\]
subject to
\[
\tilde a_i^\top(\theta+u)+b_i
\ge\epsilon_i(d_i+\|u\|_2)
+\frac{\kappa_i}{2}(d_i+\|u\|_2)^2
\]
for all candidate facets.

Use an SOCP/convex QCQP reference solver on small problems first. The solver must exploit sparse facets and must never materialize a (p\times p) matrix. For the first implementation, plain SGD only. Report solver residuals, feasibility, objective gap and wall-clock.

### E. Active-set update

Candidate pool = existing at most (K) facets plus current minibatch facets. Solve the projection and obtain dual multipliers. Keep at most (K) using the exact lexicographic rule in the proposal:
1. positive dual multipliers first;
2. larger normalized dual multiplier first;
3. fill with smallest certified normalized slack distance.

No age schedule, task-level quotas, learned eviction controller or extra replay.

### F. Persistent-state audit

Only sparse indices/values and the scalars (b_i,\epsilon_i,d_i,\kappa_i), plus minimal solver metadata may persist. Verify state bytes do not grow after 1, 10, 100, 1,000 and 10,000 observations at fixed (K,k).

## Stage 2 — Required deterministic tests

1. **Margin semantics:** (m_\tau\ge0) implies the true-class logit is at least every competing logit.
2. **Dense gradient reference:** compare autograd (a_i) to finite differences on a tiny network.
3. **Sparse residual identity:** verify stored (\epsilon_i) equals (\|a_i-\tilde a_i\|_2) within numerical tolerance.
4. **Anchor identity:** verify (\tilde a_i^\top\theta_i+b_i=m_i).
5. **Linear lower bound:** with (\kappa=0), verify the sparse residual/path-length lower bound never exceeds the exact affine margin over random displacements.
6. **Nonlinear Taylor bound:** on a tiny smooth network with a known valid Hessian bound, verify (\underline m_i\le m_i(\theta)) along random parameter paths. If the bound is violated, stop.
7. **Dense-vs-SOCP:** compare the sparse conic solver against a dense CVXPY reference on tiny dimensions.
8. **Feasibility:** every applied update satisfies every retained facet's conservative lower-bound constraint.
9. **Descent:** verify the projection variational inequality and actual smooth current-loss descent for a valid step size.
10. **Zero-update feasibility:** (u=0) is feasible whenever current retained lower bounds are nonnegative.
11. **Dual selection determinism:** repeated runs with identical data/seed choose identical active facets.
12. **Fixed memory:** exact serialized state bytes remain constant after the active set fills.
13. **No hidden data:** inspect state dicts and object references for inputs, labels, logits, features, old models and dataloaders.
14. **Numerical edges:** zero gradient, tiny sparse norm, negative acquired margin, empty active set, duplicate facets, nearly dependent normals, solver tolerance, non-finite curvature and infeasible numerical states.

## Stage 3 — Synthetic continual stream

Use:
- a linear classifier with jointly feasible and conflicting task sequences;
- a small two-layer tanh MLP with known/validated curvature bounds;
- an imbalanced stream where early examples have small margins and later examples have larger margins.

The test harness may retain all old samples for offline evaluation only. FAMe must never receive them again after acquisition. For class-incremental tests, instantiate all output coordinates from the beginning and include unseen-class logits in old-example margins; do not reveal future sample order or future inputs.

Compare at matched memory:
1. plain SGD;
2. diagonal EWC;
3. OGD;
4. SketchOGD-style fixed sketch;
5. QGPM-style compressed gradient subspace if a faithful minimal reference is available;
6. AFCS;
7. FAMe with full dense facets (small-model oracle);
8. FAMe with sparse facets and active-set eviction.

Report:
- worst-example and lower-decile historical margin;
- old-task accuracy and worst-task accuracy;
- average accuracy, but never as the sole retention metric;
- retained-facet lower-bound validity and true margin gap;
- number of violated *discarded* facets in the offline audit;
- active-set churn and dual multipliers;
- current-task loss/accuracy and plasticity ratio (\|u^*\|/\|u_0\|);
- (K,k), exact serialized memory, transient gradient memory, runtime and solver time;
- sensitivity to stream ordering and class imbalance.

## Stage 4 — Stop and report to Brain

Provide:
- commit/source manifest and full logs;
- exact equations as implemented;
- dense-gradient and sparse-residual audits;
- lower-bound validity plots;
- conic solver feasibility/descent tests;
- active-set eviction analysis;
- worst-decile and worst-task results;
- exact memory and compute accounting;
- prior-art comparison against OGD, SketchOGD, QGPM, DPR, AFCS and Aljundi-style constraints;
- deviations and failures.

**Do not start CIFAR-100** until Brain explicitly approves the synthetic report and the novelty boundary.
