# C111 — PVQ Functional-Nullspace Innovation Reinvestment (FNIR)

**Research Brain design / implementation note**  
Branch: brain/C111-PVQ-FNIR  
Parent: exact C101-PVQ code 08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b  
Base semantics: H6-AR + C074 TTFC + C101 PVQ; no changes to PVQ scoring or stored Gaussian state.

## 1. Decision

C101 PVQ's 200ep evidence shows a specific decomposition, not a generic accuracy failure:

- P0: mean immediate diagonal acquisition I=-1.00pp; relative diagonal-to-terminal change R=+1.22pp; terminal D=+0.215pp.
- P3: I=-7.34pp; R=+7.55pp; terminal D=+0.205pp.
- P3 tasks 11–19 are mostly terminal-negative because immediate acquisition is weak; R is often strongly positive but cannot repay the initial deficit. At task 19, R=0 by definition and D=I=-13.8/-15.4pp.
- PVQ is eval-only: it changes the query statistic from mean-of-two-normalized-views to normalize-of-pooled-raw-views. It cannot directly create a training-side acquisition deficit.

The new candidate must act only on the training-time feature gradient, preserve PVQ unchanged, and avoid touching the identity KD path. The question is not how to make all gradients larger; it is which APG-suppressed acquisition directions are functionally invisible to the old Gaussian readout?

## 2. Historical evidence and deduplication

| Family / experiment | Observed result relevant to C111 | What C111 does not repeat |
|---|---|---|
| C101 PVQ, 200ep×2 | Long-horizon retention and aggregate metrics improve vs B0-H6WEIGHT, but coverage is only P0 6/10,6/10 and P3 9/20,10/20. Immediate acquisition is the dominant task-tail weakness. | Does not alter readout, prototypes, covariance, or PGQ transport. |
| C074 TTFC | Two-view query consistency fixes the view-convention mismatch; 30ep/200ep acquisition still degrades. | No additional view averaging or readout score change. |
| C099 Pareto / C065 FGC / C034 TCP-APG | Gradient mixing/projection families produced task coverage failures; C099 changed CE/KD objective weights. | C111 does not merge CE and KD, does not use PCGrad/Pareto coefficients, and never edits KD. |
| C104 UAC | Unrouted-feature anti-collapse regularization improved some metrics but missed P3 coverage. | C111 does not add a new loss or anti-collapse term. |
| C105 BRAS | Refreshing the LEBT A-router basis did not solve cross-protocol coverage. | C111 does not refresh or rotate LEBT bases. |
| C106 2VBR | Two-view boundary regression improved acquisition but retention largely cancelled it. | C111 does not add paired-view A-map regression or boundary losses. |
| R371 SGCP / R372 SBGCP | Strongly active gradient-conflict protection compressed forgetting but damaged accuracy/coverage. | C111 does not suppress KD or solve CE/KD conflict by another projection. |
| R376 LBMT | Peak/diagonal accuracy increased, but long-horizon terminal accuracy and coverage worsened; early tasks were harmed. | C111 does not add a margin-preservation loss or change A/D adapters. |
| C016/R376 predictive-Fisher basis | Existing H6 basis is a global old-centre routing geometry. | C111 uses the local Jacobian of the actual Gaussian decision margin, then conditions it on the current batch's empirical CE Fisher. It is not another fixed-rank basis refresh. |

A conceptual precedent is the readout-range/nullspace decomposition in Anthes et al., Keep moving: identifying task-relevant subspaces to maximise plasticity for newly learned tasks, CoLLAs/PMLR 274 (2025): feature changes in a task readout's nullspace can preserve old function while leaving plasticity available. C111 specializes this idea to H6's stored class-conditional Mahalanobis readout and its APG feature-gradient channel. This is a source of principle, not a copied implementation. https://proceedings.mlr.press/v274/anthes25a.html

## 3. Mathematical paradigm

Let z in R^64 be the shared feature tensor. H6's current task CE gradient is routed by APG:
g_route = P^T g_CE.
For the same forward logits, the un-routed per-example CE feature gradient is available exactly because the classifier is linear:
g_i = W^T(p_i-e_yi),    F_new = (1/B) sum_i g_i g_i^T.
F_new is the current minibatch empirical Fisher in feature space.

### 3.1 Old-readout functional sensitivity

For each stored old class c, let u_c=normalize(mu_c). Under the canonical pooled-view Mahalanobis score,
q_j(u)=(u-m_j)^T Lambda_j (u-m_j), m_j=normalize(mu_j), Lambda_j=Sigma_j^-1.
Find the nearest competing old class j(c)=argmin_{j!=c} q_j(u_c). Since q_c(u_c)=0, the local old decision margin is m_c(u)=q_j(c)(u)-q_c(u), and its feature Jacobian at the stored centre is
J_c = (2/||mu_c||) (I-u_c u_c^T) Lambda_j(c) (u_c-m_j(c))
when the readout normalizes queries (omit the normalization Jacobian only if runtime readout is explicitly unnormalized).

The old functional-sensitivity metric is
F_old = (1/C_old) sum_c J_c^T J_c, PSD.
It uses only stored Gaussian sufficient statistics, no old images and no replay. Unlike a class-centre span, it measures directions that locally move actual old-class decision margins.

### 3.2 Generalized innovation spectrum

