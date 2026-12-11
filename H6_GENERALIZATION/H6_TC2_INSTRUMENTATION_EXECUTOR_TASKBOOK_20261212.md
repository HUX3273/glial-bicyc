# Executor Taskbook — H6-TC2 Instrumentation-Only Diagnosis

**Task ID:** H6-TC2-INSTRUMENTATION-20261212  
**Status:** Brain-approved diagnostic design; implementation and tests are delegated. Training is NOT authorized until Brain reviews the implementation commit and issues the run GO.  
**Research question:** Does the frozen H6 update/transport chain exhibit class-conditional support-domain error, and does that error explain the task-wise readout damage across T10 class orders and T20?

## 0. Decision and scope

The Stage 2R archive inventory covered all 20 expected run directories and found no saved backbone weights, adapter parameters, tensor-valued means/covariances, or full APG/LEBT operators. Existing logs and scalar summaries cannot reconstruct these states. Do not attempt to infer tensors from scalar traces.

The next step is a narrowly scoped instrumentation-only H6 diagnosis. It must not change the H6 learning algorithm.

This taskbook has two gates:

- **Gate A — implement + test + dry-run only.** Executor implements the optional diagnostics, tests them, verifies source/config identity, and returns the exact diff and commit. Stop here.
- **Gate B — Brain review.** Brain reviews the implementation and either issues a separate GO for the three diagnostic runs or rejects the patch. Do not start training, smoke, or evaluation runs before that GO.

No new method, loss, teacher, controller, replay, optimizer, hyperparameter, or model parameter is authorized.

## 1. Exact repository and source identity

Repository: `HUX3273/glial-bicyc`  
Implementation branch: `h6-instrumentation-only-diagnostic`  
Base branch: `h6-internal-generalization-diagnostics`  
Base HEAD at branch creation: `0e2009ef079745eb5a1e1fc31690407611beb600`  
Required ancestor: `852f7e06c65a47b54de1ddcb82b9d960df0be66a`

Frozen H6 mathematical/profile identities:

- H6 T10 (P1/P2): source/profile commit `e7b2946509eefe699e0246096dbd840a49a40476`, profile hash `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`.
- H6 T20 (P3): profile hash `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4`.
- H6 remains `lebt_apg_transport_aware`; IUSM and all FSCCL controllers remain OFF.
- T10: LEBT start task 5, APG start task 6. T20: LEBT start task 10, APG start task 12.

The current base branch's core H6 implementation files are byte-identical to the frozen H6 source commit `e7b2946509eefe699e0246096dbd840a49a40476`:

- `src/approach/bicyc_lebt.py`: blob `8699b9f911dfb0a1dfa921ab2941e53e87e9b154`.
- `src/approach/bicyc_lebt_apg.py`: blob `5044ae7b0f7f27723278d8a54959d406e1c0b6b2`.
- `src/approach/bicyc_apg.py`: blob `462ba35cfbf15857d00cff81109b9c59ad95ccfd`.
- `src/approach/lebt_controller.py`: blob `528f6a5ab562bf9b3b2cf891cdd8d906155419a9`.

The T20 profile wrapper at the base branch is `src/approach/bicyc_h6_phase20.py`, blob `0c30b5f3a070d552c9428309314613e08ae50174`; it is a profile-only wrapper and must remain unchanged. The current runner `FSCCL76/run_protocol.py` is blob `fda4ffd0f98131adf7a942d1b22dd295c4d91e18` at the base branch.

Important code-path distinction confirmed from the current branch:

1. `self.adapter_module` is the jointly trained BiCyc old-to-new adapter A_joint, saved after `train_backbone`.
2. `adapt_distributions` creates a separate local adapter A_transport, warm-starts it from A_joint, trains it on current-task image pairs, then transports old Gaussian samples.
3. The LEBT controller's `P_A/P_D` are not the APG operator. LEBT `P_A` routes the A mapping used for Gaussian transport. APG's own `K` and current `P` route the plastic feature-gradient channel. Save these as distinct objects.
4. In the H6 transport-aware arm, do not add APG routing to the adapter transport path. The special adapter APG route is only used by the separate naive fusion arm, which is NOT H6.

## 2. Files allowed to change

Allowed:
- Add `src/approach/h6_diag.py` (or an equivalently isolated helper module).
- Add optional, environment-gated calls in `src/approach/bicyc_lebt.py` only.
- Add one environment-variable assignment in `FSCCL76/run_protocol.py` to set the per-run diagnostic output directory for H6 runs. Record that path in `run_identity.json` before the dry-run return; assign the environment variable only after that return.
- Add stdlib-only tests in `tests/test_h6_instrumentation.py`.
- Add/update diagnostic documentation only.

