# FSCCL-61 基线锁定

日期：2026-12-07
状态：DRAFT — 审计阶段，仅锁定读取口径，尚未启动 FSCCL-61 训练。

## 1. 唯一性能底座

```python
BASE_ACTION = {
    "distill_mult": 1.0,
    "apg_blend": 0.10,
    "lr_mult": 1.0,
}
```

H6_eff 冻结配置：

```text
lamb = 1.0
lambda_bi = 2.95
LEBT task scales = [1.0] * 10
LEBT start task = 5
APG start task = 6
APG blend = 0.10
APG old projection = 0.5
APG old mix = 0.75
TCTC geom = 0.0
```

有效配置哈希（`apply_policy()` 后，2026-12-07 计算）：

```text
e767c63c2fbd08f745c42d393d2bef2a426370eddeb08554e91f09b755dea94e
```

## 2. 协议

- 数据集：CIFAR-100，B0-Inc10，10 个任务；
- exemplar-free；
- 官方 train/validation 划分；
- 官方评价器；
- 不使用测试标签参与训练或控制；
- 不使用旧任务图像；
- 不输入 task ID、task index、epoch index 作为机制输入；
- 不使用未来任务信息；
- 不按固定任务时间表触发机制。

## 3. 已确认的参考结果

### H6_eff 200ep，3 seeds

- 总均值：`53.32`
- 逐任务均值：`[62.70, 41.43, 54.10, 43.43, 60.03, 46.30, 57.10, 51.47, 57.53, 59.07]`

### Official BiCyc 200ep，官方 5 seeds

- 总均值：`52.066`
- 逐任务均值：`[58.82, 38.16, 52.26, 41.64, 57.44, 45.40, 56.30, 53.14, 56.82, 60.68]`

### Official seeds 0/1/2

- 总均值：`51.883`
- 逐任务均值：`[58.43, 38.40, 52.10, 41.13, 57.73, 44.87, 56.40, 52.97, 56.50, 60.30]`

### H6_eff 30ep，3 seeds

来源：`runs_fsccl60/pipeline/30ep_h6_control/h6_eff_summary.json`

- A_last：`34.5033`（34.30 / 35.04 / 34.17）
- A_inc：`43.2467`
- Forget：`8.7433`

**FSCCL-61 的 30ep 基线只能使用该文件，不得使用 `runs_fsccl40/30ep/summary.json`（原始 H6，约 35.11）。**

### 历史 200ep 候选

- R44：`51.68`（51.64 / 51.33 / 52.06）
- R42：`51.79`（52.03 / 51.49 / 51.85）
- R44/R42 是 relaxed fallback 进入 200ep 的探索性候选，不是协议 Keep，也不作为 FSCCL-61 的性能底座。

## 4. 验收门槛（不得放宽）

### 10ep（seeds 0/1）

1. 运行时身份断言全部通过；
2. 两个 seed 均无性能崩溃；
3. `A_last >= H6_eff - 0.30pp`；
4. `A_inc >= H6_eff - 0.30pp`；
5. `Forget <= H6_eff + 0.50pp`；
6. 单任务 final 退化不超过 `1.0pp`；
7. 机制实际激活，且相对 fixed-base 有真实差异；
8. 不能仅凭动作 std 或状态—动作相关性晋级；
9. 功能预测能力明显无效者拒绝。

### 30ep（seeds 0/1/2）

1. `A_last >= H6_eff - 0.15pp`；
2. `A_inc >= H6_eff - 0.20pp`；
3. `Forget <= H6_eff + 0.20pp`；
4. 任一任务 final 均值不得低于 H6_eff 超过 `0.50pp`；
5. task-end acquisition 不得低于 H6_eff 超过 `0.75pp`；
6. 总体差异不能由单个 seed 支撑；
7. 至少一个 t2/t7/t5 短板有有意义改善；
8. 改善必须来自状态条件化，而非固定动作偏移或随机剂量；
9. 必须显示可复现的功能状态预测或功能后果学习能力。

### 200ep（seeds 0/1/2）

对每个任务 `i`：

```python
candidate_mean[i] > official5_mean[i]
paired_seed_wins[i] >= 2
```

十个任务全部满足才算达标。`A_last` 更高、最优 seed 更高、多数任务更高、Forget 更低，都不能替代该条件。

## 5. 禁止事项

- 禁止 relaxed fallback；
- 禁止用原始 H6 的 35.11 作为 30ep 基线；
- 禁止用 `CENTER=[0.6864,0.25,1.0]` 作为中性动作；
- 禁止在候选初始化时改写 H6 的损失权重或 task scales；
- 禁止用 `_meta` 启动环境变量代替 `effective_config`；
- 禁止覆盖已有 run 目录；
- 禁止把“运行成功”当作“研究成功”。

## 6. 待补

- [ ] H6_eff 10ep 同协议基线（seeds 0/1）从现有 run 重新汇总并锁定；
- [ ] Fixed-base 10ep/30ep 对照；
- [ ] State-shuffled 10ep 对照；
- [ ] 每个候选的 `runtime_identity.json`、`effective_config.json`、`config_hash.json`；
- [ ] 选择器单元测试记录。
