# PFTT: Pathwise Functional Tangent Transport for Rehearsal-Free Continual Learning

**Status:** SUPERSEDED exploratory proposal. Do not implement or train from this branch. The later full-text review of IGFA and sketched structural regularization showed closer prior art than the initial search exposed; see the AFCS branch for the revised selected proposal. PFTT's current-minibatch Jacobian transport also does not by itself establish old-support transportability.  
**Branch:** `brain/pftt-functional-tangent-transport`  
**Parent snapshot:** `executor/r376-stage0-fix`  
**Research scope:** generic neural continual learning; no BiCyc/H6 dependency.

## 0. Executive decision

The proposed algorithm is **Pathwise Functional Tangent Transport (PFTT)**.

Its central object is neither a parameter-importance diagonal nor a frozen historical gradient span. It is a **bounded, evolving frame of functionally sensitive parameter directions**, transported along the actual parameter trajectory by local Jacobian secant corrections.

At every online update, PFTT:

1. restricts the realized parameter displacement away from the current historical functional-sensitivity frame;
2. measures how the predictor's Jacobian changed on the *current* minibatch before and after that update;
3. transports the historical frame so that its output-response directions remain aligned under this local Jacobian change;
4. adds the current minibatch's functional-sensitivity directions;
5. compresses the resulting dual-frame envelope into a fixed-rank streaming sketch.

No old examples, old-task dataloaders, replay buffers, task IDs, task-boundary schedules, old-task validation examples, prototypes, Gaussian class statistics, or BiCyc components are used by the algorithm. The persistent method state is a fixed-rank set of parameter-space frames and scalar diagnostics. Its memory is bounded with respect to the number of tasks, though it scales with model parameter count and selected rank.

**Novelty claim is provisional.** The specific combination of *online Jacobian-frame transport + a residual-weighted old/current tangent envelope + fixed-rank compression* appears distinct from the inspected historical and literature methods. This is not a claim of proven worldwide priority; the Undermind deep search launched for this question is still running and must be completed before any paper-level novelty claim.

## 1. Why this direction follows from the project history

### 1.1 What the historical experiments rule out

The repository/workspace history gives the following negative constraints:

- ECAF/C016/C017 used Fisher-like readout sensitivity and feature-space operators. They did not establish a general old-function-preservation mechanism.
- IUSM retained optimizer dynamics; it did not reliably solve long-horizon retention.
- R42/R44 changed update centers/dynamics but did not establish an independent preservation signal.
- DSD/signed-damage diagnostics did not show independent predictive value beyond feature drift.
- ECAF-R/R2/R3 showed that matching moments, round-trip distributions, or pairwise geometry is not equivalent to preserving the classifier's decisions.
- R376 showed severe task-wise heterogeneity: early tasks could collapse while later tasks improved. A single scalar protection coefficient or aggregate accuracy cannot represent this.
- The H6 transport chain fits mappings on current-task inputs and applies them to old stored statistics. Historical audits explicitly identify the unverified extrapolation from current support to old support.

The transferable bottleneck is therefore not “we need another memory module.” It is:

> **When the network's representation and local function geometry move, how should a compact summary of old function-sensitive directions move with them, without revisiting old inputs?**

### 1.2 Why parameter anchoring is not the answer

An EWC-style penalty stores a metric around an old parameter center. A gradient-projection method stores a basis in the coordinates where old gradients were observed. Both can become stale when the nonlinear network's Jacobian rotates along the parameter trajectory.

PFTT hypothesizes that part of long-horizon forgetting is caused by treating historical functional directions as if their parameter-space coordinates were stationary. It explicitly transports the frame as the model changes.

### 1.3 Why static low-rank projection is not enough

SketchOGD, GPM, QGPM, CoSO, and PaLoRA make historical subspace storage/projection increasingly memory-efficient. They are important baselines, not novelty claims for PFTT.

The distinction proposed here is the **transport operator**: PFTT does not merely compress and reuse a fixed historical span. It estimates a local map from the pre-update functional tangent frame to the post-update frame using paired Jacobian actions on the same current minibatch. The old frame and its transported image are retained as a residual-aware envelope before compression.

## 2. Problem definition

