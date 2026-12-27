# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=70; latest=C070; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C063 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=25ec89a9a704 | 因果: Bounding the backbone's per-task parameter-space displacem | 干预: Backbone parameter optimization in bicyc_apg.train_backbone: a | 变化: Add L_DRA(theta) = (rho/2) ||theta - theta^(t)||
- C064 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8a7d44ee8efd | 因果: Allocating the stability anchor in time (half strength ear | 干预: Scalar weight of the existing routed KD term inside bicyc_lebt | 变化: kd_eff(e) = m(e) * [lam_bi*(L_new2old+L_old2new)
- C065 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a2b55c392c62 | 因果: Removing only the component of d(kd)/dz that opposes d(CE+ | 干预: Feature-level gradient direction of the routed KD term inside  | 变化: g_stab_i' = g_stab_i + c_i, m_i = 1[<g_stab_i,g_
- C066 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0165607eed31 | 因果: Replacing the exponential BatchNorm running-statistic esti | 干预: BatchNorm running-statistics estimator of the ResNet18 backbon | 变化: r_k = (1-m) r_{k-1} + m b_k (m=0.1, residual (1-
- C067 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=9c3ca4a67505 | 因果: Removing the teacher-side frame-offset component of the an | 干预: Evaluation of the frozen old_model inside bicyc_lebt._distill_ | 变化: z_old = f_{theta_prev}^{eval}(x) replaced by z_o
- C068 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c87b30de3ce2 | 因果: Replacing the default random initialization of the fresh c | 干预: Initialization of the fresh companion operators in bicyc_apg.A | 变化: D(z) = W2 GELU(W1 z) with random W1, W2 replaced
- C069 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C070 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C066] C066 BNC hypothesis (the exponential BatchNorm running-statistic estimator resets the shared eval-mode frame at every boundary, an
- [C066] C065 FGC hypothesis (the persistent LEBT-era acquisition deficit is caused by destructive per-sample gradient interference at the
- [C066] Do not repeat C066's student-side BatchNorm estimator change (cumulative running statistics): it collapsed both protocols catastro
- [C066] Do not repeat C065's per-sample gradient-conflict projection or C063/C064's parameter/dose anchors as coverage fixes; all kept six

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C066] How large is the measured teacher frame-offset (fatd_offset_norm_mean) on LEBT-active tasks, and does removing it shift the acquis
- [C066] How large is the initial companion-operator identity deviation (iwo_identity_deviation_mean) versus the default random init, and d
- [C066] Which per-task margins are irreducible single-seed noise versus systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fa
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C067 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for the failed sibling pair C067 (FATD, teacher train-mode frame re-parameterisation) and C068 (IWO, deterministic identity-structured companion warm start); both C015-parent, 10ep seed0 v3_strict, ALGORITHM_GATE_FAILED with valid canonical acc_tag matrices (not runtime crashes). C067 removed the train/eval BatchNorm frame-offset component from t"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C045 (bypass-detached D_g) 10ep: P0 +1.70/+0.526/+1.14 coverage 9/10; P3 +1.62/+0.956/-1.00 coverage 14/20. [ref: C054 10ep]
- C068 (IWO) 10ep seed0: P0.d_F_last not > 0 (-6.2800), P3.d_F_last not > 0 (-14.2200), coverage P0 7/10 < 8/10, coverage P3 9/20 < 16/20; gate verdict ALGORITHM_GATE_FAILED (sibling failure summary; the A_last/A_inc values are not in the provided task summary). [ref: C067 10ep]
- C015 parent 10ep seed0: P0 +1.44/+0.469/+1.73, coverage 8/10; P3 +1.94/+0.909/+0.74, coverage 16/20; C015 30ep seed0 FAILED: P0 +0.02/+0.268/-0.43, coverage 5/10; P3 +1.35/+0.346/+0.28, coverage 13/20. [ref: C067 10ep]
- Canonical H6-AR readout: run_h6_reset.patch_eval_official routes lebt_active eval to bicyc.Appr.eval; diff = F.normalize(features) - F.normalize(self.means) with covs_inverted = inv(norm_cov(shrink_cov(covs, 3))) computed once per task-end in train_loop; norm_cov is a correlation normalisation and shrink_cov(cov, 3) = cov + 3*mean(diag)*I + 1e-8 I. [ref: C067 10ep]
- Boundary adapter refit (_adapt_routed): MSE(A_g(z_old), z_new) + alpha*loss_ac + ridge-affine support anchor with weight n_centres/n_pairs (~0.01-0.04); the joint objective's cycle terms (lambda_cycle = 2.0) are dropped at the boundary refit; the state write is mu_new = mean(A_g(QMC cloud)), cov_new = cov(A_g(QMC cloud)). [ref: C067 10ep]
- Immutable dtaw/dgap decomposition (archives C058/C059/C064): 10ep P0 mean dtaw +2.35 vs dgap -0.91; 10ep P3 mean dtaw +3.98 vs dgap -2.04 (P3 t8 +13.6/-14.4, t19 +11.0/-13.6): H6-AR wins within-task but loses the cross-task decision competition. [ref: C067 10ep]
- The same thin cells fail under every C016-C068 mechanism: P0 t1 (0.0 tie)/t5/t7/t8/t9; P3 t5/t8/t11/t13/t14/t19. [ref: C067 10ep]
- C058 (OSCC) crashed deterministically (CANDIDATE_RUNTIME_ERROR): raw-coordinate cycle-closure penalty on Gaussian probes inflated scales (lebt_old_sig_trace 330,923.8 vs C015 761.9; Cholesky non-PD at t7); no canonical metrics exist (evidence_scope none_crashed). [ref: C067 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 9 [ref: C039 10ep]
- C067 FATD hypothesis (the persistent LEBT-era acquisition deficit is caused by the train/eval BatchNorm frame-offset component of the routed anchor z_old = old_model(images); re-expressing the same frozen teacher under the student's train-mode batch-statistic regime removes it and recovers acquisition without weakening retention) is falsified at 10ep seed0 ... [ref: C067 10ep]
- C068 IWO hypothesis (the random-direction amplification of the freshly initialised companion MLPs at task onset taxes acquisition; a deterministic identity-structured warm start removes it) is falsified at 10ep seed0 v3_strict: P0 d_F_last -6.28 and P3 d_F_last -14.22 (retention collapsed on both protocols), coverage 7/10 and 9/20. [ref: C067 10ep]
- The shared implicit assumption that the LEBT-era acquisition deficit is a pure anchor-error term removable without touching the retention balance is not supported: both C067 (frame-offset removal) and C068 (init transient removal) degraded P3/retention relative to the C015 parent. [ref: C067 10ep]
- C067 FATD was wired into every routed task by design (its telemetry contract requires fatd_calls > 0 with non-zero offset norm and restored BN state on every routed task) and ran to valid canonical matrices, yet P3 coverage fell to 10/20 and P3 d_F_last went negative: removing the frame-offset component did not lift the thin cells and hurt the P3 balance. ... [ref: C067 10ep]
- C068 IWO was wired on every task birth by design (identity-structured companion operators) and ran to valid canonical matrices, yet forgetting worsened catastrophically (P0 -6.28, P3 -14.22): the random companion init transient is not a removable acquisition tax. [ref: C067 10ep]
- The inherited C015 mechanisms (APG support-refresh prior, amap separability gate, affine support anchor weight ~0.01-0.04) stayed active in both siblings without preventing the coverage failures. [ref: C067 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Dropping the radial component of the old-class basis (C062) trades P3 for P0 (P0 9/10, P3 12/20); protocol-generic fixes must not privilege one protocol's geometry. [ref: C061 10ep]
- After C063-C068, every anchor-side, frame-side, init-side and gradient-direction channel is falsified; the canonical readout is L2-normalised and correlation-normalised (prototype directions are the consumed coordinate), and the only remaining un-intervened state-side object is the boundary transport write geometry itself (C069: centroid translation gauge ... [ref: C067 10ep]
- A deterministic runtime crash is not a falsified hypothesis (section 5B): C058's raw-norm cycle penalty failed by radial inflation (trace 435x, Cholesky non-PD), so the angular, exactly scale-free form (C070) is the legitimate root-cause-fixed re-run rather than a new dose of the same penalty. [ref: C067 10ep]
- Always read the per-task terminal delta vector and the dtaw/dgap decomposition, not only the six aggregate signed deltas (repeatedly six positive deltas coexist with coverage 6-7/10 and 13-15/20). [ref: C067 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Which per-task margins are irreducible single-seed noise versus systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fail across all candidates? [ref: C064 10ep]
- Does the scale-free angular cycle closure reduce the per-hop angular drift of transported prototype directions without reviving C058's radial inflation? (C070 h6_c070_gacc telemetry: gacc_calls, gacc_ang_before/after, gacc_probe_norm_ratio_before/after, gacc_old_trace_ratio_mean.) [ref: C067 10ep]
- Which per-task margins are irreducible single-seed noise vs systematic: why do the same tasks (P0 t5/t9, P3 t8/t13/t14/t19) fail across all candidates? [ref: C067 10ep]
- If both boundary-write candidates fail the 10ep coverage screen, is the remaining cross-task competition deficit driven by the feature-side geometry (backbone drift across tasks) rather than the stored-prototype state? [ref: C067 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C061's U_new:=U_old reciprocal routing basis or C062's unit-sphere class-centre scatter basis for U_old. [ref: C061 10ep]
- Do not repeat the exhausted families (LEBT basis/mask edits, APG projector/exposure edits, transport moment-closure/covariance edits, readout precision edits, boundary-adapter optimizer/momentum carry, affine anchor reparameterisations or dose/geometry, gradient-conflict projection, parameter anchors, epoch ramps, student BN estimator) without a materially ... [ref: C067 10ep]
- Do not revive C058's raw-coordinate cycle-closure penalty on Gaussian probes (radial inflation crash); the angular, exactly scale-free form (C070) is the only admissible re-visit. [ref: C067 10ep]
- Do not describe single-seed 10ep screening as cross-seed robustness; do not run seeds 2/3 or extra budgets; do not treat six positive deltas or module activation as coverage success. [ref: C067 10ep]
- Do not add task-index/protocol-literal branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF files, run Worker GPU training, or push Worker branches to GitHub. [ref: C067 10ep]

## Evidence index (knowledge_archive refs)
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
- C067 -> knowledge_archive/C067.md
- C068 -> knowledge_archive/C068.md