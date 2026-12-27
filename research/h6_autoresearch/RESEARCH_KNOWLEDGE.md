# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=86; latest=C086; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C079 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C080 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C081 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b95457ee4e68 | 因果: The mismatch between the anchor's Euclidean metric and the | 干预: Training-time new-to-old distillation anchor inside bicyc_lebt | 变化: L_new2old = mean e^2 -> (S / tr P_D) * mean e^T 
- C082 [stage10_failed|10ep:GUARD_FAILED] sha=f51e37762ae0 | 因果: Gauge-fixing each stored covariance to unit mean diagonal  | 干预: LEBT/APG state sufficient statistics: lebt_controller.LEBTCont | 变化: mean_c Sigma_c -> mean_c Sigma_c/(tr(Sigma_c)/S)
- C083 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b19f9be15545 | 因果: Releasing the anchor bypass pin exactly on the current tas | 干预: D-router matrix of the new->old anchor inside bicyc_lebt._dist | 变化: P_D -> P_D^rel = P_D + (I-P_D)^{1/2} Q (I-P_D)^{
- C084 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c6455cdf17a3 | 因果: Decomposing the boundary transport into the ridge-affine f | 干预: Boundary state write map in bicyc_lebt._adapt_routed: old Gaus | 变化: A_g(x) = x + (A(x)-x)P_A  ->  A_g^FDT(x) = x + (
- C085 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -
- C086 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C082] C081 SPMA hypothesis that re-measuring L_new2old globally in the normalised P_D metric ((S/tr P_D) * mean e^T P_D e) releases the
- [C082] Explicitly NOT falsified: the C082 GBLS hypothesis (gauge-fixing covariance traces inside the slow-Ca mean and the APG support-con
- [C082] Do not put a JSON list in effect_counters or name non-diag_counts keys (e.g. candidate-specific counters) in activation_counts; us
- [C082] Do not repeat C081's uniform P_D-metric reweighting of the anchor as a coverage fix: all six deltas stayed positive yet coverage f

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C082] Is the 200ep LEBT-era diagonal acquisition collapse driven by the D-anchor bypass pin on the current task's discriminant direction
- [C082] Do C082's GBLS gauge-balanced statistics pass the 30ep/200ep confirmation stages once resubmitted with a valid evidence block (eff
- [C082] What are the typical values of dsr_trace_delta / dsr_pin_removed_q / dsr_rank (C083) and fdt_closed_frame_motion / fdt_gain_ratio

### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）
- C085 [agent_waiting]: [direction D] Discriminative LEBT routing-basis dynamics (C003 class-centre basis stability/ran
- C086 [agent_waiting]: [direction D] Discriminative LEBT routing-basis dynamics (C003 class-centre basis stability/ran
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C082 10ep (GUARD_FAILED)): "Evolve task for the failed candidate C082 (GBLS, gauge-balanced LEBT sufficient statistics) and its sibling C081 (SPMA, P_D-metric new->old anchor) on parent C074 (TTFC, base 3e2b5361), single-seed seed0 v3_strict. C082 is NOT an algorithm gate failure: its 10ep canonical result satisfies the strict gate (verify f51e37762ae0 result.json gate_verdict STAGE_PA"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C081 terminal deltas: P0 [4.6,0.4,2.3,1.7,3.2,-1.1,5.1,-0.4,-0.5,-2.7] (misses t5,t7,t8,t9); P3 [-3.0,3.8,-0.2,1.8,8.4,0.8,0.4,2.0,2.4,1.0,-1.0,0.4,9.2,-2.2,-3.0,1.4,0.6,1.8,1.4,-5.8] (misses t0,t2,t10,t13,t14,t19). [ref: C082 10ep]
- Source fact: the boundary transport is A_g(x) = x + (A(x)-x)P_A with P_A = U_new diag(M_A) U_new^T, M_A = 0.15 + 0.85 ca_new; the adapter is trained only through the routed map; the ridge-affine teacher R_t = x W + b exists in _adapt_routed but enters only a weak loss anchor with weight n_centres/n_pairs (~0.01-0.04). [ref: C082 10ep]
- Source fact: H6-AR active build() uses the class-centre scatter (grad_z=None) for U_old; whitened_centers_fisher_basis is not on the active path. [ref: C082 10ep]
- C076 200ep full-diag (aea505e8; 4 cells COMPLETED rc=0, zero-missing telemetry) vs B0-H6WEIGHT 2-seed mean: P0 A_last -0.055 / A_inc +0.890 / F_last +0.785 (less forgetting), coverage 7/10 & 5/10; P3 -1.240 / -0.144 / +2.645, coverage 7/20 & 9/20 (thresholds 8/10, 16/20). [ref: C076 200ep_full_diag]
- C076 200ep P3 immediate (I) collapse: t0-t9 mean -1.97 vs t10-t18 -13.06 (t18 -19.20/-21.40, t17 -14.60/-19.80); terminal early gains t0-t4 (+12.0/+11.4, +6.8/+3.2, +9.4/+2.8, +11.4/+9.2, +7.0/+7.4) turn mostly negative from t6; deepest terminal deficits t19 -14.20/-11.60, t17 -10.00/-12.40. P0 immediate negative on every task t5-t9 in both seeds. [ref: C076 200ep_full_diag]
- C076 200ep vs Official-B0 2-seed mean: P0 A_last +0.865 / A_inc +2.282 / F_last -1.105 (more forgetting), coverage 7/10 & 7/10; P3 -0.965 / +1.406 / -1.195, coverage 7/20 & 11/20. Diagnostic SHA aea505e8 is not official Gate evidence. [ref: C076 200ep_full_diag]
- vs C074 200ep: P3 terminal mean -1.240 (C074 +0.200), coverage 7/9 (C074 9/10), I mean -7.505 (C074 -8.540; late -13.06 vs -14.78), official F_last delta +2.645 (C074 +5.190), mean R +6.265 (C074 +8.745). VMMP 30ep P3 18/20 coverage did not persist at 200ep. [ref: C076 200ep_full_diag]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- The inherited C015/C074 stack (QMC-GC quadrature state, whitened-Fisher-configured LEBT basis [active path = class-centre scatter], APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings without preventing the coverage failures. [ref: C076 30ep]
- Explicitly NOT falsified: the C082 GBLS hypothesis (gauge-fixing covariance traces inside the slow-Ca mean and the APG support-confidence within term). C082 was rejected by the evidence-schema guard after its canonical metrics satisfied the strict 10ep gate; there is no 30ep/200ep evidence and no algorithmic refutation. It should be treated as an untested ... [ref: C082 10ep]
- The recurring assumption that six positive aggregate signed deltas imply coverage is again refuted by C081 (all six > 0, coverage 6/10 and 14/20); coverage remains an independent binding gate at the razor-thin thresholds of this lineage (P0 8/10, P3 16/20). [ref: C082 10ep]
- C081 SPMA was metric-moving: its canonical deltas and per-task profile changed relative to its parent in the direction predicted by a weaker anchor (lower A_last/A_inc and lower F_last), yet coverage dropped on both protocols; per-batch SPMA counters are not recoverable from diag_counts (only the four generic keys are archived). [ref: C082 10ep]
- C082 GBLS: its 10ep metrics moved slightly below the C074 parent on all six cells (P0 +0.736/+1.78/+1.68 vs +0.767/+1.99/+1.74; P3 +0.896/+1.51/+0.44 vs +0.924/+1.78/+0.68) while keeping coverage at 8/10 and 16/20; whether that is a real small effect or seed noise cannot be separated without 30ep, which the guard failure blocked. [ref: C082 10ep]
- The inherited C015/C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings. [ref: C082 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- The C074 parent's 10ep coverage sits exactly at the thresholds (P0 8/10, P3 16/20) and has zero margin on P3; every new mechanism must preserve or lift the thin cells (P0 t5/t9, P3 t8/t13/t14/t19), not merely the aggregate deltas. [ref: C082 10ep]
- The boundary transport damps the adapter displacement by the P_A eigenvalue and relies on an adapter trained only through the routed map on P_A-closed modes; the affine frame teacher is already fitted at every boundary, so the frame-motion lag is directly correctable without touching the training trajectory (motivating C084). [ref: C082 10ep]
- Do not extrapolate 30ep P3 coverage gains to 200ep: C076 VMMP 30ep P3 18/20 became 7/20 & 9/20 at 200ep with full telemetry; the LEBT-era immediate acquisition collapse persists at long horizon. [ref: C076 200ep_full_diag]
- R = P_C - P_B is diagonal->terminal relative advantage, not recovery and not official F_last; late P3 R>0 in C076/C074 partly reflects collapsed candidate diagonals (P_C>0), so report official peak->final F_last separately. [ref: C076 200ep_full_diag]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Do C082's GBLS gauge-balanced statistics pass the 30ep/200ep confirmation stages once resubmitted with a valid evidence block (effect_counters dict, activation_counts subset of the four diag_counts keys)? [ref: C082 10ep]
- What are the typical values of dsr_trace_delta / dsr_pin_removed_q / dsr_rank (C083) and fdt_closed_frame_motion / fdt_gain_ratio (C084) on real H6-AR states at 10/30/200ep, and do they grow with task index and budget as predicted? [ref: C082 10ep]
- Does the 200ep collapse vanish or persist if the released subspace is widened beyond rank C-1, or if the APG P_old attenuation is released on the same subspace? [ref: C082 10ep]
- Can C081-C086 state-side mechanisms lift the 200ep P3 t10-t19 immediate collapse (I mean -13.06 for C076, -14.78 for C074) without losing P3 forgetting reduction? [ref: C076 200ep_full_diag]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not repeat C081's uniform P_D-metric reweighting of the anchor as a coverage fix: all six deltas stayed positive yet coverage fell to 6/10 and 14/20. [ref: C082 10ep]
- Do not list C082's GBLS hypothesis as falsified or exhausted: it was rejected by the evidence schema after passing the 10ep metric gate and has no 30ep/200ep evidence. [ref: C082 10ep]
- Do not repeat C074 TTFC or C076 VMMP as standalone 30ep/200ep fixes; do not repeat C075 BTWA, C069 centroid subtraction, C071 log-volume bias, C072 centroid centring, C073 clean-view refit, C043/C046/C054 readout precision edits, C045/C047/C050 global anchor releases or C058/C070 coordinate cycle closures without a materially new mathematical object. [ref: C082 10ep]
- Do not repeat C076 VMMP (two-component view mixture prototype state + matched-view readout) or C074 TTFC as standalone 200ep fixes; C076 diagnostic aea505e8 is not official Gate evidence and does not overturn its 30ep P0 d_F_last -0.35 / coverage 7/10 failure. [ref: C076 200ep_full_diag]

## Evidence index (knowledge_archive refs)
- C069 -> knowledge_archive/C069.md
- C070 -> knowledge_archive/C070.md
- C071 -> knowledge_archive/C071.md
- C072 -> knowledge_archive/C072.md
- C073 -> knowledge_archive/C073.md
- C074 -> knowledge_archive/C074.md
- C075 -> knowledge_archive/C075.md
- C076 -> knowledge_archive/C076.md
- C081 -> knowledge_archive/C081.md
- C082 -> knowledge_archive/C082.md
- C083 -> knowledge_archive/C083.md
- C084 -> knowledge_archive/C084.md