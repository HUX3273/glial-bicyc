# FSCCL-60 Gate 0 代码身份与配置覆盖审计

日期：2026-12-06（CST）
Gate 0 代码：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl60`，commit `79d31144`，dirty=false。
运行目录：`runs_fsccl60/gate0`。

## 1. 队列 bug 与修复

`run_gate0_200ep.py` 第 43 行原为：

```python
key=f"{info[ variant]}_s{info[seed]}"
```

第一个 run 完成时触发 `NameError`，监督进程退出，9 个排队 run 不会自动启动。已修为 `info['variant']`，并新增 `resume_gate0.py`：

- 接管现有 5 个存活 PID，未杀任何正在训练的 run；
- 将已完成的 `H6_l5 s0` 记为 done；
- 用空出的 GPU 启动 `H6_l5 s1`；
- 后续每个 run 结束即写入 `queue_status.json` 并继续排空。

## 2. 机制开关被 `apply_policy()` 覆盖

`src/approach/bicyc_lebt_apg.py` 第 55 行在 `Appr.__init__` 中无条件调用 `apply_policy()`。`src/approach/ar_policy.py` 会读取 `src/approach/ar_policy_overrides.json`，当前内容为：

```json
{"lebt_lambda_task_scales": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0",
 "apg_start_task": 6,
 "apg_blend": 0.10,
 "apg_old_proj": 0.5}
