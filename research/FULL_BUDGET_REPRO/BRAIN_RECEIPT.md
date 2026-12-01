# R1-FULL 任务回执（Executor → Brain）

- 日期：2026-12-01
- 任务：Official 与 T05 的 full-budget 5-seed 配对实验；每完成一个 seed 汇报，全部完成后汇总并出图。
- 状态：**COMPLETE**
- 分支：`full-budget-repro-v1`
- 结果根：`/data/hxz/official_repro/full_budget_repro_v1`
- 验收：Official 5/5、T05 5/5；每个 run 55/55 点有效；`summary.json` 已最终写入。

## 1. 回执摘要

任务已完成，没有遗留运行中的 full-budget seed。最终结论是：

**T05 提高了增量准确率和最终平均准确率，但显著牺牲最早任务保留；它不是全面优于 Official。**

## 2. 最终数值（5 seeds）

| 方法 | `A_inc` | `A_last` | `Forget` | `cur9` | `task0` |
|---|---:|---:|---:|---:|---:|
| Official | 64.464 | 52.066 | 16.431 | 60.680 | 58.820 |
| T05 | 66.044 | 52.920 | 19.842 | 62.860 | 39.920 |
| **Δ（T05−Official）** | **+1.580** | **+0.854** | **+3.411（更差）** | **+2.180** | **−18.900** |

5 个配对 seed 的 `task0` 差分别为 `−18.9 / −17.7 / −17.3 / −19.6 / −21.0`，方向完全一致。

## 3. 关键发现

1. **收益与代价同时存在**：`A_inc +1.58`、`cur9 +2.18`，但 `Forget +3.41`、`task0 −18.90`。
2. **差距集中在最早任务**：T05 在 task0、task1 低于 Official，task3–task9 反而更高；不是全局退化，而是“早期保留换后程塑性”。
3. **`A_last` 增益不稳健**：5 seed 中 4 个为正，s4 为 `−0.09`；不能把 T05 说成稳定提高最终平均准确率。
4. **s4 已完成**：`A_inc 65.981 / A_last 52.600 / Forget 20.033 / cur9 61.700 / task0 38.800`；同 seed 的 `task0` 比 Official 低 21.0。

## 4. 协议与偏差

- 未修改 `src/`、算法、数据、seed、epoch 或训练参数。
- 仅两处非核心工程适配：launcher 续行符修复（`f65393b`）、Git 2.18 分支检测兼容（`989ebd3`）。
- 当前 Official 配置是 `lambda_cycle=2`，不是论文默认 `lambda_cycle=1`。因此本结果不能直接当作论文 Table 1 的精确复现，也不能直接宣称超过论文官方。
- T05 是两段式 `lambda_bi` + LEBT/APG 的耦合配置；不能把差异单独归因于 APG 或 LEBT。
- 本回执只覆盖 full-budget；10ep 机制迭代不在本次执行范围内。

## 5. 请 Brain 裁决

1. 是否把当前 Official 5-seed 正式标记为 **`λ_cyc=2` 变体**，并另排 `λ_cyc=1` 的 Official 5-seed 作为论文主表口径。
2. 是否接受“T05 是早期保留换后程塑性的交换”这一结论，并把下一步机制目标限定为 **task0/task1 保留**，而不是继续全局加蒸馏或扩 APG 网格。
3. 若要做机制筛选，是否先用 30ep 三 seed 作为代理；10ep 的 task0 gap 很可能落在噪声内，不能直接外推到 200ep。

## 6. 产物

- `research/FULL_BUDGET_REPRO/RESULTS.md`：完整结果、逐 seed、逐任务和口径说明。
- `research/FULL_BUDGET_REPRO/summary.json`：机器可读汇总。
- `research/FULL_BUDGET_REPRO/plots/full_budget_curves_final_5seed_20261201.png`：最终 5-seed 曲线图。
- `research/FULL_BUDGET_REPRO/plots/full_budget_curves_data.json`：绘图数据。
- `scripts/full_budget/plot_full_budget_curves.py`：复现脚本。
