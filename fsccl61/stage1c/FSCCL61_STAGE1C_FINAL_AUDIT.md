# FSCCL-61 Stage 1C — Production Wiring & Gate 0 Closure 最终审计

- 日期：2026-12-07
- 执行者：Executor
- 工作树：`/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/fsccl61_dev`
- 分支：`fsccl61`
- Stage 1B 审计：`fsccl61/stage1b/FSCCL61_STAGE1B_FINAL_AUDIT.md`（commit `06e7a2a`；189 计数已在 Stage 1C 更正为 172）
- Stage 1C 代码提交：`7d5ac1c9d12d2c4c0131c77cae1947ecbf78ee6c`
- 机制训练：**0 个 R61-M01–M20 启动**

## 0. 总裁决

**Gate 0 仍为 HOLD，等待 Brain 重新裁决；Executor 不自行放行。**

Stage 1C 只执行 Brain 指定的四项。四项均已完成并有机器可读证据：

1. 正式 runner 已接入 FSCCL-61，并完成真实端到端冒烟；selector 在全链路上被实际调用，失败时 fail-closed。
2. Official5 五个官方 seed 的逐任务最终 accuracy、五 seed 均值与 paired mapping 已恢复。
3. H6_eff 30ep 使用冻结配置重新运行 seeds 0/1/2；三个锁定值 **34.5033 / 43.2467 / 8.7433** 均被复现，config hash 与来源可验证。
4. 零干预审计的 189/172 计数矛盾已核对：唯一有效的 optimizer step 数是 **172**；189 是旧表格的陈旧错误计数，已从 Stage 1B 审计表移除。

本审计不把 Stage 1C 写成“Gate 0 PASS”。是否放行 M01–M20 由 Brain 裁决。

## 1. Task 1：正式 runner 接入 FSCCL-61

### 1.1 修改内容

`runners/run_t05_autoresearch.py` 已重写为唯一训练入口。旧 runner 中的硬编码 `BASE_ENV`、旧 `--env-json` 覆盖路径和直接 `main_incremental.main(argv)` 已删除。

当前强制流程：

```text
run_manager.run_stage()
  -> reserve_run_dir()（os.mkdir 原子占位，已存在即 FileExistsError）
  -> apply_policy61()（FROZEN_H6_EFF + 仅 GLIA_FSCCL61_* 机制参数）
  -> requested_config.json / effective_config.json / config_hash.json
  -> source_manifest.json / env.json / run_record.json
  -> training（main_incremental）
  -> 训练结束自动读取 acc_tag，写 summary.json
  -> selector61 实际执行，写 selector.json
  -> run_record.json 标记 COMPLETED；异常写 failure.json，目录保留
```

关键约束：

- 旧 `BASE_ENV` 不再存在；runner 源码中 `BASE_ENV =` 赋值数为 0。
- 机制配置只允许 `GLIA_FSCCL61_*`；直接传 `GLIA_LAMBDA_BI` 会抛 `ValueError`。
- 每个 run 在训练前由 `run_manager.run_stage()` 原子创建唯一目录；不覆盖已有 run，不删除失败目录。
- 训练结束后必须找到 `acc_tag-*.txt` 并生成 `summary.json`；找不到即失败。
- selector 总是被调用，没有 fallback、Top-K 或自动放宽阈值。
- 运行时身份由 `Glia61Controller` 在 `Appr.__init__` 写入 `runtime_identity.json`；runner 在训练后再次核对 arm、config hash、commit、act/observe 计数。

### 1.2 端到端冒烟

测试 arm：`R61-ZEROHOOK`（已有控制策略，零干预；不是 M01–M20）。协议：CIFAR-100，seed 0，1 epoch/task，10 tasks。

| 项目 | 结果 |
|---|---|
| run_id | `R61-ZEROHOOK_s0_3a4df32b78f2_2d93f81d692d_smoke4` |
| 状态 | `COMPLETED` |
| code commit | `3a4df32b78f2b2332d27667bfedc424e9ed3ffc5` |
| config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| source manifest | 142 tracked files，`manifest_sha256=70efec018cd603a7b978e10e1f7c3585287e26676b9595c327fa1ebbcedcd69b` |
| runtime identity | `requested=instantiated=R61-ZEROHOOK`，`act_count=223`，`observe_count=223`，`intervention_count=0`，`zero_probe=223` |
| identity 核对 | `runtime_identity_ok=true`，`identity_reason=ok_zero` |
| selector | 已调用；`keep=[]`，`fallback_used=false`，reason=`metrics: A_last` |
| 重复 run 测试 | 同 arm/seed/commit/config/tag 再次创建被 `FileExistsError` 拒绝 |
| 配置优先级测试 | H6 键 `GLIA_LAMBDA_BI` 被拒绝；`GLIA_FSCCL61_SMOKE` 被接受 |

