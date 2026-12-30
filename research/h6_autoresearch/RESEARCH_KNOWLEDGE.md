# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=130; latest=C130; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C123 [stage10_failed|10ep:GUARD_FAILED] sha=6d6c4e672495 | 因果: Restoring the measured lost fraction of the ridge-affine t | 干预: Boundary state-write map A_g in bicyc_lebt.Appr._adapt_routed  | 变化: A_g(x) -> A_OCT(x) = x + (1-w)(adapter(x)-x)P + 
- C124 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=2e94b3fe0a0d | 因果: Subtracting the shift-free prototype-cloud centrality bias | 干预: Canonical readout distance matrix in bicyc.Appr.eval (bayes br | 变化: q_c(u) -> q_c(u) - (kappa_c - mean_{c'} kappa_{c
- C125 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=73431cbeb3c2 | 因果: Restoring the transported old-class cohort's unit-sphere a | 干预: Stored old-class prototype means self.means[:n_old] after the  | 变化: mu_c(s) = mubar' + s (mu'_c - mubar'), s = uniqu
- C126 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=db16338d501b | 因果: Tempering the newborn covariance shape at birth by the sta | 干预: Newborn rows of self.covs written by bicyc_lebt.Appr.create_di | 变化: cov' = m V diag(lambda_i^gamma / mean_j lambda_j
- C127 [stage10_failed|10ep:GUARD_FAILED] sha=d28ebcdc2423 | 因果: The deployed LEBT raw readout's single-view query vs two-v | 干预: bicyc_lebt.Appr._evaluate_raw_gate (deployed readout on LEBT-a | 变化: d_c(u) = (u-m_c)^T P_c (u-m_c) -> 0.5 [d_c(u_+) 
- C128 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=443217c7f49f | 因果: The KD/CE force ratio drift with feature-scale growth is t | 干预: bicyc_lebt.Appr._distill_routed and _distill_bidirectional_raw | 变化: kd_mse * clip(sqrt(E_ref/E_ema), 0.1, 1.0) with 
- C129 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C130 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C126] C126 NPCT hypothesis that tempering the newborn covariance spectrum at birth with gamma = 1/(1 + ln cond(P_c)) removes the newborn
- [C126] C125 ADG hypothesis that restoring the transported old-class cohort's unit-sphere angular dispersion lifts 10ep coverage is not su
- [C126] Do not re-submit C126 NPCT's unreferenced spectral tempering gamma = 1/(1 + ln cond(P_c)) as a 10ep-safe intervention: it is not a
- [C126] Do not re-submit C125 ADG's angular-dispersion gauge as a coverage fix (P3 15/20 at 10ep).

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C126] Is the 200ep newborn collapse primarily a deployed-readout view-consistency defect (C127) or a training-side KD/CE force drift (C1
- [C126] What are the realised srdh dose values at 10/30/200ep, i.e. how large is the feature-scale drift at 10ep and 30ep?
- [C126] Does two-view scoring change the raw readout's 10ep late-stage row-mean advantage (+2.5pp at stage 19) and what is the realised ma

### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C128 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C128 (SRDH, sha 443217c7f49f, parent C120 98630fa47 with C122 AVP re-instated) and sibling C127 (R2V, sha d28ebcdc2423, GUARD_FAILED). C128 200ep seeds [0,1] is a genuine ALGORITHM_GATE_FAILED, not a crash: all six signed deltas are positive (P0 d_A_inc +1.081, d_A_last +0.285, d_F_last +0.830; P3 +0.487/+0.790/+4.175) b"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C122 diag_counts ttfc_flip_dist_mean_delta: 10ep 0.505 P0 / 0.440 P3; 30ep 0.721 / 0.692; 200ep 0.576 P0 / 0.760 P3 s0. [ref: C126 10ep]
- C128 30ep P3 s0 late-task diagonal deltas are positive (+3.0/+6.0/+6.4/+1.0/+7.4/+3.2 at t14..t19); 10ep and 30ep are STAGE_PASSED (30ep via Channel B: P0 10/10, P3 13/20, P3 d_F_last -0.24). [ref: C128 200ep]
- C128 SRDH telemetry: srdh_ema_mean_delta max-task 4.27 (P0) / 16.38 (P3) vs srdh_ref 2.74 / 3.24 at 200ep (s ~0.80 / 0.44); at 30ep 13.9 / 61.8 vs 4.38 / 4.71 (s ~0.56 / 0.28) - the dose was stronger at 30ep than at 200ep. [ref: C128 200ep]
- C122 (AVP, sha 4befe30fe9cf) 200ep for comparison: coverage P0 [6,6], P3 [8,11]; deltas P0 +1.020/+0.235/+1.175, P3 +0.030/-0.430/+3.920; 10ep formal pass (10/10, 16/20), 30ep Channel-B pass (9/10, 12/20). [ref: C128 200ep]
- C127 (R2V, sha d28ebcdc2423) 10ep GUARD_FAILED (mechanism_evidence): diag_counts has no r2v_* keys, 10ep metrics bit-identical to C122 (P0 10/10, P3 16/20, deltas +0.887/+2.640/+1.470, +1.364/+2.470/+0.690) - empty op, hypothesis untested. [ref: C128 200ep]
- Source fact (base 1777e158c): fsccl74/run_h6_reset.py:patch_eval_official() replaces bicyc_lebt.Appr.eval; when lebt_active is true the deployed evaluation calls bicyc.Appr.eval (official L2-normalised Mahalanobis with C074 TTFC two-view averaging, P_c = inv(Sigma_c + 3 mean_diag I)); bicyc_lebt.Appr._evaluate_raw_gate is dead code in the official runner. [ref: C128 200ep]
- Source fact: on LEBT-active tasks D_g = LEBTSpectralTransport(distiller, P_D) with forward x + (D(x)-x)P_D and input Jacobian (I-P_D) + J_D P_D; M_D in [0.15, 1] (floor_D 0.15, bridge_D 0.55); only L_new2old (lambda_bi 2.95) carries KD gradient into the backbone. [ref: C128 200ep]
- Source fact: the task-local CE head is Linear(64, local_C) (5 or 10 outputs) trained with SGD lr 0.01 (t>0), batch 256, MultiStepLR at 0.3/0.6/0.9 of nepochs; 200ep gives 6.7x more optimizer steps per task than 30ep. [ref: C128 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- < [ref: C094 10ep]
- C126 NPCT was active at 10ep (newborn covariance tempered) and harmful: P0 5/10, P3 12/20, both d_A_inc negative. [ref: C126 10ep]
- C125 ADG was near-neutral at 10ep (P0 identical to C122, P3 14-15/20) and did not lift the thin P3 coverage cell. [ref: C126 10ep]
- The inherited H6-AR stack (QMC-GC transport, LEBT routing from t=5, APG old-class protection from t=6 with support refresh and separability gate, C074 TTFC on the official readout, C120 VPL / C122 AVP boundary closures) stayed active in all four C122 200ep cells without preventing the newborn collapse. [ref: C126 10ep]
- C128 SRDH hypothesis that the first-task-referenced sqrt feature-scale dose on the anchor/cycle block restores 200ep coverage is falsified at 200ep: with the dose active (s ~0.80 P0 / ~0.44 P3) coverage stayed 6/5 and 10/11 and P0 d_A_last fell from +1.020 (C122) to +0.285 (partial support only: P3 d_A_inc improved from -0.430 to +0.487 and P3 d_A_last from ... [ref: C128 200ep]
- The C126/C127 premise that the deployed LEBT readout is bicyc_lebt.Appr._evaluate_raw_gate (raw unnormalised Mahalanobis) is falsified by source: the official runner's patch_eval_official routes LEBT-active evaluation to bicyc.Appr.eval (L2-normalised Mahalanobis with TTFC two-view averaging). [ref: C128 200ep]
- C128 SRDH was active at 200ep (srdh_active=1, srdh_calls_delta 14000 P0 / 7000 P3, srdh_damped_frac 1.0) and shifted A_inc/A_last but did not restore terminal coverage. [ref: C128 200ep]
- The inherited H6-AR stack (C122 AVP boundary closure, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class protection from t=6) stayed active in all four 200ep cells (avp_active=1, avp_applied=1, ttfc_active=1) without preventing the late-task newborn diagonal collapse. [ref: C128 200ep]
- C127 R2V was not active (empty op: r2v counters absent, metrics identical to C122); its hypothesis is untested, not falsified. [ref: C128 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Verify the executed code path before wiring a mechanism: fsccl74/run_h6_reset.py:patch_eval_official() replaces bicyc_lebt.Appr.eval, so on lebt_active tasks the deployed readout is bicyc.Appr.eval (L2-normalised Mahalanobis + TTFC) and _evaluate_raw_gate is dead code; C127's hook sat in the dead method and produced an empty op (GUARD_FAILED). [ref: C128 200ep]
- A dose must be monotone with the failure it targets: C128's feature-scale dose was stronger at 30ep than at 200ep yet 30ep was healthy, so feature-scale drift is not the 200ep-specific driver; the only budget-monotone quantity in the 200ep direction is the post-saturation training duration on the LEBT-routed path. [ref: C128 200ep]
- The pre-LEBT vs LEBT contrast localises the 200ep collapse: the diagonal delta is positive on t<5 (free-MLP distiller, official bidirectional loss) and negative from the LEBT onset t=5, where D_g(x) = x + (D(x)-x)P_D adds the identity-bypass Jacobian (I-P_D) with stiffness ~0.85*2.95 on ~52 of 64 dimensions. [ref: C128 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Why do the same razor-thin cells fail across all candidates (P0 t5/t9, P3 t8/t13/t14/t19)? [ref: C071 10ep]
- Does releasing the routed anchor's identity-bypass Jacobian after CE mastery (C129) lift the late-hop newborn diagonal at 200ep without giving back the F_last surplus? [ref: C128 200ep]
- Is the stored old-class covariance trace dilated relative to the measured feature-scale change at 200ep late boundaries (C130), and does a cohort-level gauge referenced to r restore the cohort balance? [ref: C128 200ep]
- What are the realised mastery-integrated epochs D at 10/30/200ep (i.e. how early does the task-local CE actually saturate)? [ref: C128 200ep]
- Is the 200ep failure primarily training-side (post-saturation pin dominance) or state-side (cohort precision-scale drift), and can the two be separated by the mgbr_* and sctw_* telemetry of the two new candidates? [ref: C128 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not re-submit C125 ADG's angular-dispersion gauge as a coverage fix (P3 15/20 at 10ep). [ref: C126 10ep]
- Do not treat 'readout/view alignment exhausted' as established by C074/C076: neither mechanism ran on the deployed LEBT readout. [ref: C126 10ep]
- Do not claim a 10ep single-seed pass, positive aggregate deltas or active counters as long-horizon coverage success; do not tune dose constants after a failed stage. [ref: C126 10ep]
- Do not re-submit C128 SRDH's first-task-referenced sqrt feature-scale dose on the KD anchor/cycle block as a 200ep coverage fix: it was active at 200ep (s ~0.44-0.80) and left coverage at 6/5 and 10/11. [ref: C128 200ep]
- Do not re-submit C127 R2V as implemented (hook in bicyc_lebt.Appr._evaluate_raw_gate): the official runner's patch_eval_official bypasses that method on lebt_active tasks, so the mechanism is an empty op; any readout-side mechanism must target bicyc.Appr.eval. [ref: C128 200ep]
- Do not treat a 10ep/30ep pass, positive aggregate deltas or active counters as long-horizon coverage success. [ref: C128 200ep]

## Evidence index (knowledge_archive refs)
- C117 -> knowledge_archive/C117.md
- C118 -> knowledge_archive/C118.md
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