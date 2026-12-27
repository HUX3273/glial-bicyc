# Stage A — historical boundary-state artifact audit (2026-12-27)

Taskbook: `research/late-acquisition-cross-eval-diagnostics` @ `b48f2eb6ae5b`
(`research/diagnostics/late_task_acquisition_backward_facilitation_cross_eval_taskbook.md`).
Scope: **read-only Stage A only**; no training, no algorithm edit, no Stage B cross-evaluation.

## Verdict
**No eligible historical checkpoints exist for R371 / C008 / C074 P3 200ep.** Stop after Stage A per taskbook.
All 7 located P3 200ep runs contain identity/metric artifacts (24 files each) but **zero tensor/state files**
(`backbone.pt`, `pre_state.pt`, `mid_state.pt`, `post_state.pt`, `val_features.pt`, R346 capsule tensors)
and **zero `task*` directories**. `GLIA_R359_STATE_DIR` and `GLIA_H6_CAPSULE_DIR` are absent from all 7 `env.json`.

## Located run roots and identity hashes (SHA-256 prefix)

| Run | Run root | env.json / config_hash / source_manifest / run_record / summary (sha16) | env state keys | task*/tensor files | Eligible |
|---|---|---|---|---|---|
| R371 P3 s0 | `/data/hxz/fsccl74_h6_autoresearch/runs/R371_SGCP200_P3_s0/H6-RESET_s0_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s0` | 483b8910bcbbef56 / 246cdc016e49e3da / a6b4eb476229fc90 / a4550d4778ff6d8c / f82c68b84c423cd3 | none (only GLIA_FSCCL61_RUN_DIR) | 0 / 0 | NO |
| R371 P3 s1 | `.../runs/R371_SGCP200_P3_s1/H6-RESET_s1_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s1` | 1aea0605895b69dd / 246cdc016e49e3da / 9d72487feb24a0eb / 0cf21d845aa112e5 / dcd1ff0a16a9710c | none | 0 / 0 | NO |
| R371 P3 s2 | `.../runs/R371_SGCP200_P3_s2/H6-RESET_s2_91e770d405b2_6db442f096e5_R371_SGCP200_P3_s2` | 52eb0f6a92d48ca1 / 246cdc016e49e3da / a96d336037958c73 / 9e80efcbd63b7ae1 / ad8c425c0f04ba74 | none | 0 / 0 | NO |
| C008 P3 s0 | `/data/hxz/fsccl74_h6_autoresearch/ar_runs/62a490453733/200ep/P3_s0/attempt2/H6-RESET_s0_62a490453733_0d81adeab69c_AR200ep_62a4904_P3_s0` | 976a301542bf2ab0 / 246cdc016e49e3da / d5969a17e324feaf / 83b3a9738f0ae98e / 1df6272810203973 | none | 0 / 0 | NO |
| C008 P3 s1 | `/data/hxz/fsccl74_h6_autoresearch/ar_runs/62a490453733/200ep/P3_s1/attempt1/H6-RESET_s1_62a490453733_0d81adeab69c_AR200ep_62a4904_P3_s1` | 038491cdc001cb25 / 246cdc016e49e3da / b637ce8415823273 / 7a1fde86279ea606 / b181d80e3742cd20 | none | 0 / 0 | NO |
| C074 P3 s0 | `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s0/attempt1/H6-RESET_s0_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s0` | ae935cba04042af8 / 246cdc016e49e3da / f7b45a330c3bb2f4 / da2ca9053879426b / 1245a8c55c0fec1f | none | 0 / 0 | NO |
| C074 P3 s1 | `/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/200ep/P3_s1/attempt1/H6-RESET_s1_3e2b536147e6_0d81adeab69c_AR200ep_3e2b536_P3_s1` | cf9c3e5b39eceb8f / 246cdc016e49e3da / 86bd6e4871fe336a / 2174cc8514b9d6c7 / ccb7290207603384 | none | 0 / 0 | NO |

