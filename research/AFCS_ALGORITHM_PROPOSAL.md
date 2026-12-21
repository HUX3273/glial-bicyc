# AFCS: Affine Functional Constraint Sketch for Task-Free Rehearsal-Free Continual Learning

**Status:** SUPERSEDED as the lead novelty candidate; retain only as a required synthetic baseline for FAMe. No benchmark training is authorized.  
**Branch:** `brain/afcs-taskfree-affine-functional-memory`  
**Parent snapshot:** `executor/r376-stage0-fix`  
**Algorithm base:** generic neural predictor; no BiCyc/H6 dependency.

## 0. Executive proposal

I propose **Affine Functional Constraint Sketch (AFCS)**.

AFCS treats continual learning as maintaining a compact approximation to the intersection of historical *local functional-equivalence constraints*. Each time a current example or minibatch has been learned, AFCS records a local Jacobian constraint anchored at the parameter vector that produced the learned behavior. It stores neither the input nor the label: it stores only a randomized Jacobian sketch and one affine intercept per sketch row.

All historical affine constraints are merged into one fixed-rank streaming sketch. Before each new update, AFCS solves a convex projection problem: choose the parameter displacement closest to the ordinary optimizer step while preventing the compressed historical functional-drift energy from increasing.

This is deliberately different from:
- anchoring all parameters to a historical weight vector;
- keeping one Fisher/importance score per parameter;
- retaining one gradient or subspace per task;
- storing old examples, prototypes, Gaussian class statistics, or inducing inputs;
- transporting old class statistics through a task-specific adapter.

**The central object is an affine functional constraint manifold**, not a BiCyc classifier or a new glial controller.

The proposed algorithm is task-free at the method interface: it consumes the next minibatch only. It does not read task IDs, task positions, task-boundary flags, future information, old dataloaders, or old-task validation samples. Its persistent AFCS state is fixed-rank and therefore independent of the number of observed samples/tasks for fixed model size and rank. The memory still scales as \(O(\ell p)\) in model parameter count \(p\) and sketch rank \(\ell\).

Novelty is provisional. The inspected literature contains close components—sketched Jacobian regularization, online curvature tracking, and primal-dual constrained learning—but I found no exact match for the full combination of **per-minibatch affine Jacobian anchors + one global task-free streaming sketch + a non-increase constrained parameter update**. This requires a final prior-art audit before any publication claim.

## 1. Why this is the selected direction

### 1.1 What the project history teaches

The reusable evidence from the H6/BiCyc and FSCCL history is:

- ECAF/C016/C017 show that Fisher sensitivity, readout geometry and feature-space operators do not automatically preserve old end-to-end behavior.
- IUSM shows that preserving optimizer dynamics is not the same as preserving historical functions.
- R42/R44 show that changing the update center can alter plasticity without proving retention.
- DSD/signed-damage work did not establish independent predictive value beyond representation drift.
- ECAF-R/R2/R3 show that moment, covariance or round-trip geometry preservation does not guarantee decision preservation.
- R376 shows strong task-wise heterogeneity: an average score can hide severe early-task damage while later tasks improve.
- H6's current-support statistical transport has a known extrapolation weakness: fitting a map on current data does not establish behavior on historical input support.

The resulting research question is:

> Can we preserve a compact set of *historical local function constraints* directly, rather than infer old-task behavior from current-task statistics or freeze parameter importance around old weights?

### 1.2 Why affine constraints, not just a Jacobian or Fisher matrix

For an observed input \(x_i\), let \(q_\theta(x_i)\) be the chosen behavioral observable. Around the parameter vector \(\theta_i\) at which that example has just been learned,
\[
q_\theta(x_i)
\approx q_{\theta_i}(x_i)+J_i(\theta-\theta_i),
\qquad
J_i=\left.\frac{\partial q_\theta(x_i)}{\partial\theta}\right|_{\theta_i}.
\]

The local first-order condition for preserving the acquired behavior is
\[
J_i(\theta-\theta_i)\approx0.
\]

This is an **affine constraint**. It has both a linear part \(J_i\) and an anchor \(-J_i\theta_i\). A plain Jacobian row-space or Fisher matrix loses the per-minibatch affine anchor structure. AFCS stores the pair in a single augmented row:
\[
m_i^\top=
\begin{bmatrix}
D_i & -D_i\theta_i
\end{bmatrix},
\]
where \(D_i\) is a compressed output-Jacobian sketch. For \(z=[\theta;1]\),
\[
m_i^\top z=D_i(\theta-\theta_i).
\]

