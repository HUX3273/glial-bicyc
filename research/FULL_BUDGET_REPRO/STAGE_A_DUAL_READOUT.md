# R1-FULL 阶段 A：双读出因果诊断报告

- 日期：2026-12-02
- 执行者：Executor
- 诊断分支：`r1full-dualreadout`
- 代码根：`/data/hxz/official_repro/BiCyc_full_budget_r1f_diag`
- 结果根：`/data/hxz/official_repro/r1full_stageA_dual_v2`
- 协议：CIFAR-100 10×10，ResNet-18，30 epoch/task，batch 256，seed 0；Official 与 T05 使用同一数据根、同一测试集、同一预算。
- 源码 hash：`main_incremental.py` = `6f84e83db726b18963d148fc3646bd9880b8fd5960c5da78e41f81cc6e1e048d`；`bicyc_lebt.py` = `6a5b513d04b9667ce3daaccef6f0fcbd00b9a69a7bd83ee3c8dca9baf1af3379`。

## 1. 目的

R1-FULL 的 200ep 结果中，T05 的 task0 比 Official 低 18.9 pt。该数字来自 full-budget runner 读取的 `acc_tag`，而 `bicyc_lebt.py::eval()` 在 LEBT active 时返回 raw-gate readout，Official readout 只保存在内存 `_official_history`。因此不能直接把 18.9 pt 全部归因于训练遗忘。

本诊断在同一模型状态、同一测试样本、同一类别集合上同时计算两套 readout：

- **Official readout**：官方 BiCyC 的 Bayes/NCM 读出，作为统一比较口径。
- **raw-gate readout**：LEBT active 时 `eval()` 返回的原始读出，即 full-budget runner 实际读到的 `acc_tag`。

## 2. 主结果（30ep，seed 0）

| 口径 | A_inc | A_last | Forget | cur9 | task0 |
|---|---:|---:|---:|---:|---:|
| Official | 45.8971 | 33.12 | 9.5333 | 28.0 | 53.8 |
| T05 / Official readout | 49.0787 | 36.07 | 13.0889 | 31.1 | 48.0 |
| T05 / raw-gate | 49.9518 | 37.18 | 15.20 | 41.6 | 39.3 |

T05 相对 Official（同一 Official readout）：

- `A_inc +3.1816`
- `A_last +2.9500`
- `Forget +3.5556`（更差）
- `cur9 +3.1000`
- `task0 −5.8000`

T05 内部 raw-gate 相对 Official readout：

- `A_inc +0.8731`
- `A_last +1.1100`
- `Forget +2.1111`
- `cur9 +10.5000`
- `task0 −8.7000`

结论：raw-gate 系统性放大了 T05 的收益，也系统性放大了 task0 损失。统一到 Official readout 后，task0 仍为 −5.8，早期保留损失存在，但幅度小于 raw-gate 的 −14.5；full-budget 的 −18.9 不能直接外推到 30ep。

## 3. task0 / task1 逐边界曲线

### task0

| 边界 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Official | 84.3 | 78.6 | 74.5 | 70.7 | 66.2 | 62.9 | 60.0 | 58.3 | 56.9 | 53.8 |
| T05 Official | 84.3 | 74.6 | 70.6 | 64.7 | 57.6 | 54.6 | 50.6 | 51.9 | 47.9 | 48.0 |
| T05 raw | 84.3 | 74.6 | 70.6 | 64.7 | 57.6 | 51.2 | 47.6 | 45.3 | 43.6 | 39.3 |

关键点：

- task0 的损失在 **task4 已经出现**：T05 Official 57.6 vs Official 66.2，差 −8.6。
- task4→5（LEBT 启用）T05 Official 57.6→54.6，仅 −3.0；Official 同期 66.2→62.9，−3.3。**LEBT 启用没有给 Official readout 增加额外 task0 损失**。
- raw-gate 在 task5 追加 −3.4（54.6→51.2），随后继续放大到 39.3。

因此，30ep 下 task0 的主要损失发生在 **pre-LEBT 阶段**，不是 LEBT 起始点造成的新增崩塌；raw-gate 只是把这一损失进一步放大。

### task1

| 边界 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Official | 33.4 | 32.2 | 29.8 | 28.0 | 27.4 | 25.1 | 24.1 | 21.5 | 19.9 |
| T05 Official | 48.9 | 37.0 | 33.0 | 30.4 | 28.3 | 28.6 | 26.3 | 22.8 | 23.5 |
| T05 raw | 48.9 | 37.0 | 33.0 | 30.4 | 30.5 | 27.8 | 25.6 | 21.1 | 19.3 |

