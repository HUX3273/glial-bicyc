# R338 — H6 algorithm reconstruction, evidence-constrained bottleneck, and research plan

Date: 2026-12-18
Research base: `executor/h6-autoresearch` at `e2cb8be628b6aff47cf8944d5472a8768446ae50`.
This document is a Brain-side reconstruction and research plan. It does not authorize training or change the algorithm.

## 1. Verified project objective and comparison contract

The project modifies the official BiCyc class-incremental learner internally. It does not seek a new external controller or a biologically literal glial network. The frozen acceptance protocols are P0 (10 tasks × 10 classes) and P3 (20 × 5), using the canonical class order. The performance comparator is protocol-, budget-, and seed-matched official BiCyc with `lambda_bi=2.95` (B0-H6WEIGHT), not paper-default `lambda_bi=5.0`. Seeds are 0,1,2. Canonical Eq.27 metrics are A_last, A_inc, F_last; report P_w because F_last = P_w - A_last.

The new R338 rule is appended to `EXPERIMENT_PROTOCOL.md`: in addition to the existing 30ep three-metric gate, each protocol must have at least 80% of tasks whose 30ep terminal accuracy is >= paired B0. This is 8/10 for P0 and 16/20 for P3, computed from the paired three-seed mean per task; all seed-level margins are also reported. It is not a historical peak metric. This prospective rule does not retroactively invalidate historical 200ep results.

## 2. Algorithm reconstruction from the current source

### 2.1 Official BiCyc base

At each task, the official learner:
1. copies the current backbone into `old_model`;
2. trains the backbone on the current task with CE plus bidirectional distillation;
3. fits an adapter on current-task images to map old features into the current feature space;
4. transports stored old Gaussian class statistics through that adapter (mean-only or sampled full/diag covariance path according to configuration);
5. estimates current-task class Gaussian statistics;
6. constructs the Mahalanobis readout, optionally with feature/covariance normalization.

The official bidirectional objective in `src/approach/bicyc.py` is, with notation aligned to source:
```
L = L_CE
  + lambda_bi [ ||D(z_new)-z_old||^2 + ||A(z_old)-sg(z_new)||^2 ]
  + lambda_cycle [ ||A(sg(D(z_new)))-sg(z_new)||^2
                 + ||D(sg(A(z_old)))-sg(z_old)||^2 ]
  + lambda_pair L_pair.
```
The exact reduction and pairwise geometry are source-defined; this compact expression is not a replacement for their implementation.

### 2.2 H6 changes the operators and update paths

H6 is an internal BiCyc extension. It routes A and D residual maps through distinct spectral operators. Source convention:
```
D_g(z) = z + (D_net(z)-z) P_D
A_g(z) = z + (A_net(z)-z) P_A
```
The operators are not interchangeable; they live in the source-defined feature bases and have different directions/roles. The LEBT controller builds the masks/bases from stored feature statistics. H6 also has the APG feature-gradient preconditioner on the CE/anti-collapse channel, and a routed evaluation/readout path in the active scope. The task-boundary adapter fit and Gaussian-statistic transport are distinct from the online backbone update.

A key asymmetry follows from the actual detach semantics:
- D-direction `L_new2old = MSE(D_g(z_new), z_old.detach())` has a backbone gradient through `z_new` and the D map.
- A-direction `L_old2new = MSE(A_g(z_old), z_new.detach())` has no direct backbone gradient through its target; it trains the adapter.
- The cycle terms use detached inner maps/targets and have no direct backbone gradient through the corresponding feature target.
- The old-space pair-preserve term `pair(z_old.detach(), D_g(z_new))` does send gradient through D into the backbone.
- APG routes the CE/AC feature gradient through its own operator. Thus the backbone update is not accurately described as symmetric A/D joint protection.

R331-A exact reconstruction is the authoritative historical gradient evidence: 204 active task-boundary probes; direct A-coordinate backbone gradient zero 204/204; cycle direct gradient zero 204/204; reconstructed total gradient decomposition max relative error 8.83e-7; parameters/buffers unchanged. It found CE-vs-D opposition, but no universal Euclidean conflict scalar. Fisher/readout-weighted interaction separated by protocol and arm. Pair-old and AC contributions were small in that probe. Important caveat: all 204 AC probes required 1e-3 Cholesky jitter and showed high jitter sensitivity in the AC gradient itself, although AC magnitude was much smaller than CE and D. Do not treat AC geometry estimates as numerically robust without a follow-up stability analysis.