The method therefore approximates the intersection of all observed local minibatch function-preservation constraints with a single evolving affine sketch.

## 2. Problem and observable definition

Let the current predictor be
\[
f_\theta(x)\in\mathbb R^{C_t}.
\]
AFCS accepts a differentiable observable map
\[
q_\theta(x)\in\mathbb R^{d_q(t)}.
\]
The observable defines *what behavior is being preserved*. For a general regression or fixed-output task, it can be the full output. For class-incremental learning, the first implementation should test two explicit variants:

1. **AFCS-feature:** \(q_\theta(x)=h_\theta(x)\), the fixed-dimensional penultimate representation.
2. **AFCS-score:** concatenate the fixed-dimensional representation with centered logits for the classes currently defined. When new classes appear, the observable dimension grows; past constraints are zero-padded and do not constrain logits that did not yet exist.

The second variant preserves old observed score behavior but cannot constrain the future-class logits on old inputs that were unavailable when those classes were introduced. This is a fundamental limitation of no-old-input learning, not something to conceal.

For a minibatch \(X_t=(x_1,\ldots,x_b)\), stack the Jacobian:
\[
J_t(\theta_t)=
\frac{\partial\operatorname{vec}(q_{\theta_t}(X_t))}
{\partial\theta}
\in\mathbb R^{m_t\times p}.
\]
Let \(\Omega_t\in\mathbb R^{m_t\times s}\) be a normalized random output sketch. Form
\[
D_t=\Omega_t^\top J_t(\theta_t)\in\mathbb R^{s\times p}.
\]
The full Jacobian is never materialized. \(D_t\) can be computed by \(s\) vector-Jacobian products. Use a fresh, reproducibly seeded Rademacher sketch initially; compare Gaussian sketching only as an ablation.

Because the output sketch acts on the *stacked minibatch output coordinates*, each row of D is a random linear combination across examples and output dimensions in that minibatch. The first reference implementation must also include a samplewise variant on tiny synthetic problems, so the effect of cross-example mixing is measurable. The scalable benchmark variant may use batchwise sketches, but it must not be described as preserving every individual example exactly; its approximation error is part of the hypothesis.

The current minibatch is first trained under the old AFCS constraints. **After** its update, evaluate the Jacobian at the updated parameters \(\theta_{t+1}\), compute \(D_t\), and append the affine rows
\[
M_t=
\begin{bmatrix}
D_t & -D_t\theta_{t+1}
\end{bmatrix}.
\]
Anchoring after the supervised update is important: AFCS preserves the behavior the model has acquired *after learning the current minibatch*, rather than freezing its pre-learning predictions.

No input \(x_i\), label \(y_i\), logit target, feature vector, task ID, or task index is stored in AFCS memory.

## 3. Fixed-rank affine functional memory

Let the conceptual uncompressed historical constraint matrix after \(t\) minibatches be
\[
\mathcal M_t=
\begin{bmatrix}
M_1\\M_2\\\vdots\\M_t
\end{bmatrix}
\in\mathbb R^{n_t\times(p+1)}.
\]
AFCS does not retain \(\mathcal M_t\). It maintains a Frequent-Directions (FD) sketch
\[
S_t\in\mathbb R^{\ell\times(p+1)},
\]
where \(\ell\) is fixed for the run. The sketch is updated by appending the new rows \(M_t\) and applying the standard FD shrinkage/compression step.

Write
\[
S_t=[A_t\;c_t],\qquad
z_t=\begin{bmatrix}\theta_t\\1\end{bmatrix},\qquad
r_t=A_t\theta_t+c_t.
\]
The compressed historical affine energy is
\[
\boxed{\mathcal E_t(\theta)=\frac12\|A_t\theta+c_t\|_2^2
=\frac12\|S_t[\theta;1]\|_2^2.}
\]

The anchor column \(c_t\) is crucial: it preserves the local linearization's reference point without storing a full \(\theta_i\) for every observation. It is one scalar per sketch row, not a per-sample parameter snapshot.

### Memory

Persistent AFCS state is:
- the current model parameters (ordinary model state);
- the FD sketch \(S_t\), of size \(\ell(p+1)\);
- a small scalar FD shrinkage/error ledger;
- ordinary optimizer state, reported separately.

Thus AFCS-specific memory is \(O(\ell p)\), independent of task/sample count for fixed \(p,\ell\). It is not independent of model size. All byte counts must be reported; no “constant memory” claim is allowed without specifying \(p\), \(\ell\), precision and optimizer state.

## 4. Constrained update: protect the historical affine manifold

