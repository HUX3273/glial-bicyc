# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=142; latest=C142; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C135 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=edc747cb52b0 | 因果: Repeated nonlinear QMC push-forward of the stored old-clas | 干预: Second-moment write cov(A_g(X)) of the transported old-class G | 变化: Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y) (affine
- C136 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=9b87ed1cefcb | 因果: The APG old-class projection suppresses the CE+loss_ac fea | 干预: Old-class projector Q_eff Q_eff^T inside bicyc_lebt_apg.Appr._ | 变化: P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff
- C137 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=f738b7b8a973 | 因果: the hop-growing newborn acquisition deficit is driven by t | 干预: newborn rows of self.covs at class birth (bicyc_lebt.Appr.crea | 变化: Sigma_c <- D0 ((1 - t_eff) C + t_eff I) D0 with 
- C138 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=8e04aeb6ca03 | 因果: the readout consumes class-conditional means/covariances,  | 干预: the anchor loss L_new2old in bicyc_lebt._distill_routed (backb | 变化: L_eff = L_cc + (1-g) L_within(z_new) + g L_withi
- C139 [stage10_failed|10ep:GUARD_FAILED] sha=b430145c172c | 因果: the train-held-out angular gap of the newborn prototype me | 干预: newborn rows of self.means written by bicyc_lebt.Appr.create_d | 变化: m*_c = normalize((1-w_c) m_tr + w_c m_val), w_c 
- C140 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=6fee63b88c02 | 因果: the held-out pair-MSE generalisation gap of the deployed b | 干预: stopping epoch and checkpoint selection of the boundary adapte | 变化: stop and restore argmin V_e iff e+1 < E and e+1 
- C141 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C142 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C136] C136 ARPR sufficiency claim is falsified at 200ep: partially releasing the APG old-class projection (s down to ~0.43, coefficient
- [C136] C135 LCT sufficiency claim is falsified at 200ep: replacing the transported covariance by the linearized (affine-regression) secon
- [C136] Do not re-submit C131's mastery-gated P_D opening, C129's straight-through bypass gate, C136's APG old-class projection release or
- [C136] Do not re-submit C126's unreferenced absolute newborn covariance tempering (gamma = 1/(1+ln cond), failed 10ep), C046's precision-

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C136] Does matching the newborn cohort's deployed correlation condition number to the aged cohort's median at birth (C137 CNCT) lift the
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C140 200ep (ALGORITHM_GATE_FAILED)): "C140 (C131+VGR) 200ep ALGORITHM_GATE_FAILED on coverage only: all six 2-seed mean deltas positive (P0 +1.206/+1.195/+1.020; P3 +0.582/+0.110/+3.510) but terminal coverage P0 [7,7]/10 and P3 [10,12]/20 against the 8/10 and 16/20 thresholds; verdict RESEARCH_ASSET_RETENTION (P0 mean_I 0.13 / mean_R 1.065; P3 mean_I -6.12 / mean_R 6.23). VGR was active at 200ep"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C076 200ep P3 seed0 task 19 state replay: deployed readout accuracy on 250 newborn validation features 0.488; 121/128 errors predicted as old classes; plain cosine 0.516; log-det term lam 0.1..2.0 leaves the argmin unchanged; trace(P_c) 66.4-67.2 for every class. [ref: C140 200ep]
- s_c = m_c^T P_c m_c: aged 0.860 vs newborn 1.000 (P3 s0), 0.836 vs 0.996 (P3 s1), 0.613 vs 0.677 (P0 s0), 0.674 vs 0.718 (P0 s1); wrong predictions s_pred - s_true = -0.138 mean / -0.147 median (P3 s0); margin quantiles [-0.274, -0.151, -0.006, +0.180, +0.299]. [ref: C140 200ep]
- Radial/tangential variance ratio of stored covariances: aged 2.14 vs newborn 1.31 (P3 s0), 2.35 vs 1.42 (P3 s1), 6.61 vs 5.16 (P0 s0), 4.96 vs 4.32 (P0 s1); after TRI both 1.000 and s_c 1.001/1.000 (P3 s0), 1.004/1.006 (P0 s0). [ref: C140 200ep]
- Offline PRN replay: newborn validation accuracy 0.488 -> 0.740 (P3 s0), 0.500 -> 0.696 (P3 s1), 0.562 -> 0.672 (P0 s0), 0.646 -> 0.706 (P0 s1). Offline TRI replay: 0.488 -> 0.572, 0.500 -> 0.556, 0.562 -> 0.576, 0.646 -> 0.668. [ref: C140 200ep]
- Train/val newborn prototype gap: cos(train_proto, val_mean) 0.966-0.985 vs val split-half noise floor 0.883-0.952; val-mean prototype improves query-prototype cosine by only +0.01..+0.02 (C132/C139 premise at/below noise floor). [ref: C140 200ep]
- C076 200ep P3 s0 backbone telemetry: feature norm 12.56 (t1) -> 32.64 (t19); KD/CE feature-gradient ratio 0.95 (t1) -> 3.26 (t19); KD loss 1.34 -> 4.56; CE loss 0.33-0.47; APG operator suppresses the CE feature gradient by 11-19% (after/before 0.81-0.89); K_trace 2.1e5 -> 4.5e6. [ref: C140 200ep]
- Source facts: deployed readout is bicyc.Appr.eval with --normalize and C074 TTFC; covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3)))) rebuilt at the end of train_loop; post_train_process runs after train_loop and before the stage test loop; diag_counts aggregates numeric fields of h6_* records in diag/apg_s{seed}.jsonl as the max per key. [ref: C140 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C135 LCT: active (linearized covariance write) but P3 means/coverage worse than the C122 parent. [ref: C136 200ep]
- C138 BCA (releasing the anchor's within-class component from the backbone after mastery) is falsified: newborn diagonal +6..+14 pp but retention collapsed (P0 -8.40/-1.64/-14.18, P3 -13.95/-5.86/-20.00, coverage [2,2] and [5,4]). [ref: C140 200ep]
- The memorisation-bias premise of C132/C139 (newborn prototype direction biased by train-split memorisation) is weak at 200ep: the train/val prototype gap (cos 0.966-0.985) is at or below the val split-half noise floor (0.883-0.952) and the val-mean prototype gains only +0.01..+0.02 query cosine. [ref: C140 200ep]
- C071-style log-det normalisation and C046-style trace equalisation of the readout have no measurable premise at 200ep: trace(P_c) 66.4-67.2 and log|C_c| spread -0.9..-3.8 vs margins +-0.3 with no argmin change in offline replay. [ref: C140 200ep]
- C139 BATR is NOT falsified as a scientific hypothesis: its 10ep GUARD_FAILED is a telemetry failure (no ebpc_* key reached diag_counts), so no performance verdict exists; only its premise is weakened as above. [ref: C140 200ep]
- C140 VGR: active on all four 200ep cells (stopped early, restored best held-out epoch) but did not lift coverage and degraded P3 means via the changed AVP acceptance. [ref: C140 200ep]
- C137 CNCT: active (newborn condition number matched at birth) but newborn diagonal and coverage unchanged at 200ep. [ref: C140 200ep]
- C136 ARPR: active (APG old-class projection partially released, s ~ 0.43) but late newborn diagonal unchanged (-13.2 vs C122 -14.2 at t19). [ref: C140 200ep]
- C131 MGO: active (P_D opened after mastery on ~91% of batches), improved means over C122, but late-hop newborn diagonal stayed -16..-23 pp and coverage stayed [8,7]/[13,11]. [ref: C140 200ep]
- C135 LCT: active (linearised covariance write) but P3 means worse than C122 at 200ep. [ref: C140 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- At 200ep the CE saturates by epoch ~20 and the remaining ~170 epochs run in the anchor-dominated post-saturation regime, which is the regime the mastery-gated mechanisms target. [ref: C136 200ep]
- The deployed normalised readout has a query-independent class constant s_c = m_c^T P_c m_c whose aged-vs-newborn gap equals the decision margin; any readout analysis must remove it before attributing captures to feature geometry. [ref: C140 200ep]
- The C132/C139 train-split memorisation premise is at or below the val sampling-noise floor at 200ep; prototype-direction corrections need a noise-gated dose or a different estimator. [ref: C140 200ep]
- Mechanisms that truncate the boundary refit (C140 VGR) change the downstream AVP acceptance (weight inflation); evaluate any refit-side mechanism together with the full C122/C131 stack. [ref: C140 200ep]
- diag_counts takes the maximum of each numeric key over all h6_* records, so cohort means emitted per task can be masked by an early task; prefer per-cell max/min keys for guards and per-task values for analysis. [ref: C140 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- What are the realised mastery-integrated epochs D at 10/30/200ep (i.e. how early does the task-local CE actually saturate)? [ref: C128 200ep]
- Does the tangent-radial covariance projection (C142) preserve the tangential discrimination and lift the late newborn diagonal at 200ep? [ref: C140 200ep]
- Why does the aged covariance accumulate radial variance (2.14 vs 1.31 on P3; 6.61 vs 5.16 on P0): the transport map's off-support Jacobian, the shrink(3) normalisation, or the raw-feature common mode? [ref: C140 200ep]
- What is the old-class accuracy effect of PRN/TRI? The offline dump only contains newborn validation features; old-class features are not archived. [ref: C140 200ep]
- After removing the readout prior, is the remaining late-hop deficit the anchor dominance (KD/CE ratio 3.26 at t19) or the feature crowding (cosine to own prototype 0.483 vs best old 0.471)? [ref: C140 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not re-submit C137 CNCT (newborn correlation condition-number tempering at birth) or C138 BCA (within-class anchor release after mastery) unchanged: neutral and retention-collapsing respectively. [ref: C140 200ep]
- Do not re-submit C136 ARPR (APG old-class projection release), C135 LCT (linearised covariance write) or C131 MGO as coverage fixes: all active, coverage stayed [8,7]/[13,11] or worse. [ref: C140 200ep]
- Do not re-submit C128/C097 feature-scale anchor dose or C132 full val-split newborn prototype replacement (10ep P0 A_inc -1.05); C139-style val-split shrinkage has a premise below the val noise floor at 200ep. [ref: C140 200ep]
- Do not add readout corrections without a measured premise: C071 log-det constant, C046 trace equalisation, C124 centrality subtraction, C072 feature centring all had null or negative effect. [ref: C140 200ep]
- Do not declare a dead-zone dose or emit effect counters that can be zero at 10ep (C139 guard failure); declare only counters emitted as numeric fields in h6_* apg JSONL records. [ref: C140 200ep]

## Evidence index (knowledge_archive refs)
- C129 -> knowledge_archive/C129.md
- C130 -> knowledge_archive/C130.md
- C131 -> knowledge_archive/C131.md
- C132 -> knowledge_archive/C132.md
- C133 -> knowledge_archive/C133.md
- C134 -> knowledge_archive/C134.md
- C135 -> knowledge_archive/C135.md
- C136 -> knowledge_archive/C136.md
- C137 -> knowledge_archive/C137.md
- C138 -> knowledge_archive/C138.md
- C139 -> knowledge_archive/C139.md
- C140 -> knowledge_archive/C140.md