Forbidden:
- Do NOT edit `src/approach/bicyc.py` (official BiCyc source), `src/approach/bicyc_apg.py`, `src/approach/bicyc_lebt_apg.py`, `src/approach/lebt_controller.py`, `src/approach/apg_geometry.py`, `src/main_incremental.py`, dataset loaders/transforms, official metrics, or any baseline code.
- Do NOT change any H6 loss, forward mapping, optimizer, optimizer group, learning rate, scheduler, gradient clipping, sample count, Gaussian sampling call, random seed, data order, model parameter, or task schedule.
- Do NOT enable `GLIA_DUMP_STATE_DIR` or `GLIA_SAVE_MODEL_DIR` as a substitute for the specified complete diagnostics. Existing state dump is only a post-task means/covs dump and does not capture pre-transport state or A_transport.

If the exact implementation requires editing a forbidden file, STOP and report why. Do not improvise.

## 3. Required instrumentation

All instrumentation must be completely disabled when `GLIA_H6_DIAG_DIR` is unset. In the disabled case, no diagnostic directory/file is created and the H6 path must remain bit-identical.

### 3.1 Capture the exact A_transport module without duplicating the optimizer code

Use a narrowly scoped capture flag around the existing `adapt_distributions` call:

- Add an H6-only override/wrapper for `_build_mlp` in `bicyc_lebt.py` that delegates to `super()._build_mlp()` unchanged.
- Only while an internal `capture_next_transport_adapter` flag is set by the `adapt_distributions` wrapper, retain the exact module returned by that one `_build_mlp` call.
- The flag must be set immediately before the existing active or inactive adaptation branch and cleared in `finally`.
- Assert exactly one transport adapter was captured when adaptation is enabled; never capture the two MLPs created in `train_backbone`.
- Do not replace or reimplement the official adaptation loop. The active LEBT branch must continue calling the existing `_adapt_routed`; the pre-LEBT branch must continue calling the inherited official `adapt_distributions`.

Save:
- A_joint = `self.adapter_module.state_dict()` after the current task's backbone training.
- A_transport = the captured local adapter's final state_dict after its existing adaptation loop.

Save both as NPZ arrays (no pickle serialization), with stable tensor names and dtype preserved.

### 3.2 Save exact pre/post Gaussian memory

At the existing H6 `adapt_distributions` wrapper boundary, retain the already-required pre-transport copies of old:
- `means`
- `covs`
- `covs_raw`
- `task_offset`

After the existing adaptation returns, save the transported old-class:
- `means`
- `covs`
- `covs_raw`

Save to one task-indexed NPZ per task. Save only old classes in the pre/post transport pair; at task end also save the full post-`create_distributions` state including the newly added classes. Do not resample or recompute the Gaussian samples for diagnostics.

### 3.3 Save exact operator states, keeping coordinate systems distinct

Save operator snapshots at both task start and task end:
- In the existing `pre_train_process` hook, after `super().pre_train_process(...)` has updated APG state and after the LEBT controller has built the current task's operators, save the task-start state.
- In the existing `create_distributions` hook, save the task-end state after training and prototype creation.
- At both points, save when present: LEBT `P_A`, `P_D`, `U_old`, `U_new`, `M_A`, `M_D`; APG exact `K` matrix and exact current APG operator `P` returned by `self._current_operator()`.

The output metadata must explicitly label LEBT `P_A/P_D` separately from APG `K/P`. Do not call both of them `P_A`. Save the complete 64×64 matrices, not just traces/Frobenius norms. If an object is not initialized on a task, record its absence in metadata rather than fabricating an identity matrix. Keeping both snapshots permits a direct task-start/task-end operator delta audit.

### 3.4 Backbone pair identity without large checkpoint files

At every task end, compute deterministic layer-wise SHA256 hashes for:
- `self.old_model.state_dict()` (the previous-task backbone snapshot used by this task);
- `self.model.state_dict()` (the post-current-task backbone).

Save per-layer and whole-state hashes. Do not save or deserialize backbone checkpoints.

For every task `t > 0`, the old-model whole-state hash must equal the previous task's new-model whole-state hash. Task 0 records the initial backbone hash. A mismatch is a hard audit failure.

### 3.5 Held-out class-conditional support audit

After A_transport has completed its normal training, evaluate the exact mapping used by H6 on the already-available task validation loaders stored in `self.val_data_loaders`:

- For the incoming task's validation images, compute the current-task held-out mapping error.
- For every previously learned task's validation images, compute historical-class held-out mapping error.
- For each image, evaluate:
  - `z_old = f_old(x)`
  - `z_new = f_new(x)`
  - `z_A = A_transport(z_old)`, using the actual LEBT-routed A wrapper when `self.lebt_active` is true, and the plain adapter otherwise.
