# R374 — QMC-GC-C003 三路由因果拆分：native APG vs identity vs SGCP

**状态：** Brain 已完成源代码核查、数学/因果设计与控制变体接线；交 Executor 做 Stage 0/1/2/3 验证。  
**源代码父提交：** `91e770d405b23bce40eca71f30a82d5a5b7e99e3`（R371 SGCP）。  
**分支：** `brain/r374-apg-route-causal-control`。  
**性质：** 机制归因实验，不是新候选晋级，不是 hyperparameter search。  
**授权：** 按本任务书顺序执行；Stage 3 的 200ep 已由 Brain 在本任务书中预授权，但必须先完成并核验 Stage 0、Stage 1、Stage 2。性能门槛不用于阻断本归因实验，只有身份、实现、运行或数据完整性错误才停止。

---

## 0. Brain 裁决与需要回答的问题

R371 200ep × 3 seeds 已经证明：R371 的 (F_{last}) 改善主要来自历史峰值下降，而非终局准确率提高。

由 canonical 指标恒等式：

[
F_{last}=P_w-A_{last},qquad
Delta F_{last}=Delta P_w-Delta A_{last}.
]

R371 相对 B0-H6WEIGHT 的三 seed 均值：

| 协议 | (Delta P_w) | (Delta A_{last}) | (Delta F_{last}) |
|---|---:|---:|---:|
| P0 | −2.377pp | −1.247pp | −1.130pp |
| P3 | −5.587pp | −0.220pp | −5.367pp |

逐任务终局差异具有明确任务阶段结构：

| 协议 | 前半任务平均 candidate−B0 | 后半任务平均 candidate−B0 |
|---|---:|---:|
| P0 | +0.08pp（Task 1–5） | −2.58pp（Task 6–10） |
| P3 | +5.95pp（Task 1–10） | −6.39pp（Task 11–20） |

P3 后半段 10 个任务中，8 个任务三个 seed 全部低于 B0。R371 的 200ep SGCP 算子持续触发（P0 conflict 0.647–0.661、gate 约 0.29；P3 conflict 0.611–0.622、gate 约 0.24），但没有保住新任务学习能力。

**源码归因中的关键发现：** 在 `src/approach/bicyc_apg.py::_route_features()`，R371 的 SGCP 特殊分支先于原生 APG 路由，并在命中后提前返回。它不使用传入的 `P_np`，也不经过 `_apg_gate_open(t)` 或 `_apg_epoch` 窗口条件。因此 R371 不是“在 H6 原 APG 上叠加 SGCP”，而是用一个新的 plastic-gradient 规则替代了 native APG 路由。

两个原生时点不同：
- LEBT 从零基 task index 5 激活；
- frozen H6 native APG 从零基 task index 6 激活（`GLIA_APG_START_TASK=6`，epoch window 默认 0…999999）。

所以 R371 的 SGCP 在 native APG 原本尚未开启的第六个任务（零基 index 5）就已经生效，并且随后跳过原生 APG 的矩阵路由。

本实验不再试图通过调整 cosine 阈值、rank 或 gate 强度“修好”SGCP。要回答的是：**长期退化究竟来自 native APG 被替换、SGCP 的额外梯度修正，还是 QMC-GC+C003 这一共同底座？**

## 1. 三臂因果设计

所有臂共享同一 R371 源代码树、QMC Gaussian closure、C003 LEBT 路由、数据/协议/seed、损失、优化器、学习率、lambda、readout 和 evaluator。仅改变 plastic-channel routing：

| Arm | 精确 variant | Plastic-channel 语义 | 用途 |
|---|---|---|---|
| A | `QMC-GC-C003-APG` | C003 + QMC-GC + **原生 H6 APG 路由** | 新增 native-APG 对照 |
| B | `QMC-GC-C003-C019` | C003 + QMC-GC + **identity plastic channel，APG off** | APG-off/identity 对照 |
| C | `QMC-GC-C003-SGCP` | C003 + QMC-GC + **R371 SGCP 特殊梯度路由**，原生 APG 分支被绕过 | 已有 R371 实验臂 |

