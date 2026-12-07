# FSCCL-61 Stage 1F — 日志完整性与 Selector fail-closed 收尾 最终审计

- 日期：2026-12-07
- 执行者：Executor
- 提审基线（Stage 1C）：`39ddb51a35d032a71c26b6578fc83678ee68753c`
- Stage 1F 代码提交：`7453738cbc8b96cd29d037b0d842b6fac2d329b0`
- 证据生成脚本/证据提交：`be4a1b942e0e5cbe0bba2e8941de7ea866b4f1f3`
- 最终 HEAD：包含本审计文档的提交（Stage 1C 基线之后的提交链末段；最终提交仅新增审计文档与 clean-worktree 证据，不改代码/schema/阈值）
- 机制训练：**0 个 R61-M01–M20 启动**；无 GPU 训练

## 0. 总裁决

**Gate 0 继续 HOLD，等待 Brain 独立复核与裁决。Executor 不自行放行。**

Stage 1F 只修复 Brain 指出的三个剩余审计缺口：日志完整性强制验证、selector 严格 fail-closed、状态—动作配对真实性与逐测试名称证据。Stage 1D/1E 主体全部保留；聚合器、7 维 schema、阈值、H6_eff、20 个机制定义均未改动。

## 1. Task 1：强制完整动作日志

### 1.1 严格解析函数

`action_schema.py` 新增 `log_to_full_vec_strict()`（Brain 允许的区分做法）：

- `layer_scales` 必须显式存在、为 4 元素列表、全部有限；
- `record["schema"]` 必须精确等于当前 `schema_fingerprint()`；
- 任一违规抛 `ValueError`，**绝不默认补中性**。

保留 `log_to_full_vec()` 的中性默认仅供 schema 工具/检查用途；正式审计不使用它。

### 1.2 审计层

`behavior_audit.read_action_log(strict=True)`（默认严格）改用严格解析：

- 每行必须有完整 4 个 layer_scales 与匹配 schema，否则拒绝；
- `behavior_audit()` 输出 `n_layer_explicit`，并在严格模式下断言 `n_layer_explicit == n_steps`，否则拒绝。

### 1.3 聚合层

`aggregate61.validate_run()` 从**权威审计文件**（非 compact summary 视图）读取 `n_layer_explicit`，要求 `n_layer_explicit == n_steps`，否则 `incomplete_action_log:{explicit}_of_{steps}_explicit` 拒绝。候选与 State-shuffled 控制执行同一检查。

### 1.4 测试

`tests/test_stage1f_log_integrity.py`（8 项）覆盖：缺 layer_scales、错误长度、NaN/Inf、错误 fingerprint、缺 schema 字段——全部拒绝；完整日志记录数断言；schema helper 默认与严格审计的区别。

`test_stage1d_promotion_paths.test_candidate_audit_missing_explicit_layers_rejected`：聚合层对 `n_layer_explicit < n_steps` 的 run 返回 REJECTED 且无 selector 裁决。

## 2. Task 2：Selector 严格 fail-closed

`selector61._counterfactual_check()` 改为：

```python
if dose_check.get("dose_valid") is not True:        reject("dose_invalid")
if dose_check.get("sequence_changed") is not True:  reject("sequence_unchanged")
if ("schema_fingerprint" not in dose_check
        or dose_check["schema_fingerprint"] != SCHEMA_FINGERPRINT):
                                                    reject("schema_mismatch")
```

- `sequence_changed` 必须严格为 `True`（`1 is not True`，错误类型被拒）；
- `schema_fingerprint` 必须存在且精确匹配；
- 缺字段、错误类型、错误 fingerprint 全部拒绝。

新增 selector 负向单测：`test_10ep_missing_authenticity_fields_rejected`（缺 sequence_changed / 缺 schema_fingerprint）、`test_10ep_wrong_field_types_and_fingerprint_rejected`（`sequence_changed=1`、错误 fingerprint）。

## 3. Task 3：真实性与证据

### 3.1 状态—动作配对真实性

`tests/test_stage1f_log_integrity.StateActionPairingTest.test_shuffle_keeps_states_and_multiset_but_changes_pairing`：固定且可区分的状态序列 `STATE_A..F` + 非恒定 7 维动作序列 + 确定性置换 `[4,1,5,0,3,2]`，证明：

1. 状态序列不变（replay 在同一训练状态流上执行）；
2. 动作多重集不变（`bank_sha256` 相同）；
3. 时间顺序变化（`sequence_sha256` 不同，序列不同）；
4. 至少一个状态对应动作改变（`STATE_A` 处确定改变）；
5. 4 个 layer 分量全部保留。

