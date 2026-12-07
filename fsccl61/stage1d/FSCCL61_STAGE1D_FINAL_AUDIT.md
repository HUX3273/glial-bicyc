# FSCCL-61 Stage 1D — Selector 晋级闭环修复 最终审计

- 日期：2026-12-07
- 执行者：Executor
- 提审基线（Brain 复核提交）：`39ddb51a35d032a71c26b6578fc83678ee68753c`（Stage 1C final）
- Stage 1D 代码提交：`521d3ed88df943ec730653a0b6d9991f67b6dbf1`
- 测试与证据提交：`2f51a6f6c1236e2ae728c3eea3ead36704c38ce6`
- Source manifest 提交：`819161ccd0fce93d9fe2e0fbfef68156aa081491`
- 工作树：clean（`git status --porcelain` 为空）
- 机制训练：**0 个 R61-M01–M20 启动**；无 GPU 训练；全部测试为合成数据

## 0. 总裁决

**Gate 0 继续 HOLD，等待 Brain 重新裁决。Executor 不自行放行。**

Stage 1D 只解决一个问题：让真正合格的 FSCCL 候选能够被正确评估和晋级，让不合格候选可靠被拒绝。Brain 点出的三项生产级晋级闭环缺陷（单 seed 自裁决、行为差异硬编码、State-shuffled 未入正式门）已全部修复，并补齐 10/30/200ep 正向晋级测试。Stage 1B/1C 证据保持有效，20 个机制定义、H6_eff 配置、10/30/200ep 阈值均未改动。

## 1. Task 1：跨 seed 聚合器

**新增** `fsccl61/pipeline/aggregate61.py`（584 行）。单 seed runner 只训练并写入不可变结果，不再单独作正式晋级裁决。

### 1.1 聚合规则

| stage | required seeds |
|---|---|
| 10ep | 0, 1 |
| 30ep | 0, 1, 2 |
| 200ep | 0, 1, 2 |

`aggregate_stage(stage, arm, run_root, baseline, baseline_config_hash, run_ids)` 逐 seed 收齐后：

1. 用 `validate_run()` 验证每个 run：`COMPLETED`、无 `failure.json`、summary/identity/behavior_audit 文件齐全且 SHA256 一致、final/task_end 为 10 个有限任务值、identity 的 arm/config hash/commit 与 record 一致、act/observe/intervention 计数有效。
2. 跨 seed 一致性：`config_hash`、`commit`、`source_manifest_sha256`、`mechanism_config_sha256` 四个键必须全部相同，否则 `REJECTED`。
3. 可选 `baseline_config_hash` 校验：候选 config hash 必须与冻结基线一致。
4. 构造完整候选 summary（各 seed 的 final/task_end 逐任务、A_last/A_inc/Forget 均值、mean_final 逐任务均值、identity/behavior/shuffle 证据），再调用 selector。

### 1.2 fail-closed 状态语义

- `COMPLETE`：完整 seed 集且内部一致，selector 已调用，裁决附在结果中；
- `INCOMPLETE`：缺 seed（含仍在 `RESERVED`/`STARTED` 的 pending run），不可晋级、不标失败、selector 不调用；
- `REJECTED`：重复 seed、失败 run、跨 seed 配置不一致、身份/审计/行为证据损坏，全部拒绝。

缺失、重复、失败、配置不一致四种拒绝路径均有测试覆盖。

### 1.3 runner 接入

`runners/run_t05_autoresearch.py` 在训练完成后写 `run_record.json`（COMPLETED），再调用 `aggregate_stage()`（`-SHUF` 控制只提供配对证据，`CONTROL_NO_PROMOTION`，不自晋级），把 `aggregation.json` 与 `selector.json` 落盘到 run 目录并记录在 run record 中。**单 seed 完成时若其他 seed 未齐，聚合状态为 INCOMPLETE 且无 selector 裁决。**

## 2. Task 2：Fixed-base 行为差异审计

**新增** `fsccl61/pipeline/behavior_audit.py`（187 行）；runner 中的硬编码 `fixed_base_behavior_delta = 0.0` 已删除。详见附件 `FIXED_BASE_BEHAVIOR_AUDIT.md`。

