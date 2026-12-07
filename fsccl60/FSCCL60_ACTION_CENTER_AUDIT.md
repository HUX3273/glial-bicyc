# FSCCL-60 动作中心审计：为什么 20 个候选看起来都像同一个机制

日期：2026-12-07（CST）
代码：`autoresearch/fsccl60_dev`，commit `cfe2593`（fixed-action 控制钩子）。
触发问题：200ep 的 R44/R42 都退到 51.7–51.8，且各任务画像高度相似；10ep/30ep 也全部围绕同一水平聚集。需要判断这是“机制无效”，还是“动作空间没有真正切换”。

## 1. 结论先行

**当前 FSCCL-60 的动态臂并不是“H6_eff + 机制”。它们的“中性动作”继承自原始 H6 的动作中心 `[0.6864, 0.25, 1.0]`，而 H6_eff 底座是 `[1.0, 0.10, 1.0]`。**

因此，候选臂在进入机制比较前，就已经把：

- `lambda_bi` 从 2.95 乘到约 **2.02**（-31%）；
- APG blend 从 0.10 提到 **0.25**（×2.5）；
- LEBT task scales 被绕过，改用动作里的 `distill_mult`。

这会系统性地降低历史保持、提高后期可塑性。R44/R42 的 200ep 结果不能作为其机制思想的干净否证；它们首先是“动作中心偏移”的实验。

## 2. 代码证据

### 2.1 动作中心

`src/approach/glia40/state.py:20`：

```text
CENTER = np.array([0.6864, 0.25, 1.0])
```

`src/approach/glia60/policies.py` 直接导入这个 `CENTER`，R42、R44 以及其余 R41–R60 都以它作为中性动作。

### 2.2 H6_eff 底座

`src/approach/ar_policy_overrides.json`：

```json
{"lebt_lambda_task_scales":"1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0","apg_start_task":6,"apg_blend":0.10,"apg_old_proj":0.5}
```

即 H6_eff 的 `distill_mult` 等价于 1.0，APG blend 是 0.10。Gate0 的 H6_eff 三 seed 53.32 就是在这个底座上得到的。

### 2.3 动作如何覆盖底座

`src/approach/bicyc_lebt.py:725`：

```python
lam_bi = float(self.lambda_bi)
if getattr(self, "_glia_action", None):
    lam_bi *= float(self._glia_action["distill_mult"])
elif self.lebt_lambda_task_scales:
    lam_bi *= float(self.lebt_lambda_task_scales[int(t)])
```

动态臂走第一个分支，H6 的 task scales 被绕过。`0.6864 × 2.95 = 2.0249`。

`src/approach/bicyc_lebt_apg.py:209`：

```python
blend = (float(self._glia_action.get("apg_blend", self.apg_blend))
         if getattr(self, "_glia_action", None) else self.apg_blend)
```

动态臂的 `apg_blend=0.25` 直接替换底座 0.10。

## 3. 动作日志证据

200ep 的 `diag/glia60_s*.jsonl` 中，按 `task_boundary` 分组后：

| 臂 | 任务 | distill_mult | apg_blend | 动作 std |
|---|---|---:|---:|---:|
| R42 | t0–t9 全部 | 0.686 | 0.250 | 0.0043 |
| R44 | t0 | 0.685 | 0.245 | 0.091 |
| R44 | t1–t9 | 0.664–0.695 | 0.245–0.266 | 0.091 |

R42 的 functional-damage gate 实际上停在中性点：动作几乎不随任务/状态变化。R44 的 factorized gate 有变化，但变化围绕旧中心，仍然带有 `distill≈0.686, apg≈0.25` 的固定偏移。

## 4. 对现有结果的解释边界

### 仍然成立

- 作为“当前实现的流水线结果”：R44 51.68、R42 51.79，4/10 任务高于 Official5，未通过 200ep 验收。
- 严格 30ep Keep = 0；R44/R42 是 fallback 的探索性候选，不是协议 Keep。
- H6_eff 仍是当前最强底座：200ep 53.32，8/10 任务高于 Official5。

### 不能成立

- 不能说“R42 的功能损伤门控被证伪”。R42 的动作 std 只有 0.0043，它几乎没有执行门控。
- 不能说“R44 的 factorized LEBT/APG 门控被证伪”。R44 的动作中心仍是旧 H6，机制效应与中心偏移混在一起。
- 不能用这批 10ep/30ep/200ep 结果比较“哪个机制更好”；它们的共同偏移大于机制差异。

## 5. 修正方案

1. 为 FSCCL-60 定义 `BASE_ACTION60 = [1.0, 0.10, 1.0]`，所有策略输出相对该 base 的增量；不再直接复用 `glia40.CENTER`。
2. 或者显式参数化 `CENTER`，由 base env 注入；R42/R44 的 levels 也围绕新中心重标定。
3. 增加单元测试/启动断言：`neutral_action == base_action`；记录每个任务的 `effective_lambda_bi`、`effective_apg_blend`。
4. 先跑一个 **fixed-base-action 控制**（动作恒为 `[1.0, 0.10, 1.0]`），确认 10ep/30ep 能复现 H6_eff；控制不通过，不启动新的 20 臂矩阵。
5. 只有在控制通过后，才重新测试“t0–t3/t7 保护、t6/t8/t9 促进”的状态条件化机制。

### 5.1 fixed-base-action 控制结果（2026-12-07）

已按第 4 条完成第一个控制：R42、seed 0、10ep，固定动作 `[1.0, 0.10, 1.0]`，GPU6，commit `cfe2593`，环境变量 `GLIA_FSCCL60_FIXED_ACTION=1.0,0.10,1.0`。run 目录：

```text
runs_fsccl60/pipeline/fixedbase_control/R42/s0/
```

结果：

- 控制 run 的 `acc_tag` 与 `10ep/H6/s0` 的 `acc_tag` **逐字节相同**，md5 均为 `0755e472bdec5700c3412e2d35efad86`。
- 控制 run 的 A_last = **19.25**，与 H6 10ep s0 完全一致。
- 正常 R42 10ep s0 的 A_last = **19.34**，只高 **+0.09**；这点差异在固定动作后完全消失。
- 动作日志显示 effective action 恒为 `distill_mult=1.0, apg_blend=0.1, lr_mult=1.0`，不是旧的 `0.686/0.25`。

这说明：R42 在 10ep 的“晋级”信号完全来自动作中心偏移；把动作固定回 H6_eff 后，R42 的机制没有产生任何可测差异（bit-identical）。因此 10ep 层面的 R42 机制增量为 0，不能把 R42 的 10ep 排名当作机制证据。30ep/200ep 也需要在重标定后的动作中心上重跑，才能判断其机制思想；现有 30ep/200ep 结果仍然只回答“旧动作中心下的实现结果”，不回答机制贡献。

## 6. 影响

这是一个比 200ep 排名更关键的负结果：**FSCCL-60 的 20 个机制没有在正确的动作基座上被测试。** 下一轮不应直接沿用 R41–R60 的排序，也不应把 R44/R42 当作“接近成功”的候选；应先重标定动作中心，再做小规模控制，最后才进入新的机制筛选。
