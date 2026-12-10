# H6-RAS v1 — 30ep 跨协议验证结果

日期：2026-12-11  
代码：`h6-generalization-v2` @ `0f12790b61cbe3d7915821dc69afac4500d07773`  
训练根：`/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_20261211`

## 裁决

**H6-RAS v1 的机制已经真实生效，但没有达到跨协议目标；本轮不晋级到 200ep，也不启动 autoresearch。**

三个指标相对官方 BiCyc 30ep 控制的结果是：\(A_{last}\) 和 \(A_{inc}\) 在四个协议上全部更高，但 \(F_{last}\) 在四个协议上全部更差。相对 H6，RAS 的准确率略低、遗忘略低，效应量小于 seed 间波动，且在 P0/P2/P3 上不一致。它没有解决“同一 H6 方法跨协议同时改善三指标”的问题。

因此下一轮不应继续单独放大 \(L_{bi}\) 的任务乘数。应回到 H6 已有的 APG old-class projection，按真实 old/new 类别比例重分配投影预算，或做 \(L_{bi}\) 与 APG 的联合比例调度；仍不新增网络、损失、replay 或控制器。

## 1. 实验矩阵与身份

| 项目 | 内容 |
|---|---|
| 候选 | H6-RAS v1，12 run：P0/P1/P2/P3 × seeds 0/1/2 |
| 预算 | 30ep/task，batch 256，官方 BiCyc train-val |
| P0 控制 | 3 个同 commit H6 run（`0f12790`） |
| P1/P2/P3 H6/B0 控制 | 复用 Stage2 `ee9a32b` 的 18 个已审计 30ep run |
| P0 B0 控制 | 官方 30ep 历史控制，repo `73c9717`，dirty=false |
| 候选 profile | `H6_GENERALIZATION/profiles/h6_ras_v1.json`，SHA256 `5a257078...` |
| 候选 env | `SCHEDULE=old_new_log_v1`，`REFERENCE_RATIO=5.0`，`ALPHA=0.35`，`MAX_SCALE=1.5` |
| 运行身份 | 12/12 candidate `COMPLETED`，commit `0f12790`，`task_proj=0`，candidate env 完整 |
| 完整性审计 | `ok=true`，12 candidates + 3 controls，0 error |

P0/P1/P2 的 `run_config_hash` 为 `b38bfc2eb8df...`，P3 为 `8e29860aa6a8...`。所有候选的数据身份均为官方 CIFAR-100 train/test，MD5 与历史审计一致。

## 2. 主结果（3 seeds，mean ± std）

| 协议 | H6-RAS \(A_{last}\) | H6-RAS \(A_{inc}\) | H6-RAS \(F_{last}\) | 旧任务遗忘 |
|---|---:|---:|---:|---:|
| P0 原始 T10 | 36.46 ± 0.21 | 46.47 ± 0.52 | 10.01 ± 0.37 | F9 11.13 ± 0.41 |
| P1 置换 T10 | 35.77 ± 0.50 | 45.56 ± 0.10 | 9.79 ± 0.44 | F9 10.88 ± 0.48 |
| P2 置换 T10 | 33.78 ± 0.94 | 44.66 ± 0.69 | 10.88 ± 0.28 | F9 12.09 ± 0.32 |
| P3 原始 T20 | 21.90 ± 0.68 | 34.38 ± 0.87 | 12.49 ± 0.31 | F19 13.14 ± 0.32 |

对照均值：

| 协议 | H6 \(A_{last}\) / \(A_{inc}\) / \(F_{last}\) | 官方 B0 \(A_{last}\) / \(A_{inc}\) / \(F_{last}\) |
|---|---|---|
| P0 | 36.48 / 46.52 / 10.04 | 33.46 / 42.30 / 8.84 |
| P1 | 35.79 / 45.65 / 9.86 | 32.41 / 41.76 / 9.35 |
| P2 | 33.89 / 44.78 / 10.89 | 30.85 / 41.02 / 10.17 |
| P3 | 22.16 / 34.71 / 12.56 | 19.19 / 29.65 / 10.46 |

## 3. 配对差异

相对官方 B0（candidate − B0）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | 三指标同时更好 |
|---|---:|---:|---:|---|
| P0 | +3.00 | +4.17 | **+1.17** | 否 |
| P1 | +3.36 | +3.80 | **+0.44** | 否 |
| P2 | +2.93 | +3.64 | **+0.71** | 否 |
| P3 | +2.71 | +4.73 | **+2.02** | 否 |

准确率三项在 3/3 seeds 上全部更高；\(F_{last}\) 在 3/3 seeds 上全部更差。目标要求 \(F_{last}\) 更低，本轮没有做到。

相对 H6（candidate − H6）：

| 协议 | \(\Delta A_{last}\) | \(\Delta A_{inc}\) | \(\Delta F_{last}\) | \(F_{last}\) 改善 seeds |
|---|---:|---:|---:|---:|
| P0 | −0.02 | −0.05 | −0.03 | 2/3 |
| P1 | −0.02 | −0.09 | −0.07 | 2/3 |
| P2 | −0.11 | −0.12 | −0.00 | 2/3 |
| P3 | −0.26 | −0.33 | −0.07 | 2/3 |

