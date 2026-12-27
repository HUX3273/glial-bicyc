# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=78; latest=C078; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C071 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6588746eee75 | 因果: Completing the discriminant with b_c = log det C_c = -log  | 干预: Canonical normalized Mahalanobis readout score in bicyc.Appr.e | 变化: s_c(u) = (u-m_c)^T P_c (u-m_c) + log det C_c = d
- C072 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d7d403bd03bb | 因果: Subtracting the stored-prototype centroid from both query  | 干预: Canonical normalized Mahalanobis readout in bicyc.Appr.eval (b | 变化: u'(z) = normalize(z - c_t), m'_c = normalize(mu_
- C073 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0139ce87b95e | 因果: Fitting the deployed boundary adapter on the clean view of | 干预: Boundary adapter refit pair source in bicyc_lebt._adapt_routed | 变化: A* = argmin_A E_{x~D_aug}||A(f_old(x))-f_new(x)|
- C074 [stage200_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED,200ep:ALGORITHM_GATE_FAILED] sha=3e2b536147e6 | 因果: Scoring each query by the mean of the parent quadratic for | 干预: Canonical readout query scoring in bicyc.Appr.eval (bayes bran | 变化: s_c(x) = d_c(u_+)  ->  0.5*[d_c(u_+) + d_c(u_-)]
- C075 [stage10_running|-] sha=ef8a149bf8db | 因果: Replacing the frozen terminal backbone state with its equa | 干预: H6-AR backbone task-boundary state transition in bicyc_apg.App | 变化: theta_{N-1} -> theta_bar = (1/tail(N)) sum_{e=st
- C076 [stage10_running|-] sha=6cbba1d98c55 | 因果: Representing each class as two view-conditioned Gaussian c | 干预: Auxiliary two-component view prototype state (self._vmmp_means | 变化: s_c(x)=0.5[d_c^pool(u_+)+d_c^pool(u_-)] (pooled 
- C077 [superseded|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C078 [superseded|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C074] C074 hypothesis that TTFC pooled two-view readout alignment is sufficient to pass the 30ep confirmation gate is falsified at 30ep
- [C074] C074's implicit claim that aligning the query view convention removes the long-horizon cross-task competition deficit on thin cell
- [C074] Do not repeat C074 TTFC alone as a claimed fix for 30ep P0 d_F_last/coverage or P3 coverage; it is already active in the base and
- [C074] Do not repeat C073 CVT clean-view boundary refit alone as a P3 coverage fix; it failed 10ep with coverage 13/20 despite positive d

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C074] Does C074's 30ep P0 d_F_last -0.23 and coverage shortfall come from terminal backbone-iterate noise/frame variance (tested by C075
- [C074] Why do specific early/mid cells (P0 t3/t5/t6; P3 t1/t2/t4/t5/t7/t12) remain below B0 at 30ep while late P3 tasks improve strongly?
- [C074] Is the pooled single Gaussian's flip-dispersion term measurable as a nonzero view shift and decision change on real H6-AR states,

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C074 30ep (ALGORITHM_GATE_FAILED)): "Evolve task for parent C074 (TTFC pooled two-view readout) and sibling C073 (CVT clean-view boundary refit), both C015-parent and single-seed evidence. C074 passed 10ep seed0 on P0/P3 but failed 30ep confirmation: P0 deltas +1.198/+1.360/-0.230 with coverage 7/10 and P3 deltas +1.192/+2.410/+0.520 with coverage 14/20; the gate reasons are P0 d_F_last not > 0"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C074 TTFC 30ep seed0 confirmation failed: P0 d_A_inc +1.19794, d_A_last +1.3600, d_F_last -0.2300, coverage 7/10; P3 d_A_inc +1.19237, d_A_last +2.4100, d_F_last +0.5200, coverage 14/20; gate reasons P0.d_F_last not > 0, coverage P0 7/10 < 8/10, coverage P3 14/20 < 16/20; canonical matrices valid (not a crash), evidence_scope single_seed_confirmation. [ref: C074 30ep]
- C074 30ep per-task terminal deltas: P0 [+2.7,+0.5,+3.3,-0.7,+1.5,-1.0,-0.3,+4.6,+1.5,+1.5]; P3 [+2.6,-2.6,-3.2,+0.6,-0.4,-0.4,+3.2,-0.4,+3.4,+6.4,+3.2,+2.2,-0.4,+6.6,+4.2,+0.2,+9.2,+4.4,+6.0,+3.4]. [ref: C074 30ep]
- C073 CVT 10ep seed0 screen failed only on coverage P3 13/20 < 16/20 while all six signed deltas were positive: P0 d_A_inc +0.4514, d_A_last +1.4700, d_F_last +2.1900, coverage 8/10; P3 d_A_inc +0.8182, d_A_last +1.2300, d_F_last +1.0000, coverage 13/20 (single_seed_screening). [ref: C074 30ep]
- C015 parent 30ep seed0 failed P0 +0.02/+0.268/-0.43 coverage 5/10 and P3 +1.35/+0.346/+0.28 coverage 13/20; C074's training trajectory equals C015 because TTFC is readout-only, so C074's 30ep changes come solely from the canonical readout. [ref: C074 30ep]
- Canonical H6-AR readout is bicyc.Appr.eval routed by patch_eval_official for LEBT-active stages; covs_inverted is built once per task end from covs via sym(shrink_cov(covs,3)) -> norm_cov -> inv. [ref: C074 30ep]
- Source fact (base 3e2b5361): create_distributions (bicyc.py:549-594) pools unflipped and flipped clean-view features into one class buffer, then stores one pooled mean/cov per class; no backbone weight averaging exists in train_backbone (bicyc_apg.py:815-1102), and adapt_unrouted_quadrature/adapt_routed transport only the pooled Gaussian. [ref: C074 30ep]
- H6-AR runner uses --apg-mode lebt_apg_transport_aware (mapped to APG plastic/on-path), GLIA_LEBT_START_TASK=5, GLIA_APG_START_TASK=6, and H6-AR config enables QMC-GC, whitened_centers_fisher basis, APG support refresh, amap separability and C074 TTFC. [ref: C074 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C051 SRWA anchor weighting was active at 30ep (anchored_batches>0, unit-mean weights) yet P0 coverage stayed 5/10 and P3 13/20. [ref: C054 10ep]
- C074's implicit claim that aligning the query view convention removes the long-horizon cross-task competition deficit on thin cells is not supported: at 30ep early/mid cells remain negative (P0 t3/t5/t6; P3 t1/t2/t4/t5/t7/t12) even as late tasks improve strongly. [ref: C074 30ep]
- C073 CVT hypothesis that clean-view boundary refit alone is sufficient for P3 coverage is falsified at 10ep seed0: all six signed deltas were positive but P3 coverage was 13/20 < 16/20. [ref: C074 30ep]
- The general assumption that a 10ep seed0 strict pass predicts 30ep confirmation is falsified by C074 (and earlier C015): both passed 10ep and failed 30ep on P0 forgetting/coverage; 10ep remains a screen only. [ref: C074 30ep]
- C074 TTFC was active on the canonical eval path and moved decisions/metrics (10ep passed both protocols; 30ep P3 A_last +2.41), but it did not achieve the 30ep gate: P0 d_F_last -0.23 and coverage 7/10, P3 coverage 14/20; active but not sufficient. [ref: C074 30ep]
- C073 CVT was active in the boundary refit view path and produced six positive 10ep deltas, but P3 coverage stayed 13/20 and the candidate failed the screen; active but not sufficient for P3 coverage. [ref: C074 30ep]
- Inherited C015 mechanisms (QMC-GC quadrature state, whitened Fisher LEBT basis, APG support refresh, amap separability gating, ridge-affine support anchor) remained active in both siblings without preventing gate failure; no claim is made that they are individually ineffective, only that the combined current stack is insufficient. [ref: C074 30ep]
- C074 TTFC leaves the training trajectory bit-identical to the parent (readout-only), so its limitation at 30ep cannot be attributed to a changed training-state trajectory; boundary state accumulation remains unaddressed. [ref: C074 30ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 表示学习的反坍缩正则与 transport-map 拟合不是同一目标。C042 的数值测试显示 alpha*loss_ac 会抬高低方差映射坐标的方差，而纯 pair-MSE 仍能学习映射，提供了可检验的方差偏置通道。 [ref: C040 10ep]
- C074's 30ep negative cells concentrate in early/mid tasks while late tasks improve, which points to accumulated boundary feature-state/transport effects rather than newest-task learning failure; mechanisms should target the boundary state or prototype representation. [ref: C074 30ep]
- C073 CVT produced six positive 10ep deltas yet failed on P3 coverage 13/20; positive aggregate deltas with a single coverage shortfall are still a hard Gate failure. [ref: C074 30ep]
- Coverage and per-task terminal delta vectors must be inspected alongside the six canonical signed deltas; single-seed 10ep/30ep evidence must be labelled single_seed. [ref: C074 30ep]
- The two new hypotheses are causally distinct: C075 changes the backbone boundary state transition (optimization/iterate variance), while C076 changes the prototype state representation/readout (two-view mixture vs pooled Gaussian); they must be tested independently before any combination. [ref: C074 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Why do specific early/mid cells (P0 t3/t5/t6; P3 t1/t2/t4/t5/t7/t12) remain below B0 at 30ep while late P3 tasks improve strongly? Per-task dtaw/dgap decomposition at 30ep is not yet available in the local read-only snapshot. [ref: C074 30ep]
- Is the pooled single Gaussian's flip-dispersion term measurable as a nonzero view shift and decision change on real H6-AR states, and does matched-view two-component scoring improve the thin cells without adding covariance-estimation variance? [ref: C074 30ep]
- Does boundary tail weight averaging (C075) reduce feature-frame drift without lagging acquisition, and does its relative tail rule behave consistently at 10/30/200ep? [ref: C074 30ep]
- Do C075 and C076 remain complementary or conflict when formally evaluated? They must not be merged before independent evidence exists. [ref: C074 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old. [ref: C061 10ep]
- Do not repeat C074 TTFC alone as a claimed fix for 30ep P0 d_F_last/coverage or P3 coverage; it is already active in the base and failed 30ep. [ref: C074 30ep]
- Do not repeat C073 CVT clean-view boundary refit alone as a P3 coverage fix; it failed 10ep with coverage 13/20 despite positive deltas. [ref: C074 30ep]
- Do not treat a six-positive 10ep screen as 30ep success; require 30ep confirmation and 200ep two-seed evidence where applicable. [ref: C074 30ep]
- Do not repeat C071 log-volume additive readout bias, C072 prototype-centroid readout centring, C069 boundary-write centroid subtraction, or C070 angular cycle closure without a materially new mathematical object; keep their exact-variant boundaries. [ref: C074 30ep]
- Do not merge C075 and C076 before separate formal evaluation, do not add protocol-specific parameters or task-index branches, and do not run Worker GPU training, extra seeds, or GitHub pushes. [ref: C074 30ep]

## Evidence index (knowledge_archive refs)
- C063 -> knowledge_archive/C063.md
- C064 -> knowledge_archive/C064.md
- C065 -> knowledge_archive/C065.md
- C066 -> knowledge_archive/C066.md
- C067 -> knowledge_archive/C067.md
- C068 -> knowledge_archive/C068.md
- C069 -> knowledge_archive/C069.md
- C070 -> knowledge_archive/C070.md
- C071 -> knowledge_archive/C071.md
- C072 -> knowledge_archive/C072.md
- C073 -> knowledge_archive/C073.md
- C074 -> knowledge_archive/C074.md