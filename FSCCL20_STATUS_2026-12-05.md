# FSCCL-20 status — 2026-12-05

Status: implementation complete, 10ep two-seed screen running.

## 1. Code and control interface

- Worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl20`
- Branch: `fsccl20`, HEAD `072fe5d`
- GitHub: `fsccl20` branch pushed (PR link created by GitHub).
- H6 hook: `glia20/patch_h6.py` + `glia20/patch_task0.py`; no `GLIA_FSCCL_ARM` means
  the original H6 path is unchanged.
- Dynamic arms use `GLIA_LEBT_START_TASK=0`, `GLIA_APG_START_TASK=0`, and an empty
  `GLIA_LEBT_LAMBDA_TASK_SCALES`; the H6 task-indexed schedule is bypassed.
- All 20 arms build through `glia20.policies.build_policy`; unknown arms raise.

## 2. Implementation limitations recorded before results

- `R01` is implemented as self-imitation of high-advantage own actions, not true
  H6-teacher distillation; no privileged H6 pass is used.
- `R12` / `R13` are low-dimensional proxies because the current H6 hook exposes
  one shared LR multiplier, not per-layer multipliers.
- These limitations are stated in `FSCCL20_AUDIT.md`; no result will be presented
  as a full implementation of those mechanisms.

## 3. A real implementation bug found and fixed

The first screen showed almost every residual arm logging exactly
`[0.6864, 0.25, 1.0]`. Cause: zero-initialized residual plus deterministic action
makes `(a - CENTER) = 0`, so REINFORCE has exactly zero gradient. This was not a
policy result; it was a no-learning symmetry.

Fix (`072fe5d`): bounded exploratory perturbation in the residual actors and in
the discrete/retrieval arms. R02 now shows non-zero action variance before any
performance interpretation. The first `10ep` attempt was discarded and is not
used as evidence.

## 4. Baselines (official `acc_tag`, 10ep, CIFAR-100 10x10)

- B0 s0 final: `[31.4, 8.6, 19.3, 8.3, 28.0, 14.3, 15.2, 18.1, 13.3, 15.7]`;
  `A_inc 26.90 / A_last 17.22 / Forget 9.68`.
- B0 s1 final: `[30.0, 9.4, 20.1, 7.6, 27.0, 14.6, 15.4, 18.4, 15.4, 15.6]`;
  `A_inc 27.24 / A_last 17.35 / Forget 9.94`.
- H6 s0 final: `[31.4, 10.6, 20.4, 10.4, 29.6, 17.1, 19.5, 20.2, 19.0, 14.3]`;
  `A_inc 27.78 / A_last 19.25 / Forget 9.10`.
- H6 s1 final: `[33.2, 11.0, 19.9, 9.9, 29.9, 15.0, 19.8, 20.6, 19.8, 16.3]`;
  `A_inc 28.25 / A_last 19.54 / Forget 8.94`.

The official BiCyC 10ep reference is therefore `A_last 17.29`, not the H6 row.
All arm comparisons use the official BiCyc mean, with H6 as a strong reference.

## 5. Running now

- 20 arms x 2 seeds, 10ep/task, official test readout, results under
  `runs_fsccl20/10ep_v2/<arm>/s<seed>`.
- Shared GPU slots 4-7 (two jobs per GPU) after discarding the center-only run.
- First wave: R01-R08 seed 0, currently around task 3-4.
- `stageA2_ctrl200/s0` on GPU1 is still running; 200ep checkpoint inertness is not
  yet adjudicated.

No arm has been promoted. The 10ep screen is a filter, not evidence of long-budget
functional protection.
