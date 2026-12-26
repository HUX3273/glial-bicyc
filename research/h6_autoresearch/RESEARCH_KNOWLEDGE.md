# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=66; latest=C066; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C059 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=098e865b1b19 | 因果: Adding a gauge-free (translation-, rotation- and scale-inv | 干预: Boundary-local adapter refit loss only (bicyc_lebt.Appr._adapt | 变化: L_refit_new = L_refit_parent + w * ||G(Y) - G(M)
- C060 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=76967ced9bb5 | 因果: Estimating newborn prototypes at birth with the unflipped  | 干预: Newborn sufficient-statistic estimation at class birth in H6-A | 变化: mu_new_birth = mean(F0) instead of 0.5*(mean(F0)
- C061 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=58969ef08ad1 | 因果: A_g and D_g must be gated in the same consolidated old-spa | 干预: LEBTController.build() routing basis for the A-map: U_new (and | 变化: U_new := U_old => v_new = v_old, ca_new = ca_old
- C062 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=1bb6e9c46347 | 因果: Per-class norm heterogeneity (feature norms grow along the | 干预: DiscriminativeSpectralRouter.build_full_discriminative_basis c | 变化: S_b = (1/n) sum_c (mu_c - mu_bar)(mu_c - mu_bar)
- C063 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=25ec89a9a704 | 因果: Bounding the backbone's per-task parameter-space displacem | 干预: Backbone parameter optimization in bicyc_apg.train_backbone: a | 变化: Add L_DRA(theta) = (rho/2) ||theta - theta^(t)||
- C064 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8a7d44ee8efd | 因果: Allocating the stability anchor in time (half strength ear | 干预: Scalar weight of the existing routed KD term inside bicyc_lebt | 变化: kd_eff(e) = m(e) * [lam_bi*(L_new2old+L_old2new)
- C065 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C066 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C061] C061 RRB hypothesis (gating A_g in U_new:=U_old restores spectral reciprocity and reduces per-hop prototype misalignment and cross
- [C061] C062 ACB hypothesis (unit-sphere class-centre scatter S_b^ang for U_old removes per-class radial norm heterogeneity and lifts cove
- [C061] Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old.
- [C061] Do not repeat the falsified spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covaria

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C061] What is the actual per-task backbone parameter drift in H6-AR, and does it compound across tasks / grow with epochs per task?
- [C061] Is the LEBT-era peak deficit caused by the constant within-task KD/CE balance or by the absolute anchor dose?
- [C061] Does bounding parameter drift (C063) or temporally separating the anchor (C064) move the terminal coverage of LEBT-era tasks above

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C064 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for failed candidate C064 (KDR, within-task linear epoch ramp of the routed KD anchor) with sibling C063 (DRA, self-calibrated quadratic backbone parameter-drift anchor); both C015-parent, 10ep seed0, ALGORITHM_GATE_FAILED with valid canonical acc_tag matrices (not runtime crashes). C064: P0 d_A_inc +0.4310, d_A_last +1.38, d_F_last +1.67, covera"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73 coverage 8/10; P3 +1.94/+0.909/+0.74 coverage 16/20; 30ep: P0 +0.02/+0.268/-0.43 coverage 5/10, P3 +1.35/+0.346/+0.28 coverage 13/20. [ref: C061 10ep]
- Source facts: no H6-AR component bounds backbone parameter-space displacement; routed KD term is applied at constant relative strength from the first optimizer step of every LEBT-active task (bicyc_lebt._distill_routed:1206-1218). [ref: C061 10ep]
- C064 (KDR) 10ep seed0: P0 d_A_inc +0.4310, d_A_last +1.38, d_F_last +1.67, coverage 6/10; P3 +0.8626/+1.70/+0.59, coverage 15/20; gate verdict ALGORITHM_GATE_FAILED on coverage only; P0 terminal deltas [3.4,0.5,3.0,1.2,2.5,-0.6,6.1,-0.1,-0.2,-2.0]; P3 [2.2,1.2,1.4,2.0,5.2,-0.6,6.8,1.2,-0.6,3.6,0.0,0.4,9.0,-2.0,-2.8,2.0,2.8,1.8,4.4,-4.0]; diag_counts P0 apg ... [ref: C064 10ep]
- C063 (DRA) 10ep seed0: P0 d_A_inc +0.4465, d_A_last +1.36, d_F_last +1.69, coverage 6/10; P3 +0.8919/+1.66/+0.44, coverage 15/20; P0 terminal [3.3,0.6,3.2,1.5,2.8,-0.6,5.3,-0.7,-0.2,-1.6], P3 [2.6,1.6,1.2,2.0,5.0,0.4,6.4,1.6,-0.4,3.2,-0.4,0.2,8.8,-2.6,-2.6,2.2,2.0,1.0,4.4,-3.4]; diag_counts P0 apg 368/lebt 10/pgq 19/pgq_eval 55. [ref: C064 10ep]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73, coverage 8/10; P3 +1.94/+0.909/+0.74, coverage 16/20; 30ep: P0 +0.02/+0.268/-0.43, coverage 5/10; P3 +1.35/+0.346/+0.28, coverage 13/20. [ref: C064 10ep]
- Canonical readout at LEBT-active stages is raw-feature Mahalanobis with precision inv(norm_cov(shrink_cov(covs,3))) (bicyc_lebt._evaluate_raw_gate); newest task has no forgetting component so P0 t9 -2.0 / P3 t19 -4.0 are acquisition deficits. [ref: C064 10ep]
- Source facts: only L_new2old (via D_g(z_new)) and L_pair (via z_old_hat) depend on the shared feature tensor z_new; the ResNet18 backbone has 20 BatchNorm2d layers with momentum 0.1 and 90 (P3) / 190 (P0) batches per task after task 0 (task 0 rotation loader 1560/3120), so 0.9^N leaves 7.6e-5 (P3) / 2.1e-9 (P0) of previous-task statistics at each boundary. [ref: C064 10ep]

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
- C062 angular U_old basis was active at every boundary (overlap < 1, P_D spectrum in [0.15,1]) yet P3 coverage fell 4 tasks below the parent; changing the D-side basis alone is not a cross-protocol fix. [ref: C061 10ep]
- C015 inherited APG support-refresh prior (P_old mix 0.75) and amap separability gate (sep_loss=0 on most boundaries) stayed active in both siblings without preventing the coverage failures. [ref: C061 10ep]
- C064 KDR hypothesis (weak early-epoch KD anchor separates acquisition from consolidation and recovers the LEBT-era peak deficit) is falsified at 10ep seed0: with all six aggregate deltas positive the coverage fell to P0 6/10 and P3 15/20 (below C015's 8/10 and 16/20), the newest-task deficits did not recover (P0 t9 -2.0, P3 t19 -4.0 vs C015 -2.6) and P0 ... [ref: C064 10ep]
- C063 DRA hypothesis (bounding backbone parameter drift relative to the previous task's drift reduces transport misalignment) is falsified at 10ep seed0: P0 6/10, P3 15/20, weaker deltas than the C015 parent on all six cells; the parameter-space anchor did not lift coverage at the screening stage. [ref: C064 10ep]
- C064's epoch-fraction ramp of the routed KD term was wired into every routed task (its own design telemetry contract requires calls>0, min~0.5, max~1.0 on routed tasks; the public diag_counts confirm lebt/apg/pgq active), yet it lowered all six deltas relative to C015 and did not lift the acquisition-bound cells; the temporal rescale is not the binding ... [ref: C064 10ep]
- C063's drift-ratio parameter anchor was active in the LEBT-active regime (diag_counts lebt 10/20, apg 368/718, pgq 19/39) yet coverage fell to 6/10 and 15/20 with deltas slightly below the parent. [ref: C064 10ep]
- The inherited C015 APG support-refresh prior and amap separability gate stayed active in both siblings without preventing the coverage failures. [ref: C064 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Six positive aggregate deltas do not imply terminal coverage: C063 and C064 both kept all six P0/P3 deltas strictly positive yet covered only 6/10 and 15/20 tasks; always read the per-task terminal delta vector before claiming a mechanism works. [ref: C064 10ep]
- Weakening or temporally rescaling the routed KD anchor (C064) did not recover the LEBT-era acquisition deficit and cost coverage; the conflict between acquisition and stability is not a scalar-dose problem, motivating a directional (per-sample gradient geometry) intervention. [ref: C064 10ep]
- Bounding backbone parameters (C063) also left coverage at 6/10 and 15/20; the failure is not explained by unbounded parameter drift alone, and state channels outside weights/losses/bases (e.g., the normalization frame) remain candidates. [ref: C064 10ep]
- The same razor-thin task set (P0 t1/t5/t7/t8/t9; P3 t8/t13/t14/t19) fails in every single-factor candidate of the C016-C064 lineage; any viable mechanism must add margin on those cells rather than reshuffle them. [ref: C064 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Are the routed-KD and acquisition feature gradients actually conflicting per sample on LEBT-era tasks, and how much of the stability gradient must be removed? (C065 h6_c065_fgc telemetry answers this.) [ref: C064 10ep]
- How large is the eval-mode BatchNorm frame drift between task boundaries, and does cumulative averaging reduce it over the chain? (C066 h6_c066_bn_cumulative telemetry answers this.) [ref: C064 10ep]
- Which per-task margins are irreducible single-seed noise versus systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fail across all candidates? [ref: C064 10ep]
- If both new channels fail, is the remaining ceiling set by the frozen H6-AR readout switch (raw Mahalanobis for LEBT stages vs normalised Mahalanobis for B0), which no candidate has yet been allowed to alter? [ref: C064 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old. [ref: C061 10ep]
- Do not describe single-seed 10ep screening as cross-seed robustness; do not run seeds 2/3 or extra budgets; do not treat six positive deltas or module activation as coverage/mechanism success. [ref: C061 10ep]
- Do not add task-index/protocol-literal branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF, run Worker GPU training, or push Worker branches to GitHub. [ref: C061 10ep]
- Do not repeat C063's drift-ratio parameter anchor or C064's within-task epoch ramp as coverage fixes; both kept six positive deltas yet failed coverage at P0 6/10, P3 15/20 and slightly weakened the C015 parent. [ref: C064 10ep]
- Do not repeat the exhausted spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covariance edits, readout precision edits) or boundary-adapter optimizer/momentum carry without a materially new mathematical object and distinguishing test. [ref: C064 10ep]

## Evidence index (knowledge_archive refs)
- C053 -> knowledge_archive/C053.md
- C054 -> knowledge_archive/C054.md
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