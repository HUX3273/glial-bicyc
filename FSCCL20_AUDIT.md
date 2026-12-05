# FSCCL-20 code audit and control interface

Status: implementation audit (updated 2026-12-05). This document records what
the current server tree actually runs; it does not assume old parameter names.
All 20 arm entry points are now implemented; the first 10ep screen is running on
the server from commit `66d0b65`.

## 1. Source of truth

- Server: `10.108.12.142`, user `hxz`, host `lthpc`.
- Base worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/adaptive50`
- Base commit: `3341ee6` (`stageA2: 3-seed clean 200ep signed damage replication`).
- New experimental worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl20`
  on branch `fsccl20`, created from `3341ee6`.
- The H6 reference branch is `gate_h6` at `545b3d1`. It lacks the newer runner
  and Stage A-2 files, so the new worktree uses the `adaptive50` tree, whose
  H6 path is the same `bicyc_lebt_apg` implementation with the Stage A-2
  checkpoint hooks default-off. A no-checkpoint H6 10ep control is part of the
  acceptance check before any arm is compared.

## 2. Real training entry and dispatch

- Entry: `runners/run_t05_autoresearch.py`
  - `BASE_ENV` (lines 29-64) sets `GLIA_VAR=lebt`, `GLIA_GLIAL=off`,
    `GLIA_LEBT_START_TASK=5`, `GLIA_APG_START_TASK=5`,
    `GLIA_LEBT_LAMBDA_TASK_SCALES=0.339,...(5),1.0339,...(5)`,
    `GLIA_APG_BLEND=0.25`, `GLIA_APG_OLD_PROJ=0.75`, `GLIA_APG_OLD_MIX=0.75`,
    `GLIA_APG_REFRESH=10`, `GLIA_EVAL_PRIMARY=official`.
  - `main()` (line 113) validates a clean source tree, clears all `GLIA_*`,
    applies `BASE_ENV`, applies an optional `--env-json`, then calls
    `main_incremental.main(argv)` (line 220).
  - `argv` (line 157) selects `--approach bicyc_lebt_apg`,
    `--apg-mode lebt_apg_transport_aware`, `--apg-beta 1.0`,
    `--apg-stage AR10`, and writes `diag/apg_s{seed}.jsonl`.
- Dispatch: `src/main_incremental.py:154` imports
  `approach.<args.approach>.Appr`; with the H6 argv this is
  `approach.bicyc_lebt_apg.Appr`.

## 3. Real class chain

```text
bicyc_lebt_apg.Appr (line 51)
  -> bicyc_lebt.Appr (line 359)
     -> bicyc_apg.Appr (line 57)
        -> official BiCyC Appr
```

Relevant methods:

- `bicyc_lebt_apg.Appr.__init__` line 54: fusion mode, APG blend/old projection
  controls, task-conditioned basis.
- `bicyc_lebt_apg.Appr.pre_train_process` line 109: calls LEBT/APG task setup,
  builds `_apg_old_q`, optionally `_task_p`.
- `bicyc_lebt_apg.Appr._current_operator` lines 184 and 213: applies
  `apg_blend`, `task_proj/task_mix`, and `apg_old_proj/apg_old_mix`.
- `bicyc_lebt.Appr.pre_train_process` line 423: sets `lebt_active` from
  `t >= lebt_start_task`, then `_lebt.build(t, self, trn_loader)`.
- `bicyc_lebt.Appr.distill_bidirectional` line 433: dispatches to
  `_distill_routed` line 591 when LEBT is active; otherwise applies
  `lebt_lambda_task_scales[t]` to `lambda_bi` in the official path.
- `bicyc_apg.Appr.train_backbone` line 657: actual optimizer loop; calls
  `_current_operator()` before the forward (line 775 region), backward,
  `_apg_capture_gradients`, clip, `_apg_capture_postclip`, `optimizer.step`,
  `_apg_capture_updates`, APG observation, epoch diagnostics.
- `bicyc_apg.Appr._apg_capture_gradients` line 307: per-group pre-clip gradient
  norms and parameter snapshots (sampled, pure instrumentation).
- `bicyc_apg.Appr._apg_emit` line 370: JSONL diagnostics.

## 4. H6 controls that actually exist

| Control | Read at | Applied at | H6 value | Dynamic use |
|---|---|---|---|---|
| `GLIA_LEBT_LAMBDA_TASK_SCALES` | `bicyc_lebt.py:373` | `bicyc_lebt.py:443`, `:698` | `0.339×5, 1.0339×5` | Replace task-index lookup with a state-conditioned multiplier; do not feed `t` to policy. |
| `GLIA_LEBT_START_TASK` | `bicyc_lebt.py:367` | `pre_train_process:426` | `5` | Set to `0` for dynamic arms so the policy can act from the first task; H6 reference keeps `5`. |
| `GLIA_APG_START_TASK` | `bicyc_apg.py:111` | `_route_features:263` | `5` | Set to `0` for dynamic arms; H6 reference keeps `5`. |
| `GLIA_APG_BLEND` | `bicyc_lebt_apg.py:82` | `_current_operator:191` | `0.25` | State-conditioned blend `b_t` in `[0,1]`; action is bounded around H6 center. |
| `GLIA_APG_OLD_PROJ` / `_OLD_MIX` | `bicyc_lebt_apg.py:83-84` | `_current_operator:193-196` | `0.75/0.75` | Optional bounded action for R16/R17/R20; not changed in R02/R06/R08. |
| `GLIA_APG_REFRESH` | `bicyc_apg.py:115` | APG refresh | `10` | Structural; keep fixed for fair comparison. |
| `GLIA_LEBT_K/N/TAU/...` | `bicyc_lebt.py:397-408` | LEBT controller | H6 values | Structural; keep fixed. |

