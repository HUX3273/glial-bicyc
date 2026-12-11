# H6-TC2 Gate A Review — Required Corrections Before Gate B

**Review target:** `5e7d1ad31dd5bc4d28fc2ed9e5ac9b7f628f2565`  
**Review status:** Gate A implementation is NOT approved for Gate B yet.  
**Training authorization:** NONE. Do not start smoke, training, evaluation, or GPU jobs.

## 1. APG first-batch capture ruling

The Executor's capture point is conceptually correct for the **task-start APG operator state**:

- `bicyc_lebt_apg.Appr.pre_train_process()` calls the LEBT/APG parent hooks, then refreshes `_apg_old_q`.
- The APG training loop computes `P_np = self._current_operator()` before the batch forward and before calling `distill_bidirectional()`.
- The LEBT `distill_bidirectional()` hook calls `on_first_training_batch()` after `P_np` has been formed but before backward/optimizer.step and before the APG state is updated for that batch.
- Therefore the second `_current_operator()` call in `on_first_training_batch()` observes the same task-start state as the first batch's `P_np`, given the current H6 code path. It correctly avoids the stale pre-`_apg_old_q` value.

**But** the saved matrix is the current APG operator candidate, not necessarily an operator applied to that batch. `_route_features()` bypasses APG routing for task 0 and for tasks before `apg_start_task` (and outside its epoch window). Add explicit metadata/NPZ scalar fields:

- `start_apg_P_available`
- `start_apg_P_applied_first_batch`
- `start_apg_start_task`, `start_apg_end_task`
- `start_apg_epoch_start`, `start_apg_epoch_end`
- `start_apg_epoch_first_batch`

Set `start_apg_P_applied_first_batch` using the same conditions as the actual `_route_features()` branch, not by assuming that a non-identity P was applied. Keep `start_apg_P_pre_train` as a separately labelled stale/pre-refresh diagnostic only. Do not edit `bicyc_apg.py` or `bicyc_lebt_apg.py`.

## 2. Blocking issue A — diagnostic forwards run on the live training GPU model

`run_support_audit()` and `run_readout_audit()` currently execute validation forwards on the live `model`, `old_model`, and adapter on the training device. Restoring RNG states, buffers, and train/eval flags is not sufficient to establish bit-identical training. The repository's own APG Stage-A diagnostic explicitly moved oracle inference to a CPU copy because live GPU forward passes can change cuDNN workspace/algorithm selection and perturb the training trajectory.

Required correction:

1. Deep-copy `model`, `old_model`, and A_transport to CPU shadow modules for the support audit. Run all validation batches on CPU only.
2. For LEBT-active support mapping, use a CPU copy of the exact task's `P_A` with the copied adapter. Do not call the live controller's GPU wrapper on live modules.
3. For readout, use a CPU copy of the model and CPU copies of means/covs; construct the same covariance inverse and Mahalanobis predictions on CPU.
4. Do not call `.to()`, forward, eval/train, or any other operation on the live GPU modules as part of the diagnostic passes. The only live-module reads permitted are state_dict copies and tensor copies.
5. Add a test with forward-call counters proving that the live model/old_model/adapter are not forwarded during either audit, and that the CPU shadows reproduce the expected scalar outputs on a deterministic fixture.

This is a hard Gate B blocker. The purpose of the diagnostics is to establish that the instrumentation does not alter the training trajectory; an audit that itself performs extra live GPU forwards is not acceptable.

## 3. Blocking issue B — task-0 A_joint is not saved

The taskbook requires A_joint after every task's backbone training. In task 0 there is no `adapt_distributions()` call, so `on_transport_post()` is never called. Current `on_task_end()` then calls `_write_empty_adapters()`, writing `a_joint_available=0` even though `self.adapter_module` was trained and is present.

Required correction:

- At task end, if no transport-adapter artifact was written, still serialize `self.adapter_module.state_dict()` as `a_joint__*`.
- Set `a_joint_available=1` when present.
- Set `a_transport_available=0` for task 0 because no transport adaptation was executed; do not fabricate A_transport.
- Preserve the existing task>0 path and verify A_joint equals the exact `self.adapter_module` state after that task's backbone training.
- Add a unit test for task 0 with a non-empty `adapter_module`.

## 4. Required additional integrity checks

- Verify each task's support JSON contains all classes expected from `val_data_loaders`; report missing/extra class IDs against the task order. Do not silently accept empty support/readout data.
- Verify every task>0 with `adaptation_strategy != none` has exactly one captured A_transport and a non-empty adapter NPZ; task 0 must have A_joint but no A_transport.
- Verify task-start and task-end operator matrices have expected dimensions when present; encode absence explicitly in metadata (empty arrays may remain storage placeholders, but absence flags are mandatory).
- Ensure the diagnostic CPU shadow creation and inference do not advance Python, NumPy, CPU Torch, or CUDA Torch RNG states.
- Ensure CPU-only diagnostic passes do not modify live model/adapter parameters or buffers.
- Keep all existing profile hashes and all H6 algorithm files unchanged.

## 5. Files and scope

Allowed:
- `src/approach/h6_diag.py`
- `src/approach/bicyc_lebt.py` only if needed for a safe diagnostic hook; do not change any loss or update code.
- `tests/test_h6_instrumentation.py`
- diagnostic documentation.

Forbidden:
- `src/approach/bicyc.py`, `src/approach/bicyc_apg.py`, `src/approach/bicyc_lebt_apg.py`, `src/approach/lebt_controller.py`, `src/approach/apg_geometry.py`, `src/main_incremental.py`, data, metrics, profiles, optimizer/loss/training logic.

If a required correction cannot be made within this scope, stop and report the blocker. Do not improvise.

## 6. Gate A2 return requirements

Return:
1. New commit SHA and exact changed-file list/diff.
2. Unit tests and compileall output on the server worktree.
3. Static confirmation that live GPU model forwards are absent from support/readout audit paths.
4. Test proving task-0 A_joint is serialized and A_transport correctly absent.
5. APG task-start metadata proving whether P was available versus actually applied on the first batch.
6. Source/profile identity and clean worktree.

**Stop after Gate A2.** Gate B is not authorized by this review. No smoke, training, evaluation, or GPU work.
