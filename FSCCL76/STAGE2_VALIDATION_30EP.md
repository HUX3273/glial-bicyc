# FSCCL-76 Stage 2 · 30ep Protocol Validation

**状态：** `PASS`（18/18 runs，0 failed）  
**日期：** 2026-12-10（UTC+8）  
**代码 HEAD（运行）：** `ee9a32b`（`FSCCL-76 accept official global-order dataset labels`）  
**文档提交：** 本报告所在仓库 HEAD  
**运行根：** `/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl76/stage2_validation30_20261210`

## 1. 执行范围

- P1：Permutation A，T=10，B0/H6 各 3 seeds（0/1/2）。
- P2：Permutation B，T=10，B0/H6 各 3 seeds（0/1/2）。
- P3：Canonical，T=20，B0/H6 各 3 seeds（0/1/2）。
- 共 18 runs；每 run 30ep/task；调度器状态 `COMPLETE`，`n_completed=18`，`n_failed=0`。
- 未启动 200ep。

## 2. 身份与审计

| 项目 | 结果 |
|---|---|
| B0 base hash | `72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2` |
| H6 P1/P2 base hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| H6 P3 phase20 hash | `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4` |
| class order SHA（P1/P2/P3） | `f6d9351e...` / `3fa848d6...` / `997a048a...`，与预注册一致 |
| 每 run task audit | 每 run 恰好 `2 × T` 条 pre/post；无非空 `errors` |
| H6 P3 task-risk projection | `task_proj=0.0`；`operator_calls=6230`；`operator_task_p_uses=0`；`branch_true=false`；`passed=true` |
| runtime effective config | H6 P1/P2 的 `03_post_policy` / `04_training_read` 均与 `2d93f81d...` 一致；H6 P3 均与 `a6b4d217...` 一致 |
| failure.json | 18 个 run 均不存在 |
| 结果复用 | 未复用历史 acc_tag；18 个 run 全部为本轮新跑 |

## 3. 30ep 三协议结果

均值为 3 seeds 的算术平均；括号内为 H6 − B0 配对差（同协议、同 seed）。

| 协议 | 方法 | A_last | A_inc | 遗忘指标 |
|---|---|---:|---:|---:|
| P1 T=10 | B0 | 32.41 | 41.76 | F9 10.39 |
| P1 T=10 | H6_eff | 35.79 | 45.65 | F9 10.96 |
| P1 配对差 | H6 − B0 | +3.38 | +3.89 | +0.57（更差） |
| P2 T=10 | B0 | 30.85 | 41.02 | F9 11.30 |
| P2 T=10 | H6_eff | 33.89 | 44.78 | F9 12.10 |
| P2 配对差 | H6 − B0 | +3.04 | +3.76 | +0.80（更差） |
| P3 T=20 | B0 | 19.19 | 29.65 | F20 10.46 |
| P3 T=20 | H6-EFF-PHASE20 | 22.16 | 34.71 | F20 12.56 |
| P3 配对差 | H6 − B0 | +2.97 | +5.06 | +2.09（更差） |

### 逐 seed 关键值

| 协议 | seed | B0 A_last / A_inc / F | H6 A_last / A_inc / F |
|---|---:|---|---|
| P1 | 0 | 31.81 / 41.49 / 10.76 | 35.04 / 45.52 / 11.64 |
| P1 | 1 | 32.36 / 41.78 / 10.47 | 36.17 / 45.75 / 10.64 |
| P1 | 2 | 33.06 / 42.01 / 9.94 | 36.16 / 45.68 / 10.58 |
| P2 | 0 | 29.69 / 40.60 / 12.12 | 32.77 / 44.01 / 12.49 |
| P2 | 1 | 31.34 / 41.03 / 10.77 | 34.50 / 45.05 / 11.72 |
| P2 | 2 | 31.52 / 41.43 / 11.01 | 34.40 / 45.27 / 12.08 |
| P3 | 0 | 19.09 / 30.04 / 10.95 | 22.79 / 35.76 / 12.97 |
| P3 | 1 | 19.58 / 30.21 / 10.63 | 21.99 / 34.33 / 12.34 |
| P3 | 2 | 18.90 / 28.71 / 9.81 | 21.69 / 34.05 / 12.36 |

## 4. P3 10ep smoke

| 方法 | A_last | A_inc | F20 | 状态 |
|---|---:|---:|---:|---|
| B0 | 7.06 | 19.13 | 12.07 | returncode 0，40 条 task audit，无 error |
| H6-EFF-PHASE20 | 8.39 | 22.67 | 14.28 | returncode 0，40 条 task audit，无 error；`task_proj_runtime.passed=true` |

## 5. 结论边界

- 协议验证通过：配置身份、T=10/T=20 类别索引、task boundary、prototype storage、`class_ca_states`、adapter 维度和 H6 P3 projection 禁用均通过运行期审计。
- 性能信号：H6 在三个协议的 A_last/A_inc 上均高于配对 B0；遗忘指标均更高（更差）。这不是“无条件泛化优势”，而是塑性—稳定性 trade-off。
- 本报告不替代 Brain 的 200ep 裁决；200ep 未启动，等待复核。
- 未修改 H6 核心数学、官方 BiCyc、类别排列和 FSCCL-74/75 历史证据。
