# R339 — Gaussian Pushforward / Bi-directional Cycle Audit (offline-only Executor taskbook)

Date: 2026-12-18
Base Executor source: executor/h6-autoresearch @ e2cb8be628b6aff47cf8944d5472a8768446ae50.
Brain branch: brain/r338-h6-mathematical-reconstruction.
**Authorization: offline analysis only. No training, no optimizer, no gradient update, no candidate implementation, no 10ep/30ep/200ep run.**

## 0. Why this audit is needed

The current BiCyc/H6 training graph has two different supports:

- Backbone D/A objectives are trained on the current task's images, using paired features from the current and frozen old backbone.
- At task boundary, the A adapter is applied to stored old-class Gaussian statistics to transport the old memory into the current feature coordinates.

In the actual source:
- _distill_routed forms z_old = old_model(images), z_new = features, D_g(z_new), A_g(z_old).
- L_new2old trains D on current-task images.
- L_old2new = MSE(A_g(z_old), z_new.detach()) trains A on current-task images; it has zero direct backbone gradient.
- L_cycle_new = ||A_g(D_g(z_new).detach()) - z_new.detach()||^2 updates A on current-task feature support.
- L_cycle_old = ||D_g(A_g(z_old).detach()) - z_old.detach()||^2 updates D on current-task feature support; the inner A output is detached, so this term does not update A.
- _adapt_routed retrains/warm-starts A using current-task image pairs, then applies A to stored old-class means or Gaussian samples to update old means/covs.

Therefore, the actual old-memory deployment object is the pushforward of the stored Gaussian through A, while the existing cycle terms do not directly train A on the stored old-Gaussian support. This is a source-derived support asymmetry, not yet proof that it causes forgetting.

R330 did include retrospective old-class probes: r330_probe_one.py loads probe_old.pt, computes A_g(old_model(x_old)) vs model(x_old), and reports transport_support_error_mean; it also reports old-probe Gaussian mean/covariance mismatch. Correction to any earlier shorthand: these are old-class probe diagnostics, not current-task-only diagnostics. However, R330 did not measure the distributional composition D_g(A_g(z)) across the full stored old Gaussian support, nor the old-class posterior accuracy of the transported Gaussian cubature under the post-transport readout.

R330 summaries show a mixed pattern, not a clean verdict: in P3 C017's A-support MSE is lower than C016 while Gaussian mean error is higher at late tasks; covariance error also changes in the opposite direction. Thus “A support mismatch” alone is not a sufficient explanation. The missing test is whether the composed map and the transported Gaussian readout remain consistent over the represented old distributions.

## 1. Scientific hypothesis to test (not yet a candidate)

**H_GPC — Gaussian pushforward cycle mismatch.** The current-task paired A/D losses and detached cycles can fit current-task support while failing to make the composed transport D_g o A_g approximately identity on the stored old-class Gaussian distributions. Such a mismatch can accumulate in the Gaussian memory/readout even when pointwise old-probe A support error looks acceptable.

For old class c at task boundary t, let the stored pre-transport distribution be:
~~~
z_c ~ N(mu_c, Sigma_c)
h_t(z) = D_g(A_g(z)) - z
~~~
The desired distributional consistency is:
~~~
(D_g o A_g)_# N(mu_c, Sigma_c) ≈ N(mu_c, Sigma_c)
~~~
This is not equivalent to pointwise cycle error on current-task paired images.

The hypothesis is supported only if:
1. the old-Gaussian cycle/readout errors are materially nonzero and accumulate with task depth;
2. the error tracks old-task terminal accuracy deterioration across matched B0/H6 arms and protocols;
3. it adds explanatory information beyond R330's existing A-support error and Gaussian mean/covariance mismatch;
4. the direction of the effect is consistent across P0 and P3, or a protocol-dependent interaction is quantitatively explained.

It is falsified or materially weakened if the Gaussian-cycle errors are small, do not accumulate, do not associate with old-task accuracy loss, or simply duplicate existing support-error diagnostics.

## 2. Exact offline probe definition

Use the already saved R330 task-boundary bundles only:
- 18 runs: P0/P3 × B0-H6WEIGHT/C016/C017 × seeds 0/1/2.
- 270 task bundles with complete=true manifests and per-file SHA256.
- Source paths and bundle mapping are in research/r330_evidence/MANIFEST.json.
- For each eligible task, use the bundle's stats_pre.pt, stats_post.pt, router.pt, backbone_distiller_state.pt, transport_adapter_state.pt, covs_inverted.pt, loss_flags.json, and existing fixed probes.
- Verify every file SHA256 against the matching bundle manifest before use.

Reconstruct the exact operators:
~~~
D_g(z) = z + (D_net(z) - z) @ P_D
A_g(z) = z + (A_transport(z) - z) @ P_A
~~~
For B0, use identity routers, matching the existing R330 convention. Use the task-local transport adapter for A, not the backbone-training adapter. Use the task's saved distiller for D. Preserve the actual normalization/readout flags.

### 2.1 Deterministic Gaussian cubature

For each old class c, use stats_pre["means"][c] and the matching pre-transport covariance. Prefer the actual covariance used by the official adaptation sampler; record whether it is covs or covs_raw and why. Use the stored regularized covariance if the raw covariance is not SPD. Symmetrize and use a documented eigenvalue floor; report all floors and condition numbers.

With d=S, form a symmetric 2d-point cubature:
~~~
Sigma_c = L_c L_c^T
z_c,j,+ = mu_c + sqrt(d) L_c e_j
z_c,j,- = mu_c - sqrt(d) L_c e_j
j = 1,...,d
~~~
The equal-weight points reproduce the Gaussian mean and covariance exactly. This is a deterministic feature-space diagnostic; it uses no stored old images and performs no training. Do not describe it as an actual replay run.

