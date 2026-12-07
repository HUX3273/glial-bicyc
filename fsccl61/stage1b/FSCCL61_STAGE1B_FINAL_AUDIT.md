# FSCCL-61 Stage 1B — Research Infrastructure Recovery 最终审计

- 日期：2026-12-07
- 执行者：Executor
- 工作树：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev`
- 分支：`fsccl61`
- 代码归档提交：`451b81165afbc469db7dcee750a2ecc75f3c91ad`
- 历史运行时提交：`cfe2593d61e6907792d17bacb5aaf75cc6b36f3f`
- 机制训练：**0 个 R61-M01–M20 启动**

## 0. 总裁决

**Gate 0：CONDITIONAL HOLD，暂不开启 M01–M20。**

Task 1、2、3 通过；Task 6 的不可变 run 逻辑通过单测，但真实 runner 端到端未验收；Task 4 的 fail-closed 逻辑和 14 项测试通过，但尚未接入实际训练 runner；Task 5 的 Fixed-base 对照通过，State-shuffled 对照只完成了“历史 R44 剂量库”的模板控制，**不能声称已经证明 R61 机制的剂量匹配反事实**；官方 5-seed 结构也未在 30ep/200ep 基线中记录，200ep 验收门目前不可执行。这些是 Gate 0 的实质缺口，不由 Executor 自行豁免。

因此本审计不把 Stage 1B 标记为完全通过，也不把 R42/R44 追认为 Keep。

## 1. 任务 1：完整运行代码固化

| 项目 | 结果 |
|---|---|
| 历史运行 commit | `cfe2593d61e6907792d17bacb5aaf75cc6b36f3f` |
| 工作分支 | `fsccl61` |
| 当前代码提交 | `451b81165afbc469db7dcee750a2ecc75f3c91ad` |
| 历史 commit 是否为祖先 | 是 |
| 工作树状态 | clean |
| 代码文件数 | 133 code files |
| 源码 manifest | `fsccl61/stage1b/source_manifest.json`（SHA256 `6f93334c514038c4026dcbbc41a0b766879752db87b1c630960638a455865ef8`） |
| GitHub 分支 | `https://github.com/HUX3273/glial-bicyc/tree/fsccl61` |
| GitHub tag | `fsccl61-stage1b` |

`source_manifest.json` 对 `src/`、`runners/`、`tests/`、`fsccl61/pipeline/` 的代码文件逐文件记录 SHA256；运行时不依赖服务器上未归档的隐藏文件。`glia60/` 与 `bicyc_apg.py` 已在工作树中，未修改历史 commit，未覆盖旧实验数据。

## 2. 任务 2：H6_eff 中性动作与零干预等价性

唯一定义：

```python
BASE_ACTION = {
    "distill_mult": 1.0,
    "apg_blend": 0.10,
    "lr_mult": 1.0,
}
```

`DoseBalancer`、`last_action`、policy 默认动作、neutral action、clipping、日志全部引用 `base.py` 的同一对象；`Glia40Controller` 新增 `action_center` 参数，FSCCL-61 传入 `BASE_ACTION_VEC`，旧 FSCCL-60 默认中心不变。

### 2.1 零干预 A/B/C 冒烟

当前代码 `b63661e` 上重跑，协议：CIFAR-100，seed 0，`--nepochs 1 --stop-at-task 7`，覆盖 task 0–6（使 LEBT task5 与 APG task6 真正进入计算路径）。三个 run：

- A：`GLIA_FSCCL61_PURE_BASE=1`，纯 H6_eff，无 controller。
- B：`R61-FIXED` + `GLIA_FSCCL61_ZERO_INTERVENTION=1`。
- C：`R61-ZEROHOOK` + `GLIA_FSCCL61_ZERO_INTERVENTION=1`，hook 计数运行。

逐 step 比较字段：`task, epoch, batch_idx, loss, cls_loss, kd_loss, param_sha256, grad_sha256, optimizer_sha256, lr`。

