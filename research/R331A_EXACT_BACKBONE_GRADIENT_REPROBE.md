# R331-A — Exact Backbone-Gradient Reprobe from Frozen R330 Bundles

**Executor handoff: offline data re-analysis only. No training.**  
Parent Brain branch: brain/r331-offline-state-mining @ 77e3160befa9cc39c9e8851354c878dd3c281f28  
Input evidence: executor/h6-autoresearch @ f2c8a2e240ba4e42bff852b0e9a74f3968005189, research/r330_evidence/

## 1. Why this task exists — mandatory correction

The R330 probe script has a material mismatch with the actual training graph.

In research/r330_evidence/scripts/r330_probe_one.py, the D-gradient loop computes:
\[
L_1=MSE(D_g(z_{new}),z_{old}),\qquad
L_2=MSE(A_g(z_{old}),z_{new})
\]
and differentiates L1+L2 with respect to z_new.

But actual source in src/approach/bicyc_lebt.py::_distill_routed defines:
\[
L_{old\to new}=MSE(A_g(z_{old}),z_{new}.detach()).
\]
Therefore the actual backbone derivative of this term is exactly zero. The R330 probe omitted the detach on the target and introduced a spurious gradient from L2.

The actual LEBT backbone feature-gradient terms must be reconstructed from the full training objective:
- CE: criterion(features, targets);
- D new→old: L_new2old, with the actual runtime effective lambda_bi;
- pair-preserve old-space component: lambda_pair * _pairwise_geom_loss(z_old.detach(), D_g(z_new)), when the legacy pair-preserve branch is active;
- alpha * loss_ac(features, beta), as used in inherited train_backbone;
- any other active term only if source and run flags prove it has a nonzero derivative with respect to current backbone features.

Terms that do NOT directly contribute to grad(z_new) in the audited legacy LEBT path:
- L_old2new, because its z_new target is detached;
- both cycle terms, because their inner mapped features / targets are detached;
- pair-preserve new-space component, because z_new is detached and z_new_hat=A_g(z_old) is independent of z_new;
- TCTC/engram terms in the routed distillation block, which act on stored prototypes and A_g rather than current z_new.

If angular-SCC or other H6 hook branches are active, do not assume the legacy pair-preserve formula. Read exact saved config and reconstruct the active branch. If an active term cannot be reconstructed, report it as missing and do not call the decomposition exact.

## 2. Scope and hard boundaries

Use only the 270 existing frozen task-boundary bundles referenced by the R330 MANIFEST and their saved fixed probes. Do not rerun training, data loaders, model fitting, adapter fitting, or any optimizer. Do not change any model/controller parameter or source algorithm code. No 10ep/30ep/200ep run, no new seed, no candidate, no hyperparameter search.

A new analysis-only script may be added under research/r330_evidence/scripts/ on executor/h6-autoresearch. Preserve original R330 scripts unchanged and hash them before/after.

The purpose is to correct/recompute offline diagnostic quantities, not alter or overwrite original R330 evidence.

## 3. Exact gradient computation contract

For each eligible task boundary and fixed probe batch, load the frozen saved model, old_model, criterion, distiller, adapter, router and flags. Set all modules to eval; freeze all parameters; use only z_new as the differentiation target.

Compute scalar batch losses exactly as used in train_backbone, with matching reduction semantics:
\[
L_C = CE(z_{new},y),\quad
L_D = \lambda_{bi}^{eff}L_{new\to old}
+\lambda_{pair}L_{pair,old},\quad
L_{AC}=\alpha L_{AC,raw}.
\]

where:
\[
L_{new\to old}=MSE(D_g(z_{new}),z_{old})
\]
and
\[
L_{pair,old}=\_pairwise\_geom\_loss(z_{old}.detach(),D_g(z_{new})).
\]

For the exact active legacy branch, the pairwise helper is the source implementation in bicyc.py: cosine metric computes MSE between full normalized pairwise cosine-similarity matrices; distance metric computes MSE between full pairwise Euclidean distance matrices. Use the configured metric/default exactly as the live call does. Preserve actual batch-size reduction and any random subsampling behavior; if batch size exceeds 128, reproduce the exact sampled subset deterministically from the saved probe or explicitly report that the historical random subset cannot be recovered.

The effective lambda_bi is not automatically the config field lambda_bi. Source multiplies the base value by active _glia_action distill_mult OR task scale, HarmonicBalance _bh.scale, and _frac_gain(). Read saved run flags/diagnostics and reconstruct the exact effective coefficient for that task. If any multiplier is unavailable, emit a bounded sensitivity analysis and label the coefficient unresolved; do not silently substitute 2.95.