C074 run roots were absent from previously inspected GitHub refs, but are unambiguously recorded on the server in
`/data/hxz/fsccl74_h6_autoresearch/ar_runs/3e2b536147e6/validate_200ep_summary.json` cells P3 s0/s1; their `summary.json`
matches `validation/C074/200ep/result.json` (A_last 43.16 / 43.35, A_inc 58.1853 / 58.3249, F_last 16.63 / 17.12). No path was guessed.

## Availability matrix (candidate × protocol × seed × task)
For all 7 runs × P3 tasks T1–T20 (human; `task00`–`task19`):
- `taskNN/backbone.pt`: **MISSING** for NN=01..19
- `taskNN/pre_state.pt`, `mid_state.pt`, `val_features.pt`: **MISSING** for NN=01..19
- `taskNN/post_state.pt`: **MISSING** for NN=00..19
- R346 capsule `task*/manifest.json` + tensors: **MISSING**
- `env.json`: `GLIA_R359_STATE_DIR` **unset**, `GLIA_H6_CAPSULE_DIR` **unset** (53 `GLIA_*` vars each, only `GLIA_FSCCL61_RUN_DIR` is a path var)
Eligibility requires both `F_t` (`taskNN/backbone.pt`) and matching `R_t` (`taskNN/post_state.pt`) plus tensor/hash/shape/finite checks: **0/7 runs eligible, 0/140 late-task pairs eligible**.

## Other state snapshots found (NOT eligible substitutes)
A global search of `/data/hxz` for `backbone.pt` / `post_state.pt` / `pre_state.pt` / `mid_state.pt` found only:
- `/data/hxz/fsccl74_h6_autoresearch/r359_runs/D-P0-OFF/state`, `D-P0-ON/state` (10 tasks each)
- `/data/hxz/fsccl74_h6_autoresearch/r359_runs/D-P3-OFF/state`, `D-P3-ON/state` (20 tasks each; `post_state.pt` ×20, `backbone.pt`/`pre_state.pt`/`mid_state.pt`/`val_features.pt` ×19)

These belong to R359 diagnostic **30ep** P3/P0 seed0 runs (`commit aab771990e33`, `run_config_hash f4846639c9f1` / `c161a2f7f5f7`, `GLIA_H6_VARIANT=QMC-GC`, `GLIA_R359_STATE_DIR` set), completed 2026-12-20. They are **not** R371/C008/C074, **not** 200ep, and **not** B0-H6WEIGHT; they cannot be used to claim historical causal localization for R371/C008/C074. They do prove R359's capture path works and could, if separately authorized, validate offline 2×2 evaluator mechanics without training.

## Smallest diagnostic-only run recommendation (requires separate Brain authorization)
- Single diagnostic run on **R371 P3** (paired archived matrices exist; best first target), seed 0 first, 200ep, no algorithm change.
- Default-off boundary instrumentation gated by an explicit env var (e.g. `GLIA_R359_STATE_DIR` set only for this diagnostic), changing **no** training arithmetic, RNG consumption, data order, or official evaluation.
- Save at **every task boundary including the final task**: post-backbone feature checkpoint `F_t` (`backbone.pt`), complete pre/post Gaussian/readout states (`pre_state.pt`, `post_state.pt` with means/covs/covs_inverted/class_ca_states/offsets/class_counts/readout config), deterministic task-t test indices or reconstruction metadata + dataset/preprocessing identity, APG inference state only if the actual eval graph consumes it, and a state manifest with sizes/timestamps/SHA-256/source+config identity.
- Then run the taskbook's 2×2 factorial on P3 T11–T19 (F_t/R_t, F_T/R_t, F_t/R_T, F_T/R_T) with cell-00/cell-11 reproduction checks before interpreting feature/readout main effects and interaction. No multiple diagnostic candidates or algorithm sweep without separate Brain decision.
