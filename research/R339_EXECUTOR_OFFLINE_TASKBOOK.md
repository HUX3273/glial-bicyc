# R339 Executor Taskbook — Offline A-adapter / actual-readout falsification

**Task type:** offline state reconstruction + autograd-only analysis.
**No candidate implementation or training is authorized.**
**Research design:** `research/R339_A_ADAPTER_READOUT_COMPATIBILITY.md`.
**Source branch to inspect:** `executor/h6-autoresearch` at `e2cb8be628b6aff47cf8944d5472a8768446ae50`.
**Brain branch:** `brain/r338-h6-mathematical-reconstruction`.

## Objective

Use the existing R330 task-boundary bundles to determine whether the A-adapter's current-task-only fitting objective is mismatched with its actual use on all old-class Gaussian distributions, and whether a differentiable RCGM readout functional is numerically/physically meaningful on real saved states.

This is an offline falsification task. It is not permission to add RCGM to H6, launch a candidate, or run 10/30/200ep.

## 0. Restore and freeze the evidence

1. Check live server processes, GPU use, worktrees, and current Executor HEAD. Do not stop or modify any unrelated job. If the state is ambiguous, report and stop.
2. Locate the exact server root and bundles from `research/r330_evidence/MANIFEST.json`:
   `/data/hxz/fsccl74_h6_autoresearch/runs/R330_*/tals/taskXX/`.
3. Verify each selected task bundle against `research/r330_evidence/bundle_manifests/<run>/taskXX.manifest.json` before loading. The manifest lists the exact SHA256 for the 14 expected files. Never overwrite, rename, move or delete the original bundle.
4. The manifest says 270 task-boundary bundles (~30GB) are retained on server. Start with a representative stratified subset (P0 and P3; B0-H6WEIGHT, C016 and C017; early/mid/late eligible tasks; all three seeds), then expand to all eligible bundles only if resource use is safe.
5. Confirm the exact code identity for the saved states. R330 H6 arms were instrumented on `executor/r330-tals-instrumentation @ e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e`; compare A adapter, LEBT wrapper, Gaussian transport and readout code against current Executor HEAD. The B0 arms use official BiCyc `73c9717621cfdb9d47d2a07b74809b1c2156a046`. Record every semantic difference; do not presume identities match.
6. All analysis scripts/output must live in a new scratch directory outside historical run directories (e.g. `work_gate0/r339_offline/`). Keep the repository worktree clean. A small analysis script and markdown report may be committed to `executor/h6-autoresearch` after completion; do not commit binary checkpoints or raw bundles.

## 1. Reconstruct the saved A/transport state

For each selected bundle, inspect tensor keys, shapes, dtypes and hashes for:
- `transport_adapter_state.pt`
- `backbone_adapter_state.pt`
- `router.pt`
- `stats_pre.pt`
- `stats_post.pt`
- `covs_inverted.pt`
- `probe_old.pt`, `probe_current.pt`
- model/old-model states only if needed to identify the feature path.

Do not infer which adapter is A from its filename. Confirm by source call graph and a deterministic output comparison on saved probe features. Reconstruct the actual routed map:
`A_g(x) = x + (A_net(x)-x) @ P_A`,
using the saved adapter and router state. Confirm dimensions and basis identity; never reuse P_D in the A path.

Identify precisely:
- pre-transport old means/covariances;
- post-transport old means/covariances;
- current-task means/covariances;
- final covariance precision matrices;
- class offsets and class count;
- whether stats are raw, already shrunk, or normalized.

Recompute final readout precision from saved post-stats using the source-defined final sequence (`shrink_cov(cov,3)`, optional `norm_cov`, inverse). Compare with saved `covs_inverted.pt`; report max/median absolute and relative errors. If the fields cannot be unambiguously mapped, stop that bundle and report `NOT_VERIFIABLE`.

## 2. Test deterministic cubature as an A-pushforward estimator

For feature dimension S=64, construct the 2S spherical-radial cubature points for every old Gaussian:
`x[c, ±r] = mu[c] ± sqrt(S) * L[c][:,r]`, with `L L^T = Sigma` and weight `1/(2S)`.

Map these points through the reconstructed `A_g`. Compute weighted push-forward mean/covariance. Compare against the saved `stats_post` Monte-Carlo transport for the same old classes.

Report per protocol/arm/seed/task:
- relative mean-vector error;
- relative covariance Frobenius error;
- covariance trace and eigen-spectrum error;
- correlation-matrix error after exact final shrink/norm;
- precision-matrix error;
- pairwise readout-score and margin differences.

Separate affine-like and nonlinear adapter behavior. Do not mark the cubature valid merely because the first two moments are exact before A: A is nonlinear, so the transformed moments are only approximate. Quantify the approximation against the saved N=10000 Monte-Carlo transport result.