Arm A 的配置是 C003 的全部参数原样保留，只增加 `quadrature_state_mode="qmc_gaussian_closure"`；`use_sgcp=False`、`disable_apg_routing=False`。它不是新算法。Arm B 和 C 使用仓库已有 variant，不修改其实现。

### 1.1 可识别的因果对照

对每个指标 (M)，按相同 protocol、seed、budget 配对：

[
	au_{APG}=M(A)-M(B)
]

估计在 QMC-GC+C003 底座上恢复 native APG 相对 identity plastic channel 的作用；

[
	au_{SGCP}=M(C)-M(B)
]

估计在同一个 APG-off/identity 基准上加入 R371 SGCP 路由的额外作用；

[
	au_{replace}=M(A)-M(C)
=	au_{APG}-	au_{SGCP}
]

估计“native APG 路由”相对“SGCP 替代路由”的整体差异。

这三个对照共同区分：
1. 若 A 明显优于 B、C，而 B 与 C 接近：native APG 被绕过是主要问题，SGCP 本身额外伤害较小。
2. 若 B 明显优于 C：SGCP 修正本身在 identity 基础上也伤害 plastic acquisition。
3. 若 A、B、C 都在长预算退化且彼此差异小：问题更可能来自 QMC-GC+C003 共同底座或其他共享训练路径，不能继续归咎于 SGCP/APG 路由。
4. 若 A 优于 C，但 A 与 B 接近：SGCP 路由替代有害，但尚不能区分是 native APG 的收益还是 SGCP 的损害；结合 B−C 再判断。

**限制：** Arm C 的 SGCP 从 LEBT 起点开始（zero-based task 5），而 Arm A 的 native APG 从 zero-based task 6 开始。这个时间窗差异是待测路由机制的一部分，不应在本轮中手动对齐或修改。

## 2. 指标与预注册分析

所有指标只从完整 lower-triangular `acc_tag` task×task matrix 计算，统一使用当前分支 `src/official_metrics.py`。不得使用旧 `forget`、`avg_acc`、F9/F10/F19/F20 替代。

**主要终点：**
- (A_{inc})：跨阶段 seen-task accuracy 平均，主要反映持续获取能力；
- 每任务 diagonal (A_{i,i})：task (i) 结束时新任务获取；
- 对 APG 原生开启后的任务（zero-based (i\ge6)）单独汇总 diagonal 和按训练阶段的 seen-task row mean；
- (A_{last})、(P_w)、(F_{last})：终局和峰值/遗忘分解。

**次要终点：**
- 逐评估任务 (i) 的 peak stage、peak accuracy、final accuracy、(F_i)；
- (Delta F_i=F_i^{arm}-F_i^{B0}) 与类别加权贡献 (n_iDelta F_i/sum n_i)；
- terminal positive-task coverage；
- early/late half task deltas；
- 从 stage 1 到终局的 row mean trajectory。

每个协议、seed、arm 都报告绝对指标与配对差值，且对 A−B、C−B、A−C 分别计算。三个 seeds 仅用于配对描述和方向一致性，不把 n=3 结果包装成强统计推断。

**必须做的峰值恒等式核验：**

[
Delta F_{last} stackrel{?}{=} Delta P_w-Delta A_{last}.
]

若不成立，停止归因并修复 metric/matrix provenance。

## 3. Stage 0 — 代码身份与测试（无训练）

Executor 在本分支固定 HEAD 上执行：

1. 核验新增 variant `QMC-GC-C003-APG` 的配置等于 `candidate_h6_config("C003")`，唯一字段差异是 `quadrature_state_mode: off → qmc_gaussian_closure`。
2. 核验 `use_sgcp=False`、`disable_apg_routing=False`，且 C003 字段仍为：
   - `spectral_basis_mode="efm_grad"`
   - `use_adaptive_rank=True`
   - `min_rank=2, max_rank=12`
   - `use_soft_spectral_mask=True`
   - `use_continuous_gate=False, use_drift_refresh=False`
3. 核验 `src/approach/pgq_state.py::VARIANT_TO_MODE`、runner seed allowlist 与 PGQ diagnostic allowlist 都注册新 alias。
4. 执行新测试、SGCP/C019 相关测试及全量 CPU suite：
   `PYTHONPATH=src python -m unittest tests.test_r374_apg_control tests.test_h6_sgcp tests.test_h6_invariant_ops -v`
   `PYTHONPATH=src python -m unittest discover -s tests -v`
