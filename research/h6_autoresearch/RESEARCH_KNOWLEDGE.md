# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=72; latest=C072; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C065 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a2b55c392c62 | 因果: Removing only the component of d(kd)/dz that opposes d(CE+ | 干预: Feature-level gradient direction of the routed KD term inside  | 变化: g_stab_i' = g_stab_i + c_i, m_i = 1[<g_stab_i,g_
- C066 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0165607eed31 | 因果: Replacing the exponential BatchNorm running-statistic esti | 干预: BatchNorm running-statistics estimator of the ResNet18 backbon | 变化: r_k = (1-m) r_{k-1} + m b_k (m=0.1, residual (1-
- C067 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=9c3ca4a67505 | 因果: Removing the teacher-side frame-offset component of the an | 干预: Evaluation of the frozen old_model inside bicyc_lebt._distill_ | 变化: z_old = f_{theta_prev}^{eval}(x) replaced by z_o
- C068 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c87b30de3ce2 | 因果: Replacing the default random initialization of the fresh c | 干预: Initialization of the fresh companion operators in bicyc_apg.A | 变化: D(z) = W2 GELU(W1 z) with random W1, W2 replaced
- C069 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=891605f7965f | 因果: The cross-task competition deficit of the C015 lineage is  | 干预: Boundary state write in bicyc_lebt._adapt_routed: the stored o | 变化: mu_c^new = mean(A_g(X_c)) replaced by mean(A_g(X
- C070 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b57061efb2af | 因果: A scale-free angular cycle closure mean_c[1 - cos(D_g(A_g( | 干预: Boundary adapter refit objective in bicyc_lebt._adapt_routed:  | 变化: C058 raw residual ||D_g(A_g(u)) - u||^2 on Gauss
- C071 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C072 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C067] C067 FATD hypothesis (the persistent LEBT-era acquisition deficit is caused by the train/eval BatchNorm frame-offset component of
- [C067] C068 IWO hypothesis (the random-direction amplification of the freshly initialised companion MLPs at task onset taxes acquisition;
- [C067] Do not repeat C067's teacher train-mode BatchNorm frame re-parameterisation or C068's deterministic identity-structured companion
- [C067] Do not repeat the exhausted families (LEBT basis/mask edits, APG projector/exposure edits, transport moment-closure/covariance edi

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C067] Does the deployed boundary map A_g differ systematically from its own ridge-affine drift teacher on the stored old-class centres,
- [C067] Does the scale-free angular cycle closure reduce the per-hop angular drift of transported prototype directions without reviving C0
- [C067] Which per-task margins are irreducible single-seed noise vs systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fail a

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C069 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for the failed sibling pair C069 (TRD: boundary transport-write centroid translation gauge) and C070 (GACC: gauge-fixed angular cycle closure at the boundary A-refit); both C015-parent, 10ep seed0 v3_strict, ALGORITHM_GATE_FAILED with valid canonical matrices (not runtime crashes). C069 failed hard: P0 +0.92/+0.296/-1.98 coverage 5/10, P3 -0.20/-"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73, coverage 8/10; P3 +1.94/+0.909/+0.74, coverage 16/20; C015 30ep seed0 FAILED: P0 +0.02/+0.268/-0.43, coverage 5/10; P3 +1.35/+0.346/+0.28, coverage 13/20. [ref: C067 10ep]
- The same thin cells fail under every C016-C068 mechanism: P0 t1 (0.0 tie)/t5/t7/t8/t9; P3 t5/t8/t11/t13/t14/t19. [ref: C067 10ep]
- C058 (OSCC) crashed deterministically (CANDIDATE_RUNTIME_ERROR): raw-coordinate cycle-closure penalty on Gaussian probes inflated scales (lebt_old_sig_trace 330,923.8 vs C015 761.9; Cholesky non-PD at t7); no canonical metrics exist (evidence_scope none_crashed). [ref: C067 10ep]
- C069 10ep seed0 v3_strict: P0 d_A_last +0.92, d_A_inc +0.296, d_F_last -1.98, coverage 5/10; P3 d_A_last -0.20, d_A_inc -0.307, d_F_last -11.07, coverage 6/20; gate reasons include P0.d_F_last <= 0, P3 d_A_inc/d_A_last/d_F_last <= 0 and coverage shortfalls. [ref: C069 10ep]
- C070 10ep seed0 v3_strict: P0 +1.31/+0.421/+1.35 coverage 6/10; P3 +1.59/+0.785/+0.04 coverage 14/20; gate reasons are coverage only (all six signed deltas positive, P3 d_F_last only +0.04). [ref: C069 10ep]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73 coverage 8/10; P3 +1.94/+0.909/+0.74 coverage 16/20; terminal thin cells P0 t5 -0.3, t9 -2.0 and P3 t8 -0.8, t13 -2.0, t14 -2.4, t19 -2.6. [ref: C069 10ep]
- Canonical H6-AR readout is bicyc.Appr.eval on L2-normalised features and means with covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3)))) built once per task-end in train_loop; the LEBT raw readout (_evaluate_raw_gate) is not the canonical path. [ref: C069 10ep]
- C035/C036 10ep results equal the C015 parent vector [1.44, 0.47, 1.73, 1.94, 0.91, 0.74] bit-for-bit because they modified only the non-canonical raw readout buffer. [ref: C069 10ep]
- diag_counts emitted by the harness contains only the four keys {pgq, pgq_eval, lebt, apg}; activation_counts in H6_MECHANISM_EVIDENCE must be a subset of these keys (C040 resume lesson). [ref: C069 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]
- The inherited C015 mechanisms (APG support-refresh prior, amap separability gate, affine support anchor weight ~0.01-0.04) stayed active in both siblings without preventing the coverage failures. [ref: C067 10ep]
- C069 TRD hypothesis (the A_g-vs-affine-teacher centroid discrepancy is a pure per-hop additive translation bias removable by subtracting delta from the transport write) is falsified at 10ep seed0: P0 +0.92/+0.296/-1.98 cov 5/10, P3 -0.20/-0.307/-11.07 cov 6/20; the correction changed late cells massively (P0 t8/t9 +6.6/+6.5, P3 t18/t19 +21.0/+13.0) and ... [ref: C069 10ep]
- C070 GACC hypothesis (a scale-free angular cycle closure mean_c[1 - cos(D_g(A_g(mu_c)), mu_c)] at the boundary A-refit pins transported prototype directions and lifts the thin cells) is not supported at 10ep seed0: all six deltas positive but coverage 6/10 and 14/20 (P0 t1/t7/t5 and P3 t5/t11/t10/t19 degrade by 0.4-1.6 pp). [ref: C069 10ep]
- The shared implication that a boundary-write or boundary-refit constraint on the old-class support is the binding coverage lever for the C015 lineage is not supported: C058 (crash), C059 (Gram shape), C069 (translation) and C070 (angular cycle) all failed to hold coverage at the parent level. [ref: C069 10ep]
- C070 GACC was wired into every routed task's boundary refit with the frozen routed distiller and the lambda_cycle/lambda_bi dose and ran to valid canonical matrices, yet produced near-parent deltas with coverage 6/10 / 14/20: the angular closure did not convert into coverage. [ref: C069 10ep]
- C069 TRD was active on every routed boundary and strongly shifted prototype means, yet its net effect was harmful on P3 (d_F_last -11.07): the measured A_g-vs-teacher centroid discrepancy carries decision-relevant signal rather than a removable bias. [ref: C069 10ep]

## Cross-experiment lessons
- **R368 clean foundation:** QMC-GC + C003 class-centre discriminative LEBT basis + native H6 APG ON, registered as H6-AR. It is the clean source identity; do not silently substitute SGCP/ODGP/SBGCP/C019 trees or infer source identity from a PR title. Its 10ep signal was mixed: P0 A_last/A_inc/F_last deltas +1.330/+0.372/+1.290, coverage 8/10; P3 ... [ref: legacy baseline/R3xx synthesis]
- Always read the per-task terminal delta vector and the dtaw/dgap decomposition, not only the six aggregate signed deltas (repeatedly six positive deltas coexist with coverage 6-7/10 and 13-15/20). [ref: C067 10ep]
- A boundary-refit constraint that keeps all six aggregate deltas positive (C070) can still lose coverage (6/10, 14/20): with the parent at exactly 8/10 and 16/20, coverage is the binding gate and any +-1-2 pp shift on a thin cell decides it. [ref: C069 10ep]
- Readout-only candidates do not perturb the deterministic training trajectory; C035/C036 appeared to pass 10ep only because they were inert on the canonical readout (they modified _evaluate_raw_gate, not bicyc.Appr.eval). The canonical discriminant itself is still largely untested territory. [ref: C069 10ep]
- The Gaussian discriminant used by the canonical readout is the quadratic form d_c = (u-m_c)^T P_c (u-m_c) only: both the heteroscedastic normaliser log det C_c and the arbitrary additive origin of the L2 normalisation are unaddressed and each is a parameter-free, measurable, readout-only hypothesis. [ref: C069 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Are the stored class correlation determinants log det C_c systematically different between the newborn cohort and the transported old cohort, and does completing the discriminant (C071) change thin-cell decisions? [ref: C069 10ep]
- Does the stored prototype cloud carry a large common mean direction (mcc_center_rel close to 1) and is the resulting angular compression (pair cosine gap) the binding constraint on the thin cells (C072)? [ref: C069 10ep]
- Which per-task margins are irreducible single-seed noise versus systematic: why do P0 t5/t9 and P3 t8/t13/t14/t19 fail across all candidates? [ref: C069 10ep]
- If both readout completions fail, is the remaining cross-task competition deficit caused by prototype transport error (direction drift of the stored means) rather than by readout geometry or training dynamics? [ref: C069 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old. [ref: C061 10ep]
- Do not repeat C069 boundary transport-write centroid subtraction or C070 angular cycle closure / C058 raw-coordinate cycle penalty on the old-class support: both failed the 10ep coverage screen (C069 P0 5/10 P3 6/20, d_F_last -11.07 on P3; C070 6/10, 14/20). [ref: C069 10ep]
- Do not repeat readout metric-matrix edits (C046 precision trace equalisation, C054 tangent projection, C043 pooled correlation) or LEBT-raw-readout-only edits that never reach the canonical acc_tag path (C035/C036). [ref: C069 10ep]
- Do not treat six positive aggregate deltas as coverage success or module activation as benefit; always read the per-task terminal delta vector and the dtaw/dgap decomposition. [ref: C069 10ep]
- Do not describe single-seed 10ep screening as cross-seed robustness; do not run extra seeds, Worker GPU training, or push branches to GitHub; do not modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF files. [ref: C069 10ep]

## Evidence index (knowledge_archive refs)
- C059 -> knowledge_archive/C059.md
- C060 -> knowledge_archive/C060.md
- C061 -> knowledge_archive/C061.md
- C062 -> knowledge_archive/C062.md
- C063 -> knowledge_archive/C063.md
- C064 -> knowledge_archive/C064.md
- C065 -> knowledge_archive/C065.md
- C066 -> knowledge_archive/C066.md
- C067 -> knowledge_archive/C067.md
- C068 -> knowledge_archive/C068.md
- C069 -> knowledge_archive/C069.md
- C070 -> knowledge_archive/C070.md