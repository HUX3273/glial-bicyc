# C122 JB-PVT — Executor Taskbook

**Candidate:** C122 — Joint-Batch Pooled-View Training (JB-PVT)  
**Exact implementation parent:** \`08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b\` (C101 PVQ)  
**Research branch:** \`brain/C122-JVPT\`  
**Implementation branch to create:** \`ar/C122-10ep\` from the exact parent above  
**Design:** \`research/analysis/C122_PVQ_JB_PVT_BRAIN_DESIGN.md\`  
**Candidate config ID:** \`H6-AR-JB-PVT\`  
**Status:** design/taskbook only; implementation and all GPU experiments pending.

## 0. Non-negotiable research target

The user's question is:

> Can we preserve the long-horizon relative-retention advantage brought by C101 PVQ while repairing the late-task immediate-acquisition deficit?

C101 PVQ is the fixed base, not a comparator to be re-proved. Do not start from C074, C119, C120, generic H6-AR, C113, C114, or the previous incorrect C121-AAGF branch. Create \`ar/C122-10ep\` directly from commit \`08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b\`.

Do not change the current promotion rules, official matched B0 identity, seed policy, Controller, or experiment budget ladder.

## 1. Why C122 exists — verified repository evidence

Read these files before implementation:

1. C101 PVQ 200ep report:
   \`evidence/C101-PVQ-200ep/research/h6_autoresearch/C101_PVQ_200EP_BRAIN_REPORT.md\`
2. C101 taskwise matrix report and decomposition:
   \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/200ep_full/matrices/taskwise_report.md\`
   \`evidence/C101-PVQ-200ep/research/h6_autoresearch/candidates/C101/200ep_full/matrices/taskwise_decomposition.json\`
3. C111 Brain design and helper:
   \`brain/C111-PVQ-FNIR/research/analysis/H6_PVQ_FNIR_BRAIN_DESIGN.md\`
   \`brain/C111-PVQ-FNIR/src/approach/h6_functional_innovation.py\`
4. C113 200ep report and matrices:
   \`evidence/C113-FNIR-30ep/research/h6_autoresearch/C113_FNIR_200EP_BRAIN_REPORT.md\`
   \`evidence/C113-FNIR-30ep/research/h6_autoresearch/candidates/C113/200ep_full/matrices/taskwise_report.md\`
   \`evidence/C113-FNIR-30ep/research/h6_autoresearch/candidates/C113/200ep_full/matrices/result.json\`
5. C114 PVT spec, code and CPU tests:
   \`ar/C114-10ep/research/h6_autoresearch/variants/C114/research_spec.md\`
   \`ar/C114-10ep/src/approach/h6_c114_pvt.py\`
   \`ar/C114-10ep/tests/test_h6_c114_pvt.py\`
6. Prior near-neighbours:
   \`autoresearch-evidence/research/h6_autoresearch/candidates/C104/10ep/report.md\`
   \`autoresearch-evidence/research/h6_autoresearch/candidates/C105/10ep/report.md\`
   \`autoresearch-evidence/research/h6_autoresearch/candidates/C106/10ep/report.md\`
   \`autoresearch-evidence/research/h6_autoresearch/candidates/C109/10ep/report.md\`
   \`autoresearch-evidence/research/h6_autoresearch/candidates/C110/10ep/report.md\`

Key facts to preserve in the implementation notes:
- C101 10ep passed (P0 8/10, P3 16/20; all six deltas positive).
- C101 30ep failed (P0 Forget delta -0.92 and coverage 6/10; P3 Forget delta -0.01).
- C101 200ep had positive two-seed mean canonical deltas but failed per-seed coverage: P0 6/10 and P3 9/20,10/20.
- C101 taskwise mean I/R were P0 -1.00/+1.22pp and P3 -7.34/+7.55pp. Later P3 tasks have severe negative I, and t19 cannot be rescued by R because its terminal D equals I.
- C113 re-delivered FNIR and did not repair this: 200ep P0 mean I/R -0.97/+1.07pp; P3 -7.45/+7.74pp; coverage P0 6/10 both seeds, P3 10/20 both seeds.
- C111/C113 FNIR old-margin Fisher numerical rank was 64/64; correction norm was only around 3.1–3.4% of raw CE norm in the archived 200ep cells. Do not copy or stack FNIR.
- C114 PVT is the closest previous work, but its archived status is CPU Stage 0 only; no formal 10/30/200ep result matrices exist.
- C114 uses two separate train-mode backbone calls (first original view, then flipped view). Its own spec acknowledges two BatchNorm running-stat updates per optimizer step. Separate calls also normalize each view with separate batch statistics before pooling.
- C104 UAC (AC on the unrouted feature) had P3 coverage 15/20; C105 BRAS had 14/20; C106 2VBR (paired pooling only at boundary refit) had 14/20; C109 SCC had 14/20; C110 RGF collapsed badly. These do not justify combining unrelated changes.

Historical C101/C113 metrics above were recorded against their historical B0-H6WEIGHT reference. They are mechanism diagnostics, not authority to change the currently configured official protocol-matched B0. Use the current Controller's official matched B0 reference for every gate.

## 2. C122 mathematical definition

Let T be horizontal flip, T(Tx)=x. For a training minibatch X of size B:

\`X_pair = cat(X, T(X), dim=0)\` (shape 2B×C×H×W).

Call the train-mode backbone once:
\`Z_pair = model(X_pair)\`.

Split:
\`Z_pos = Z_pair[:B]\`, \`Z_neg = Z_pair[B:]\`.

Define:
\`Z_pool = 0.5 * (Z_pos + Z_neg)\`.

All training objectives consume Z_pool:
- CE classification;
- anti-collapse AC;
- APG plastic routing;
- LEBT \`L_new2old\`, reverse direction, cycle and pair terms through the existing routed/unrouted feature views.

The frozen old teacher is evaluated in eval mode on the same paired batch, without gradients:
\`Z_old_pair = old_model(cat(X, T(X), dim=0))\`;
split and pool:
\`Z_old_pool = 0.5 * (Z_old_pos + Z_old_neg)\`.

C101 PVQ evaluation, stored prototype construction, covariance handling, Gaussian transport, APG operator, LEBT maps, losses, weights and schedules remain unchanged.

### 2.1 Why one concatenated train-mode forward is mandatory

For a BatchNorm layer, if the two view minibatches have means \`mu_pos\`, \`mu_neg\` and population covariances \`Sigma_pos\`, \`Sigma_neg\`, the concatenated batch has:
\[
\mu_{pair}=\tfrac12(\mu_{pos}+\mu_{neg}),
\]
\[
\Sigma_{pair}=\tfrac12(\Sigma_{pos}+\Sigma_{neg})
+\tfrac14(\mu_{pos}-\mu_{neg})(\mu_{pos}-\mu_{neg})^T.
\]

This is the empirical mixture of both views. It includes the between-view chord covariance and applies one shared normalization transform to both views. BatchNorm running buffers update exactly once from the joint mixture.

Do NOT implement two calls \`model(images)\` then \`model(flip(images))\` in train mode. That repeats C114's known asymmetry. Do NOT use \`eval()\` for the current model to avoid the problem; training BatchNorm must remain in train mode.

For a downstream loss on \`Z_pool\`, the direct gradients at the two split output nodes are each exactly one half of the pooled gradient. The later BatchNorm backward correctly handles cross-sample coupling from the joint batch. Do not detach either view.

## 3. Exact source integration contract

### 3.1 New module

Add \`src/approach/h6_c122_jbpvt.py\` with:
- \`flag_enabled(cfg)\` controlled by the new config flag and kill switch \`GLIA_H6_JBPVT=0\`;
- a pure \`pool_pair_features(z_pair, batch_size)\` helper that splits and averages a 2B feature tensor;
- a detached \`paired_view_stats(z_pos,z_neg,z_pool)\` helper;
- old-teacher pooling helper that accepts a paired eval-mode forward result and returns the pooled teacher;
- a per-task telemetry accumulator that never retains tensors or autograd graphs.

The helper must validate dimensions, finiteness and B>0. It must not create trainable parameters or alter global RNG.

### 3.2 Backbone training integration

Modify \`src/approach/bicyc_apg.py\`:

- Add \`_jbpvt_enabled()\` and \`_jbpvt_pool_features(images, t, epoch, batch_idx, num_batches)\`.
- When the candidate flag is off, retain the exact parent statement \`features = self.model(images)\` and do not call any new helper.
- When enabled, call the backbone once on \`torch.cat([images, torch.flip(images,dims=(3,))], dim=0)\`; split and pool its outputs. Do not first compute a single-view forward.
- The pooled tensor must be assigned to \`features\` before the existing early-epoch detach, \`_route_features\`, CE, AC, APG state update and LEBT call.
- Preserve the existing \`_route_features\` plastic/KD semantics exactly. Both feature views must be derived from the same pooled tensor.
- Preserve all current \`probe_cls\`/\`probe_kd\` fields and APG diagnostics.
- Do not change the APG operator, refresh cadence, gate/window, LEBT activation or any loss coefficient.

### 3.3 Old-teacher integration

Modify both teacher paths:
- \`src/approach/bicyc.py::distill_bidirectional\` for the task-0/pre-LEBT parent route;
- \`src/approach/bicyc_lebt.py::_distill_routed\` for LEBT-active tasks.

When the current batch successfully used JB-PVT:
- form the concatenated paired image batch;
- call the frozen \`old_model\` once under \`torch.no_grad()\` and eval mode;
- split and average the teacher features;
- use this pooled teacher in the existing loss terms.

If the current feature batch fell back to the parent path, the old teacher must also fall back to the original single-view teacher. Never mix pooled student features with single-view teacher features or vice versa.

No old-model BatchNorm running buffer may change. The old teacher remains frozen/eval.

### 3.4 Config and runner

- Add default-false \`use_joint_batch_pooled_view_training\` to \`H6InvariantConfig\`.
- Add a separate candidate config ID \`H6-AR-JB-PVT\` that copies the exact C101 \`H6-AR\` config (including both C101 PVQ flags) and turns on only the JB-PVT flag.
- Do not turn the new flag on for generic \`H6-AR\` or any other variant.
- Register \`H6-AR-JB-PVT\` in \`candidate_h6_config_ids()\`, \`pgq_state.VARIANT_TO_MODE\` as \`qmc_gaussian_closure\`, and the runner allowlists for PGQ run-seed and diagnostics.
- The run's candidate key must identify \`H6-AR-JB-PVT\`; it must not silently report as generic H6-AR.
- Leave C101 \`h6_c101_pvq.py\` unchanged. PVQ readout must remain byte-identical to the parent.

## 4. BatchNorm state, failure handling and invariants

### Success path
- All current-model BatchNorm modules remain in train mode.
- Each successful paired forward increments each applicable \`num_batches_tracked\` exactly once.
- Each module updates running mean/variance from the joint 2B view mixture exactly once.
- Swapping the order of the two halves must not change the pooled features or resulting BatchNorm running-buffer update (for a deterministic test model).
- No separate single-view current-model forward is allowed on the success path.

### Failure path
If concatenation, forward, shape validation or finite validation fails:
- restore the pre-call current-model BatchNorm \`running_mean\`, \`running_var\`, and \`num_batches_tracked\` for every BN module;
- restore CPU and CUDA RNG states captured immediately before the attempted paired forward;
- then run the exact parent single-view \`model(images)\` once;
- mark the batch as fallback and use the single-view old teacher for that batch;
- record a numeric fail-closed reason. If the parent fallback is non-finite, raise and stop rather than training on invalid values.

Do not catch unrelated training exceptions and continue silently.

### Non-goals
No extra loss, no explicit flip-invariance penalty, no new trainable parameters, no task ID, no protocol label, no future information, no replay, no schedule, no hyperparameter search, no gradient surgery, no transport/refit changes, no C111 FNIR, no C104 UAC, no C105 BRAS, no C106 2VBR, no C109 SCC, no C112 TLGC.

## 5. Required telemetry — enough to learn even if C122 fails

Emit task-end aggregates and sampled batch records for:

### Pooled-view geometry
- \`jbpvt_active_batches\`, \`jbpvt_fallback_batches\`, \`jbpvt_samples\`
- \`jbpvt_view_chord_mean\`, \`jbpvt_view_cosine_mean\`
- \`jbpvt_pool_shift_mean\`, \`jbpvt_pool_norm_ratio_mean\`
- corresponding old-teacher \`jbpvt_old_view_chord_mean\`, \`jbpvt_old_pool_shift_mean\`, \`jbpvt_old_pool_delta_mean\`

### Joint BatchNorm proof
- \`jbpvt_bn_module_count\`
- \`jbpvt_bn_update_delta_min\`, \`jbpvt_bn_update_delta_max\` across BN modules for each successful batch (both must equal 1)
- \`jbpvt_bn_running_mean_delta_norm\`, \`jbpvt_bn_running_var_delta_norm\` (detached aggregate)
- \`jbpvt_bn_order_symmetry_test_pass\` from CPU test; not a runtime guess
- \`jbpvt_pair_batch_size\` (must be 2× the original batch)

### Feature gradient split
- \`jbpvt_grad_pos_norm\`, \`jbpvt_grad_neg_norm\`, \`jbpvt_grad_split_rel_error\` from hooks on split feature outputs; hooks are observational only and must not alter gradients.
- Do not add extra backward passes or \`autograd.grad\` calls to production training.

### Existing outcomes
Preserve complete canonical task matrices and derive per task:
- immediate acquisition \`I_t\`;
- terminal advantage \`D_t\`;
- relative-retention contribution \`R_t=D_t-I_t\);
- terminal coverage by task;
- all six canonical metric deltas and exact gate reasons.

Telemetry must not retain computation graphs, alter RNG, update BatchNorm, change optimizer state, or trigger extra training/evaluation forwards.

## 6. Required tests before any GPU cell

Create \`tests/test_h6_c122_jbpvt.py\`. At minimum:

1. **Pair split/pool:** exact arithmetic mean of the two halves; correct B×D shape.
2. **Gradient:** direct gradients at split outputs are exactly 0.5 of the pooled upstream gradient; no detach.
3. **Joint BN update:** a small deterministic model with BatchNorm receives a 2B paired batch; each BN \`num_batches_tracked\` increments exactly one, not two.
4. **Mixture moments:** the BN running mean/variance update matches the expected joint-batch statistics under the module's momentum convention.
5. **View-order symmetry:** swapping the two input halves produces the same pooled output and same BN running buffers, within numerical tolerance.
6. **Teacher:** old teacher is eval/no-grad, receives one concatenated paired forward, returns exact pooled outputs, and all old-model buffers remain unchanged.
7. **Student/teacher consistency:** if student fallback occurs, teacher also uses single-view; no mixed convention.
8. **Failure rollback:** injected paired-forward failure restores BN buffers and CPU/CUDA RNG before the exact single-view fallback.
9. **Flag-off parity:** with flag off, exact parent single-view forward count and outputs; no new helper called.
10. **Variant isolation:** generic H6-AR and all unrelated variants do not activate the new flag.
11. **Integration order:** pooling happens before APG routing, early detach, CE, AC and LEBT; PVQ readout source is unchanged.
12. **Telemetry:** finite, correctly aggregated, detached, and no graph references.
13. **No double BN update:** integration-level test checks exactly one current-model BN update per successful batch.
14. **Regression:** run C101 PVQ, C074 TTFC, APG, LEBT, PGQ/QMC-GC and runner/config tests.

Run AST/import checks and all focused/regression tests. If any invariant fails, do not launch GPU cells.

## 7. Experiment protocol — current gates unchanged

Create \`ar/C122-10ep\` from exact C101 SHA \`08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b\`.

- The latest live snapshot read during Brain design showed C120 \`RUNNING_10EP\` with P0_s0 and P3_s0 both RUNNING. Re-read \`autoresearch-live/research/h6_autoresearch/LIVE/CURRENT_STATE.json\` immediately before claiming/running. Do not start C122 GPU cells concurrently with C120 or mutate its worktree/Controller state.
- CPU implementation/tests may proceed while C120 is active.
- After C120 is terminal and the normal Controller lane is available, request the standard C122 10ep P0/P3 seed0 run.
- Use the currently registered official protocol-matched B0 references. Do not substitute historical B0-H6WEIGHT diagnostics if the live Controller now points to a different official reference. Do not rerun valid matched B0 cells.
- Keep C101 PVQ parent comparisons as paired mechanism diagnostics only where budget/protocol/seed/evaluator/data identity match exactly.
- 10ep seed0 P0/P3: current strict gate, no manual override.
- Only if 10ep passes, 30ep seed0 P0/P3 under the current strict gate.
- Only if 30ep passes, 200ep seeds 0 and 1 P0/P3 under the current final gate.
- Stop at the first failed gate. No Tail-channel exception, no additional seed, no extra protocol, no tuning in place.

## 8. Expected diagnostic interpretation

- **Chord/shift near zero:** view-estimator mismatch is not active enough to justify the hypothesis; stop.
- **Joint BN works, pooled geometry active, but I_t unchanged:** PVT is not sufficient; retain taskwise data and do not add a gradient controller by guesswork.
- **I_t improves while R_t and Forget stay favorable:** evidence that estimator-consistent training can repair acquisition without sacrificing PVQ retention; continue only through the unchanged gates.
- **I_t improves but R_t/Forget collapses:** this is a trade-off, not a success; stop at gate failure and retain the decomposition.
- **P0 improves but P3 does not:** likely not protocol-general; do not tune a P3-specific rule.
- **P3 improves but P0 fails:** likewise no-go under the unchanged cross-protocol gate.
- **BatchNorm symmetry/update invariants fail:** invalid implementation, not an algorithm result.

Executor final deliverables:
1. implementation commit on \`ar/C122-10ep\`;
2. CPU test/regression output and one-batch GPU memory smoke result (no training);
3. exact source/config/manifest hashes;
4. Controller-managed 10ep experiment request only after C120 is terminal;
5. complete matrices, per-task I/D/R, coverage and JB-PVT telemetry, regardless of gate outcome.

No GPU training has been authorized by this taskbook itself; follow the existing Controller workflow and current user authorization.