RAS 没有稳定超过 H6：准确率均值全部略低，遗忘均值略低，但差异都在 0.3pp 以内，且只有 2/3 seeds 的 \(F_{last}\) 改善。P0 的差异接近 0，符合“T10 只有最后四个任务被放大”的预期。

## 4. 调度是否真正进入训练

12/12 候选的 `audit/appr_policy/h6_retention_schedule.json` 均 `complete=true`，记录数与协议任务数一致：

- T10：`1.0 × 6`，随后 `1.0638, 1.1178, 1.1645, 1.2057`
- T20：在 T10 形状上继续到 `1.2426, 1.2760, 1.3064, 1.3344, 1.3604, 1.3845, 1.4071, 1.4283, 1.4483, 1.4673`

任务边界由真实 incoming class count 补齐；T20 使用 5 类任务边界，没有假定 10 类。`task_offsets_observed` 在 T10 为 `[0,10,...,100]`，T20 为 `[0,5,...,100]`。

训练日志也显示乘数进入了 \(L_{bi}\)：P0 最后一个任务 epoch 29 的 `kd=2.1068`，同 seed 的 H6 控制为 `1.8064`，比值约 1.17，与 `1.2057` 的最终乘数一致（`kd` 还含其他项，因此不是精确等比例）。

## 5. 工程修复与预检

原始 `7d8e683` 上，12 个候选在 task 0 立即 fail-closed：

```text
RuntimeError: H6-RAS expected task_offset prefix through task 0; got [0]
```

根因是 `bicyc.py` 在 `train_loop` 内才 append 当前任务的结束边界，而 `pre_train_process` 早于 `train_loop`；task 0 的 live prefix 只有 `[0]`，不是 `[0,10]`。RAS 原检查要求 `len(offsets)=t+2`，是边界长度 off-by-one，不是公式或环境错误。

修复提交 `0f12790`：在 `bicyc_lebt_apg.py` 中新增 `build_observed_task_offsets(prefix, incoming_classes)`，用当前任务真实类别数补齐当前边界；检查改为 `len(prefix)=t+1`。调度公式、H6 参数、官方 `bicyc.py` 均未改动。

修复后：

- 单元测试 48/48 通过：H6-RAS 9/9、TCR 投影 6/6、Stage2R-R1 33/33。
- 3 个 P0 H6 控制在 `0f12790` 重跑，指标与 `7d8e683` 控制逐 seed 完全一致：s0 `36.20/46.00/9.80`、s1 `36.63/47.15/10.52`、s2 `36.60/46.41/9.81`。H6 基线路径未被修复影响。
- 15/15 正式 run 完成；审计 12/12 candidate + 3/3 control，0 error。

## 6. 逐任务观察

P3 是最能检验“后期旧任务约束”的协议：

- P3 s0/s1 的均值 \(F_{last}\) 确实下降（−0.18 / −0.16），但 \(A_{last}\) 同时下降（−0.22 / −0.08）。
- P3 s2 的 \(F_{last}\) 反而变差（+0.13），\(A_{last}\) 下降 0.48。
- 逐任务最终准确率差（RAS − H6）在 P3 后期任务为负：task 12 −1.20、task 13 −1.20、task 15 −0.93、task 16 −0.93、task 17 −1.27、task 19 −0.60。RAS 并没有保住后期任务，反而压低了部分后期任务的最终准确率。
- task 0 的最终准确率差也为负（−0.60），说明更强的双向蒸馏没有保护最早任务。

这与“旧/新比例越大，越需要更强 \(L_{bi}\)”的假设不一致。一个合理解释是：RAS 只放大了 H6 已有的 \(L_{bi}\)，而 H6 的稳定性主要由 APG 的 old-class projection 决定；单独增加蒸馏预算不足以改变投影子空间的容量分配，反而可能压缩可塑性。

## 7. 结论

1. H6-RAS v1 是**机制有效但性能不足**：调度完整执行，训练损失确实改变，但没有形成稳定的三指标改善。
2. 不能把“遗忘略降、准确率也略降”的结果描述为成功；相对官方 BiCyc，四个协议的 \(F_{last}\) 全部更差。
3. 不启动 200ep，不启动 20 轮 autoresearch，不扩展 TinyImageNet/ImageNet-100/CUB。
4. 保留 H6 为唯一基座。下一轮只改 H6 已有的 APG old-class projection：用同样的真实 old/new 比例重分配投影预算，或与 \(L_{bi}\) 做联合调度；不新增模块，不复活 TCR。
5. 下一轮仍先做 P0–P3 × seeds 0/1/2 的 30ep 验证，不直接进入 200ep。

## 8. 产物

- `aggregate.json`：15 run 的聚合、配对差异、逐任务向量、调度记录
- `runs.csv`：36 行明细（12 candidate + 12 H6 + 12 B0）
- `audit_ras_20261211.json`：12 candidate + 3 control 的 fail-closed 审计结果
- `SHA256SUMS`：本目录文件校验
- 服务器训练根：`/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_ras_v1_20261211`
- GitHub：`h6-generalization-v2` @ `0f12790`
