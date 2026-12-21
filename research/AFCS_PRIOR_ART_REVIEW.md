# AFCS Prior-Art Review: Exact Mechanism Boundaries

**Scope:** rehearsal-free, task-free, fixed-rank functional constraints for neural continual learning.  
**Status:** literature review for the AFCS proposal; not a claim of exhaustive worldwide priority.

## 1. Closest methods

### 1.1 RSJ — Heckel (AISTATS 2022)

Paper: [Provable Continual Learning via Sketched Jacobian Approximations](https://proceedings.mlr.press/v151/heckel22a.html).  
Code: [MLI-lab/regularization_based_continual_learning](https://github.com/MLI-lab/regularization_based_continual_learning).

- Stores per-task random left-sketches \(K_t=S_tJ_t\) of prediction Jacobians.
- Regularizes later learning with the quadratic form \(K_t^\top K_t\).
- Full Jacobians give exact joint-training equivalence for linear least squares; sketched guarantees are for specified linear and NTK settings.
- Memory in the stated implementation scales with task count, approximately \(O(pKs)\).
- It does not define one task-free global FD sketch of per-minibatch affine rows \([D_t,-D_t\theta_t]\), nor the constrained non-increase QCQP proposed in AFCS.

**Boundary:** Jacobian sketching itself is prior art. AFCS's candidate distinction is the affine anchor column, global fixed-rank stream compression and constrained update.

### 1.2 Sketched Structural Regularization — Li et al. (ACML 2021)

Paper: [PMLR page](https://proceedings.mlr.press/v157/li21b.html).  
PDF: [PMLR PDF](https://proceedings.mlr.press/v157/li21b/li21b.pdf).

- CountSketches per-example Jacobian rows used to construct an importance matrix.
- Has an online aggregation rule for sketches, so fixed-size sketching across tasks is not itself new.
- The online regularizer is centered at the latest parameter vector \(\theta^*\); it combines task importance sketches into a moving quadratic penalty.
- The paper's online theorem is for a fixed vector and is not a simultaneous all-parameter guarantee.

**Boundary:** AFCS must not claim novelty for online aggregation of Jacobian sketches. Its narrower distinction is retaining each minibatch's affine intercept \(-D_t\theta_t\) in the augmented sketch, rather than only combining homogeneous importance sketches and recentering at the latest parameter anchor.

### 1.3 IGFA — Störk (2026 preprint)

Paper: [arXiv:2607.09202](https://arxiv.org/abs/2607.09202).

- Derives an exact interference functional in frozen-feature settings and a path-averaged curvature identity for general twice-differentiable losses.
- Tracks a low-rank occupied subspace online from current second moments / Gauss–Newton curvature.
- Uses signed functional gates to share aligned directions and protect conflicting directions.
- Its implementation description includes task-specific bases, task-level gates and held-out micro-cache gradients; the experiments are predominantly task/domain-organized rather than the strict boundary-free class-incremental setting targeted by AFCS.
- It already covers online curvature tracking and functional non-increase ideas. This is a close comparator and prevents any broad novelty claim about “online functional subspace tracking.”

**Boundary:** AFCS's proposed distinction is not online subspace tracking. It is the affine anchored constraint state and the single global fixed-rank sketch with a nearest-gradient QCQP. AFCS must be compared directly against IGFA if a reproducible implementation is available.

### 1.4 Low-rank function-space forgetting — Hidekel & Raviv (2026 preprint)

Paper: [arXiv:2606.18024](https://doi.org/10.48550/arXiv.2606.18024).

- Derives a two-task NTK predictor of old-output drift and identifies low-rank vulnerable output modes.
- Proposes spectral regularization on those modes.
- Uses task probes/eigenspaces and does not provide the task-free, fixed-rank affine-constraint recurrence proposed in AFCS.
- Identifies online tracking of vulnerable subspaces under representation evolution as an open extension.

**Boundary:** Low-rank vulnerability and spectral protection are prior art. AFCS does not claim them as novel.

### 1.5 PDCL — Elenter et al. (2023)

Paper: [Primal-Dual Continual Learning: Stability and Plasticity through Lagrange Multipliers](https://arxiv.org/abs/2310.00154) (verify exact bibliographic metadata before citation).

- Formulates past-task risks as constraints and updates task/sample dual variables.
- Uses replay-buffer samples to evaluate past constraints and allocates buffer memory by dual sensitivity.
- Retains per-task/per-sample constraint coordinates.

**Boundary:** Constrained optimization and dual variables are prior art. AFCS's distinction is replacing replay-evaluated risk constraints with an affine Jacobian sketch that can be evaluated from parameters alone, without task-indexed dual coordinates.

### 1.6 CABA — Ariq & Shahid (2026 preprint)

- Uses held-out historical anchors and a worst-anchor KL test to accept/reject or interpolate a candidate update.
- Its finite-anchor certificate is conditional on support coverage and Lipschitz assumptions.
- It stores historical anchor representations/inputs; it is a post-proposal behavioral acceptance gate, not a training-time affine Jacobian constraint.

**Boundary:** Worst-anchor retention checks are prior art. AFCS does not store input anchors and does not claim CABA's support-wide certificate.

### 1.7 Other relevant families

| Work | What it already contributes | AFCS distinction |
|---|---|---|
| SketchOGD (Min et al., 2023) | Fixed-size online sketch of historical output gradients; projection away from approximate span | AFCS stores affine Jacobian constraints and solves a constrained update, not only a gradient-span projection |
| FRCL (Titsias et al., 2019) / S-FSVI (Rudner et al., 2023) | Function-space retention through GP/variational summaries at context points | Standard forms retain inducing/context inputs and task-specific summaries |
| Hindsight Anchors (Chaudhry et al., 2021) | Prediction anchoring at learned input-space anchors | Stores anchor inputs and replay examples |
| EFC (Magistri et al., 2024) | Feature-space predictive-sensitivity matrix | Also uses class prototypes/statistics and taskwise processing |
| PMF-CL (Nair et al., 2026 preprint) | \(O(d^2)\) aggregate curvature state for quadratic regression/QUB losses | Task-batched quadratic framework; not a general deep task-free class-incremental method |
| EWC-DR (Liu & Chang, CVPR 2026) | Stronger importance estimation for EWC | Still a parameter-space importance/anchor penalty estimated at task boundaries |
| QGPM (Kim et al., ICLR 2026) | Quantized GPM basis, quantization-error-aware projection | Compresses gradient/activation subspaces; does not retain affine anchors |

## 2. What AFCS may legitimately claim

A defensible claim, if experiments support it, is:

> We introduce a task-free rehearsal-free continual-learning update that stores a single fixed-rank sketch of affine output-Jacobian constraints, including their parameter anchors, and projects each new optimizer proposal onto a non-increasing historical affine-energy set.

Do **not** claim:
- the first Jacobian-sketch method;
- the first fixed-memory gradient/subspace method;
- the first online curvature tracker;
- the first function-space continual learner;
- exact preservation of arbitrary old-task behavior;
- privacy guarantees from not storing raw examples;
- bounded memory independent of model size.

## 3. Required novelty falsification

AFCS should be rejected as a novel contribution if a direct reimplementation or paper comparison shows that:
1. Li et al.'s online Sketched SR can be written as the same augmented affine constraint sketch under a change of coordinates and update objective;
2. IGFA's retained state and functional gate already encode the same per-observation affine anchors and global fixed-rank update set;
3. the affine intercept does not improve old-output drift or task-wise accuracy at matched memory;
4. AFCS only improves the compressed energy while actual old-task behavior degrades;
5. the memory/error certificate becomes vacuous at the rank needed for CIFAR-scale models.

The first executor task is therefore implementation and synthetic mechanism validation, not benchmark optimization.