### 2.3 Readout and statistics are not one geometry

Official BiCyc evaluation with normalization compares normalized query features and normalized stored means, using class-specific inverse covariance matrices. The stored Gaussian statistics are nevertheless estimated and transported in the underlying feature coordinates before covariance normalization/inversion. Therefore, a direction discarded by the instantaneous normalized query/prototype comparison may still affect the *future transported Gaussian state* and hence later readout. This is a plausible cross-stage coupling, not yet a demonstrated causal explanation.

The source also contains optional H6-specific readout/gating paths and many dormant research switches. Any candidate audit must establish the active config and exact scope, rather than infer the active algorithm from a module's existence or docstring.

## 3. What the latest C020–C022 evidence actually says

- C020 replaced the D coordinate anchor by old-class posterior KL at roughly 1/50 loss scale; it failed.
- C021 matched the KL dose to the coordinate MSE; 30ep accuracy remained negative and the F advantage was lost. This jointly rejects the claim that old-class posterior matching alone can replace the coordinate anchor in this H6 path.
- C022 replaced the D coordinate MSE by the normalized angular chord loss. At 30ep it improved A_last/A_inc strongly on both protocols but worsened F_last on both. Its gain is not a pure geometry result because the angular objective was about 1/9–1/11 of the original MSE scale.
- R337 adds task-wise terminal evidence: C022's paired three-seed mean terminal accuracy beat B0 on only 5/10 P0 tasks and 13/20 P3 tasks. Early tasks are systematically below B0; many middle/late tasks are above B0. C021 coverage was 3/10 and 10/20. C023's 10ep attempt was stopped before summaries and is not evidence.

This changes the bottleneck statement. The issue is not simply “global accuracy vs forgetting.” The D-anchor geometry/dose trade changes *which parts of the task chain* are retained versus acquired. Aggregate A_last/A_inc can improve while the earliest stored tasks lose terminal accuracy. The new 80% gate prevents that concentration from being hidden.

## 4. Mathematical decomposition that should guide the next analysis

For a single feature pair (y=D_g(z_{new})), (x=z_{old}), write:
```
r_y = ||y||, r_x = ||x||, cos(theta) = (y^T x)/(r_y r_x)
||y-x||^2 = (r_y-r_x)^2 + 2 r_y r_x (1-cos(theta)).
```
This is an exact identity for nonzero vectors. It shows the coordinate MSE combines:
1. a radial/norm-matching component;
2. an angular component, weighted by the product of radii.

C022's objective is instead:
```
|| y/||y|| - x/||x|| ||^2 = 2(1-cos(theta)).
```
It therefore changes both the presence of the radial penalty and the radius-dependent weighting of angular error. A scalar loss-dose match alone does not make the gradient fields equivalent: the gradient direction and Jacobian are changed. C023's proposed EMA scalar (now aborted) would not have solved this conceptual issue even if run, because matching scalar loss magnitudes does not match the radial/tangential gradient components, their per-example distributions, or their projection through the D router and backbone Jacobian.

For the normalized readout (u(z)=z/||z||), its Jacobian away from zero is:
```
J_u(z) = (I - u u^T)/||z||
J_u(z) z = 0.
```
Thus pure radial perturbations are first-order invisible to the normalized query feature. Yet C022's worse forgetting suggests at least one of the following must be true:
- radial information affects the *future* Gaussian statistics/transport before normalization;
- radial changes interact with class-specific covariance estimation/normalization and are not globally invisible;
- C022's lower effective dose, not the removed radial direction, caused the retention loss;
- the observed terminal deficits are mediated by another path (adapter, APG, readout scope, or task-boundary distribution update).

These are competing hypotheses. None should be promoted to a new algorithm until archived per-task evidence separates them.

## 5. Research directions: candidates are not yet authorized