冒烟只证明“run_manager → identity/config → training → summary → selector”全链路生效；1 epoch 的 `R61-ZEROHOOK` 指标远低于 H6_eff 10ep，因此 selector 按 `A_last` 拒绝它是预期行为，不是流水线失败。没有启动任何 M01–M20。

机器可读证据：`fsccl61/stage1c/end_to_end_runner_smoke.json`。

## 2. Task 2：Official5 逐 seed paired baseline

来源：`/data/hxz/official_repro/full_budget_repro_v1/official/phase_summary.json` 与五个 seed 的 `acc_tag` 最后一行；两者逐元素核对一致。

### 2.1 五个官方 seed 的最终 accuracy（%）

| seed | T0 | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 | T9 | A_last |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 58.9 | 37.2 | 50.1 | 41.0 | 60.7 | 45.4 | 56.7 | 53.7 | 56.3 | 61.0 | 52.10 |
| 1 | 61.2 | 39.7 | 52.5 | 40.7 | 54.8 | 45.5 | 56.5 | 53.2 | 56.3 | 59.8 | 52.02 |
| 2 | 55.2 | 38.3 | 53.7 | 41.7 | 57.7 | 43.7 | 56.0 | 52.0 | 56.9 | 60.1 | 51.53 |
| 3 | 59.0 | 36.8 | 52.7 | 42.3 | 56.6 | 46.4 | 55.6 | 53.0 | 56.6 | 60.9 | 51.99 |
| 4 | 59.8 | 38.8 | 52.3 | 42.5 | 57.4 | 46.0 | 56.7 | 53.8 | 58.0 | 61.6 | 52.69 |
| **mean** | **58.82** | **38.16** | **52.26** | **41.64** | **57.44** | **45.40** | **56.30** | **53.14** | **56.82** | **60.68** | **52.066** |

官方五 seed 的 `A_inc=66.854`、`Forget=16.4311`（逐 seed 值见 JSON）。

### 2.2 Paired mapping

候选 seed 0/1/2 与官方 seed 同号配对：

```text
candidate 0 -> official 0
candidate 1 -> official 1
candidate 2 -> official 2
```

`check_200ep` 的规则保持原样：每个 task 的候选均值必须严格大于官方五 seed 均值，且该 task 在 3 个 paired seeds 中至少 2 个胜出。官方均值使用五个官方 seed 的均值；paired wins 只使用官方 seed 0/1/2。没有用总体均值替代逐任务配对，也没有在缺 seed 时视为通过。

机器可读证据：`fsccl61/stage1c/official5_paired_baseline.json`（含 `seeds`、`mean_final`、`per_task`、`paired_seed_pairs`）。当前没有 200ep 候选，因此本轮没有执行 200ep Keep，也没有声称任何候选通过。

## 3. Task 3：H6_eff 30ep 基线身份

### 3.1 旧运行为什么不能直接作为身份

旧目录 `runs_fsccl60/pipeline/30ep_h6_control/H6/{s0,s1,s2}` 的 `_meta` 中 `glia_env` 是 **legacy BASE_ENV**：

```text
GLIA_LAMBDA_BI=1
GLIA_APG_BLEND=0.25
GLIA_APG_START_TASK=5
GLIA_LEBT_LAMBDA_TASK_SCALES=0.339,...,1.0339
```

这不是冻结 H6_eff。旧 `_meta` 没有 config hash，也没有 FSCCL-61 identity。因此不能把旧目录或当前 `2d93...` 直接填进历史记录，声称是旧运行的身份。旧目录只保留为历史结果来源。

### 3.2 冻结 H6_eff 30ep 重跑

使用冻结 H6_eff 配置（`GLIA_LAMBDA_BI=2.95`、LEBT scales 全 1.0、APG blend 0.10/start 6），在 `runs_fsccl61/stage1c/h6eff_30ep` 重跑 seeds 0/1/2，30 epochs/task，10 tasks。纯 H6_eff 路径，无 controller。

