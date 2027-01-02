# H6-PS Executor Taskbook

**Task name:** H6 Plasticity Sidecar v1 — implementation and staged validation  
**Design authority:** Research Brain  
**Design specification:** research/h6_autoresearch/H6_PS_DESIGN.md  
**Implementation branch:** create a fresh Brain/Executor implementation branch from the exact authorized H6_eff source commit; do not implement on this documentation branch.  
**Execution state:** implementation may begin after source preflight; GPU experiments require the explicit release conditions in Stage 0.  
**Candidate ID:** must be allocated by the live Controller. Executor must not invent a numeric C-number.

---

## 0. Non-negotiable operating rules

1. Preserve the frozen H6 stable path. Do not change H6 backbone training, LEBT loss/routers, APG gradient routing, Gaussian transport, old-class statistics or existing readout arithmetic.
2. Sidecars train only on the current task's train split. No replay, exemplars, previous-task image access, generated images, future data, test labels or test-as-validation.
3. A sidecar consumes raw images and has no dependency on the mutable H6 64-D feature for its own embedding.
4. Freeze every sidecar after its task. Later tasks may recalibrate its H6-Gaussian non-owned-class gate, but may not update its weights, buffers, prototypes or within-sidecar margin calibration.
5. Inference receives no task ID and evaluates all stored sidecars. The only use of task index is training-time class ownership and task-end allocation.
6. The only score injection point is the deployed LEBT raw-gate logits in bicyc_lebt.py::_evaluate_raw_gate, after optional hybrid score construction and before both argmax operations.
7. Default-off must be bit-identical to the matched H6_eff reference. If the flag is off, do not allocate sidecar modules, do not write sidecar files and do not alter logits.
8. Do not change FROZEN_H6_EFF, its hash, the 26 identity pins, lambda_bi=2.95, LEBT/APG frozen settings, third_party/BiCyc or official B0.
9. run_h6_reset.py rejects dirty trees. Commit implementation before any run. Source-manifest changes caused by tracked new source are expected and must be recorded; never rewrite the baseline manifest or pins.
10. Do not launch GPU experiments while Controller work (including C143/C144) owns or may claim the GPUs. Wait for a free/authorized slot and explicit Brain/user release. CPU-only engineering work is allowed.

## 1. Preflight — verify the actual source before editing

**No code changes until this section is complete.**

1. Record exact HEAD SHA, branch, git status, and source manifest for the authorized H6_eff implementation base.
2. Read the live Controller snapshot and heartbeat. Confirm candidate, lane, worker state, GPU ownership and current policy version. Do not rely on a stale CURRENT_CANDIDATE.md.
3. Read the local _h6ps_audit/H6_PS_ARCHITECTURE_READINESS_AUDIT.md and verify every path/line reference against the selected commit.
4. Confirm the deployed eval call chain:
   - bicyc_lebt_apg.Appr.eval dispatches to the LEBT path when active;
   - bicyc_lebt.Appr.eval dispatches to _evaluate_raw_gate;
   - _evaluate_raw_gate creates raw Mahalanobis distances, Ca gate and logits;
   - optional hybrid-readout adjustment is completed before argmax;
   - both task-agnostic and task-aware predictions are derived from the final logits.
5. Confirm the task lifecycle and MRO:
   - Inc_Learning_Appr.train calls pre_train_process -> train_loop -> post_train_process;
   - bicyc_lebt_apg.Appr.post_train_process calls super exactly once and retains all existing telemetry;
   - no other mixin overrides train/post_train_process in a way that would bypass the new hook.
