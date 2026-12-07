# FSCCL-61 Stage 1E — 完整动作空间与 State-shuffled 真实性修复 最终审计

- 日期：2026-12-07
- 执行者：Executor
- 提审基线（Stage 1C）：`39ddb51a35d032a71c26b6578fc83678ee68753c`
- Stage 1E 代码提交：`d8a50b03909b79d01dc5ed6c5da80715cbd7c89c`
- 完整测试证据提交：`692077636c29ebcdc9add57c453545beb64a2994`
- Source manifest 提交：`8e64323585769a0a55235e9c6e6ba70f021ff8c3`
- 最终 HEAD：包含本审计文档的提交（Stage 1C 基线之后共 9 个提交；最终提交仅新增审计/协议文档与 clean-worktree 证据，不改动任何代码、schema 或阈值）；生成证据时 HEAD 与最终 HEAD 的区别见 `clean_worktree_evidence.json`。
- 机制训练：**0 个 R61-M01–M20 启动**；无 GPU 训练

## 0. 总裁决

**Gate 0 继续 HOLD，等待 Brain 重新裁决。Executor 不自行放行。**

Stage 1E 只修复 Brain 指出的两个实质缺口——完整动作空间与 shuffle 真实性——并校准证据 provenance。Stage 1D 主体保留；聚合器、阈值、H6_eff、20 个机制定义均未改动。

## 1. Task 1：统一完整动作 schema

### 1.1 唯一权威定义

新增 `src/approach/glia61/action_schema.py`，schema `fsccl61_full_action_v1`，fingerprint `e55d4474a45fc03f...`。完整动作 7 分量：三标量（`distill_mult`/`apg_blend`/`lr_mult`）+ 四层梯度缩放（`layer_scale_0..3`，中性 `[1,1,1,1]`）。详见附件 `ACTION_SCHEMA.md`。

`layer_scales` 之所以必须纳入：`Glia40Controller.apply_layer_scales()` 会把四分量分别乘到 `layer1.`–`layer4.` 梯度上，是真实作用于 optimizer update 的维度；M12 的机制正依赖此维度。

### 1.2 全链路统一

| 消费方 | 改动 |
|---|---|
| `Glia61Controller.act` | 用 `is_neutral_full` 判定干预——**只改 layer_scales 也算真实干预**，不再被误判为中性 |
| `Glia61Controller._write_action_log` | 始终写全 7 分量；不适用维度显式写 `[1,1,1,1]`，不静默省略 |
| `behavior_audit.py` | 从 schema 导入，逐分量 7 维 L1 差异、边际分布、剂量；输出 `schema`/`schema_fingerprint`/`action_keys`/`dose_sequence_sha256` |
| `policies.DoseMatchedShufflePolicy61` | bank 升为 (N,7)；`bank_sha256` 委托给同一 schema（与审计字节一致）；`act()` 返回含 layer_scales 的完整动作 |
| `aggregate61.validate_run` | 强制审计 schema/fingerprint/action_keys/sequence hash 全部匹配，否则拒绝 |
| `selector61._counterfactual_check` | 追加 `sequence_changed` 与 `schema_fingerprint` 校验 |

### 1.3 消除 shuffle fallback（Brain 重点关切）

`DoseMatchedShufflePolicy61` 新增 `require_source` 参数；`build_policy61("R61-M*-SHUF")` **无条件** `require_source=True`，彻底删除研究候选反事实的合成随机 bank 回退分支。正式 runner 也对 `*-SHUF` 无条件设置 `GLIA_FSCCL61_SHUFFLE_REQUIRE_SOURCE=1`（双保险）。运行时测试 `test_candidate_shuffle_requires_real_source` 证明：M12-SHUF 无真实 source 时立即抛 `ValueError`，fail-closed。

### 1.4 测试

- `test_layer_scales_only_is_real_behavior_change`：只改 layer_scales 时 delta=0.8、intervention=全部、标量分量 delta=0；
- `test_layer_scales_change_bank_hash`：丢弃 layer_scales 会改变 bank hash；
- `test_candidate_shuffle_replays_full_seven_components`（真实策略代码）：候选日志四层缩放完整进入 (N,7) bank，bank hash 等于审计剂量 hash，发出的每个动作含 4 个 layer_scales。

## 2. Task 2：证明 shuffle 真正破坏配对

### 2.1 两种哈希

- `bank_sha256`：顺序无关的 7 分量多重集哈希——证明 shuffle 保留与候选完全相同的剂量（含 layer_scales）；
- `sequence_sha256`：顺序敏感的 7 分量序列哈希——证明 shuffle 真正改变了状态→动作配对。

聚合器的 `dose_valid` 现在要求：`bank_multiset_match=True` **且** `sequence_changed=True` 且干预频率/剂量在容差内。selector 双保险检查 `sequence_changed` 与 `schema_fingerprint`。

### 2.2 非恒定动作序列

Stage 1D 的正向测试用 `[MECH_ACTION]*20`（恒定），反转后相同，未真正打乱配对。Stage 1E 改用 `nonconstant_actions()`：三标量随 step 变化（如 apg_blend 0.12→0.208），layer_scales 按相位轮换（1.2/0.8），同一函数生成候选与配对控制，保证多重集相同、时序不同。10/30/200ep 正向测试全部使用非恒定序列。