## 3. Reconstruct the exact normalized Mahalanobis readout

Use the current source path and saved `covs_inverted.pt` to reproduce:
- normalized query features;
- normalized class means;
- class-specific squared Mahalanobis distances;
- class predictions;
- classwise pairwise margins `d_k(z)-d_c(z)`.

Verify that the reconstructed scoring code matches the official `bicyc.py::eval` output on saved validation/probe features wherever available. Do not use the H6 raw-Ca-gate or another secondary readout as a substitute.

Compute old-old, old-new, and new-old margin distributions separately. Compare the same states using the historical R3 raw affine-invariant `J_cd` statistic. The key question is whether R3's preserved J ordering can coexist with poor margins under the actual classifier. Report, do not infer causality from correlation.

## 4. Evaluate the RCGM functional offline

Implement in the scratch analysis script only (no training-path edit) the provisional RCGM quantity defined in `R339_A_ADAPTER_READOUT_COMPATIBILITY.md`:

1. Build all-class moments from transported old distributions and current-task new distributions.
2. Build the exact final normalized Mahalanobis readout.
3. For each class c, use its cubature query points; for every competitor k≠c compute `q = d_k - d_c`.
4. Compute the weighted mean `q_bar` and variance `v`.
5. Compute `rho = q_bar / sqrt(v + eps)` and
   `L_RCGM = mean_{c != k} softplus(-rho)`.

Report:
- total RCGM and per-class/per-pair contributions;
- old-old, old-new, new-old partition;
- mean/variance/std of pairwise margins and share of negative mean margins;
- correlation with per-task terminal accuracy/forgetting and protocol (descriptive only);
- stability to cubature orientation/order and small covariance jitter changes.

Do not modify the objective post hoc to improve correlations. Any proposed normalization must be declared and justified before applying it.

## 5. Autograd-only A-gradient interaction probe

At selected frozen states, use the saved `probe_old.pt` and `probe_current.pt` to reconstruct the actual A alignment loss:
`L_align = MSE(A_g(z_old_probe), z_new_probe)`.

Then compute:
- `g_align = grad_A(L_align)`;
- `g_RCGM = grad_A(L_RCGM)`;
- their norms, cosine, dot product, per-layer norms, and fraction of tasks with negative cosine;
- the norm of the component of `g_RCGM` orthogonal to `g_align`;
- the first-order alignment change predicted by an RCGM-only step at the existing adapter learning rate;
- the maximum RCGM step fraction that would keep first-order `L_align` change non-positive.

Use `torch.autograd.grad` only. No `backward()` followed by optimizer steps, no parameter updates, no buffer updates, no BatchNorm-stat updates. Save SHA256/byte hashes of all model, old-model, adapter and router parameters/buffers before and after each probe; they must remain identical.

If the saved probes are too small or do not represent the adapter's actual training batch, explicitly label gradients as local probes rather than full-epoch gradients. Do not extrapolate them as exact adapter-training dynamics.

## 6. Required synthetic mathematical tests

Verify independently:
- the cubature rule reproduces mean/covariance exactly before a nonlinear map;
- affine A maps are represented exactly in push-forward mean/covariance (up to floating-point tolerance);
- global positive scalar feature rescaling leaves the exact normalized readout and RCGM unchanged;
- class permutation permutes pair terms without changing total RCGM;
- the R3 raw `J_cd` remains invariant under a common nonsingular affine transform while the actual normalized readout generally changes;
- low-norm means, near-singular covariance, non-finite precision and Cholesky failures are handled explicitly;
- all autograd gradients are finite.

Use fixed synthetic seeds and record formulas/inputs. No model training.

## 7. Required report and stop rule

Produce a concise but complete report including:
1. exact bundle IDs, source hashes and verification coverage;
2. schema and state identity for every loaded tensor;
3. cubature-vs-Monte-Carlo push-forward error tables;
4. readout reconstruction error;
5. actual-readout old-old/old-new/new-old margins versus R3 J;
6. RCGM values and their relation to taskwise terminal accuracy;
7. A-MSE versus RCGM gradient norms/cosines/projection fractions;
8. all synthetic invariance and numerical tests;
9. any evidence gaps, failed bundles, or source-code differences;
10. whether the RCGM family is supported, contradicted or still undecidable, with a specific falsifier.

**Hard stop:** after completing this offline report, stop. Do not implement RCGM in H6, do not edit the training path, do not launch 10ep/30ep/200ep, do not start a watchdog for training, and do not advance a Candidate. Return the report and commit only analysis code/report (if needed) to `executor/h6-autoresearch`. Research Brain will review the results and decide whether to freeze an implementation and staged experiment taskbook.

The R338 30ep→200ep dual gate remains mandatory for any later Candidate: both overall canonical three-metric gate and ≥80% paired-mean terminal task accuracy coverage on both P0 (8/10) and P3 (16/20).
