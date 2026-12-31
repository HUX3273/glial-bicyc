# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=138; latest=C138; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C131 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=7f4e8d9ebcef | 因果: With the bypass released the anchor residual is absorbed t | 干预: Gate P_D (and forward map) of the routed new->old distiller D_ | 变化: P_D^(m) = (1-m) P_D + m I, D_g^(m)(x) = x + (D(x
- C132 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b193c62deb5d | 因果: At 200ep the newborn class Gaussian stored by create_distr | 干预: Newborn rows of self.means / self.covs / self.covs_raw written | 变化: mu_c^val = mean of two-view pooled f(x) over the
- C133 [stage10_failed|10ep:GUARD_FAILED] sha=b9e037fc78bf | 因果: Repeated nonlinear QMC push-forward of the stored old-clas | 干预: Second-moment write cov(A_g(X)) of the transported old-class G | 变化: Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y) (affine
- C134 [stage10_failed|10ep:GUARD_FAILED] sha=43683b4154e3 | 因果: The APG old-class projection suppresses the CE+loss_ac fea | 干预: Old-class projector Q_eff Q_eff^T inside bicyc_lebt_apg.Appr._ | 变化: P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff
- C135 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=edc747cb52b0 | 因果: Repeated nonlinear QMC push-forward of the stored old-clas | 干预: Second-moment write cov(A_g(X)) of the transported old-class G | 变化: Sigma_lin = Cov(Y,X) Sigma^{-1} Cov(X,Y) (affine
- C136 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=9b87ed1cefcb | 因果: The APG old-class projection suppresses the CE+loss_ac fea | 干预: Old-class projector Q_eff Q_eff^T inside bicyc_lebt_apg.Appr._ | 变化: P_eff(s) = 0.975 I + 0.025 P_APG - 0.375 s Q_eff
- C137 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C138 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C133] Procedural premise (NOT a scientific mechanism falsification): the assumption that a candidate may be made exactly inactive at 10e
- [C133] C134's effect-counter calibration (arpr_r_ema_delta >= 1.0) is falsified by its own measurement: the 10ep P0 force ratio is 0.977
- [C133] Do not re-submit C133's mastery dead zone (g = 0 for D <= 10) or C134's dead-zone release: the 10ep compliance guard rejects a can
- [C133] Do not declare activation counters that are not real diag_counts keys (C133 'lct') or effect thresholds outside the measured range

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C133] Is the late-hop newborn collapse driven mainly by the stored old-class covariance shape (hop-cumulative curvature blur of the nonl
- [C133] How large is the per-boundary curvature residual fraction tr(Cov(Y)-Sigma_lin)/tr(Cov(Y)) of the real adapter at 10ep/30ep/200ep?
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C136 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C136 (ARPR-A, sha 9b87ed1cefcb, parent C120 + C122 AVP ported) and sibling C135 (LCT-A, sha edc747cb52b0). Both are genuine 200ep gate failures, not crashes: C136 P0 +1.001/+0.090/+1.010 pp coverage [6,6]/10, P3 -0.007/-0.380/+3.685 coverage [9,10]/20; C135 P0 +0.951/+0.045/+0.985 coverage [6,6]/10, P3 -0.272/-0.755/+3.3"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C131 200ep (C120 + C122 AVP + MGO) is the strongest lineage configuration: P0 +1.3767/+1.8900/+1.8100 coverage [8,7]/10; P3 +0.7961/+0.9800/+6.0450 coverage [13,11]/20; all six deltas positive; 10ep and 30ep STAGE_PASSED. [ref: C136 200ep]
- Lineage 200ep reference vectors: C074 +0.90/-0.16/+0.83 cov [6,6]/[9,10]; C122 +1.02/+0.24/+1.17 [6,6]/[8,11]; C128 +1.08/+0.29/+0.83 [6,5]/[10,11]; C129 +1.24/+1.16/+0.42 [8,7]/[10,10]; C130 +0.90/-0.22/+0.64 [5,5]/[11,13]. [ref: C136 200ep]
- Per-task diagonal deltas at 200ep (evidence matrices): negative from the LEBT onset t5 and deepening with hops in every lineage member; at 30ep P3 there is no hop trend (C122 t17..t19 +0.8/+5.8/+1.4). [ref: C136 200ep]
- C074 200ep P3 s0 pgq_eval: newborn queries classified as old rise 13.4% (stage 1) -> 36.6% (10) -> 50.2% (17); old queries leak to the newborn class 4-10%; stage-19 newborn margins -62.9/-15.1/+80.9/+3.3/+21.4. [ref: C136 200ep]
- C074 200ep P3 s0 lebt telemetry: per-class covariance trace 123.1 (t5) -> 686.3 (t19), between-class scatter 85.9 -> 131.5, SNR 0.698 -> 0.192. [ref: C136 200ep]
- C074 200ep P3 s0 apg telemetry: train accuracy saturates by epoch ~20 (task 19: 65.9% ep5, 81.4% ep20, 87.2% ep199); K_trace 1.5e5 -> 4.4e6; q_mean 1.84 -> 9.98; KD/CE feature-gradient ratio 0.38 (t6) -> 1.14 (t19). [ref: C136 200ep]
- C126 archive: synthetic calibration of the exact frozen readout gives newborn accuracy 0.515/0.343/0.167 for newborn covariance cond 1/50/400; stored covariance condition number highest on the newborn cohort (~395 at birth) and ~80 at 95 classes. [ref: C136 200ep]
- Source fact: the deployed readout is bicyc.Appr.eval (patch_eval_official); covs_inverted = inv(norm_cov(shrink_cov(covs,3))) with --normalize; only L_new2old reaches the backbone on LEBT-active tasks (lambda_bi 2.95); train_backbone shifts targets to local labels before CE and distillation. [ref: C136 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- < [ref: C094 10ep]
- C132 VSP was applied at 10ep and moved metrics (P3 means positive, P0 A_inc negative) but failed the screen on P0 A_inc. [ref: C131 200ep]
- C136 ARPR sufficiency claim is falsified at 200ep: partially releasing the APG old-class projection (s down to ~0.43, coefficient 0.375 -> ~0.16) was active but left the late-hop newborn diagonal essentially unchanged (C136 P3 s0 t19 -13.2 vs C122 -14.2) and P3 means slightly worse than the C122 parent. [ref: C136 200ep]
- C135 LCT sufficiency claim is falsified at 200ep: replacing the transported covariance by the linearized (affine-regression) second moment was active but P3 d_A_inc -0.272 / d_A_last -0.755, worse than C122. [ref: C136 200ep]
- C131 MGO sufficiency claim is falsified at 200ep: opening P_D to identity after mastery improved the means but the late-hop newborn diagonal was worse than the C122 parent (P3 s0 t19 -20.6 vs -14.2); the anchor gate is not the binding channel. [ref: C136 200ep]
- The implicit premise that the anchor *mask/gate* (C129/C131) or the APG protection (C136) is the binding backbone-side channel is falsified: releasing them moves the late diagonal by at most ~4 pp; the remaining channels are the anchor content (C138) and the readout/state geometry (C137). [ref: C136 200ep]
- C136 ARPR: active at 200ep (release factor s ~ 0.43-0.5 on late tasks) but no newborn-diagonal or coverage gain; retention surplus preserved. [ref: C136 200ep]
- C135 LCT: active (linearized covariance write) but P3 means/coverage worse than the C122 parent. [ref: C136 200ep]
- C131 MGO: active (gate open on ~91% of batches) and improved means/coverage relative to C122, yet the late-hop newborn diagonal stayed -16..-23 pp. [ref: C136 200ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class protection from t=6) stayed active in every 200ep cell. [ref: C136 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Coverage failures with all six deltas positive (C125) show the 10ep P3 cell is decided by one or two tasks; mechanisms should shift the whole per-task profile rather than a narrow cell. [ref: C126 10ep]
- Any mechanism that must pass the 10ep screen on this lineage needs a near-no-op dose in the short-budget regime (mastery gate g(D) = min(1,(D/20)^2) is strictly positive for D > 0 so the guard sees a real op, and ~0.06-0.16 at 10ep) while acting fully at 30ep/200ep; a dead zone (g = 0 for D <= 10) is rejected as an empty op. [ref: C136 200ep]
- The deployed readout is bicyc.Appr.eval (patch_eval_official), not bicyc_lebt._evaluate_raw_gate; the readout precision is inv(norm_cov(shrink_cov(covs,3))), and the newborn cohort's stored covariance is much sharper (cond ~395) than the aged cohort's (~80), which is a measurable state-side asymmetry. [ref: C136 200ep]
- At 200ep the CE saturates by epoch ~20 and the remaining ~170 epochs run in the anchor-dominated post-saturation regime, which is the regime the mastery-gated mechanisms target. [ref: C136 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Does matching the newborn cohort's deployed correlation condition number to the aged cohort's median at birth (C137 CNCT) lift the late-hop newborn diagonal without eroding the F_last surplus? [ref: C136 200ep]
- Does removing the instance anchor's within-class component from the backbone after mastery while keeping the distiller's full anchor (C138 BCA) free the newborn within-class geometry and lift late-hop coverage? [ref: C136 200ep]
- What are the realised newborn and aged-cohort deployed correlation condition numbers and the within-class anchor share on the C131 lineage at 10ep/30ep/200ep? [ref: C136 200ep]
- Is the remaining 200ep deficit after these two mechanisms a readout-competition (old vs newborn prototype) or a backbone-generalization (train/test gap) phenomenon? [ref: C136 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not re-submit C131's mastery-gated P_D opening (P_D^(m) = (1-m)P_D + mI, m(D) ramp) unchanged as a 200ep coverage fix: it was opened (mgo_open_frac 0.91) and coverage stayed P0 [8,7]/10, P3 [13,11]/20. [ref: C133 10ep]
- Do not re-submit C131's mastery-gated P_D opening, C129's straight-through bypass gate, C136's APG old-class projection release or C128's feature-scale anchor dose unchanged as 200ep coverage fixes; all were active and none removed the late-hop newborn deficit. [ref: C136 200ep]
- Do not re-submit C126's unreferenced absolute newborn covariance tempering (gamma = 1/(1+ln cond), failed 10ep), C046's precision-trace equalisation at eval, C043's cross-class pooled correlation shrinkage or C130's scalar covariance trace gauge. [ref: C136 200ep]
- Do not re-submit C135's linearized covariance write or C132's val-split newborn prototype unchanged. [ref: C136 200ep]
- Do not use a mastery dead zone (g = 0 for D <= 10): the compliance guard rejects empty ops at the 10ep screen. [ref: C136 200ep]

## Evidence index (knowledge_archive refs)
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
- C135 -> knowledge_archive/C135.md
- C136 -> knowledge_archive/C136.md