- Group only for reporting by the dataset's existing class labels. Labels must never enter a loss, gradient, optimizer, or controller.
- Record per class: task first learned, class ID, task age, sample count, raw backbone drift MSE (mean squared feature difference between z_old and z_new), mapped MSE (mean squared feature difference between z_A and z_new), normalized mapped MSE (divide by target feature energy plus epsilon), and mean cosine similarity.
- Do not store images or labels beyond the scalar class identifiers/counts and summaries.

This audit distinguishes raw representation drift from the residual error after the actual A_transport mapping. Do not describe a feature MSE as a Gaussian transport error.

**RNG and state isolation is mandatory:** the audit must not advance Python, NumPy, CPU Torch, or CUDA Torch RNG states. Use a dedicated DataLoader generator and deterministic, non-shuffled, zero-worker iteration over the existing validation datasets. Snapshot and restore all relevant RNG states in a `finally` block as a second safeguard. Put the models/modules in eval mode for the audit and restore their prior train/eval flags. No parameter or buffer may change; test this.

### 3.6 Per-class H6 Bayes readout trajectory

After the normal `create_distributions` call has added the current task's prototypes, compute a diagnostic-only per-class top-1 readout over the task validation loaders already stored in `self.val_data_loaders`.

The computation must mirror the official H6 Bayes path exactly:
- same feature normalization flag;
- same covariance symmetrization and `shrink_cov(cov, 3)`;
- same optional `norm_cov`;
- same inverse covariance;
- same Mahalanobis expression and argmin across all classes seen so far.

Save per class: task first learned, class ID, task age, count, correct count, accuracy, and number of classes in the readout. This is a diagnostic pass only; do not update any model, prototype, classifier, or metric accumulator used by the official runner.

### 3.7 Output layout

Under each run's own `diag/h6_internal/` directory, use a stable layout such as:

- `manifest.json`
- `state/task_XX_gaussian_prepost.npz`
- `state/task_XX_adapters.npz`
- `state/task_XX_operators_start_end.npz`
- `identity/task_XX_backbone_hashes.json`
- `support/task_XX_class_conditional.json`
- `readout/task_XX_per_class.json`

The manifest must contain run identity, task/protocol, profile hash, source commit, artifact list, byte sizes, and SHA256 for every artifact. JSON must be valid UTF-8 and deterministic (sorted keys). Do not write inside any historical archive root.

## 4. Instrumentation invariance tests

Use Python stdlib `unittest` so the tests do not require installing pytest or network access. Add tests that verify:

1. Diagnostics disabled: no files/directories created and no extra adapter capture.
2. NPZ state save/load is pickle-free and preserves tensor names, shapes, dtypes, and values.
3. Layer-wise state hashes are deterministic and change when one tensor changes.
4. The support audit restores Python, NumPy, CPU Torch, and CUDA RNG states exactly.
5. The support audit does not change any model parameter or buffer and restores train/eval flags.
6. The Bayes readout diagnostic matches the inherited official H6 scoring on a deterministic synthetic fixture.
7. Adapter capture obtains exactly the local adapter created by the existing adaptation path and does not capture the backbone-training A/D modules.
8. With diagnostics disabled, the source's original training/adaptation path is unchanged.

Run:
```
python -m unittest tests.test_h6_instrumentation -v
python -m compileall -q src/approach/h6_diag.py src/approach/bicyc_lebt.py FSCCL76/run_protocol.py
```

Do not install packages or access PyPI. If the training environment lacks a required stdlib/Torch feature, stop and report; do not change the environment.

## 5. Static no-algorithm-change audit

Return a focused diff audit proving that the patch changes only optional observation/serialization:

- No changes to loss expressions or loss weights.
- No changes to optimizer construction, parameter groups, scheduler, clipping, or `.step()` order.
- No changes to `dist.sample((self.N,))`, its count, or Gaussian transport computation.
- No changes to APG/LEBT controller update code or the H6 profiles.
- No changes to official BiCyc source, data loaders, transforms, class order, evaluation metrics, or run protocol other than the diagnostic output path.
- No new trainable parameters, buffers, hooks that alter gradients, or forward hooks.
- No change to existing environment variables except the new `GLIA_H6_DIAG_DIR` output path.

The runner must still pass the existing H6 profile checks and B0 official-source blob checks. H6 profile hashes must remain exactly the values in §1.

## 6. Gate A dry-run checks — no training

After implementation and tests:

