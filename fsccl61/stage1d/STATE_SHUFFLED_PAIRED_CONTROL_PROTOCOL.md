# FSCCL-61 Stage 1D — State-shuffled 配对反事实协议

- 版本：`dose_matched_state_replay_v1`
- 状态：正式晋级门（10ep / 30ep / 200ep 全部强制）
- 适用对象：每个机制候选的每一个 required seed

## 1. 目的

State-shuffled 反事实用于检验候选的增益是否确实来自"当前功能状态与历史功能记忆的条件化配对"，而不是来自干预剂量本身。若把候选的动作多重集原样保留、只打乱其与状态的对应关系后仍能获得同等收益，则该候选不具备状态条件化机制价值，必须被拒绝。

**不使用 R44 或任何历史模板 bank 冒充 R61 的 State-shuffled 对照。** 每一个反事实都由候选自己的真实动作日志生成。

## 2. 反事实构造（每候选、每 seed 独立）

### 2.1 剂量来源

反事实的动作 bank 直接读取候选的真实动作日志 `actions.jsonl`（由 `Glia61Controller.act` 逐 act 写入）：

- 动作多重集（action multiset）逐元素相同；
- 干预次数（intervention_count）相同；
- 每 step 的 L1 剂量与总剂量相同；
- bank 的顺序无关哈希 `dose_bank_sha256` 必须与候选一致。

### 2.2 只破坏的对应关系

`DoseMatchedShufflePolicy61.act(state)` **故意忽略当前 `state`**，按置换后的顺序从 bank 取动作。因此：

- 保留：动作边际分布、干预频率、总剂量；
- 破坏：当前功能状态 ↔ 历史功能记忆的配对关系。

### 2.3 配对运行记录（可核验）

每个 `-SHUF` 控制的 `run_record.json` 必须声明：

```json
"shuffle": {
  "source_run_id": "<候选的 run_id>",
  "source_action_log": "<候选 actions.jsonl 路径>",
  "source_action_log_sha256": "<候选动作日志 SHA256>",
  "dose_bank_sha256": "<与候选相同的顺序无关剂量哈希>",
  "n_bank_steps": <候选 act 数量>
}
```

`aggregate61._counterfactual()` 逐 seed 核对：

1. `source_run_id` 指向本候选该 seed 的唯一 run；
2. `source_action_log_sha256`、`dose_bank_sha256`、`n_bank_steps` 与候选一致；
3. 控制 run 的 config hash / commit / source manifest / mechanism config 与候选一致；
4. 控制 run 的 `intervention_fraction`、`mean_step_l1` 与候选差值在容差内（`DOSE_FRAC_TOL=0.02`、`DOSE_L1_TOL=0.02`）；
5. 控制 run 本身是 `COMPLETED`、无 `failure.json`、identity 有效。

任何一项不满足 → 该 seed 记为 `missing_seed` / `invalid_seeds`，反事实块 `complete=False`。

## 3. 晋级判定

selector 的 `_counterfactual_check()` 对每一个 required seed 独立判定，候选必须**同时**满足：

- `A_last > control.A_last`（严格超过反事实，无容差）；
- `Forget <= control.Forget`（不得比反事实更差遗忘）。

控制 arm（`H6`、`H6_EFF`、`R61-FIXED`、`R61-PURE`、`R61-ZEROHOOK`、`R61-SHUFFLE`）自身不参与反事实检验。研究候选 `R61-M*` 及其 `-SHUF` 控制不会因 arm 名被误跳过。

**10ep 也强制该门**：`check_10ep()` 在 seed set、metrics、identity、behavior、functional prediction 之后立即调用 `_counterfactual_check(SEEDS_10)`。状态条件化机制的增量价值在 10ep 就必须被证明，不留到 30ep。

## 4. fail-closed 行为

以下任一情况一律拒绝，无 fallback、无 Top-K、无自动放宽：

- 反事实块缺失或 `protocol` 不匹配；
- 任一 required seed 缺控制 run / 重复控制 / 配对来源不是本候选；
- dose 校验失败（bank 哈希不符、干预频率或剂量超容差）；
- 控制 run 身份不一致；
- 候选未严格超过反事实，或遗忘更差。

## 5. 测试覆盖

- 单元级：`test_stage1d_server.PromotionGateTest`（缺反事实、不达标、dose 无效）；
- 聚合级：`test_stage1d_promotion_paths`（10/30/200ep 配对正向、不达标拒绝、未配对拒绝）；
- 全部使用合成 run 与合成 summary，不训练网络、不启动 M01–M20。