### Direction A — decompose the D-anchor by its actual gradient geometry

Scientific question: Is C022's accuracy/retention exchange caused by removing the radial gradient component, by changing the angular gradient weighting, or by reducing the total D-backbone update?

The next step is not immediately to add a radial penalty. First reconstruct, on existing archived C022/B0 states if available, per-example and per-task:
- radial and tangential components of the original MSE gradient at (y=D_g(z));
- angular-loss gradient and its norm after the D-map Jacobian and backbone Jacobian;
- actual optimizer-scaled D contribution relative to CE and APG-routed CE;
- per-task old-class Gaussian mean norm, covariance trace/eigen spectrum, and normalized-readout changes before/after `adapt_distributions`;
- correlation/mediation with the task-wise terminal accuracy margin.

If checkpoints are absent, do not claim these quantities can be recovered from aggregate JSONL. Check the actual archived artifacts first. This is an offline evidence-mining task, not a training request.

### Direction B — test whether the “radial” component is a future-state statistic rather than a current-readout statistic

The normalized readout null direction is exact locally, but the Gaussian update may carry scale into future tasks. The analysis must derive the chain:
```
z_new -> D_g / A_g adapter fit -> transported (mu_old, Sigma_old)
       -> covariance shrink/normalization/inverse -> future Mahalanobis scores.
```
For a common scalar rescaling (z -> c z), distinguish invariances of:
- normalized means;
- raw covariance;
- normalized covariance (correlation matrix);
- class-specific inverse covariance;
- Mahalanobis distances after all transforms.

Do not assume the whole pipeline is scale invariant because the query and means are normalized: covariance preprocessing and shrinkage order matter. Derive the exact source transformation and identify which radial perturbations cancel and which survive.

### Direction C — only after A/B, derive a functional radial metric

If evidence shows radial changes in stored class distributions cause future readout damage, the candidate should penalize the *readout-relevant radial state*, not indiscriminately restore full coordinate MSE. The derivation must:
- be invariant to arbitrary feature-unit rescaling where the official pipeline is invariant;
- retain only radial degrees of freedom that survive the Gaussian/readout chain;
- use only stored sufficient statistics and current online features;
- be stable for low-norm vectors and near-singular covariance;
- separate objective scale from gradient geometry;
- have a bit-identical zero/off path and no task ID, task position, protocol label, or future information.

A plausible family is a class-conditional radial discrepancy in the metric induced by the *composed* transport-plus-readout map, not a raw scalar norm penalty. This is a research family, not yet a formula or a candidate. Its Jacobian/Hessian must be derived before implementation.

### Direction D — investigate the task-wise coverage pattern, not just mean metrics

The R337 margins show early tasks below and later tasks well above B0. Determine whether this pattern follows:
- task age / number of subsequent transport operations;
- class-wise cumulative Gaussian transport error;
- D-router spectral support saturation;
- per-class norm/covariance drift;
- readout mode sensitivity;
- seed-level variation.

Use only source-defined task matrices and online-observable statistics. Do not introduce task-index-specific corrections. A protocol-invariant mechanism should respond to a state variable with the same semantics in P0 and P3, not to “task 0–4” or “last 40% of tasks.”

## 6. Scientificity / feasibility / novelty tests before any candidate

Every proposed formula must pass all of these:

1. **Scientificity:** derived from the exact live computational graph; explains both C020/C021 and C022 outcomes; predicts the observed per-task sign pattern; includes a falsifier; does not mistake correlation for causality.
2. **Feasibility:** uses tensors already present or cheaply computed in H6; does not require old images/replay or future tasks; correct detach/gradient path; bounded memory/compute; finite gradients under actual fp16/2080Ti path; robust covariance regularization.
3. **Novelty:** distinguish from coordinate MSE, Fisher-weighted MSE (C018), posterior KL (C020/21), angular chord (C022), dose-matched angular loss (C023 aborted), EWC/Fisher, LwF, and standard cosine/radial decompositions. Merely summing known losses is not a novelty claim. The contribution must be the derived composed metric or a principled online approximation with a demonstrable invariant and new empirical capability.

## 7. Required GitHub audit before a new candidate

