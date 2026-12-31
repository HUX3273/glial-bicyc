# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=134; latest=C134; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C127 [stage10_failed|10ep:GUARD_FAILED] sha=d28ebcdc2423 | 因果: The deployed LEBT raw readout's single-view query vs two-v | 干预: bicyc_lebt.Appr._evaluate_raw_gate (deployed readout on LEBT-a | 变化: d_c(u) = (u-m_c)^T P_c (u-m_c) -> 0.5 [d_c(u_+) 
- C128 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=443217c7f49f | 因果: The KD/CE force ratio drift with feature-scale growth is t | 干预: bicyc_lebt.Appr._distill_routed and _distill_bidirectional_raw | 变化: kd_mse * clip(sqrt(E_ref/E_ema), 0.1, 1.0) with 
- C129 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=f994be89b379 | 因果: After the task-local CE saturates, the LEBT-routed anchor' | 干预: Input Jacobian of the routed new->old distiller D_g = x + (D(x | 变化: D_g^m(x) = D_g(x) + (m-1)(x - detach(x))(I - P_D
- C130 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=92599602ee7f | 因果: The boundary transport write re-estimates old-class covari | 干预: Stored old-class covariances self.covs and self.covs_raw writt | 变化: Sigma_c <- g Sigma_c^trans, Sigma_c^raw <- g Sig
- C131 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=7f4e8d9ebcef | 因果: With the bypass released the anchor residual is absorbed t | 干预: Gate P_D (and forward map) of the routed new->old distiller D_ | 变化: P_D^(m) = (1-m) P_D + m I, D_g^(m)(x) = x + (D(x
- C132 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b193c62deb5d | 因果: At 200ep the newborn class Gaussian stored by create_distr | 干预: Newborn rows of self.means / self.covs / self.covs_raw written | 变化: mu_c^val = mean of two-view pooled f(x) over the
- C133 [stage10_running|-] sha=b9e037fc78bf | 因果: Repeated nonlinear QMC push-forward of the stored old-clas | 干预: Second-moment write cov(A_g(X)) of the transported old-class G | 变化: Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y) (affine
- C134 [stage10_failed|10ep:GUARD_FAILED] sha=43683b4154e3 | 因果: The APG old-class projection suppresses the CE+loss_ac fea | 干预: Old-class projector Q_eff Q_eff^T inside bicyc_lebt_apg.Appr._ | 变化: P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C131] C131 MGO's sufficiency claim is falsified at 200ep: opening the distiller gate P_D to identity after CE mastery was active (mgo_m_
- [C131] C132 VSP's premise that a held-out 50-image validation-split newborn Gaussian is a safe replacement at short budgets is falsified
- [C131] Do not re-submit C131's mastery-gated P_D opening (P_D^(m) = (1-m)P_D + mI, m(D) ramp) unchanged as a 200ep coverage fix: the gate
- [C131] Do not re-submit C132's val-split newborn prototype replacement unchanged as a 10ep-safe estimator: P0.d_A_inc -1.0549 at 10ep wit

### 未解决问题与新假设线索（下一轮输入，非方向指令）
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C131 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C131 (MGO, sha 7f4e8d9ebcef, parent C120 with C122 AVP ported; 200ep ALGORITHM_GATE_FAILED) and sibling C132 (VSP, sha b193c62deb5d, 10ep ALGORITHM_GATE_FAILED). Both are genuine gate failures, not crashes. C131: all six 2-seed mean deltas are positive (P0 d_A_inc +1.377, d_A_last +1.890, d_F_last +1.810; P3 +0.796, +0.9"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C131 200ep per-task final deltas: P3 s0 t10..t19 = -2.0/+0.6/+2.8/-4.4/+0.8/-1.8/-7.4/-15.2/-6.0/-20.6; P3 s1 = -3.8/-5.0/-0.4/-8.0/-0.8/+5.2/-8.4/-14.6/-14.2/-14.2; P0 s1 t7..t9 = -3.0/-0.9/-2.6. [ref: C131 200ep]
- C132 (VSP, sha b193c62deb5d) 10ep ALGORITHM_GATE_FAILED: P0.d_A_inc -1.0549 (A_last +0.480, F_last +1.310, coverage 8/10); P3 +1.233/+2.320/+0.460, coverage 16/20. [ref: C131 200ep]
- Lineage 200ep references: C074 +0.897/-0.160/+0.825 cov [6,6]/[9,10]; C122 +1.020/+0.235/+1.175 cov [6,6]/[8,11]; C128 +1.081/+0.285/+0.830 cov [6,5]/[10,11]; C129 +1.240/+1.160/+0.420 cov [8,7]/[10,10]; C130 +0.902/-0.225/+0.640 cov [5,5]/[11,13]; C120 (VPL only) -1.920/-11.465/-16.315 and -9.216/-11.300/-15.645. [ref: C131 200ep]
- C074 200ep P3 s0 raw telemetry (autoresearch-evidence 5ad619ecc): lebt_old_sig_trace 123.1 (t5) -> 686.3 (t19), between_trace 85.9 -> 131.5, SNR 0.698 -> 0.192; stored covariance condition-number median 395 -> 80; newborn->old capture 13.4% (stage 1) -> 36.6% (10) -> 50.2% (17), stage 19 per-class margins -62.9/-15.1/+80.9/+3.3/+21.4; KD/CE feature-gradient ... [ref: C131 200ep]
- Source fact: P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T is applied only to the CE + loss_ac feature gradient (features_cls); the only backbone-reaching KD term L_new2old is unrouted (features_kd identity view). Only L_new2old sends KD gradient into the backbone on LEBT-active tasks. [ref: C131 200ep]
- Source fact: the readout P_c = inv(norm_cov(shrink_cov(cov_c,3))) is exactly invariant to a scalar multiple of cov_c, so only the correlation shape of each class covariance enters the score; scalar covariance gauges (C130 SCTW) cannot change the readout. [ref: C131 200ep]
- Source fact: bicyc_lebt.Appr._adapt_routed and _adapt_unrouted_quadrature re-estimate each old-class covariance from the mapped QMC cloud (torch.cov(samples_new.t())); QMC-GC regenerates a moment-matched cloud (mean 0, cov I to 1e-3) from the stored Gaussian at every boundary. [ref: C131 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- < [ref: C094 10ep]
- C130 SCTW was active at the boundary write but harmful on P3 mean metrics and coverage. [ref: C129 200ep]
- C131 MGO's sufficiency claim is falsified at 200ep: opening the distiller gate P_D to identity after CE mastery was active (mgo_m_mean_delta 0.84, mgo_open_frac_delta 0.91, mgo_mastery_epochs 171, bypass_dim ~32) and improved the mean deltas and coverage relative to C122, yet terminal coverage stayed P0 [8,7]/10 and P3 [13,11]/20 with late-hop newborn ... [ref: C131 200ep]
- C132 VSP's premise that a held-out 50-image validation-split newborn Gaussian is a safe replacement at short budgets is falsified at 10ep: P0.d_A_inc -1.0549 (coverage 8/10) while P3 improved (+1.233/+2.320/+0.460, 16/20). The estimator's sampling variance dominates at 10ep; its 200ep displacement claim remains untested. [ref: C131 200ep]
- C131's expectation that the free-MLP anchor (m = 1) would recover the late-hop newborn diagonal toward B0 is falsified: at m = 1 for ~91% of batches the P3 late-hop diagonal is no better than the gated C122 parent (C131 P3 s0 t17..t19 -22.0/-23.2/-20.6 vs C122 -14.2/-19.6/-14.2). [ref: C131 200ep]
- C131 MGO was fully active at 200ep (gate open 91% of batches, m_last 1.0) and moved the aggregate means (A_last +1.89 P0 / +0.98 P3; F_last +1.81 / +6.05) but left the hop-growing late-task newborn diagonal deficit and the coverage gate unchanged. [ref: C131 200ep]
- C132 VSP was applied at 10ep and moved metrics (P3 means positive, P0 A_inc negative) but failed the screen on P0 A_inc. [ref: C131 200ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class projection from t=6, APG support prior) stayed active in every 200ep cell without preventing the state-side SNR collapse (0.70 -> 0.19) and the acquisition-channel double protection (KD/CE 0.38 -> 1.14). [ref: C131 200ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Coverage failures with all six deltas positive (C125) show the 10ep P3 cell is decided by one or two tasks; mechanisms should shift the whole per-task profile rather than a narrow cell. [ref: C126 10ep]
- A scalar multiple of a class covariance is invisible to the readout (norm_cov + shrink_cov are scale-equivariant): only the correlation shape matters, which explains why C130's covariance trace gauge was a readout no-op and why shape-level state changes are the right target. [ref: C131 200ep]
- The 200ep state drift is measurable and gives direct observables: old-class SNR 0.698 -> 0.192, stored covariance condition-number median 395 -> 80, newborn->old capture 13.4% -> 50.2%, KD/CE ratio 0.38 -> 1.14, routed CE shrink 0.84, clip_scale 0.524 -> 0.090. [ref: C131 200ep]
- Short-budget screening punishes variance-adding estimators: C132's 50-image val-split newborn Gaussian failed 10ep on P0 A_inc (-1.055) even though P3 improved; long-horizon-only corrections should be gated by a state observable that is exactly inactive at 10ep (e.g. mastery-integrated CE epochs D <= 10). [ref: C131 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Is the late-hop newborn collapse driven mainly by the stored old-class covariance shape (hop-cumulative curvature blur of the nonlinear push-forward) or by the acquisition-channel CE suppression (redundant old-class projection on top of a dominant anchor)? C133 and C134 test the two channels independently. [ref: C131 200ep]
- How large is the per-boundary curvature residual tr(Cov(Y)-Sigma_lin)/tr(Cov(Y)) of the real 200ep adapter, and how much of the covariance flattening is curvature vs Jacobian magnitude? [ref: C131 200ep]
- What is the realised KD/CE force ratio on the C122/C131 lineage at 200ep (C074 numbers 0.38 -> 1.14 are the H6-AR foundation without AVP/MGO)? [ref: C131 200ep]
- Is the P3 30ep coverage shortfall (12/20 with all means positive) a mild version of the same hop-growing acquisition deficit, or a separate mechanism? [ref: C131 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not re-submit C128 SRDH's feature-scale anchor dose (coverage 6/5 and 10/11) or C045/C083/C050 all-time bypass/gate edits (failed 10ep) unchanged. [ref: C129 200ep]
- Do not re-submit C131's mastery-gated P_D opening (P_D^(m) = (1-m)P_D + mI, m(D) ramp) unchanged as a 200ep coverage fix: the gate was opened (mgo_m_mean_delta 0.84, mgo_open_frac_delta 0.91) and coverage stayed P0 [8,7]/10, P3 [13,11]/20; its mean-delta gains may only be combined with a mechanism that changes a different binding channel. [ref: C131 200ep]
- Do not re-submit C132's val-split newborn prototype replacement unchanged as a 10ep-safe estimator: P0.d_A_inc -1.0549 at 10ep with a 50-image val split. [ref: C131 200ep]
- Do not re-submit C129's straight-through bypass gate, C130's scalar covariance trace gauge (readout-invariant), C128's feature-scale anchor dose, C126's newborn covariance shape tempering, C125/C123 mean-side gauges or the readout score corrections (C124/C126/C071/C036/C046 family) unchanged. [ref: C131 200ep]

## Evidence index (knowledge_archive refs)
- C121 -> knowledge_archive/C121.md
- C122 -> knowledge_archive/C122.md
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