Let a neural predictor be
\[
f_{\theta}(x)\in\mathbb R^{C_t},
\]
where \(C_t\) is the set of classes known so far. Use centered logits
\[
q_{\theta}(x)=H_t f_{\theta}(x),\qquad
H_t=I-\frac{1}{C_t}\mathbf 1\mathbf 1^\top,
\]
to remove the unidentifiable common-logit-shift direction. A fixed known label universe may be used in the first benchmark implementation; extending the output dimension as new labels arrive is also allowed, with zero-padding of previously absent output coordinates.

For the current minibatch \(X_t=(x_1,\ldots,x_b)\), stack the centered logits and define the parameter Jacobian
\[
J_t(\theta)=\frac{\partial\operatorname{vec}(q_{\theta}(X_t))}
{\partial\theta}\in\mathbb R^{m_t\times p},
\]
where \(p\) is the number of trainable parameters and \(m_t=bC_t\).

The method maintains a column-orthonormal frame
\[
B_t\in\mathbb R^{p\times r},\qquad B_t^\top B_t=I_r,
\]
which approximates the parameter directions that are functionally sensitive to the accumulated stream. A layerwise/blockwise implementation may maintain \(B_t^{(\ell)}\) for parameter block \(\ell\); the full-vector formulation defines the target object.

The memory rank \(r\) is fixed in advance for a run. Persistent PFTT state is \(O(pr)\), independent of the number of tasks. It is not independent of model size.

## 3. The algorithm

### 3.1 Constrain the *realized update*, not just the raw gradient

Given current loss gradient \(g_t=\nabla_\theta L_t\), the ideal first-order constrained update is
\[
\Delta\theta_t
=-\eta_t(I-B_tB_t^\top)g_t.
\]
This gives \(B_t^\top\Delta\theta_t=0\), so the update is orthogonal to the currently stored functional-sensitive directions.

For an optimizer with momentum, Adam preconditioning, or weight decay, projecting the raw gradient is not sufficient: the optimizer's realized parameter displacement can leave the nullspace. Therefore the implementation must project the **actual proposed parameter displacement**:
\[
u_t=\theta_t^{\mathrm{optimizer}}-\theta_t,
\qquad
\Delta\theta_t=(I-B_tB_t^\top)u_t,
\qquad
\theta_{t+1}=\theta_t+\Delta\theta_t.
\]
The first reference implementation should use plain SGD to establish the mechanism cleanly. Adam/momentum support is a later engineering extension; every applied displacement must still satisfy the projection invariant. The optimizer state must be reported separately from PFTT memory.

### 3.2 Transport the old frame through the Jacobian change

Before the update, compute the old frame's output response on the current minibatch:
\[
Y_t^- = J_t(\theta_t)B_t.
\]
After applying \(\Delta\theta_t\), compute
\[
J_t^+=J_t(\theta_{t+1}).
\]

Let \(\Omega_t\in\mathbb R^{m_t\times k}\) be a fresh normalized Rademacher/Gaussian output sketch, with \(k\ll m_t\). Define
\[
A_t=\Omega_t^\top J_t^+\in\mathbb R^{k\times p},\qquad
C_t=\Omega_t^\top J_t(\theta_t)B_t\in\mathbb R^{k\times r}.
\]

We seek a new frame \(V_t\) whose post-update function response matches the pre-update response on the sketched output coordinates, while staying close to the old frame:
\[
V_t=\arg\min_{V\in\mathbb R^{p\times r}}
\left\|A_tV-C_t\right\|_F^2
+\lambda_{\mathrm{tr}}\left\|V-B_t\right\|_F^2.
\]

This has the closed-form solution
\[
\boxed{
V_t=B_t+A_t^\top(A_tA_t^\top+\lambda_{\mathrm{tr}}I_k)^{-1}
(C_t-A_tB_t).
}
\]
Since \(A_t^\top=J_t(\theta_{t+1})^\top\Omega_t\), this requires only Jacobian-vector and vector-Jacobian products; the full \(m_t\times p\) Jacobian is never materialized.

Interpretation: \(V_t\) is the minimum-change parameter-space frame whose *local functional response* follows the old frame through the actual network update. This is a discrete parallel-transport step in the predictor's tangent geometry.

### 3.3 Measure transport residual independently

