# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=146; latest=C146; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C139 [stage10_failed|10ep:GUARD_FAILED] sha=b430145c172c | 因果: the train-held-out angular gap of the newborn prototype me | 干预: newborn rows of self.means written by bicyc_lebt.Appr.create_d | 变化: m*_c = normalize((1-w_c) m_tr + w_c m_val), w_c 
- C140 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=6fee63b88c02 | 因果: the held-out pair-MSE generalisation gap of the deployed b | 干预: stopping epoch and checkpoint selection of the boundary adapte | 变化: stop and restore argmin V_e iff e+1 < E and e+1 
- C141 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=3c5a7afd9ed2 | 因果: Removing the class constant from the ranking restores the  | 干预: self.covs_inverted (readout precision state) in bicyc_lebt_apg | 变化: P_c -> P_c / (m_c^T P_c m_c); d~_c(u) = d_c(u)/s
- C142 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=2c923832515f | 因果: Writing every stored covariance in the readout's tangent-a | 干预: covs / covs_raw at class birth (create_distributions) and at e | 变化: Sigma -> Q Sigma Q + tau m m^T, Q = I - m m^T, t
- C143 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=6f2ef976fb8d | 因果: the newborn constant handicap can be removed from the newb | 干预: newborn rows of self.covs / self.covs_raw at class birth (bicy | 变化: Sigma_c' = Q_c Sigma_c Q_c + rho_ref tau_c m_c m
- C144 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=3bd0838a4602 | 因果: the boundary transport refit is free to increase old-proto | 干预: boundary adapter refit objective in bicyc_lebt._adapt_routed a | 变化: L_BTCD = relu(mean_{j,k} cos(A_g(mu_j), C_k^new)
- C145 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -
- C146 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C142] C142 TRI: 'writing every stored covariance in the tangent-at-mean frame (Sigma -> Q Sigma Q + tau m m^T, radial ratio 1) preserves
- [C142] C141 PRN: 'removing the query-independent class constant s_c from the ranking (P_c -> P_c / s_c) is a safe readout fix for the new
- [C142] Do not re-submit C142 TRI (tangent-radial covariance isotropy at every write) or C141 PRN (P_c -> P_c / s_c) unchanged as 200ep co
- [C142] Do not remove or flatten the aged cohort's radial covariance tolerance (s_c < 1) as a readout 'bias' fix without preserving the ag

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C142] Does equalising the cohort readout class constant from the newborn side only (C143 CRB) lift the late-hop newborn diagonal without
- [C142] Does the boundary transport refit actually increase old-prototype / new-class alignment beyond the old model's own alignment (btcd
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C144 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C144 (BTCD, sha 3bd0838a4602, 200ep ALGORITHM_GATE_FAILED on coverage only: P0 [6,7]/10, P3 [12,12]/20, all six 2-seed mean deltas positive P0 +1.077/+1.345/+0.925, P3 +1.040/+1.520/+6.840) and sibling C143 (CRB, sha 6f2ef976f, 30ep confirmation failed: P0 +1.881/+2.090/-4.670, P3 +2.113/+2.220/-7.710, coverage 8/10, 11/"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C143 30ep seed0 ALGORITHM_GATE_FAILED: P0 +1.8809/+2.0900/-4.6700 coverage 8/10; P3 +2.1132/+2.2200/-7.7100 coverage 11/20. [ref: C144 200ep]
- Per-task matrices: C144 200ep P3 s0 terminal deltas t0..t19 [+13.3, +8.0, +9.4, +13.6, +15.0, +5.5, +8.1, +2.7, +3.9, +5.1, -1.0, -2.2, +3.3, -4.9, -1.0, +0.3, -7.4, -14.6, -8.5, -18.2]; newborn diagonal delta C131 P3 s0 t5..t19 [-0.8, -2.0, -2.2, -9.0, -4.6, -4.2, -10.4, -9.0, -9.8, -16.2, -16.0, -12.6, -22.0, -23.2, -20.6]. [ref: C144 200ep]
- Post-birth recovery: C144 200ep P3 s0 a[t+k,t]-a[t,t] for t14 [0, +8.0, +9.8, +6.2, +8.4, +7.6] vs B0 [0, -3.6, -3.6, -7.2, -7.4, -8.8]; t15 +7.6 vs -1.8; t18 +9.6 vs -5.8. In P0 the candidate decays slightly less than B0 (t04 -16.1 vs -13.0): the recovery is a P3 late-chain phenomenon. [ref: C144 200ep]
- C074 200ep P3 s0 t19 state probe: deployed newborn accuracy 0.488 (cosine 0.516, 5-way 0.844); own cosine 0.483 vs max-old 0.471 (48.4% of queries old>own); capture 121 old vs 7 newborn; aged s_c median 0.864 vs newborn 1.008/1.065/0.995/0.958/0.974; aged radial/tangential 2.06 vs newborn 1.23-1.64; s_c saturates after ~3 hops (1.31 -> 2.35 at 3 hops, 2.10 ... [ref: C144 200ep]
- C074 200ep P3 s0 LEBT diag: P_A trace 40.0 (t5) -> 38.7 (t19) of 64, M_A_mean 0.625 -> 0.605, within-class trace 123 -> 686, between-class 86 -> 131, SNR 0.698 -> 0.192; rank 6 -> 12. [ref: C144 200ep]
- C138 BCA 200ep: removing the within-class anchor component from the backbone (removed share 0.834-0.843, dose 0.90) collapses the run (P0 -1.638/-8.395/-14.180 coverage 2/10; P3 -5.864/-13.945/-19.995 coverage 4-5/20); the within-class share of the anchor is 0.918-0.938, so the class-centroid component is 6-8% of the anchor loss. [ref: C144 200ep]
- C131 MGO 200ep telemetry: mgo_open_frac 0.917/0.911, mgo_m_mean 0.837/0.834, mgo_mastery_epochs 170.9/172.1, mgo_bypass_dim 32.0/31.9 (the development-parent stack already opens the distiller gate P_D). [ref: C144 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- < [ref: C094 10ep]
- C141 PRN was active at readout on both protocols (10ep pass, 30ep fail) with a much larger retention loss. [ref: C142 30ep]
- C144 BTCD premise is refuted at 200ep: the boundary refit does NOT increase old-prototype / new-class alignment (align_new 0.556 < align_old 0.689, btcd_gain -0.0046, hinge mean 2.8e-4), so the mechanism was essentially inactive and the coverage failure cannot be attributed to it; the run behaves as a near-noise replicate of C131. [ref: C144 200ep]
- C143 CRB is refuted at 30ep: giving the newborn covariance the aged radial ratio bought acquisition (+1.881/+2.113 A_inc) at a 2:1 F_last cost (-4.670/-7.710) and failed the gate; the readout class constant is a zero-sum channel (consistent with C141 -10.81/-9.88 and C142 -2.25/-3.01). [ref: C144 200ep]
- The recurring assumption that aggregate-positive 200ep means predict coverage is refuted again: C144 has all six deltas positive and still fails coverage on all four seed x protocol cells. [ref: C144 200ep]
- C144's attribution of the late deficit to the transport map's alignment is refuted by its own telemetry; the late deficit remains located at the newborn birth + post-birth recovery channels. [ref: C144 200ep]
- C144 BTCD hinge: active on every refit batch (btcd_active 1, btcd_batches 1700 P0 / 3200 P3, pairs 1.53M) but numerically inert (hinge mean 2.8e-4, max 0.0615) -> no measurable effect. [ref: C144 200ep]
- Inherited C131 stack (C122 AVP, C131 MGO, C074 TTFC, QMC-GC transport, LEBT routing from t=5, APG old-class projection from t=6) stayed active in C144's 200ep cells (avp_applied 1, mgo_open_frac 0.917, ttfc_changed_frac 0.138, support_refresh 9/19 boundaries) and did not lift the late-task newborn diagonal. [ref: C144 200ep]
- The readout-side cohort-constant corrections (C141/C142/C143) are active and quantitatively strong but zero-sum: every unit of acquisition is paid in F_last. [ref: C144 200ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- Cohort-constant readout edits (C141/C142/C143) are zero-sum because the aged s_c discount compensates the aged prototypes' transport staleness: acquisition gains are paid ~2:1 in F_last. [ref: C144 200ep]
- The post-birth recovery of a newborn class tracks the first boundary transport (s_c 1.0 -> 0.86, radial ratio 1.3 -> 2.1) and is the coverage-relevant late-task channel; mechanisms acting on the boundary transport map or the new-cluster placement should be read through it. [ref: C144 200ep]
- Telemetry must prove the mechanism is numerically non-inert before attributing any outcome: C144's hinge fired on every batch yet had hinge mean 2.8e-4; a 200ep run must not be used to falsify a hypothesis the mechanism never exercised. [ref: C144 200ep]
- When an anchor-side intervention (C138) collapses with a large dose, the informative next experiment is the orthogonal half at the measured share (6-8 % centroid) rather than another scalar dose of the same half. [ref: C144 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Does opening the boundary adapter gate P_A after mastery improve the one-hop recovery of late newborn classes (P3 t11..t18) without transport overfit at 200ep? [ref: C144 200ep]
- Is the class-centroid component of the anchor (6-8 % of the loss) large enough to move the late newborn diagonal by the 2-4 pp coverage needs, and does the boundary transport A_g absorb its release? [ref: C144 200ep]
- Why does the candidate still hold a large retention surplus on P3 early tasks (+13..+16) while losing the late ones? Is the surplus budget transferable at all without breaking F_last? [ref: C144 200ep]
- What is the actual mechanism of the +5..+11 pp one-hop recovery: transported-mean movement, the s_c discount appearing at the first transport, or the next task's backbone training? [ref: C144 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not remove or flatten the aged cohort's radial covariance tolerance (s_c < 1) as a readout 'bias' fix without preserving the aged rows: it carries 2-11 pp of retention at 30ep. [ref: C142 30ep]
- Do not treat a 10ep or 30ep single-seed pass, positive aggregate deltas or active counters as 200ep coverage success. [ref: C142 30ep]
- Do not re-submit C144 BTCD (the hinge was inert: btcd_gain -0.0046, hinge mean 2.8e-4) or claim the refit increases old/new alignment (align_new 0.556 < align_old 0.689). [ref: C144 200ep]
- Do not re-submit C141 PRN, C142 TRI or C143 CRB as 200ep coverage fixes: all three pass 10ep and fail 30ep with F_last -10.81/-9.88, -2.25/-3.01 and -4.67/-7.71. [ref: C144 200ep]
- Do not re-submit C138 BCA (within-class anchor removal) or C140 VGR, C137 CNCT, C136 ARPR, C135 LCT, C131 MGO unchanged; all were active and coverage stayed 12-13/20 or the run failed. [ref: C144 200ep]
- Do not treat a 10ep/30ep pass, active counters or positive aggregate deltas as 200ep coverage success; and do not falsify a mechanism whose telemetry dose is zero. [ref: C144 200ep]

## Evidence index (knowledge_archive refs)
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
- C143 -> knowledge_archive/C143.md
- C144 -> knowledge_archive/C144.md