For each point evaluate:
~~~
h(z) = D_g(A_g(z)) - z
~~~
Report per class and task:
- centre cycle error ||h(mu_c)||;
- cubature RMS cycle error sqrt(E||h(z)||^2);
- covariance-whitened RMS sqrt(E[h(z)^T (Sigma_c + eps I)^-1 h(z)] / d);
- class-balanced mean and median, plus 90th percentile;
- separate radial and tangential residual components relative to mu_c only as descriptive diagnostics (do not use them as a loss).

### 2.2 Local differential consistency

At each class mean, compute:
~~~
J_h(mu_c) = J_Dg(A_g(mu_c)) J_Ag(mu_c) - I
~~~
Report:
- ||J_h||_F / sqrt(d);
- covariance-weighted defect ||J_h L_c||_F^2 / tr(Sigma_c);
- singular-value range and condition number of J_Dg J_Ag.

This is a diagnostic only. Do not compute gradients with respect to trainable parameters or call backward.

### 2.3 Post-transport readout test

Map each cubature point through A:
~~~
q_c,j,± = A_g(z_c,j,±)
~~~
Evaluate the exact post-transport official Mahalanobis readout using the saved post means, covs_inverted, and normalization flag. Report:
- old-class-only top-1 accuracy on cubature points;
- all-class top-1 accuracy including classes introduced up to task t;
- per-class correct-class margin (nearest competing class distance minus correct-class distance);
- class-balanced metrics, not pooled sample-weighted metrics.

Also compare the cubature-predicted transported mean/covariance under A with the saved stats_post old-class mean/covariance. This validates whether the deterministic cubature captures the actual Monte Carlo transport. If stats_post includes current classes, slice old classes using the task offsets and verify indexing.

### 2.4 Link to actual terminal accuracy

For every run/task, extract the canonical terminal accuracy for each old task from the original full task-level matrix. Compute matched paired per-task terminal margins against B0 with the same protocol and seed. Join only by verified experiment ID, protocol, seed and task index.

Do not infer missing task accuracies from summary metrics. If raw matrices are unavailable in the registered run directories, mark the join unavailable and report that limitation.

## 3. Required comparisons and analysis

Produce one row per protocol × arm × seed × boundary task and one class-level table.

Compare:
- B0-H6WEIGHT vs C016 vs C017;
- P0 vs P3;
- early/middle/late sequence regions, using actual task indices only for retrospective analysis (never as an algorithm input).

Test whether:
- Gaussian cycle error predicts subsequent old-task terminal accuracy decline;
- post-transport cubature classification margin predicts terminal accuracy;
- these quantities explain variance after controlling for R330 transport_support_error_mean, gaussian_mean_err_norm_mean, and gaussian_cov_err_fro_mean;
- the relation differs between P0 and P3.

Use paired seed-level effects, not only pooled correlations. Report n, mean, SD, confidence intervals or bootstrap intervals, and raw per-task trajectories. Avoid p-value fishing across many correlated diagnostics; predeclare primary outcomes as (i) whitened cycle RMS, (ii) old-class cubature accuracy, (iii) per-task terminal margin association.

## 4. Numerical and identity safeguards

- CPU analysis is preferred; GPU is not required.
- No training mode, optimizer construction, .backward(), parameter update, gradient clipping or model-state mutation.
- Freeze all loaded modules in eval mode and set requires_grad_(False).
- Jacobians may use autograd functional Jacobian with create_graph=False; no parameter gradients.
- Check every tensor for finite values.
- Verify D_g/A_g reconstruction against the existing R330 script on the fixed probe tensors before computing new metrics.
- Validate cubature mean/covariance reconstruction numerically.
- Verify the official readout result against bicyc.eval on a saved probe batch.
- Keep B0 and H6 paths distinct; do not silently assign a routed mask to B0.
- If any source state, covariance or class indexing is ambiguous, stop that cell and report NOT_VERIFIABLE; do not repair by guessing.
- Save raw per-class outputs, not only aggregates; hash every output file.

## 5. Required deliverables

Create a new append-only directory under research/r339_gaussian_cycle_audit/ containing:
1. exact script(s) and unit tests;
2. input manifest listing each source bundle and verified SHA256;
3. per-run/per-task JSON;
4. per-class CSV/JSON;
5. canonical-metric/task-accuracy join table;
6. aggregate plots/tables and statistical analysis;
7. a report separating measured facts, derived results, and hypotheses;
8. output SHA256 manifest.

Update the iteration log with the taskbook identity, execution commit, analysis-only status, all 18 cells, missing artifacts, and the final verdict. Do not modify algorithm source, candidate registries, baselines, or existing experiment records.

## 6. Decision tree after the audit

- **If H_GPC is supported:** Research Brain will derive a single H6-internal Gaussian pushforward consistency objective for the existing A/D transport path, including exact gradient routing, metric, normalization, numerical approximation and complexity budget. Only then will a separate candidate implementation/10ep taskbook be issued.
- **If only mean/covariance mismatch matters but cycle does not:** do not implement a cycle penalty; investigate the Gaussian approximation/transport estimator itself.
- **If A support is already good and readout cubature accuracy is good:** reject H_GPC and return to the D-anchor / CE-accessibility channel.
- **If the metrics are weakly associated or protocol-opposed:** report INCONCLUSIVE; do not fit a protocol-specific controller.

**Stop condition:** this taskbook authorizes only the offline probe. No candidate, training run, 10ep, 30ep or 200ep is authorized by this document.