Use a second independent output sketch \(\widetilde\Omega_t\) on the same current minibatch to estimate
\[
\rho_t=
\frac{
\|\widetilde\Omega_t^\top[J_t(\theta_{t+1})V_t-
J_t(\theta_t)B_t]\|_F
}{
\|\widetilde\Omega_t^\top J_t(\theta_t)B_t\|_F+\epsilon
}.
\]
This is a **current-support local transport residual**, not an old-task validation score and not a certificate over unseen historical inputs. It is kept separate from task accuracy.

### 3.4 Add new functional directions and retain an uncertainty envelope

The current minibatch also contributes new functionally sensitive directions:
\[
G_t=J_t(\theta_{t+1})^\top\Omega_t.
\]
Let \(Q_t=\operatorname{orth}(G_t)\). Define a residual-based transport trust weight
\[
\alpha_t=\frac{1}{1+\rho_t^2}.
\]
When local transport is accurate, the transported frame receives more weight. When it is inaccurate, the untransported frame retains more weight rather than being silently overwritten.

Construct the frame-update matrix
\[
Z_t=
\left[
\sqrt{\alpha_t}V_t
\quad
\sqrt{1-\alpha_t}B_t
\quad
\gamma Q_t
\right],
\]
where \(\gamma\) is fixed by column normalization (not tuned per protocol). Update the memory using rank-\(r\) Frequent Directions (or an equivalent streaming truncated-SVD sketch):
\[
B_{t+1}=\operatorname{TopLeftSVD}_r(\operatorname{FD}_r(Z_t)).
\]

The two-frame envelope is intentional: if the local Jacobian transport is unreliable, PFTT does not pretend the old and new tangent frames are equivalent. The fixed-rank sketch makes the approximation loss explicit through its discarded spectral energy.

### 3.5 Online operation; no task-boundary logic

The update is performed on the incoming minibatch stream. It does not inspect task IDs, epoch counts, task positions, or task-boundary flags. New labels are simply new supervised outputs. No old dataloader, old sample, old validation example, prototype, Gaussian, or persistent teacher model is retained.

## 4. What PFTT is and is not

| Method | Persistent object | How it handles changing representation | Main distinction from PFTT |
|---|---|---|---|
| EWC / SI / MAS | Parameter importance / anchor | Usually fixed or slowly updated parameter metric | No transported functional tangent frame |
| OGD / SketchOGD | Historical output-gradient span or sketch | Historical span is stored in its observed parameter coordinates | No local Jacobian secant transport |
| GPM / QGPM | Layer activation/gradient subspace; QGPM quantizes it | Compresses/quantizes the historical subspace | No pre/post Jacobian-based frame transport |
| CoSO / PaLoRA | Historical low-rank update/task subspaces | SVD compression, projection, rank-aware pacing | No transported old-function response frame |
| S-FSVI | Variational predictive distribution evaluated at context inputs | Function-space Bayesian update | Requires context inputs/coresets in its standard form; not a fixed-rank tangent-frame transport |
| Keep Moving | Readout-visible/nullspace activation decomposition | Exact in a restricted linear architecture; deep approximation uses old-task gradients | No general nonlinear online tangent transport |
| BiCyc / H6 | Gaussian class summaries and learned feature adapters | Transports stored class statistics | PFTT has no prototype/Gaussian/readout dependency |
| **PFTT** | Fixed-rank frame of functional parameter sensitivities | **Locally transports the frame using paired pre/post Jacobian actions, then compresses an uncertainty envelope** | Core proposed mechanism |

This comparison does not imply that the listed methods are weak; they define the necessary baselines and prior-art boundary.

## 5. Conditional stability argument

PFTT cannot guarantee zero forgetting for arbitrary task streams with bounded memory. The memory lower-bound literature rules out such an unconditional claim in general.

A conditional first-order statement is possible. Fix a historical task distribution \(D_s\), and let \(F_s(\theta)\) denote its vector of predictive outputs. Assume at each later update:

1. **Local smoothness:** \(F_s\) has Jacobian-Lipschitz constant \(L_s\) along the parameter path, so
   \[
   \|F_s(\theta+\Delta)-F_s(\theta)-J_s(\theta)\Delta\|
   \le \frac{L_s}{2}\|\Delta\|^2.
   \]
2. **Transportability:** the transported frame spans the historical function-sensitive row space up to operator error \(\varepsilon_{s,t}\) on \(D_s\).
3. **Sketch adequacy:** the rank-\(r\) frame leaves historical Jacobian residual at most \(\delta_{s,t}\).
4. **Realized-step projection:** \(B_t^\top\Delta\theta_t=0\) is enforced after optimizer preconditioning.

