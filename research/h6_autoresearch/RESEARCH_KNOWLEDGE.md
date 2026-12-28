# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=102; latest=C102; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C095 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=e82121891343 | 因果: MRAA feature-gradient norm decays as ~1/sqrt(C) with old-c | 干预: Scalar rescaling of the existing MRAA loss in bicyc_lebt._dist | 变化: L_MRAA -> sqrt(C/C0) * L_MRAA, with C0 = stored 
- C096 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=33bb31f15a9a | 因果: Null-control hypothesis: fixing the cardinality multiplier | 干预: Same MRAA term in bicyc_lebt._distill_routed with applied mult | 变化: L_MRAA-CTRL = 1.0 * L_MRAA; counterfactual scale
- C097 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ff3b4d0e093d | 因果: Expressing the backbone anchor in feature-scale-relative u | 干预: The LEBT new->old anchor term L_new2old in bicyc_lebt.Appr._di | 变化: L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 
- C098 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=fbae807f5fd4 | 因果: Evaluating the post-transport separability ratio in a comm | 干预: The scalar sep_loss that drives exposure_gain = 1/(1+sep_loss) | 变化: sep_loss = clip(1 - [sbn/(sbn+sw)]/[sb/(sb+sw)],
- C099 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6a7d402fc618 | 因果: Norm-preserving minimum-norm convex combination (two-objec | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook on features  | 变化: g_in -> g_in - g_c - g_k + g_new; if <g_c,g_k><0
- C100 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dba21753357e | 因果: Replacing the paired MSE anchor by the permutation-invaria | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = mean_{b,s}(D_g(z_new)-z_old)^2 -> (1
- C101 [stage30_running|10ep:STAGE_PASSED] sha=08d06ee8c598 | 因果: Scoring the L2-normalised pooled raw two-view query featur | 干预: bicyc.Appr.eval bayes-branch query scoring (canonical acc_tag  | 变化: s_c(x)=0.5[q_c(u_+)+q_c(u_-)] -> s_c(x)=q_c(norm
- C102 [stage10_running|-] sha=33db17df462f | 因果: Measuring the same paired residual in the Mahalanobis metr | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = (1/(B S)) sum_b r_b^T I r_b -> (1/(B

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C100] C100 hypothesis that replacing the paired MSE anchor by the permutation-invariant Bures-Wasserstein batch-Gaussian distance frees
- [C100] C099 hypothesis that norm-preserving minimum-norm merging of conflicting CE/KD feature gradients restores both acquisition and ret
- [C100] Do not re-submit C100's Bures-Wasserstein batch-moment anchor replacement or C099's Pareto CE/KD feature-gradient merge without a
- [C100] Do not repeat MRAA/MRAA-CC/fixed-unit control (C094/C095/C096), DABC clip reallocation (C093), CMG margin hinge (C092), FSOR ov_ol

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C100] Does pooling the raw two-view query feature before L2 normalisation (C101) alter enough borderline decisions to lift P3 t8/t13/t14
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C100 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C100 (MSKD, sha dba21753) and sibling C099 (ParetoFeature, sha 6a7d402f), both 10ep seed0 v3_strict ALGORITHM_GATE_FAILED on parent C074 (3e2b5361) / base 4ec168c2. C100 replaced the paired new->old anchor with the permutation-invariant squared Bures-Wasserstein distance between the D-mapped and teacher batch Gaussians: P0 d"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C099 ParetoFeature 10ep seed0 (sha 6a7d402fc618) vs B0-H6WEIGHT: P0 d_A_last +1.540, d_A_inc +0.196, d_F_last +1.950, coverage 6/10 (uncovered t1 -0.3, t5 -0.1, t8 -0.9, t9 -0.4); P3 d_A_last +1.910, d_A_inc +0.912, d_F_last +0.340, coverage 15/20 (uncovered t5 -0.8, t8 -1.8, t13 -0.4, t14 -0.4, t19 -0.6; t0 tie). [ref: C100 10ep]
- Source facts: bicyc.Appr.create_distributions pools f(x) and f(flip x) into one per-class buffer (bicyc.py:550-595); canonical eval (bicyc.py:682-742) normalises query/means and scores inv(norm_cov(shrink_cov(cov,3))); C074 TTFC (bicyc.py:700-735 via h6_c074_ttfc.two_view_dist) averages the quadratic form over two separately normalised views. [ref: C100 10ep]
- Source facts: bicyc_lebt._distill_routed:1139 L_new2old = F.mse_loss(z_old_hat, z_old) is the only KD term with backbone gradient (lambda_bi=2.95); z_old = old_model(images) is the frozen teacher response on the current batch; D_g is the LEBT-routed residual distiller; masks, transport, cycle and pair terms are unchanged. [ref: C100 10ep]
- C046 precision-trace equalisation (P0 cov 6/10, P3 cov 16/20), C054 tangent covariance (8/10, 15/20), C072 centroid (7/10, 15/20), C060 newborn view moments (7/10, 14/20), C076 VMMP two-component view mixture (10ep 8/10 & 16/20; 30ep P3 18/20, P0 7/10 d_F -0.35) show readout/view conventions have large leverage but mixed coverage results. [ref: C100 10ep]
- C097 SGNA 10ep factor_mean 0.976/0.980 (near-inert; cov 7/10, 15/20) and C085/C082 GBLS 10ep PASS (8/10, 16/20; 30ep P0 d_F -0.33 cov 7/10, P3 +2.29/+1.20/+0.44 cov 14/20) are the nearest gauge-related precedents. [ref: C100 10ep]
- This round's engineering: C101 (12 payload files) and C102 (11 payload files) each independently verified in its own fresh server CPU dir (SHA256 0 mismatches, remote AST rc=0, new tests 11/11 and 10/10 OK, 15-module regression 108 tests 107 pass + 1 pre-existing test_h6_ar_foundation failure, dirs removed); no GPU training, no GitHub push. [ref: C100 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- C092 CMG hinge active (violation fraction 0.937/0.978, hinge mean 0.341/0.489) but P3 coverage stayed 14/20. [ref: C092 10ep]
- < [ref: C094 10ep]
- C100 hypothesis that replacing the paired MSE anchor by the permutation-invariant Bures-Wasserstein batch-Gaussian distance frees acquisition while preserving retention is not supported at 10ep seed0: on P3 all three signed deltas were negative (-1.450/-0.661/-2.250) and coverage fell to 8/20, showing per-instance paired anchor protection is load-bearing on ... [ref: C100 10ep]
- C099 hypothesis that norm-preserving minimum-norm merging of conflicting CE/KD feature gradients restores both acquisition and retention is not supported at 10ep seed0: six deltas were positive but coverage was 6/10 (P0) and 15/20 (P3); moreover its own telemetry shows pareto_cos is positive (0.049 / 0.063) with zero degenerate merges, i.e. the assumed ... [ref: C100 10ep]
- The recurring proxy assumption that six positive aggregate signed deltas plus active mechanism telemetry imply terminal coverage >= 80% remains unsupported (C099: 6/10 and 15/20 with pareto_active 1.0). [ref: C100 10ep]
- C100 MSKD was active on all LEBT tasks (170 P0 / 80 P3 batches, w2 ratio 0.712 / 0.773, pairing excess 0.850 / 9.976) yet P3 collapsed and P0 coverage was 6/10; the pairing excess share (~23-29%) is substantial but removing it is harmful on P3. [ref: C100 10ep]
- C099 Pareto merge was active (pareto_active 1.0, norm_ratio 1.0000, alpha_ce 0.701 / 0.965) but its measured conflict rate is near zero in cosine terms (positive mean cosine) and it left the recurring P3 thin cells t5/t8/t13/t14/t19 and P0 t5/t6/t8/t9 uncovered. [ref: C100 10ep]
- The inherited C074 stack (QMC-GC quadrature state, class-centre LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both failed candidates without preventing coverage shortfalls. [ref: C100 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- The 10ep coverage gate is a per-task Pareto criterion while aggregate deltas are redistributive: C100 won P0 aggregates but lost 4/10 cells, C099 won six aggregates but lost 2/10 P0 cells and 5/20 P3 cells; watch per-task terminal delta vectors, not just aggregates. [ref: C100 10ep]
- The two protocols live at very different anchor scales (feature power 16 vs 121, parent MSE 2.1 vs 38.4), so any unnormalised Euclidean quantity in the training loop has a much stronger effect on P3; mechanisms whose form is scale/shape calibrated are preferable for cross-protocol generality. [ref: C100 10ep]
- Two failure shapes coexist and need different levers: acquisition-shaped newest-task deficits (P0 t9, P3 t14/t19, terminal == diagonal at t19) and relative-retention-shaped deficits of LEBT-era tasks (P3 t8/t13, positive diagonal but negative terminal); readout-convention (C101) and anchor-metric (C102) mechanisms target these two shapes independently. [ref: C100 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- 30ep 的 P0 覆盖 5/10 是否足以作为长程成功的早期诊断。 [ref: C008 200ep]
- Does measuring the paired anchor in the teacher-batch precision metric (C102) release acquisition cells without hurting retention (c102_wca_frob_dev, c102_wca_cond, c102_wca_ratio)? [ref: C100 10ep]
- Why did C100's batch-moment anchor help P0 aggregates while collapsing P3: is the P3 per-instance anchor mostly defending class-conditional geometry, or is the P3 feature distribution too anisotropic for a low-rank batch-moment statistic? [ref: C100 10ep]
- Are the recurring P3 thin cells t8/t13 (retention) and t14/t19 (acquisition) causally independent, and which mechanism lifts one without the other? [ref: C100 10ep]
- Do any 10ep-positive mechanisms survive 30ep seed0 and 200ep seeds [0,1], given C074's 10ep->long-horizon degradation and C074/C076 readout-family results (C076 30ep P3 18/20 but P0 7/10 d_F -0.35)? [ref: C100 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要用 10ep 全正推断 30ep 或 200ep 收益；不要用单 seed 声称跨种子稳健性。 [ref: C009 30ep]
- Do not re-submit C100's Bures-Wasserstein batch-moment anchor replacement or C099's Pareto CE/KD feature-gradient merge without a materially new mechanism; C100 showed per-instance pairing is load-bearing on P3 and C099's own telemetry showed no directional conflict (positive cosine). [ref: C100 10ep]
- Do not repeat MRAA/MRAA-CC/fixed-unit control (C094/C095/C096), DABC clip reallocation (C093), CMG margin hinge (C092), FSOR ov_old reference (C091), APG operator edits (C087/C088/C089), SPTR boundary-refit SNR penalty (C090), FDT/DSR boundary edits (C083/C084), CVT clean-view refit (C073), boundary transport-write edits (C069/C070), or D-router/mask edits ... [ref: C100 10ep]
- Do not repeat readout metric-matrix edits (C046 trace equalisation, C054 tangent projection, C043 pooled correlation, C071 log-volume, C072 centroid) or scalar anchor gauges (C097 SGNA) as coverage fixes. [ref: C100 10ep]
- Do not treat six positive aggregate signed deltas, active counters or nonzero auxiliary losses as coverage or gate success. [ref: C100 10ep]

## Evidence index (knowledge_archive refs)
- C089 -> knowledge_archive/C089.md
- C090 -> knowledge_archive/C090.md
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