# FSCCL-61 Stage 2A（SHUF 重放修复后）— 10ep 正式实验结果

- 日期：2026-12-07
- 执行者：Executor（仅部署、运行、监控、汇总；未改机制、H6_eff、阈值或 pinned 代码）
- 授权 SHA：`2eb2d71fb006dc0f85043fc6401d7b2ef7390719`
- 干净 checkout：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-replayfix`
- Run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_replayfix_2eb2d71f`
- Baseline：`stage1c/h6_eff_10ep_baseline.json`（A_last=19.395、A_inc=28.015、Forget=8.620）
- 数据：`stage2a_replayfix_results.json`

## 1. 总裁决

**20 个 arm 全部 10ep 裁决完成，selector Keep = []（空）。**

与上一轮不同，这一轮的反事实对照已经有效：40/40 对通过剂量保留验证。因此 Keep=[] 不再是反事实实现错误导致的无效结果；它表示在当前 10ep 严格门下，没有机制同时满足基础指标、状态条件化增量、逐任务约束和 fixed-base 行为差异等全部条件。Keep=0 是协议允许的合法结果。

## 2. 运行与配对完整性

| 项目 | 结果 |
|---|---|
| 计划 / 实际 run | 80 / 80 |
| `COMPLETED` | 80 |
| `failure.json` | 0 |
| 聚合完成 | 20/20 arm，全部 `PASS` |
| launcher 标记 | `STAGE2_DONE ... COMMIT=2eb2d71...` |
| 配对记录核验 | 40/40 |
| Candidate / SHUF 身份匹配 | 40/40 |
| `bank_multiset_match=true` | **40/40** |
| `sequence_changed=true` | **40/40** |
| `intervention_fraction_gap > 0.02` | 0/40（实测 max=0.0000） |
| `mean_step_l1_gap > 0.02` | 0/40（实测 max=0.0000） |

结论：修复确实使 SHUF 成为“相同动作多重集、不同状态—动作配对”的有效反事实；上一轮系统性的 `bank_multiset_match=false` 已消失。

## 3. 20 个机制的 10ep 结果

| Arm | A_last | A_inc | Forget | 基础指标 | 反事实（seed0 / seed1） | Keep |
|---|---:|---:|---:|---|---|---|
| M01 | 19.665 | 28.020 | 8.355 | ok | forget_worse / ok | [] |
| M02 | 18.795 | 27.155 | 8.360 | A_last | — | [] |
| M03 | 19.400 | 27.975 | 8.575 | ok | ok / A_last_not_above | [] |
| M04 | 19.190 | 28.040 | 8.850 | ok | A_last_not_above / A_last_not_above | [] |
| M05 | 18.950 | 27.570 | 8.620 | A_last | — | [] |
| M06 | 18.995 | 27.550 | 8.555 | A_last | — | [] |
| M07 | 19.165 | 27.435 | 8.270 | A_inc | — | [] |
| M08 | 18.870 | 27.560 | 8.690 | A_last | — | [] |
| M09 | 19.360 | 27.980 | 8.620 | ok | ok / forget_worse | [] |
| M10 | 19.370 | 27.975 | 8.605 | ok | A_last_not_above / forget_worse | [] |
| M11 | 19.380 | 27.985 | 8.605 | ok | A_last_not_above / A_last_not_above | [] |
| M12 | 18.995 | 27.515 | 8.520 | A_last | — | [] |
| M13 | 19.225 | 27.780 | 8.555 | ok | ok / forget_worse | [] |
| M14 | 19.055 | 27.535 | 8.480 | A_last | — | [] |
| M15 | 19.050 | 28.100 | 9.050 | A_last | — | [] |
| M16 | 19.175 | 28.130 | 8.955 | ok | forget_worse / ok | [] |
| M17 | 19.235 | 28.040 | 8.805 | ok | A_last_not_above / ok | [] |
| M18 | 18.945 | 27.610 | 8.665 | A_last | — | [] |
| M19 | 19.315 | 28.015 | 8.700 | ok | forget_worse / A_last_not_above | [] |
| M20 | 19.280 | 27.720 | 8.440 | ok | ok / ok | [] |

## 4. 结果解读

- 9 个机制未过基础指标门：M02、M05、M06、M07、M08、M12、M14、M15、M18。
- 11 个机制过了基础指标门，但反事实对照未全部通过：
  - 两个 seed 都通过反事实：仅 M20；
  - 一个 seed 通过：M01、M03、M09、M13、M16、M17；
  - 两个 seed 都未通过：M04、M10、M11、M19。
- M20 是唯一 40/40 剂量有效且两个 seed 都超过对应 SHUF 的机制，但因逐任务均值相对 H6_eff 的最差差距为 **−1.8pp**（低于 −1.0pp 门）被拒。
- 所有候选在反事实或基础指标阶段已被拒，selector 未进入 fixed-base 行为差异检查，因此该字段均未记录；这是 fail-closed 的正常短路，不是证据缺失。

## 5. 边界与证据

- 未启动 30ep / 200ep。
- 未修改 H6_eff、20 项权威定义、selector/aggregator 阈值或 bank hash 算法。
- 旧 `stage2_10ep_authoritative_20261207` 批次保持归档，不参与本轮聚合。
- 本轮 GPU2 因外部用户占用未使用；GPU0 因上一轮 CUDA 非法指令未使用；实际使用 GPU1/3/4/5/6/7。仅调度层调整，pinned 代码未改。
- 完整证据在 run root：`aggregation/*.json`、`_queue/worker_*.log`、`SCHEDULING_ADJUSTMENT.json`、`_queue/DONE`。