### 2.3 负向测试（fail-closed）

`ShuffleAuthenticityTest`（5 项）：

| 测试 | 构造 | 期望 |
|---|---|---|
| `test_replay_changes_order_but_keeps_full_multiset` | 反转非恒定序列 | 序列哈希不同、bank 哈希相同、7 分量齐全 |
| `test_identity_permutation_rejected` | 控制用与原序列完全相同 | `dose_invalid`、`sequence_changed=False` |
| `test_layer_scales_dropped_rejected` | 控制丢失 layer_scales | `bank_multiset_match=False` |
| `test_bank_mismatch_rejected` | 声明 bank hash 不匹配 | `bank_multiset_match=False` |
| 另含 `test_sequence_hash_detects_reordering` | 同多重集不同顺序 | sequence hash 不同 |

## 3. Task 3：最终证据校准

### 3.1 在最终代码 commit 重跑

三个证据不一致已修正：

- Stage 1D 的 `stage1d_test_evidence.json` 曾记录 `commit_at_test=521d3ed`，但其中的 promotion 测试文件在 `2f51a6f` 才提交——无法独立重建当时源码状态。
- Stage 1D 的 `clean_worktree_evidence.json` 记录 HEAD `4d2b952`，最终 HEAD 为 `f6257f2`。

Stage 1E 的做法：先提交全部代码得到稳定 commit `d8a50b0`，**在该 commit 上重跑全部测试**，证据 JSON 记录 `commit=d8a50b0`、`worktree_clean_at_test=true`、Python 3.10.20 / numpy 1.26.4，并列出每个测试名称与 PASS/FAIL（非仅总数）。该证据文件随后单独提交（`6920776`）。

### 3.2 测试结果

| 模块 | 测试数 | 结果 |
|---|---:|---|
| `test_stage1d_server` | 23 | OK |
| `test_pipeline61_server` | 15 | OK |
| `test_stage1d_promotion_paths` | 11 | OK |
| `test_glia61_infra.py`（discover） | 8 | OK |
| `test_stage1e_runtime.py`（discover，真实策略代码） | 4 | OK |
| **合计** | **61** | **0 failures** |

### 3.3 Source manifest

`fsccl61/stage1e/source_manifest.json`：clean tree 生成，HEAD `6920776`，139 code files（Stage 1D 为 137，新增 `action_schema.py` 与 `test_stage1e_runtime.py`），`manifest_sha256=40f2198872268192...`，记录 `action_schema.fingerprint=e55d4474...` 与 `code_commit_under_test=d8a50b0`。生成后单独提交（`8e64323`）。

### 3.4 Clean worktree 证据

`fsccl61/stage1e/clean_worktree_evidence.json` 明确区分：

- `head_at_evidence_generation`：生成证据时的 HEAD；
- `final_head`：最后一个证据提交后的 HEAD；
- `worktree_clean`：生成时 worktree 是否 clean；
- 说明最后一个提交仅新增证据文件，不触碰任何代码/schema/阈值。

## 4. 禁止事项核对

| 禁止项 | 状态 |
|---|---|
| 不启动 M01–M20 | 保持：0 个机制 run，`build_policy61("R61-M01")` 仍抛 NotImplementedError |
| 不启动任何正式网络训练 | 保持：全部为合成 run 目录与策略单元测试，无 GPU |
| 不改变 H6_eff | 保持：`config.py` diff 为空 |
| 不修改 10/30/200ep 阈值 | 保持：阈值行 diff 为空（0.30/0.30/0.50、0.15/0.20/0.20、-0.50/-0.75、wins>=2） |
| 不放宽 State-shuffled 判据 | 保持：新增 `sequence_changed`/schema 校验，严格收紧 |
| 不使用合成随机动作替代候选真实动作 | 保持：`M*-SHUF` 强制真实 source，回退分支已删除 |
| 不删除/覆盖历史 run | 保持：`run_manager.reserve_run_dir` 原子占位不变 |
| 不重做 Stage 1B/1C 基础设施 | 保持：仅改晋级 related 文件与新增 schema/runtime 测试 |

## 5. 交付物清单

- `src/approach/glia61/action_schema.py`：唯一完整 schema
- `src/approach/glia61/controller.py`、`policies.py`：完整 schema 写入/干预判定/shuffle 重放与 fallback 消除
- `fsccl61/pipeline/behavior_audit.py`、`aggregate61.py`、`selector61.py`：7 维审计、序列校验、双保险门
- `runners/run_t05_autoresearch.py`：shuffle block 写入完整 dose/sequence hash
- `fsccl61/pipeline/test_stage1d_server.py`（23）、`test_pipeline61_server.py`（15）、`test_stage1d_promotion_paths.py`（11）、`tests/test_stage1e_runtime.py`（4）
- `fsccl61/stage1e/stage1e_test_evidence.json`、`source_manifest.json`、`clean_worktree_evidence.json`
- `fsccl61/stage1e/ACTION_SCHEMA.md`、本文件

## 6. 裁决请求

**Gate 0 仍为 HOLD。** Stage 1E 已完成 Brain 指定的两项真实性修复与证据校准。请 Brain 独立复核。若通过，授权范围为 M01–M20 的 10ep 并行筛选，不进入 30ep/200ep。Executor 不自行解除 Gate 0，不启动任何机制。