30ep 下 task1 的 Official readout **高于** Official（final 23.5 vs 19.9），没有复现 full-budget 的 task1 −5.6。`task1` 的 full-budget 损失不能由 30ep 诊断直接支持；需要 200ep 双读出才能确认。

## 4. 逐任务最终准确率与遗忘

最终准确率（task0–9）：

| 口径 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Official | 53.8 | 19.9 | 31.3 | 24.8 | 45.0 | 26.2 | 37.0 | 31.1 | 34.1 | 28.0 |
| T05 Official | 48.0 | 23.5 | 35.8 | 32.6 | 48.0 | 28.7 | 40.4 | 34.7 | 37.9 | 31.1 |
| T05 raw | 39.3 | 19.3 | 36.1 | 32.3 | 47.0 | 32.9 | 41.2 | 38.9 | 43.2 | 41.6 |

逐任务遗忘（task0–8，越大越差）：

| 口径 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Official | 30.5 | 13.5 | 12.2 | 9.5 | 6.6 | 6.9 | 4.1 | 2.5 | 0.0 |
| T05 Official | 36.3 | 25.4 | 19.7 | 12.3 | 9.5 | 7.0 | 4.2 | 3.4 | 0.0 |
| T05 raw | 45.0 | 29.6 | 19.4 | 12.6 | 10.5 | 9.2 | 7.5 | 3.0 | 0.0 |

T05 的 task1 遗忘绝对值更大，但因为它起点高（48.9），最终仍高于 Official；这不是“task1 保留更好”，而是“task1 初始可塑性更高”。

## 5. checkpoint 与可复现性

- T05：`checkpoints/DIAG30_T05_s0/checkpoint_task4.pt`、`task5.pt`、`task9.pt`，3/3 存在。
- Official：为补齐任务书要求，已在 `bicyc.py` 增加 env-gated `GLIA_OFFICIAL_CHECKPOINT_DIR`，仅做边界保存、不参与训练；Official 30ep 重跑结果写入 `r1full_stageA_official_ckpt`。
- Official checkpoint：`checkpoints/DIAG30_OFFICIAL_s0/checkpoint_task4.pt`、`task5.pt`、`task9.pt`，3/3 存在；文件大小分别为 46,536,903 / 46,867,143 / 48,188,103 bytes。
- 等价性：Official 重跑 55/55 点，`A_inc 45.8971 / A_last 33.12 / Forget 9.5333 / cur9 28.0 / task0 53.8`，与原 Official 逐位一致；`task0_curve` 与 `task1_curve` 也逐位一致。checkpoint 保存为纯 side effect。
- 源码 hash：`bicyc.py` = `e4dc5f7139647b633d1a29907be6932d666fc8bc8d3533e800c789779c7d260b`；`run_dual_readout.py` = `ba4f9dfa06d39c58967e3fba1e0c49d42d3886b1f4a098ce84c0986aff21852f`。
- 双读出记录：`dual_readout/DIAG30_T05_s0.jsonl` 共 80 条 eval，覆盖 55 个 `(train_task, eval_task)` 点；`metrics/dual_readout_metrics.json` 同时保存 `t05.raw_gate.matrix` 与 `t05.official_readout.matrix`。
- 训练未改：Official 与 T05 的 batch、lr、epoch、数据、增强、seed 均一致；T05 仅使用既有 LEBT/APG 机制。

## 6. Gate 结论

**Gate 通过，但目标应改写。**

- 统一 Official readout 后，task0 仍为 −5.8，早期保留损失真实存在，不是纯 readout 假象。
- 但损失在 task4 已出现，LEBT 启用只造成与 Official 同量级的正常衰减；因此 **把 Phase B 限定为 late D/A 方向性重分配，无法修复 task0 的主因**。
- 30ep 下 task1 没有损失；full-budget 的 task1 −5.6 需要 200ep 双读出复核，不能直接作为 30ep 机制筛选目标。
- Phase B 的 30ep D/A 初筛结果与此一致：44 个 seed0 run 中，task0 最好只从 −5.8 改善到 −4.8，Forget 最好从 +3.56 改善到 +2.87，没有任何候选同时达到 task0 接近 0 且三指标不低于 Official。

## 7. 限制

- 单 seed、30ep，不能作为 full-budget 性能结论。
- Official 与 T05 的 30ep 结果只覆盖一个 seed；task0 −5.8 的统计显著性未验证。
- Stage B 的 30ep 结果是单 seed 初筛；3-seed 验证与 200ep/5-seed 正式确认尚未完成。
- 本报告只解释 30ep 诊断；200ep 的 task0 −18.9 仍需 200ep 双读出复现后才能做最终归因。
