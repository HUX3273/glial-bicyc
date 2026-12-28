# C093 — DABC: Dominance-Aware Block Clipping (research spec)

- **Candidate**: C093 (variant A, `variant_worktrees[0]`)
- **Parent**: C074 H6-AR (`3e2b536147e670a70c746673df5307fc30363518`), worktree base
  `951d503c81e9c15eb8930eab2e484bed990d809b` (C074 + Executor harness sync b54ff770)
- **Task**: `evolve_C093_01_b547ceac` (failed reference C092, sibling C091)
- **Manual research**: `MR-20261228T092122Z-794da3` (`binding: true`)
- **Status**: IMPLEMENTATION_READY (engineering only; formal experiments are Controller-owned)

## 1. Problem and raw observation

The failed reference C092 (CMG) and sibling C091 (FSOR) both produced valid 10ep seed0
canonical matrices with all six signed deltas positive, yet both failed only on P3
terminal coverage (14/20 < 16/20). Together with the parent C074 (10ep pass at exactly
8/10 and 16/20; 30ep/200ep fail) and C089/C090 (P3 15/20 and 14/20), the P3 shortfall is
concentrated on recurring cells (t8, t13, t14, t19; occasionally t5/t10/t11) and is not
one mechanism:

- **Immediate acquisition deficit** (e.g. P3 t19: terminal = immediate, delta -3.0 for
  C074/C089/C092; t14 immediate -3.8/-4.4 with partial relative recovery).
- **Relative retention collapse** (e.g. P3 t13: immediate +2.4..+3.8 but terminal
  -2.0..-3.0; C074 drop 9.8 -> 7.4 while B0 improves 7.0 -> 10.0).

The manual research requirement (binding) further reports from the C089/C090 APG
telemetry that **private KD modules (distiller + adapter) carry larger pre-clip gradient
norm than the shared model + classifier block on 95% of P3 profile rows**; under the
single global L2 clip `torch.nn.utils.clip_grad_norm_(flat_params, 1.0)` the shared
block is scaled by ~0.004-0.006 (mean shared post-clip norm 0.355/0.357 on P3; task 13
0.262; task 19 0.249). This is a code-level cross-block coupling, not a loss-weight
issue.

## 2. Core scientific hypothesis

H6-AR trains `model + criterion + distiller + adapter` in one SGD group and clips the
concatenated gradient into one global L2 ball of radius tau = 1.0. The two blocks serve
different roles: the **shared block** (`model + criterion`) carries the representation
and readout used for both current-task acquisition and old-task evaluation, while the
**private block** (`distiller + adapter`) is a per-task KD/transport module. When the
private block dominates, the global ball silently shrinks the shared model's update
budget by an order of magnitude. This suppresses immediate acquisition on late P3 tasks
and contributes to the recurring coverage shortfall. A dominance-aware reallocation of
the *same* global bound - equal per-block radii only when the private block dominates -
should restore the shared update budget without increasing the total step budget and
without changing the loss, optimizer, learning rate, schedule, or state.

## 3. Mathematical derivation

Let the batch gradient be partitioned into disjoint, exhaustive blocks

    g_S = grad_{model, criterion} L,     g_P = grad_{distiller, adapter} L,
    n_S = ||g_S||_2,   n_P = ||g_P||_2,   n = sqrt(n_S^2 + n_P^2),   tau = 1.0.

Parent global clip: `g' = min(1, tau / (n + 1e-6)) g` (both blocks scaled identically).

DABC projection (parameter-free, batch-local):

1. `n <= tau`: no clipping (exact parent no-op).
2. `n > tau` and `n_P <= n_S`: original global clip unchanged.
3. `n > tau`, `n_P > n_S > 0`: equal block radii `r = tau / sqrt(2)`:

       g'_S = min(1, r / n_S) g_S,     g'_P = min(1, r / n_P) g_P.

**Norm bound.** In the changed branch `||g'_S||_2 <= r` and `||g'_P||_2 <= r`, hence

    ||[g'_S, g'_P]||_2^2 = ||g'_S||_2^2 + ||g'_P||_2^2 <= 2 r^2 = tau^2.