Then, for one update,
\[
\|F_s(\theta_{t+1})-F_s(\theta_t)\|
\le
(\varepsilon_{s,t}+\delta_{s,t})\|\Delta\theta_t\|
+\frac{L_s}{2}\|\Delta\theta_t\|^2.
\]
Summing along the path gives
\[
\boxed{
\|F_s(\theta_T)-F_s(\theta_s)\|
\le
\sum_{t=s}^{T-1}
\left[
(\varepsilon_{s,t}+\delta_{s,t})\|\Delta\theta_t\|
+\frac{L_s}{2}\|\Delta\theta_t\|^2
\right].
}
\]

This exposes the exact trade-off: forgetting is controlled only when (i) the historical functional tangent remains transportable, (ii) sketch truncation error stays small, and (iii) applied update magnitudes are controlled. PFTT's \(\rho_t\) is an observable proxy for local transport quality on current support; it does **not** prove the transportability assumption on historical support. This limitation is a central falsification target, not something to hide.

## 6. Novelty boundary and risks

### Candidate novelty

The proposed contribution is the **online transport of historical function-sensitive parameter frames through actual nonlinear Jacobian changes**, coupled to a residual-weighted old/current frame envelope under fixed-rank compression.

### Not novel by itself

- orthogonal gradient projection;
- low-rank/SVD/Frequent-Directions compression;
- Jacobian/Fisher sensitivity;
- function-space preservation;
- rank-aware update scaling;
- current-input teacher comparisons.

### Main risks

1. **Support mismatch:** current minibatches may not identify how old-task Jacobians changed on old-task inputs. This is the largest scientific risk.
2. **Tangent rank growth:** fixed rank may discard important directions; report FD discarded energy and rank-sensitivity.
3. **Compute overhead:** JVP/VJP calls may be expensive. Report wall-clock and FLOPs, not just memory.
4. **Optimizer leakage:** projecting gradients before Adam is insufficient. The actual parameter displacement must be projected.
5. **Mutable buffers:** BatchNorm running statistics can change the function without a parameter update. First tests must either freeze/update-match normalization buffers across all methods or use a normalization scheme without hidden mutable state.
6. **Output-head growth:** when class count grows, output sketch dimensions change. The implementation must define zero-padding and preserve deterministic label ordering.
7. **Overprotection:** the old/current envelope may fill the rank budget quickly and block plasticity. Measure current-task acquisition and retained capacity separately.

## 7. Falsifiable predictions

PFTT is worth keeping only if all of the following survive controlled tests:

- Compared with a static SketchOGD/GPM-style frame at the same rank and memory, PFTT reduces old-task function drift after nonlinear parameter updates.
- The measured local transport residual predicts the offline old-support tangent mismatch better than a static frame's residual. This is evaluated offline only; old validation inputs are never fed into the algorithm.
- The advantage grows when the network's Jacobian tangent frame rotates, but disappears in a linear/fixed-Jacobian control where transport should be unnecessary.
- At matched memory and compute, PFTT improves the stability/plasticity frontier rather than merely freezing learning.
- Long-horizon performance does not collapse as task count increases; if it does, the fixed-rank transport hypothesis is falsified or the rank budget is inadequate.

A result that only beats naive SGD but loses to static OGD/GPM/QGPM/PaLoRA at matched memory is not evidence of PFTT novelty.

## 8. Prior-art set that must be cited and compared

The initial full-text review establishes these important boundaries:

