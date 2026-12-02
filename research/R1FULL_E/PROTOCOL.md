# R1-FULL-E：统一 readout 下的 task0/task1 保留缺陷定位与 D/A 方向性增强

- 日期：2026-12-02
- 执行者：Executor（依 Brain 任务书 R1-FULL-E）
- 代码根：`/data/hxz/official_repro/BiCyc_r1fullE`（分支 `r1full-e`，自 `BiCyc_stageB_trials@d2451d2` 克隆）
- 结果根：`/data/hxz/official_repro/r1fullE`
- 协议：CIFAR-100 10×10，ResNet-18，batch 256，**10 epoch/task**；seed 0/1/2；所有主指标取 Official readout。

## 0. 本轮的定位

R1-FULL 的 full-budget 结论建立在一个混合评估器上：`bicyc_lebt.py::eval()` 在 LEBT 激活后把返回值从 Official normalized Mahalanobis（`super().eval()`）切换成 raw Mahalanobis + Ca gate（`_evaluate_raw_gate()`），而 `main_incremental.py` 把该返回值写进 `acc_tag`。因此 task0–4 与 task5–9 的主指标不是同一个 readout。

本轮第一件事是把评估口径固定下来，再做 D/A 方向性因果实验。**这不是训练机制改动。**

## 1. 评估口径修正（代码改动）

`src/approach/bicyc_lebt.py`：

- 新增 `GLIA_EVAL_PRIMARY=official|raw`（默认 `raw`，保持历史行为逐位不变）。
  - `official`：LEBT 激活前后，`eval()` 的返回值一律是 `super().eval()` 的 Official readout；raw-gate 仍然计算并写入 `GLIA_DUAL_READOUT_PATH`，但**不再进入 `acc_tag`**。
  - 若 Official readout 计算失败，直接抛错，禁止静默回退到 raw-gate。
- `main_incremental.py` 未改动：主矩阵 `acc_tag` 仍来自 `appr.eval()`，现在自然是 Official readout。raw_log 主矩阵因此与 dual readout 的 `acc_official` 对齐（见 §5 的不变量校验）。
- `GLIA_DUAL_READOUT_PATH` 每条记录包含 `train_task / eval_task / seq / acc_raw / acc_raw_taw / acc_official / acc_official_taw`，55 点齐全。

## 2. 诊断量（新增，全部 inert-by-default）

| env | 内容 |
|---|---|
| `GLIA_LOSS_PROBE_PATH` | 每 40 个 batch 一条：`L_D`、`L_A`、有效权重 `w_D`/`w_A`、加权贡献、`kd_total`、`ce_loss`、cycle 两项、`lam_bi_eff`、phase |
| `GLIA_GRAD_PROBE_PATH` | 同上 + backbone 参数上的 `g_ce_norm`、`g_transport_norm`、两者比值、点积、cosine |
| `GLIA_CLASS_ACC_PATH` | eval_task 0/1 的逐类准确率（类 0–19），Official readout，含 `n_samples` |
| `GLIA_CHECKPOINT_TASKS=1,4,5,9` | means/covs + 模型状态 + 类别簿记 |
| `GLIA_PRINT_DIRECTION=1` | 每个 task 开头打印运行对象的 `lam_bi_eff / D_eff / A_eff`，用于验证实际生效权重 |

梯度探针用 `torch.autograd.grad(..., retain_graph=True)` 在采样 batch 上单独求 CE 与 transport 对 backbone 的梯度，**不改动**主 backward、优化器与 RNG；未采样 batch 无额外开销。APG 既有 gradient ledger（backbone/classifier/distiller/adapter 的 pre/post-clip 梯度范数与 update norm）原样复用，不重复实现。

## 3. 五臂与有效权重

T05 的有效 `lambda_bi`：task1–4 = 2.95×0.339 = 1.00005；task5–9 = 2.95×1.0339 = 3.050005。
方向权重只重表达目标有效值：`late multiplier = 5 / 3.050005 = 1.6393415`。

| Arm | approach | task1–4 D/A | task5–9 D/A | 目的 |
|---|---|---|---|---|
| Official | `bicyc` | 5 / 5 | 5 / 5 | 同协议官方基线 |
| T0 | `bicyc_lebt_apg` | 1 / 1 | 3.05 / 3.05 | 当前 T05（readout 修正后） |
| TD | `bicyc_lebt_apg` | **5** / 1 | **5** / 3.05 | 只增强 backbone 稳定路径 |
| TA | `bicyc_lebt_apg` | 1 / **5** | 3.05 / **5** | 只增强 adapter transport |
| TDA | `bicyc_lebt_apg` | **5** / **5** | **5** / **5** | 两条路径同时增强 |

实现：`lambda_bi_base=2.95` 与 task scales 不变，只设 `GLIA_LAMBDA_{D,A}_{EARLY,LATE}`。
late 目标 5 对应的 `GLIA_LAMBDA_*_LATE = 1.6393415`；early 目标直接用 1 或 5。

其余 T05 参数全部不变（LEBT/APG start=5，APG blend 0.25 / old-proj 0.75 / old-mix 0.75 / old-k 16，LEBT K8 N512 τ0.5 floors 0.15 bridge 0.55，`GLIA_GLIAL=off`）。

## 4. 固定训练协议

```
CIFAR-100 10×10, ResNet-18 from scratch, batch 256, 10 epochs/task
SGD lr 0.1, momentum 0.9, wd 5e-4, lr-backbone 0.01, lr-adapter 0.01
lambda_cycle=2.0, lambda_pair=0.05, pair_preserve on, projected_bi
normalize + rotation, clipping 1.0
```

与 R1-FULL/Stage A/C 使用同一数据根、同一 class order、同一验证划分。

## 5. 预注册判定

**10ep 只做机制筛选**，不宣布架构进展：

1. 五臂 × 3 seed 全部跑完，主矩阵必须是 Official readout；
2. 不变量：raw_log 的 `acc_tag` 必须等于 dual readout 的 `acc_official×100`（55/55 点，容差 1e-3）；
3. 回答任务书第五节的五个问题（task0 损失是否在 task1–4 已形成；LEBT 起点是否新增真实损失；TD/TA/TDA 各自的效应；D 路是否改变 backbone 梯度与保留的关系）；
4. 只有 10ep 中「task0/task1 改善方向 3/3 一致、且 A_inc/A_last/Forget/cur9 未明显恶化」的候选，才进入 30ep。

**30ep keep 标准（预注册，照抄任务书）**：task0、task1 均优于 Official，配对 3/3 同向，均值 ≥ +1pp；A_inc/A_last 下降 ≤ 0.3pp；Forget 不恶化；cur9 损失 ≤ 0.5pp；task2–9 无系统性退化；改善在 task9 仍存在。

## 6. 资源调度

8× RTX 2080 Ti。GPU5/GPU7 有他人旧作业（1.3GB，不触碰）；GPU0 仅用于 <1h 短任务。调度池 `1,2,3,4,6,0`，6 槽并发，seed-major 顺序保证五臂在 seed0 就同时起跑。预期 10ep 单 run ≈ 11–13 分钟，15 run ≈ 3 波。
