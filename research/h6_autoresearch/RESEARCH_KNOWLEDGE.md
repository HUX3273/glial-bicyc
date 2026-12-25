# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=48; latest=C048; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C041 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=505a1652de79 | 因果: Task-local CE 只对当前任务 local_C 类的随机线性头优化未归一化特征，不惩罚新类特征与旧类原型的 | 干预: 在 bicyc_lebt_apg.Appr 覆写 distill_bidirectional：先调用 super() 得到  | 变化: 令 u_i=z_i/||z_i||，m_c=normalize(A_g(mu_c))（detac
- C042 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=63e18f45e3e7 | 因果: 边界 transport-adapter 的目标把点态搬运回归 MSE(A_g(z_old),z_new) 与表示反 | 干预: 在 bicyc_lebt.Appr 增加 _pure_transport_adapter_fit_enabled（读 _h6 | 变化: 父适配损失为 L_parent(θ)=MSE(A_g(z^-),z^+)+αL_ac(A_g(Z
- C043 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d79b64a78e74 | 因果: Pooling each transported old-class correlation halfway to  | 干预: Post-boundary rewrite of self.covs[:n_old] correlation shapes  | 变化: Sigma~_c=diag(s_c)[(1-rho)R_c+rho R_pool]diag(s_
- C044 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a91dcbaba189 | 因果: Within-boundary Polyak-Ruppert tail EMA of adapter paramet | 干预: Snapshot/update/install EMA of boundary-local adapter inside b | 变化: theta_bar_k=beta*theta_bar_{k-1}+(1-beta)*theta_
- C045 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c5e63369d135 | 因果: The non-parametric identity-bypass Jacobian term (I - P_D) | 干预: Autograd Jacobian of the new-to-old distillation transport map | 变化: D_g^bd(x)=sg(x)+(D(x)-sg(x))P_D: forward identic
- C046 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=52d1328fc20b | 因果: In dist_c = (u-m_c)^T P_c (u-m_c) on unit vectors, the ori | 干预: Eval-only rescaled precision matrices: at the end of post_trai | 变化: P'_c = (tau*/tau_c) P_c with tau_c = tr(P_c), ta
- C047 [stage10_sync_pending|-] sha=6363456743f9 | 因果: Decompose the boundary feature change into a closed-form r | 干预: _distill_routed feature-facing L_new2old (the only LEBT term t | 变化: L_new2old_eff = MSE(D_g(z_new.detach()), z_old) 
- C048 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8e809b25315a | 因果: The exact optimum of the mean squared chordal distance on  | 干预: QMC prototype write in _adapt_unrouted_quadrature and _adapt_r | 变化: mu_new = (s/||s||) * ||mean_i Y_i|| with s = mea

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C045] C045's hypothesis that removing the entire feature-gradient bypass would improve terminal coverage on both protocols is falsified
- [C045] C046's hypothesis that equalizing per-class precision traces would preserve terminal coverage is falsified on P0: coverage fell to
- [C045] Do not repeat C045's blanket removal of the (I-P_D) feature-gradient bypass without a replacement feature anchor; it produced P3 p
- [C045] Do not repeat C046's eval-only precision trace equalization on covs_inverted; it distorted P0 newborn basins.

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C045] Which component dominates the 30ep collapse: transported covariance drift, class-mean transport drift, adapter map error, backbone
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C045 10ep (ALGORITHM_GATE_FAILED)): "C045 and C046 both failed the 10ep strict gate but exposed complementary halves of the H6 cross-protocol problem. C045 removed the D_g feature-gradient bypass and improved acquisition (P0 coverage 9/10, P3 newest task -2.6 -> -0.4) while P3 retention collapsed through post-introduction excess drop (t5 +6.0, t13 +10.6; d_F_last -1.0), showing that the feature"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- Newest-task terminal tasks carry zero forgetting (per_task_forgetting=0 at t9 P0 / t19 P3 in C015 and C043) yet negative terminal deltas (-2.0/-2.6 C015; -1.7/-5.0 C043), so they are acquisition/peak deficits; P3 t8 in C015 has peak +3.2 but excess forgetting +4.0; P3 t14 has introduction deficit diag -4.2 (C015). [ref: C043 10ep]
- Source audit: patch_eval_official's official_eval calls super(bicyc_lebt.Appr, self).eval which resolves to bicyc.Appr.eval consuming self.means and self.covs_inverted; in _distill_routed every KD term except L_new2old detaches z_new, and D_g(x)=x+(D(x)-x)@P_D has Jacobian (I-P_D)+J_D P_D with P_D eigenvalue floor 0.15. Evidence: ... [ref: C043 10ep]
- C045's 10ep evidence validates that the LEBT feature-gradient bypass (I-P_D) suppresses late-task acquisition: removing it improved P0 coverage to 9/10 and the P0 newest-task terminal delta to +1.2, but it also produced P3 post-introduction excess drop (t5 +6.0, t13 +10.6) and d_F_last -1.0. [ref: C045 10ep]
- C046's 10ep evidence validates that eval-only precision trace scaling preserves P3 retention (16/20, d_F_last +1.35) but can distort P0 newborn basins (coverage 6/10), so readout-precision edits are not a reliable coverage lever. [ref: C045 10ep]
- In the H6-AR LEBT path only L_new2old = MSE(D_g(z_new), z_old) sends gradient into backbone features; L_old2new, cycle and pair terms detach features, so any feature-side mechanism must act through that term. [ref: C045 10ep]
- The canonical evaluator normalizes features and prototypes, so a stored prototype's radial scale is readout-null and its unit direction is the decision-relevant quantity. [ref: C045 10ep]
- AFQC's affine solve is exact at rho=0 for any linear frame motion (verified 1e-6) and D-parameter gradients are bit-identical to the parent (verified 1e-6); SFPC's direction is per-point radial-scale invariant and equal to the Euclidean direction when all radial scales are equal (verified 1e-5). [ref: C045 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]
- The recurring assumption that positive aggregate signed deltas (C041, C042) imply terminal task coverage is again refuted by C043/C044's per-task vectors; coverage remains an independent binding gate. [ref: C043 10ep]
- C043 and C044 confirm that state-side covariance edits and optimizer-trajectory edits are active but do not lift the thin coverage tail; the C015 parent remains at the threshold boundary (8/10, 16/20) and collapses at 30ep. [ref: C043 10ep]
- C045's hypothesis that removing the entire feature-gradient bypass would improve terminal coverage on both protocols is falsified at 10ep: P0 improved to 9/10 but P3 coverage fell to 14/20 with d_F_last -1.0. [ref: C045 10ep]
- C046's hypothesis that equalizing per-class precision traces would preserve terminal coverage is falsified on P0: coverage fell to 6/10 while P3 stayed at 16/20. [ref: C045 10ep]
- The hypothesis that a 10ep pass is predictive of 30ep survival remains falsified for the C015 lineage (C015 10ep passed 8/10, 16/20 but 30ep collapsed to 5/10, 13/20). [ref: C045 10ep]
- The hypothesis that covariance-shape or trace-level edits alone fix the thin-tail failures is falsified by C043 (P0 coverage 4/10), C016 (P0 7/10, P3 12/20) and C042's loss_ac deletion (P0 6/10, P3 15/20). [ref: C045 10ep]
- C045's bypass-detached D transport was active (records emitted with nonzero removed-gradient norms) but ineffective on P3 retention. [ref: C045 10ep]
- C046's eval-only precision trace equalization was active (applied events on both protocols) but ineffective on P0 coverage. [ref: C045 10ep]
- C015's APG support-refresh / P_old calibration was active (support_installed on all post-task-0 boundaries, non-degenerate pold weights) but did not prevent the 30ep coverage collapse or change the covariance trace trajectory. [ref: C045 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Distinguish which part of a feature change is harmful before deleting a feature-gradient term: C045 removed the whole bypass and freed harmful non-affine deformation along with the helpful affine frame motion. [ref: C045 10ep]
- Readout-precision and covariance-shape edits repeatedly fail because they change decision basins globally (C046) or leak into the QMC/LEBT recursion (C043/C016/C019/C021); isolating a mechanism to the smallest consumed object (one feature objective term, or one stored prototype direction) keeps attribution clean. [ref: C045 10ep]
- Protocol asymmetry must be explained by support width and hop count, not by task index: P3's 5-class boundaries and 19 hops explain why freeing features helps acquisition there but hurts retention. [ref: C045 10ep]
- Implementation bugs are caught by exact-invariance and bit-identity tests before formal experiments: the AFQC round-1 failure was a cross-term symmetrization error in the affine solve, found by the affine-invariance test and fixed in round 2. [ref: C045 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Will 10ep coverage gains, if any, persist through 30ep seed0 and 200ep two-seed per-seed coverage gates? [ref: C043 10ep]
- Can thin coverage be lifted while all six signed deltas stay positive on both protocols simultaneously, or are A_last/A_inc/F_last and terminal coverage coupled under the current H6 objective? [ref: C045 10ep]
- How large is the affine-explained fraction of the boundary feature change on real late tasks, and how large is the angular correction between Euclidean and spherical Frechet prototype directions on real QMC clouds? [ref: C045 10ep]
- Do AFQC's non-affine residual and SFPC's direction correction interact with APG feature routing and loss_ac, and should they be combined or kept separate in future rounds? [ref: C045 10ep]
- Does a 10ep gain from either candidate survive 30ep seed 0 and 200ep two-seed per-seed coverage gates? [ref: C045 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not repeat C046's eval-only precision trace equalization on covs_inverted; it distorted P0 newborn basins. [ref: C045 10ep]
- Do not repeat C026's rigid cloud translation to A(mu), C031's margin-based cloud-point movement, C043's covariance correlation pooling, C016's fixed trace gauge, C019's affine covariance transport or C021's Jacobian covariance transport as state-closure fixes. [ref: C045 10ep]
- Do not repeat C044's adapter-parameter EMA, C042's loss_ac deletion in the adapter fit, C029/C030's A-regression loss renormalization, or C019's APG routing-off without a genuinely new mechanism and distinguishing verification. [ref: C045 10ep]
- Do not use task index, task position, protocol label or future information in any mechanism, and do not modify protected evaluator, B0, gates or identity pins. [ref: C045 10ep]
- Do not claim Gate success from unit tests, server CPU tests, preflight or submit; formal adjudication is Controller-owned. [ref: C045 10ep]

## Evidence index (knowledge_archive refs)
- C035 -> knowledge_archive/C035.md
- C036 -> knowledge_archive/C036.md
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
- C039 -> knowledge_archive/C039.md
- C040 -> knowledge_archive/C040.md
- C041 -> knowledge_archive/C041.md
- C042 -> knowledge_archive/C042.md
- C043 -> knowledge_archive/C043.md
- C044 -> knowledge_archive/C044.md
- C045 -> knowledge_archive/C045.md
- C046 -> knowledge_archive/C046.md