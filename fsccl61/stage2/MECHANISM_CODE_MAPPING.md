# FSCCL-61 Stage 2A — 真实代码映射与实现约束

## 1. 检查基线

- Repository: HUX3273/glial-bicyc
- Branch: fsccl61
- Stage 2A 起始 HEAD: 39551839304512364f7c60a84333333b8ea42dc5
- 旧 R41–R60 adapter 已隔离；生产 M01–M20 registry 保持 fail-closed。

## 2. 真实训练时序

正式 approach 是 bicyc_lebt_apg.Appr。每个 batch 的真实顺序：

1. Glia61Controller.act：读取上一次已观测状态与记忆，产生完整动作。
2. H6 forward/loss：当前 batch 的 features、logits、CE、bidirectional KD。
3. prepare_gradients：按 grad_every 采样真实 CE/KD 梯度；LayerwiseGradientProbe 捕获 layer1–4 activation gradients。
4. total_loss.backward()，梯度裁剪。
5. lr_mult 缩放 optimizer LR；apply_layer_scales 对四层梯度缩放。
6. optimizer.step()。
7. observe：读取当前 batch 的训练 proxy 和 next state，再更新胶质记忆。

当前 batch 的结果只能影响后续 batch，不能回头影响本次更新。

## 3. 已有可复用接口

| 文件/类 | 真实能力 | 可复用方向 |
|---|---|---|
| src/approach/glia40/state.py:StateObserver | 32D状态、趋势、梯度冲突、prototype关系、update efficiency | 统一初始状态，带版本指纹 |
| src/approach/glia40/state.py:FunctionalSignature | 无旧图像的旧类 prototype/margin 摘要与 transport | M08/M10/M11/M12的功能摘要来源；margin仅为proxy |
| src/approach/glia40/controller.py:prepare_gradients | autograd.grad采样CE/KD梯度和冲突指标 | M09/M15及后续几何采集基础 |
| LayerwiseGradientProbe | 捕获layer1–4 new/old activation gradients | M09/M11/M12有界分层摘要基础 |
| Glia40Controller.observe | optimizer.step后形成状态/结果Transition40 | 通过factory扩展为Transition61 |
| Glia40Controller.apply_layer_scales | 四层梯度缩放 | M09/M11/M12动作通道 |
| src/approach/bicyc_lebt.py | distill_mult作用于LEBT双向蒸馏 | LEBT动作通道 |
| src/approach/bicyc_lebt_apg.py:_current_operator | apg_blend混合APG operator | APG动作通道 |
| src/approach/glia61/action_schema.py | 7D schema、严格日志、dose/sequence hash | 唯一动作schema |
| src/approach/glia61/controller.py | runtime identity、action log、hook counts | 身份与激活审计 |

## 4. F0 实现状态（代码已落地，仍待本地测试）

### 已实现

- src/approach/glia61/transition.py 新增严格 Transition61：32D state、完整7D applied action、5D outcome proxy、next state；形状/有限值检查；记录state/action schema fingerprints。
- Glia40Controller.observe() 增加 _make_transition() 工厂，默认仍构造原Transition40；GLIA-40历史路径保持原语义。Glia61Controller覆写工厂，正式策略收到Transition61。
- src/approach/glia61/signals.py 新增确定性、无训练RNG的有界CountSketch；从真实layer1–4 activation-gradient hooks构造每层new/old norm、cosine、negative projection和sketch。
- 当前训练batch的per-class CE、accuracy、logit margin、feature-mean sketch已实现。训练循环在task-local target变换前复制原始dataset class IDs，只把当前batch聚合结果交给胶质系统，不传task ID，不保留标签序列。
- 当前prototype-distance proxy的局部导数sketch可记录，但明确标记为非历史functional Jacobian；Transition61.jacobian_sketch仍为空，禁止M10/M11误用。
- bicyc_apg训练、loss和optimizer顺序未改变；新增参数只传给FSCCL-61 observe分支。

### 仍未解决的前置缺口

#### G1 — 真实功能Jacobian与pre-step更新预测
CE/KD参数梯度和activation-gradient hook不等于历史功能输出Jacobian。M10/M11仍需独立功能导数采集、历史basis/sketch记忆及optimizer.step前的候选更新影响估计；当前不开放。

#### G2 — 每层真实参数更新后果
当前每层信号是activation-gradient有界摘要，尚未把四层各自的参数更新量与后续功能变化因果对齐。M12不能仅凭全局outcome proxy宣称学到了per-layer consequence。

#### G3 — 类别功能结果的长期语义
当前batch聚合已存在；使用原始dataset IDs作class memory keys。不能把类别聚合误称为旧类held-out accuracy。

#### G4 — proxy的有效性边界
StateObserver.outcome仍由训练batch loss/accuracy、old-prototype margin proxy和update efficiency构造，不是held-out old-task accuracy。在线字段必须保留proxy标记；最终真实性只由官方离线评估验证。

#### G5 — task-boundary side effects
Glia40Controller.on_task_boundary会调用policy.on_task_boundary，基类policy清空fast memory。M01–M20不得把task ID/index或边界事件作为状态标签/动作触发器；M06等时间信用记忆必须覆盖/绕过默认fast-memory清空行为。

#### G6 — pre-step决策时序
act在forward/gradient前；observe在optimizer.step后。M10若使用当前候选更新Δθ预测损伤，决策只能发生在梯度可见且optimizer.step尚未执行的位置；需独立pre-step hook和neutral-action bit-equivalence。不得在act中读取未来梯度。

## 5. Transition61契约

Transition61字段：
- state: (32,) 现有StateObserver状态；
- action: (7,) 实际执行动作，顺序严格遵循fsccl61_full_action_v1；
- outcome: (5,) 当前训练期结果proxy；
- next_state: (32,) optimizer.step后的观测；
- layer_signals: 四层有界activation-gradient统计与sketch；
- class_signals: 当前训练batch按global class ID聚合的CE/accuracy/margin/feature sketch；
- gradient_sketch: 四层new/old activation-gradient sketches；
- jacobian_sketch: 当前仍为空；不得以proxy derivative冒充历史功能Jacobian。

transition保存summary，不保存images、feature rows、logit rows、gradient tensors或label sequence。

## 6. 当前边界

F0当前只建立真实、可审计的数据契约，不等于20个机制已实现。M10/M11/M12仍被各自缺失的功能导数/分层后果证据阻塞。所有M01–M20仍fail-closed；本轮没有训练，也没有恢复GPU任务。