1. Confirm branch and clean worktree; record exact HEAD.
2. Run the two test commands in §4.
3. Run only `FSCCL76/run_protocol.py --dry-run` for H6 P1, P2, and P3 with seed 0, 30 epochs, a new temporary run root, and the intended GPU selector. Dry-run must not allocate a GPU or import the training runner.
4. Confirm the new diagnostic output path is under each reserved run directory and does not overlap historical roots. Record `diag/h6_internal/` in `run_identity.json` even for dry-runs; set `GLIA_H6_DIAG_DIR` only after the runner's dry-run early return and only for H6 training execution.
5. Confirm P1/P2 profile hash is `2d93f81d...`; P3 profile hash is `a6b4d217...`.
6. Return the full changed-file list, diff, tests, dry-run identities, and a sample of the expected diagnostic manifest schema.

**STOP after Gate A. Do not start smoke, training, evaluation, or GPU work.** Brain must inspect the patch and explicitly issue Gate B GO.

## 7. Gate B — exact diagnostic runs (only after Brain GO)

The following is the maximum authorized matrix after Gate B GO:

| Protocol | Increment | Class order | Method | Seed | Epochs/task | Runs |
|---|---:|---|---|---:|---:|---:|
| P1 | T10 × 10 | permutation A | H6 | 0 | 30 | 1 |
| P2 | T10 × 10 | permutation B | H6 | 0 | 30 | 1 |
| P3 | T20 × 5 | canonical | H6 | 0 | 30 | 1 |

- Exactly 3 H6 runs total.
- No B0 run; use the already archived protocol-matched B0 references.
- No extra seeds, no 10ep/200ep runs, no hyperparameter search, no autoresearch.
- Use a new run root, e.g. `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_tc2_instrumentation_20261212`. Do not reuse or modify any previous run directory.
- Use only a GPU permitted by the FSCCL-76 scheduler (GPU 0 and 2 are excluded); record the exact device.
- Run through the existing `FSCCL76/run_protocol.py` entrypoint with the unchanged H6 profiles and `GLIA_H6_DIAG_DIR` set by the runner.
- All official metrics and run identities must be generated through the existing pipeline.

### 7.1 Instrumentation invariance acceptance

For each P1/P2/P3 seed-0 diagnostic run, locate the exact archived H6 validation seed-0 run from the Stage 2R audit JSON (do not guess paths). Compare the complete `acc_tag` matrix.

**Required:** every per-task `acc_tag` entry must be exactly equal to the archived H6 seed-0 run. If any entry differs, stop the matrix, preserve all artifacts, and report. Do not interpret support metrics until the instrumentation is shown not to alter the run.

Also require:
- all expected task-indexed artifacts present;
- A_joint and A_transport captured for every task where adaptation runs;
- old/new backbone hash chain matches at every boundary;
- full LEBT/APG matrices saved where initialized;
- no non-finite values, no missing classes, no unexpected class IDs;
- official runner status COMPLETED and existing metric audit passes.

## 8. Scientific analysis plan (Brain-owned after Gate B)

The diagnosis tests H-TC2; it does not presume it is true.

Primary comparisons:
1. Current-task held-out mapped MSE versus historical-class held-out mapped MSE.
2. Historical-class mapped MSE stratified jointly by class age, class order, LEBT-active status, and APG-active status.
3. Per-class readout accuracy trajectory across successive task boundaries.
4. Relationship between mapping residual, pre/post Gaussian state changes, LEBT P_A, APG K/P, and the class-wise readout decline.
5. Distinguish raw backbone drift from residual error after A_transport.

Interpretation rules:
- **Support-domain evidence:** historical-class held-out mapping residual is systematically larger than incoming-task held-out residual, with a reproducible interaction across class age/protocol/activation phase.
- **Causal relevance to forgetting:** the residual must also associate with subsequent per-class readout decline. A support gap alone is not sufficient.
- **Reject H-TC2:** if there is no historical-vs-current support gap, or if the gap does not track readout damage.
- **Alternative branch:** if raw backbone drift explains the readout loss while A_transport substantially repairs it, investigate the APG/backbone plastic update path, not adapter support extrapolation.
- Do not assume monotonic class-age effects; the existing Stage 2R audit is explicitly non-monotonic.
- Do not infer 200ep behavior from these 30ep runs.
- No algorithm proposal, correction, or further training is authorized by this taskbook.

## 9. Executor return format

Return:
1. Gate A commit SHA and branch HEAD.
2. Exact diff and changed-file list.
3. Unit-test and compileall output.
4. P1/P2/P3 dry-run identities and profile hashes.
5. A static no-algorithm-change audit.
6. The manifest schema and confirmation that Gate A created no training/GPU run.

If any test, source identity, profile, or dry-run gate fails, stop. Do not patch around a failure without Brain review.