6. Confirm current-task validation access. The base post_train_process signature receives only t and trn_loader. Implement a narrow Appr.train wrapper that stores the current val_loader for the duration of super().train, then clears it in finally. Verify this preserves the existing MRO and exception semantics. Do not use test_loader.
7. Confirm current H6 statistics available after task training: means, covs, covs_inverted, class_ca_states, task_offset, classes_in_tasks and device.
8. Confirm H6 Gaussian covariance layout, regularization and Cholesky fallback. Synthetic samples must use the same effective covariance convention as the deployed raw gate.
9. Confirm GLIA_FSCCL61_RUN_DIR is set by run_h6_reset.py before Appr construction and points to a unique immutable run directory.
10. Confirm run_h6_reset.py already accepts --h6-variant and inserts GLIA_H6_VARIANT into the run config hash. Do not add a redundant CLI switch.

**Preflight deliverable:** append a compact verification table to the implementation report with source commit, exact function paths, MRO, raw-gate order, validation-loader route, Gaussian tensor shapes, run-dir and identity-pin checks. If any item is false, stop and ask Brain before implementation.

## 2. Implementation scope and exact files

### 2.1 New module

Create:

- src/approach/h6_plasticity_sidecar.py

Implement the following cohesive units (names may vary only with Brain approval):

1. TinySidecarCNN
   - CIFAR-resolution depthwise-separable CNN.
   - Input: raw image tensor only.
   - Output: 128-D embedding.
   - L2-normalized embedding for all score computations.
   - No reference to H6 model, H6 feature tensor, class Gaussians or task index.

2. TaskSidecar
   - Owns one TinySidecarCNN and one task-local class map.
   - Trains with CE + 0.10 * SupCon.
   - Builds normalized class prototypes from current-task train embeddings.
   - Computes class-vs-rest cosine margins.
   - Computes per-class q95-negative and q50-positive calibration from current-task validation data.
   - Invalid calibration (q50 <= q95 + epsilon) disables that class residual.
   - After finalization, all parameters and buffers are frozen; forward is inference-only.

3. SidecarBank
   - Stores sidecars keyed by their global class-index set, not a caller-supplied task ID.
   - Inference method accepts raw images and H6 raw-gate tensors/statistics, but no task index.
   - Runs every sidecar for every query; no task router or early exit based on task ID.
   - Produces a residual tensor of shape [batch, num_seen_classes], zero outside each sidecar's class set.
   - Recalibrates the H6-Gaussian gate for every stored sidecar after each task boundary.
   - Saves/loads a versioned manifest and per-task checkpoints.

Keep the module independent of runner code. It must be importable on CPU for unit tests.

### 2.2 H6 configuration

Modify:

- src/approach/h6_invariant_ops.py
- src/approach/glia61/config.py

Actions:

1. Append use_plasticity_sidecar: bool = False to the **end** of H6InvariantConfig. Do not insert it among existing fields; preserve positional dataclass layout.
2. Register H6_PS in candidate_h6_config. It must return a config with use_plasticity_sidecar=True and every other H6-native operator flag left at its frozen/default-off value. Do not inherit C142, C143 or any other candidate operator.
3. Confirm H6InvariantHooks treats this flag as a sidecar dispatch only; it must not accidentally activate telemetry or any unrelated operator.
4. Do not add or alter entries in FROZEN_H6_EFF. The base config hash must remain exactly unchanged.
5. The candidate run hash must differ because GLIA_H6_VARIANT=H6_PS is included in run_cfg. Record both hashes.

### 2.3 Lifecycle integration

Modify:

- src/approach/bicyc_lebt_apg.py

Actions:

1. In Appr.__init__, initialize no SidecarBank unless cfg.use_plasticity_sidecar is true. If true, require GLIA_FSCCL61_RUN_DIR and initialize/load the bank.
2. Add a narrow train wrapper to expose val_loader during the existing Inc_Learning_Appr.train lifecycle:
   - set self._h6ps_current_val_loader = val_loader;
   - call super().train(t, trn_loader, val_loader, all_val_loader=all_val_loader);
   - clear the temporary reference in finally.
   - Preserve any existing train override and call its super exactly once.