| Run | steps | canonical trace SHA256 |
|---|---:|---|
| A | 172 | `f805f777428a506212ad94cd1b7316a0d87cd2fde2cb8b062d02901ffd4c5526` |
| B | 172 | `f805f777428a506212ad94cd1b7316a0d87cd2fde2cb8b062d02901ffd4c5526` |
| C | 172 | `f805f777428a506212ad94cd1b7316a0d87cd2fde2cb8b062d02901ffd4c5526` |

> 2026-12-07 Stage 1C correction: the earlier `189` entries in this table were a stale manual count. Raw `trace.jsonl` has 172 records in each of A/B/C, `canonical_steps=172`, and `optimizer_training_steps=172`; no artifact contains 189 records. See `fsccl61/stage1c/zero_intervention_reconciliation.json`.


结果：`A/B、A/C 的 172 个 step 全部一致；A/B/C 的 `acc_tag` SHA256 均为 `a5c47dd654c0deae8e14e1168237576421f0e2cd0dacf1cc96854cde1bd70ed1`；C 的 `act_count=172`、`observe_count=172`、`intervention_count=0`、`zero_probe=172`，`config_hash=2d93...`。`

说明：原始 trace 字节不同，差异仅在 `action` 字段（A 为 `{}`，B/C 记录 `BASE_ACTION`）；排除该字段后逐 step 全等。H6 协议不输出 `.pth/.pt/.pkl` checkpoint，因此 checkpoint 字段记为 `NOT_EMITTED_BY_H6_PROTOCOL`，没有伪造文件。

### 2.2 v3 失败记录

`zero_equiv_v3` 的 A 使用 legacy `apply_policy()`，实际配置为旧 APG `blend=0.25/start=5`，不是 H6_eff；该版本被判定为无效冒烟，不作为证据。v4 新增 `GLIA_FSCCL61_PURE_BASE` 路径后才满足“纯 H6_eff 无 controller”。

## 3. 任务 3：配置优先级与运行时身份

`apply_policy61()` 的唯一优先级：

1. `FROZEN_H6_EFF`；
2. 候选机制显式声明的 `GLIA_FSCCL61_*`；
3. 通用默认值。

候选不能声明 `GLIA_APG_BLEND`、`GLIA_LAMBDA_BI` 等 H6 键；`parse_mechanism_config()` 直接拒绝。`apply_policy61()` 不调用 legacy `apply_policy()`，不会把动作中心二次归一化回旧中心。

`effective_config_test.json`：5/5 通过。`frozen_config_hash = 2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`。旧 H6 `apply_policy()` 的 hash 是 `e767c63c...`，两者不可混用；差异来自冻结键集合和 JSON 序列化，审计中以 `2d93...` 为 FSCCL-61 唯一有效配置。

`identity_test.json`：10/10 通过，覆盖 `requested_arm != instantiated_arm`、controller/policy class 不符、module 不符、runtime commit 不符、config hash 不符、正常机制 run 的 `intervention_count=0` 拒绝、零干预测试豁免。

实际 controller 身份示例（fixed-base seed 1）：

```json
{
  "requested_arm": "R61-FIXED",
  "instantiated_arm": "R61-FIXED",
  "controller_class": "Glia61Controller",
  "policy_class": "FixedBasePolicy61",
  "runtime_commit": "a385146876c00d7f2eb3291fe6243cb6e799e197",
  "act_count": 2230,
  "observe_count": 2230,
  "intervention_count": 0,
  "mechanism_hook_counts": {}
}
```

旧 `GLIA_FSCCL_ARM` / glia20 与新 61 入口同时设置会立即 `ValueError`；FSCCL-61 正式训练只有 `GLIA_FSCCL61_ARM` 一条 controller 实例化路径。

## 4. 任务 4：严格 fail-closed 选择器

`selector61.py` 已接入 `pipeline_fsccl61.py`，只保留：