**Continuity at the switch boundary.** If `n_P = n_S` and `n > tau`, the global scale is
`tau / n = tau / (sqrt(2) n_S) = r / n_S`, so the global branch and the balanced branch
agree exactly at the boundary. Both blocks are scaled isotropically: directions inside
each block are unchanged. The only constant `1/sqrt(2)` follows from preserving the
inherited global bound, not from tuning.

**Shared-budget gain.** In the clipped private-dominant regime the parent gives shared
post-norm `n_S tau / n`; DABC gives `min(n_S, r)`. For `n_P >> n_S` the ratio approaches
`sqrt(1 + (n_P/n_S)^2) / sqrt(2)` (about 2.6-3.0x on P3 late tasks at n_P/n_S ~ 4-5).

## 4. Mechanism path and code mapping

| File | Change |
|---|---|
| `src/approach/h6_dabc_clip.py` (new) | `validate_parameter_partition`, `dominance_aware_block_clip` (returns the full per-batch trace; raises if the inherited bound were exceeded) |
| `src/approach/bicyc_apg.py` | `_clip_training_gradients(flat_params, criterion, distiller, adapter, task, epoch, batch)` replaces the single `clip_grad_norm_` call in `train_backbone`; when the flag is off it calls the original global clip and returns None; per-batch `dabc_clip` trace bound into `_apg_batch_record`; per-task `h6_dabc_task_summary` emitted at task end; `param_groups.clip_scale` tagged `clip_scale_is_reference` under DABC |
| `src/approach/h6_invariant_ops.py` | appended-last `H6InvariantConfig.use_dominance_aware_block_clip: bool = False` |
| `src/approach/glia61/config.py` | `use_dominance_aware_block_clip=True` on the registered `H6-AR` entry (the Controller runs `--h6-variant H6-AR`); `H6-AR-DABC` kept as an identical alias and in `candidate_h6_config_ids()` |
| `src/approach/pgq_state.py` | `VARIANT_TO_MODE["H6-AR-DABC"] = "qmc_gaussian_closure"` |
| `tests/test_h6_dabc_clip.py` | 12 tests: geometry, boundaries, no-op, partition, non-finite failure, config identity, production dispatch, batch identity |

Path: `train_backbone` computes `flat_params = model + criterion + distiller + adapter`;
after `total_loss.backward()` and `_apg_capture_gradients`, `_clip_training_gradients`
applies DABC before `_apg_capture_postclip` and `optimizer.step()`. No loss, optimizer,
lr, schedule, mask, transport, anchor, readout or data path is touched.

## 5. Invariants

- Flag off: `_clip_training_gradients` executes the exact original
  `clip_grad_norm_(flat_params, 1.0)` and returns None; `_dabc_last_clip` stays None.
- Every DABC batch satisfies `global_post_norm <= 1 + 1e-5` (runtime check raises
  otherwise); non-finite gradients fail closed before any scaling.
- Partition is disjoint and exhaustive over `flat_params` (validated once per task).
- No task index, task-position branch, protocol literal, class count or future
  information enters the rule; the rule is a pure function of the batch's gradient
  norms.
- `H6-AR-DABC` config equals `H6-AR` exactly; both map to `qmc_gaussian_closure`.

## 6. Verification contract (implemented in `tests/test_h6_dabc_clip.py`)

- V1 private-dominant branch: radii `1/sqrt(2)`, global post norm <= 1, per-block
  directions intact, shared scale > global reference, private scale < global reference.
- V2 shared-dominant branch: exact original global clip.
- V3 inside-ball no-op: gradients bit-identical.
- V4 single active block: original full radius.
- V5 equal-norm boundary: global and balanced branches coincide.
- V6 shared-only block: original full radius.
- V7 non-finite gradient: raises before scaling.
- V8 partition disjoint/exhaustive and rejects overlap.
- V9 config: H6-AR carries the flag; H6-AR-DABC identical; pgq mapping; quadrature
  validator resolves both.
- V10 production dispatch: flagged object uses DABC, binds task/epoch/batch identity;
  unflagged object returns None and stays inside the ball.
- V11 batch record binds `dabc_clip` identity to the enclosing record.
- V12 legacy dispatch remains global and inert.

## 7. Falsification / failure conditions

- **Inert**: `private_dominant_fraction == 0` or `mean_shared_scale ==
  mean_global_reference_scale` on every batch/task of a cell.
