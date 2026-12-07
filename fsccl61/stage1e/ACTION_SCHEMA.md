# FSCCL-61 完整动作 schema（Stage 1E）

- 权威定义：`src/approach/glia61/action_schema.py`
- Schema 名：`fsccl61_full_action_v1`
- Fingerprint：`e55d4474a45fc03f...`（由 `schema_fingerprint()` 对 schema 常量做 SHA256）
- 状态：唯一权威定义，禁止任何下游模块复制或另立 schema

## 1. 为什么需要完整 schema

Stage 1D 的行为审计、dose bank 与 shuffle replay 只处理三个标量（`distill_mult`/`apg_blend`/`lr_mult`）。但 `Glia40Controller.apply_layer_scales()` 会把动作中的 `layer_scales` 四分量直接乘到 `layer1.`–`layer4.` 的梯度上——这是真实作用于 optimizer update 的动作维度。M12（Layer-wise Functional Consequence Map）正是通过这一维度实现机制。

因此，若晋级系统只读三个标量：

- 只改变 `layer_scales` 的候选无法被 Fixed-base 行为审计识别；
- 其 State-shuffled 对照不会重放这部分动作，反事实检验失效。

Stage 1E 定义唯一完整 schema，并让所有消费方强制使用它。

## 2. Schema 定义

完整动作共 **7 个有序分量**：

| 索引 | 键名 | 含义 | 中性值 | 运行时约束 |
|---:|---|---|---:|---|
| 0 | `distill_mult` | 蒸馏强度倍率 | 1.0 | clip [0.10, 1.50] |
| 1 | `apg_blend` | APG 混合系数 | 0.10 | clip [0.00, 1.00] |
| 2 | `lr_mult` | 学习率倍率 | 1.0 | clip [0.50, 1.50] |
| 3 | `layer_scale_0` | layer1 梯度缩放 | 1.0 | clip [0.50, 1.50]，均值归一到 1 |
| 4 | `layer_scale_1` | layer2 梯度缩放 | 1.0 | 同上 |
| 5 | `layer_scale_2` | layer3 梯度缩放 | 1.0 | 同上 |
| 6 | `layer_scale_3` | layer4 梯度缩放 | 1.0 | 同上 |

`BASE_FULL_VEC = [1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0]`。

`actions.jsonl` 每行结构（由 `Glia61Controller._write_action_log` 写入）：

```json
{"n": 1, "task": 0,
 "action": {"distill_mult": 1.0, "apg_blend": 0.2, "lr_mult": 1.0},
 "layer_scales": [1.3, 1.1, 0.9, 0.7],
 "neutral": false, "schema": "<fingerprint>"}
```

**不适用即显式中性**：若某机制不使用 `layer_scales`，日志仍写入 `[1,1,1,1]`，绝不省略该维度。

## 3. 统一消费链

所有下游必须从 `action_schema` 导入，不存在第二份 schema：

| 消费方 | 使用的 schema 能力 |
|---|---|
| `Glia61Controller.act` | `action_to_full_vec` + `is_neutral_full` 判定干预（layer-only 变化也算真实干预） |
| `Glia61Controller._write_action_log` | 写全 7 分量 + fingerprint |
| `behavior_audit.behavior_audit` | `log_to_full_vec`、`bank_sha256`、`sequence_sha256` |
| `policies.DoseMatchedShufflePolicy61` | `_read_action_log_bank`（N×7）、`bank_sha256`（与审计字节一致）、`full_vec_to_action` |
| `aggregate61.validate_run` | 校验审计 schema/fingerprint/action_keys/sequence hash |
| `selector61._counterfactual_check` | 校验 `sequence_changed` 与 `schema_fingerprint` |

## 4. 两种哈希，两个用途

- `bank_sha256`：顺序**无关**的 7 分量动作多重集哈希。用于证明 shuffle 保留了与候选完全相同的剂量（含 layer_scales）。审计侧与策略侧字节相同。
- `sequence_sha256`：顺序**敏感**的 7 分量动作序列哈希。用于证明 shuffle 真正改变了状态→动作配对：多重集相同但时序哈希不同。恒定序列或恒等置换会得到相同序列哈希，被聚合器判为 `dose_invalid` 拒绝。

## 5. 失败关闭

- 审计 schema 不是 `fsccl61_full_action_v1` → `behavior_audit_schema_not_full`；
- schema fingerprint 不匹配 → `behavior_audit_schema_fingerprint_mismatch`；
- action_keys 不完整 → `behavior_audit_action_keys_incomplete`；
- 缺 sequence hash → `behavior_audit_missing_sequence_sha256`；
- 控制与候选的 bank 哈希不同 / 序列哈希相同 / 干预频率或剂量超容差 → `dose_invalid`。

## 6. 测试

- `test_stage1d_server`：`test_layer_scales_only_is_real_behavior_change`（layer-only 变化被识别）、`test_layer_scales_change_bank_hash`（丢 layer 改变 bank）、`test_sequence_hash_detects_reordering`（同多重集不同时序哈希不同）；
- `test_stage1d_promotion_paths`：`ShuffleAuthenticityTest` 四类（真实重排、恒等置换拒绝、layer 丢失拒绝、bank 不匹配拒绝）+ 非恒定序列的 10/30/200ep 正向；
- `tests/test_stage1e_runtime.py`：真实策略代码（非合成 summary）验证 `M*-SHUF` 无 source 时 fail-closed、bank 完整 7 分量重放。
