# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=46; latest=C046; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C039 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0d53e79455da | 因果: A trace-one full-support QMC pushforward of persistent LEB | 干预: After the parent's routed QMC-GC state write, evaluate the sam | 变化: For fixed QMC Z and each old Gaussian, X_c=mu_c+
- C040 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=aec7be4a4e4f | 因果: Transport decay based on effective discriminative rank of  | 干预: Compute effective rank from eigenvalues of between-class scatt | 变化: Let Sb = Mc^T @ Mc / (C-1) be between-class scat
- C041 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=505a1652de79 | 因果: Task-local CE 只对当前任务 local_C 类的随机线性头优化未归一化特征，不惩罚新类特征与旧类原型的 | 干预: 在 bicyc_lebt_apg.Appr 覆写 distill_bidirectional：先调用 super() 得到  | 变化: 令 u_i=z_i/||z_i||，m_c=normalize(A_g(mu_c))（detac
- C042 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=63e18f45e3e7 | 因果: 边界 transport-adapter 的目标把点态搬运回归 MSE(A_g(z_old),z_new) 与表示反 | 干预: 在 bicyc_lebt.Appr 增加 _pure_transport_adapter_fit_enabled（读 _h6 | 变化: 父适配损失为 L_parent(θ)=MSE(A_g(z^-),z^+)+αL_ac(A_g(Z
- C043 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d79b64a78e74 | 因果: Pooling each transported old-class correlation halfway to  | 干预: Post-boundary rewrite of self.covs[:n_old] correlation shapes  | 变化: Sigma~_c=diag(s_c)[(1-rho)R_c+rho R_pool]diag(s_
- C044 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a91dcbaba189 | 因果: Within-boundary Polyak-Ruppert tail EMA of adapter paramet | 干预: Snapshot/update/install EMA of boundary-local adapter inside b | 变化: theta_bar_k=beta*theta_bar_{k-1}+(1-beta)*theta_
- C045 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C046 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C042] C042 hypothesis that removing alpha*loss_ac only from both boundary transport-adapter loops yields a variance-unbiased map that im
- [C042] Implicit C042 assumption that a more variance-unbiased adapter objective preserves A_last while improving F_last: falsified on P0
- [C042] Do not repeat C042's deletion of loss_ac from adapter fitting as if it were a coverage fix; it improved P0 F_last but lost P0 A_la
- [C042] Do not repeat C041 XPAS cross-prototype angular repulsion or earlier APG scalar/rank/fraction decay, per-sample projection, moment

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C042] Does C015's 30ep coverage collapse come mainly from old-class covariance-shape noise, class-mean transport drift, adapter-map esti
- [C042] How much of the 10ep weakest-task tail (P0 t5/t9, P3 t8/t13/t14/t19) is acquisition-limited peak deficit versus forgetting? C015 t
- [C042] Can the six positive deltas from C042 be retained while restoring P0 A_last and adding coverage margin, or are A_last/A_inc/F_last
[frontier compacted; see mechanism_fingerprints.json]
<!-- CURRENT_RESEARCH_FRONTIER_END -->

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C042 10ep (ALGORITHM_GATE_FAILED)): "Evolve postmortem for failed C042 (parent C015, sha 63e18f45e3e7) with sibling C041 (sha 505a1652de79). Both candidates passed all six signed canonical deltas at 10ep seed0 but failed only terminal task coverage: C042 scored P0 coverage 7/10 and P3 15/20 (P0 d_A_last=+1.070, d_A_inc=+0.260, d_F_last=+2.010; P3 d_A_last=+1.790, d_A_inc=+0.879, d_F_last=+0.600"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C015 10ep seed0 为 P0 8/10（+1.44/+0.469/+1.73）和 P3 16/20（+1.94/+0.909/+0.74）；C015 30ep 为 P0 5/10（d_A_last=+0.02、d_F_last=-0.43）和 P3 13/20，因此短程通过不能保证长程保持。 [ref: C040 10ep]
- C041 服务器 CPU 测试：第 2 轮新测试 11/11 OK、相关回归 153/153 OK，AST rc=0、9 个 payload 文件 SHA256 全匹配；C042 第 1 轮新测试 9/9 OK、相关回归 153/153 OK，AST rc=0、9 个 payload 文件 SHA256 全匹配。两者均未启动正式 GPU 训练。 [ref: C040 10ep]
- 基线 8d02c33f 的完整 discover 有 186 个测试，其中 test_h6_autoresearch_reliability.py 与 test_h6_ar_foundation.py 已存在 14 failures+1 error；两个候选均在排除这两个预先失败模块后的全部其余测试上保持通过，未新增失败。 [ref: C040 10ep]
- C042 10ep seed0 v3_strict result: P0 d_A_last=+1.070, d_A_inc=+0.260, d_F_last=+2.010, coverage 7/10; P3 d_A_last=+1.790, d_A_inc=+0.879, d_F_last=+0.600, coverage 15/20; gate_verdict ALGORITHM_GATE_FAILED with gate reasons only the two coverage shortfalls (P0 7/10 < 8/10, P3 15/20 < 16/20). Evidence: autoresearch-evidence ... [ref: C042 10ep]
- Sibling C041 10ep seed0 result: P0 +1.210/+0.569/+1.270, coverage 7/10; P3 +1.730/+0.924/+0.420, coverage 15/20; gate failed only on coverage thresholds. Evidence: research/h6_autoresearch/candidates/C041/10ep/result.json. [ref: C042 10ep]
- Parent C015 10ep seed0 passed with P0 +1.440/+0.469/+1.730, coverage 8/10 and P3 +1.940/+0.909/+0.740, coverage 16/20; C015 30ep failed with P0 coverage 5/10, d_F_last=-0.43 and P3 coverage 13/20. Evidence: C015 result.json and knowledge_archive/C015.md. [ref: C042 10ep]
- C042 per-task terminal deltas versus B0 were P0 [3.8,0.2,3.2,1.0,2.0,-0.9,4.1,-0.2,0.0,-2.5] and P3 [3.8,1.8,2.0,2.0,4.0,0.2,6.6,1.6,-0.8,4.0,-0.8,0.8,9.0,-2.0,-3.4,3.0,2.6,1.4,3.2,-3.2], confirming that six positive aggregate deltas coexist with negative/non-positive task cells. [ref: C042 10ep]
- The immutable C042 evidence bundle exposes only generic mechanism_diagnostics/diag_counts.json (apg 357/717 lines, lebt 10/20, pgq 19/39, pgq_eval 55/210) and no candidate-specific boundary records, so C042 activation cannot be attributed beyond the implementation and generic counters. [ref: C042 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- C035 的 Ca 写入与 C036 的 covs_inverted_readout 自检表尺在源码上看似有状态活动，但 canonical 评估经 patch_eval_official 后不使用这些对象，两候选矩阵与 C015 完全相同，属于工程路径未激活，而非有效的算法干预。 [ref: C040 10ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]
- C042 hypothesis that removing alpha*loss_ac only from both boundary transport-adapter loops yields a variance-unbiased map that improves P0/P3 terminal coverage: falsified at 10ep seed0 screening by coverage 7/10 (P0) and 15/20 (P3) despite all six signed deltas positive. [ref: C042 10ep]
- Implicit C042 assumption that a more variance-unbiased adapter objective preserves A_last while improving F_last: falsified on P0 (A_last delta fell from C015's +1.44 to +1.07) and P3 (F_last delta fell from +0.74 to +0.60) at this stage. [ref: C042 10ep]
- C041 sibling hypothesis that task-agnostic cross-prototype angular potential XPAS raises terminal coverage: falsified at 10ep by coverage 7/10 and 15/20; broader P3 peaks came with higher early-task forgetting. [ref: C042 10ep]
- The recurring assumption that six positive aggregate signed deltas imply terminal coverage is again falsified by both C041 and C042. [ref: C042 10ep]
- C042's pure pair-MSE adapter fitting was implemented in both adaptation routes and all six aggregate deltas remained positive, but the coverage tail did not improve and P0 A_last dropped; without candidate-specific boundary telemetry in immutable evidence, the magnitude of loss_ac removal effects on mapped covariance shape cannot be reconstructed from the ... [ref: C042 10ep]
- C041's XPAS angular repulsion was implemented on backbone features and changed P3 peak accuracy on multiple tasks, but also raised forgetting and lost one covered task on each protocol, so the acquisition gain was not converted into net terminal coverage. [ref: C042 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 表示学习的反坍缩正则与 transport-map 拟合不是同一目标。C042 的数值测试显示 alpha*loss_ac 会抬高低方差映射坐标的方差，而纯 pair-MSE 仍能学习映射，提供了可检验的方差偏置通道。 [ref: C040 10ep]
- Changing the boundary adapter objective (C042 deleting loss_ac) traded P0 A_last for F_last and disturbed a brittle coverage set; objective-level variance arguments must be accompanied by a narrow intervention that leaves acquisition and weak tasks intact. [ref: C042 10ep]
- C042's own immutable evidence contains only generic diag_counts; future candidates must emit structured boundary telemetry (active flags, effect counters) into the existing JSONL channels so activation and effect can be audited. [ref: C042 10ep]
- A 10ep seed0 pass is fragile and single-seed screening cannot establish robustness; coverage must be protected on both protocols simultaneously, and 30ep/200ep outcomes remain open. [ref: C042 10ep]
- When the parent is already at the coverage threshold, prefer mechanisms that mathematically preserve parts of the state (e.g. diagonal/trace or backbone features) so any movement can be attributed and fewer existing covered tasks are at risk. [ref: C042 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Does C015's 30ep coverage collapse come mainly from old-class covariance-shape noise, class-mean transport drift, adapter-map estimation variance, or backbone feature plasticity? C043 and C044 test the first and third in isolation. [ref: C042 10ep]
- How much of the 10ep weakest-task tail (P0 t5/t9, P3 t8/t13/t14/t19) is acquisition-limited peak deficit versus forgetting? C015 t8 has peak +3.2 but +4.0 excess forgetting, while t9/t19 have forgetting 0 and negative peaks. [ref: C042 10ep]
- Can the six positive deltas from C042 be retained while restoring P0 A_last and adding coverage margin, or are A_last/A_inc/F_last and terminal coverage fundamentally coupled under the H6 feature objective? [ref: C042 10ep]
- Will 10ep coverage improvements from a state-side mechanism survive 30ep P0 d_F_last and 200ep two-seed per-seed coverage gates? [ref: C042 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not repeat C042's deletion of loss_ac from adapter fitting as if it were a coverage fix; it improved P0 F_last but lost P0 A_last and both coverage cells (7/10, 15/20). [ref: C042 10ep]
- Do not repeat C041 XPAS cross-prototype angular repulsion or earlier APG scalar/rank/fraction decay, per-sample projection, momentum carry, or covariance W Sigma W^T / Jacobian replacement without new mathematical objects and distinguishing diagnostics. [ref: C042 10ep]
- Do not add task-id, protocol, seed, or budget-specific branches or tune coefficients separately for P0 and P3; keep one universal rule. [ref: C042 10ep]
- Do not infer mechanism activation or effectiveness from aggregate scores or generic line counts alone, and never call engineering tests or submit success a Gate pass. [ref: C042 10ep]
- Do not merge C043 and C044 into one hybrid before independent Controller experiments; they must remain separately ablatable and tested. [ref: C042 10ep]

## Evidence index (knowledge_archive refs)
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
- C041 -> knowledge_archive/C041.md
- C042 -> knowledge_archive/C042.md