# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=68; latest=C068; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C061 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=58969ef08ad1 | 因果: A_g and D_g must be gated in the same consolidated old-spa | 干预: LEBTController.build() routing basis for the A-map: U_new (and | 变化: U_new := U_old => v_new = v_old, ca_new = ca_old
- C062 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=1bb6e9c46347 | 因果: Per-class norm heterogeneity (feature norms grow along the | 干预: DiscriminativeSpectralRouter.build_full_discriminative_basis c | 变化: S_b = (1/n) sum_c (mu_c - mu_bar)(mu_c - mu_bar)
- C063 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=25ec89a9a704 | 因果: Bounding the backbone's per-task parameter-space displacem | 干预: Backbone parameter optimization in bicyc_apg.train_backbone: a | 变化: Add L_DRA(theta) = (rho/2) ||theta - theta^(t)||
- C064 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8a7d44ee8efd | 因果: Allocating the stability anchor in time (half strength ear | 干预: Scalar weight of the existing routed KD term inside bicyc_lebt | 变化: kd_eff(e) = m(e) * [lam_bi*(L_new2old+L_old2new)
- C065 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a2b55c392c62 | 因果: Removing only the component of d(kd)/dz that opposes d(CE+ | 干预: Feature-level gradient direction of the routed KD term inside  | 变化: g_stab_i' = g_stab_i + c_i, m_i = 1[<g_stab_i,g_
- C066 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0165607eed31 | 因果: Replacing the exponential BatchNorm running-statistic esti | 干预: BatchNorm running-statistics estimator of the ResNet18 backbon | 变化: r_k = (1-m) r_{k-1} + m b_k (m=0.1, residual (1-
- C067 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C068 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C064] C064 KDR hypothesis (weak early-epoch KD anchor separates acquisition from consolidation and recovers the LEBT-era peak deficit) i
- [C064] C063 DRA hypothesis (bounding backbone parameter drift relative to the previous task's drift reduces transport misalignment) is fa
- [C064] Do not repeat C063's drift-ratio parameter anchor or C064's within-task epoch ramp as coverage fixes; both kept six positive delta
- [C064] Do not repeat the exhausted spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covaria

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C064] Are the routed-KD and acquisition feature gradients actually conflicting per sample on LEBT-era tasks, and how much of the stabili
- [C064] How large is the eval-mode BatchNorm frame drift between task boundaries, and does cumulative averaging reduce it over the chain?
- [C064] Which per-task margins are irreducible single-seed noise versus systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fa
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C066 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for failed candidate C066 (BNC, cumulative BatchNorm running statistics) with sibling C065 (FGC, per-sample gradient-conflict removal); both C015-parent, 10ep seed0, ALGORITHM_GATE_FAILED with valid canonical acc_tag matrices (not runtime crashes). C066 changed the student's own BN estimator and collapsed both protocols catastrophically (P0 d_A_i"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- R358 forensics: 30ep boundary A optimizer steps 255 (P0) vs 120 (P3); boundaries 9 vs 19; total A steps ~2295 vs ~2280; class transports 450 vs 950. [ref: C056 10ep]
- Canonical readout at LEBT-active stages is raw-feature Mahalanobis with precision inv(norm_cov(shrink_cov(covs,3))) (bicyc_lebt._evaluate_raw_gate); newest task has no forgetting component so P0 t9 -2.0 / P3 t19 -4.0 are acquisition deficits. [ref: C064 10ep]
- Source facts: only L_new2old (via D_g(z_new)) and L_pair (via z_old_hat) depend on the shared feature tensor z_new; the ResNet18 backbone has 20 BatchNorm2d layers with momentum 0.1 and 90 (P3) / 190 (P0) batches per task after task 0 (task 0 rotation loader 1560/3120), so 0.9^N leaves 7.6e-5 (P3) / 2.1e-9 (P0) of previous-task statistics at each boundary. [ref: C064 10ep]
- C066 (BNC) 10ep seed0: P0 d_A_inc -4.1175, d_A_last -8.20, d_F_last -8.91, coverage 2/10; P3 -6.4370/-5.04/-15.65, coverage 1/20; gate verdict ALGORITHM_GATE_FAILED; changing the student's own BN running-statistic estimator (momentum=None cumulative) collapses both protocols. [ref: C066 10ep]
- C065 (FGC) 10ep seed0: P0 +0.4555/+1.30/+1.53, P3 +0.927/+1.60/+0.35, coverage 6/10 and 13/20; ALGORITHM_GATE_FAILED on coverage only; per-sample gradient-conflict removal kept six positive deltas but did not lift the razor-thin cells. [ref: C066 10ep]
- Source facts: the routed KD anchor target z_old = old_model(images) is eval-mode (stale BatchNorm running statistics, momentum 0.1, 20 BatchNorm2d layers, 90/190 batches per P3/P0 task after task 0) while z_new = features is train-mode batch-statistic; the fresh companion MLPs (distiller/adapter, S -> 32S -> S with GELU, multiplier 32) are built per task in ... [ref: C066 10ep]
- Canonical readout at LEBT-active stages is raw-feature Mahalanobis with precision inv(norm_cov(shrink_cov(covs,3))) (bicyc_lebt._evaluate_raw_gate); newest task has no forgetting component so P0 t9 -2.0 / P3 t19 -2.6 are acquisition deficits. [ref: C066 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C053 RAH criterion path was active (calls>0, nonunit_fraction>0) yet LEBT-era newest-task diag deficits were unchanged. [ref: C054 10ep]
- C063's drift-ratio parameter anchor was active in the LEBT-active regime (diag_counts lebt 10/20, apg 368/718, pgq 19/39) yet coverage fell to 6/10 and 15/20 with deltas slightly below the parent. [ref: C064 10ep]
- The inherited C015 APG support-refresh prior and amap separability gate stayed active in both siblings without preventing the coverage failures. [ref: C064 10ep]
- C066 BNC hypothesis (the exponential BatchNorm running-statistic estimator resets the shared eval-mode frame at every boundary, and replacing it with the exact cumulative moving average reduces per-boundary frame drift and improves high-hop old-task accuracy) is falsified at 10ep seed0: the student-side frame change collapsed both protocols (P0 2/10, P3 ... [ref: C066 10ep]
- C065 FGC hypothesis (the persistent LEBT-era acquisition deficit is caused by destructive per-sample gradient interference at the shared feature tensor between the acquisition gradient and the routed KD gradient, removable by projecting out only the conflicting component) is falsified at 10ep seed0: six deltas stayed positive yet coverage fell to P0 6/10 ... [ref: C066 10ep]
- C065's per-sample gradient-conflict projection was wired into every routed task (its design telemetry contract requires conflict_batches>0 on routed tasks; the public diag_counts confirm lebt/apg/pgq active), yet coverage fell to 6/10 and 13/20 with six positive deltas; the gradient-direction channel is not the binding acquisition tax. [ref: C066 10ep]
- C066's cumulative BN estimator was active on all 20 BN layers (its telemetry requires cumulative_layers==eligible_layers==20) yet it catastrophically degraded both protocols, showing that the student-side normalization frame is a high-leverage, high-risk channel that must not be moved casually. [ref: C066 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- A changed optimization dose is not a substitute for preserving old-class decision geometry. [ref: C030 10ep]
- Six positive aggregate deltas do not imply terminal coverage: C065 kept all six P0/P3 deltas strictly positive yet covered only 6/10 and 13/20 tasks; always read the per-task terminal delta vector before claiming a mechanism works. [ref: C066 10ep]
- Moving the student's own normalization frame (C066) is catastrophic (P0 2/10, P3 1/20); if a frame-level channel is to be addressed, it must be the frozen teacher's evaluation frame, not the student's (C067's inverse direction). [ref: C066 10ep]
- The same razor-thin acquisition-bound cells (P0 t9, P3 t19/t14) survive dose (C064), parameter anchor (C063), gradient-direction (C065) and spatial (C016-C062) interventions; any viable mechanism must add margin on those cells rather than reshuffle them. [ref: C066 10ep]
- The fresh companion operators are rebuilt with default random init at every task onset; this initialization transient is a distinct, previously unexplored channel from the anchor target frame and the gradient direction. [ref: C066 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Is the LEBT-era peak deficit caused by the constant within-task KD/CE balance or by the absolute anchor dose? [ref: C061 10ep]
- If both new channels fail, is the remaining ceiling set by the frozen H6-AR readout switch (raw Mahalanobis for LEBT stages vs normalised Mahalanobis for B0), which no candidate has yet been allowed to alter? [ref: C064 10ep]
- How large is the measured teacher frame-offset (fatd_offset_norm_mean) on LEBT-active tasks, and does removing it shift the acquisition-bound cells (P0 t9, P3 t19/t14) toward B0? (C067 h6_c067_fatd telemetry answers this.) [ref: C066 10ep]
- How large is the initial companion-operator identity deviation (iwo_identity_deviation_mean) versus the default random init, and does the deterministic warm start change the first-epoch anchor gradient alignment? (C068 h6_c068_iwo telemetry answers this.) [ref: C066 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041). [ref: C054 10ep]
- Do not repeat the exhausted spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covariance edits, readout precision edits) or boundary-adapter optimizer/momentum carry without a materially new mathematical object and distinguishing test. [ref: C064 10ep]
- Do not repeat C066's student-side BatchNorm estimator change (cumulative running statistics): it collapsed both protocols catastrophically (P0 2/10, P3 1/20); the normalization frame must not be moved on the student side. [ref: C066 10ep]
- Do not repeat C065's per-sample gradient-conflict projection or C063/C064's parameter/dose anchors as coverage fixes; all kept six positive deltas yet failed coverage (6/10, 13-15/20). [ref: C066 10ep]
- Do not repeat the exhausted spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covariance edits, readout precision edits) without a materially new mathematical object and distinguishing test. [ref: C066 10ep]

## Evidence index (knowledge_archive refs)
- C055 -> knowledge_archive/C055.md
- C056 -> knowledge_archive/C056.md
- C057 -> knowledge_archive/C057.md
- C058 -> knowledge_archive/C058.md
- C059 -> knowledge_archive/C059.md
- C060 -> knowledge_archive/C060.md
- C061 -> knowledge_archive/C061.md
- C062 -> knowledge_archive/C062.md
- C063 -> knowledge_archive/C063.md
- C064 -> knowledge_archive/C064.md
- C065 -> knowledge_archive/C065.md
- C066 -> knowledge_archive/C066.md