### 3.2 逐测试名称证据

Stage 1E 证据 JSON 的 `tests` 数组为空，根因是 `unittest.TestSuite.run()` 会消费 `_tests` 列表，证据脚本在 run **之后**才收集 ID。新增 `fsccl61/pipeline/make_stage1f_evidence.py`：

- 在 `suite.run()` **之前**用 `collect_ids()` 递归收集测试 ID；
- 用 `importlib.util.spec_from_file_location` 从文件路径加载模块，避免 namespace-package 解析歧义；
- 每个测试记录 `name`、`status`（PASS/FAIL）、`id`；
- 记录 `commit`、`code_commit_under_test`、`worktree_clean_at_test`、Python/numpy 版本、`per_test_names_recorded=true`。

### 3.3 测试结果（在代码 commit `7453738` 上重跑）

| 模块 | 测试数 | tests 数组长度 | 结果 |
|---|---:|---:|---|
| `test_stage1d_server.py` | 25 | 25 | OK |
| `test_pipeline61_server.py` | 15 | 15 | OK |
| `test_stage1d_promotion_paths.py` | 12 | 12 | OK |
| `test_glia61_infra.py` | 8 | 8 | OK |
| `test_stage1e_runtime.py` | 4 | 4 | OK |
| `test_stage1f_log_integrity.py` | 8 | 8 | OK |
| **合计** | **72** | **72** | **0 failures** |

证据文件 `fsccl61/stage1f/stage1f_test_evidence.json`：`commit=7453738`、`code_commit_under_test=7453738`、`worktree_clean_at_test=true`、`all_pass=true`、每个模块 `tests` 数组非空且逐项 PASS。

### 3.4 Source manifest

`fsccl61/stage1f/source_manifest.json`：clean tree 生成，HEAD `be4a1b9`，141 code files（Stage 1E 139 + `make_stage1f_evidence.py` + `test_stage1f_log_integrity.py`），`manifest_sha256=75ed397c66134b03...`，记录 `action_schema.fingerprint` 与 `code_commit_under_test=7453738`。

### 3.5 Clean worktree 证据

`fsccl61/stage1f/clean_worktree_evidence.json` 明确区分生成时 HEAD 与最终 HEAD；最终提交仅新增审计文档与该证据，不改动任何代码/schema/阈值。

## 4. 硬约束核对

| 禁止项 | 状态 |
|---|---|
| 不启动 M01–M20 | 保持：0 个机制 run，`build_policy61("R61-M01")` 仍抛 NotImplementedError |
| 不启动正式网络训练 | 保持：全为合成 run 与生产代码单元测试，无 GPU |
| 不改变 H6_eff | 保持：`config.py` diff 为空 |
| 不修改 20 个机制定义 | 保持：机制定义零改动 |
| 不修改任何晋级阈值 | 保持：selector 阈值行 diff 为空（0.30/0.30/0.50、0.15/0.20/0.20、-0.50/-0.75、wins>=2） |
| 不放宽 State-shuffled 检查 | 保持：selector 与聚合层均收紧 |
| 不覆盖历史 run | 保持：`run_manager.reserve_run_dir` 原子占位不变 |
| 不重做 Stage 1D/1E 基础设施 | 保持：仅改日志验证/selector 严格性/测试与证据 |

## 5. 交付物清单

- `src/approach/glia61/action_schema.py`：新增严格日志解析 `log_to_full_vec_strict`
- `fsccl61/pipeline/behavior_audit.py`：严格日志审计 + `n_layer_explicit` 不变式
- `fsccl61/pipeline/aggregate61.py`：从权威审计文件校验显式完整记录数
- `fsccl61/pipeline/selector61.py`：authenticity 字段严格 fail-closed
- `fsccl61/pipeline/make_stage1f_evidence.py`：逐测试名称证据生成器
- `tests/test_stage1f_log_integrity.py`（8）：严格日志 + 状态—动作配对真实性
- 更新后的 `test_stage1d_server.py`（25）、`test_stage1d_promotion_paths.py`（12）
- `fsccl61/stage1f/stage1f_test_evidence.json`、`source_manifest.json`、`clean_worktree_evidence.json`
- 本文件

## 6. 裁决请求

**Gate 0 仍为 HOLD。** Stage 1F 已完成 Brain 指定的三项收尾修复。请 Brain 独立复核。按 Brain 裁决：若通过，将解除 Gate 0 并授权 M01–M20 的 10ep 并行筛选，严格按既定规则执行；30ep/200ep 仍须分别通过晋级门。Executor 不自行解除 Gate 0，不启动任何机制。