Let \(g_t=\nabla_\theta L_t(\theta_t)\) and let the ordinary SGD proposal be \(u_t^0=-\eta g_t\). AFCS selects the nearest update to this proposal subject to non-increase of the compressed historical functional energy:
\[
\boxed{
\begin{aligned}
u_t^\star
&=\arg\min_u\frac12\|u-u_t^0\|_2^2\\
&\text{subject to}\quad
&\|A_t(\theta_t+u)+c_t\|_2^2
\le \|A_t\theta_t+c_t\|_2^2+\xi_t.
\end{aligned}}
\]
The first experiment fixes \(\xi_t=0\). This removes a task-specific protection schedule and asks the clean scientific question: can the model learn new data while remaining on, or moving toward, the accumulated affine functional manifold?

Since \(u=0\) is feasible whenever \(\xi_t\ge0\), the optimization problem is always feasible. If \(\xi_t=0\) and the historical affine residual is already zero, feasible updates lie in the nullspace of \(A_t\).

### 4.1 Low-dimensional dual solution

Define \(r_t=A_t\theta_t+c_t\). For a Lagrange multiplier \(\lambda\ge0\), the minimizer of the Lagrangian is
\[
u_t(\lambda)=
(I+\lambda A_t^\top A_t)^{-1}
\left(u_t^0-\lambda A_t^\top r_t\right).
\]
Using Woodbury,
\[
\boxed{
u_t(\lambda)=u_t^0-
A_t^\top(A_tA_t^\top+\lambda^{-1}I_\ell)^{-1}
(A_tu_t^0+r_t).
}
\]
Choose \(\lambda\) by one-dimensional bisection so that the quadratic constraint is met (or use \(\lambda=0\) if the unconstrained update is feasible). The only matrix solve is \(\ell\times\ell\), not \(p\times p\).

Implementation must use a matrix-free or sketch-space solve. Do not materialize \(A_t^\top A_t\).

### 4.2 Stability/plasticity result for the compressed constraint

Because zero is feasible and \(u_t^\star\) is the Euclidean projection of \(u_t^0=-\eta g_t\) onto a convex feasible set containing zero, the projection variational inequality gives
\[
g_t^\top u_t^\star
\le -\frac{1}{\eta}\|u_t^\star\|_2^2.
\]
If the current loss has \(L\)-Lipschitz gradient, then
\[
L_t(\theta_t+u_t^\star)
\le L_t(\theta_t)
-\left(\frac1\eta-\frac L2\right)\|u_t^\star\|_2^2.
\]
Therefore for \(0<\eta<2/L\), the current minibatch loss decreases unless the feasible projection returns zero. This is a precise stability/plasticity trade-off: the constraint cannot increase the retained affine energy, while current-task learning proceeds along the feasible component of the ordinary gradient.

This statement is about the **compressed affine constraint energy**, not a blanket guarantee of old-task accuracy.

## 5. What can be guaranteed about historical function behavior?

For an individual historical observation \(x_i\), suppose \(q_\theta(x_i)\) has \(L_i\)-Lipschitz Jacobian in a region containing the parameter path. Taylor's theorem gives
\[
\|q_\theta(x_i)-q_{\theta_i}(x_i)
-J_i(\theta-\theta_i)\|
\le \frac{L_i}{2}\|\theta-\theta_i\|_2^2.
\]
Thus the actual behavioral drift is bounded by:
1. the affine residual \(\|J_i(\theta-\theta_i)\|\);
2. the nonlinear Taylor remainder;
3. the output-sketch approximation error;
4. the FD compression error.

If the output sketch is a subspace embedding for the row space of the relevant Jacobian, then
\[
\|J_i(\theta-\theta_i)\|^2
\approx
\|\Omega_i^\top J_i(\theta-\theta_i)\|^2.
\]
The embedding error must be measured or bounded; a small random sketch dimension does not automatically preserve every output direction.

For the uncompressed matrix \(\mathcal M_t\), standard FD guarantees give an additive spectral approximation of the form
\[
0\preceq \mathcal M_t^\top\mathcal M_t-S_t^\top S_t
\preceq \Delta_t I,
\]
where \(\Delta_t\) is controlled by the discarded spectral tail and sketch rank. Hence
\[
\|\mathcal M_t z\|_2^2
\le \|S_tz\|_2^2+\Delta_t\|z\|_2^2.
\]
If the AFCS update ensures
\[
\|S_tz_{t+1}\|_2^2
\le \|S_tz_t\|_2^2+\xi_t,
\]
then
\[
\|\mathcal M_tz_{t+1}\|_2^2
\le
\|\mathcal M_tz_t\|_2^2
+\xi_t+\Delta_t\|z_{t+1}\|_2^2.
\]
With an exact sketch (or rank sufficient to retain the full row space), \(\Delta_t=0\) and the full affine linearized energy is non-increasing. With finite rank, the FD error ledger quantifies the gap.

