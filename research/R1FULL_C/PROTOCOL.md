# R1-FULL-C：早期方向性传输的独立因果检验

- 日期：2026-12-02
- 代码根：`/data/hxz/official_repro/BiCyc_stageB_trials`
- 分支：`r1full-dualreadout`
- 代码 HEAD：`fad83308bcd8b14aed2bba93036ed9a5574c5a18`
- 结果根：`/data/hxz/official_repro/r1fullC`
- 协议：CIFAR-100 10×10，ResNet-18，30 epoch/task，batch 256；seed 0/1/2；Official readout 决策；每次 eval 同时保存 raw-gate。
- 其他 T05 配置不变：`GLIA_LEBT_START_TASK=5`，`GLIA_LEBT_LAMBDA_TASK_SCALES=0.339×5,1.0339×5`，APG/LEBT 其余参数沿用 T05。

## 三个臂

| 臂 | task1–4 D/A | task5–9 D/A | 目的 |
|---|---|---|---|
| C0 | 1.0 / 1.0 | 1.0 / 1.0 | T05 对照 |
| C1 | 1.25 / 0.75 | 1.0 / 1.0 | 早期 D 优先 |
| C2 | 0.75 / 1.25 | 1.0 / 1.0 | 早期 A 优先 |

每个阶段 D+A=2.0。C1/C2 只设置 `GLIA_LAMBDA_D_EARLY` / `GLIA_LAMBDA_A_EARLY`，late 保持默认 1.0；不修改训练损失、优化器、数据、增强、LEBT/APG 机制参数。

## 运行与复用

- C1：`C1_s0`、`C1_s1`、`C1_s2`。
- C2：`C2_s0`、`C2_s1`、`C2_s2`。
- C0：`C0_s0` 新跑；`C0_s1`、`C0_s2` 复用同代码基线的 `stageB_validate/t05_s1`、`t05_s2`（同一 `bicyc_lebt_sha256=2cd50c75…`，无 D/A 覆盖）。
- 每个 run 产出 55/55 点 `dual_readout/DIAG30_T05_s*.jsonl` 与 `metrics/trial_score.json`。

## 晋级条件

相对 C0，候选需同时满足：

1. task0 配对改善在 3/3 seeds 方向一致，均值 ≥ +1.0 pp；
2. Forget 不恶化（候选 Forget Δ ≤ C0）；
3. A_inc、A_last 不出现有意义的下降（相对 C0 的下降均不超过 0.3 pp）；
4. cur9 损失不超过 0.5 pp；
5. 改善在 Official readout 下成立，不能只在 raw-gate 下成立。

通过后做 30ep/5-seed 确认；只有确认后才讨论 200ep/5-seed。本轮不启动 200ep。

补充：按用户 2026-12-02 的 8 卡调度指令，额外并行 seeds 3/4 作为 5-seed 稳健性/确认数据；**不改变 3-seed 预注册晋级 gate**。3-seed 未通过的臂，5-seed 结果只作为方差与方向复核，不追溯晋级。

## 代码审计要点

- `bicyc_lebt.py::distill_bidirectional` 在 `not self.lebt_active` 分支调用 `_distill_official_weighted`，使用 `lambda_d_early` / `lambda_a_early`；`t==0` 直接返回 base loss。
- `lebt_active` 在 `pre_train_process` 中按 `t >= lebt_start_task` 设置；task1–4 走 early 分支，task5–9 走 `_distill_routed`，使用 `lambda_d_late` / `lambda_a_late`。
- 默认 `lambda_d/a = 1.0`；C1/C2 未设置 late 键，因此 late 为对称 1.0/1.0。