```python
keep_10ep = [c for c in candidates if strict_10ep_gate(c)]
keep_30ep = [c for c in keep_10ep if strict_30ep_gate(c)]
```

无 relaxed fallback、无 top-K fallback、无自动填满 200ep 队列、无失败后降阈值。空候选返回空列表；`fallback_used` 恒为 `false`。

30ep 基线锁定：

```text
A_last = 34.5033
A_inc  = 43.2467
Forget = 8.7433
```

读取时 `as_percent()` 只转换一次；基线文件不存在直接 `FileNotFoundError`；基线 config hash 不匹配直接 `ValueError`。

`selector61_server_test.json`：14/14 测试通过（fraction、percent、临界值、缺失值、NaN、负值、全候选失败、多候选通过、空候选、基线缺失、hash 不匹配、run manager 不覆盖）。测试使用 jittor Python 3.10，不使用系统 Python 3.6。\n\n**集成缺口**：`pipeline_fsccl61.py` 是可执行 CLI，但 `run_t05_autoresearch.py` 尚未调用它；选择器尚未在真实训练队列中自动触发。单测通过不等于生产接线完成，因此 Task 4 只能记为“逻辑通过、生产集成未验收”。

## 5. 任务 5：基线与对照

### 5.1 H6_eff 10ep（seeds 0/1）

| seed | A_last | A_inc | Forget |
|---|---:|---:|---:|
| 0 | 19.25 | 27.78 | 8.53 |
| 1 | 19.54 | 28.25 | 8.71 |
| 均值 | 19.395 | 28.015 | 8.62 |

### 5.2 H6_eff 30ep（seeds 0/1/2）

`A_last=34.5033`，`A_inc=43.2467`，`Forget=8.7433`；逐任务均值 `[54.70, 23.57, 33.27, 23.47, 45.00, 25.43, 39.63, 33.37, 37.70, 28.90]`。

### 5.3 Fixed-base 10ep

`R61-FIXED` + 零干预，seeds 0/1，协议与 H6_eff 10ep 相同。

| seed | acc_tag SHA256 | 与 H6_10ep 逐字节一致 | A_last |
|---|---|---|---:|
| 0 | `b73d3f22358e65d7a0786b57a659e1971b382620f41572e417b837bd908fc985` | `是` | `19.25` |
| 1 | `07a68935d4488ce8df07acd76919e777ecaef54301deca5d7def5aa5d274538a` | 是 | 19.54 |

seed 0 与 seed 1 的 `acc_tag` 均与 H6_eff 10ep 对应 seed 完全同字节，证明 controller 的 Fixed-base 路径没有改变 H6 计算、随机数消费或 optimizer 行为。seed 0 的首次运行在 GPU 0 因 `CUDA error: illegal instruction` 中断，失败目录 `fixedbase/s0` 保留；重跑使用 GPU 3，结果目录 `s0_retry2`。

### 5.4 State-shuffled 10ep（模板控制）

动作库来自历史 **FSCCL-60 R44 seed0 10ep 的真实控制器日志**（116 个 step action）：

- 维度 `(116, 3)`；
- 均值 `[0.683283, 0.242039, 1.0]`；
- 标准差 `[0.174201, 0.134736, 0.0]`；
- 范围 `distill [0.3364, 1.0364]`，`apg_blend [0.0, 0.6]`，`lr_mult=1.0`；
- 动作与当前状态/记忆的配对被打乱，不使用任务 ID，不使用测试信息；动作边际分布原样保留。

| seed | A_last | acc_tag SHA256 |
|---|---:|---|
| 0 | `19.23` | `52625ebf0d0d0d0330baf3c814b1336c0249ef343418c56926d5501a9e491f31` |
| 1 | `19.44` | `961f7007e133912c5a541fdce3dcce854c84a9e92589c5ec9330d80396d771ca` |