3. In the existing post_train_process, call super().post_train_process(t, trn_loader) exactly once, preserving all C074/PGQ/telemetry work. Then, if H6-PS is enabled:
   - assert current val_loader exists;
   - train only the new task-t sidecar using trn_loader;
   - calibrate class margins and store its class map using task_offset[t] and classes_in_tasks[t];
   - freeze the sidecar;
   - recalibrate all sidecar Gaussian gates and current H6 score scales from the post-task H6 Gaussian state;
   - atomically save sidecar and manifest.
4. Do not pass H6 model parameters into the sidecar optimizer. No shared optimizer or backward graph.
5. If a sidecar fails numerical checks, disable that sidecar with an explicit reason in manifest; do not silently fall back to raw uncalibrated logits.

### 2.4 Formal readout integration

Modify:

- src/approach/bicyc_lebt.py

At _evaluate_raw_gate:

1. Preserve the existing H6 computation exactly:
   - images -> self.model(images);
   - diff -> covariance inverse quadratic distances;
   - Ca gate;
   - logits = -(dist * gate);
   - optional hybrid adjustment.
2. After the hybrid adjustment and immediately before tag_preds/taw_preds, call SidecarBank to obtain the residual and add it to logits.
3. Use the same final logits for both task-agnostic and task-aware predictions.
4. The call must not receive t. It may receive raw images, current H6 features/distances/gate, current class statistics and the static sidecar class maps.
5. Do not change the official normalized eval implementation. Do not change task-aware offsets, metric updates or returned tuple shape.
6. If the H6-PS flag is false, preserve the old operations and tensor values exactly; the safest implementation is a branch that does not execute any additional floating-point operation on logits.

### 2.5 Persistence

SidecarBank stores under:

- $GLIA_FSCCL61_RUN_DIR/h6_ps/manifest.json
- $GLIA_FSCCL61_RUN_DIR/h6_ps/task_0000.pt, task_0001.pt, ...
- $GLIA_FSCCL61_RUN_DIR/h6_ps/gate_state.pt (or a documented JSON/tensor split)

Requirements:

- Atomic temp-file + os.replace writes.
- SHA-256 per checkpoint and a manifest schema version.
- Save architecture metadata, class IDs, training seed/epochs, parameter count, class prototypes, margin calibration, current Gaussian gate thresholds, H6 score scale, validity flags and failure reasons.
- Save only model tensors and numeric metadata. Do not serialize DataLoader, Dataset, optimizer, closures or arbitrary Python objects.
- Load with weights_only-compatible tensor/dict payload where supported; validate shape, schema and class mapping.
- Never overwrite a different run directory or silently accept a mismatched H6 source/config hash.
- Sidecar persistence must be independent of logger.save_model(net.state_dict()).
- On resume/load, verify checksums and ensure all previously completed sidecars are frozen/eval.

## 3. Mathematical implementation details

### 3.1 Current-task sidecar loss

For a batch of normalized embeddings h_i and current-task labels y_i:

- CE uses a normalized cosine classifier with a fixed common logit scale.
- SupCon uses same-label positive pairs within the batch and excludes self-pairs.
- Average only over anchors with at least one positive pair.
- All labels are mapped to local indices only inside the task-training method; saved prototypes are mapped back to global class IDs.
- No H6 feature or old-class pseudo-label enters this objective.

Use the design defaults: embedding=128, SupCon tau=0.10, beta=0.10, 0.20–0.40M params per sidecar, and exactly nepochs training epochs. One shared configuration for P0/P3.

### 3.2 Class-margin calibration

For each owned class c, calculate validation margins against the strongest other class in the same sidecar. Save q95-negative and q50-positive. If either subset is empty, values are non-finite, or q50-positive <= q95-negative + epsilon, disable only that class residual. The residual r_tc must be clipped to [0,1].

Do not use test_loader or test labels for calibration.

### 3.3 Gaussian non-owned gate

For each sidecar class set C_t, N_t is every currently seen global class not in C_t. Compute u_t(z)=min_{j in N_t} a_j*d_j(z), using the exact H6 raw-gate covariance and Ca convention.

