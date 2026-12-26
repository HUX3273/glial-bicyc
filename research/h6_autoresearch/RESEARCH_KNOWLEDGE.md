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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C061 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for failed candidate C061 with sibling C062 (both C015-parent, 10ep seed0, ALGORITHM_GATE_FAILED with canonical acc_tag matrices - not runtime crashes). C061 (RRB: U_new:=U_old spectral reciprocity of the A/D gates) kept six positive aggregate deltas but weakened them and broke P3 forgetting: P0 +0.56/+0.113/+1.02 coverage 5/10, P3 +0.49/+0.265/-"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C059 and C060 are ALGORITHM_GATE_FAILED (canonical acc_tag matrices exist, evidence bundles synced), not CANDIDATE_RUNTIME_ERROR; their hypotheses were tested on valid metrics. [ref: C060 10ep]
- Live task.gates and stage_config.json confirm v3_strict (10/30ep seeds [0], 200ep seeds [0,1], coverage 8/10 P0 and 16/20 P3, frozen_base_hash 2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287); task.memory_freshness.stale=false and snapshot frontier sha256 a28f3bf1... matches live memory at claim. [ref: C060 10ep]
- C061 (sha 58969ef08ad1, RRB) 10ep seed0: P0 d_A_last +0.56, d_A_inc +0.113, d_F_last +1.02, coverage 5/10; P3 +0.49/+0.265/-1.29, coverage 13/20; gate reasons P3.d_F_last not >0 (-1.29), coverage P0 5/10, P3 13/20; ALGORITHM_GATE_FAILED (valid canonical metrics, not a crash). [ref: C061 10ep]
- C062 (sha 1bb6e9c46347, ACB) 10ep seed0: P0 +1.28/+0.502/+1.16, coverage 9/10; P3 +1.45/+0.858/+0.01, coverage 12/20; gate reason coverage P3 12/20; ALGORITHM_GATE_FAILED. [ref: C061 10ep]
- C061 P3 terminal deltas [-7.8,-2.4,0.2,0.6,0.0,-5.4,6.0,1.8,-1.8,-0.4,-2.6,1.4,6.0,0.4,-0.8,2.8,4.4,1.6,1.0,4.8]; C062 P3 terminal deltas [1.8,-0.2,0.8,1.6,5.4,-1.0,7.6,1.2,-0.8,5.0,-0.4,-0.8,7.8,-4.2,-3.0,1.4,2.4,2.4,4.0,-2.0]. [ref: C061 10ep]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73 coverage 8/10; P3 +1.94/+0.909/+0.74 coverage 16/20; 30ep: P0 +0.02/+0.268/-0.43 coverage 5/10, P3 +1.35/+0.346/+0.28 coverage 13/20. [ref: C061 10ep]
- H6-AR canonical readout: L2-normalised Mahalanobis, covs_inverted = inv(norm_cov(shrink_cov(covs, 3))); newest tasks have no forgetting term so negative newest-task deltas (P0 t9 -2.0, P3 t19 -2.6) are acquisition deficits. [ref: C061 10ep]
- Source facts: no H6-AR component bounds backbone parameter-space displacement; routed KD term is applied at constant relative strength from the first optimizer step of every LEBT-active task (bicyc_lebt._distill_routed:1206-1218). [ref: C061 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C015 parent mechanisms still active but not preventing cross-task interference: APG support-refresh prior with P_old mix weight 0.75 (support_installed=1 at all post-task-0 boundaries), amap_separability_apg exposure gate (sep_loss=0 on most boundaries), and affine support anchor in boundary refit (weight ~0.01-0.04) coexist with systematic negative dgap. [ref: C060 10ep]
- Note: exact activation counters of C059/C060 are in their evidence bundles (mechanism_diagnostics/diag_counts.json, c059_pgst / c060_view_matched_birth records); the postmortem data given to this task carries canonical matrices and gate verdicts only. [ref: C060 10ep]
- C061 RRB hypothesis (gating A_g in U_new:=U_old restores spectral reciprocity and reduces per-hop prototype misalignment and cross-task interference) is falsified at 10ep seed0: P3 d_F_last -1.29 (more forgetting than B0), P0 coverage 5/10, P3 coverage 13/20, with early P3 cohorts losing 2.4-7.8 pp. [ref: C061 10ep]
- C062 ACB hypothesis (unit-sphere class-centre scatter S_b^ang for U_old removes per-class radial norm heterogeneity and lifts coverage) is falsified at 10ep seed0 on P3: coverage 12/20 and d_F_last +0.01, with t13 -4.2, t14 -3.0, t19 -2.0 despite P0 9/10. [ref: C061 10ep]
- C061 reciprocal basis was installed at every LEBT boundary (U_new:=U_old, ca_new:=ca_old, P_A rebuilt in U_old) yet lowered P0/P3 aggregate deltas below the parent and broke P3 forgetting; activation of a spectral alignment does not imply retention benefit. [ref: C061 10ep]
- C062 angular U_old basis was active at every boundary (overlap < 1, P_D spectrum in [0.15,1]) yet P3 coverage fell 4 tasks below the parent; changing the D-side basis alone is not a cross-protocol fix. [ref: C061 10ep]
- C015 inherited APG support-refresh prior (P_old mix 0.75) and amap separability gate (sep_loss=0 on most boundaries) stayed active in both siblings without preventing the coverage failures. [ref: C061 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Keep the gate policy live: task.gates/stage_config.json matched v3_strict (10/30ep seed0; 200ep seeds [0,1]); single-seed 10ep/30ep results must never be described as cross-seed robustness. [ref: C060 10ep]
- Six positive aggregate deltas do not imply terminal coverage: C061 had +0.56/+0.113/+1.02 and +0.49/+0.265/-1.29 yet covered only 5/10 and 13/20 tasks; always read the per-task terminal delta vector before claiming a mechanism works. [ref: C061 10ep]
- Spatial alignment of the two LEBT routing bases (U_new:=U_old) is not a free improvement: the independent new-activity gate protects early cohorts, and forcing reciprocity cost 2.4-7.8 pp on P3 t0/t1/t5. [ref: C061 10ep]
- Dropping the radial component of the old-class basis (C062) trades P3 for P0 (P0 9/10, P3 12/20); protocol-generic fixes must not privilege one protocol's geometry. [ref: C061 10ep]
- The C016-C062 lineage has exhausted feature-space basis/mask/projector/readout-covariance edits; the untouched channels are parameter-space drift control (C063) and within-task temporal allocation of the stability anchor (C064). [ref: C061 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- If C061/C062 both fail 10ep coverage, is the failure driven by the same razor-thin margins (reshuffling) or by a systematic loss of taw (within-task accuracy) that would point to another channel? [ref: C060 10ep]
- What is the actual per-task backbone parameter drift in H6-AR, and does it compound across tasks / grow with epochs per task? [ref: C061 10ep]
- Is the LEBT-era peak deficit caused by the constant within-task KD/CE balance or by the absolute anchor dose? [ref: C061 10ep]
- Does bounding parameter drift (C063) or temporally separating the anchor (C064) move the terminal coverage of LEBT-era tasks above 80% at 10ep and 30ep under one shared configuration? [ref: C061 10ep]
- Which per-task margins are irreducible noise versus systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fail across all candidates? [ref: C061 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041). [ref: C054 10ep]
- Do not repeat QMC/transport moment closures or C_slow transport (C011, C016, C019, C021, C026, C028, C032, C033, C038, C039, C042, C043, C044, C048). [ref: C060 10ep]
- Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old. [ref: C061 10ep]
- Do not repeat the falsified spatial families (LEBT basis/mask edits, APG projector-basis/exposure edits, transport closure/covariance edits, readout precision edits) or boundary-adapter optimizer/momentum carry without a materially new mathematical object and distinguishing test. [ref: C061 10ep]
- Do not describe single-seed 10ep screening as cross-seed robustness; do not run seeds 2/3 or extra budgets; do not treat six positive deltas or module activation as coverage/mechanism success. [ref: C061 10ep]
- Do not add task-index/protocol-literal branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF, run Worker GPU training, or push Worker branches to GitHub. [ref: C061 10ep]

## Evidence index (knowledge_archive refs)
- C051 -> knowledge_archive/C051.md
- C052 -> knowledge_archive/C052.md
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