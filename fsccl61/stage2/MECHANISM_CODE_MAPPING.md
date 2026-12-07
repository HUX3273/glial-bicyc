# FSCCL-61 Stage 2A — 真实代码映射与实现约束

## 1. 检查基线

- Repository: HUX3273/glial-bicyc
- Branch: fsccl61
- Inspected HEAD: 39551839304512364f7c60a84333333b8ea42dc5
- 检查时 branch 与该 commit 完全一致。
- 旧 src/approach/glia61/mechanisms.py 仍含 R41–R60 adapter，但生产入口 build_policy61 已 fail-closed。本轮将 mechanisms.py 改成 fail-closed tombstone，关闭直接调用旧 build_mechanism61 的旁路。

## 2. 真实训练时序

正式 approach 是 bicyc_lebt_apg.Appr。初始化阶段调用 apply_policy61()，随后建立 Glia61Controller。每个 batch 的真实顺序：

1. Glia61Controller.act：从 StateObserver.last_vector 读取上一次已观测状态，调用 policy，经过 DoseBalancer 得到完整动作。
2. H6 forward，产生 features、logits、CE 和 bidirectional KD loss。
3. prepare_gradients：按 grad_every 采样真实 CE/KD 梯度；LayerwiseGradientProbe 捕获 layer1–4 梯度。
4. total_loss.backward()。
5. 梯度裁剪。
6. lr_mult 缩放 optimizer LR；apply_layer_scales 对四层梯度缩放。
7. optimizer.step()。
8. observe：更新后构造状态/结果并调用 policy.observe。

当前 batch 的动作由前一已观测状态决定；当前 batch 的结果只能更新胶质记忆，影响后续 batch，不能回头影响本次更新。

## 3. 已有可复用接口

| 文件/类 | 真实能力 | 可复用方向 |
|---|---|---|
| src/approach/glia40/state.py:StateObserver | 32D状态、趋势、梯度冲突、prototype关系、update efficiency | 所有机制共用初始状态；新增维度需版本化 |
| src/approach/glia40/state.py:Transition40 | state、3D scalar action、reward、next_state、5D outcome | 仅复用状态/结果语义；新机制必须保存完整 7D action |
| src/approach/glia40/state.py:Memory40 | fast deque、slow capacity、Euclidean kNN | 只作 baseline/interface；不能强迫所有机制共用检索 |
| src/approach/glia40/state.py:FunctionalSignature | 无旧图像的旧类 prototype/margin 摘要与 transport | M08/M10/M11/M12可复用摘要，但 margin proxy 不等于旧类准确率 |
| src/approach/glia40/controller.py:prepare_gradients | autograd.grad 采样 CE/KD 梯度和冲突指标 | M09/M11/M15/M19梯度信号基础；当前只保留聚合统计 |
| LayerwiseGradientProbe | 捕获 layer1–4 new/old 梯度 | M09/M11/M12基础；当前 stats() 只输出 aggregate |
| Glia40Controller.observe | optimizer.step 后测量 update norm、feature/prototype关系、形成 Transition40 | 所有机制结果入口；必须保留 proxy 身份 |
| Glia40Controller.apply_layer_scales | 四层梯度缩放 | M09/M11/M12直接作用通道 |
| src/approach/bicyc_lebt.py | distill_mult 乘到 LEBT lambda_bi | M08/M13/M14/M19等蒸馏通道动作 |
| src/approach/bicyc_lebt_apg.py:_current_operator | apg_blend 混合 APG operator | M03/M07/M17/M19等 APG 通道动作 |
| src/approach/bicyc_apg.py:train_backbone | act→forward→gradient probe→backward→clip→step→observe | 主因果钩子 |
| src/approach/glia61/action_schema.py | 7D schema、严格日志、dose/sequence hash | 全部正式候选/SHUF唯一动作 schema |
| src/approach/glia61/controller.py | runtime identity、action log、hook counts、fail-closed builder | 身份和激活审计 |

## 4. 当前缺口（机制实现前必须解决）

### G1 — Transition40 丢失 layer scales
observe 构造 Transition40 时只保存三维 last_action；四个 layer scales 只在 last_action_dict/action log。需要 Transition61 或等价结构保存完整 7D action 和每层观测结果。

### G2 — 32D state 只有聚合 layer conflict
LayerwiseGradientProbe 内部有 layer-specific 梯度，但 stats() 只输出均值/最大值/方差。M09/M11/M12需要有界分层向量或 sketch，不能用 aggregate scalar 冒充四层信号。

### G3 — 缺少 per-class online outcome
observer 收到 targets/logits/features，但主要输出 batch accuracy 与 batch means，没有 per-class CE/margin/hazard 序列。M08/M14需增加只针对当前训练 batch 的 per-class 聚合，不缓存样本或标签序列。

### G4 — 缺少功能 Jacobian sketches
prepare_gradients 当前只计算 CE/KD 对参数的梯度及冲突，不等于旧功能输出 Jacobian memory。M10/M11需设计在线导数压缩并证明不保存原始样本。

### G5 — 通用结果是 proxy
StateObserver.outcome 使用训练 batch loss/accuracy、old-prototype margin proxy 和 update efficiency 构造 [acq,ret,eff,reg,total]，不是 held-out old-task accuracy。在线记忆字段必须命名为 proxy；最终真实性只由官方离线评估验证。

### G6 — task-boundary side effects
Glia40Controller.on_task_boundary 当前调用 observer.on_task_boundary 与 policy.on_task_boundary，后者可能清空 fast memory。M01–M20不得把 task ID/index 或边界事件作为状态标签/动作触发器；记忆衰减按在线步数。坐标变化导致的无效 drift reference 重置必须与任务重置功能记忆分开。

### G7 — 决策时序
act 在 forward/gradient 前；observe 在 optimizer.step 后。M10若使用当前候选更新 Δθ 预测损伤，决策只能发生在梯度可见且 optimizer.step 尚未执行的位置；需独立 pre-step hook 和 neutral-action bit-equivalence。不得在 act 中读取未来梯度。

## 5. 建议的最小运行时契约

新增 Transition61，而不改变 Transition40 历史语义：

~~~python
@dataclass
class Transition61:
    state: np.ndarray
    action: np.ndarray             # exactly 7D
    outcome_proxy: np.ndarray      # only observed after optimizer.step
    next_state: np.ndarray
    layer_signals: np.ndarray      # optional bounded (4,k) sketches
    class_signals: dict            # current training-batch aggregates only
    gradient_sketch: np.ndarray    # optional bounded sketch
    jacobian_sketch: np.ndarray    # optional functional derivative summary
    confidence: dict
~~~

Policy contract:
- act(state, memory) 只读取过去状态/记忆并返回完整 7D action。
- observe(transition) 只在结果出现后更新自身机制记忆。
- on_task_boundary 不得按任务 ID 清空/重标记记忆；坐标重置必须最小化并独立审计。
- required_hooks 必须对应真实代码路径并计数。
- 每个机制有自己的 learner/memory/retriever，不得通过统一 R41–R60 adapter 实现。

## 6. 代码组织建议

- 公共接口：src/approach/glia61/mechanism_base.py
- 机制包：src/approach/glia61/mechanisms/M01.py ... M20.py
- registry：只在机制行为测试通过后逐个注册到 build_policy61。
- policies.py 保留 FIXED/ZEROHOOK/SHUFFLE 控制器与 fail-closed registry。

先实现 Transition61、feature extraction contract、action projection 与审计；其 neutral action 必须和 H6_eff bit-equivalent。再独立实现各 learner。不要将 20 项塞进一个大 if/else 策略类。
