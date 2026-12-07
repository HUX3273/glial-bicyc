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
6. before_optimizer_step：只读采样四层参数坐标。
7. optimizer.step；after_optimizer_step：读取同一坐标的真实参数变化。
8. observe：形成 Transition61，持久化 sample-free transition，再更新胶质记忆。

当前 batch 的结果只能影响后续 batch，不能回头影响本次更新。

## 3. 已有可复用接口

| 文件/类 | 真实能力 | 可复用方向 |
|---|---|---|
| src/approach/glia40/state.py:StateObserver | 32D状态、趋势、梯度冲突、prototype关系、update efficiency | 统一初始状态，带版本指纹 |
| src/approach/glia40/state.py:FunctionalSignature | 无旧图像的旧类 prototype/margin 摘要与 transport | M08/M10/M11/M12的功能摘要来源；margin仅为proxy |
| src/approach/glia40/controller.py:prepare_gradients | autograd.grad采样CE/KD梯度和冲突指标 | M09/M15及后续几何采集基础 |
| LayerwiseGradientProbe | 捕获layer1–4 new/old activation gradients | M09/M11/M12有界分层摘要基础 |
| Glia61Controller.before/after_optimizer_step | 每层每个参数张量确定性抽样，测量真实optimizer step前后变化 | M12层级更新量观测；非完整参数更新范数 |
| src/approach/bicyc_lebt.py | distill_mult作用于LEBT双向蒸馏 | LEBT动作通道 |
| src/approach/bicyc_lebt_apg.py:_current_operator | apg_blend混合APG operator | APG动作通道 |
| src/approach/glia61/action_schema.py | 7D schema、严格日志、dose/sequence hash | 唯一动作schema |
| src/approach/glia61/transition.py:Transition61 | 32D state、7D applied action、5D proxy outcome、next state及bounded signals | 所有M机制统一经验契约 |
| src/approach/glia61/signals.py | 确定性CountSketch、per-class batch summaries、layer summaries | M08/M09/M14/M15等在线输入 |
| src/approach/glia61/controller.py | runtime identity、action log、transition log、hook counts | 身份与激活审计 |

## 4. F0 已实现的数据能力

- Transition61严格验证32D state、7D applied action、5D outcome proxy和next state，并保存state/action schema fingerprints。
- Glia40Controller通过factory构造Transition40；默认旧路径不变。Glia61Controller覆写factory，正式FSCCL-61策略收到Transition61。
- 当前batch per-class CE、accuracy、logit margin和feature-mean sketch，以原始dataset class ID为键；仅保存聚合值，不保存样本/标签序列。
- 四层activation-gradient summary包含new/old norm、cosine、negative projection及确定性sketch。
- optimizer.step前后对四个ResNet stage的参数张量作确定性坐标抽样，记录实际sampled update norm/RMS/sketch。每层合并GPU传输，限制额外同步开销。该量是抽样更新统计，不冒充全层精确范数。
- Transition61每次observe后写入transitions61.jsonl；若run_dir存在默认启用。close时检查transition_count == observe_count。aggregate61对正式候选和SHUF均要求完整日志、schema fingerprints、7D动作边界/均值归一、proxy标记和transition_count一致。
- Transition61 v2保存当前old-prototype-distance proxy对feature mean的64D functional Jacobian sketch，以及KD loss对同一feature mean的64D gradient sketch；二者使用相同确定性CountSketch坐标。明确限定为训练期proxy，不是parameter-space full Jacobian或held-out accuracy。
- outcome proxy regularizer现在包含四层动作偏离中性点的代价；reward_proxy与outcome_proxy[4]严格对齐。
- bicyc_apg训练、loss和optimizer数学路径未改变；新增采样钩子仅读参数，不修改梯度、优化器状态或训练RNG。

## 5. 仍未解决的前置缺口

### G1 — 历史功能Jacobian与pre-step损伤预测
CE/KD参数梯度、activation-gradient和当前prototype-distance proxy导数都不等于历史功能输出Jacobian。M10/M11仍需独立功能导数采集、历史basis/sketch记忆及optimizer.step前候选更新影响估计；当前不开放。

### G2 — 每层更新与功能后果的因果对齐
已能测量每层sampled parameter update，但后续结果仍是全局training proxy。M12还需要可辨识的per-layer consequence学习目标/对照，不能将全局outcome复制四份冒充层级因果结果。

### G3 — 类别功能结果的长期语义
当前batch聚合使用原始dataset IDs作class keys。它不是旧类held-out accuracy；机制必须明确区分当前类训练表现和历史类功能风险。

### G4 — proxy的有效性边界
StateObserver.outcome仍由训练batch loss/accuracy、old-prototype margin proxy和update efficiency构造，不是held-out old-task accuracy。在线字段必须保留proxy标记；最终真实性只由官方离线评估验证。

### G5 — task-boundary side effects
Glia40Controller.on_task_boundary会调用policy.on_task_boundary，基类policy清空fast memory。M01–M20不得把task ID/index或边界事件作为状态标签/动作触发器；M06等时间信用记忆必须覆盖/绕过默认fast-memory清空行为。

### G6 — pre-step决策时序
act在forward/gradient前；observe在optimizer.step后。M10若使用当前候选更新Δθ预测损伤，决策只能发生在梯度可见且optimizer.step尚未执行的位置；需独立pre-step decision hook和neutral-action bit-equivalence。不得在act中读取未来梯度。

## 6. 当前边界

F0建立了真实、可审计的数据契约，但不等于20个机制已实现。M10/M11/M12仍被各自缺失的功能导数/分层后果因果证据阻塞。所有M01–M20仍fail-closed；本轮没有训练，也没有恢复GPU任务。
