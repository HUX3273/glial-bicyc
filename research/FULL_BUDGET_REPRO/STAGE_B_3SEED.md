# R1-FULL 阶段 B：方向性 D/A 30ep/3-seed 验证回执

- 日期：2026-12-02
- 执行者：Executor
- 代码根：`/data/hxz/official_repro/BiCyc_stageB_trials`
- 分支 / HEAD：`r1full-dualreadout` / `fad8330`
- 结果根：`/data/hxz/official_repro/stageB_validate`
- 协议：CIFAR-100 10×10，ResNet-18，30 epoch/task，batch 256；seed 0/1/2；所有指标均取同一 **Official readout**；每次 eval 同时保存 raw-gate，但决策只用 Official readout。
- 代码 hash：`bicyc_lebt.py` = `2cd50c751919a8d8496b5b19d945d99b7dbf013d4b54cc727ba569ae56695908`；`bicyc_apg.py` = `40b0bf96e9bd5e7bc533e27c959329440c0f88ded3e779ae9f405da8e56f1b38`；`run_dual_readout.py` = `2711558a7982b927c234deeab783dd52ae45f16e06f2ae2f9c627054706bffac`。

## 1. 结论先行

**阶段 B 的 30ep/3-seed 验证已完成；没有任何候选达到进入 200ep/5-seed 的条件。**

- `candA`（late D=0.5 / A=1.5）：3-seed task0 gap 均值 **−5.83**，比 T05 baseline 的 −5.53 更差（配对 −0.30）；A_last 也低 0.08；只有 Forget 改善 0.44。**不进入下一预算。**
- `candB`（early D=1.25 / A=0.75，late D=0.75 / A=1.25）：3-seed task0 gap 均值 **−4.90**，比 baseline 改善 **+0.63**，且 3/3 seed 方向一致；Forget 改善 **−0.64**，3/3 seed 一致；A_inc、A_last 基本持平；cur9 低 0.53。**这是目前唯一有方向性一致信号的候选，但 task0 仍损失 4.9 pt，远未接近 0。**
- `pre-scale` 对照（只把 pre-LEBT task scales 设为 0.9，不加 D/A）在 3 个 seed 上与 baseline **逐位完全一致**，排除了 pre-scale 作为 candB 增益来源；candB 的差异应归因于 D/A 重分配。
- 因此**未启动 200ep/5-seed**。理由不是预算跳过，而是 30ep/3-seed 未通过“task0 接近 0 且 A_inc/A_last/Forget 不劣于 baseline”的晋级条件；且阶段 A 已证明 task0 主因在 pre-LEBT，继续只调 late D/A 不可能闭合 4.9 pt。

## 2. 3-seed 主表

所有 gap 均相对同一个 Official 30ep seed0 基线（`A_inc 45.8971 / A_last 33.12 / Forget 9.5333 / cur9 28.0 / task0 53.8`）。括号内为 3-seed 标准差。

| Arm | task0 | A_inc | A_last | Forget | cur9 | task0 gap | A_inc gap | A_last gap | Forget Δ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T05 baseline | 48.27 | 49.25 | 36.00 | 13.33 | 29.87 | −5.53 (0.64) | +3.35 (0.34) | +2.88 (0.29) | +3.79 (0.29) |
| candA | 47.97 | 49.25 | 35.92 | 12.89 | 29.53 | −5.83 (0.91) | +3.36 (0.37) | +2.80 (0.17) | +3.36 (0.39) |
| candB | **48.90** | 49.23 | 36.07 | **12.69** | 29.33 | **−4.90 (0.60)** | +3.33 (0.41) | +2.95 (0.23) | **+3.16 (0.45)** |
| control09 | 48.27 | 49.25 | 36.00 | 13.33 | 29.87 | −5.53 (0.64) | +3.35 (0.34) | +2.88 (0.29) | +3.79 (0.29) |

`control09` 与 baseline 三 seed 的每个指标逐位相同，说明 `GLIA_LEBT_LAMBDA_TASK_SCALES` 的 pre-LEBT 乘子在该实现中没有改变结果；candB 的增益不能由 pre-scale 解释。

## 3. 逐 seed task0 与配对差

| seed | baseline task0 gap | candA | candB | candB − baseline |
|---:|---:|---:|---:|---:|
| 0 | −5.80 | −4.80 | −5.50 | +0.30 |
| 1 | −4.80 | −6.50 | −4.30 | +0.50 |
| 2 | −6.00 | −6.20 | −4.90 | +1.10 |
| mean | −5.53 | −5.83 | −4.90 | **+0.63** |