Use autograd to obtain:
\[
g_C=\nabla_{z_{new}}L_C,\quad
g_D=\nabla_{z_{new}}L_D,\quad
g_{AC}=\nabla_{z_{new}}L_{AC}.
\]
Also compute the actual combined feature gradient:
\[
g_{total}=\nabla_{z_{new}}(L_C+L_D+L_{AC}).
\]
Save full float32 tensors per task: z_new, g_C, g_D_new2old, g_D_pair_old, g_D, g_AC, g_total. Save scalar losses, coefficients, branch flags, gradient norms and pairwise gradient cosine. Save tensor shapes, dtype, source bundle identity and SHA256.

The AC term is alpha * loss_ac(features,beta) in inherited train_backbone; preserve exact covariance/jitter behavior. If the R330 1e-3 jitter fallback is required, report raw and jittered calculations separately and quantify their gradient difference.

## 4. Fisher-metric analysis

Reconstruct and save full matrices in the common current-feature coordinate system:
- F_post: post-transport old-class predictive Fisher from stats_post and covs_inverted at current boundary;
- F_pull: J_Dg^T F_old J_Dg, using exact routed D_g Jacobian at each fixed probe example and old readout Fisher from the previous boundary.

Never compare old-space F_old directly with current-space gradients. Save F_post and F_pull separately and record exact normalization flag and Fisher constructor.

For each F, compute from the full batch gradients:
\[
Q_C(F)=\frac1B\sum_i g_{C,i}^TFg_{C,i},\quad
Q_D(F)=\frac1B\sum_i g_{D,i}^TFg_{D,i},
\]
\[
Q_{CD}(F)=\frac1B\sum_i g_{C,i}^TFg_{D,i},
\quad
\rho_F=\frac{Q_{CD}(F)}{\sqrt{Q_C(F)Q_D(F)}+\epsilon}.
\]
Report Euclidean cosine using the same exact g_C and g_D. Also report AC cross terms and total:
\[
Q_{total}(F)=\frac1B\sum_i g_{total,i}^TFg_{total,i}.
\]

Because pairwise loss couples samples, additionally report the batch-level exact gradient and its quadratic form:
\[
\mathcal Q_{total}(F)=\langle \nabla_Z L_{total},\,\nabla_Z L_{total}F\rangle_F.
\]
Explain the distinction between per-example decomposition and batch-coupled pairwise contribution; do not treat coupled pairwise gradients as independent per-example losses.

For spectral decomposition, save eigensystem of F and per-mode CE, D, cross and AC contributions. Do not truncate to k=2/4/8/16/32/64 before full-matrix calculation. Existing chi_k values remain descriptive secondary summaries.

## 5. Required output and validation

Create:
- research/r330_evidence/r331_exact_gradients/<protocol>_<arm>_s<seed>/taskXX.npz (or lossless tensor format);
- one JSON metadata file per task with coefficients, active branches, hashes and diagnostics;
- aggregate JSON/CSV with paired seed values for P0/P3 × B0/C016/C017;
- a short R331A_EXACT_GRADIENT_REPROBE_REPORT.md.

Validation:
1. Original R330 files and SHA256 unchanged.
2. All bundle manifests re-verified against MANIFEST; missing server artifact => exact missing path, no inference.
3. L_new2old gradient matches direct autograd through D_g.
4. L_old2new gradient w.r.t z_new is exactly zero when actual detached target is used.
5. Cycle and pair-new terms have zero direct backbone gradient under source detach semantics.
6. Pair-old term gradient matches autograd through D_g and finite-difference directional check.
7. Effective coefficient reconstruction matches saved runtime telemetry; if not, mark unresolved.
8. F_post/F_pull PSD within numerical tolerance; Jacobian finite and autograd/finite-difference consistent.
9. Reconstructing all active feature-dependent terms yields g_total matching autograd of combined scalar loss within relative error 1e-5 (or report numerical reason).
10. No optimizer object/step; before/after hashes of all loaded parameters and buffers identical.

## 6. Decision output

Report results separately for protocol, arm, task and seed. Do not average across P0/P3 or across task boundaries before showing paired values.

The Brain will decide whether:
- Euclidean conflict remains absent after correction;
- Fisher-metric interaction reveals a reproducible readout-weighted effect;
- pair-preserve dominates or changes the direction;
- any candidate D-router redistribution is justified.

This task does not authorize a candidate or any training. The final objective remains an H6-internal, protocol-general improvement over official BiCyc B0 on P0 and P3 for canonical 200ep A_last, A_inc and F_last.
