# FSCCL-20 结果：10ep 筛选与 30ep gate

日期：2026-12-06  
协议：CIFAR-100，10-task class-incremental，exemplar-free，official test readout，train-val。  
代码：`fsccl20` worktree，commit `7ceec0a`。10ep 为 20 臂 × seed 0/1；30ep 为 R01/R19/R00Fixed × seed 0/1/2。

## 结论

**没有机制通过 30ep gate，因此没有启动 200ep。**  
本轮不是“200ep 尚未跑”，而是按预注册协议，10ep 的两个边界候选在 30ep 被 fixed-action control 与任务级门限共同拒绝。

核心原因：

1. 10ep 的提升主要来自 task0 即启用 LEBT/APG 与 center distill 预算。`R00Fixed` 固定动作已经达到 `A_last 19.50`。
2. 10ep 只有 `R19`（19.92）和 `R01`（19.78）稳定高于 fixed control；但进入 30ep 后，两者都没有超过 `R00Fixed`。
3. 30ep 任务级 gate 未通过：R19 在 task4/task5 低于官方 BiCyC，R01 在 task0/task4/task5 低于 BiCyC；两者 Forget 均高于 BiCyC。

## 10ep 筛选（2-seed mean）

| Arm | A_inc | A_last | Forget | action std | 结论 |
|---|---:|---:|---:|---:|---|
| R19 Eligibility | 28.20 | **19.92** | 8.61 | 0.018 | 进入 30ep |
| R01 Self-Imitation | 28.48 | **19.78** | 9.29 | 0.031 | 进入 30ep |
| R02 Residual | 28.02 | 19.65 | 8.86 | 0.013 | Reject |
| R13 Optimizer-Memory | 28.59 | 19.63 | 9.22 | 0.004 | Reject（近固定动作） |
| R06 Consequence | 28.19 | 19.56 | 9.07 | 0.075 | Reject |
| R07 Delayed Credit | 27.80 | 19.54 | 8.48 | 0.014 | Reject |
| R09 Bandit | 28.15 | 19.53 | 9.10 | 0.087 | Reject |
| R08 Critic | 28.21 | 19.52 | 9.13 | 0.085 | Reject |
| R03 Recurrent | 28.24 | 19.51 | 9.04 | 0.013 | Reject |
| R11 / R14 / R16 / R17 | 28.14 | 19.50 | 9.17 | ~0.000 | Reject（固定动作） |
| R18 Transfer | 27.86 | 19.48 | 8.89 | 0.056 | Reject |
| R05 Retrieval | 27.85 | 19.42 | 8.79 | 0.051 | Reject |
| R12 Layerwise-proxy | 27.91 | 19.42 | 8.82 | 0.004 | Reject |
| R20 Unified | 27.94 | 19.39 | 8.94 | 0.050 | Reject（seed 翻转） |
| R04 Fast-Slow | 28.04 | 19.36 | 9.04 | 0.010 | Reject |
| R10 Optimizer-Residual | 27.90 | 19.36 | 8.84 | 0.004 | Reject |
| R15 Drift Predictor | 27.89 | 19.33 | 8.83 | 0.004 | Reject |
| **R00Fixed** | **28.14** | **19.50** | **9.17** | **0.000** | 因果对照 |
| B0 BiCyc | 27.07 | 17.29 | 9.81 | - | 官方基线 |
| H6 | 28.02 | 19.39 | 9.02 | - | 强参考 |

说明：R00Fixed 为 2-seed（19.24、19.76），与 R01 的 2-seed 均值几乎相同；R19 的 +0.42 点优势不足以在 30ep 延续。

## 30ep gate（3-seed mean）

| Method | A_inc | A_last | Forget | 结论 |
|---|---:|---:|---:|---|
| BiCyc B0 | 42.30 | 33.46 | 8.87 | 官方基线 |
| H6 | 43.58 | 35.11 | 8.96 | 强参考 |
| R00Fixed | **43.88** | **34.90** | 9.65 | fixed-action 对照 |
| R01 | 43.62 | 34.77 | 9.81 | 低于 fixed；task0/4/5 低于 B0 |
| R19 | 43.78 | 34.85 | 9.58 | 低于 fixed；task4/5 低于 B0，Forget 更差 |

### 30ep 每任务 final accuracy（3-seed mean）

| Task | B0 | H6 | R00Fixed | R01 | R19 |
|---|---:|---:|---:|---:|---:|
| 0 | 52.30 | 52.97 | 52.43 | 51.00 | 52.67 |
| 1 | 21.30 | 23.90 | 23.03 | 21.83 | 23.60 |
| 2 | 32.17 | 32.97 | 31.63 | 32.70 | 32.47 |
| 3 | 23.07 | 24.40 | 26.17 | 25.50 | 25.13 |
| 4 | 45.20 | 45.63 | 44.30 | 44.17 | 44.00 |
| 5 | 25.73 | 26.40 | 25.70 | 24.90 | 25.13 |
| 6 | 38.63 | 39.87 | 40.13 | 41.30 | 40.97 |
| 7 | 32.33 | 33.40 | 35.67 | 35.73 | 36.10 |
| 8 | 35.27 | 38.47 | 39.30 | 39.83 | 38.20 |
| 9 | 28.60 | 33.10 | 30.67 | 30.70 | 30.23 |

R19 相对 B0 的负向 cell：task4 `-1.20`、task5 `-0.60`。  
R01 相对 B0 的负向 cell：task0 `-1.30`、task4 `-1.03`、task5 `-0.83`。

## 机制判断

- `R19` 的 10ep 信号在 30ep 未转化为长期优势；其 A_last 低于 fixed control，且任务级和 Forget 均未过 gate。
- `R01` 同样低于 fixed control；task0 的退化尤其明显。
- `R00Fixed` 在 30ep 与 H6 的 A_last 仅差约 0.21 点，说明本轮候选的性能主要来自提前启用 H6 控制路径，而不是状态学习。
- 因此本轮不能声称任何 FSCCL 机制成立；200ep 不应启动。

## 运行规模

- 10ep：20 臂 × 2 seeds = 40 runs，全部完成。
- 30ep：R01/R19/R00Fixed × 3 seeds = 9 runs，全部完成。
- 200ep：条件未触发，0 runs。

## 产物

- 可视化：`fsccl20_stage_summary.png`
- 原始汇总：`runs_fsccl20/10ep_v2/summary.json`、`runs_fsccl20/30ep/{R01,R19,R00}/s{0,1,2}`
