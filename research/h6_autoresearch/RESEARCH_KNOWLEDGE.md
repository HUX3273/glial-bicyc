# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=106; latest=C106; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C099 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6a7d402fc618 | 因果: Norm-preserving minimum-norm convex combination (two-objec | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook on features  | 变化: g_in -> g_in - g_c - g_k + g_new; if <g_c,g_k><0
- C100 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dba21753357e | 因果: Replacing the paired MSE anchor by the permutation-invaria | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = mean_{b,s}(D_g(z_new)-z_old)^2 -> (1
- C101 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=08d06ee8c598 | 因果: Scoring the L2-normalised pooled raw two-view query featur | 干预: bicyc.Appr.eval bayes-branch query scoring (canonical acc_tag  | 变化: s_c(x)=0.5[q_c(u_+)+q_c(u_-)] -> s_c(x)=q_c(norm
- C102 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=33db17df462f | 因果: Measuring the same paired residual in the Mahalanobis metr | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = (1/(B S)) sum_b r_b^T I r_b -> (1/(B
- C103 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=af0f3e6c171b | 因果: protecting the readout's old-class argmin decision structu | 干预: the default anchor branch of bicyc_lebt.Appr._distill_routed ( | 变化: L_new2old: mean_b ||D_g(z_new_b) - z_old_b||^2 -
- C104 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=71740bf94f3d | 因果: a plasticity regularizer computed on a filtered proxy view | 干预: the anti-collapse call site of bicyc_apg.Appr.train_backbone ( | 变化: ac: loss_ac(P z, beta) -> loss_ac(z, beta); the 
- C105 [stage10_running|-] sha=0a13211ab497 | 因果: rebuilding the new-space basis U_new (with M_A, P_A, W_cyc | 干预: LEBTController new-space A-router state (U_new, ca_new, ov_new | 变化: U_new, P_A: HypergraphBasis(Z_pre = f_old(D_t), 
- C106 [stage10_running|-] sha=dc3cbc1edcab | 因果: pooling both sides of every boundary-refit pair over the t | 干预: the per-batch paired feature construction inside bicyc_lebt.Ap | 变化: (z_old, z_new) = (f_old(x), f_t(x)) -> (0.5(f_ol

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C104] C103 DMA hypothesis that protecting the readout's old-class argmin decision structure (decision-margin anchor with margin 0.05, no
- [C104] C104 UAC hypothesis is NOT falsified by its 10ep outcome and must not be listed as refuted: all six signed deltas are positive (P0
- [C104] Do not re-submit C103's decision-margin anchor or tune its margin / mix it with the coordinate anchor: it failed 10ep with d_F_las
- [C104] Do not describe C104 as an algorithmically falsified design: it failed only the P3 coverage count (15/20) with all six deltas posi

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C104] Is the C104 routed-vs-unrouted collapse gap positive on real batches, and does the C104 relocation close one P3 terminal cell at 3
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C104 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C104 (UAC unrouted anti-collapse, sha 71740bf9) and sibling C103 (DMA decision-margin anchor, sha af0f3e6c), both on parent C074 (3e2b5361) / base e30d8bdc. Neither candidate crashed (no CANDIDATE_RUNTIME_ERROR); both are 10ep seed0 v3_strict algorithmic gate failures. C104 failed only on coverage P3 seed0 15/20 < 16/20 whil"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C091 FSOR 10ep seed0 (sha dfd61c3e5a77): P0 +1.930/+0.805/+1.530, coverage 9/10; P3 +1.070/+0.686/+0.060, coverage 14/20; gate fail only on P3 coverage. [ref: C092 10ep]
- C104 UAC (sha 71740bf9) 10ep seed0 result: P0 d_A_last +1.950, d_A_inc +0.762, d_F_last +1.780, coverage 8/10; P3 d_A_last +1.730, d_A_inc +0.964, d_F_last +0.500, coverage 15/20; gate verdict ALGORITHM_GATE_FAILED on the single reason 'coverage P3 seed0 15/20 < 16/20 (80%)'. [ref: C104 10ep]
- C103 DMA (sha af0f3e6c) 10ep seed0 result: P0 d_A_last +1.35, d_A_inc +0.71, d_F_last -1.33, coverage 6/10; P3 d_A_last +2.16, d_A_inc +1.01, d_F_last -3.15, coverage 12/20; the decision-margin anchor loses retention strongly on both protocols. [ref: C104 10ep]
- Recent 10ep coverage pattern: many candidates (C090, C094-C098, C085, C104) reach P0 8/10 or 9/10 and P3 14-15/20 with all six signed deltas positive; the binding constraint is the 16/20 P3 terminal coverage count, whose failures concentrate on P3 t5/t8/t13/t14/t19 (P0 t5/t9). [ref: C104 10ep]
- Source fact: LEBTController.build() runs in pre_train_process (old model on the new task's data) and builds U_new = hypergraph_basis(Z_pre, k_act=8), M_A = 0.15 + 0.85 ca_new, P_A = U_new diag(M_A) U_new^T; the boundary transport (bicyc_lebt._adapt_routed: refit then QMC-GC push-forward through ctl.wrap(adapter, 'A')) runs after the backbone trained on the ... [ref: C104 10ep]
- Source fact: every stored prototype mean/covariance is built by create_distributions from the pooled two-view features f(x) and f(flip(x)); the boundary refit pairs in _adapt_routed / _adapt_unrouted_quadrature and the paired ridge-affine teacher in _h6_affine_support_teacher use single-view pairs (f_old(x), f_t(x)). [ref: C104 10ep]
- Source fact: the terminal acc_tag row for t>=5 is computed by bicyc_lebt.Appr._evaluate_raw_gate (raw-feature Mahalanobis with covs_inverted = inv(norm_cov(shrink_cov(cov, 3)))), and class_ca_states stays all-zero so the Ca gate is 1.0 in H6-AR. [ref: C104 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- < [ref: C094 10ep]
- C103 DMA hypothesis that protecting the readout's old-class argmin decision structure (decision-margin anchor with margin 0.05, normalised scores) is the minimal sufficient KD invariant and frees acquisition budget is refuted at 10ep seed0: P0 d_F_last -1.33 and P3 d_F_last -3.15 with coverage 6/10 and 12/20, so at this dose the coordinate anchor is ... [ref: C104 10ep]
- C104 UAC hypothesis is NOT falsified by its 10ep outcome and must not be listed as refuted: all six signed deltas are positive (P0 +1.95/+0.76/+1.78; P3 +1.73/+0.96/+0.50) and P0 coverage is 8/10; the screen failed only on the P3 coverage count 15/20 (one task short). Its unresolved mechanism question (whether the routed-vs-unrouted collapse gap is positive ... [ref: C104 10ep]
- Prior boundary-refit mechanism family outcomes retained as negative evidence: C030 identity-normalised A regression (failed 10ep), C037 A-map curvature continuity (failed 10ep), C057 horizon-relative adapter-refit milestones (failed 10ep), C068 companion identity init (failed 10ep), C058 crashed / C070 angular cycle closure (failed 10ep), C090 support-SNR ... [ref: C104 10ep]
- C103 DMA was active (decision-margin hinge computed on every LEBT batch) yet harmed retention: the scale-invariant decision target is weaker than the coordinate anchor in directions the readout's Mahalanobis geometry still relies on. [ref: C104 10ep]
- C104 UAC was active and improved all six aggregate deltas on both protocols, yet did not lift the P3 coverage count above 15/20; one P3 terminal cell stayed below the matched B0 row. [ref: C104 10ep]
- The inherited C074 stack (QMC-GC quadrature state, whitened-centers-fisher LEBT basis, APG support refresh + separability exposure gate, TTFC readout) stayed active in both failed candidates without preventing the P3 coverage shortfall. [ref: C104 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- When a gradient-direction correction (C099 Pareto) fails, verify its premise against the candidate's own telemetry before building on it; the conflict premise was false (positive mean cosine), so the merge acted as a near-identity rescaling. [ref: C101 30ep]
- The boundary transport is governed by state built before the task that produced the frame change: build() freezes P_A in the pre-training frame while the transport runs post-training; checking every state object's construction time against its consumption time is a productive source of mechanism hypotheses on this stack. [ref: C104 10ep]
- The prototype estimator's view convention (two-view pooled) and the boundary refit's covariate functional (single-view) differ; the same 'estimator/functional mismatch' pattern that motivated C074 on the readout side exists on the transport side. [ref: C104 10ep]
- Keep the single-seed 10ep evidence boundary explicit: C104's positive deltas and 15/20 coverage do not establish long-horizon merit, and C074's history (10ep pass, 30ep/200ep fail) warns against reading screens as confirmation. [ref: C104 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Is the C104 routed-vs-unrouted collapse gap positive on real batches, and does the C104 relocation close one P3 terminal cell at 30ep where it missed by one task at 10ep? [ref: C104 10ep]
- Does the single-view vs two-view functional mismatch in the boundary refit matter at all (is c106_view_gap_new materially nonzero and does pooling change the transported means/covariances enough to move terminal accuracy)? [ref: C104 10ep]
- Do the two boundary-side mechanisms act on separable error sources (transport subspace placement vs transport regression estimator) and can they be tested independently before any combination? [ref: C104 10ep]
- Is the P3 16/20 coverage barrier a per-task Pareto criterion that can be cleared only by mechanisms that lift multiple fragile cells at once, given that single-cell aggregate gains up to +1.9 pp did not clear it in C104? [ref: C104 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not treat six positive aggregate signed deltas, active counters or nonzero auxiliary losses as coverage or gate success. [ref: C100 10ep]
- Do not re-submit the earlier boundary-refit / A-map family without a materially new mechanism: C030 (identity-normalised A regression), C037 (curvature continuity), C057 (milestone schedule), C068 (companion identity init), C058/C070 (support cycle closure), C073 (clean-view refit), C090 (support SNR penalty). [ref: C104 10ep]
- Do not re-submit the readout-side and anchor-metric edits already rejected (C046, C053, C054, C071, C072, C094-C098, C100-C102) as coverage fixes. [ref: C104 10ep]
- Do not tune floor_A, k_act, ca_width, the refit epoch count or the loss weights after a gate failure; both candidates are frozen-constant mechanisms and their falsifiers are stated before any formal run. [ref: C104 10ep]
- Do not treat six positive aggregate signed deltas, active counters or non-zero telemetry as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed 10ep screen. [ref: C104 10ep]

## Evidence index (knowledge_archive refs)
- C093 -> knowledge_archive/C093.md
- C094 -> knowledge_archive/C094.md
- C095 -> knowledge_archive/C095.md
- C096 -> knowledge_archive/C096.md
- C097 -> knowledge_archive/C097.md
- C098 -> knowledge_archive/C098.md
- C099 -> knowledge_archive/C099.md
- C100 -> knowledge_archive/C100.md
- C101 -> knowledge_archive/C101.md
- C102 -> knowledge_archive/C102.md
- C103 -> knowledge_archive/C103.md
- C104 -> knowledge_archive/C104.md