- 唯一数据来源是 `Glia61Controller.act` 逐 act 写入的真实 `actions.jsonl`；
- 逐 step L1 距离相对 Fixed-base 参考（真实 R61-FIXED 日志或声明的 `BASE_ACTION` 常量）；
- 保存动作序列、参考来源、逐 step 差异表及其 SHA256、干预次数/剂量、顺序无关 bank 哈希；
- 严格区分"相对固定参考的动作距离"与"动作方差"：恒定偏离序列方差为零但 delta=0.20，正确识别为有差异；
- `validate_run()` 逐文件重算 SHA256，并核对 summary 声明 delta 与审计值一致（误差 <= 1e-9），不一致以 `declared_behavior_delta_not_from_audit` 拒绝；
- 聚合候选取所有 seed 的最小 delta，任一 seed 为 0 都会拉低到拒绝阈值以下。

## 3. Task 3：State-shuffled 正式晋级门

selector 新增 `_counterfactual_check()`，聚合器新增 `_counterfactual()`；`policies.py` 新增 dose-matched shuffle 策略。详见附件 `STATE_SHUFFLED_PAIRED_CONTROL_PROTOCOL.md`。

- 每候选、每 seed 独立构造反事实，bank 来自候选自己的真实动作日志；
- 保留动作边际分布、干预频率、总剂量（bank 哈希 + 频率/剂量容差双重核验）；
- 只破坏当前功能状态与历史记忆的配对（shuffle 策略故意忽略 state）；
- 配对记录含 `source_run_id`、动作日志 SHA、bank SHA、步数，可逐 seed 核验；
- 候选必须 `A_last` 严格大于反事实且 `Forget` 不更差，否则拒绝；
- **10ep 也强制该门**（`check_10ep` 调用 `_counterfactual_check(SEEDS_10)`）；
- 未使用 R44 或任何历史模板 bank 冒充 R61 对照。

## 4. Task 4：正向/负向晋级测试

全部使用合成 summary 与受控 identity/不可变 run 目录，不训练网络、不启动 M01–M20。

| # | Brain 要求 | 覆盖测试 | 结果 |
|---:|---|---|---|
| 1 | 10ep 两 seed 正向通过 | `test_10ep_two_seed_positive`、`test_paired_control_enables_promotion`、`PromotionPathTest.test_10ep_two_seed_full_positive_path` | PASS |
| 2 | 10ep 缺 seed 拒绝 | `test_missing_seed_is_not_eligible`、`PromotionPathTest.test_10ep_missing_seed_rejected` | PASS |
| 3 | 30ep 三 seed 正向通过 | `test_30ep_three_seed_positive`、`PromotionPathTest.test_30ep_three_seed_full_positive_path` | PASS |
| 4 | 30ep 配置不一致拒绝 | `test_config_mismatch_rejected`、`test_manifest_mismatch_rejected`、`PromotionPathTest.test_30ep_config_mismatch_rejected` | PASS |
| 5 | 200ep 逐任务均值与 paired seed 正向 | `test_200ep_positive`、`test_200ep`、`PromotionPathTest.test_200ep_task_mean_and_paired_seed_positive_path` | PASS |
| 6 | State-shuffled 不达标拒绝 | `test_10ep_counterfactual_not_beaten`、`test_10ep_dose_invalid`、`test_no_control_blocks_promotion`、`PromotionPathTest.test_state_shuffled_not_beaten_rejected` | PASS |
| 7 | Fixed-base 无行为差异拒绝 | `test_fixed_base_zero_rejected`、`PromotionPathTest.test_fixed_base_no_behavior_difference_rejected` | PASS |

另含拒绝路径：重复 seed、失败 run、配置不一致、manifest 不一致、反事实未配对、seed 集合错误、metrics/identity 失败、per-task 退化、single-seed support、short-task 改进缺失，全部 fail-closed。

### 4.1 测试结果

| 模块 | 测试数 | 失败 | 结果 |
|---|---:|---:|---|
| `test_stage1d_server` | 20 | 0 | OK |
| `test_pipeline61_server` | 15 | 0 | OK |
| `test_stage1d_promotion_paths` | 7 | 0 | OK |
| `tests/test_glia61_infra.py` | 8 | 0 | OK |
| **合计** | **50** | **0** | **OK** |

环境：Python 3.10.20 / numpy 1.26.4（jittor_env）；机器可读证据 `fsccl61/stage1d/stage1d_test_evidence.json`。

## 5. 完成标准核对

