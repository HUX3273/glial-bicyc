# R374 Executor Report — three-arm APG routing causal control

**Status:** `STAGE_0/1/2 COMPLETE; STAGE_3 USER-CANCELLED`. The 200ep A/B control arm was
started on GPU0–GPU5 but the user instructed to stop it as too time-consuming. All partial
artifacts were archived as `*_USER_STOPPED`; no 200ep result is claimed, and no final causal
verdict is issued.

## 1. Branch / identity

- PR #58 `brain/r374-apg-route-causal-control`, HEAD `2c410eb6`, clean worktree, PR Draft and
  unmerged. Parent `91e770d` is an ancestor; merge-base with current executor HEAD is `ee35f1da`
  because R371 implementation lived on a separate executor branch.
- Three variants registered: A `QMC-GC-C003-APG` (native APG), B `QMC-GC-C003-C019`
  (identity plastic channel), C `QMC-GC-C003-SGCP` (SGCP).
- Focused tests (`test_r374_apg_control + test_h6_sgcp + test_h6_invariant_ops`): **44/44 OK**;
  full CPU suite: **135/135 OK**.
- Config isolation: A vs C003 differs by identity fields/use_sgcp=False; A has
  `disable_apg_routing=False`, `use_sgcp=False`; B has `disable_apg_routing=True`; C has
  `use_sgcp=True`; all share QMC-GC closure + C003 router (`efm_grad`, adaptive rank 2–12, soft
  mask), `lambda_bi=2.95`, other arms OFF.
- A arm native APG path verified: no candidate-specific hijack in `_current_operator` or
  `_route_features`; generic APG gate/epoch routing retained. Runner seed/diag allowlists and
  zero-epoch `env.json` verified.

## 2. Stage 1 — 10ep reuse

Reused verified existing cells: A from R368 `QMC-GC-C003`, B from R369 `QMC-GC-C003-C019`,
C from R371 `QMC-GC-C003-SGCP`. Config identity cross-check passed: A matches R368 base except
the newly added `use_sgcp=False` field; B/C match R374 registration exactly.

## 3. Stage 2 — 30ep × 3 seeds × 3 arms (18 cells)

Two hardware faults occurred: B_P0_s0 on GPU1 and C_P0_s0 on GPU0 hit
`CUDA error: an illegal instruction was encountered`; logs/manifests/run dirs archived as
`*_CUDA_ERROR` and both cells rerun successfully on GPU6/GPU7. All 18 valid cells rc=0.

Mean paired delta vs matched B0-H6WEIGHT 30ep (candidate − B0), calculated from full `acc_tag`
matrices via `official_metrics.py`:

| protocol | metric | A native APG | B identity | C SGCP | τ_APG (A−B) | τ_SGCP (C−B) | τ_replace (A−C) |
|---|---|---:|---:|---:|---:|---:|---:|
| P0 | A_last | −0.083 | +0.033 | −0.063 | −0.117 | −0.097 | −0.020 |
| P0 | A_inc | +0.131 | +0.177 | +0.146 | −0.046 | −0.032 | −0.015 |
| P0 | F_last | +0.400 | +0.530 | +0.490 | −0.130 | −0.040 | −0.090 |
| P0 | diagonal | −0.337 | +0.010 | −0.160 | −0.347 | −0.170 | −0.177 |
| P0 | peak | +0.317 | +0.563 | +0.427 | −0.247 | −0.137 | −0.110 |
| P3 | A_last | +1.123 | +1.193 | +1.210 | −0.070 | +0.017 | −0.087 |
| P3 | A_inc | +0.508 | +0.614 | +0.598 | −0.106 | −0.015 | −0.090 |
| P3 | F_last | −0.107 | −0.057 | −0.160 | −0.050 | −0.103 | +0.053 |
| P3 | diagonal | +0.183 | +0.567 | +0.403 | −0.383 | −0.163 | −0.220 |
| P3 | peak | +1.017 | +1.137 | +1.050 | −0.120 | −0.087 | −0.033 |

Terminal coverage per seed:
- P0: A `[4,4,5]`, B `[4,6,7]`, C `[4,5,7]`.
- P3: A `[12,13,12]`, B `[13,13,13]`, C `[13,13,12]`.

At 30ep the three arms have not materially diverged. B (identity) is modestly better than A/C
on diagonal and peak on both protocols; C has the best P3 F_last mean (−0.160) but this is a
small gap-compression effect, not an accuracy gain. **No final causal verdict from 30ep alone.**

## 4. Stage 3 — user-cancelled

The user instructed to stop the 200ep experiment because it was too time-consuming. The
12 A/B 200ep runs were terminated shortly after launch; partial directories/logs were archived
as `*_USER_STOPPED`. C arm 200ep remains the already-completed R371 six-run dataset. No 200ep
three-arm contrasts are reported here.

## 5. Deliverables

- `research/r374_forensics/`: report, Stage 0 verification, identity probe log, Stage 1 reuse
  summary, Stage 2 records/summary, launch/rerun/analysis scripts.
- Server: `r374_runs/logs/`, `runs/R374_30ep_*`, and archived `*_CUDA_ERROR` /
  `*_USER_STOPPED` artifacts.

Return to Brain with Stage 0/1/2 evidence and the user-cancellation note for Stage 3.