- **Insufficient at 10ep**: telemetry active (`batches > 0`,
  `private_dominant_fraction > 0`, `max_global_post_norm <= 1`) yet any of the six
  signed P0/P3 seed0 deltas is <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3).
- **Retention trade-off**: active and improves immediate/diagonal cells (t19/t14) but
  worsens F_last or the relative retention cells (t13/t8) so coverage does not reach
  the gate; this would falsify the claim that shared-budget starvation is a net cause
  of the coverage failure.
- **Long horizon**: passing 10ep does not predict 30ep/200ep; C074 passed 10ep and
  failed 30ep/200ep. Any 30ep/200ep verdict is Controller-owned.

## 8. Experiment plan (Controller-owned; Worker runs no GPU training)

1. 10ep seed0 P0/P3 against matched B0-H6WEIGHT, `v3_strict` screening: six signed
   deltas strictly > 0 and terminal coverage >= 8/10 (P0), >= 16/20 (P3).
2. Telemetry to read first: `dabc_clip` per-batch strategy fractions and
   shared/private pre/post norms; `h6_dabc_task_summary` per task; per-task acc_tag
   matrices (diagonal vs terminal decomposition; t8/t13/t14/t19).
3. Only if 10ep passes: 30ep seed0 confirmation, then 200ep seeds [0,1] per
   `stage_config.json` / `task.gates`. No extra seeds, budgets or Worker GPU runs.

## 9. Manual research requirements — item-by-item response

- **R1 (two distinct P3 failure modes: immediate acquisition vs post-training relative
  retention collapse)**: accepted as the motivating raw observation; the per-task
  matrices of C074/C089-C092 confirm the t19 (acquisition) vs t13 (retention) split.
  C093 attacks the shared-update starvation that suppresses immediate acquisition.
- **R2 (next algorithm must answer both questions; do not simply scale RGC/SPTR)**:
  C093 is the acquisition/shared-budget answer; it does not touch RGC or SPTR. The
  retention question is answered by the independent Candidate B (C094, MRAA) so the two
  failure modes are tested by two mechanisms with different causal stories.
- **R3 (global clipping cross-block coupling; DABC rule)**: implemented exactly:
  partition shared = model + criterion, private = distiller + adapter; balanced
  `1/sqrt(2)` radii only when `n_P > n_S > 0` and `n > tau`; original global clip when
  shared dominates or inside the ball; no new cap, loss, optimizer or lr change.
- **R4 (user branch `candidate/H6-AR-DABC` HEAD `a09a261b`, parent C074 `3e2b5361`,
  taskbook)**: the branch's 7 files were ported onto the task base `951d503c`
  (identical `src/approach` + `tests` to C074; harness sync b54ff770 already present).
  Engineering adaptation required by the live Controller contract: the Controller runs
  `--h6-variant H6-AR`, so the flag is enabled on the `H6-AR` entry itself and
  `H6-AR-DABC` is an identical alias (same pattern as C089's port of the RGC-APG
  branch). Baseline identity (`B0-H6WEIGHT` reference vs `Official-B0`) is
  Controller-owned and cannot be changed by the Worker; this spec records the caveat
  from the taskbook without claiming any relabeling.
- **R5 (execution order: keep infrastructure `b54ff770` pins; run DABC tests,
  foundation tests, unit tests; verify partition/norm bound/config identity; then
  10ep seed0 P0/P3 with variant H6-AR-DABC; no 30/200)**: base already includes
  b54ff770; server CPU verification ran the 12 DABC tests (12/12) and 15-module
  regression (108 tests, 107 pass + 1 pre-existing foundation-config failure reproduced
  on pristine base); partition/norm/config invariants are asserted in tests. Formal
  10ep is Controller-scheduled; no 30ep/200ep is authorized by this Worker round.

## 10. Candidate card body

C093 = DABC: dominance-aware block clipping. Under one global L2 trust region over
shared (model+criterion) and private (distiller+adapter) gradients, private KD gradients
dominate on P3 and starve the shared representation's update budget. DABC reallocates
the same radius only when private dominates (`r = 1/sqrt(2)` per block), preserving the
global norm bound and exact parent behavior otherwise. Independent from C094 (MRAA),
which changes the retention-side anchor geometry rather than the gradient budget.
