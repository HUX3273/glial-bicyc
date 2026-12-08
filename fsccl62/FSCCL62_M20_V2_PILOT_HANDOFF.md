# FSCCL-62 / M20 v2 — 10ep 4-run 试点交接

- 执行者：Executor（仅部署、运行、监控、汇总；未改机制、H6_eff、阈值或 pinned 代码）
- 授权 SHA：`4fd15df1497327250916d070883f77e030790ae1`（开发分支 `fsccl62-target-conditioned-transfer`，Draft PR #1）
- 干净 checkout：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-fsccl62`
- Run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl62/stage2_10ep_authoritative_fsccl62_m20_20261208`
- Baseline：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/h6_eff_10ep_baseline.json`
- 脚本：`fsccl62/run_m20_pilot.sh`，exit 0，状态记录 `FSCCL62_M20_PILOT_DONE ... COMMIT=4fd15df`

## 1. 总裁决

- 聚合状态：`COMPLETE`
- **selector Keep = []，pass=false**
- 拒绝原因：seed 1 的 `forget_worse_than_counterfactual`；seed 0 的反事实通过。
- 4/4 run `COMPLETED`，0 失败。

## 2. 关键核对项

| 项目 | 结果 |
|---|---|
| `state_conditioned` 进入 summary | **True**（2 个候选、2 个对照均为 true） |
| 配对身份 / paired record | 2/2 `identity_matches_candidate=true`、`paired_run_record_verified=true` |
| `bank_multiset_match` | 2/2 true |
| `sequence_changed` | 2/2 true |
| `dose_valid` | 2/2 true |
| `intervention_fraction_gap` | 2/2 = 0.0000 |
| `mean_step_l1_gap` | 4.3e-19 / 6.9e-18（≈0） |
| 基础指标门 | ok（A_last 19.370 ≥ 19.395−0.30；A_inc 27.755 ≥ 28.015−0.30；Forget 8.385 ≤ 8.620+0.50） |
| fixed-base 行为差异 | 0.001876 > 1e-6 |
| 候选 vs SHUF（seed0） | A_last 19.49 vs 17.90；A_inc 27.79 vs 27.01；Forget 8.30 vs 9.11 |
| 候选 vs SHUF（seed1） | A_last 19.25 vs 18.98；A_inc 27.72 vs 27.06；Forget **8.47 vs 8.08**（遗忘更差） |
| 逐任务均值相对 H6 最差差距 | **−2.05pp**（task7，低于 −1.0pp 门；selector 因反事实短路未记录该项） |

## 3. 迁移路径运行时证据（来自 runtime_identity hook 计数）

| Run | 相关 hook 计数 |
|---|---|
| M20 v2 s0 | `cross_state_transfer_cold_start=1`、`cross_state_source_policy_exploration=77`、`cross_state_transfer_rejected_target_evidence=2152`、`sampled_parameter_update=2230` |
| M20 v2 s1 | `cross_state_transfer_cold_start=1`、`cross_state_source_policy_exploration=90`、`cross_state_transfer_rejected_target_evidence=2139`、`sampled_parameter_update=2230` |
| SHUF s0/s1 | 无 cross_state hook；`shuffle_replay=2230` |

说明：两个候选均真实进入目标后果验证路径，绝大多数步骤（约 96%）因目标证据不足拒绝迁移并回到 H6_eff；这不等于迁移已被证明有益。Executor 不解释机制因果，交回给 Brain 独立分析。

## 4. 交付物

- `aggregation/R61-M20.json`、`aggregation/R61-M20.stdout`
- `logs/candidate_s0.log`、`logs/candidate_s1.log`、`logs/shuf_s0.log`、`logs/shuf_s1.log`
- `per_task_matrix.json`（4 个 run 的 10×10 矩阵、mean_final、forget_task、身份与 hook 计数）
- `status.txt`、`ENVIRONMENT_NOTE.json`
- 原始 run 目录与 `acc_tag-*.txt` 仍在服务器 run root，未删除、未覆盖。

## 5. 执行边界

- 未启动 30ep / 200ep。
- 未修改 H6_eff、M01–M19、官方评价指标、selector 阈值或任何机制代码。
- 首次启动因 `LD_LIBRARY_PATH` 未预置触发 GLIBCXX 错误，现场已归档到同级 `..._20261208_GLIBCXX_FAILED`；正式 4-run 批次使用修正后的仓库外 Python 包装器，仅设置环境变量，不改 pinned 代码。
- GPU1/3 使用；GPU2 外部占用，GPU0 未使用。
