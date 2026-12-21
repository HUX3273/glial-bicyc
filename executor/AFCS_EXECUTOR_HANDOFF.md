# Executor Task Book — AFCS Mechanism Validation

**Status:** Implementation and synthetic validation only. No CIFAR/TinyImageNet training authorized until Brain reviews Stage 0/1.  
**Branch:** `brain/afcs-taskfree-affine-functional-memory`  
**Algorithm specification:** `research/AFCS_ALGORITHM_PROPOSAL.md`

## Mission

Implement Affine Functional Constraint Sketch (AFCS) as a standalone generic continual-learning mechanism. Validate the affine constraint construction, fixed-rank sketch, and constrained optimizer on controlled synthetic problems. Do not integrate with or modify BiCyc/H6.

## Non-negotiable boundaries

- No replay buffers, old examples, old labels, old dataloaders, stored input tensors, held-out old-task anchors, generative replay, or old-task validation samples in the training algorithm.
- No task IDs, task positions, task-boundary flags, future information, or task-specific schedules in the AFCS method interface.
- No BiCyc/H6 components: no Gaussian prototypes, Mahalanobis classifier, APG, LEBT, adapter transport, class-statistic transport, H6 controller, or BiCyc-specific head.
- Do not change official baseline code, canonical metric code, data splits, class order, or existing results.
- Persistent AFCS state must be one fixed-rank sketch with dimensions independent of task/sample count. Report exact bytes and parameter/rank scaling.
- The sketch must store affine rows including the intercept \(-D\theta_{anchor}\). Do not silently replace it with a homogeneous Jacobian basis or a Fisher diagonal.
- Do not start benchmark training before Brain explicitly approves the Stage 0/1 report.

## Stage 0 — Source and environment identity

1. Confirm branch and clean worktree.
2. Record base commit, current commit, source manifest, Python/PyTorch/CUDA versions, device and precision.
3. Confirm AFCS is standalone and does not import BiCyc/H6 modules.
4. Record the exact behavioral observable \(q_\theta(x)\) used in each test.
5. Add tests before any benchmark runner.

## Stage 1 — Implement the core

Implement the following pieces:

### 1. Matrix-free output-Jacobian sketch

For a current minibatch, compute
\[
D=\Omega^\top J_\theta(X)
\]
using VJPs. Never materialize the full \(m\times p\) Jacobian. The random sketch \(\Omega\) must be reproducible from an explicit seed. Include a small dense-Jacobian reference path used only in unit tests.

### 2. Affine anchor row

