# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=132; latest=C132; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C125 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=73431cbeb3c2 | 因果: Restoring the transported old-class cohort's unit-sphere a | 干预: Stored old-class prototype means self.means[:n_old] after the  | 变化: mu_c(s) = mubar' + s (mu'_c - mubar'), s = uniqu
- C126 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=db16338d501b | 因果: Tempering the newborn covariance shape at birth by the sta | 干预: Newborn rows of self.covs written by bicyc_lebt.Appr.create_di | 变化: cov' = m V diag(lambda_i^gamma / mean_j lambda_j
- C127 [stage10_failed|10ep:GUARD_FAILED] sha=d28ebcdc2423 | 因果: The deployed LEBT raw readout's single-view query vs two-v | 干预: bicyc_lebt.Appr._evaluate_raw_gate (deployed readout on LEBT-a | 变化: d_c(u) = (u-m_c)^T P_c (u-m_c) -> 0.5 [d_c(u_+) 
- C128 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=443217c7f49f | 因果: The KD/CE force ratio drift with feature-scale growth is t | 干预: bicyc_lebt.Appr._distill_routed and _distill_bidirectional_raw | 变化: kd_mse * clip(sqrt(E_ref/E_ema), 0.1, 1.0) with 
- C129 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=f994be89b379 | 因果: After the task-local CE saturates, the LEBT-routed anchor' | 干预: Input Jacobian of the routed new->old distiller D_g = x + (D(x | 变化: D_g^m(x) = D_g(x) + (m-1)(x - detach(x))(I - P_D
- C130 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=92599602ee7f | 因果: The boundary transport write re-estimates old-class covari | 干预: Stored old-class covariances self.covs and self.covs_raw writt | 变化: Sigma_c <- g Sigma_c^trans, Sigma_c^raw <- g Sig
- C131 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C132 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C128] C128 SRDH hypothesis that the first-task-referenced sqrt feature-scale dose on the anchor/cycle block restores 200ep coverage is f
- [C128] The C126/C127 premise that the deployed LEBT readout is bicyc_lebt.Appr._evaluate_raw_gate (raw unnormalised Mahalanobis) is falsi
- [C128] Do not re-submit C128 SRDH's first-task-referenced sqrt feature-scale dose on the KD anchor/cycle block as a 200ep coverage fix: i
- [C128] Do not re-submit C127 R2V as implemented (hook in bicyc_lebt.Appr._evaluate_raw_gate): the official runner's patch_eval_official b

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C128] Does releasing the routed anchor's identity-bypass Jacobian after CE mastery (C129) lift the late-hop newborn diagonal at 200ep wi
- [C128] Is the stored old-class covariance trace dilated relative to the measured feature-scale change at 200ep late boundaries (C130), an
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C129 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C129 (MGBR, sha f994be89b379, parent C122 AVP on the C120 base; 200ep ALGORITHM_GATE_FAILED) and sibling C130 (SCTW, sha 92599602ee7f, 200ep ALGORITHM_GATE_FAILED). C129 is a genuine gate failure, not a crash: all six 2-seed mean deltas are positive (P0 d_A_inc +1.240, d_A_last +1.160, d_F_last +0.420; P3 +0.636, +0.250,"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C122 (AVP, sha 4befe30fe9cf) 200ep for comparison: coverage P0 [6,6], P3 [8,11]; deltas P0 +1.020/+0.235/+1.175, P3 +0.030/-0.430/+3.920; 10ep formal pass (10/10, 16/20), 30ep Channel-B pass (9/10, 12/20). [ref: C128 200ep]
- C129 200ep final deltas: P0 s0 [4.4, 1.5, 1.8, -2.2, 0.3, 3.3, 2.8, -2.1, 2.4, 0.3]; P0 s1 [-1.1, -2.5, 2.0, 1.1, 5.3, 6.8, 2.9, -6.2, 1.9, 0.5]; P3 s0 [12.8, 2.6, 7.4, 10.8, 4.0, -5.2, 2.2, -1.8, 1.0, -0.2, -2.2, 0.6, 4.2, -5.0, 3.8, -2.4, -1.8, -7.0, -0.4, -11.4]; P3 s1 [8.8, 3.6, 5.2, 10.6, 4.8, -7.6, 9.0, -1.8, -1.6, 0.8, -8.2, -4.2, 1.6, -3.0, 1.8, ... [ref: C129 200ep]
- C129 one-boundary recovery (P3 s0): t16 diag 57.6 -> final 62.6; t18 diag 46.0 -> final 55.6 (B0 t18 diag 61.8 -> final 56.0); t19 diag = final 50.2 vs B0 61.6. [ref: C129 200ep]
- C130 (SCTW, sha 92599602ee7f) 200ep ALGORITHM_GATE_FAILED: deltas P0 +0.902/-0.225/+0.640, P3 -0.485/-0.265/+3.700; coverage P0 [5,5]/10, P3 [11,13]/20; 30ep STAGE_PASSED via Channel B (P3 d_F_last -0.23, P3 coverage 12/20). [ref: C129 200ep]
- Lineage 200ep references: C074 +0.90/-0.16/+0.83 (cov [6,6]/[9,10]); C122 +1.02/+0.24/+1.17 (cov [6,6]/[8,11]); C128 +1.08/+0.29/+0.83 (cov [6,5]/[10,11]); C120 (VPL only) -1.92/-11.46/-16.31 and -9.22/-11.30/-15.65. [ref: C129 200ep]
- Source fact (base a12bb192 = C120 + harness, content-identical to 1777e158 in src/tests): D_g = LEBTSpectralTransport(distiller, P_D) with forward x + (D(x)-x) P_D, M_D = 0.15 + 0.85 core + 0.55 bridge, so on the ~52 non-discriminative modes M_D ~ 0.15 and D_g(x) = 0.85 x + 0.15 D(x); only L_new2old carries KD gradient into the backbone (lambda_bi 2.95, ... [ref: C129 200ep]
- Source/data fact: bicyc.Appr.create_distributions builds each newborn class's mean/cov from the current task's training split (two-view pooled, shrink_cov(cov, 0.0), diag if strategy diag); data_loader builds a 10% per-class validation split (50 val / 450 train images per CIFAR-100 class, global labels) that the CE optimiser never sees; the deployed ... [ref: C129 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C125 ADG was near-neutral at 10ep (P0 identical to C122, P3 14-15/20) and did not lift the thin P3 coverage cell. [ref: C126 10ep]
- C127 R2V was not active (empty op: r2v counters absent, metrics identical to C122); its hypothesis is untested, not falsified. [ref: C128 200ep]
- C129 MGBR's sufficiency claim is falsified at 200ep: releasing only the identity-bypass Jacobian (I-P_D) of D_g after CE mastery was active (mgbr_release_frac_delta=0.93, dose floor reached) yet left terminal coverage at P0 [8,7]/10 and P3 [10,10]/20 with late-hop newborn diagonal deficits of 10-23pp. [ref: C129 200ep]
- C130 SCTW's hypothesis that rescaling the transported old-class covariance cohort to the measured feature-scale ratio restores 200ep coverage is falsified at 200ep: the gauge was applied and P3 worsened (d_A_inc -0.485, d_A_last -0.265, coverage [11,13]). [ref: C129 200ep]
- C128 SRDH's feature-scale dose on the anchor/cycle block (parent of this round) is not a 200ep coverage fix (active at s ~0.44-0.80, coverage 6/5 and 10/11). [ref: C129 200ep]
- The C126/C127 premise that the deployed LEBT readout is bicyc_lebt.Appr._evaluate_raw_gate is false (patch_eval_official routes LEBT-active evaluation to bicyc.Appr.eval with TTFC two-view averaging). [ref: C129 200ep]
- C129 MGBR was active at 200ep (93% of the releasing task's batches at the 0.2 dose floor) but did not move coverage; the straight-through gate leaves the forward map and the P_D gate unchanged, so the anchor residual is still absorbed through the 0.15-weighted distiller branch. [ref: C129 200ep]
- C130 SCTW was active at the boundary write but harmful on P3 mean metrics and coverage. [ref: C129 200ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class protection from t=6) stayed active in all C129/C130 200ep cells without preventing the late-task newborn diagonal collapse. [ref: C129 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Releasing a Jacobian factor is not the same as releasing the map: a straight-through gate on (I-P_D) leaves the forward map D_g and the 0.15-weighted distiller branch intact, so the anchor residual is re-absorbed by the learned distiller (D ~ 6.7x residual) and the pin persists through J_D; the causal object to change is the gate/forward map, not only the ... [ref: C129 200ep]
- The newborn prototype estimate is a budget-dependent object: it is computed from training-split features that the CE optimiser memorises over 200 epochs, while queries come from unseen images; the 10% validation split already provided to the method is a held-out, zero-cost alternative whose gap to the training-split prototype can be measured directly ... [ref: C129 200ep]
- Hop count rather than old-class count drives the P3 collapse (P0 t9 with 90 old classes is healthy, P3 t9 with 45 old classes already loses 5-10pp); protocol-level analyses should stratify by hops and by newborn-vs-old capture, not by task length alone. [ref: C129 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- What are the realised mastery-integrated epochs D at 10/30/200ep (i.e. how early does the task-local CE actually saturate)? [ref: C128 200ep]
- How large is the training-split vs held-out validation-split prototype gap at 10/30/200ep relative to the val estimator's own noise floor, and does replacing the newborn prototype with the held-out estimate lift the newborn diagonal (C132)? [ref: C129 200ep]
- Why does the newborn task's diagonal accuracy recover one boundary later (C129 P3 s0 t18 diag 46.0 -> final 55.6)? Is it the boundary transport of the newborn covariance (a state-side effect neither MGO nor VSP targets) or the backbone moving during the next task? [ref: C129 200ep]
- Can the boundary-refit pairs (z_old(x), z_new(x)), also drawn from the training split, be biased by the same memorisation (C106/C114 tested pooled-view pairs, not held-out pairs)? [ref: C129 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not modify readout, evaluation, B0, Gate, or protected files [ref: C039 10ep]
- Do not re-submit C127 R2V as implemented (hook in bicyc_lebt.Appr._evaluate_raw_gate): the official runner's patch_eval_official bypasses that method on lebt_active tasks, so the mechanism is an empty op; any readout-side mechanism must target bicyc.Appr.eval. [ref: C128 200ep]
- Do not treat a 10ep/30ep pass, positive aggregate deltas or active counters as long-horizon coverage success. [ref: C128 200ep]
- Do not re-submit C129's straight-through bypass-only gate (forward map and P_D gate unchanged) or a floor-constant tweak of it as a 200ep coverage fix: it was active (93% of batches at the 0.2 floor) and coverage stayed P0 [8,7]/10, P3 [10,10]/20. [ref: C129 200ep]
- Do not re-submit C130's transported-cohort covariance trace gauge (SCTW) as a 200ep coverage fix: it was applied and worsened P3 (d_A_inc -0.485, coverage [11,13]). [ref: C129 200ep]
- Do not re-submit C128 SRDH's feature-scale anchor dose (coverage 6/5 and 10/11) or C045/C083/C050 all-time bypass/gate edits (failed 10ep) unchanged. [ref: C129 200ep]

## Evidence index (knowledge_archive refs)
- C119 -> knowledge_archive/C119.md
- C120 -> knowledge_archive/C120.md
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