- SketchOGD (Min et al., 2023): fixed-size online sketches of historical output gradients; its theoretical forgetting analysis is under an NTK/linearized model.
- Keep Moving (Anthes et al., CoLLAs 2023): readout-visible/nullspace decomposition; exact guarantee only for a one-hidden-layer linear model with fixed readout; deep-network approximation requires old-task gradients.
- Memory Bounds for Continual Learning (Chen, Papadimitriou & Peng, FOCS 2022): worst-case memory lower bounds; fixed-size state cannot universally solve arbitrary continual task streams.
- The Ideal Continual Learner (Peng et al., ICML 2023): exact no-forgetting as intersection of task minimizer sets under a shared-solution assumption; practical neural approximations remain difficult.
- Sequential Function-Space Variational Inference (Rudner et al., ICML 2023): function-space Bayesian retention, but standard context-point/coreset use means it is not automatically sample-free and fixed-memory.
- Learning Continually by Spectral Regularization (Lewandowski et al., 2024 preprint): controls layer spectral norms to retain trainability; it is not a historical functional tangent memory.
- QGPM (Kim et al., ICLR 2026): quantized gradient projection memory and quantization-error-aware projection.
- PaLoRA (Li et al., 2026 preprint): adaptive low-rank compression, nullspace projection and rank-aware pacing; directly rules out claiming these ingredients alone as novel.
- Loss of Plasticity in Deep Continual Learning (Dohare et al., Nature 2024): plasticity loss is distinct from forgetting; continual backprop restores plasticity but does not itself preserve old functions.
- Measuring Representational Shifts in Continual Learning (Kim et al., ICML 2025): representation discrepancy is an offline diagnostic, not an online functional memory algorithm.

- Heckel, *Provable Continual Learning via Sketched Jacobian Approximations* (arXiv:2112.05095v1, 2021): random left-sketches of task Jacobians are stored and used as quadratic regularizers. It does **not** transport historical Jacobians; its neural-network theory assumes a fixed NTK/Jacobian regime. This is direct prior art for sketched Jacobian memory, not for pathwise transport.
- Hidekel & Raviv, *Catastrophic Forgetting is Low-Rank: A Function-Space Theory for Continual Adaptation* (2026 preprint): derives a low-rank vulnerable output subspace for forgetting and proposes spectral regularization on its modes. It explicitly identifies online tracking of the vulnerable subspace under evolving representations as an open extension. PFTT's potential contribution is a concrete local secant-transport rule, but this is also the closest conceptual prior art and sharply narrows the novelty claim.
- Titsias et al., *Functional Regularisation for Continual Learning with Gaussian Processes* (2019): stores inducing inputs and function posteriors per task; it is not fixed-memory and retains old input locations.
- Knoblauch et al., *Optimal Continual Learning has Perfect Memory and is NP-hard* (ICML 2020): exact optimality is conditional and can require solving hard feasible-set intersections; it is not a universal impossibility theorem for every rehearsal-free neural learner.

**Novelty boundary after full-text review:** PFTT must not claim novelty for Jacobian sketches, low-rank vulnerable modes, or function-space regularization. The only candidate novelty is an online pre/post-Jacobian secant transport of a historical functional tangent frame, with a residual-weighted envelope and fixed-rank compression. This is an algorithmic extension to the online-tracking gap noted by Hidekel & Raviv, not an entirely unrelated invention. Whether it is useful depends on whether current-stream Jacobian secants predict old-support tangent rotation; the synthetic and offline diagnostics in the Executor task book are mandatory.

The Undermind deep search for additional 2023–2026 prior art is still running. Its results must be reviewed before public submission or any strong novelty statement.

## 9. Implementation scope

The first implementation must be a **standalone generic module**, not a subclass or patch of BiCyc/H6.

Suggested structure:

- `src/pftt/functional_tangent_memory.py`: state, projection, frame transport, fixed-rank compression.
- `src/pftt/jacobian_sketch.py`: matrix-free JVP/VJP output sketch helpers.
- `tests/test_pftt_linear_exactness.py`: exact linear/fixed-Jacobian invariance control.
- `tests/test_pftt_transport_rotation.py`: synthetic rotating-Jacobian test with known transport.
- `tests/test_pftt_memory_bound.py`: state size independent of number of updates/tasks.
- `research/PFTT_DIAGNOSTICS.md`: tangent residual, FD residual, old-support offline validation and compute accounting.

Do not import or call `bicyc.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, BiCyc prototype code, H6 controllers, APG, LEBT, or the Gaussian readout.

## 10. Decision

**Proceed to a controlled implementation and mechanism validation; do not start benchmark training yet.**

The first go/no-go question is whether the Jacobian-transport equation can be implemented correctly and cheaply, and whether it improves tangent-frame alignment in a synthetic nonlinear setting where the true mapping is known. If it cannot beat a frozen frame in that controlled setting, stop before CIFAR experiments.

The Executor handoff is in `executor/PFTT_EXECUTOR_HANDOFF.md`.
