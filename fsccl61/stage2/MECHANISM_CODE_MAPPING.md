# FSCCL-61 Stage 2A — 真实代码映射与实现审计

- Repository: HUX3273/glial-bicyc
- Branch: fsccl61
- Stage 2A 起始 HEAD: 39551839304512364f7c60a84333333b8ea42dc5
- 本文记录 Stage 2A 实现，不授权正式 GPU 实验。
- R41–R60 → M01–M20 的错误映射永久作废；旧批次不进入任何 selector。

## 1. 真实训练时序

正式 approach 是 `bicyc_lebt_apg.Appr`。当前 FSCCL-61 顺序：

1. `Glia61Controller.act`：只读取上一已观测状态与历史胶质记忆，生成完整 7D action。
2. H6 forward/loss：当前训练 batch 的 features、logits、CE 与 bidirectional KD。
3. `prepare_gradients`：需要梯度的机制按 `grad_every` 采样 CE/KD 参数梯度、四层 activation gradients；M10/M11额外采集 feature-space total/KD gradients。
4. total loss backward、梯度裁剪。
5. 应用当前 action 的 lr_mult 与四层 layer scales。
6. `before_optimizer_step`：对四个 ResNet stage 的参数张量作确定性坐标快照。
7. `optimizer.step`；`after_optimizer_step`：在相同坐标测量真实参数变化。
8. `observe`：构造 Transition61 v3、写入 transition log，再更新策略自己的胶质记忆。

本 batch 的结果只能影响后续 batch，不能回头改变当前已完成的决策。没有 task ID、task index、epoch 或 task-boundary 驱动的策略分支。

## 2. 公共运行时契约

| 文件/类 | 职责 |
|---|---|
| `glia40/state.py:StateObserver` | 固定32D功能状态；包含趋势、梯度冲突、prototype关系、update efficiency |
| `glia61/action_schema.py` | 7D action schema、投影、完整动作日志与dose审计 |
| `glia61/transition.py:Transition61` | 32D state、7D applied action、5D proxy outcome、next state、可选梯度/导数摘要 |
| `glia61/signals.py` | per-class训练batch聚合、layer gradient summary、feature Jacobian与确定性CountSketch |
| `glia61/mechanism_base.py` | 公共policy接口、固定状态坐标、7D动作投影；不含共享学习算法 |
| `glia61/mechanisms.py` | M01–M06独立learner |
| `glia61/mechanism_advanced.py` | M07–M20独立learner |
| `glia61/controller.py` | runtime identity、完整7D action log、Transition61 log、hook counts |
| `fsccl61/pipeline/transition_audit.py` | 严格校验每条 Transition61 v3 |
| `fsccl61/pipeline/aggregate61.py` | 正式候选与SHUF均需通过 action/transition/runtime identity 审计 |

所有策略使用固定的 StateObserver 32D 坐标。禁止在线 z-score 改变历史原型所在坐标系。

## 3. Transition61 v3 可审计字段

- 32D `state` / `next_state`；
- 实际应用的完整 7D `action`；
- 5D `outcome_proxy`，并明确标注为训练期 proxy；
- 四层 bounded activation-gradient 与 sampled parameter-update summaries；
- 当前训练 batch 的 per-class CE、accuracy、logit margin、feature-mean sketch；只保存聚合值；
- 可选 128D gradient sketch；
- 可选 64D `jacobian_sketch`：当前 old-prototype-distance proxy 对 feature mean 的 Jacobian；
- 可选 64D `feature_gradient_sketch`：total-loss 对 feature mean 的梯度；
- 可选 64D `kd_feature_gradient_sketch`：KD loss 对 feature mean 的梯度；
- 对应语义标签、action/state schema fingerprints、layer action regularizer。

J_f、g_total、g_KD使用相同确定性CountSketch坐标。它们是当前训练 batch 上的 prototype-distance proxy/feature-gradient摘要，不是完整 parameter-space Jacobian，也不是 held-out old-task accuracy。Transition log 不保存图像、feature rows、旧样本或标签序列。

## 4. M01–M20 的实际独立学习对象

