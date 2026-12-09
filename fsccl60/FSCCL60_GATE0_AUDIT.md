# FSCCL-60 Gate 0 审计报告

日期：2026-12-06  
审计对象：FSCCL-40 实际运行代码、200ep 评估汇总、H6 与 Official BiCyc 的训练配置差异  
结论状态：Gate 0 已完成代码身份与评估口径审计；LEBT/APG 开关的 200ep 因果对照正在运行，尚未据此宣称因果结论。

## 1. 代码身份：实际运行的是 glia40，不是 glia20

Brain 在 `fsccl40` 分支读取到的 `src/approach/glia20/controller.py` 仍是旧路径，`act()` 里 `feature_mean=None`、`on_task_boundary()` 调用 `builder.reset()`，`policies_extra.py` 里也没有 R29。这是 FSCCL-20 的遗留代码，不是 FSCCL-40 的运行路径。

FSCCL-40 的实际实现位于：

- `src/approach/glia40/state.py`
- `src/approach/glia40/policies.py`
- `src/approach/glia40/controller.py`
- R29 类：`src/approach/glia40/policies.py: class R29DistributionalCritic`
- 训练入口：`runners/run_t05_autoresearch.py`
- 训练循环：`src/approach/bicyc_apg.py`

200ep R29 运行元数据记录：

