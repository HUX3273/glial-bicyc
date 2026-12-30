# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=126; latest=C126; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C119 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8dd3d15f5e3d | 因果: Replacing the linear influence by a concave, monotone, sca | 干预: The default (_w is None) L_new2old branch of bicyc_lebt.Appr._ | 变化: L_new2old = mean_i r_i -> mean_i 2 kappa s^2 (sq
- C120 [stage200_manual_pending|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=98630fa47059 | 因果: The adapter's output layer is linear in its hidden feature | 干预: Post-refit closure of the adapter's last Linear layer in bicyc | 变化: min_{W2,b2} (1/N) sum_i ||W2 h_i + b2 - y_i||^2 
- C121 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=d6e0243b3989 | 因果: Solving the routed refit objective (routed targets U* = x  | 干预: Boundary refit linear output layer closure in bicyc_lebt.Appr. | 变化: W_LS = (HH + lam0 I)^{-1} HY* with routed target
- C122 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=4befe30fe9cf | 因果: Alternating variable projection on the routed refit object | 干预: Boundary refit adapter trunk and linear output layer in bicyc_ | 变化: W^(r) = (HH(theta_T^(r)) + lam0 I)^{-1} HY*(thet
- C123 [stage10_failed|10ep:GUARD_FAILED] sha=6d6c4e672495 | 因果: Restoring the measured lost fraction of the ridge-affine t | 干预: Boundary state-write map A_g in bicyc_lebt.Appr._adapt_routed  | 变化: A_g(x) -> A_OCT(x) = x + (1-w)(adapter(x)-x)P + 
- C124 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=2e94b3fe0a0d | 因果: Subtracting the shift-free prototype-cloud centrality bias | 干预: Canonical readout distance matrix in bicyc.Appr.eval (bayes br | 变化: q_c(u) -> q_c(u) - (kappa_c - mean_{c'} kappa_{c
- C125 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C126 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C122] C122 AVP hypothesis that alternating variable projection (trunk-absorbed fit with exact routed ridge solves) keeps the linear bloc
- [C122] C121 STVP hypothesis that a deployment-support trust region on the closure recovers retention without loss is falsified at 200ep:
- [C122] Do not re-submit the boundary transport closure family (C120 VPL linear closure, C121 STVP support trust region, C122 AVP alternat
- [C122] Do not re-submit plain affine/support-anchor re-parameterisation of the refit objective (C001-C004) as C123; C123 does not touch t

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C122] What are the real per-boundary contraction statistics (oct_w, oct_scatter_ratio, oct_hub_before/mlp/aff) of the C122/H6-AR boundar
- [C122] What is the real prototype-cloud centrality dispersion and old-vs-newborn cohort gap (hcr_bias_range, hcr_cohort_gap) at each stag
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C124 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C124 (HCR, hubness-calibrated readout, sha 2e94b3fe0a0d, parent C122 4befe30f) and sibling C123 (OCT, off-support contraction-restoring transport, sha 6d6c4e672495, parent C122). C124 failed the 10ep seed0 screening gate: P0 1/10, d_A_inc -5.554, d_A_last -4.650, d_F_last +0.010; P3 7/20, -2.825/-0.740/-0.050. Its mechan"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C124 10ep telemetry (diag_counts): hcr_active=1; hcr_bias_range_delta 0.866 (P0) / 0.695 (P3); hcr_changed_frac_delta 0.568 / 0.667; hcr_cohort_gap_delta +0.084 / +0.173; hcr_bias_absmean 0.114 / 0.133. [ref: C124 10ep]
- C122 200ep P0 s0: diagonal deltas [0,+2,+1,+1,+2,-1,-3,-4,-5,-4]; terminal deltas [+3,0,+5,-1,+1,+2,+2,-5,-1,-4]. [ref: C124 10ep]
- C074 200ep P3 s0 telemetry (lebt_s0.jsonl): lebt_old_snr_between_over_within 0.698 (t5) -> 0.192 (t19); lebt_old_between_trace 85.9 -> 131.5; lebt_old_sig_trace 123.1 -> 686.3 (5.6x); P_A_trace 40.0 -> 38.7; P_D_trace 32.5 -> 30.6; old_basis_rank 6 -> 12. [ref: C124 10ep]
- C074 200ep P3 s0 telemetry (apg_s0.jsonl task_end / h6_c074_ttfc): K_trace 1.10e5 (t3) -> 4.45e6 (t19); q_last_mean 1.23 -> 9.98; ttfc_flip_dist_mean_delta 0.43 (t1) -> 0.76 (t19); ttfc_changed_frac_delta 0.001 -> 0.187; h6_apg_support_refresh support_conf_mean 0.712 (t1) -> 0.329 (t19). [ref: C124 10ep]
- C074 200ep P3 s0 telemetry (telemetry.json, stored covs at each row): cov_max_cond / cov_median_cond 564.8/395.4 at 5 classes (all newborn), 628.8/211.0 at 10, 719.4/146.5 at 20, 1223.4/388.1 at 50, 333.1/80.4 at 95; feature effective rank 6-14. [ref: C124 10ep]
- Source facts (base 4befe30fe9cf): canonical readout is bicyc.Appr.eval (runner patch_eval_official routes LEBT-active eval to super().eval) with is_normalization=True, covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3)))); train_loop builds covs_inverted from self.covs after create_distributions; newborn prototypes/covariances come from two-view pooled ... [ref: C124 10ep]
- Stage-0 server CPU (fresh exact-named /tmp/h6_c125task_c125_r1 and /tmp/h6_c125task_c126_r1, base 4befe30fe9cf git archive + 10-file payload each, SHA256 0 mismatches, remote AST rc=0): C125 new tests 7/7 OK and 18-module regression 126/126 OK; C126 new tests 7/7 OK and 18-module regression 126/126 OK; remote dirs removed rc=0. [ref: C124 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- < [ref: C094 10ep]
- C124 HCR hypothesis that subtracting the shift-free per-class prototype-cloud centrality bias kappa_c - mean(kappa) (weight 1) from every class score recalibrates old-vs-newborn readout competition is falsified at 10ep seed0: with hcr_active=1 and cohort gap +0.084/+0.173 it changed 57-67% of decisions and collapsed P0 to 1/10 coverage (-5.554 A_inc, -4.650 ... [ref: C124 10ep]
- The C123 OCT scatter-contraction premise (that the deployed boundary map contracts the stored prototype cloud's scatter at the operating point) is not supported at 10ep seed0: measured oct_scatter_ratio 1.086 (P0) / 1.088 (P3) > 1, oct_w = 0.0 on P0 and 0.0176 on P3, so the mechanism was inert on P0 rather than falsified; C123's 10ep verdict is a compliance ... [ref: C124 10ep]
- The implication that the readout score offset is the binding 10ep acquisition bottleneck is falsified in the additive-bias form (C124); the 200ep diagonal collapse itself has no 10ep analogue (C122 10ep diagonal deltas average slightly positive), so 10ep failures of readout-side calibrations do not test the 200ep hypothesis. [ref: C124 10ep]
- C124 HCR was strongly active at 10ep (hcr_active=1, bias range 0.866/0.695, changed fraction 0.568/0.667) and harmful: the old-cohort centrality it removed was load-bearing for old-task accuracy. [ref: C124 10ep]
- C123 OCT was active on every boundary (oct_active=1) but inert by dose (oct_w=0 on P0, 0.0176 on P3) because the scatter-ratio weight clip(1 - s_MLP/s_AFF, 0, 1) vanishes when the map expands scatter. [ref: C124 10ep]
- Inherited H6-AR mechanisms (TTFC two-view readout, LEBT whitened-class-centre routing from t>=5, APG old-class projection from t>=6 with support refresh and separability gate, QMC-GC transport, affine support teacher, C120/C122 boundary closures) stayed active in all four C122 200ep cells without preventing the late-task newborn diagonal collapse. [ref: C124 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- The anchor-tail channel is not the binding 10ep bottleneck: RHA (C119) was active with positive aggregate deltas yet one coverage cell short on both protocols. [ref: C120 30ep]
- The 200ep failure is a hop-accumulating state geometry defect, not a boundary-refit fidelity defect: between-class angular scatter collapses while within-class covariance trace grows 5.6x and the newborn cohort is born with the most anisotropic covariance; both new candidates therefore use self-calibrating state-derived doses (exact angular-dispersion root; ... [ref: C124 10ep]
- The one-hop recovery of a task's own accuracy shows the birth state is transient while the transported state is the attractor; interventions at birth (newborn covariance shape) and at transport (mean-write angular gauge) are the two ends of the same birth-vs-transport asymmetry. [ref: C124 10ep]
- Compliance guard failures (GUARD_FAILED) must be reported as schema/counter failures, not as algorithm gate failures or falsified hypotheses; only effect counters that are structurally positive when the hook runs should be declared. [ref: C124 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Do C121/C122 pass the formal 10ep Channel A gate (six deltas > 0 and coverage 8/10 P0, 16/20 P3)? [ref: C120 30ep]
- Does restoring the cohort angular dispersion (C125) or tempering the newborn covariance shape (C126) shrink the LEBT-active newborn diagonal deficit at 200ep without losing the old-task retention gain (d_F_last +1.175 P0 / +3.920 P3)? [ref: C124 10ep]
- If both are active but the 200ep diagonal deficit does not shrink, is the remaining channel the training-side acquisition of the newborn features (APG-routed CE/KD equilibrium) rather than the stored-state geometry? [ref: C124 10ep]
- Why did the transported cohort's covariance condition numbers fall from 395 (5 classes) to 80 (95 classes) while the trace grew 5.6x: is the transport map isotropising the shape (Jensen dispersion) or is the newborn cohort simply the most anisotropic at every birth? [ref: C124 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not re-submit C123's scatter-ratio-gated affine-teacher blend as-is: its dose vanished (oct_w=0 on P0) because the deployed transport expands scatter (1.086x) rather than contracting it; do not treat C123 as an algorithm gate failure or as a falsified mechanism. [ref: C124 10ep]
- Do not re-submit the boundary transport closure family (C120 VPL, C121 STVP, C122 AVP) as a 200ep coverage fix; all pass 10ep/30ep and fail 200ep on the same late-task newborn collapse. [ref: C124 10ep]
- Do not re-submit C046 precision-trace equalisation, C043 correlation-shape pooling, C054 tangent-projected covariance, C016 scalar covariance gauge, C071 log-volume completion, C072 prototype-centroid centring or C092 competition-margin hinge as the new mechanisms; C126 changes the newborn covariance spectrum at birth with a state-derived exponent, and C125 ... [ref: C124 10ep]
- Do not treat a 10ep/30ep pass, positive aggregate deltas, active counters or nonzero telemetry as coverage or long-horizon success; do not tune the gauge bounds, gamma form or any coefficient after a failed stage. [ref: C124 10ep]

## Evidence index (knowledge_archive refs)
- C113 -> knowledge_archive/C113.md
- C114 -> knowledge_archive/C114.md
- C115 -> knowledge_archive/C115.md
- C116 -> knowledge_archive/C116.md
- C117 -> knowledge_archive/C117.md
- C118 -> knowledge_archive/C118.md
- C119 -> knowledge_archive/C119.md
- C120 -> knowledge_archive/C120.md
- C121 -> knowledge_archive/C121.md
- C122 -> knowledge_archive/C122.md
- C123 -> knowledge_archive/C123.md
- C124 -> knowledge_archive/C124.md