| seed | T0 | T1 | T2 | T3 | T4 | T5 | T6 | T7 | T8 | T9 | A_last | A_inc | Forget |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 55.2 | 21.6 | 33.0 | 23.7 | 44.0 | 27.4 | 38.4 | 32.0 | 37.9 | 29.8 | 34.30 | 42.87 | 8.57 |
| 1 | 55.9 | 26.3 | 33.3 | 23.6 | 45.5 | 24.0 | 41.0 | 35.3 | 37.0 | 28.5 | 35.04 | 44.12 | 9.08 |
| 2 | 53.0 | 22.8 | 33.5 | 23.1 | 45.5 | 24.9 | 39.5 | 32.8 | 38.2 | 28.4 | 34.17 | 42.75 | 8.58 |
| **mean** | **54.70** | **23.57** | **33.27** | **23.47** | **45.00** | **25.43** | **39.63** | **33.37** | **37.70** | **28.90** | **34.5033** | **43.2467** | **8.7433** |

三个锁定值均复现：

- `A_last = 34.5033`
- `A_inc = 43.2467`
- `Forget = 8.7433`

### 3.3 身份

- config hash：`2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`
- 三个 seed 的 `config_hash.json` 全部一致。
- `effective_config.json` 与冻结 H6_eff 完全一致。
- 实际启动 commit：`3f95d998f43681a26ed92dc0bd05f5a129ec4090`。
- 该 commit 的 `src`、`fsccl61/pipeline`、`runners`、`tests` 与 Stage 1B 代码归档 `451b81165afbc469db7dcee750a2ecc75f3c91ad` 逐文件相同；`git diff 451b811..3f95d99 -- src fsccl61/pipeline runners tests` 为空。
- 源码 manifest：Stage 1B `fsccl61/stage1b/source_manifest.json`，133 code files，`manifest_sha256=6f93334c514038c4026dcbbc41a0b766879752db87b1c630960638a455865ef8`。

`config_hash.json` 和 `effective_config.json` 是 `apply_policy61()` 在 `Appr.__init__` 运行时写出的；legacy `_meta.glia_env` 只是初始化前的环境快照，不作为 identity。三个新 run 的 config hash 一致且与冻结配置一致，因此身份可验证。

`pipeline_fsccl61.H6_EFF_30EP.seeds` 已填入上述逐 seed 数据；30ep selector 现在可以真实执行 paired baseline 检查。

机器可读证据：`fsccl61/stage1c/h6_eff_30ep_baseline_identity.json`、`h6_eff_30ep_baseline.json`、`h6eff_30ep/per_seed_results.json`。

## 4. Task 4：零干预 189/172 计数核对

原始文件：`runs_fsccl61/stage1b/zero_equiv_v4/{A,B,C}/trace.jsonl`。

| 项目 | A | B | C |
|---|---:|---:|---:|
| 原始 trace 记录数 | 172 | 172 | 172 |
| canonical steps | 172 | 172 | 172 |
| optimizer training steps | 172 | 172 | 172 |
| `act_count` | —（纯 base） | 172 | 172 |
| `observe_count` | —（纯 base） | 172 | 172 |
| `intervention_count` | — | 0 | 0 |
| `zero_probe` hook | — | 0 | 172 |
| `acc_tag` 行数 | 7 | 7 | 7 |

逐 step 对齐：A/B 比较 172 个 step、0 个字段不一致；A/C 比较 172 个 step、0 个字段不一致。比较字段为 `task, epoch, batch_idx, loss, cls_loss, kd_loss, param_sha256, grad_sha256, optimizer_sha256, lr`。canonical trace SHA 三组均为 `f805f777428a506212ad94cd1b7316a0d87cd2fde2cb8b062d02901ffd4c5526`；`acc_tag` SHA 均为 `a5c47dd654c0deae8e14e1168237576421f0e2cd0dacf1cc96854cde1bd70ed1`。

### 189 是什么

`189` 是 Stage 1B 审计表中的陈旧手写计数，没有任何原始文件支持：

- 三个 `trace.jsonl` 都是 172 行；
- `zero_intervention_bit_equivalence.json` 的 `n_steps` 三项都是 172；
- `acc_tag` 只有 7 行（task 0–6）；
- 172 与 189 的 17 条差异无法对应到任何已记录的 eval、metadata 或 hook 类别。