- 代码 worktree：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl40`
- commit：`8030064f6ba3312cdce1fff0f755ad0672a619aa`
- `dirty: false`
- `GLIA_FSCCL40_ARM=R29`
- 运行目录：`runs_fsccl40/200ep/R29/s{0,1,2}`

实际 hook 顺序（`bicyc_apg.py`）：

1. `optimizer.zero_grad()`
2. `Glia40Controller.act()`，读取上一 batch 的 `observer.last_vector`
3. forward，构造 CE/KD loss
4. `prepare_gradients()`：两次 `torch.autograd.grad` 取真实 `g_new/g_old`
5. `total_loss.backward()`
6. `clip_grad_norm_`
7. 按 `lr_mult` 调整 optimizer LR，`apply_layer_scales()` 缩放梯度
8. `optimizer.step()`
9. `Glia40Controller.observe()`，更新状态、reward、memory
10. 下一 batch 的 `act()` 使用该状态

`act()` 不使用 `feature_mean=None` 重建状态；它直接复制 `StateObserver.last_vector`。200ep R29 诊断中 `proto_cos`、`proto_dist`、`old_margin`、`update_norm` 均非零；`on_task_boundary()` 只重置 fast trace 和局部 prev 值，不清 `observer.slow`。

## 2. 200ep 验收的核心错误：官方任务级取错了矩阵行

`collect_fsccl40_200ep.py` 对官方基线使用：

```python
np.mean([r["per_task_A"] for r in runs], axis=0)
```

`per_task_A` 是官方 `acc_tag` 每一行的均值，含义是“该任务刚学完时的平均准确率”，不是“全部任务结束后的逐任务准确率”。候选臂使用的是 `acc_tag` 最后一行。两者被直接相减，才产生 t0 -39pp、t1 -41pp 的假差距。

官方 200ep 原始矩阵最后一行（5 seed 均值）：

`[58.82, 38.16, 52.26, 41.64, 57.44, 45.40, 56.30, 53.14, 56.82, 60.68]`

官方 `per_task_A` 行均值（原报告误用）：

`[95.10, 76.43, 71.04, 64.14, 62.08, 58.60, 57.13, 54.78, 53.27, 52.07]`

其中 95.1 是官方 task0 刚学完时的准确率；官方 task0 最终保留率是 58.82。H6 的 task0 刚学完时是 95.13，与官方几乎相同；H6 最终 task0 是 59.33。**没有证据表明 H6 从 task0 启用的控制路径压低了早期任务学习。**

## 3. 统一“最后一行”口径后的 200ep 任务表

| 任务 | Official | H6 | R29 | R00Fixed | R00Shuffled | R29-Official | R29 seed 通过 | H6-Official | H6 seed 通过 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| t0 | 58.82 | 59.33 | 56.10 | 54.00 | 56.03 | -2.72 | 1/3 | +0.51 | 2/3 |
| t1 | 38.16 | 39.60 | 35.37 | 35.37 | 34.90 | -2.79 | 0/3 | +1.44 | 3/3 |
| t2 | 52.26 | 51.47 | 51.30 | 49.97 | 50.33 | -0.96 | 1/3 | -0.79 | 1/3 |
| t3 | 41.64 | 44.40 | 41.13 | 39.60 | 40.90 | -0.51 | 1/3 | +2.76 | 3/3 |
| t4 | 57.44 | 60.50 | 59.57 | 58.93 | 57.03 | +2.13 | 2/3 | +3.06 | 3/3 |
| t5 | 45.40 | 46.07 | 46.47 | 45.00 | 48.30 | +1.07 | 3/3 | +0.67 | 1/3 |
| t6 | 56.30 | 57.53 | 58.77 | 59.10 | 58.40 | +2.47 | 3/3 | +1.23 | 3/3 |
| t7 | 53.14 | 52.50 | 49.63 | 50.20 | 49.97 | -3.51 | 0/3 | -0.64 | 1/3 |
| t8 | 56.82 | 57.87 | 58.33 | 60.87 | 58.90 | +1.51 | 2/3 | +1.05 | 3/3 |
| t9 | 60.68 | 63.80 | 63.03 | 64.23 | 63.13 | +2.35 | 3/3 | +3.12 | 3/3 |

R29 只有 5/10 任务均值超过官方，最差 t7 为 -3.51pp；H6 8/10 任务均值超过官方，但 t2、t5、t7 的 2/3 seed 规则未过。

## 4. 为什么 H6 在 t2 和 t7 落后

| 任务 | 官方 diag | H6 diag | 官方 final | H6 final | 官方 forget | H6 forget |
|---|---:|---:|---:|---:|---:|---:|
| t2 | 72.38 | 74.97 | 52.26 | 51.47 | 20.12 | 23.50 |
| t7 | 59.74 | 57.17 | 53.14 | 52.50 | 6.60 | 4.67 |

t2 是“学得更高但忘得更多”：H6 diag +2.59，forget +3.38。  
t7 是“学得更低但保留更好”：H6 diag -2.57，forget -1.93。

这给出两个不同方向：t2 需要历史功能保护/更新约束，t7 需要知识获取/迁移增益。R29 在 t7 只有 49.63，比 H6 更低，说明它的既有剂量动作空间没有解决 t7。

## 5. Official 与 H6 的训练配置差异

官方 200ep 运行（`results/historical_200ep/official_s0_args.json`）与 H6 200ep（`runs_autoresearch/gate_h6_200ep_s0/.../args-*.txt`）的关键差异：

| 配置 | Official BiCyc | H6 |
|---|---|---|
| approach | `bicyc` | `bicyc_lebt_apg` |
| `lamb` | 5.0 | 1.0 |
| `lambda_bi` | 5.0 | 2.95 |
| LEBT/APG 起点 | 无 | task 5 |
| LEBT task scales | 无 | 0.339×5 + 1.0339×5 |
| `use_test_as_val` | False | False |
| validation | 0.1 train-val | 0.1 train-val |
| batch size / lr / seed | 256 / 0.1 / 0–4 | 256 / 0.1 / 0–2 |

因此，“H6 的 t2/t7 差异来自 LEBT/APG”目前仍是待验证假设；损失权重与机制开关是混在一起的。Gate 0 必须把两者拆开。

## 6. Gate 0 因果对照（运行中）

输出根：`/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl60/gate0`

队列：`run_gate0_200ep.py`  
配置：200ep，seeds 0/1/2，GPU 1–6（GPU0 不使用）

| 组 | approach | lamb / lambda_bi | LEBT start | APG start | 目的 |
|---|---|---:|---:|---:|---|
| B0 | bicyc | 5 / 5 | — | — | 同代码、同评估口径的官方基线 |
| H6_l5 | bicyc_lebt_apg | 5 / 5 | 5 | 5 | 只改损失权重到官方，保留 H6 机制 |
| H6_noLEBT | bicyc_lebt_apg | 1 / 2.95 | 99 | 5 | 隔离 LEBT |
| H6_noAPG | bicyc_lebt_apg | 1 / 2.95 | 5 | 99 | 隔离 APG |
| H6_noBoth | bicyc_lebt_apg | 1 / 2.95 | 99 | 99 | 隔离两者联合贡献 |

队列状态：`runs_fsccl60/gate0/queue_status.json`  
运行日志：`runs_fsccl60/gate0/queue.log`

在这 15 个 run 完成前，不启动 R41–R60 正式矩阵；否则无法区分“机制收益”和“官方损失权重/开关配置收益”。

## 7. Gate 0 对 FSCCL-60 的修正

1. 底座改为 H6，而不是“有问题的 H6 控制路径”。H6 已经 8/10 任务均值超过官方，目标是补 t2 的保留和 t7 的获取。
2. 所有任务级门槛统一取 `acc_tag` 最后一行；禁止使用 `per_task_A` 行均值。
3. 30ep 与 200ep 使用同一任务级定义；30ep 的接近通过不能被解释为预算反转。
4. R29 保留为“多结果风险预测”组件，不作为核心架构；它的 200ep 任务级结果低于 H6。
5. R41–R60 的实现必须把“是否启用 LEBT/APG”作为真实动作，而不是只调 distill/APG/LR 剂量；但正式筛选要等 Gate 0 开关对照完成。
