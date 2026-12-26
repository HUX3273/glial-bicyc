# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=62; latest=C062; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C055 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=10c5dc0b95cd | 因果: A unit-sphere trace-normalized rotation-equivariant covari | 干预: Backbone anti-collapse scalar alpha*loss_ac(features_cls, beta | 变化: loss_ac = -mean min(L_kk, beta) on raw Cholesky 
- C056 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=7218be86dade | 因果: Removing only the inner detach of L_cycle_new keeps forwar | 干预: Autograd connectivity of L_cycle_new in bicyc_lebt.Appr._disti | 变化: r_new = A_g(D_g(z_new)) - sg(z_new) instead of A
- C057 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=123d95c8bcf1 | 因果: Making the boundary A-map optimizer schedule horizon-relat | 干预: bicyc_lebt.Appr.get_adapter_optimizer schedule (MultiStepLR mi | 变化: M_p=(30,60,90) absolute -> M(n)=(int(0.3H),int(0
- C058 [stage10_failed|10ep:CANDIDATE_RUNTIME_ERROR] sha=b7739d2f85a8 | 因果: Adding a frozen-distiller cycle-closure penalty ||D_g(A_g( | 干预: Boundary-local adapter refit loss in bicyc_lebt.Appr._adapt_un | 变化: L_refit += (lambda_cycle/lambda_bi) * mean_{c, l
- C059 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=098e865b1b19 | 因果: Adding a gauge-free (translation-, rotation- and scale-inv | 干预: Boundary-local adapter refit loss only (bicyc_lebt.Appr._adapt | 变化: L_refit_new = L_refit_parent + w * ||G(Y) - G(M)
- C060 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=76967ced9bb5 | 因果: Estimating newborn prototypes at birth with the unflipped  | 干预: Newborn sufficient-statistic estimation at class birth in H6-A | 变化: mu_new_birth = mean(F0) instead of 0.5*(mean(F0)
- C061 [stage10_running|-] sha=58969ef08ad1 | 因果: A_g and D_g must be gated in the same consolidated old-spa | 干预: LEBTController.build() routing basis for the A-map: U_new (and | 变化: U_new := U_old => v_new = v_old, ca_new = ca_old
- C062 [stage10_running|-] sha=1bb6e9c46347 | 因果: Per-class norm heterogeneity (feature norms grow along the | 干预: DiscriminativeSpectralRouter.build_full_discriminative_basis c | 变化: S_b = (1/n) sum_c (mu_c - mu_bar)(mu_c - mu_bar)

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C060] C060 VMWB hypothesis ('replacing pooled unflipped+flipped newborn moments with view-matched mu* = mean(F0), cov* = 0.5*(Cov(F0)+Co
- [C060] C059 PGST hypothesis ('adding a gauge-free centred trace-normalised Gram shape penalty w=2.0 on A_map(old_means) during boundary r
- [C060] Do not repeat C059-style gauge-free Gram shape penalties on A_g(old_means) in boundary refit or C060-style newborn moment-estimato
- [C060] Do not repeat boundary adapter LR dose cuts (C057), raw cycle-closure penalties on stored Gaussian probes (C058), QMC pushforward

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C060] Does restoring A/D spectral reciprocity (C061: U_new := U_old, ca_new = ca_old, W_cyc_new = W_cyc) make the cycle A_g(D_g(x)) = x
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C060 10ep (ALGORITHM_GATE_FAILED)): "Task evolve_C061_01_6e01556d evolves from failed siblings C059 (PGST, sha 098e865b1b19) and C060 (VMWB, sha 76967ced9bb5), both children of C015 (7dfec3241f23), at the 10ep seed0 v3_strict screening stage against the matched official B0. C060 replaced the pooled two-view newborn moment estimator with the view-matched estimator mu* = mean(F0), cov* = 0.5*(Cov"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C059 (PGST, 098e865b1b19) 10ep seed0 result: ALGORITHM_GATE_FAILED with P0 d_A_last +1.23, d_A_inc +0.3643, d_F_last +1.34, coverage 6/10 (terminal [1.8, -0.4, 3.5, 1.2, 3.0, -0.9, 5.4, -0.3, 0.7, -1.7]) and P3 d_A_last +1.47, d_A_inc +0.6457, d_F_last -0.39, coverage 15/20 (terminal [0.4, 0.2, 0.6, 1.0, 4.2, -3.2, 8.0, 1.4, 1.6, 3.2, -3.4, 0.2, 8.8, -1.6, ... [ref: C060 10ep]
- C059 and C060 are ALGORITHM_GATE_FAILED (canonical acc_tag matrices exist, evidence bundles synced), not CANDIDATE_RUNTIME_ERROR; their hypotheses were tested on valid metrics. [ref: C060 10ep]
- Canonical decomposition from immutable acc_tag/acc_taw vs B0 seed0 (C058/C059 archives): 10ep P0 mean dtaw +2.35 (all 10 tasks positive) vs mean dgap -0.91; 10ep P3 mean dtaw +3.98 vs mean dgap -2.04 (P3 t8 dtaw +13.6 / dgap -14.4; t19 +11.0/-13.6); 30ep P3 early tasks t1..t5 dtaw [-0.2, 0.0, 2.2, -0.6, -0.6] but dgap [-3.2, -4.0, -2.4, -1.4, -1.0]. [ref: C060 10ep]
- Source facts (parent base d7dbe41f, / C015 7dfec3241f23): LEBTController.build() sets U_old from stored old class means via discriminative_old_basis(_centres, covs=_covs) (lebt_controller.py:829; whitened_centers_fisher with grad_z=None falls to scatter = zc^T zc / B at h6_invariant_ops.py:745); U_new, _ = self._hypergraph_basis(Z, self.k_act) ... [ref: C060 10ep]
- Canonical H6-AR readout is L2-normalised: run_h6_reset.py:432 passes --normalize; bicyc.py:168 is_normalization=bool(normalize); bicyc.py:699-700 diff = F.normalize(features) - F.normalize(self.means); run_h6_reset.patch_eval_official routes lebt_active eval to bicyc.Appr.eval (normalized Mahalanobis P_c = inv(norm_cov(shrink_cov(covs[c],3)))). [ref: C060 10ep]
- Live task.gates and stage_config.json confirm v3_strict (10/30ep seeds [0], 200ep seeds [0,1], coverage 8/10 P0 and 16/20 P3, frozen_base_hash 2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287); task.memory_freshness.stale=false and snapshot frontier sha256 a28f3bf1... matches live memory at claim. [ref: C060 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C059 PGST hypothesis ('adding a gauge-free centred trace-normalised Gram shape penalty w=2.0 on A_map(old_means) during boundary refit reduces off-support constellation warping and lifts coverage') is falsified at 10ep seed0 v3_strict: P3 d_F_last -0.39 (not > 0), coverage P0 6/10, P3 15/20. [ref: C060 10ep]
- Inherited falsifications confirmed: six positive aggregate deltas do not imply terminal coverage (C060 P3 has six positive deltas yet 14/20; C032/C038/C053/C054/C055 similarly); 10ep screening passes do not predict 30ep (C015 30ep P0 5/10, P3 13/20; C051 30ep 5/10, 13/20). [ref: C060 10ep]
- C060 VMWB (view-matched birth moments): according to its candidate design it computes unflipped mean mu0 = mean(F0) and average within-view covariance 0.5*(Cov(F0)+Cov(F1)) for every newborn class in create_distributions, with exact ANOVA diagnostics; its 10ep canonical result (six positive deltas, coverage 7/10 and 14/20) shows that whatever moment ... [ref: C060 10ep]
- C059 PGST (Gram shape penalty w=2.0 in boundary refit): the penalty is applied to the exact deployed boundary transport map on detached old means; its 10ep canonical result (P0 6/10, P3 15/20, P3 d_F_last -0.39) shows that regularising the relational shape of A_g(old_means) does not improve coverage. [ref: C060 10ep]
- C015 parent mechanisms still active but not preventing cross-task interference: APG support-refresh prior with P_old mix weight 0.75 (support_installed=1 at all post-task-0 boundaries), amap_separability_apg exposure gate (sep_loss=0 on most boundaries), and affine support anchor in boundary refit (weight ~0.01-0.04) coexist with systematic negative dgap. [ref: C060 10ep]
- Note: exact activation counters of C059/C060 are in their evidence bundles (mechanism_diagnostics/diag_counts.json, c059_pgst / c060_view_matched_birth records); the postmortem data given to this task carries canonical matrices and gate verdicts only. [ref: C060 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Source-level geometry audits are more productive than further dose/loss tuning: the LEBT pipeline gates A_g in an unsupervised hypergraph basis U_new while D_g is gated in the consolidated old-space discriminative basis U_old (C061), and builds U_old from raw Euclidean class-mean scatter while the canonical readout compares L2-normalised features and means ... [ref: C060 10ep]
- Coverage failures cluster on a small set of razor-thin tasks (P0 t1 0.0 tie, t5 -0.3, t7 +0.2, t8 +0.4, t9 -2.0; P3 t5 +0.2, t11 +0.4, t8/t13/t14/t19 negative); always inspect per-task terminal deltas and dgap decomposition, not only the six means. [ref: C060 10ep]
- Keep the gate policy live: task.gates/stage_config.json matched v3_strict (10/30ep seed0; 200ep seeds [0,1]); single-seed 10ep/30ep results must never be described as cross-seed robustness. [ref: C060 10ep]
- Engineering verification must stay decoupled from GPU training: server CPU tests in fresh precisely named remote dirs with base git archive + per-file SHA256 and full regression (95/95) are necessary but not Gate evidence. [ref: C060 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Quantitative ov_new distribution difference between P0 and P3. [ref: C010 design]
- Can any boundary-local perturbation keep the exact 10ep margin while systematically lifting the borderline tasks rather than reshuffling them? [ref: C056 10ep]
- What is the relative contribution to cross-task interference of (a) A/D routing-basis mismatch, (b) raw-vs-angular class-centre geometry, (c) prototype direction drift, (d) correlation precision anisotropy after norm_cov? [ref: C060 10ep]
- Why do C059/C060 keep aggregate deltas positive while coverage stays at 14-15/20 on P3 — which exact tasks fall below B0 and are they the same thin tasks (t5/t8/t11/t13/t14/t19)? [ref: C060 10ep]
- If C061/C062 both fail 10ep coverage, is the failure driven by the same razor-thin margins (reshuffling) or by a systematic loss of taw (within-task accuracy) that would point to another channel? [ref: C060 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat already-falsified old-space basis/mask edits (C007/C012 whitened Fisher, C017 basis inertia, C022 SNR mask, C049 FMRP Rayleigh rescoring, C050 D-map polarity swap, C010 ov_new attenuation) as if untried; C061 (A-map basis U_new) and C062 (unit-sphere class-centre scatter, exact per-class positive-scale invariance) are distinct objects and must ... [ref: C060 10ep]
- Do not repeat APG projector-basis/free-gain/frame-rotation/effective-rank edits (C008, C009, C013, C024, C040, C052), optimizer-state/momentum/curvature carry on boundary adapter (C005, C020, C025, C037, C044) or affine anchor reparameterizations / anchor dose & geometry variants (C001-C004, C029, C030, C045, C047, C051). [ref: C060 10ep]
- Do not interpret six positive aggregate deltas as terminal coverage, or module activation as mechanism benefit; do not describe single-seed 10/30ep results as cross-seed robustness; do not add task-index/protocol-literal/num_tasks branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF, run Worker GPU training or extra seeds, or push Worker ... [ref: C060 10ep]

## Evidence index (knowledge_archive refs)
- C049 -> knowledge_archive/C049.md
- C050 -> knowledge_archive/C050.md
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