| ID | 独立实现的学习对象 | 核心更新/检索路径 |
|---|---|---|
| M01 | 预测充分状态表示 | 在线encoder/decoder预测next state与outcome |
| M02 | 结果条件状态相似性 | action-dose-matched contrastive embedding与结果原型 |
| M03 | Koopman状态动力学 | action-conditioned RLS算子与候选动作rollout |
| M04 | 层级功能上下文 | parent/leaf上下文树与层级action/outcome统计 |
| M05 | 功能转移图 | 状态原型节点、有向转移边及边后果 |
| M06 | 延迟功能信用 | eligibility trace、TD误差与actor-critic更新 |
| M07 | 局部动作因果效应 | 不确定性分配的对称微干预、propensity ledger与状态匹配剂量差分 |
| M08 | 类别功能hazard | 当前训练class ID的margin/accuracy恶化记忆 |
| M09 | 稀疏功能冲突修复 | 分层稀疏collision atoms与top-k layer attenuation |
| M10 | Jacobian损伤预测 | 历史J_f与g_total内积预测、old-margin proxy校准 |
| M11 | Nullspace保护 | 历史J_f低秩basis与g_KD投影泄漏，blockwise layer4 attenuation |
| M12 | 四层后果函数 | 四个独立RLS模型，输入状态、四层dose及本层sampled update RMS |
| M13 | Acquisition平台预测 | 在线trajectory与acquisition plateau logistic predictor |
| M14 | 类别获取弹性 | 每类action-dose到CE/margin增量的RLS斜率 |
| M15 | 梯度新颖性 | 状态条件gradient-sketch原型、投影残差与novelty |
| M16 | Retention–acquisition Pareto | 局部非支配action/outcome前沿 |
| M17 | 预测控制 | 非线性RFF ensemble、短视野rollout与不确定性惩罚 |
| M18 | 状态条件胶质可塑性 | 状态局部meta-rate控制胶质outcome model自身更新 |
| M19 | LEBT/APG仲裁 | 两个独立通道ledger与状态条件边际效用 |
| M20 | 跨状态迁移 | source→target关系矩阵学习与动作变换 |

共享的是数据接口，不是学习目标或记忆算法。M01–M20分别具有独立类、状态记忆、observe更新和act检索/动作路径。所有builder均映射权威ID；未知M99/M99-SHUF fail-closed；M*-SHUF仍要求真实source action log。

## 5. 重要实现边界

### M10 / M11

M10使用total-loss feature gradient预测当前更新方向对旧prototype-distance proxy的局部影响，并用后续old-margin proxy变化校准。M11使用KD-only feature gradient测量其在历史Jacobian敏感子空间中的泄漏。二者共享J_f采集，但预测量、学习目标和动作路径不同。它们不声称实现全参数空间精确投影。

### M12

四个模型各自读取本层 sampled update RMS 与四维 layer dose，预测全局acquisition/retention proxy。它通过有界零和layer-dose探索降低剂量共线性；这仍是layer-conditioned global proxy consequence，不是每层held-out accuracy或已证明的严格因果效应。

### M08 / M14

只使用当前训练batch真实class labels作键，保存类别聚合统计，不保存标签序列或样本。它们分别学习功能损伤hazard与acquisition elasticity。

### Neutral-action结果

如果机制确实运行了其计算/检索hooks，但在某些状态下合理选择中性动作，该run可以完成并进入selector；是否产生有效差异由fixed-base behavior audit判断。不能因没有非中性动作而伪造成功，也不应把一个真实no-op结果误判为工程损坏。

### Proxy限制

StateObserver的acquisition/retention/outcome仍是训练期proxy，不是held-out old-task accuracy。所有在线字段保留proxy标记；最终性能真实性只由官方离线评估验证。

## 6. 当前阶段

- M01–M20独立builder与CPU行为测试已实现。
- Stage 1F Gate 0仍通过；本轮未修改H6_eff、官方基线或10/30/200ep阈值。
- 旧错误映射批次保持 `INVALID_STAGE2_MAPPING`，不可聚合。
- M01–M20 JSON运行配置已移除所有R41–R60 `SOURCE_RULE` 映射。
- Stage2 launch/worker 必须显式授权、匹配审核commit、使用clean checkout与新run root；旧队列不能被复用。
- Brain已完成独立终审；GitHub Actions Run #169通过（60 tests + 14 subtests）。
- 仅M01–M20 × seed0/1 candidate + dose-matched SHUF的10ep正式筛选获批。
- 30ep/200ep仍未授权；本文件和CPU测试不自动授权超出该范围的训练。