At each task boundary, generate deterministic feature-space Gaussian samples from current H6 means/covs:
- null: sample each class in N_t and compute u_t;
- owned: sample each class in C_t and compute u_t;
- initial draws: 128 per class, deterministic seed from run seed/task/class;
- q99(null)=alpha_t; q50(owned)=gamma_t;
- if gamma_t <= alpha_t + epsilon, gate invalid and residual disabled;
- otherwise g_t=clip((u_t-alpha_t)/(gamma_t-alpha_t+epsilon),0,1).

Recompute this table for all sidecars after every H6 Gaussian update so newly arrived classes become non-owned negatives for all older sidecars. This recalibration changes gate metadata only, never old sidecar weights/prototypes/margin calibration.

Numerical requirements:
- fp32 for covariance sampling, Cholesky and distance calculations;
- use the same covariance symmetrization/jitter policy as H6;
- fixed random generator, no global RNG mutation;
- if any class covariance is non-finite/non-SPD after the documented fallback, mark affected gates invalid and fail closed;
- log synthetic null false-open and owned-open fractions.

### 3.4 H6 score scale and fusion

For each sidecar, compute its current H6 logit scale A_t from deterministic feature-space Gaussian draws of its owned classes, using the current H6 means/covs and the current all-seen raw-gate scores. A_t is the median per-sample (q90-q10) spread over seen-class H6 logits. Recompute A_t for every sidecar at each task boundary so it remains in current H6 logit units without replay.

Then for c in C_t:
  delta_tc(x) = 0.5 * A_t * g_t(z_H(x)) * r_tc(x)

and delta=0 outside C_t. Add the sum of residuals to the existing H6 raw-gate logits before both argmax operations. Use the single global coefficient 0.5 for P0/P3; no per-task or per-protocol values.

This is a bounded, positive residual. Do not add a task-level bias or alter old-class logits directly.

## 4. Required tests

Create tests under the repository's existing test layout (inspect first; if none exists, create tests/test_h6_plasticity_sidecar.py and tests/test_h6_ps_integration.py). All tests below are mandatory.

### T1 — default-off exact parity

- Instantiate the H6 approach with legacy/default config and with the H6-PS code present but disabled.
- On fixed images and fixed H6 state, compare raw-gate logits and both predictions.
- Require exact tensor equality, not tolerance, and no SidecarBank allocation/files.
- Verify FROZEN_H6_EFF and base config hash are unchanged.

### T2 — config isolation

- H6InvariantConfig default has use_plasticity_sidecar=False.
- H6_PS variant enables only this field.
- Every other H6 operator switch remains false/off.
- Existing H6 variants retain their previous values and hashes.

### T3 — sidecar feature independence

- Freeze a sidecar and record embeddings for fixed raw images.
- Mutate or replace H6 backbone parameters and H6 Gaussian state.
- Sidecar embeddings/prototypes/margins must remain bit-identical.
- This proves no mutable H6 feature dependency.

### T4 — task-boundary freeze

- After task t sidecar finalization, record state_dict tensor hashes and BN buffers.
- Simulate task t+1 H6 training and train a new sidecar.
- Old sidecar parameters, buffers, prototypes and margin calibration must remain unchanged.
- Only its H6-derived gate/score-scale metadata may be recalibrated.

### T5 — no task-ID inference

- SidecarBank inference API must not accept t/task_id/current_task.
- Verify every stored sidecar is called on every input batch.
- Verify each sidecar writes only to its global class columns.
- Verify class ordering and task_offset mapping for both 10-class and 5-class protocols.

### T6 — Gaussian gate correctness

- Use synthetic well-separated Gaussian class distributions.
- Verify null q99 and owned q50 are finite and correctly ordered.
- Verify non-owned synthetic null gate-open fraction is at most the expected empirical tail (allow finite-sample tolerance, report exact).
- Verify owned median gate is approximately one.
- Verify overlap/invalid ordering fails closed.
- Verify future/non-owned classes added at a later boundary suppress earlier sidecars without changing their weights.

### T7 — margin calibration correctness

