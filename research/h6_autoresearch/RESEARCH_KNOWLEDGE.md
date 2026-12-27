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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C074 200ep (ALGORITHM_GATE_FAILED)): "C074 TTFC (pooled two-view readout alignment, parent C015) 200ep two-seed confirmation FAILED both protocols. P0: A_last 52.82 vs B0 52.98 (d -0.16), A_inc +0.90, F_last +0.83, coverage 6/10 (s0) and 6/10 (s1). P3: A_last 43.26 vs B0 43.06 (+0.20), A_inc +0.28, F_last +5.19, coverage 9/20 (s0) and 10/20 (s1). Gate reasons: P0 d_A_last not >0; P0/P3 coverage"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- Canonical H6-AR readout is bicyc.Appr.eval routed by patch_eval_official for LEBT-active stages; covs_inverted is built once per task end from covs via sym(shrink_cov(covs,3)) -> norm_cov -> inv. [ref: C074 30ep]
- P0 200ep (seeds 0/1): A_last 53.05->52.28 (-0.77) / 52.91->53.36 (+0.45); A_inc +0.654/+1.141; F_last +0.250/+1.400 (less forgetting); terminal coverage 6/10 both seeds. [ref: C074 200ep]
- P3 200ep (seeds 0/1): A_last 42.72->43.16 (+0.44) / 43.39->43.35 (-0.04); A_inc +0.387/+0.167; F_last +5.010/+5.370; terminal coverage 9/20 and 10/20. [ref: C074 200ep]
- P0 per-task terminal deltas s0/s1: t0 +5.1/+1.1, t2 +3.9/+3.1, t4 +0.1/+5.4, t5 +1.7/+4.1, t7 -8.1/-6.5, t8 -3.7/-0.7, t9 -4.4/-4.0; t9 is the newest task with immediate=terminal. [ref: C074 200ep]
- P3 per-task terminal deltas s0/s1: t0 +19.0/+15.2, t1 +7.8/+6.8, t2 +12.6/+7.0, t3 +13.4/+8.4, t4 +9.2/+13.4; late t13 -8.0/-2.2, t16 -5.8/-8.2, t17 -10.0/-15.0, t18 -4.8/-8.6, t19 -15.6/-19.8. [ref: C074 200ep]
- Immediate (diagonal) mean delta: P0 -1.29 (s0) / -1.38 (s1); P3 -8.23 (s0) / -8.86 (s1). P3 late immediate deltas reach -15..-23 (t17/t18) showing boundary-accumulated plasticity loss. [ref: C074 200ep]
- Positive late gain (terminal - immediate) for C074 in P3 second half: s0 t14 +0.8, t15 +4.6, t16 +12.2, t17 +1.0, t18 +11.8; s1 t15 +4.6, t16 +2.2, t17 +3.2, t18 +8.6. C074 late-gain>0 on 5/20 (s0) and 4/20 (s1) tasks vs B0 1/20 (s0, +0.2) and 0/20 (s1). Peak gain over later stages >0 for C074 on nearly all P3 t10-t18 (up to +14.8) vs ~0 for B0. [ref: C074 200ep]
- Aligned relative-position comparison (10 bins, P0 task b vs P3 tasks 2b,2b+1): terminal delta thirds P0 +1.46/+2.08/-4.57 vs P3 +7.39/-1.43/-7.75; cross-protocol bin correlation final r=0.50, immediate r=0.88, forgetting r=0.05. [ref: C074 200ep]
- C074's 200ep evidence decision D0087 recorded (ALGORITHM_GATE_FAILED); 30ep postmortem in archive predates 200ep and its statement that late P3 tasks improve strongly does not hold at 200ep. [ref: C074 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- + [ref: C035 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- C074 TTFC was active on the canonical eval path and moved decisions/metrics (10ep passed both protocols; 30ep P3 A_last +2.41), but it did not achieve the 30ep gate: P0 d_F_last -0.23 and coverage 7/10, P3 coverage 14/20; active but not sufficient. [ref: C074 30ep]
- C073 CVT was active in the boundary refit view path and produced six positive 10ep deltas, but P3 coverage stayed 13/20 and the candidate failed the screen; active but not sufficient for P3 coverage. [ref: C074 30ep]
- Inherited C015 mechanisms (QMC-GC quadrature state, whitened Fisher LEBT basis, APG support refresh, amap separability gating, ridge-affine support anchor) remained active in both siblings without preventing gate failure; no claim is made that they are individually ineffective, only that the combined current stack is insufficient. [ref: C074 30ep]
- C074 TTFC leaves the training trajectory bit-identical to the parent (readout-only), so its limitation at 30ep cannot be attributed to a changed training-state trajectory; boundary state accumulation remains unaddressed. [ref: C074 30ep]
- TTFC pooled two-view readout alignment alone is sufficient for 200ep cross-protocol generalization (fails P0 A_last and both-protocol coverage at seeds 0/1). [ref: C074 200ep]
- TTFC's implicit claim that aligning query view convention removes long-horizon cross-task competition deficit fails at 200ep: P0 t7/t9 and P3 second-half tasks remain strongly negative. [ref: C074 200ep]
- 10ep/30ep positive deltas or a 10ep STAGE_PASSED cannot be extrapolated to 200ep success (C074 passes 10ep, fails 30ep and 200ep with worsening coverage). [ref: C074 200ep]
- TTFC is active on the canonical readout path and reduces forgetting (P3 F_last +5.19, early-task terminal gains) but does not protect late-task acquisition at 200ep; net coverage fails. [ref: C074 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Coverage and per-task terminal delta vectors must be inspected alongside the six canonical signed deltas; single-seed 10ep/30ep evidence must be labelled single_seed. [ref: C074 30ep]
- A 10ep/30ep pass is only a screen: 200ep exposes accumulated plasticity loss and coverage collapse invisible at shorter budgets. [ref: C074 200ep]
- Readout-only view alignment buys early-task forgetting reduction but progressively impairs new-task acquisition as boundaries accumulate; evaluate per-position immediate accuracy across the whole sequence, not only aggregate A_last. [ref: C074 200ep]
- Late tasks can show terminal accuracy above their own immediate accuracy (positive delayed consolidation / backward transfer) while immediate learning is far below baseline; track diagonal and terminal separately and do not read terminal gains as acquisition. [ref: C074 200ep]
- P0 t7/t9 and P3 second-half t10-t19 are the hard coverage cells at 200ep; mechanism design must target boundary-accumulated state/representation drift rather than further readout alignment. [ref: C074 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does boundary tail weight averaging (C075) reduce feature-frame drift without lagging acquisition, and does its relative tail rule behave consistently at 10/30/200ep? [ref: C074 30ep]
- Do C075 and C076 remain complementary or conflict when formally evaluated? They must not be merged before independent evidence exists. [ref: C074 30ep]
- What mechanism causes C074's positive late gain (terminal > immediate on P3 t14-t18) while its immediate accuracy is much lower than B0? Does later boundary transport/readout geometry shift old-class scores upward over subsequent tasks? [ref: C074 200ep]
- Why does P3 immediate accuracy collapse progressively after ~t10 (diag delta -8 to -20) while P0 only mildly declines (-1 to -6)? [ref: C074 200ep]
- Can a mechanism preserve C074's early forgetting gains while restoring late-task acquisition/plasticity across 20 boundaries? [ref: C074 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要用 10ep 全正推断 30ep 或 200ep 收益；不要用单 seed 声称跨种子稳健性。 [ref: C009 30ep]
- Do not repeat C073 CVT clean-view boundary refit alone as a P3 coverage fix; it failed 10ep with coverage 13/20 despite positive deltas. [ref: C074 30ep]
- Do not treat a six-positive 10ep screen as 30ep success; require 30ep confirmation and 200ep two-seed evidence where applicable. [ref: C074 30ep]
- Do not repeat C071 log-volume additive readout bias, C072 prototype-centroid readout centring, C069 boundary-write centroid subtraction, or C070 angular cycle closure without a materially new mathematical object; keep their exact-variant boundaries. [ref: C074 30ep]
- Do not merge C075 and C076 before separate formal evaluation, do not add protocol-specific parameters or task-index branches, and do not run Worker GPU training, extra seeds, or GitHub pushes. [ref: C074 30ep]
- Do not repeat C074 TTFC pooled two-view readout alignment alone as a claimed fix for 200ep A_last/coverage; it already fails 30ep and 200ep. [ref: C074 200ep]
- Do not treat a 10ep/30ep pass or positive aggregate deltas as predicting 200ep success. [ref: C074 200ep]

## Evidence index (knowledge_archive refs)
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
- C075 -> knowledge_archive/C075.md
- C076 -> knowledge_archive/C076.md