Important: H6 is not a single global scalar. It uses a task-indexed budget
schedule plus a late-start APG window. A dynamic arm must not read
`lebt_lambda_task_scales[t]` or `t` to choose its action. The new interface
therefore uses a task-agnostic base budget and a state-conditioned residual.

## 5. Proposed control interface

Environment variables for the new branch:

```text
GLIA_FSCCL_ARM=R01..R20        # empty/off reproduces H6
GLIA_FSCCL_SEED=<int>          # policy seed, separate from training seed
GLIA_FSCCL_EPS=0.35            # max log-space / bounded residual
GLIA_FSCCL_LOG=<path>          # optional JSONL state-action-reward log
```

Bounded action vector:

```text
a_t = [distill_mult, apg_blend, lr_mult]
distill_mult in [0.10, 1.50], center 0.6864 (mean of H6 task scales)
apg_blend    in [0.00, 1.00], center 0.25 (H6 value)
lr_mult      in [0.50, 1.50], center 1.00
```

For R12/R13 the `lr_mult` can be a two-vector (backbone/head). All actions are
clipped; initial residual is zero. `distill_mult` multiplies the task-agnostic
`lambda_bi=2.95`; it does not multiply the H6 task-scale list.

## 6. State inputs allowed in the controller

At each batch, from tensors already computed by H6:

- classification loss, distillation loss, batch accuracy, their EMAs/trends;
- backbone/classifier/distiller/adapter pre-clip gradient norms and update
  norms (already measured by `_apg_capture_*`);
- APG operator trace/Frobenius norm/diagonal summary (from `P_np`);
- feature norm and batch feature centroid drift;
- cosine/distance of the current feature centroid to stored old-class means;
- previous action and its observed reward;
- policy memory (fast/slow/retrieval/eligibility), only from past transitions.

Explicitly forbidden: task index, task position, task offset, task count,
fixed epoch number, future-task data, old images/labels, test labels.

`self.means`, `self.covs`, `self.covs_raw` are allowed because they are the
model's existing exemplar-free memory, not old images.

## 7. Hook points

1. `bicyc_apg.Appr.train_backbone` batch start: obtain `a_t` from the
   controller using the previous batch's state; store `self._glia_action`.
2. `bicyc_lebt_apg.Appr._current_operator`: use `a_t["apg_blend"]` instead of
   static `self.apg_blend` when a controller is active.
3. `bicyc_lebt.Appr._distill_routed`: multiply `lam_bi` by
   `a_t["distill_mult"]`; H6 task-scale lookup is bypassed for dynamic arms.
4. `optimizer.step` region: multiply parameter-group LRs by
   `a_t["lr_mult"]`, restore after the step.
5. After `optimizer.step` and `_apg_capture_updates`: compute reward and call
   `controller.observe(...)`; log state/action/reward.
6. `pre_train_process`: call `controller.on_task_boundary()` to clear only
   short-horizon traces; long-term memory persists. The method receives `t`
   only because H6 calls it; the controller must not store `t` as a feature.

## 8. Audit risks / open checks

- H6's `GLIA_LEBT_LAMBDA_TASK_SCALES` is currently a task-indexed schedule.
  This is exactly what the new policy must replace, not imitate as a lookup.
- `GLIA_LEBT_START_TASK=5` and `GLIA_APG_START_TASK=5` mean H6 does not route
  early tasks through LEBT/APG. Dynamic arms need `start_task=0`; otherwise the
  policy is inactive on tasks 0-4 and cannot be compared fairly.
- H6's 200ep reference `gate_h6_200ep_s0` uses a different source tree. The
  same-code `stageA2_ctrl200/s0` control is still running; no 200ep bitwise
  equivalence claim is made yet.
- The controller must not use `t` even if it is available in the hook. All
  policy feature construction will assert that the state vector has no
  task-index field.
- `_apg_capture_*` is sampled every 100 batches; the controller will use
  cheap per-batch loss/feature/gradient norms, and use the sampled ledger only
  when present.

## 10. Implementation status (2026-12-05)

All 20 entries build through `glia20.policies.build_policy`; unknown arms raise
instead of silently falling back. The first 10ep two-seed screen is running.

- `policies.py`: R02, R06, R08, R09, R11, R14, R16, R17, R20.
- `policies_extra.py`: R01, R03, R04, R05, R07, R10, R12, R13, R15, R18, R19.
- The H6 hook is installed by `patch_h6.py` plus `patch_task0.py`; it injects a
  bounded action, overrides `apg_blend` / `distill_mult` / `lr_mult`, and writes
  a JSONL controller log.
- `R01` is a self-imitation proxy, not a true H6-teacher distillation: no
  privileged H6 pass was available. `R12` / `R13` are low-dimensional proxies
  because the current H6 hook exposes one shared LR multiplier, not per-layer
  multipliers. These limitations are recorded rather than hidden.
- Dynamic arms use `GLIA_LEBT_START_TASK=0`, `GLIA_APG_START_TASK=0`, and an
  empty `GLIA_LEBT_LAMBDA_TASK_SCALES`; the H6 task-indexed schedule is bypassed.
- First screen: 20 arms x 2 seeds, 10ep/task, shared GPU slots 4-7, official
  test readout. Baselines: B0 seed0/seed1 and H6 seed0/seed1.