The current branch contains stale and conflicting artifacts. In particular, `R334_R343_SPIRAL_PLAN.md` does not describe the actual C021/C022 implementations; the authoritative facts are source flags, commits, run configs, and append-only iteration entries. The current executor branch also has a broad historical code surface (LEBT, APG, ECAF and numerous environment-gated variants). A module or class being present does not prove it was active in a run.

Before creating any new candidate, the Brain audit must build a source-grounded table for every potentially relevant prior candidate/branch:
`candidate -> parent/base commit -> exact changed code/flag -> activation evidence -> config/run identity -> 10/30/200 results -> task-wise profile -> verdict -> reusable inference`.
At minimum cover C016–C023, C018 Fisher transport, C019 APG-off, C020/C021 posterior transport, C022 angular anchor, the aborted C023, and the historical LEBT onset/transport schedule work (U20/C30/C31 and relevant R122–R138 evidence). Also inspect the dormant `h6_invariant_ops.py` proposals and older FSCCL branches only for mathematical ideas that can be grounded in current H6 state. Do not equate branch existence with validated result.

Repair the candidate/claim/experiment registries only after their actual schemas and provenance are inspected. Keep the audit append-only and do not rewrite old conclusions.

## 8. Executor boundary

No GPU experiment is authorized by this document. Brain owns repository/history inspection, mathematical derivation, literature-to-formula analysis, and candidate design. Executor is engaged only after a single candidate has:
- exact formula and source insertion point;
- derivation and assumptions;
- proof of intended gradient path (autograd test);
- scientificity/feasibility/novelty review;
- one-factor implementation contract and off-path identity test;
- 10ep/30ep task-wise outputs and automatic gates, including the new 80% coverage rule.

At that point a separate executor taskbook will specify implementation and staged runs. No 200ep authorization can bypass either the three-metric G30 gate or the 80% per-task terminal-accuracy gate.


## 9. R339 source-level correction and refined hypothesis (2026-12-18)

A re-read of the exact R330 probe implementation corrects an earlier ambiguity: R330's `transport_support_error_mean` is measured on the retrospective old-class probe, not on current-task-only images. The script loads `probe_old.pt`, computes `z_old=old_model(x_old)`, `z_curr=model(x_old)`, applies the saved task-local transport adapter `A_g(z_old)), and compares it with `z_curr`. The Gaussian mean/covariance errors are also computed from this old-class probe. These diagnostics therefore already measure old-class A-support and post-transport statistic mismatch on a fixed retrospective probe set.

The measured R330 pattern is mixed: for P3, C017's A-support MSE is lower than C016 at late tasks, while its Gaussian mean error is higher; covariance error also changes in the opposite direction. This rejects the simplistic claim that A's pointwise support fit alone explains retention loss. The missing object is the **composition and distributional readout over the full stored Gaussian support**: R330 does not evaluate `D_g(A_g(z))) over old-class Gaussian support, nor compute the old-class cubature classification margin under the post-transport readout.

R339 taskbook `research/R339_GAUSSIAN_PUSHFORWARD_CYCLE_AUDIT.md` therefore authorizes a zero-update audit of the existing 270 R330 task bundles. It tests a falsifiable hypothesis: current-task detached cycles may leave the task-boundary Gaussian pushforward insufficiently constrained, so `D_g o A_g` can fail to preserve stored old-class distributions even when A-support error on a fixed old probe is acceptable. No algorithm modification or training is authorized.

R331-A count correction: the report's prose arithmetic (P0 45 + P3 171 = 216, then 12 inactive = 204) is inconsistent. The aggregate's 204 actual task records decompose as:
- B0-H6WEIGHT: P0 tasks 1–9 × 3 seeds = 27; P3 tasks 1–19 × 3 seeds = 57; total 84.
- C016 and C017: active LEBT tasks P0 5–9 × 2 arms × 3 seeds = 30; P3 5–19 × 2 arms × 3 seeds = 90; total 120.
- Total = 204. The 48 absent C016/C017 pre-onset records are expected because LEBT is inactive before task 5. The 204 validated records remain supported by the aggregate JSON; only the report's explanatory count arithmetic is wrong.
