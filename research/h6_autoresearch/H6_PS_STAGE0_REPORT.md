# H6 Plasticity Sidecar v1 — Stage 0 Report (CPU certification; no GPU)

**Implementation branch:** `executor/h6-ps-v1` (fresh branch from exact authorized H6_eff base `98630fa470593443708fd9c676bf51085263d65a`, clean tree).
**Implementation HEAD:** `7abd37fb5190d37f94e7a46c973bf97327767dd1`.
**Source manifest:** 55 files, `aa8138313e01c787bdd42d150a72b03aaa37f2ade6404280cdbd6145bf2d4f41` (54 base + `src/approach/h6_plasticity_sidecar.py`; computed with `run_h6_reset.source_manifest` convention).
**Status:** **T1–T12 CPU tests 14/14 OK; zero new failures vs exact base; parameter/FLOP caps met.** Stage 1 GPU NOT started — awaiting explicit Brain/user release and a free/authorized GPU slot; Controller C143/C144 work untouched.

## Preflight verification table (`98630fa4`, audit line refs re-verified)
| # | Item | Result |
|---|---|---|
| 1 | HEAD/branch/status/source manifest | `98630fa4`, clean tree at base, manifest `2d8e4109bda51be5c4cc06551890e145689b6824d41bbfa6e5e502b86cb43947` (54 files) |
| 2 | Live Controller snapshot/heartbeat | `RUNNING / IMPLEMENTING_CANDIDATE`, PID 8720, `v4_dual_channel`, C143 `evolve_C143_01_9f49e631`, C142 `pending_postmortem`; GPU free but owned by Controller workflow |
| 3 | Audit path/line refs vs selected commit | All match: `_evaluate_raw_gate` `bicyc_lebt.py:1737`, `post_train_process` `bicyc_lebt_apg.py:420`, `train_loop` `bicyc.py:340`, `train()` `incremental_learning.py:53`, `ca_protect_gate` `bicyc_lebt.py:71` |
| 4 | Deployed eval call chain | `bicyc_lebt_apg.Appr.eval(:325)` → `bicyc_lebt.Appr.eval(:873)` → `_evaluate_raw_gate(:1737)` → `dist` → `ca_protect_gate` → `logits=-(dist*gate)` → optional hybrid → both argmaxes |
| 5 | Task lifecycle & MRO | `Appr(LEBTAppr, APGApgr)`; `Inc_Learning_Appr.train` calls `pre_train_process → train_loop → post_train_process`; no mixin bypass; `post_train_process` calls `super` once |
| 6 | Current-task val_loader route | Narrow `bicyc_lebt_apg.Appr.train` wrapper sets `_h6ps_current_val_loader` around `super().train`, clears in `finally`; never uses `tst_loader` |
| 7 | H6 stats after task training | `means (n,64)`, `covs/covs_inverted (n,64,64)`, `class_ca_states (100,)`, `task_offset`, `classes_in_tasks`, `device` all present |
| 8 | Covariance convention | `shrink_cov` (`bicyc.py:747`), `norm_cov`(:757), `_symmetrize`(:763), `_safe_cholesky`(:768); `ca_protect_gate` minmax β=0.08; fp32 deterministic local generator |
| 9 | Run-dir | `GLIA_FSCCL61_RUN_DIR` set at `run_h6_reset.py:316` before Appr construction; unique immutable run dir outside git tree |
| 10 | Variant wiring | `--h6-variant` (`run_h6_reset.py:213`) populates `run_cfg["GLIA_H6_VARIANT"]`(:294) in run-config hash; no extra CLI switch |

## Implementation scope (all committed, no production identity drift)
- New `src/approach/h6_plasticity_sidecar.py`: `TinySidecarCNN` (independent raw-image depthwise-separable encoder → L2-normalized 128-D), `TaskSidecar` (CE + 0.10 SupCon, prototypes, q95/q50 margin calibration, freeze), `SidecarBank` (class-set keyed, no task-ID inference, H6-Gaussian non-owned gate α=q99 null/γ=q50 owned, score scale A_t, λ_PS=0.5 residual fusion, atomic SHA-256 manifest/checkpoints).
- `h6_invariant_ops.py`: appended `use_plasticity_sidecar: bool = False` at dataclass end (positional layout preserved).
- `glia61/config.py`: registered `H6_PS` enabling only that flag; `FROZEN_H6_EFF` hash verified unchanged (`2d93f81d…b287`).
- `bicyc_lebt_apg.py`: bank init only when `use_plasticity_sidecar`, narrow `train` wrapper for val_loader, `post_train_process` trains/freezes/recaches/recalibrates/persists one sidecar per task after calling `super` once.
- `bicyc_lebt.py`: `_evaluate_raw_gate` adds bounded residual after hybrid adjustment and before both argmaxes; flag-off executes no extra floating-point op.
- Tests: `tests/test_h6_plasticity_sidecar.py` (T2–T8, T10–T12) + `tests/test_h6_ps_integration.py` (T1, T9, T10 lifecycle).

## Stage 0 test & budget results (server `jittor_env`, CPU)
- T1–T12: **14/14 OK** (`h6ps_stage0_T1_T12.log`); T1 flag-off exact tensor/prediction parity; T9 residual applied on formal `_evaluate_raw_gate` before both argmaxes with old-class logits unchanged; T10 lifecycle/no-replay; T11 budget; T12 determinism.
- Full discover: 217 tests, 14 failures + 1 error — **failure set identical to exact base `98630fa4`** (203 tests, 14 failures + 1 error): `NO_NEW_FAILURES`.
- Identity pins: 26/26 unchanged after CRLF normalization.
- Measured/analytic resource budget: **245,056 params/sidecar** (cap ≤400k), **4,901,120 params at P3/T20** (cap ≤8M), **0.02864 GFLOPs/image/sidecar → 0.57278 GFLOPs/image at 20 sidecars** (cap ≤0.6), checkpoint 0.98 MB/sidecar (~19.6 MB at 20 tasks).

## Stop / handoff
Per taskbook §0/§8: Stage 1 GPU is **not** started. Deliver Stage 0 report to Brain for review and await explicit Stage 1 release plus a free/authorized GPU slot (Controller C143/C144 work must not be disturbed). Artifacts: `_h6ps_audit/H6_PS_STAGE0_REPORT.md`, server `repo_h6ps` @ `7abd37fb`, logs `h6ps_stage0_T1_T12.log`, `h6ps_stage0_full.log`, `h6ps_base_full.log`.