因此 189 已退役，Stage 1B 审计表已改为 172，并附 Stage 1C 更正说明。没有把 189 用于任何下游 gate。

机器可读证据：`fsccl61/stage1c/zero_intervention_reconciliation.json`。

## 5. State-shuffled 处理

本轮没有使用 R44 模板控制冒充 R61 的 State-shuffled 对照，也没有把 R44 结果追认为 R61 反事实。

后续规则保持不变：

1. 候选先产生自己的真实动作日志。
2. 对每个候选、每个 seed 构造 replay：保留动作边际分布、干预频率和总剂量，只破坏“当前功能状态—历史记忆”的配对。
3. 候选与 replay 使用相同 seed、相同训练协议。
4. 候选必须超过该反事实，才允许进入正式 10ep Keep。

当前 M01–M20 尚未实现，因此本轮没有候选动作日志，也没有构造或声称任何 R61 State-shuffled 结果。

## 6. Stage 1B 证据是否被破坏

Stage 1C 只修改 `runners/run_t05_autoresearch.py` 和 `fsccl61/pipeline/pipeline_fsccl61.py` 的基线段；`src` 训练代码未改。Stage 1B/1C code manifest 对比：

- 133 个 code files 集合完全相同；
- 唯一 hash 变化是 `runners/run_t05_autoresearch.py`；
- `src` 全部文件 hash 不变。

因此 Stage 1B 的零干预等价、Fixed-base 一致性和身份测试证据没有被 Stage 1C 代码破坏。Stage 1C 重跑了 selector 14/14 测试（`OK`）和 `tests/test_glia61_infra.py` 8/8 测试（`OK`）。

## 7. Gate 0 条件核对

| 条件 | 状态 | 证据 |
|---|---|---|
| 正式 runner 已接入 FSCCL-61 | 完成 | `run_t05_autoresearch.py` 新流程；commit `3a4df32` |
| 真实端到端测试 | 完成 | `R61-ZEROHOOK_s0_..._smoke4`；selector 实际输出 |
| immutable run / identity / config hash / selector | 完成 | `end_to_end_runner_smoke.json` |
| Official5 逐 seed 与 paired mapping | 完成 | `official5_paired_baseline.json` |
| H6_eff 30ep 身份 | 完成 | `h6_eff_30ep_baseline_identity.json`；三 seed 复现 |
| 零干预 189/172 矛盾 | 完成 | `zero_intervention_reconciliation.json`；189 已退役 |
| Stage 1B 证据未被破坏 | 完成 | code manifest 仅 runner hash 变化；测试 14/14、8/8 |
| M01–M20 未启动 | 保持 | 0 个机制 run；`build_policy61("R61-M01")`/`M20` 仍抛 `NotImplementedError` |

**Gate 0 仍为 HOLD，等待 Brain 重新裁决。Executor 不自行放行，不启动 M01–M20。**

## 8. 附件

- `fsccl61/stage1c/end_to_end_runner_smoke.json`
- `fsccl61/stage1c/official5_paired_baseline.json`
- `fsccl61/stage1c/h6_eff_30ep_baseline_identity.json`
- `fsccl61/stage1c/h6_eff_30ep_baseline.json`
- `fsccl61/stage1c/zero_intervention_reconciliation.json`
- `fsccl61/stage1c/source_manifest.json`（133 code files，生成时 git status clean，head d18e0b5，`manifest_sha256=cfe6de12fa2f568c92fa0152fb64605d48f6f506db00bf3de257a4108309ecc5`）
- `runs_fsccl61/stage1c/h6eff_30ep/per_seed_results.json`
- Stage 1B 审计更正：`fsccl61/stage1b/FSCCL61_STAGE1B_FINAL_AUDIT.md`（189→172）

### 代码提交

- `5d9e49afc375c6c240bb61a97cf1e76cea6a2e98`：runner 接入 immutable run manager
- `89b1e4768e98c64c436242bbd4f73e12bfbee1e0`：acc_tag 解析修复
- `3a4df32b78f2b2332d27667bfedc424e9ed3ffc5`：run record 持久化 source manifest
- `cda7b20e9d2638e747bda22a27150b6ab82c49cc`：Stage 1B 189→172 更正
- `7d5ac1c9d12d2c4c0131c77cae1947ecbf78ee6c`：H6_eff 30ep seed 结构写入 pipeline
- Stage 1C 审计/产物提交：见本轮最终提交