candB 的 task0 改善在 3/3 seed 为正；配对均值 +0.63，配对 SD 0.42，95% CI 约 **[−0.40, +1.67]**，尚不能排除 0。candA 为 1 正 2 负，配对均值 −0.30，方向不一致。

candB 的 Forget 配对差为 −0.69 / −0.44 / −0.78，3/3 改善；A_inc 配对差为 −0.05 / +0.06 / −0.07，基本持平；A_last 为 −0.12 / +0.09 / +0.24，基本持平；cur9 为 −1.0 / −0.7 / +0.1，整体低 0.53。**candB 是“保留/遗忘改善、当前任务塑性略降”的交换，不是全面支配。**

## 4. 配置与激活审计

- candA：`GLIA_LAMBDA_D_LATE=0.5`，`GLIA_LAMBDA_A_LATE=1.5`；`stageB_w3/17d89c2`（seed0）+ `candA_s1`、`candA_s2`。
- candB：`GLIA_LAMBDA_D_EARLY=1.25`，`GLIA_LAMBDA_A_EARLY=0.75`，`GLIA_LAMBDA_D_LATE=0.75`，`GLIA_LAMBDA_A_LATE=1.25`；`stageB_w4/94cffee`（seed0）+ `candB_s1`、`candB_s2`。
- 预算控制：candA 的 late D+A = 0.5+1.5 = 2.0；candB 的 early D+A = 1.25+0.75 = 2.0，late D+A = 0.75+1.25 = 2.0。每个阶段的总双向传输预算均为 2.0，未扩大。
- control09：只设置 `GLIA_LEBT_LAMBDA_TASK_SCALES=0.9,...`，D/A 全为默认 1.0；3 seeds 结果与 baseline 逐位一致。
- 历史 44 个有 `trial_score` 的 seed0 run、51 个 args、7 个无 score；全部 seed0，不能替代 3-seed。历史中有多组 pre-scale-only 与 baseline 逐位相同，和 control09 的结论一致。
- candA 的 `candA_s2` 首次在 GPU0 于 task4 触发 `CUDA error: an illegal instruction was encountered`；该目录已改名为 `candA_s2_gpu0_illegal_instr` 保留，最终 `candA_s2` 是在 GPU1 上重跑完成的。GPU0 未再用于长任务；GPU4 未触碰。

## 5. 产物

- 3-seed 汇总：`/data/hxz/official_repro/stageB_validate/metrics/seed_summary.json`
- baseline：`/data/hxz/official_repro/r1full_stageA_dual_v2`、`stageB_validate/t05_s1`、`t05_s2`
- candA：`stageB_w3/17d89c2`、`stageB_validate/candA_s1`、`candA_s2`
- candB：`stageB_w4/94cffee`、`stageB_validate/candB_s1`、`candB_s2`
- control09：`stageB_validate/control09_s0/s1/s2`
- 每个 run 均含 `dual_readout/DIAG30_T05_s*.jsonl`（55/55 点）与 `metrics/trial_score.json`；candA/B 另含 `checkpoints/.../checkpoint_task4/5/9.pt`（由既有 `GLIA_CHECKPOINT_DIR` 产生）。

## 6. 对 Brain 的建议

1. **接受阶段 A 的修正**：task0 的早期保留损失在 pre-LEBT 已出现；LEBT 启用没有给 Official readout 增加额外损失。不要把 task0 主因归到 late D/A。
2. **candB 保留为方向性线索，不晋级**：+0.63 task0、−0.64 Forget 是真实但小的 30ep 信号；task0 仍 −4.9，且 95% CI 跨 0，不能支撑 200ep/5-seed 的正式确认。
3. **下一步优先级**：先做 pre-LEBT 的 30ep/3-seed 干预（例如在 task1–4 降低/改写旧任务蒸馏，或显式保护 task0 表示），而不是继续加大 late D/A。若 Brain 仍要 D/A 线，建议只做一个 **pre-scale=1.0、early D=1.25/A=0.75、late 不变** 的 3-seed 对照，排除 pre-scale 交互后再决定。
4. **200ep/5-seed 未启动**；若 Brain 裁决继续，需重新下发预算与候选定义，当前证据不支持直接开跑。

## 7. 限制

- 30ep 不能作为 full-budget 结论；3 seed 只能给出方向与方差，不能给显著性定论。
- task1 的 full-budget −5.6 在 30ep 未复现；200ep 双读出复核仍未做。
- candB 的 task0 改善与 cur9 下降同时出现，不能宣称“无代价保留提升”。