5. 做真实 zero-epoch identity probe：至少记录 `env.json`，确认 `GLIA_H6_VARIANT=QMC-GC-C003-APG`、`GLIA_H6_RUN_SEED=0`、`lambda_bi=2.95)，生成 `pgq_s0.jsonl` 与 `pgq_eval_s0.jsonl`。
6. 做 source trace，证明 Arm A 由于 variant 不命中 R371 的 SGCP 专用 if 分支，会继续进入普通 `_route_features` 路径，保留 `P_np`、`_apg_gate_open(t)`、`_apg_epoch` 判断。
7. 对照 Arm B/C：B 的 `disable_apg_routing=True)、`use_sgcp=False)；C 的 `use_sgcp=True`，其特殊分支仍是 R371 原实现。不可改动 Arm B/C 的数学实现。

**Stage 0 不通过即停止，不启动训练。** 不修改 SGCP 公式、native APG 公式、C003 统计量、QMC estimator、optimizer、loss、readout、B0、evaluator 或 FROZEN_H6_EFF。

## 4. Stage 1 — 10ep seed0 身份/数据核对

优先复用仓库已存在的同配置 10ep 实验：
- Arm A：R368 `QMC-GC-C003` P0/P3 seed0；
- Arm B：R369 `QMC-GC-C003-C019` P0/P3 seed0；
- Arm C：R371 `QMC-GC-C003-SGCP` P0/P3 seed0。

仅当 Executor 证明 run config、variant 有效值、C003/QMC/APG 路由语义和原始矩阵完整性一致时才可复用。否则对缺失的 arm/protocol 执行 10ep seed0 身份验证，不重跑能精确验证的单元。

Stage 1 的作用是核对三臂身份和路径，不是候选晋级门。R368/R369/R371 的历史 10ep P3 F_last 未通过不构成本归因实验的停止理由。

Deliverables：每 arm/protocol 的原始矩阵、SHA256、manifest、effective config/hash、source commit、canonical metrics、terminal per-task deltas、PGQ/APG/SGCP activation summary。必须证实 P0/P3 数据 class-order 和 baseline 配对关系相同。

## 5. Stage 2 — 30ep × 3 seeds 三臂对照

Stage 1 完整后，运行：

- Arms A/B/C；
- Protocols P0/P3；
- Seeds ([0,1,2])；
- 30 epochs/task。

共 18 个 candidate runs。Executor 可按资源情况并行/串行调度，但不得重排 seed、改变 GPU 运行身份或在已有任务仍运行时覆盖 run directory。

**诊断任务，不使用晋级 gate 阻断。** 即便某臂 P3 的 F_last 或 coverage 不达 candidate acceptance 门，仍完成所有 18 个有效 run；本阶段目的在于识别阶段性路由效应，而不是选冠军。

Stage 2 必须额外报告：
- Arm A 原生 APG 的 task-level `route_calls/routed_batches/routed_per_task`；
- 预期在 zero-based task 6 首次出现 native APG routed batches；task 0–5 应符合 frozen task/epoch gate；
- Arm B identity path 无 native APG routed batches；
- Arm C SGCP 仅在 LEBT active 后触发；其 SGCP records、gate、conflict fraction、plastic/KD norms 独立统计；
- 每个 arm 的实际 C003 old-basis rank、QMC state mode、LEBT active task；
- 每任务 diagonal、peak、terminal、(F_i)，并与相同 B0-H6WEIGHT seed 配对。

若 Arm A 的 APG route 没有按预期启动，或 Arm B/C 配置不符合定义，则对应 run invalid，停止该 arm，不允许把错误实现结果用来作因果结论。

## 6. Stage 3 — 200ep × 3 seeds 正式长预算因果验证

**Brain 已预授权此阶段**，但只有在 Stage 0–2 的 source/config/manifest/metrics 全部通过完整性核验之后才可启动。

运行两个新增控制臂：
- Arm A `QMC-GC-C003-APG`
- Arm B `QMC-GC-C003-C019`

两协议 P0/P3 × seeds ([0,1,2]) × 200ep，共 12 个新增 runs。

Arm C 不重跑，复用 R371 已完成的六组 200ep：
- source commit `91e770d405b23bce40eca71f30a82d5a5b7e99e3`；
- `research/r371_forensics/outputs/results_200ep.json`；
- `research/r371_forensics/outputs/sgcp_diagnostics_200ep.json`；
- R371 原始 manifests/logs/run directories。  
必须核验六组均为 rc=0，矩阵完整，seed/protocol/epoch/hash/metric 身份一致。不要重跑 Arm C。

复用既存 B0-H6WEIGHT 200ep 控制，不重跑：
- P0：`runs/B0H6W_200ep_20261213`，seeds 0/1/2；
- P3：`runs/ALIGNED200_P3_20261214`，seeds 0/1/2。

注意：上述 B0-H6WEIGHT 是本次三臂因果分析的同超参配对控制，不等同于项目最终 acceptance baseline Official-B0。报告中必须明确标注两者身份，不得混称。

Stage 3 依然是机制归因，不是候选晋级。完整运行，不因性能结果“不够好”而删 run 或挑 seed。发生代码身份错误、崩溃、缺矩阵、metric 失败或 manifest 不完整时才停止。

## 7. 必须保留的控制变量与禁止事项

所有训练参数冻结：
- CIFAR-100 `cifar100_icarl`；
- P0 / P3 原始协议定义与 class-order；
- seeds 0/1/2；
- 10ep / 30ep / 200ep per task 按上述阶段；
- `lambda_bi=2.95`，其余 runner/optimizer/backbone/adapter/loss/readout 参数沿用 R371 frozen H6 tree；
- QMC-GC 的 `N/S`、采样、seed 派生、Cholesky、moment estimation、covariance processing 全部冻结；
- C003 的统计量、rank、mask 和 LEBT 连接全部冻结；
- Official evaluator 与 `src/official_metrics.py` 不改。

禁止：
- 修改 SGCP/SGBCP 数学、冲突阈值或 gate；
- 改 native APG 的 `P_np`、onset、epoch gate、refresh、参数；
- 新增 functional-damage controller、readout loss、Fisher loss 或其他机制；
- task ID/task position 作为任何新算法输入；本任务仅允许 runner 原有冻结 APG 路由；
- protocol-specific 参数、旧图像 replay、额外 exemplar、调参；
- 重跑 B0、改历史 R369/R371 数据或覆盖目录；
- 合并本 PR 或改动 R371/R372 历史分支。

## 8. 最终交付

在 `research/r374_forensics/` 生成：

1. `R374_EXECUTOR_REPORT.md`：最终裁决性报告。
2. `source_identity_manifest.json`：R374 branch/commit、全部有效运行 commit、hash。
3. `stage0_verification.json` 与测试日志。
4. `arm_config_diff.json`：A/B/C 三臂有效配置差异，证明除 plastic-channel path 外共享设置一致。
5. `run_manifest_10ep.json`、`run_manifest_30ep.json`、`run_manifest_200ep.json`；错误 attempts 单独归档，不能混入有效清单。
6. 每 run 原始完整 `acc_tag` matrix、SHA256、B0 matrix identity。
7. `canonical_metrics_by_run.csv`：A_last/A_inc/P_w/F_last/coverage。
8. `paired_arm_contrasts.csv`：A−B、C−B、A−C，每协议/seed/budget。
9. `taskwise_acquisition_and_forgetting.csv`：diagonal、peak stage/accuracy、terminal、F_i、weighted contribution。
10. `stagewise_seen_accuracy.csv`：各训练阶段 row mean。
11. `routing_exposure_by_task.csv`：native APG routed batches、SGCP exposure、LEBT activation、C003 basis rank。
12. `apg_s*.jsonl`、`pgq_s*.jsonl`、`pgq_eval_s*.jsonl`、SGCP logs 的原始 hash 与按 task 汇总。
13. 所有分析脚本、环境摘要、运行日志与失败归档。

每个输出必须可从原始矩阵/日志确定性重建。报告必须先陈述三臂因果结论，再讨论整体指标；不得把总 F_last 改善当作成功，必须解释 (P_w) 与 (A_{last}) 各自怎样变化。

**完成后停止并交 Brain 裁决。不要自动提出或启动下一候选。**
