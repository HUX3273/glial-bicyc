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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C083 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for the failed candidate C083 (DSR: discriminative-subspace release of the LEBT D-anchor bypass) and its sibling C084 (FDT: frame-decomposed boundary transport) on parent C074 (TTFC, base 3e2b5361 / harness c69709ac), single-seed seed0 v3_strict 10ep screen. C083 failed 10ep: P0 passed (d_A_inc +0.7472, d_A_last +1.7700, d_F_last +1.6500, coverag"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- Parent C074 10ep: P0 +0.7666/+1.9900/+1.7400 cov 8/10 (misses t5, t9); P3 +0.9240/+1.7800/+0.6800 cov 16/20 (misses t8, t13, t14, t19). C074 30ep failed (P0 cov 7/10, d_F_last -0.23; P3 cov 14/20) and 200ep failed both protocols with a LEBT-era diagonal acquisition collapse (P3 t5 -3.2 -> t18 -22.4; P0 t7 -5.7; B0 flat). [ref: C083 10ep]
- C083's DSR release produced lower A_inc than the parent on both protocols (P0 0.7472 vs 0.7666; P3 0.7676 vs 0.9240), turned P3 d_F_last from +0.68 to -0.08 and lost 3 P3 coverage cells (16 -> 13): opening the anchor pin on the current-task discriminant subspace did not relieve acquisition at 10ep and weakened P3 retention. [ref: C083 10ep]
- C084's frame-decomposed boundary transport reduced coverage on both protocols (P0 8 -> 7, P3 16 -> 15) and flipped P3 d_F_last to -0.66: replacing the P_A-routed transport write by an affine frame carrier plus routed residual cost coverage at 10ep. [ref: C083 10ep]
- C082 GBLS 10ep canonical metrics satisfied the strict gate (P0 +0.736/+1.78/+1.68 cov 8/10; P3 +0.896/+1.51/+0.44 cov 16/20) but the bundle failed the evidence-schema guard because activation_counts contained gbls_sites_total (not a diag_counts key) and effect_counters was a list; GBLS is explicitly NOT falsified. [ref: C083 10ep]
- Source facts (base c69709ac): H6-AR active build() calls build_full_discriminative_basis with grad_z=None, which falls to the raw class-centre scatter and does not invoke whitened_centers_fisher_basis; D_g(x)=x+(D(x)-x)P_D with M_D=0.15+0.85 core+0.55 bridge; A_g(x)=x+(A(x)-x)P_A with M_A=0.15+0.85 ca_new; APG operator P=(I+beta K)^(-1/2)+free_gain F ... [ref: C083 10ep]
- Gate policy live in task.gates: 10ep/30ep seed0 v3_strict (six signed deltas strictly > 0 and terminal coverage P0 >= 8/10, P3 >= 16/20); 200ep seeds [0,1] two-seed mean six deltas > 0 and per-seed coverage >= 8/10 and >= 16/20. [ref: C083 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 9 [ref: C039 10ep]
- The inherited C015/C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings. [ref: C082 10ep]
- C083 DSR hypothesis (releasing the D-anchor bypass pin on the current task's online between-class discriminant subspace Q, rank <= C-1, lifts LEBT-era acquisition while the complement keeps retention) is not supported at 10ep seed0: A_inc fell below the parent on both protocols, P3 d_F_last turned negative (-0.08 vs +0.68) and P3 coverage dropped 16 -> 13. ... [ref: C083 10ep]
- C084 FDT hypothesis (decomposing the boundary transport into a unit-gain ridge-affine frame carrier plus P_A-routed residual removes the closed-mode frame lag without cost) is not supported at 10ep seed0: coverage fell on both protocols (P0 7/10, P3 15/20) and P3 d_F_last was -0.66. Scope: single-seed 10ep screening. [ref: C083 10ep]
- The recurring assumption that a training-path change to the LEBT/APG boundary geometry preserves the parent's zero-margin P3 coverage (16/20) is again refuted: both C083 and C084 kept some positive aggregate deltas while losing coverage cells. [ref: C083 10ep]
- C083 DSR was active on the training path (online discriminant projector installed and its released P_D used by the D anchor) and moved all six canonical cells below the parent; active but ineffective/harmful at 10ep. [ref: C083 10ep]
- C084 FDT was active on the boundary write map (old Gaussians transported by the frame-decomposed map) and moved metrics below the parent on both protocols; active but ineffective at 10ep. [ref: C083 10ep]
- The inherited C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC two-view readout) stayed active in both siblings without preventing the gate failures. [ref: C083 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 表示学习的反坍缩正则与 transport-map 拟合不是同一目标。C042 的数值测试显示 alpha*loss_ac 会抬高低方差映射坐标的方差，而纯 pair-MSE 仍能学习映射，提供了可检验的方差偏置通道。 [ref: C040 10ep]
- With the parent C074 at exactly 16/20 P3 coverage, a training-path change must be judged on per-cell margin, not only on aggregate deltas; both siblings kept positive deltas while failing coverage. [ref: C083 10ep]
- The evidence-schema guard is part of the gate: a candidate whose 10ep canonical metrics pass (C082) can still be rejected if the mechanism-evidence block names non-diag_counts keys in activation_counts or uses a list for effect_counters; use activation_counts subset of {pgq, pgq_eval, lebt, apg} and effect_counters as a dict ({}). [ref: C083 10ep]
- A dead code path (DriftAdaptiveRefresher/use_drift_refresh, no caller in src/) is not an active mechanism; wiring it with an explicit scale-free same-input probe drift measure (C086) is a genuinely untested lever, distinct from the anchor/transport families that just failed. [ref: C083 10ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Can a mechanism preserve C074's early P3 forgetting gain (F_last +5.19) while restoring late-task acquisition across 20 boundaries? [ref: C076 30ep]
- Does GBLS (resubmitted as C085 with a compliant evidence block) pass the 30ep and 200ep confirmation stages, given C082 passed the strict 10ep metric gate? [ref: C083 10ep]
- Does the drift-triggered APG refresh (C086) actually fire on real H6-AR runs (drf_events > 0), and does it improve the thin P3 late cells without losing retention? [ref: C083 10ep]
- What is the actual per-class covariance gauge spread (g085_gauge_cv, g085_sw_delta_rel) on real H6-AR states at 10/30/200ep, and does it grow with task index as predicted? [ref: C083 10ep]
- Is the D-anchor pin's retention benefit separable from its acquisition cost at 200ep (e.g., releasing only after a budget threshold or on a different subspace than rank C-1)? [ref: C083 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not treat a 10ep/30ep pass or positive aggregate deltas as predicting 200ep success. [ref: C074 200ep]
- Do not repeat C083 DSR (P_D bypass release on an online between-class discriminant subspace) or C084 FDT (frame-decomposed boundary transport) as 10ep/30ep coverage fixes without a materially new mechanism. [ref: C083 10ep]
- Do not treat C082 GBLS as falsified or exhausted: it passed the 10ep metric gate, was rejected only by the evidence-schema guard, and is being resubmitted as C085 with a compliant evidence block. [ref: C083 10ep]
- Do not put candidate-specific counter names in activation_counts or a JSON list in effect_counters: use activation_counts in {pgq, pgq_eval, lebt, apg} and effect_counters as a dict over the same keys (or {}), emitting custom counters only to the telemetry JSONL. [ref: C083 10ep]
- Do not repeat C074 TTFC alone, C073 CVT, C069/C070/C071/C072 or C081 SPMA as coverage fixes (carried forward). [ref: C083 10ep]
- Do not add task-index or protocol-literal branches, modify protected files, run Worker GPU training, or push Worker branches to GitHub. [ref: C083 10ep]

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