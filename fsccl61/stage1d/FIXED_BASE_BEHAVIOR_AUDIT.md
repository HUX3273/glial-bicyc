# FSCCL-61 Stage 1D — Fixed-base 行为差异审计

- 方法标识：`per_act_l1_vs_fixed_base_sequence`
- 状态：正式晋级门（10ep / 30ep / 200ep 全部强制）
- 依据：`fsccl61/pipeline/behavior_audit.py`

## 1. 问题背景

Stage 1C 的 runner 在 summary 中把 `fixed_base_behavior_delta` 硬编码为 `0.0`。selector 的 `check_10ep()` 要求该字段 `>= 1e-6`，导致任何候选即使产生真实行为差异也会被常量字段否决。Stage 1D 删除该常量，改为从真实动作日志计算。

## 2. 数据来源（唯一）

唯一来源是 `Glia61Controller.act` 逐 act 写入的 `actions.jsonl`：

```json
{"n": 1, "task": 0,
 "action": {"distill_mult": 1.0, "apg_blend": 0.20, "lr_mult": 1.0},
 "neutral": false}
```

索引必须从 1 连续递增；动作必须包含 `distill_mult`/`apg_blend`/`lr_mult` 三个键且为有限值。任何解析失败 → 拒绝。

## 3. 计算方法

逐 act 计算候选动作与 Fixed-base 参考动作的 L1 距离：

```
step_l1[i] = Σ_k |a_i[k] - r_i[k]|
mean_abs_delta = (1/N) Σ_i step_l1[i]
```

其中参考动作 `r` 来自：

- 真实 R61-FIXED 动作日志（`--fixed-base-log`，`reference_provenance=FIXED_BASE_ACTION_LOG`），其每一步必须是中性动作，否则拒绝；或
- 声明常量 `BASE_ACTION = {distill_mult:1.0, apg_blend:0.10, lr_mult:1.0}`（`reference_provenance=BASE_ACTION_CONSTANT`）。

审计输出包含：

- 候选动作序列与 `candidate_action_log_sha256`；
- Fixed-base 参考来源与 `reference_sha256`；
- 逐 step 差异表 `per_step`（含每 step 的 `l1`、逐分量绝对差、`neutral`）及其 `per_step_sha256`；
- 干预次数与干预频率（`dose.intervention_count`、`dose.intervention_fraction`）；
- 逐 step 与总剂量（`total_l1`、`mean_step_l1`）；
- 顺序无关动作多重集哈希 `dose_bank_sha256`。

## 4. 与"动作方差"的严格区分

该字段是**相对固定参考的动作距离**，不是候选动作自身的方差。恒定偏离 Fixed-base 的序列（如每步都是 `[1.0, 0.20, 1.0]`）方差为零，但 `mean_abs_delta = 0.10`，会被正确识别为有行为差异。测试 `test_deviation_is_not_variance` 明确覆盖该情形；`test_neutral_log_has_zero_delta` 覆盖真正无差异（全中性）情形。

## 5. 下游一致性链

1. runner 训练后调用 `behavior_audit()`，把完整审计写入 `behavior_audit.json`，并在 summary 中写入 `fixed_base_behavior_delta = audit["mean_abs_delta"]`（**无硬编码**）。
2. `aggregate61.validate_run()` 重新读取 `behavior_audit.json`，逐文件核对 SHA256、动作日志 SHA256，并确认 summary 声明的 delta 与审计值一致（误差 <= 1e-9），否则以 `declared_behavior_delta_not_from_audit` 拒绝。
3. 聚合候选的 `fixed_base_behavior_delta` 取所有 required seed 的最小值，任何 seed 无差异都会拉低到拒绝阈值以下。
4. selector 的 `check_10ep/30ep/200ep()` 均以 `>= 1e-6` 判定，无差异 → `fixed_base_behavior = no_difference` → 拒绝。

## 6. 测试覆盖

- `test_neutral_log_has_zero_delta`：全中性日志 delta=0，n_changed=0；
- `test_deviation_is_not_variance`：恒定偏离序列 delta=0.20，n_changed=全部；
- `test_non_neutral_reference_rejected`：非中性 Fixed-base 参考被拒绝；
- `test_bank_hash_is_order_independent`：顺序无关哈希与策略端 `action_bank_sha256` 字节一致；
- `test_fixed_base_zero_rejected` / `PromotionPathTest.test_fixed_base_no_behavior_difference_rejected`：无行为差异的候选在 selector 与聚合全链路被拒绝。

全部为合成数据，不训练网络，不启动 M01–M20。