两个 seed 均值为 `A_last=19.335`，H6_eff 10ep 为 `19.395`，差 `-0.06` 个百分点（-0.3%）。这符合“R44 动作近似中性”的预期：剂量库均值 `distill=0.683`、`apg_blend=0.242`，接近旧中性中心，打乱状态—记忆配对后性能几乎不变，因此它没有提供机制层面的判别力。\n\n**缺口**：该动作库属于 R44，不属于任何 R61 机制；它只能证明“状态—记忆配对被破坏且动作边际保持时会发生什么”，不能证明“R61-Mxx 的剂量匹配反事实”。在 M01–M20 尚未实现前，无法构造 R61 专属剂量库，这是 Gate 0 的实质阻塞项。

### 5.5 200ep 官方基线

Official5 200ep 总均值 `52.066`，逐任务 `[58.82, 38.16, 52.26, 41.64, 57.44, 45.40, 56.30, 53.14, 56.82, 60.68]`。当前官方汇总没有逐 seed 的 `seeds` 字段，`check_200ep` 在缺失 seed 结构时 fail-closed 返回 false；因此 200ep 验收门尚不可执行，不能把“没有候选”误读为“候选失败”。

## 6. 任务 6：不可变实验管理

`run_manager.py` 提供：

- `make_run_id(arm, seed, commit, config_hash, tag)`；
- `reserve_run_dir()` 用 `os.mkdir` 原子占位，已存在即 `FileExistsError`；
- `run_stage()` 在占位成功后写 `run_record.json`，重复 run_id 直接拒绝；
- 不删除、不覆盖任何已有 run_dir。

`immutable_run_test.json`：`all_pass=true`，覆盖 `reserve_run_dir` 重复拒绝与 `run_stage` 重复拒绝。旧 `pipeline_fsccl60.py` 第 170 行的 `shutil.rmtree(run_dir)` 仍存在，但 FSCCL-61 新路径没有引用它；该旧文件不在 Stage 1B 执行路径中。\n\n**集成缺口**：`run_stage()` 目前只通过独立单测，正式 runner 仍走旧入口；Stage 1B 未在真实队列上执行“不可变 run + selector + identity”的端到端集成测试。

## 7. 未启动机制训练的证据

`runs_fsccl61/` 下没有 `R61-M01`–`R61-M20` 的 run 目录；所有 `R61-Mxx` 请求在 `policies.build_policy61()` 直接 `NotImplementedError`，不会回退到固定策略。Stage 1B 只运行了 `R61-FIXED`、`R61-ZEROHOOK`、`R61-SHUFFLE` 与纯 H6_eff 审计路径。

## 8. Gate 0 建议

- Task 1、2、3：通过。
- Task 4：fail-closed 逻辑与 14 项测试通过；生产 runner 尚未接入，记为“逻辑通过、集成未验收”。
- Task 6：不可变 run 逻辑通过单测；正式 runner 端到端未验收。
- Task 5 Fixed-base：通过（seed 0/1 均逐字节复现 H6_10ep）。
- Task 5 State-shuffled：**仅模板控制，不满足 R61 剂量匹配的严格定义**。
- 200ep 官方 5-seed 结构：**缺失，验收门不可执行**。

建议 Brain 在以下两种处置中选择：

1. **HOLD**：要求先补 R61 专属剂量库与官方 5-seed 结构，再开 M01–M20；或
2. **限定放行**：明确接受 R44 模板控制作为 Stage 1B 的负对照，并允许 M01–M20 在 10ep 阶段先积累 R61 动作日志，再回填严格 State-shuffled；但 200ep 验收门仍必须补齐官方 5-seed 后才能执行。

Executor 不自行选择第 2 条；在 Brain 明确裁决前，机制训练保持关闭。

## 9. 附件

- `runtime_identity_test.json`
- `effective_config_test.json`
- `zero_intervention_bit_equivalence.json`
- `selector61_server_test.json`
- `baseline_controls.json`
- `immutable_run_test.json`
- `source_manifest.json`

以上文件与审计原文一并归档到 GitHub `fsccl61/stage1b/`。