After the current minibatch update, at the updated parameter vector \(\theta'\), append
\[
M=[D, -D\theta'].
\]
Verify numerically that
\[
M[\theta';1]=0.
\]
The affine intercept is mandatory. No full per-sample parameter snapshots may be retained.

### 3. Fixed-rank Frequent Directions

Maintain a sketch \(S\in\mathbb R^{\ell\times(p+1)}\). Implement standard FD shrinkage or a mathematically equivalent deterministic fixed-rank compressor. The persistent state shape must not grow with the number of minibatches. Track the cumulative shrinkage/discarded-tail error \(\Delta_t\).

### 4. Constrained update solver

Split \(S=[A,c]\), define \(r=A\theta+c\), and solve
\[
\min_u\frac12\|u-u_0\|^2
\quad\text{s.t.}\quad
\|r+Au\|^2\le\|r\|^2+\xi.
\]
Start with \(\xi=0\). Use the low-dimensional Woodbury form and scalar bisection over the dual multiplier. Do not form \(A^\top A\) or any \(p\times p\) matrix.

### 5. Realized update correctness

Start with plain SGD. For any later optimizer, project the *actual proposed parameter displacement*, not merely the raw gradient. Report the optimizer state separately. Do not claim Adam/momentum correctness until the applied displacement is tested against the constraint.

### 6. State audit

The AFCS persistent state may contain only:
- \(S\);
- FD error/shrinkage scalars;
- explicitly declared random sketch seeds/state.

No old input, target, label, feature vector, logits, dataloader, model checkpoint, or task metadata may be retained by AFCS.

## Stage 2 — Required deterministic tests

All tests should be reproducible and pass on CPU where practical.

1. **Affine anchor identity:** for every appended batch, \(M[\theta_{anchor};1]\approx0\).
2. **Dense-vs-matrix-free Jacobian sketch:** compare VJP-produced \(D\) with a dense reference on a tiny network.
3. **Dense-vs-Woodbury solver:** compare the matrix-free constrained update against a dense QCQP solution on a tiny system.
4. **Feasibility:** after each update, verify \(\|S z_{new}\|^2\le\|S z_{old}\|^2+\xi+\text{tol}\).
5. **Current-loss descent:** on a smooth convex synthetic loss, verify the projection variational inequality and actual loss descent for a valid step size.
6. **Exact linear compatible tasks:** with no sketch truncation, verify the final solution matches the joint-training solution within tolerance when a shared solution exists.
7. **Conflicting linear tasks:** verify that AFCS exposes the unavoidable trade-off; do not expect zero forgetting when task constraints conflict.
8. **FD certificate:** compare \(\|\mathcal Mz\|^2\) against \(\|Sz\|^2+\Delta\|z\|^2\) while the full \(\mathcal M\) is retained only inside the test harness.
9. **Fixed memory:** after 1, 10, 100 and 1,000 updates, persistent AFCS state bytes must be identical for fixed \(p,\ell\).
10. **No hidden data storage:** inspect state dicts and object references; AFCS must not retain inputs, labels, logits, features, or old model copies.
11. **Class-output growth:** test zero-padding when output dimension grows; ensure old constraints do not accidentally constrain unseen-class logits.
12. **Numerical safety:** finite values, stable bisection, symmetric PSD Gram matrices, empty sketch, zero-rank and infeasible numerical edge cases.

## Stage 3 — Synthetic nonlinear diagnostic

Use a two-layer nonlinear MLP on a controlled sequence. The test harness may retain old inputs and exact old outputs **only for evaluation**, never as inputs to AFCS after acquisition.

Compare at identical parameter count and optimizer budget:

1. naive SGD;
2. EWC-style diagonal importance;
3. static Jacobian/OGD projection;
4. RSJ/Sketched Structural Regularization-style quadratic penalty;
5. AFCS with full affine constraints (small-model oracle);
6. AFCS with fixed-rank FD sketch.

Report:
- old-support output drift at each stage;
- old-task accuracy/regression loss;
- affine energy and FD residual certificate;
- Taylor remainder versus parameter path length;
- current-task learning curve;
- update plasticity ratio \(\|u^\star\|/\|u^0\|\);
- sketch rank and discarded-tail error;
- exact AFCS/model/optimizer bytes;
- wall-clock and VJP counts.

Include a fixed-feature/linear control where the Jacobian does not change. This tests whether AFCS's gains come from affine constraint retention rather than incidental optimization effects.

## Stage 4 — Prior-art reproduction check

Before claiming a new method, compare the implementation equations against:
- Heckel RSJ (2021);
- Li et al. Sketched Structural Regularization (2021);
- SketchOGD;
- IGFA's online curvature/subspace tracking and functional gate, if a reproducible implementation is available;
- PDCL's constrained-learning formulation (not necessarily its replay buffer).

Record exact differences in stored state, task-boundary access, anchor treatment, optimizer update and memory scaling. Do not claim novelty based only on naming differences.

## Stage 5 — Brain review gate (STOP)

Send Brain:
- commit and source manifest;
- complete test logs;
- exact equations as implemented;
- matrix-free vs dense reference error;
- affine energy and FD certificate plots;
- nonlinear old-support output drift and Taylor remainder;
- current-task plasticity ratio;
- exact memory/compute accounting;
- prior-art comparison;
- any deviations from this task book.

**Do not start CIFAR-100** until Brain explicitly approves.

## Stage 6 — Only after Brain approval

A separate benchmark task book will specify architecture, class order, baselines, seeds, budgets and acceptance gates. Expected first benchmark: CIFAR-100 class-incremental P0 (10×10 classes) and P3 (20×5 classes), with the AFCS code receiving a continuous minibatch stream and no task metadata.

Current project budget preference if approved: seeds 0/1/2 and 10ep → 30ep → 200ep, without skipping stages. The algorithm must not receive the epoch/task schedule; it is only part of the external benchmark protocol.

Compare against no-replay methods at matched model, memory and compute. BiCyc/B0 may be included only as an external performance reference, never as an algorithm dependency.

## Stop conditions

Stop and report if:
- the affine intercept is absent or incorrectly anchored;
- matrix-free Jacobian sketches do not match dense references;
- the Woodbury solver differs from the dense QCQP reference;
- compressed historical energy can increase beyond the declared FD/slack bound;
- persistent memory grows with task/sample count;
- AFCS stores any old input/label/feature/logit or task metadata;
- nonlinear Taylor error dominates affine residual even on short paths;
- current-task plasticity collapses at a rank that fits the memory budget;
- the method's only advantage is against naive SGD and it loses to RSJ/SketchOGD/IGFA at matched budgets.

A negative result is useful. Do not patch a failed mechanism with an unregistered controller or extra memory module.