- Test q95-negative/q50-positive calculation on deterministic toy margins.
- Test invalid calibration, empty subsets, NaNs and zero denominators.
- Verify residual always lies in [0,1] and is zero for invalid classes.

### T8 — persistence round-trip

- Save, reload and compare all sidecar outputs, prototypes, calibration and gate state exactly (or documented floating-point tolerance for device transfer).
- Verify manifest/checkpoint SHA-256.
- Verify corrupted/mismatched schema/checkpoint fails loudly.
- Verify a missing GLIA_FSCCL61_RUN_DIR fails fast when enabled.

### T9 — formal readout path

- Exercise _evaluate_raw_gate with H6-PS on and off.
- Prove residual is applied after hybrid readout logic and before both argmaxes.
- Prove acc_tag uses the fused logits.
- Prove old-class logits are unchanged by the residual tensor itself.
- Verify output tuple and torchmetrics update behaviour remain unchanged.

### T10 — no replay / no leakage

- Instrument data access and assert only current task trn_loader and current task val_loader are accessed during sidecar training/calibration.
- Assert tst_loader is never passed to SidecarBank.
- Assert no old task Dataset, image tensor, exemplar buffer or generated image is persisted.
- Assert validation split is training-derived and use-test-as-val is false for official runs.

### T11 — resource budget

- Count all sidecar parameters and checkpoint bytes for P0/T10 and P3/T20.
- Profile aggregate sidecar FLOPs per image, latency and peak extra GPU memory at 20 sidecars.
- Hard limits: <=0.40M params/sidecar, <=8M total P3 parameters, <=0.6 GFLOPs/image aggregate P3.
- If any limit fails, stop before GPU experiment and return an engineering report.

### T12 — determinism

- Fixed seed, same input and same checkpoint produce identical outputs.
- Gaussian sampling uses local generators and does not perturb the training/global RNG sequence.
- Repeated gate calibration yields identical thresholds and manifest payload.

## 5. Stage plan and promotion gates

The Controller's live policy is authoritative. Before each stage, read the current policy file/config and record its commit/hash. Do not hardcode an outdated gate. The currently active Channel A policy has used 80% final-row coverage; if the live policy changes, stop and ask Brain rather than silently substituting the 70% protocol-document threshold.

For all stages:
- Official B0 is the only acceptance baseline.
- Pair candidate and B0 by exact protocol, epoch budget and seed.
- Do not use B0-H6WEIGHT as official B0 unless exact baseline identity is independently proven.
- Compute A_last, A_inc and F_last from the full task matrix with the official metrics implementation.
- Define raw deltas explicitly: dA_last = candidate - B0; dA_inc = candidate - B0; dF_last = candidate - B0, where lower F_last is better.
- Final-row coverage = count(candidate final task accuracy >= paired B0 final task accuracy) / number of tasks.
- Report immediate acquisition I_j, terminal D_j, relative retention R_j and tail I/D/coverage for every task. Tail is mandatory diagnostic; do not describe a Forget-only gain as acquisition success.

### Stage 0 — compliance and CPU certification

**No GPU.**

Required:
- T1–T12 CPU-capable tests pass; GPU-only profiling may be marked pending.
- flag-off exact parity passes.
- identity pins and FROZEN_H6_EFF hash unchanged.
- source tree clean and committed.
- source manifest generated and recorded.
- parameter/FLOP estimate within hard caps.
- no test-data access and no replay.
- full raw-gate integration proven.

**Stop:** any failed test, identity drift, dirty tree, missing run-dir, or uncertain readout dispatch. Return to Brain; do not run Stage 1.

### Stage 1 — 10ep screening

After explicit Brain/user release and a free GPU slot:
- P0, seed 0, 10 epochs;
- P3, seed 0, 10 epochs;
- paired official B0 for same protocol/budget/seed must already exist or be rerun only if identity is not exact and rerun is authorized.

