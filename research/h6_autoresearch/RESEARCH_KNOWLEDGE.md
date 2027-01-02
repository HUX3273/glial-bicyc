# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=144; latest=C144; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C137 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=f738b7b8a973 | 因果: the hop-growing newborn acquisition deficit is driven by t | 干预: newborn rows of self.covs at class birth (bicyc_lebt.Appr.crea | 变化: Sigma_c <- D0 ((1 - t_eff) C + t_eff I) D0 with 
- C138 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=8e04aeb6ca03 | 因果: the readout consumes class-conditional means/covariances,  | 干预: the anchor loss L_new2old in bicyc_lebt._distill_routed (backb | 变化: L_eff = L_cc + (1-g) L_within(z_new) + g L_withi
- C139 [stage10_failed|10ep:GUARD_FAILED] sha=b430145c172c | 因果: the train-held-out angular gap of the newborn prototype me | 干预: newborn rows of self.means written by bicyc_lebt.Appr.create_d | 变化: m*_c = normalize((1-w_c) m_tr + w_c m_val), w_c 
- C140 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=6fee63b88c02 | 因果: the held-out pair-MSE generalisation gap of the deployed b | 干预: stopping epoch and checkpoint selection of the boundary adapte | 变化: stop and restore argmin V_e iff e+1 < E and e+1 
- C141 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=3c5a7afd9ed2 | 因果: Removing the class constant from the ranking restores the  | 干预: self.covs_inverted (readout precision state) in bicyc_lebt_apg | 变化: P_c -> P_c / (m_c^T P_c m_c); d~_c(u) = d_c(u)/s
- C142 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=2c923832515f | 因果: Writing every stored covariance in the readout's tangent-a | 干预: covs / covs_raw at class birth (create_distributions) and at e | 变化: Sigma -> Q Sigma Q + tau m m^T, Q = I - m m^T, t
- C143 [agent_waiting|-] sha=- | 因果: the newborn constant handicap can be removed from the newb | 干预: newborn rows of self.covs / self.covs_raw at class birth (bicy | 变化: Sigma_c' = Q_c Sigma_c Q_c + rho_ref tau_c m_c m
- C144 [agent_waiting|-] sha=- | 因果: the boundary transport refit is free to increase old-proto | 干预: boundary adapter refit objective in bicyc_lebt._adapt_routed a | 变化: L_BTCD = relu(mean_{j,k} cos(A_g(mu_j), C_k^new)

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C140] C140 VGR: stopping the boundary adapter refit at the best held-out pair-MSE epoch restores 200ep coverage - falsified as a suffici
- [C140] C140's isolation claim (the VGR truncation tests refit overfitting alone) is not established: the truncated adapter made the post-
- [C140] Do not re-submit C140 VGR (held-out pair-MSE early stopping of the boundary refit) as a 200ep coverage fix: it fired on all four c
- [C140] Do not re-submit C137 CNCT (newborn correlation condition-number tempering at birth) or C138 BCA (within-class anchor release afte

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C142 30ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C142 (TRI, tangent-radial covariance isotropy at every write, sha 2c923832515f, parent C120) and sibling C141 (PRN, prototype-referenced precision normalisation, sha 3c5a7afd9ed2). Both are genuine ALGORITHM_GATE_FAILED results at the 30ep seed-0 confirmation gate, not crashes. C142 30ep: P0 d_A_inc +1.198, d_A_last +1.3"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C131 (C120 + C122 AVP + C131 MGO, sha 7f4e8d9ebcef) is the strongest 200ep lineage configuration: P0 +1.377/+1.890/+1.810 coverage [8,7]/10; P3 +0.796/+0.980/+6.045 coverage [13,11]/20; 10ep and 30ep STAGE_PASSED; C140 (C131 + VGR) 200ep degraded coverage to [7,7]/[10,12]. [ref: C142 30ep]
- Offline analysis of the archived C076 200ep P3 seed0 task-19 state dump (this round): deployed single-view Mahalanobis accuracy on 250 newborn validation features 0.488 (cosine 0.516, old-captured 121/250); aged s_c median 0.864 vs newborn [1.008, 1.065, 0.995, 0.958, 0.974]; radial/tangential ratio aged median 2.062 vs newborn [1.228, 0.871, 1.424, 1.642, ... [ref: C142 30ep]
- Offline prototype-crowding and estimator facts (same state): old-old prototype mean cosine 0.593, old-newborn 0.677, median newborn decision margin 0.006; the newborn prototype direction is near-optimal (held-out split-half train-mean 0.488 vs 25-sample val-mean 0.454; val-split covariance 0.365 vs train covariance 0.488), so the deficit is not ... [ref: C142 30ep]
- Offline replay on that state: removing the aged constant (P_c/s_c on aged rows) lifts newborn accuracy 0.488 -> 0.708; setting the newborn radial ratio to the aged median lifts 0.488 -> 0.552; all-Euclidean 0.516; newborn P isotropic 0.080; newborn P = mean aged P 0.364. [ref: C142 30ep]
- Transport kinematics on the same state: last-boundary old prototype relative displacement 0.795, cos(pre, mid) 0.694 (~46 deg rotation per boundary), per-boundary covariance trace ratio 1.067; old-newborn cosine exceeds old-old cosine by 0.084. [ref: C142 30ep]
- Source facts: covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3)))) rebuilt at the end of train_loop, so P_c = 4 (R_c + 3 I)^{-1} depends only on the correlation shape; bicyc_lebt.create_distributions calls _pgq.on_birth(c, self.means[c], self.covs[c], t) after the newborn rows are appended; diag_counts aggregates numeric fields of h6_* apg JSONL records ... [ref: C142 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C136 ARPR: active (APG old-class projection partially released, s ~ 0.43) but late newborn diagonal unchanged (-13.2 vs C122 -14.2 at t19). [ref: C140 200ep]
- C131 MGO: active (P_D opened after mastery on ~91% of batches), improved means over C122, but late-hop newborn diagonal stayed -16..-23 pp and coverage stayed [8,7]/[13,11]. [ref: C140 200ep]
- C135 LCT: active (linearised covariance write) but P3 means worse than C122 at 200ep. [ref: C140 200ep]
- C142 TRI: 'writing every stored covariance in the tangent-at-mean frame (Sigma -> Q Sigma Q + tau m m^T, radial ratio 1) preserves the tangential block and therefore preserves retention while removing the newborn constant handicap' is falsified at 30ep: acquisition rose (P0 +1.340/+1.198, P3 +1.960/+1.483) but d_F_last fell -2.250 (P0) and -3.010 (P3) with ... [ref: C142 30ep]
- C141 PRN: 'removing the query-independent class constant s_c from the ranking (P_c -> P_c / s_c) is a safe readout fix for the newborn capture' is falsified at 30ep: d_F_last -10.810 (P0) / -9.880 (P3), P0 d_A_inc -3.680, coverage 7/10 and 11/20. [ref: C142 30ep]
- The shared premise that the aged radial inflation (s_c < 1) is a pure readout bias whose removal is free is falsified: both independent removals cost 2-11 pp of retention at 30ep, so the aged geometry carries the retention surplus. [ref: C142 30ep]
- C142 TRI was active at every write on both protocols (10ep pass, 30ep fail) and moved acquisition up while moving retention down; it did not satisfy the 30ep gate. [ref: C142 30ep]
- C141 PRN was active at readout on both protocols (10ep pass, 30ep fail) with a much larger retention loss. [ref: C142 30ep]
- Inherited C131 stack mechanisms (C122 AVP, C131 MGO, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class projection from t=6) stay active in every recent 200ep cell without preventing the late-hop newborn diagonal deficit (P3 t14-t19 -10..-23 pp). [ref: C142 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- diag_counts takes the maximum of each numeric key over all h6_* records, so cohort means emitted per task can be masked by an early task; prefer per-cell max/min keys for guards and per-task values for analysis. [ref: C140 200ep]
- The newborn prototype/covariance estimators are already near-optimal on held-out data (train-mean 0.488 vs 25-sample val-mean 0.454; val-split covariance 0.365), so the remaining newborn deficit is a competition/representation problem, not an estimation-noise problem. [ref: C142 30ep]
- A 200ep gate failure on coverage with all six mean deltas positive is a per-task redistribution failure; candidates must report the per-task diagonal/terminal profile (P3 t14-t19, P0 t7-t9) and the mechanism telemetry (activation and effect counters) before aggregate deltas. [ref: C142 30ep]
- Development base discipline: porting the C131 stack (C120 + C122 AVP + C131 MGO) verbatim keeps the 10ep/30ep screen behaviour while isolating the new mechanism; C140 VGR is not ported because it degraded 200ep coverage. [ref: C142 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does equalising the cohort readout class constant from the newborn side only (C143 CRB) lift the late-hop newborn diagonal without the retention loss that C141/C142 paid? [ref: C142 30ep]
- Does the boundary transport refit actually increase old-prototype / new-class alignment beyond the old model's own alignment (btcd_gain > 0 on LEBT boundaries), and does damping it reduce the late-hop capture (C144 BTCD)? [ref: C142 30ep]
- Why does a newborn class recover +5..+15 pp one hop after birth at 200ep while B0 decays? The archived state dump shows the recovery is absent in the raw-gate readout, so it is specific to the L2-normalised readout. [ref: C142 30ep]
- Is the remaining late-hop deficit, after the cohort constant parity, carried by the anchor-induced crowding of the newborn feature directions (old-newborn cosine 0.677) or by the post-saturation anchor dominance? [ref: C142 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not declare a dead-zone dose or emit effect counters that can be zero at 10ep (C139 guard failure); declare only counters emitted as numeric fields in h6_* apg JSONL records. [ref: C140 200ep]
- Do not re-submit C142 TRI (tangent-radial covariance isotropy at every write) or C141 PRN (P_c -> P_c / s_c) unchanged as 200ep coverage fixes: both pass 10ep and fail 30ep with d_F_last -2.25/-3.01 and -10.81/-9.88. [ref: C142 30ep]
- Do not remove or flatten the aged cohort's radial covariance tolerance (s_c < 1) as a readout 'bias' fix without preserving the aged rows: it carries 2-11 pp of retention at 30ep. [ref: C142 30ep]
- Do not re-submit C140 VGR (held-out pair-MSE early stopping of the boundary refit), C137 CNCT (newborn condition-number tempering), C138 BCA (within-class anchor release), C136 ARPR, C135 LCT or C131 MGO as 200ep coverage fixes: all active, coverage stayed [8,7]/[13,11] or worse. [ref: C142 30ep]
- Do not treat a 10ep or 30ep single-seed pass, positive aggregate deltas or active counters as 200ep coverage success. [ref: C142 30ep]

## Evidence index (knowledge_archive refs)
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
- C141 -> knowledge_archive/C141.md
- C142 -> knowledge_archive/C142.md