Normalize each Fisher by its trace:
Fbar_old=F_old/trace(F_old), Fbar_new=F_new/trace(F_new).
Use an isotropic floor to make the old metric invertible:
R=Fbar_old+I/D, A=R^-1/2 Fbar_new R^-1/2.
Let A=Q diag(lambda_k) Q^T. A direction with large lambda_k carries strong current-task discriminative gradient energy per unit old-readout sensitivity. Its smooth parameter-free innovation gate is
h_k=lambda_k/(1+lambda_k), in [0,1).
This is a generalized-eigenvalue filter, not a fixed-rank cutoff, task-index schedule, or protocol-specific coefficient.

### 3.3 Reinvest only APG-suppressed acquisition

Let P=U diag(p_k) U^T be the symmetric APG operator. The suppressed-only component is
g_lost=U diag((1-p_k)_+) U^T g_CE.
Directions APG already amplifies are never reinjected. In the whitened innovation metric:
g_corr=D_att R^-1/2 Q diag(h_k) Q^T R^1/2 g_lost, where D_att=U diag((1-p_k)_+) U^T is applied again on the output so the correction remains entirely inside APG-attenuated eigenspace.
Then:
1. cap ||g_corr||_F <= ||g_lost||_F;
2. for each example, set its correction to zero if g_i^T g_corr_i < 0;
3. if APG's measured route does not match P^T g_i, if P is materially nonsymmetric, or any required statistic is invalid, fail closed to zero correction.

The final CE feature gradient is g_route+g_corr. The KD feature gradient, AC gradient, classifier/distiller/adapter parameter gradients, LEBT A/D maps, Gaussian transport, and PVQ readout remain unchanged. The hook is on the shared feature tensor only, matching the locality of native APG.

Interpretation: C111 does not weaken old-readout-sensitive directions. It reinvests at most the amount APG removed, and only in directions that the current task's CE Fisher identifies as discriminative but the stored old Gaussian decision margins identify as weakly visible. It targets immediate acquisition while keeping the mechanism that produced PVQ's retention advantage untouched.

## 4. Implementation status in this branch

- Added src/approach/h6_functional_innovation.py with old_readout_margin_fisher, empirical_ce_fisher, and functional_innovation_reinvestment.
- Added tests/test_h6_functional_innovation.py for PSD/permutation invariance, analytic CE-gradient identity, identity-APG no-op, attenuation-subspace confinement, boundedness, and fail-closed behavior.
- The helper is deliberately not yet enabled in the production training path. Executor taskbook owns wiring, extended hook tests, identity probe, and staged experiments.
- Exact PVQ parent is frozen at 08d06ee8; do not silently rebase onto C109/SCC or another evolving H6-AR branch.

## 5. Falsifiable predictions

1. On P3, correction should activate on APG-routed batches and recover a larger fraction of APG-suppressed CE gradient in high generalized-innovation directions than on P0. This is a prediction, not an activation requirement.
2. The old-margin quadratic energy g_corr^T F_old g_corr, normalized by g_corr^T F_new g_corr, should be lower than for raw APG-suppressed component g_lost.
3. Per-task immediate acquisition I_t should improve most in the late-task tail, while terminal retention R_t and PVQ decision-change behavior remain close to PVQ parent.
4. If telemetry shows no APG attenuation, no generalized innovation energy, or no task-tail I improvement, the mechanism is falsified even if an aggregate metric moves by chance.

## 6. Known risks

- Nearest-competitor margin Jacobian is a local approximation at stored class means, not a full old-data Fisher. It can miss curved or multi-modal boundaries.
- Current-task empirical Fisher is minibatch noisy. Trace normalization and the 64-D eigensolve limit scale sensitivity, but batch variability must be reported.
- If old margin Jacobians span all 64 dimensions, the generalized spectrum may offer little low-sensitivity innovation; this is a meaningful negative result, not a reason to lower rank by hand.
- The per-example CE safety mask may remove many corrections. Its fraction must be reported rather than tuned.
- The helper's linear-head formula assumes canonical CE head and zero label smoothing; Executor must assert these runtime assumptions before enabling the candidate.

## 7. Promotion contract

The only formal baseline is protocol/budget/seed-matched Official BiCyc B0. C101 PVQ itself is a paired diagnostic parent, not the acceptance baseline. Reuse a PVQ-parent result only when source/config/seed/budget identity is exact; otherwise do not infer a parent delta.

- 10ep seed0 P0/P3: ΔA_last=candidate−B0 > 0, ΔA_inc=candidate−B0 > 0, and ΔF_gain=B0_F_last−candidate_F_last > 0 and terminal coverage >=80% (P0 8/10, P3 16/20).
- 30ep seed0 P0/P3: same strict metrics and coverage gates.
- 200ep seeds0/1 P0/P3: 2-seed mean of all six protocol-metric gains strictly positive, with ΔA_last=candidate−B0, ΔA_inc=candidate−B0, and ΔF_gain=B0_F_last−candidate_F_last, and each seed independently has >=80% terminal coverage. In addition, no seed/protocol may have F_last worse than its exact PVQ parent; coverage must be at least the PVQ parent's coverage.
- No 5-seed expansion, no baseline reruns when exact cells exist, no in-place coefficient tuning after a failed stage.
