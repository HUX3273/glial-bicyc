# FSCCL-61 M10–M12 实现坐标细化记录

日期：2026-12-07
状态：实现规格细化；不改变机制名称、研究目标、7D动作接口或晋级阈值。

## M10 / M11：feature-functional coordinate

仓库检查确认，当前可在线读取的稳定功能锚点是无旧样本的 prototype-distance proxy；当前 H6 训练路径没有可直接取得的完整参数空间历史 Jacobian。若将 activation-gradient 或梯度范数冒充参数 Jacobian，会构成错误机制。

因此将 M10/M11 的可审计导数坐标细化为：
- J_f：当前 batch feature mean 到已有 prototype-distance proxy 的 64D 确定性 sketch；
- g_total：当前 batch total loss 对同一 feature mean 的 64D 确定性 sketch；
- g_KD：当前 batch KD loss 对同一 feature mean 的 64D 确定性 sketch；
- 二者采用同一 CountSketch hash 坐标，保证内积近似有意义；
- 不保留 feature rows、旧图像或旧样本。

M10 使用 max(0, -J_f·g_total) 预测 total-loss 梯度下降引起的旧 prototype-distance 增量，并用后续 old-margin proxy 变化校准。
M11 对历史 J_f 做低秩 SVD，计算当前 g_KD 向敏感子空间的泄漏，并通过 layer4 scale 做显式 blockwise attenuation。

边界：这是 feature-space functional Jacobian of a training-time prototype-distance proxy，不是完整 parameter-space Jacobian，也不是 held-out old-task accuracy。报告与论文中必须保留这一限定。若后续要升级为参数空间 Jacobian，必须另立接口和等价性审计。

## M12：layer consequence identification

当前观测接口现在可取得：
- 四层 activation-gradient conflict summaries；
- 四层 optimizer.step 前后确定性 sampled parameter update RMS；
- 四维 layer-scale action；
- post-step global acquisition/retention proxies。

M12 为四层分别维护独立 RLS consequence model，输入包含状态、四维 layer dose 和该层 sampled update RMS，输出 acquisition/retention proxy。低支持阶段使用零和正交小扰动，避免四层剂量完全共线；模型不把同一个 outcome 复制为四个独立标签，而是分别学习条件边际响应。

边界：结果仍是 global proxy 下的 layer-conditioned consequence，不声称获得真实 per-layer held-out accuracy。因果解释依赖 dose variation 和匹配控制，最终由 10ep/30ep/200ep 对照验证。

## 冻结项

- M10/M11/M12 的权威名称不变。
- H6_eff、7D action schema、10/30/200ep阈值不变。
- 不使用 task ID、task index、epoch、旧样本、测试标签或未来信息。
- 本细化不授权训练；机制仍需独立行为测试、hook/runtime 审计及 Brain 晋级审查。
