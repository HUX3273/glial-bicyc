# R330 — Instrumented H6 State-Trajectory Replay
**Research Brain taskbook / executor handoff**  
Date: 2026-12-17  
Parent evidence: R329 `90003ede6ecda0295465fea51d3961f556e42b1f`
Base branch: \`executor/h6-autoresearch\`  
Research branch: \`brain/r330-latent-state-instrumentation\`

## 1. Brain ruling

R329 is validly \`NOT_DECIDABLE_ARTIFACT_LIMITED\`. Its absence of checkpoints and Gaussian state dumps is a real evidence boundary. Do not impute gradient overlap, trainability, or transport mismatch from K90, P_D effective rank, old SNR, logit shift, or accuracy matrices.

**Current research bet:** C017's mid-chain pattern (slightly higher acquisition but lower retention than C016) may arise from either:
1. interference/geometry in the backbone's actual H6 D-distillation gradient path; and/or
2. failure of the old-to-new Gaussian transport map to generalize from current-task paired support to old-class support.

The next test is not a new candidate. It is a diagnostic replay with opt-in artifact capture, followed by separate zero-update offline probes. No H6 equation, loss, optimizer, hyperparameter, readout, or task protocol may change.

## 2. Source-grounded implementation facts

Audited on R329 HEAD:

- \`src/approach/bicyc.py::train_backbone\` creates local \`criterion\`, \`distiller\`, and \`adapter\`; after training it copies the latter two into \`self.distiller_module\` and \`self.adapter_module\`. The criterion is otherwise discarded.
- \`src/approach/bicyc.py::adapt_distributions\` creates a fresh local adapter, trains it on paired current-task old/new features, then applies it to stored old Gaussian samples. That transport adapter is not retained after the method returns.
- \`src/approach/bicyc_lebt.py::_adapt_routed\` similarly creates a fresh local adapter, wraps it as \`A_g\`, trains it, and uses it to transport old Gaussians. This local adapter must be captured before it goes out of scope.
- \`src/approach/lebt_controller.py::LEBTSpectralTransport.forward\` is exactly:
  \`y = x + (net(x) - x) @ P\`.
  \`wrap(net,"D")\` uses \`P_D\` for new→old; \`wrap(net,"A")\` uses \`P_A\` for old→new.
- \`P_D\` is built in the old-output coordinate basis \`U_old\`; \`P_A\` is built in the new-output coordinate basis \`U_new\`. Do not call them the same coordinate system.
- Existing \`GLIA_SAVE_MODEL_DIR\` saves only \`self.model.state_dict()\`; existing \`GLIA_DUMP_STATE_DIR\` saves means/covs/covs_raw/task_offset. Neither is sufficient for the proposed probes because the criterion, D network, task-trained A network, old model and router operators are missing.

## 3. Exact measurement design

### 3.1 Backbone gradient interaction

For a fixed deterministic current-task probe batch, at the post-backbone task checkpoint:

\[
z_n=f_{\theta_t}(x),\quad z_o=f_{\theta_{t-1}}(x).
\]

Compute separate feature gradients:

\[
g_{\rm CE}=\nabla_{z_n}L_{\rm CE},\qquad
g_D=\nabla_{z_n}L_{\rm new\to old}.
\]

For LEBT, use the actual routed map
\[
D_g(z)=z+(D(z)-z)P_D
\]
and the exact runtime D loss/coefficients. For B0, use the official unwrapped D map. Record:
- \(G_t=\mathbb E[g_{\rm CE}g_{\rm CE}^{\top}]\);
- per-example and batch-mean cosine \(\cos(g_{\rm CE},g_D)\);
- \(\lambda_{D,t}\|g_D\|/\|g_{\rm CE}\|\), using the actual effective coefficient;
- the full feature-gradient decomposition for every active loss term, including \(\alpha L_{\rm AC}\) and any pair term if enabled;
- \(J_{D_g}\) singular values/effective rank and the difference from the unwrapped D Jacobian.

Do not equate \(1-\chi\) with actual optimizer accessibility. It is only readout-nullspace gradient energy.

### 3.2 Old-readout / new-gradient overlap (coordinate-correct)

There are two distinct valid measurements; keep them separate.

**Pre-transport old readout pulled into current feature coordinates.** At task entry, save old means and exact old readout precision matrices. Construct the same normalized/unnormalized predictive-Fisher matrix \(F_{\rm old}\) used by C016/C017 in old coordinates. For each current feature \(z_n\), use the exact routed D map and its Jacobian:
\[
F_{\rm pull}(z_n)=J_{D_g}(z_n)^\top F_{\rm old}J_{D_g}(z_n).
\]
Average over the fixed current-task batch. This uses D_g because it maps current/new features to old coordinates. Do not compare old-space Fisher eigenvectors directly with new-space gradients.

**Post-transport current readout.** After A_g has transported the stored old Gaussians, construct the actual old-class predictive Fisher from the transported means and the exact current readout precisions. This matrix is already in current feature coordinates and can be compared directly with \(G_t\), without a Jacobian pullback.

For both, report continuous normalized overlap and a pre-registered projector rank sweep \(k\in\{2,4,8,16,32,64\}\):
\[
\chi_k=\frac{\operatorname{tr}(P_kGP_k)}{\operatorname{tr}(G)+\epsilon},
\qquad a_k=1-\chi_k.
\]
Label \(a_k\) **readout-nullspace gradient fraction**, not “accessible capacity”. No rank may be selected using final performance.

### 3.3 Old-to-new Gaussian transport

Capture the actual task-local transport adapter and router:
\[
A_g(z_o)=z_o+(A(z_o)-z_o)P_A
\]
for LEBT; B0 uses the unwrapped adapter.

On a fixed retrospective old-class test subset (never used for optimization, selection, or adaptive control), compare:
1. \(A_g(f_{\theta_{t-1}}(x_{\rm old}))\) with \(f_{\theta_t}(x_{\rm old})\);
2. stored post-transport old Gaussian means/covariances with empirical old-class feature means/covariances from \(f_{\theta_t}(x_{\rm old})\).

Report classwise mean error and covariance error separately, with normalized Frobenius and a covariance-aware distance (e.g. Gaussian 2-Wasserstein/Bures if numerically stable). Also report A_g Jacobian singular values/conditioning over old-class probe features. Do not collapse these into one opaque score.

### 3.4 Not in R330

Do not run cloned-checkpoint 1/10/100-step trainability probes \(q_t(k)\) in this batch. They require a separate optimizer/objective contract and are not needed to establish the two primary diagnostic channels above. Do not claim R330 has measured \(q_t(k)\).

## 4. Required opt-in artifact bundle

Add an opt-in \`GLIA_TALS_DUMP_DIR\` recorder. With the variable unset, training must remain bit-identical and no additional model/data computation may occur.

At every task boundary, save identity-keyed, CPU-portable artifacts sufficient to reconstruct:

- current backbone \`model.state_dict()\`;
- pre-task \`old_model.state_dict()\`;
- current-task \`criterion.state_dict()\` and criterion construction metadata;
- backbone-training \`distiller\` and \`adapter\` state dicts;
- task-local transport adapter state dict from \`adapt_distributions\` / \`_adapt_routed\`;
- pre-adaptation and post-adaptation \`means\`, \`covs\`, \`covs_raw\`, \`task_offset\`, and exact \`covs_inverted\` or all inputs needed to recompute it exactly;
- LEBT controller \`U_old,U_new,P_D,P_A,M_D,M_A\`, old Fisher eigenvalues/matrix where available, and task ID; B0 explicitly records router as absent;
- fixed current-task probe tensors/labels and fixed old-class retrospective test tensors/labels, or exact stable dataset indices plus deterministic transform identity;
- effective per-task loss coefficients and all active loss-term flags.

The transport adapter is local and is not \`self.adapter_module\`; saving only the latter is insufficient. The criterion is local and discarded by current code; it must be saved while still in scope.

**RNG / trajectory invariance:** artifact capture must not consume or alter Python, NumPy, CPU Torch, CUDA RNG state; must not change BatchNorm buffers, module train/eval state, optimizer state, data-loader order, or any model/controller tensor. Prefer serializing already available tensors and modules. If a fixed probe batch must be materialized, isolate and restore all RNG states and use deterministic transforms. Run all gradient/Jacobian/transport probes in a separate post-run process, never inline in training.

Use temporary-file + atomic rename, checksums, and a per-task completion manifest. Any missing component or failed save must be visible and must not silently produce a “complete” bundle.

## 5. Run plan and automatic continuation

### Stage 0 — implementation and non-training validation

Executor implements the recorder on a dedicated branch from R329 HEAD. Add tests proving:
- recorder disabled: exact no-op;
- recorder enabled: all required keys and tensor shapes present for a synthetic task;
- save/load round-trip preserves tensor hashes;
- no RNG/model/controller/optimizer state changes across a capture call;
- D_g/A_g reconstructed from saved modules/operators match live wrapper outputs to max abs error \(<10^{-7}\) on fixed inputs;
- Jacobian finite-difference/autograd agreement on a small deterministic batch;
- py_compile and relevant existing H6 tests pass.

No training until Stage 0 passes.

### Stage 1 — six-cell identity canary

Run only the existing matched **30ep** configuration, seed 0, for:
- P0: B0-H6WEIGHT, C016, C017;
- P3: B0-H6WEIGHT, C016, C017.

Reuse exact registered run configurations, base H6 identity, protocol definitions and metric evaluator from R328/R329. The only permitted differences are the recorder code and opt-in dump path. No hyperparameter, loss, seed, task order, data split, budget, optimizer or algorithm change.

At completion:
- all task-boundary bundles must be complete;
- canonical A_last/A_inc/F_last/P_w must recompute;
- compare each new task matrix with its original R328 counterpart. Identity canary passes if max cellwise accuracy difference \(\le 0.05\) percentage points and each official metric differs by \(\le 0.03\) pp. If not, stop expansion, identify trajectory drift, and do not pool the new states with R328 as exact reproductions.

### Stage 2 — automatic seed expansion

If all six Stage-1 cells pass identity and all artifact bundles are complete, automatically run seeds 1 and 2 for the same six protocol/arm cells (12 runs). Do not wait for another Brain approval. If a cell fails capture integrity, rerun only that failed cell after fixing the recorder; do not rerun successful cells.

Total maximum: 18 instrumented 30ep runs. No 10ep rerun, no 200ep, no new candidate, no hyperparameter search.

## 6. Offline analysis and decision rules

After the instrumented bundle is complete, run all probes offline with fixed hashes and no optimizer updates.

Compare C017 vs C016 vs matched B0, separately for P0/P3 and seeds. Align task boundaries by actual class/task offsets, not a shared hard-coded task number. Identify whether diagnostic changes precede the R328 mid-chain retention divergence.

Classify the evidence:

- **Gradient-interference channel supported:** C017 has a reproducible worsening of CE/D-gradient conflict or a marked D_g Jacobian contraction/rotation relative to C016/B0, preceding the retention loss; the effect appears across seeds and is not explained by task position alone.
- **Readout-overlap channel supported:** pre-transport pulled-back Fisher or post-transport Fisher overlap with \(G_t\) changes before retention loss, with consistent rank-sweep direction across seeds/protocols.
- **Transport channel supported:** A_g support error and/or post-transport Gaussian mean/covariance mismatch rises before retention loss, while gradient-interference indicators remain comparatively stable.
- **Both channels supported:** independent temporal evidence for both.
- **Neither supported:** reject these current mechanisms as the explanation; do not force the latent-state story.

Use paired seed effects, task-boundary onset, effect sizes and uncertainty. Do not fit high-capacity predictors to six trajectories. Correlations with task index alone are not causal evidence.

## 7. Deliverables

1. Recorder implementation commit and Stage-0 tests.
2. Per-run identity and per-task artifact manifests with SHA256.
3. Canonical metric reproduction table against R328.
4. Per-task tables/plots for \(G_t\), Fisher overlaps, D-gradient conflict, D_g/A_g Jacobian spectra, Gaussian mean/covariance transport errors.
5. A decision memo explicitly separating measured facts, derived quantities, and hypotheses.
6. A next-step proposal containing exactly one H6-internal mathematical intervention only if one diagnostic channel is supported. Do not implement that intervention in R330.

## 8. Stop boundaries

No 200ep, no extra seeds beyond 0/1/2, no candidate mechanism, no hyperparameter search, no changes to official B0, no protocol edits, and no test-data-driven adaptation. This taskbook authorizes diagnostic instrumentation and the bounded 30ep replay only. The final research target remains beating protocol-matched official BiCyc/B0 on A_last, A_inc and F_last in P0 and P3.