```

`apply_policy()` 直接写入 `os.environ`，因此 Gate 0 启动脚本里的：

- `GLIA_LEBT_START_TASK=99`
- `GLIA_APG_START_TASK=99`
- `GLIA_LEBT_LAMBDA_TASK_SCALES=""`

在该调用之后都被覆盖。实际 effective policy 对所有 `bicyc_lebt_apg` run 都是：

- LEBT 从 task5 启动；
- APG 从 task6 启动；
- LEBT task scales 全为 1.0；
- APG blend=0.10，old_proj=0.5。

**不要把 run 的 `_meta`/`glia_env` 当作 effective policy。** runner 记录的是构造时的 BASE_ENV（`0.339×5 + 1.0339×5`、APG start5、blend0.25），随后 `Appr.__init__` 里的 `apply_policy()` 才把它覆盖成上表。Gate0 的 `H6_l5`/`H6_eff` 与 10ep 的 H6 control 实际都走同一份 1.0×10/APG6/0.10/0.5 policy。

## 3. 结果是三个 effective 配置，不是五个

| 标签 | 实际配置 | 结果 |
|---|---|---|
| `B0` | 官方 `bicyc`，lamb=5.0，lambda_bi=5.0 | seeds 0/1/2 与官方逐位一致 |
| `H6_l5` | `bicyc_lebt_apg` + override policy + lamb=5.0/lambda_bi=5.0 | 三 seed 均值 52.35 |
| `H6_noLEBT` | `bicyc_lebt_apg` + override policy + lamb=1.0/lambda_bi=2.95 | 三 seed 均值 53.32 |
| `H6_noAPG` | 同上 | 与 noLEBT 同一 effective 配置 |
| `H6_noBoth` | 同上 | 与 noLEBT 同一 effective 配置 |

因此 `H6_noLEBT`、`H6_noAPG`、`H6_noBoth` 是同一个 effective H6 配置的 9 次重复（3 标签 × 3 seeds），不能用于 LEBT/APG 独立贡献的因果归因。

## 4. 与 H6 原始 200ep 的差异

`runs_autoresearch/gate_h6_200ep_s0` 的 `_meta` 显示：

- commit `545b3d1`（gate H6: early10 + scale9=0.339）；
- `GLIA_LEBT_LAMBDA_TASK_SCALES=0.339×5 + 1.0339×5`；
- `GLIA_APG_START_TASK=5`。

Gate 0 当前代码已被 `ar_policy_overrides.json` 改成：

- task scales 全 1.0；
- APG start=6。

所以 `H6 原始 200ep vs H6_l5` 不是纯损失权重对照；它同时改变了 task scales 和 APG 起点。只有 `B0 vs H6_l5` 在 5/5 损失下是干净的，但它测的是“当前 override policy 下的 H6 代码”，不是“原始 H6 机制配置”。

## 5. 同 seed 结果（seed0–2）

三 seed 汇总（`A_inc` 为对角线均值，`A_last` 为最终行均值，`Forget = A_inc - A_last`）：

| 组 | A_inc | A_last | Forget |
|---|---:|---:|---:|
| B0（官方 5/5） | 66.80 | 51.88 | 14.91 |
| H6_l5（当前 policy + 5/5） | 64.86 | 52.35 | 12.51 |
| H6_eff（当前 policy + 1/2.95） | 67.59 | 53.32 | 14.28 |

`H6_l5` 相对 B0 是“少学 1.94、少忘 2.40、最终 +0.47”；`H6_eff` 相对 B0 是“多学 0.79、少忘 0.63、最终 +1.44”。这是两种不同机制，不是同一个保护信号的不同强度。

`B0` 与官方逐位一致：

- seed0：`[58.9, 37.2, 50.1, 41.0, 60.7, 45.4, 56.7, 53.7, 56.3, 61.0]`，均值 52.10。
- seed1：`[61.2, 39.7, 52.5, 40.7, 54.8, 45.5, 56.5, 53.2, 56.3, 59.8]`，均值 52.02。
- seed2：`[55.2, 38.3, 53.7, 41.7, 57.7, 43.7, 56.0, 52.0, 56.9, 60.1]`，均值 51.53。
- 三 seed 均值：**51.88**。

`H6_l5`：

- seed0：`[64.9, 42.4, 53.7, 40.8, 60.1, 44.1, 52.9, 51.1, 53.3, 57.1]`，均值 52.04。
- seed1：`[66.8, 43.5, 55.9, 42.8, 58.8, 45.1, 55.5, 48.3, 51.5, 56.7]`，均值 52.49。
- seed2：`[64.4, 44.1, 57.3, 42.9, 60.1, 44.3, 54.1, 49.2, 54.3, 54.5]`，均值 52.52。
- 三 seed 均值：**52.35**。

`H6_l5 - B0`：

- seed0：`[+6.0, +5.2, +3.6, -0.2, -0.6, -1.3, -3.8, -2.6, -3.0, -3.9]`，均值 -0.06。
- seed1：`[+5.6, +3.8, +3.4, +2.1, +4.0, -0.4, -1.0, -4.9, -4.8, -3.1]`，均值 +0.47。
- seed2：`[+9.2, +5.8, +3.6, +1.2, +2.4, +0.6, -1.9, -2.8, -2.6, -5.6]`，均值 +0.99。
- 三 seed 平均：`[+6.9, +4.9, +3.5, +1.0, +1.9, -0.4, -2.2, -3.4, -3.5, -4.2]`，均值 **+0.47**。

三 seed 的共同结构：t0–t2 稳定更高，t7–t9 稳定更低；总均值 +0.47。t2 是“学得一样多、忘得更少”；t7 是“对角线更低、最终也更低”，属于知识获取不足，不是单纯遗忘。H6_l5 是用 t7–t9 的约 3–4pp 换取 t0–t2 的约 4–7pp，整体 +0.47，但不是十个任务都改善。

`H6_eff`（noLEBT/noAPG/noBoth 的实际共同配置）：

- seed0：`[61.5, 40.0, 52.7, 42.4, 61.2, 45.4, 57.0, 51.7, 57.8, 60.6]`，均值 53.03。
- seed1：`[63.9, 42.0, 53.5, 44.9, 58.1, 46.1, 57.5, 51.8, 57.0, 59.3]`，均值 53.41。
- seed2：`[62.7, 42.3, 56.1, 43.0, 60.8, 47.4, 56.8, 50.9, 57.8, 57.3]`，均值 53.51。
- 三 seed 均值：**53.32**。

`H6_eff - B0`：

- seed0：`[+2.6, +2.8, +2.6, +1.4, +0.5, 0, +0.3, -2.0, +1.5, -0.4]`，均值 +0.93。
- seed1：`[+2.7, +2.3, +1.0, +4.2, +3.3, +0.6, +1.0, -1.4, +0.7, -0.5]`，均值 +1.39。
- seed2：`[+7.5, +4.0, +2.4, +1.3, +3.1, +3.7, +0.8, -1.1, +0.9, -2.8]`，均值 +1.98。
- 三 seed 平均：`[+4.3, +3.0, +2.0, +2.3, +2.3, +1.4, +0.7, -1.5, +1.0, -1.2]`，均值 **+1.44**。

`H6_eff` 三 seed 均在 8/10 任务上高于 B0；t7 三个 seed 全部落后（-2.0 / -1.4 / -1.1），t9 在 seed1/2 落后（-0.5 / -2.8）。t7 对角线也低（seed1 58.1 vs 59.4），说明它主要是“学得不够”。

`H6_eff` 三 seed 均值 53.32，与原始 H6 200ep 的 53.31 几乎相同；但任务画像不同：相对原始 H6，`H6_eff` 是 `[+3.4, +1.8, +2.6, -1.0, -0.5, +0.2, -0.4, -1.0, -0.3, -4.7]`。总均值相同，但当前底座把 t9 的约 4.7pp 转移到了 t0–t2。`H6_eff` 不是原始 H6 的逐任务复现。

## 6. 当前结论边界

1. `B0` 复现链路正确，seeds 0/1/2 与官方逐位一致。
2. `H6_l5` 三 seed 均值 52.35，对 B0 +0.47；这是任务间重分配，不是十任务普涨。
3. `H6_eff` 是当前流水线实际使用的 H6 底座（`fsccl60_dev` 有同一份 override），三 seed 均值 53.32，对 B0 +1.44；8/10 任务更高，t7 三 seed 均落后。
4. `H6_eff` 总均值与原始 H6 200ep（53.31）几乎相同，但任务画像不同：t9 约 -4.7pp，t0–t2 约 +2–3pp。`H6_eff` 不是原始 H6 的逐任务复现。
5. `H6_l5` 与 `H6_eff` 当前是同一份 effective 机制 policy，唯一区别是 lamb/lambda_bi；因此二者差值（约 +0.97）是同一机制 policy 下切换损失权重的效应。但缺少 `B0` 在 1.0/2.95 下的对照，不能把纯损失效应与损失×机制交互完全拆开。
6. LEBT/APG 的独立贡献无法由当前 15 个 run 裁决；若必须回答，需要显式绕过 `apply_policy()` 覆盖、并用同一 commit/同一 task scales 重跑 noLEBT/noAPG/noBoth。
7. 当前不启动 R41–R60 正式矩阵；先等 Gate 0 15 个 run 完成。

## 7. 待办

- 等 `H6_eff s2` 完成，补齐三 seed 均值；其余 14 个 run 已全部完成。
- Gate 0 报告必须把 noLEBT/noAPG/noBoth 标为同一 effective 配置，不得写成三种机制消融。
- 若进入 10ep 流水线，H6 control 与 R41–R60 均使用同一份 override policy；结论只能声称“相对当前 H6_eff 底座”，不能声称“相对原始 H6”。