**No universal no-forgetting theorem is claimed.** The true nonlinear function can drift due to Taylor remainder, the output sketch can miss modes, and the FD tail can grow. The method is useful only if these errors remain small enough on the target stream.

## 6. Why this is not a renamed EWC, OGD, GPM, or IGFA

| Method | Stored state | Update constraint | Difference from AFCS |
|---|---|---|---|
| EWC / SI / MAS / EWC-DR | Parameter importance and parameter anchor | Penalize weighted parameter displacement | AFCS stores output-Jacobian affine constraints, not per-parameter importance |
| RSJ (Heckel) | Randomly sketched Jacobian per task | Quadratic Jacobian regularizer | AFCS uses one global task-free sketch with per-minibatch affine anchors and a constrained projection update |
| Sketched Structural Regularization (Li et al., 2021) | CountSketch of task Jacobian rows; online combination with one current parameter anchor | Importance-style quadratic penalty | AFCS retains the affine intercept \(-D_i\theta_i\) for each observation inside the shared sketch; it does not recenter all historical constraints at the latest parameter vector |
| OGD / SketchOGD | Historical output-gradient span/sketch | Project updates away from that span | AFCS sketches affine constraints, including anchor offsets, and controls their aggregate residual energy |
| GPM / QGPM | Activation/gradient subspace; quantized basis in QGPM | Orthogonal projection | AFCS is not a feature-subspace memory or basis quantizer; its state is an augmented affine constraint matrix |
| IGFA | Online Gauss–Newton/second-moment subspace, gates and task/cache state | Selective share/protect projection | IGFA is the closest online geometry comparator; AFCS uses a single affine anchor sketch and a task-free energy constraint, without task-wise gates or held-out micro-cache gradients |
| PDCL | Per-task/per-sample loss constraints and dual variables, plus replay buffer | Primal-dual constrained optimization | AFCS uses no old samples or task-indexed dual coordinates; it compresses local functional constraints into one shared sketch |
| CABA | Held-out historical anchors (input representations) | Accept/reject/interpolate candidate updates under worst-anchor KL | AFCS stores no anchor inputs and constrains the optimizer during learning; it cannot claim CABA's finite-anchor behavioral certificate |
| FRCL / S-FSVI | Per-task inducing inputs and function posterior | Function-space KL regularization | AFCS stores no inducing inputs and has a fixed-rank shared sketch |
| EFC | Feature-space predictive-sensitivity matrix plus class prototypes/statistics | Feature drift penalty and prototype rehearsal | AFCS has no class-specific prototypes, Gaussian statistics or replay |
| PMF-CL | Aggregate Hessian/curvature state for quadratic tasks | Pareto-optimal or surrogate-constrained update | AFCS is a local functional constraint method for neural predictors, not a quadratic task-loss aggregator |

The comparison is deliberately narrow. AFCS does not claim that its individual ingredients—Jacobians, sketching, Frequent Directions or constrained optimization—are new.

## 7. Closest prior art and exact novelty boundary

The full-text review identified these critical comparisons:

1. **Heckel, “Provable Continual Learning via Sketched Jacobian Approximations” (2021).** RSJ stores task-indexed random left-sketches \(K_T=S_TJ_T\) and regularizes later parameter updates with their quadratic forms. Its linear-model results are strong; its neural guarantee uses an NTK/fixed-Jacobian regime. It does not describe one task-free global FD sketch of per-minibatch affine constraints with the QCQP update above.
2. **Li et al., “Lifelong Learning with Sketched Structural Regularization” (2021).** This is closer than ordinary EWC: it CountSketches per-example Jacobian rows and combines sketches online, but its online penalty uses one current parameter anchor and task-boundary importance construction. AFCS's proposed distinction is retaining each observation's affine intercept in the common sketch, so historical constraints are not silently recentered at the latest model.
3. **IGFA, “Interference and Retention in Continual Learning” (2026 preprint).** It tracks an occupied low-rank subspace online using current second moments/Gauss–Newton curvature, and includes threshold-free functional gates. This is the closest recent geometric method. Its reported method includes task-specific bases/gates and held-out micro-cache gradients; AFCS proposes a single global affine constraint sketch and does not use task-wise gates or old-data caches.
4. **Hidekel & Raviv, “Catastrophic Forgetting is Low-Rank: A Function-Space Theory for Continual Adaptation” (2026 preprint).** It identifies low-rank vulnerable output modes and proposes spectral regularization. It retains task probes/eigenspaces and does not give the AFCS task-free affine-sketch recurrence.
5. **PDCL (2023).** It formulates past-task risks as constraints and uses per-task/per-sample dual variables to allocate a replay buffer. AFCS borrows the constrained-optimization viewpoint but not the replay or task-indexed dual state.
6. **CABA (2026 preprint).** It checks candidate updates on held-out historical anchors and has conditional off-anchor bounds. AFCS is a training-time affine constraint, not a post-update gate; it does not store held-out input anchors.
7. **PMF-CL (2026 preprint).** It gives fixed \(O(d^2)\) state for quadratic regression/QUB tasks. It does not establish the corresponding recurrence for deep nonlinear class-incremental networks.

