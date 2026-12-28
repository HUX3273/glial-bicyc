# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=104; latest=C104; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C097 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ff3b4d0e093d | 因果: Expressing the backbone anchor in feature-scale-relative u | 干预: The LEBT new->old anchor term L_new2old in bicyc_lebt.Appr._di | 变化: L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 
- C098 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=fbae807f5fd4 | 因果: Evaluating the post-transport separability ratio in a comm | 干预: The scalar sep_loss that drives exposure_gain = 1/(1+sep_loss) | 变化: sep_loss = clip(1 - [sbn/(sbn+sw)]/[sb/(sb+sw)],
- C099 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6a7d402fc618 | 因果: Norm-preserving minimum-norm convex combination (two-objec | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook on features  | 变化: g_in -> g_in - g_c - g_k + g_new; if <g_c,g_k><0
- C100 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dba21753357e | 因果: Replacing the paired MSE anchor by the permutation-invaria | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = mean_{b,s}(D_g(z_new)-z_old)^2 -> (1
- C101 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=08d06ee8c598 | 因果: Scoring the L2-normalised pooled raw two-view query featur | 干预: bicyc.Appr.eval bayes-branch query scoring (canonical acc_tag  | 变化: s_c(x)=0.5[q_c(u_+)+q_c(u_-)] -> s_c(x)=q_c(norm
- C102 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=33db17df462f | 因果: Measuring the same paired residual in the Mahalanobis metr | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = (1/(B S)) sum_b r_b^T I r_b -> (1/(B
- C103 [stage10_running|-] sha=af0f3e6c171b | 因果: protecting the readout's old-class argmin decision structu | 干预: the default anchor branch of bicyc_lebt.Appr._distill_routed ( | 变化: L_new2old: mean_b ||D_g(z_new_b) - z_old_b||^2 -
- C104 [stage10_running|-] sha=71740bf94f3d | 因果: a plasticity regularizer computed on a filtered proxy view | 干预: the anti-collapse call site of bicyc_apg.Appr.train_backbone ( | 变化: ac: loss_ac(P z, beta) -> loss_ac(z, beta); the 

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C101] C101 PVQ hypothesis that scoring the L2-normalised pooled raw two-view query feature once (matching the prototype's estimator conv
- [C101] C102 WCA hypothesis that measuring the same paired new->old residual in the frozen teacher batch Mahalanobis metric (trace-normali
- [C101] Do not re-submit C101's pooled-view query readout (PVQ) as a coverage fix: its 30ep result was worse than the parent on P0 forgett
- [C101] Do not re-submit C102's teacher-batch Mahalanobis anchor metric (WCA): it failed 10ep on P3 retention and coverage; do not tune th

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C101] Does the decision-margin anchor (C103) preserve retention (F_last, P3 t8/t13) at 30ep/200ep while improving acquisition, or does f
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C101 30ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C101 (PVQ pooled-view readout, sha 08d06ee8) and sibling C102 (WCA whitened batch anchor, sha 33db17df), both on parent C074 (3e2b5361) / base 3a8ccf5b. C101 passed the 10ep seed0 screen (STAGE_PASSED) but failed the 30ep confirmation gate (P0 d_F_last -0.92, coverage 6/10; P3 d_F_last -0.01, coverage 16/20). Because PVQ is"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- PVQ is eval-only: its training code is bit-identical to parent C074, so the C101 10ep->30ep reversal is a pure readout-convention effect measured on the same trained trajectory; readout-estimator gains are horizon-dependent and cannot be read as training-side improvement. [ref: C101 30ep]
- C102 WCA (sha 33db17df) 10ep seed0 FAILED: P3 d_F_last -0.13, coverage P3 13/20 < 16/20; replacing the paired coordinate anchor's Euclidean metric by the teacher-batch Mahalanobis metric is harmful at 10ep. [ref: C101 30ep]
- C100 MSKD (sha dba21753) 10ep: P3 collapsed to -1.450/-0.661/-2.250 with coverage 8/20 while P0 stayed positive (+1.020/+0.541/+0.980, cov 6/10); per-instance pairing in the backbone anchor is load-bearing on P3 (teacher feature power 16.4 P0 vs 121.3 P3, parent anchor MSE 2.10 vs 38.36). [ref: C101 30ep]
- C099 Pareto (sha 6a7d402f) 10ep: six deltas positive but coverage 6/10 (P0) and 15/20 (P3); its own telemetry shows pareto_cos positive (0.049 P0 / 0.063 P3) with zero degenerate merges, so the assumed frequent CE/KD directional conflict did not materialise. [ref: C101 30ep]
- Parent C074 (3e2b5361): 10ep P0 8/10, P3 16/20 (uncovered P0 t5 -0.4, t9 -1.7; P3 t8 -0.8, t13 -2.6, t14 -1.0, t19 -3.0); 30ep P0 d_F_last -0.23 cov 7/10; 200ep P0 A_last -0.16 cov 6/10, P3 F_last +5.19 cov 9-10/20 with a -16 pp T11-T19 immediate-acquisition collapse. [ref: C101 30ep]
- Recurring pattern: 10ep passes are not predictive of 30ep (C074, C076, C082 and C101 all passed 10ep and failed 30ep); the long-horizon degradation is systematic and acquisition-shaped at the tail. [ref: C101 30ep]
- Source facts verified this round: bicyc_lebt._distill_routed's default anchor branch is L_new2old = F.mse_loss(z_old_hat, z_old) (the only backbone-reaching KD term, lambda_bi=2.95); the canonical readout L2-normalises query/prototypes and scores inv(norm_cov(shrink_cov(cov,3))); the frozen anti-collapse loss_ac is computed on the APG-routed view ... [ref: C101 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 9 [ref: C039 10ep]
- C092 CMG hinge active (violation fraction 0.937/0.978, hinge mean 0.341/0.489) but P3 coverage stayed 14/20. [ref: C092 10ep]
- < [ref: C094 10ep]
- The inherited C074 stack (QMC-GC quadrature state, class-centre LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both failed candidates without preventing coverage shortfalls. [ref: C100 10ep]
- C101 PVQ hypothesis that scoring the L2-normalised pooled raw two-view query feature once (matching the prototype's estimator convention, removing the class-dependent flip-chord penalty) sharpens thin-cell cross-task arbitration and lifts coverage is not supported at 30ep seed0: the readout change passed 10ep but degraded P0 forgetting (d_F_last -0.92 vs ... [ref: C101 30ep]
- C102 WCA hypothesis that measuring the same paired new->old residual in the frozen teacher batch Mahalanobis metric (trace-normalised readout precision) releases anchor pressure on broad directions and strengthens narrow ones is not supported at 10ep seed0: P3 d_F_last was -0.13 and P3 coverage fell to 13/20, so reshaping the coordinate residual's metric is ... [ref: C101 30ep]
- C101 PVQ was active (eval-time pooled-view readout, decision-change telemetry non-zero at 10ep) and passed the 10ep screen, yet its 30ep result was worse than the parent on P0 forgetting and coverage; the mechanism's effect is real but horizon-dependent and net-negative at confirmation. [ref: C101 30ep]
- C102 WCA was active (whitened anchor computed on every LEBT batch) yet failed the 10ep screen on P3 retention and coverage; anchor-metric reshaping does not release the thin cells. [ref: C101 30ep]
- The inherited C074 stack (QMC-GC quadrature state, whitened-centers-fisher LEBT basis, APG separability/support refresh, TTFC readout) stayed active in both failed candidates without preventing coverage shortfalls at 30ep. [ref: C101 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Per-instance pairing in the backbone anchor is load-bearing on P3 (C100), and reshaping the coordinate residual's metric is harmful (C102): anchor edits must preserve pairing and change the target structure, not just the metric. [ref: C101 30ep]
- The 10ep coverage gate is a per-task Pareto criterion while aggregate deltas are redistributive; watch per-task terminal delta vectors, not just aggregates. [ref: C101 30ep]
- When a gradient-direction correction (C099 Pareto) fails, verify its premise against the candidate's own telemetry before building on it; the conflict premise was false (positive mean cosine), so the merge acted as a near-identity rescaling. [ref: C101 30ep]
- The manual research requirement redirected this round from gradient-direction fiddling to the objectives themselves: C103 changes what the KD anchor protects (decisions instead of coordinates) and C104 changes where the plasticity regularizer acts (the unrouted tensor the KD objective moves), both at unchanged dose and without new coefficients. [ref: C101 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Are the recurring P3 thin cells t8/t13 (retention) and t14/t19 (acquisition) causally independent, and which mechanism lifts one without the other? [ref: C100 10ep]
- Does the unrouted anti-collapse (C104) close a real blind spot (uac_gap > 0 on real batches) and limit KD-induced collapse without a dose confound, or is the unrouted tensor already un-collapsed (uac_unrouted_viol_frac ~ 0)? [ref: C101 30ep]
- Are the recurring P3 thin cells t8/t13 (retention) and t14/t19 (acquisition) causally independent, and do the two objective-side mechanisms lift them through different channels? [ref: C101 30ep]
- Do any 10ep-positive mechanisms survive 30ep seed0 and 200ep seeds [0,1], given that C074, C076, C082 and C101 all passed 10ep and failed 30ep? [ref: C101 30ep]
- Is the B0-H6WEIGHT vs Official-B0 reference identity resolved Controller-side before formal promotion? [ref: C101 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not treat six positive aggregate signed deltas, active counters or nonzero auxiliary losses as coverage or gate success. [ref: C100 10ep]
- Do not re-submit C101's pooled-view query readout (PVQ) as a coverage fix: its 30ep result was worse than the parent on P0 forgetting and coverage, and readout-convention edits are horizon-dependent estimator artifacts on this stack. [ref: C101 30ep]
- Do not re-submit C102's teacher-batch Mahalanobis anchor metric (WCA): it failed 10ep on P3 retention and coverage; do not tune the ridge multiple or add a scalar weight to the whitened anchor after a gate failure. [ref: C101 30ep]
- Do not re-submit C100's Bures-Wasserstein batch-moment anchor or C099's Pareto CE/KD feature-gradient merge without a materially new mechanism (pairing is load-bearing on P3; the conflict premise was false). [ref: C101 30ep]
- Do not treat six positive aggregate signed deltas, active counters or nonzero auxiliary losses as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed 10ep screen. [ref: C101 30ep]

## Evidence index (knowledge_archive refs)
- C091 -> knowledge_archive/C091.md
- C092 -> knowledge_archive/C092.md
- C093 -> knowledge_archive/C093.md
- C094 -> knowledge_archive/C094.md
- C095 -> knowledge_archive/C095.md
- C096 -> knowledge_archive/C096.md
- C097 -> knowledge_archive/C097.md
- C098 -> knowledge_archive/C098.md
- C099 -> knowledge_archive/C099.md
- C100 -> knowledge_archive/C100.md
- C101 -> knowledge_archive/C101.md
- C102 -> knowledge_archive/C102.md