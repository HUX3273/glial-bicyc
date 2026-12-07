# FSCCL-61 Stage 2A — 10ep 正式实验结果报告

- 日期：2026-12-07
- 执行者：Executor（仅部署、运行、监控、汇总；未改机制、H6_eff、阈值或 pinned 代码）
- 授权 SHA：`63ad6fb7d3f3949a496cf2ebf5a53fab52667e64`（clean checkout：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/glial-bicyc-stage2a`）
- Run root：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage2_10ep_authoritative_20261207`
- Baseline：`stage1c/h6_eff_10ep_baseline.json`（A_last=19.395、A_inc=28.015、Forget=8.620）
- 结果摘要数据：`stage2a_results.json`

## 1. 总裁决

**20 个 arm 全部 10ep 裁决完成，selector Keep = []（空）。** Keep=0 是授权协议允许的合法结果。

但这次 Keep=0 **不能直接解释为“20 个机制都没有科学增益”**：在 11 个通过基础指标的机制中，全部因为 State-shuffled 剂量检查失败（`bank_multiset_match=false`）被拒；另有 9 个在基础指标阶段被拒。剂量检查失败在全部 40 对配对中一致出现，属于需要 Brain 独立复核的系统性反事实实现问题，Executor 不修改 pinned 代码、不自行重判。

## 2. 运行完整性

| 项目 | 结果 |
|---|---|
| 计划 run | 80（20 机制 × seed 0/1 × 候选/SHUF） |
| 实际目录 | 80 |
| `COMPLETED` | 80 |
| 授权 root 内 `failure.json` | 0 |
| 聚合完成 | 20/20 arm |
| 配对 source | 每个 SHUF 均声明并核对真实候选 `actions.jsonl` |
| GPU0 | 首轮使用过，出现 3 次 CUDA illegal instruction，之后停用 |
| GPU2 | 外部用户占用，未使用 |

异常与恢复：
- GPU0 上 3 个 run 失败：`M02 s0`、`M08 s0`、`M19-SHUF s0`，错误均为 `RuntimeError: CUDA error: an illegal instruction was encountered`。
- 失败目录已移至 `_quarantine`（保留日志/checkpoint，未删除），因候选失败被跳过的 2 个 SHUF 一并补跑。
- 5 个缺失 run 在 GPU1/4/5/6/7 上以新 tag 重跑完成；pinned checkout 与 SHA 未改。
- 原 launcher 因当时聚合不完整写入 `_queue/FAILED`，作为历史保留；恢复后新增 `RECOVERY_AFTER_GPU0_FAILURES.json`。
- 聚合最初因环境缺少 `PYTHONPATH=src:fsccl61/pipeline` 而失败；补充该环境变量后重新生成 20 份聚合 JSON，不改任何脚本。

## 3. 20 个机制的 10ep 结果

| Arm | A_last | A_inc | Forget | 基础指标 | 反事实 | Keep |
|---|---:|---:|---:|---|---|---|
| M01 | 19.665 | 28.020 | 8.355 | ok | dose_invalid (s0/s1) | [] |
| M02 | 18.795 | 27.155 | 8.360 | A_last | — | [] |
| M03 | 19.400 | 27.975 | 8.575 | ok | dose_invalid (s0/s1) | [] |
| M04 | 19.190 | 28.040 | 8.850 | ok | dose_invalid (s0/s1) | [] |
| M05 | 18.950 | 27.570 | 8.620 | A_last | — | [] |
| M06 | 18.995 | 27.550 | 8.555 | A_last | — | [] |
| M07 | 19.165 | 27.435 | 8.270 | A_inc | — | [] |
| M08 | 18.870 | 27.560 | 8.690 | A_last | — | [] |
| M09 | 19.360 | 27.980 | 8.620 | ok | dose_invalid (s0/s1) | [] |
| M10 | 19.370 | 27.975 | 8.605 | ok | dose_invalid (s0/s1) | [] |
| M11 | 19.380 | 27.985 | 8.605 | ok | dose_invalid (s0/s1) | [] |
| M12 | 18.995 | 27.515 | 8.520 | A_last | — | [] |
| M13 | 19.225 | 27.780 | 8.555 | ok | dose_invalid (s0/s1) | [] |
| M14 | 19.055 | 27.535 | 8.480 | A_last | — | [] |
| M15 | 19.050 | 28.100 | 9.050 | A_last | — | [] |
| M16 | 19.175 | 28.130 | 8.955 | ok | dose_invalid (s0/s1) | [] |
| M17 | 19.235 | 28.040 | 8.805 | ok | dose_invalid (s0/s1) | [] |
| M18 | 18.945 | 27.610 | 8.665 | A_last | — | [] |
| M19 | 19.315 | 28.015 | 8.700 | ok | dose_invalid (s0/s1) | [] |
| M20 | 19.280 | 27.720 | 8.440 | ok | dose_invalid (s0/s1) | [] |

## 4. 需要 Brain 关注的系统性问题

- 所有 40 对配对中，`sequence_changed=true`（时序确实被打乱），但 `bank_multiset_match=false`，导致 `dose_valid=false`。
- M10 seed0/1 的 `intervention_fraction_gap=0.313`，M17 seed0=0.220、M20 seed1=0.213，M03/M08/M15 也有非零差距；其余多为 0 或极小。
- 也就是说，当前 SHUF 对照在“保留动作多重集/剂量”这一前置条件上没有通过聚合器校验。Selector 按设计 fail-closed 拒绝，行为正确；问题出在反事实运行路径或审计口径，而不是阈值。
- Executor 未修改任何 pinned 代码，也未以任何方式放宽检查、Top-K 或人工挑选。

## 5. 边界

- 未启动 30ep / 200ep。
- 未修改 H6_eff、20 项权威定义、10/30/200ep 阈值。
- 旧 R41–R60 批次继续 `INVALID_STAGE2_MAPPING`，未参与任何裁决。
- 完整证据在 run root：`aggregation/*.json`、`_queue/worker_*.log`、`_queue/*.exit`、`SCHEDULING_ADJUSTMENT.json`、`RECOVERY_AFTER_GPU0_FAILURES.json`，以及同级 `_quarantine/`。