| 条件 | 完成标准 | 状态 |
|---|---|---|
| 跨 seed 聚合 | 真实数据结构和缺失 seed 测试通过 | 完成：`aggregate61.py` + 聚合层测试 |
| Fixed-base 行为差异 | 来自真实动作日志，可复核 | 完成：`behavior_audit.py` + SHA 链 + 审计文档 |
| State-shuffled | 进入正式晋级判定 | 完成：`_counterfactual_check` 在 10/30/200ep 强制 |
| 正向晋级测试 | 10/30/200ep 均有正向通过案例 | 完成：三个 stage 聚合层正向全 PASS |
| 负向晋级测试 | 缺失、错误配置、反事实不通过均拒绝 | 完成：全部拒绝路径 PASS |
| 原有证据 | Stage 1B/1C 证据保持有效 | 完成：见第 6 节 |

## 6. Stage 1B/1C 证据未被破坏

`git diff 39ddb51..HEAD --stat` 显示 11 个文件变化，均为晋级系统实现与测试：

- 晋级逻辑/审计：`selector61.py`、`pipeline_fsccl61.py`、`aggregate61.py`（新）、`behavior_audit.py`（新）；
- 运行与策略：`runners/run_t05_autoresearch.py`、`src/approach/glia61/controller.py`、`src/approach/glia61/policies.py`；
- 测试：`test_pipeline61_server.py`、`test_stage1d_server.py`（新）、`test_stage1d_promotion_paths.py`（新）；
- 证据/清单：`stage1d_test_evidence.json`（新）、`source_manifest.json`（新）。

**未改动**：`src/approach/glia61/config.py`（H6_eff 冻结配置与 20 个机制定义）、`selector61.py` 的 10/30/200ep 阈值行（diff 为空：0.30/0.30/0.50、0.15/0.20/0.20、-0.50/-0.75、`wins>=2` 全部原值）、Stage 1B/1C 证据 JSON。`src/` 的两处改动仅为动作日志写入与 shuffle 策略，属晋级基础设施，不涉及模型训练或科学主线。infra 测试 8/8 通过。

## 7. Source manifest

`fsccl61/stage1d/source_manifest.json`：clean tree 生成，HEAD `2f51a6f`，137 code files（Stage 1C 为 133，新增 4 个 Stage 1D 文件），`manifest_sha256=1d7736d1e3dd8ba3...`，`status_clean=true`。

生成时 `git status --porcelain` 为空；manifest 生成后单独提交（`819161c`），保持工作树 clean。

## 8. 禁止事项核对

| 禁止项 | 状态 |
|---|---|
| 不启动 M01–M20 | 保持：0 个机制 run；`build_policy61("R61-M01")` 仍抛 NotImplementedError |
| 不改变 H6_eff | 保持：`config.py` 零改动 |
| 不修改 20 个机制定义 | 保持：机制定义零改动 |
| 不修改 10/30/200ep 阈值 | 保持：阈值 diff 为空 |
| 不使用 fallback/Top-K/自动放宽 | 保持：`fallback_used=false` 贯穿全部裁决 |
| 不删除/覆盖历史 run | 保持：`run_manager.reserve_run_dir` 仍原子占位、已存在即失败 |
| 不把合成测试写成真实实验 | 保持：证据 JSON `synthetic=true`，所有测试文件声明合成来源 |

## 9. 交付物清单

- `fsccl61/pipeline/aggregate61.py`：跨 seed 聚合器
- `fsccl61/pipeline/behavior_audit.py`：Fixed-base 行为差异审计
- `fsccl61/pipeline/selector61.py`：加入 seed-set 与 state-shuffled 门
- `fsccl61/pipeline/pipeline_fsccl61.py`、`runners/run_t05_autoresearch.py`：runner 闭环接入
- `src/approach/glia61/controller.py`、`policies.py`：动作日志与 shuffle 策略
- `fsccl61/pipeline/test_stage1d_server.py`（20）、`test_pipeline61_server.py`（15）、`test_stage1d_promotion_paths.py`（7）：测试
- `fsccl61/stage1d/stage1d_test_evidence.json`：50-test 机器可读证据
- `fsccl61/stage1d/STATE_SHUFFLED_PAIRED_CONTROL_PROTOCOL.md`：反事实协议
- `fsccl61/stage1d/FIXED_BASE_BEHAVIOR_AUDIT.md`：行为差异审计方法
- `fsccl61/stage1d/source_manifest.json`：更新后的源码清单
- 本文件：`fsccl61/stage1d/FSCCL61_STAGE1D_FINAL_AUDIT.md`

## 10. 裁决请求

**Gate 0 仍为 HOLD。** Stage 1D 已完成 Brain 指定的晋级闭环修复，请 Brain 依据上述证据重新裁决 Gate 0。Executor 不自行放行，不启动 M01–M20。
