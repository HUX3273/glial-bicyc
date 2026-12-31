# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=136; latest=C136; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C129 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=f994be89b379 | 因果: After the task-local CE saturates, the LEBT-routed anchor' | 干预: Input Jacobian of the routed new->old distiller D_g = x + (D(x | 变化: D_g^m(x) = D_g(x) + (m-1)(x - detach(x))(I - P_D
- C130 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=92599602ee7f | 因果: The boundary transport write re-estimates old-class covari | 干预: Stored old-class covariances self.covs and self.covs_raw writt | 变化: Sigma_c <- g Sigma_c^trans, Sigma_c^raw <- g Sig
- C131 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=7f4e8d9ebcef | 因果: With the bypass released the anchor residual is absorbed t | 干预: Gate P_D (and forward map) of the routed new->old distiller D_ | 变化: P_D^(m) = (1-m) P_D + m I, D_g^(m)(x) = x + (D(x
- C132 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b193c62deb5d | 因果: At 200ep the newborn class Gaussian stored by create_distr | 干预: Newborn rows of self.means / self.covs / self.covs_raw written | 变化: mu_c^val = mean of two-view pooled f(x) over the
- C133 [stage10_failed|10ep:GUARD_FAILED] sha=b9e037fc78bf | 因果: Repeated nonlinear QMC push-forward of the stored old-clas | 干预: Second-moment write cov(A_g(X)) of the transported old-class G | 变化: Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y) (affine
- C134 [stage10_failed|10ep:GUARD_FAILED] sha=43683b4154e3 | 因果: The APG old-class projection suppresses the CE+loss_ac fea | 干预: Old-class projector Q_eff Q_eff^T inside bicyc_lebt_apg.Appr._ | 变化: P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff
- C135 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -
- C136 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C131] C131 MGO's sufficiency claim is falsified at 200ep: opening the distiller gate P_D to identity after CE mastery was active (mgo_m_
- [C131] C132 VSP's premise that a held-out 50-image validation-split newborn Gaussian is a safe replacement at short budgets is falsified
- [C131] Do not re-submit C131's mastery-gated P_D opening (P_D^(m) = (1-m)P_D + mI, m(D) ramp) unchanged as a 200ep coverage fix: the gate
- [C131] Do not re-submit C132's val-split newborn prototype replacement unchanged as a 10ep-safe estimator: P0.d_A_inc -1.0549 at 10ep wit

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C131] Is the late-hop newborn collapse driven mainly by the stored old-class covariance shape (hop-cumulative curvature blur of the nonl
- [C131] How large is the per-boundary curvature residual tr(Cov(Y)-Sigma_lin)/tr(Cov(Y)) of the real 200ep adapter, and how much of the co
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C133 10ep (GUARD_FAILED)): "Evolve round for the failed reference C133 (LCT, sha b9e037fc78bf, parent C120 with C122 AVP ported) and sibling C134 (ARPR, sha 43683b4154e3). Both were rejected at the 10ep compliance guard with gate_verdict=GUARD_FAILED and gate_reasons=['mechanism_evidence']; neither is a scientific falsification and neither is a runtime crash. C133: 'P0 s0 activation co"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C132 (VSP, sha b193c62deb5d) 10ep ALGORITHM_GATE_FAILED: P0.d_A_inc -1.0549 (A_last +0.480, F_last +1.310, coverage 8/10); P3 +1.233/+2.320/+0.460, coverage 16/20. [ref: C131 200ep]
- C129 10ep diag for comparison: mgbr_batches 170 (P0) / 80 (P3), mgbr_mastery_epochs 3.07 / 2.59 (its update runs once per batch inside _distill_routed on LEBT-active tasks), mgbr_release_frac_delta 0.0 (dead zone D <= 8). [ref: C133 10ep]
- Source fact (guard): remote_runner.diag_counts aggregates numeric fields of h6_* telemetry records by MAXIMUM per cell; h6_rules.evaluate_mechanism_evidence requires every declared activation counter > 0 and every declared effect counter >= its threshold on every per-seed cell, so a mechanism that is exactly zero at 10ep is rejected as an empty op and its ... [ref: C133 10ep]
- Source fact: P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T is applied only to the CE + loss_ac feature gradient (features_cls); the only backbone-reaching KD term L_new2old is unrouted (features_kd identity view); APG routing opens only from t >= 6 (GLIA_APG_START_TASK=6). [ref: C133 10ep]
- Source fact: the readout P_c = inv(norm_cov(shrink_cov(cov_c, 3))) is exactly invariant to a scalar multiple of cov_c, so only the correlation shape of a class covariance enters the score. [ref: C133 10ep]
- Source fact: QMC-GC regenerates a moment-matched cloud (N=10000, S=64) from the stored Gaussian at every boundary and both _adapt_routed and _adapt_unrouted_quadrature re-estimate cov(Y) from the mapped cloud; the newborn Gaussian is built from the current model's two-view train features (memorised, sharp). [ref: C133 10ep]
- Lineage 200ep references: C074 +0.897/-0.160/+0.825 cov [6,6]/[9,10]; C122 +1.020/+0.235/+1.175 cov [6,6]/[8,11]; C128 +1.081/+0.285/+0.830 cov [6,5]/[10,11]; C129 +1.240/+1.160/+0.420 cov [8,7]/[10,10]; C130 +0.902/-0.225/+0.640 cov [5,5]/[11,13]; C131 +1.377/+1.890/+1.810 (P0) and +0.796/+0.980/+6.045 (P3) cov [8,7]/[13,11]; C120 (VPL only) ... [ref: C133 10ep]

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
- < [ref: C094 10ep]
- C132 VSP was applied at 10ep and moved metrics (P3 means positive, P0 A_inc negative) but failed the screen on P0 A_inc. [ref: C131 200ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class projection from t=6, APG support prior) stayed active in every 200ep cell without preventing the state-side SNR collapse (0.70 -> 0.19) and the acquisition-channel double protection (KD/CE 0.38 -> 1.14). [ref: C131 200ep]
- Procedural premise (NOT a scientific mechanism falsification): the assumption that a candidate may be made exactly inactive at 10ep by a mastery dead zone (g = 0 for D <= 10) and still pass screening is falsified by the 10ep compliance guard - both C133 and C134 were GUARD_FAILED as empty ops even though their implementations were valid and their measured ... [ref: C133 10ep]
- C134's effect-counter calibration (arpr_r_ema_delta >= 1.0) is falsified by its own measurement: the 10ep P0 force ratio is 0.977 < 1, so the threshold could never be met even if the release had been active. [ref: C133 10ep]
- C133 LCT and C134 ARPR were NOT active at 10ep: the mastery dead zone g = 0 for D <= 10 forced g == 0 / s == 1 on every boundary/batch, so lct_boundaries_delta, lct_classes_delta, lct_blend_last_delta, arpr_s_mean_delta (1.0), arpr_release_frac_delta (0.0) and arpr_proj_trace_delta_mean_delta were all zero. Their 10ep metrics are the C122 AVP parent's. [ref: C133 10ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class projection from t=6, APG support prior) stayed active (avp_active 1, avp_applied 1, apg 377/757, lebt 10/20, pgq 19/39) and is what produced the 10ep screen metrics; at 200ep on the C131 lineage it did not prevent the hop-growing late-hop ... [ref: C133 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Coverage failures with all six deltas positive (C125) show the 10ep P3 cell is decided by one or two tasks; mechanisms should shift the whole per-task profile rather than a narrow cell. [ref: C126 10ep]
- The measured KD/CE feature-gradient force ratio at 10ep P0 is 0.977: the anchor already dominates the acquisition gradient at the screen stage, so the ARPR premise (redundant old-class projection when the anchor dominates) is already met at 10ep - it does not require a long budget to become active. [ref: C133 10ep]
- A GUARD_FAILED candidate with passing-looking metrics must be read as 'hypothesis untested', not as 'candidate passed' or 'candidate failed'; C133/C134's deltas were exactly the C122 AVP parent's (P0 +0.887/+2.640/+1.470 cov 10/10; P3 +1.364/+2.470/+0.690 cov 16/20). [ref: C133 10ep]
- The mastery-integrated CE time D must be normalised by the actual number of batches per epoch (B = len(trn_loader)); with a mis-estimated B, C133's D reached 15.7 (P0) / 19.3 (P3) on a 10-epoch task, which would have made a D-ramp calibrated for D <= 10 behave unpredictably across protocols. [ref: C133 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Is the late-hop newborn collapse driven mainly by the stored old-class covariance shape (hop-cumulative curvature blur of the nonlinear push-forward) or by the acquisition-channel CE suppression (redundant old-class projection on top of a dominant anchor)? C135 and C136 test the two channels independently and, unlike C133/C134, are active at the 10ep screen. [ref: C133 10ep]
- How large is the per-boundary curvature residual fraction tr(Cov(Y)-Sigma_lin)/tr(Cov(Y)) of the real adapter at 10ep/30ep/200ep? [ref: C133 10ep]
- Does halving the old-class projection at late hops reduce the hop-cumulative newborn diagonal deficit (C131 P3 t14..t19 -16..-23pp) or does it only cost retention? [ref: C133 10ep]
- What is the realised KD/CE force ratio on the C122/C131 lineage at 200ep (C074 0.38 -> 1.14 is the H6-AR foundation without AVP/MGO)? [ref: C133 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C038's residual mean/covariance augmentation [ref: C039 10ep]
- Do not re-submit C133's mastery dead zone (g = 0 for D <= 10) or C134's dead-zone release: the 10ep compliance guard rejects a candidate whose mechanism is an empty op at 10ep, and its deltas then belong to the parent. [ref: C133 10ep]
- Do not declare activation counters that are not real diag_counts keys (C133 'lct') or effect thresholds outside the measured range (C134 arpr_r_ema_delta >= 1.0 while measured 0.977). [ref: C133 10ep]
- Do not re-submit C131's mastery-gated P_D opening (P_D^(m) = (1-m)P_D + mI, m(D) ramp) unchanged as a 200ep coverage fix: it was opened (mgo_open_frac 0.91) and coverage stayed P0 [8,7]/10, P3 [13,11]/20. [ref: C133 10ep]
- Do not re-submit C132's val-split newborn prototype replacement (10ep P0 A_inc -1.0549), C129's straight-through bypass gate, C130's scalar covariance trace gauge (readout-invariant), C128's feature-scale anchor dose, C126's newborn covariance shape tempering, C125/C123 mean-side gauges or the readout score corrections (C124/C071/C036/C046 family) unchanged. [ref: C133 10ep]

## Evidence index (knowledge_archive refs)
- C123 -> knowledge_archive/C123.md
- C124 -> knowledge_archive/C124.md
- C125 -> knowledge_archive/C125.md
- C126 -> knowledge_archive/C126.md
- C127 -> knowledge_archive/C127.md
- C128 -> knowledge_archive/C128.md
- C129 -> knowledge_archive/C129.md
- C130 -> knowledge_archive/C130.md
- C131 -> knowledge_archive/C131.md
- C132 -> knowledge_archive/C132.md
- C133 -> knowledge_archive/C133.md
- C134 -> knowledge_archive/C134.md