**Promotion to Stage 2 requires, independently for P0 and P3:**
- dA_last > 0;
- dA_inc > 0;
- dF_last < 0;
- final-row task coverage >= 80% (P0 >= 8/10; P3 >= 16/20), or the exact higher threshold in the live policy.
- no metric-path, identity, determinism or compliance failure.

If any protocol fails, mark candidate failed. Do not tune this candidate in place.

### Stage 2 — 30ep confirmation

Only if Stage 1 passes:
- P0, seed 0, 30 epochs;
- P3, seed 0, 30 epochs;
- exact paired B0 at 30ep.

Use the same strict metric and coverage gates as Stage 1. A strong aggregate mean cannot compensate for failed task coverage. If either protocol fails, stop; no 200ep.

### Stage 3 — 200ep confirmation

Only if Stage 2 passes and Brain explicitly releases Stage 3:
- P0 seeds 0 and 1, 200 epochs;
- P3 seeds 0 and 1, 200 epochs;
- exact paired official B0 for each protocol/seed/budget.

For **each protocol × seed cell**, require:
- dA_last > 0;
- dA_inc > 0;
- dF_last < 0;
- final-row task coverage >= 80% (P0 >= 8/10; P3 >= 16/20), or the stricter live policy.
- no compliance or identity failure.

Final acceptance is not based on averaging away a failed cell. Brain reviews tail I/D and the complete per-task matrix before final promotion.

### Failure policy

- A failed gate is terminal for that candidate. Do not edit its source/config and rerun under the same candidate identity.
- A changed architecture, loss, gate, calibration formula, lambda_PS or parameter budget is a new candidate with a fresh Controller-allocated ID and source hash.
- Do not advance to a longer budget after a failed shorter-budget gate.
- No 5-seed expansion; use the live seed policy (currently 10/30ep seed 0, 200ep seeds 0/1) unless Brain updates it.

## 6. Mandatory reporting package

For each stage, write an immutable candidate report containing:

1. candidate ID, branch, commit, source-manifest hash, run-config hash, frozen-base hash and identity-pin results;
2. P0/P3 protocol, seed, budget, GPU, data/split identity, B0 pairing references;
3. per-task acc_tag matrix and canonical A_last/A_inc/F_last;
4. per-task I_j/D_j/R_j, final-row coverage, tail I/D/coverage;
5. sidecar class calibration, Gaussian gate thresholds, gate-open rates and invalid class counts;
6. residual distributions, H6-to-H6PS decision flips, old-class displacement;
7. parameter/FLOP/latency/memory/checkpoint-size profile;
8. full stdout/stderr logs, result JSON, manifests and checkpoint hashes;
9. explicit gate decision and reason for every failed condition.

Keep raw matrices and logs immutable. Do not report only aggregate means.

## 7. Executor stop conditions

Stop immediately and notify Brain if any of these occur:

- the audit's readout/lifecycle assumptions do not match the selected source commit;
- sidecar needs H6 mutable features to work;
- any previous sidecar parameter or buffer changes after freeze;
- Gaussian gate cannot be computed consistently with the deployed raw gate;
- validation data cannot be obtained without test access;
- task-ID enters inference routing;
- default-off changes H6 logits or metrics;
- run-dir persistence or source identity is not verifiable;
- P3 resource caps are exceeded;
- Controller/GPU ownership is ambiguous;
- any candidate gate fails.

Do not resolve these by weakening tests, suppressing errors, changing baseline identity or silently modifying the design.

## 8. Handoff back to Brain

Before any GPU run, deliver:
- implementation commit and clean-tree status;
- Stage 0 test report;
- exact H6-PS config and frozen-base hash;
- source-manifest hash;
- measured P3 parameter/FLOP/latency/memory budget;
- proof of flag-off bit identity;
- proof that inference uses no task ID and all sidecars are evaluated;
- proof that old sidecars remain frozen and only Gaussian gate metadata is recalibrated.

Wait for Brain's explicit Stage 1 release. Executor must not self-authorize GPU experiments or change the promotion gates.
