# H6 Research Knowledge (curated core — bounded summary)

Layer-1 summary only. Full candidate postmortems and unvalidated design
records live in `knowledge_archive/<cid>.md` (read selectively on demand);
direction briefs in `directions/`. Raw matrices live on `autoresearch-evidence`.
Provenance: [ref: Cxxx <stage>] are Worker postmortem reports linked to archived
evidence (attributed research reports to re-check, not Controller-invented theories);
[ref: legacy ...] are curated historical priors. Controller only archives/indexes.
Budget cap: 12000 chars.

## Current scientific bottleneck (goal constraint vs attributed diagnosis)
Project goal constraint (fixed governance, not a direction mandate): jointly improve A_last/A_inc
with >=80% per-task terminal coverage (P0 >= 8/10, P3 >= 16/20) and long-horizon stability.
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C040 10ep (ALGORITHM_GATE_FAILED)): "C040（sha aec7be4a4e4f，父 C015 sha 7dfec324）把 S_b 的 90% 有效秩 r_eff 映射为 g=1-(r_eff/S)^3，再缩放 APG blend；其意图是用判别子空间占用率恢复后段塑性。真实代码路径显示最终 CE 梯度算子 P=0.25*((1-blend)I+blend P_APG)+0.75 P_old，而 blend=0.10，因此 C040 对 P_APG 的总系数只有 0.025g，既没有改变 QMC-GC 的 A_g 高斯搬运、协方差写入或蒸馏路径，也没有直接触及新任务类别原型在 task-agnostic normalized-Mahalanobis readout 下的竞争。10ep seed0 的形式结果是 P0 +1.290/+0.45090"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C015 10ep passed with P0 coverage 8/10 and P3 16/20; 30ep failed with P0 coverage 5/10 and P3 13/20 [ref: C039 10ep]
- C008 raw-displacement APG gate passed 10ep/30ep but failed 200ep with A_last=-1.475/-0.720 on P0/P3 [ref: C039 10ep]
- C040 的 P0 terminal_deltas=[3.3,0.0,3.2,1.2,2.8,-1.0,5.4,-0.2,0.2,-2.0]；P3 为[2.0,1.8,1.6,2.4,5.4,-1.0,6.6,1.8,-1.2,2.6,0.6,0.0,9.0,-2.4,-3.0,1.8,2.8,1.0,3.8,-2.8]，严格大于零的计数分别为 7 与 15。 [ref: C040 10ep]
- C015 10ep seed0 为 P0 8/10（+1.44/+0.469/+1.73）和 P3 16/20（+1.94/+0.909/+0.74）；C015 30ep 为 P0 5/10（d_A_last=+0.02、d_F_last=-0.43）和 P3 13/20，因此短程通过不能保证长程保持。 [ref: C040 10ep]
- C040 只改 bicyc_lebt_apg.py 中的 blend 乘子与配置/诊断；P 的混合式中 P_APG 权重为 0.25*blend，而 ar_policy_overrides.json 的 blend=0.10，故总杠杆约 0.025g。C040 未修改 A_g、QMC 点云 pushforward、means/covs 状态写入或 readout。 [ref: C040 10ep]
- patch_eval_official() 在 lebt_active 阶段把评估导向 OfficialAppr.eval；C035 和 C036 的 10ep、30ep acc_tag 矩阵与 C015 逐元素一致，说明它们对 _evaluate_raw_gate/辅助 readout buffer 的修改没有进入 canonical acc_tag 路径，不能用于支持或否证其科学假设。 [ref: C040 10ep]
- C015 最新任务 P0 t9 的峰值为 14.8（B0 16.8）、forgetting=0，P3 t19 峰值为 9.8（B0 12.4）、forgetting=0，最新类高斯又是原生 create_distributions 产生，说明最新任务负 delta 至少包含学习期获取/跨类混淆成分，不能只用该类自身高斯搬运解释。 [ref: C040 10ep]
- C015 30ep 记录的 within-class trace 为 P0 273.6→605.2、P3 325.8→1984.6，而 between-class trace 为 P0 143.7→160.3、P3 156.7→388.7，旧类 SNR 分别由 0.525→0.265、0.481→0.196（C018 归档所引 C015 日志）。 [ref: C040 10ep]
- bicyc_lebt.py 的两个 transport-adapter 拟合循环在 alpha=1.0 时都执行 alpha*loss_ac；loss_ac=-mean(clamp(Cholesky diagonal,max=1.0))，对低于 1 的 Cholesky 尺度施加向上方差压力。C042 保留 pair MSE、affine support、QMC pushforward 与 cov(Y) 写入，只在启用时移除该偏置项。 [ref: C040 10ep]
- C041 服务器 CPU 测试：第 2 轮新测试 11/11 OK、相关回归 153/153 OK，AST rc=0、9 个 payload 文件 SHA256 全匹配；C042 第 1 轮新测试 9/9 OK、相关回归 153/153 OK，AST rc=0、9 个 payload 文件 SHA256 全匹配。两者均未启动正式 GPU 训练。 [ref: C040 10ep]
- 基线 8d02c33f 的完整 discover 有 186 个测试，其中 test_h6_autoresearch_reliability.py 与 test_h6_ar_foundation.py 已存在 14 failures+1 error；两个候选均在排除这两个预先失败模块后的全部其余测试上保持通过，未新增失败。 [ref: C040 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- C038: bounded target-residual mean/covariance augmentation is sufficient for strict 10ep coverage — rejected by P3 coverage 15/20 [ref: C039 10ep]
- C015: max-normalized P_old calibration prevents 30ep coverage collapse — rejected by P0 5/10 and P3 13/20 at 30ep [ref: C039 10ep]
- C008: raw-displacement monotone APG release preserves A_last/A_inc at 200ep — rejected by P0 d_A_last=-1.475, P3 d_A_last=-0.720 [ref: C039 10ep]
- Six positive aggregate signed deltas imply terminal task coverage — falsified by C037, C038, C039 [ref: C039 10ep]
- 9 [ref: C039 10ep]
- C040 的“基于 S_b 有效秩的三次 APG blend 衰减可在不牺牲早期保持的情况下恢复后段塑性并满足严格覆盖”被 10ep P0 7/10、P3 15/20 否证；这是对该具体实现的否证，不是对所有子空间统计的普遍否定。 [ref: C040 10ep]
- “六项聚合 signed deltas 全正意味着 terminal task coverage 达标”再次被 C040 否证；其六个 delta 全正而 P0/P3 各少 1 个覆盖任务。 [ref: C040 10ep]
- “把 APG blend 调小等价于减弱高斯状态 transport，因此可恢复最新任务塑性”未获支持：C040 最新任务 t9/t19 仍为 -2.0/-2.8，且 P3 F_last 余量从 C015 的 +0.74 降至 +0.41。 [ref: C040 10ep]
- C035/C036 与 C015 逐元素相同的结果不能支持“其 readout 机制有效”或“其假设已被实验否证”；真实执行路径表明这些修改对 canonical acc_tag 是 inert，科学假设在该证据下仍属未检验。 [ref: C040 10ep]
- C034 的 per-sample TCP-APG 梯度投影已经失败（P0 7/10、P3 13/20），所以 C041 不采用任何 CE/KD 梯度投影或 norm-nonincreasing projector；C042 也不采用 C016 标量协方差表尺或 C019/C021 的协方差替换。 [ref: C040 10ep]
- C040 的 c040_transport_decay 边界记录确实产生，r_eff/f_eff/g 进入 blend 计算，apg=358（P0）与 718（P3）行计数非零；但它对最终 P 的杠杆很小且通道错配，覆盖反而由 C015 的 8/10、16/20 降为 7/10、15/20，属于 active-but-ineffective。 [ref: C040 10ep]
- C015 的 APG support refresh 与 max-normalized P_old 在 10ep 达到覆盖门槛，但 30ep P0 d_F_last=-0.43、覆盖 5/10，说明 active calibration 并未解决长程保持。 [ref: C040 10ep]
- C035 的 Ca 写入与 C036 的 covs_inverted_readout 自检表尺在源码上看似有状态活动，但 canonical 评估经 patch_eval_official 后不使用这些对象，两候选矩阵与 C015 完全相同，属于工程路径未激活，而非有效的算法干预。 [ref: C040 10ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- 覆盖优化必须逐任务分解为 peak/acquisition 与 forgetting：最新任务 forgetting=0 且高斯未经搬运，负 delta 不能归因于该类自身协方差搬运；而 P3 t8 是峰值更高但超额遗忘，二者的干预通道不同。 [ref: C040 10ep]
- 先证明 canonical 路径再解释科学结果：patch_eval_official 使 C035/C036 的 readout 修改完全不进入 acc_tag，因此‘矩阵相同’只能证明工程未激活，不能替代机制有效或无效的结论。 [ref: C040 10ep]
- 全局标量强度门控已有连续失败边界（C008 的 raw release、C009 的全局 separability gate、C031 的 class-fraction、C040 的 effective-rank）；新候选应避免再把一个全局系数当作跨协议机制。 [ref: C040 10ep]
- 标量协方差 trace 在 normalize+correlation readout 下不是充分观测量；transport 研究应同时看 mean direction 与 correlation shape，且不能把 C016 式表尺当作有效干预。 [ref: C040 10ep]
- 表示学习的反坍缩正则与 transport-map 拟合不是同一目标。C042 的数值测试显示 alpha*loss_ac 会抬高低方差映射坐标的方差，而纯 pair-MSE 仍能学习映射，提供了可检验的方差偏置通道。 [ref: C040 10ep]
- 任务局部 CE 的 label 空间与 canonical 的全类 argmax 不一致。C041 用 tau*logmeanexp 的跨原型角度势直接惩罚最相似旧原型，其每样本 softmax 梯度预算 sum_c p_ic=1，不随 n_old 从 25 到 95 而稀释。 [ref: C040 10ep]
- 候选专属诊断不能只写泛用 apg/pgq 行数。remote_runner 只汇总四种 JSONL 行数，因此 A/B 分别在 apg_s<seed>.jsonl 写 c041_xpas_summary 与 c042_pure_transport_adapter_fit，同时以单测验证真实激活字段。 [ref: C040 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Is the 90% coverage threshold for effective rank optimal, or does it need protocol-specific tuning? [ref: C039 10ep]
- 最新任务负 delta 中，task-local CE 的原型拥挤与 backbone 表征漂移各占多少？C041 需要观察 mean_max_cos 下降是否伴随 t9/t19 终态改善，而非只发生特征离散。 [ref: C040 10ep]
- loss_ac 对真实 64 维多层 adapter 的相关系数形状 R_c 漂移贡献多大？C042 的玩具线性映射只证明偏置方向，正式实验仍需检查每边界 cov_trace_ratio 与 canonical 覆盖。 [ref: C040 10ep]
- C015 10ep 的 razor-thin tasks 是否会在任何非恒等干预下都近似随机翻转，还是存在能系统性抬升多个弱任务的机制？这需要分别由 A/B 的独立正式 10ep 证据判断。 [ref: C040 10ep]
- 10ep 单 seed 下 C041 的角度间隔改善或 C042 的方差偏置减弱，能否延续为 30ep 的 P0 正 F_last 和 200ep 两 seed 的每 seed 覆盖？目前均未验证。 [ref: C040 10ep]
- remote_runner 只归档四类通用 diag_counts 时，怎样保证候选专属 apg JSONL 字段在 Evidence 中完整可审计，避免 C034/C038/C039/C040 的激活归因缺口？ [ref: C040 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not infer activation from generic counters alone; require candidate-specific diagnostics [ref: C039 10ep]
- Do not modify readout, evaluation, B0, Gate, or protected files [ref: C039 10ep]
- 不要把 APG blend 的缩放直接称为 Gaussian transport 强度调节，也不要再用 C040 的 effective-rank blend 衰减或 C031 的 class-fraction 变体冒充跨协议新机制。 [ref: C040 10ep]
- 不要重复 C034 的 per-sample 梯度投影、C008 的 raw-displacement monotone release 或 C009 的全局 separability 标量门控，除非出现新的数学对象与独立因果证据。 [ref: C040 10ep]
- 不要把 _evaluate_raw_gate、Ca gate 或 covs_inverted_readout 的修改当作 canonical readout 效果；patch_eval_official 下这些路径对 lebt_active 的 acc_tag 不可见。 [ref: C040 10ep]
- 不要重复 C016 标量协方差表尺、C019 的 WΣWᵀ 替换、C021 的 JΣJᵀ 替换、C026 的 A(μ) Jensen closure 或 C032/C038/C039 的同类 moment/C_slow 变体；C042 明确保留 QMC 非线性 pushforward。 [ref: C040 10ep]
- 不要把 near-identity 机制默认为安全：C018 与 C040 均因小扰动丢失薄覆盖任务。任何候选都应说明非零杠杆、真实激活记录和逐任务预期方向。 [ref: C040 10ep]
- 不要把工程单测、AST 或‘提出/实现候选’表述为正式训练通过；不得自行增加 seed、改预算、改 B0/evaluator/Gate/pins，不得把 10ep 单 seed 通过外推为 30ep/200ep 或多 seed 结论。 [ref: C040 10ep]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]

## Evidence index (knowledge_archive refs)
- C029 -> knowledge_archive/C029.md
- C030 -> knowledge_archive/C030.md
- C031 -> knowledge_archive/C031.md
- C032 -> knowledge_archive/C032.md
- C033 -> knowledge_archive/C033.md
- C034 -> knowledge_archive/C034.md
- C035 -> knowledge_archive/C035.md
- C036 -> knowledge_archive/C036.md
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
- C039 -> knowledge_archive/C039.md
- C040 -> knowledge_archive/C040.md