The candidate novelty is therefore exactly:
> **A task-free, single-state, fixed-rank sketch of per-minibatch affine Jacobian constraints, with an online nearest-gradient constrained update that controls the aggregate historical affine residual.**

This is a precise proposal, not a verified first. Before any paper submission, search the full related-work graph for affine constraint sketches, sketch-based constrained optimization, and online functional feasible-set compression.

## 8. Known limitations and falsification risks

1. **Linearization drift:** the old Jacobian is frozen at its acquisition parameter. If \(\|\theta-\theta_i\|\) grows, the Taylor remainder can dominate. AFCS must report parameter path length and nonlinear audit error.
2. **Output sketch error:** a small \(s\) may miss functionally important output modes. Sweep \(s\) and compare against dense Jacobian controls on small models.
3. **FD truncation:** \(\Delta_t\) may grow with stream length. If the error ledger becomes large, the fixed-rank memory no longer certifies preservation.
4. **Aggregate-energy masking:** non-increase of a sum of squared affine residuals does not imply every old task's residual is non-increasing. One task can worsen while another improves. This is especially important given the historical R376 task-wise asymmetry. Report the full task-by-stage accuracy matrix, worst-task accuracy, lower-decile task accuracy and old-output drift; do not rely on a single average.
5. **Class-incremental output growth:** future-class logits did not exist at old anchors. AFCS-score cannot preserve their future behavior on old inputs without old inputs. AFCS-feature preserves a fixed representation but is not a formal guarantee of final class decisions.
6. **Plasticity collapse:** with \(\xi=0\), the feasible region can become too restrictive. Measure update plasticity ratio \(\|u^\star\|/\|u^0\|\), current-task loss and new-class accuracy.
7. **Memory/compute:** \(O(\ell p)\) state and \(s\) VJPs per batch may be expensive. Report full-system bytes, runtime, and FLOPs.
8. **Privacy:** Jacobian sketches are not raw samples, but are not automatically private. Do not claim differential privacy or immunity to inversion.

The first version must not add a second controller, damage predictor, task gate, or class-statistic module to compensate for failures. If AFCS fails one of these tests, report the failure rather than adding another mechanism family.

## 9. Falsifiable predictions

AFCS is worth advancing only if:

- On linear regression with compatible tasks and enough sketch rank, it approaches the exact joint-training solution and its affine energy is non-increasing.
- On conflicting linear tasks, it exposes the distortion/plasticity trade-off rather than claiming zero forgetting.
- On a small nonlinear network, affine residual and Taylor remainder jointly predict offline old-output drift better than parameter distance or diagonal Fisher alone.
- At matched memory, it beats or meaningfully complements RSJ, Sketched Structural Regularization, SketchOGD/GPM and IGFA—not merely naive fine-tuning.
- It does not hide early-task collapse behind average accuracy.
- At fixed \(p,\ell\), AFCS state bytes remain identical after 1, 10, 100 and 1,000 minibatches.

A result that only improves aggregate affine energy but worsens old-task accuracy is not a successful continual-learning result.

## 10. Research decision

AFCS is retained as a comparator, not the selected novelty claim. The prior-art review established that OGD, SketchOGD and Sketched Structural Regularization already cover much of its gradient/Jacobian sketching and fixed-memory foundation. The affine intercept and non-increase energy constraint are real mathematical distinctions, but they are not yet a sufficiently strong novelty case by themselves.

The next candidate is FAMe, documented in `research/FAME_ALGORITHM_PROPOSAL.md`. AFCS should be implemented only as a small synthetic comparator if needed; do not spend benchmark budget on it.
