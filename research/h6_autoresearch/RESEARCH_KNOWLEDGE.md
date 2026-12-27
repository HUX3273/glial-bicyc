# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=76; latest=C076; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C069 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=891605f7965f | 因果: The cross-task competition deficit of the C015 lineage is  | 干预: Boundary state write in bicyc_lebt._adapt_routed: the stored o | 变化: mu_c^new = mean(A_g(X_c)) replaced by mean(A_g(X
- C070 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b57061efb2af | 因果: A scale-free angular cycle closure mean_c[1 - cos(D_g(A_g( | 干预: Boundary adapter refit objective in bicyc_lebt._adapt_routed:  | 变化: C058 raw residual ||D_g(A_g(u)) - u||^2 on Gauss
- C071 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6588746eee75 | 因果: Completing the discriminant with b_c = log det C_c = -log  | 干预: Canonical normalized Mahalanobis readout score in bicyc.Appr.e | 变化: s_c(u) = (u-m_c)^T P_c (u-m_c) + log det C_c = d
- C072 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d7d403bd03bb | 因果: Subtracting the stored-prototype centroid from both query  | 干预: Canonical normalized Mahalanobis readout in bicyc.Appr.eval (b | 变化: u'(z) = normalize(z - c_t), m'_c = normalize(mu_
- C073 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0139ce87b95e | 因果: Fitting the deployed boundary adapter on the clean view of | 干预: Boundary adapter refit pair source in bicyc_lebt._adapt_routed | 变化: A* = argmin_A E_{x~D_aug}||A(f_old(x))-f_new(x)|
- C074 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=3e2b536147e6 | 因果: Scoring each query by the mean of the parent quadratic for | 干预: Canonical readout query scoring in bicyc.Appr.eval (bayes bran | 变化: s_c(x) = d_c(u_+)  ->  0.5*[d_c(u_+) + d_c(u_-)]
- C075 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -
- C076 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C071] C071 LVC hypothesis (adding the exact heteroscedastic Gaussian normaliser b_c = log det C_c = -log det P_c restores the Bayes rule
- [C071] C072 MCC hypothesis (subtracting the stored-prototype centroid from queries and prototypes removes the common-mode angular compres
- [C071] Do not repeat C071 log-volume readout completion (mean-centred b_c = log det C_c = -log det P_c additive bias) or C072 prototype-c
- [C071] Do not add per-class additive readout biases derived from stored correlation determinants without direct measurement of changed de

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C071] Is prototype transport error (direction drift of the stored means) the remaining driver of dgap < 0 and the razor-thin cells? (C07
- [C071] Does the query/prototype view-convention mismatch (pooled two-view prototypes mu_pool = mu0 - d/2 vs single-view queries) matter a
- [C071] Why do the same razor-thin cells fail across all candidates (P0 t5/t9, P3 t8/t13/t14/t19)?

[frontier compacted; see mechanism_fingerprints.json]
<!-- CURRENT_RESEARCH_FRONTIER_END -->

> **Researcher anti-anchoring notice (2026-12-27):** This file is a lossy, curated index of prior observations, not a complete map of H6's design space and not a direction-setting authority. Form hypotheses from the current task observations and actual H6 source before reading the frontier's recommendations. Treat each “open/unresolved/remaining” item as a sourced hypothesis, not an exhaustive list. Apply `do_not_repeat` to the exact tested intervention unless stronger evidence justifies a family-wide exclusion. A single 10ep Gate failure rejects that candidate for promotion under that screen; it does not automatically falsify every mechanism in its family or prove long-horizon behavior. Always verify provenance, parent/code identity, protocol, budget, seed, and raw evidence for claims that determine the next direction.



Layer-1 summary only. Full candidate postmortems and unvalidated design
records live in `knowledge_archive/<cid>.md` (read selectively on demand);
direction briefs in `directions/`. Raw matrices live on `autoresearch-evidence`.
Provenance: [ref: Cxxx <stage>] are Worker postmortem reports linked to archived
evidence (attributed research reports to re-check, not Controller-invented theories);
[ref: legacy ...] are curated historical priors. Controller only archives/indexes.
Budget target: 12000 chars. Current file exceeds target; Controller should compact
the snapshot without dropping the anti-anchoring notice, current frontier,
provenance, or exact-variant failure boundaries.

## Current C015-lineage diagnostic hypothesis (not an established global bottleneck)
Project goal constraint (fixed governance, not a direction mandate): jointly improve A_last/A_inc
with >=80% per-task terminal coverage (P0 >= 8/10, P3 >= 16/20) and long-horizon stability.
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C071 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for the failed sibling pair C071 (LVC: log-volume completion of the canonical normalized Mahalanobis readout) and C072 (MCC: prototype-centroid mean-centred cosine readout); both C015-parent, 10ep seed0 v3_strict, ALGORITHM_GATE_FAILED with valid canonical matrices (not runtime crashes). C071 added the exact heteroscedastic Gaussian normaliser b_"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C071 LVC 10ep seed0 v3_strict ALGORITHM_GATE_FAILED (valid canonical matrices, not a crash): P0 A_last 5.57 vs B0 17.53 (d -11.96), A_inc -24.52, F_last +10.03, coverage 0/10; P3 A_last 4.21 vs 7.42 (d -3.21), A_inc -11.55, F_last +7.97, coverage 3/20; every P0 terminal cell negative (-3.7 to -19.5). [ref: C071 10ep]
- C072 MCC 10ep seed0 v3_strict ALGORITHM_GATE_FAILED: P0 +1.02/+0.468/-0.20 cov 7/10 (terminal deficits t2 -1.7, t4 -1.0, t5 -0.1); P3 +1.68/+1.16/-0.91 cov 15/20 (deficits t0 -0.2, t5 -1.4, t11 -0.2, t13 -1.2, t19 -3.2). [ref: C071 10ep]
- Canonical H6-AR readout is bicyc.Appr.eval (patch_eval_official routes LEBT-active stages): u = normalize(features), m_c = normalize(mean_c), P_c = inv(norm_cov(sym(shrink_cov(Sigma_c, 3)))), argmin over all classes; readout-only edits leave the training trajectory bit-identical (C071/C072 both). [ref: C071 10ep]
- The mean-centred per-class log-volume bias b_c = log det C_c = -log det P_c varies by O(10) across classes (cohort-structured between transported old and raw newborn covariances) and dominates the quadratic readout distances when added (C071): the readout decision market is exquisitely sensitive to additive per-class terms, and the omitted normaliser is not ... [ref: C071 10ep]
- Source fact (base a54895bb): bicyc.Appr.create_distributions builds the stored class prototypes with transforms = val_loader.dataset.transform (clean ToTensor+Normalize) applied to the task's TRAIN images, pooling f(x) and f(flip(x)); the boundary adapter refit (bicyc_lebt._adapt_routed after LEBT onset, _adapt_unrouted_quadrature before onset, and ... [ref: C071 10ep]
- Source fact: the trained state (means/covs/covs_raw) and every eval query live in the clean (val/test) view; the stored covariance trace grows ~1.09-1.10x per LEBT hop (C069 archive) and the C015 lineage shows dtaw > 0 with dgap < 0 (cross-task competition deficit on the thin cells P0 t5/t9 and P3 t8/t13/t14/t19). [ref: C071 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 9 [ref: C039 10ep]
- C069 TRD was active on every routed boundary and strongly shifted prototype means, yet its net effect was harmful on P3 (d_F_last -11.07): the measured A_g-vs-teacher centroid discrepancy carries decision-relevant signal rather than a removable bias. [ref: C069 10ep]
- C071 LVC hypothesis (adding the exact heteroscedastic Gaussian normaliser b_c = log det C_c = -log det P_c restores the Bayes rule on the stored statistics and lifts cross-task competition) is falsified at 10ep seed0 v3_strict: P0 coverage 0/10 with A_last 5.57 vs B0 17.53; P3 coverage 3/20, A_last 4.21 vs 7.42; every P0 terminal cell negative. [ref: C071 10ep]
- C072 MCC hypothesis (subtracting the stored-prototype centroid from queries and prototypes removes the common-mode angular compression and lifts the thin cells) is falsified at 10ep seed0 v3_strict: coverage 7/10 (P0) and 15/20 (P3) with d_F_last -0.20 / -0.91, one cell short on each protocol. [ref: C071 10ep]
- The shared implicit assumption (held by C069-C072) that the canonical readout discriminant can be completed or remapped with stored statistics alone is not supported: both readout-only completions failed, and the exact Gaussian completion is strongly harmful. [ref: C071 10ep]
- C071 LVC was actively installed on the canonical path (bicyc.Appr.eval bayes branch, installed in post_train_process from covs_inverted) and strongly changed decisions, but in the wrong direction - an active mechanism that degraded every metric. [ref: C071 10ep]
- C072 MCC was active on the canonical path (centring both queries and prototypes) and shifted decisions, yet only reshuffled thin-cell margins without lifting coverage. [ref: C071 10ep]
- The inherited C015 mechanisms (APG support-refresh prior, amap separability gate, affine support anchor ~0.01-0.04, C015 pold calibration) stayed active in both siblings without preventing the coverage shortfalls. [ref: C071 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Always read the per-task terminal delta vector and the dtaw/dgap decomposition, not only the six aggregate signed deltas (repeatedly six positive deltas coexist with coverage 6-7/10 and 13-15/20). [ref: C067 10ep]
- The canonical readout is not a homoscedastic Gaussian model on the stored statistics: exact Bayes completion is empirically catastrophic; the parent's unnormalised quadratic form is better calibrated than its 'exact' completion. [ref: C071 10ep]
- C073 (boundary-refit covariate-view) and C074 (query/prototype two-view convention) are two hypotheses already allocated for screening, not an exhaustive list of remaining mechanisms and not privileged recommendations for subsequent rounds. Their 10ep outcomes must be read before any conclusion; other H6-internal explanations remain open if supported by fresh source-level reasoning. [ref: C071 10ep; pending C073/C074]
- Engineering: local integration tests need torchmetrics (installed 1.9.0 locally); on the server jittor_env, tests importing PIL need LD_LIBRARY_PATH=$CONDA/lib and older test modules need PYTHONPATH=src; the single remaining regression failure (test_h6_ar_foundation foundation config equality) is pre-existing on the pristine base (whitened_centers_fisher vs ... [ref: C071 10ep]

## Open questions (non-exhaustive; do not treat as a direction menu)
- Which coupled state/update processes explain loss of protocol invariance as boundary count, local optimization horizon, state-transport composition and task granularity change? [ref: legacy R3xx synthesis]
- Which mechanisms jointly preserve acquisition, retention and terminal task coverage at long budgets, rather than trading one aggregate metric for another? [ref: legacy R3xx synthesis]
- Which observed diagnostics are causal or predictive across budgets: per-task acc_tag/acc_taw, dtaw/dgap, A-map support displacement, Gaussian state drift, gradient alignment, feature-frame drift, optimizer state and APG exposure? Their causal status remains open unless directly tested.
- C073 tests a specific boundary-refit covariate-view hypothesis; C074 tests a specific query/prototype two-view convention hypothesis. They are in-progress candidate intents, not the only remaining explanations. [ref: C071 10ep; pending C073/C074]
- Why do some terminal tasks remain below B0 across the C015 lineage, and does the same pattern persist on a different verified H6 research foundation? [ref: C063-C072]
- Which readout, state-transport, representation-learning, optimization, or mechanism-interaction explanations survive direct source-level and task-matrix tests? This space is intentionally open; no family is presumed viable or exhausted.

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not describe single-seed 10ep screening as cross-seed robustness; do not run extra seeds, Worker GPU training, or push branches to GitHub; do not modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF files. [ref: C069 10ep]
- Do not repeat C071 log-volume readout completion (mean-centred b_c = log det C_c = -log det P_c additive bias) or C072 prototype-centroid centring; both failed 10ep seed0 v3_strict. [ref: C071 10ep]
- Do not add per-class additive readout biases derived from stored correlation determinants without direct measurement of changed decisions; the O(10) determinant spread can flip every cell. [ref: C071 10ep]
- Exact-variant exclusions (not family-wide bans): do not repeat C057's tested LR-dose schedule; C059's tested prototype-constellation Gram-shape penalty; C060's tested newborn-moment view swap; C069's tested boundary-write centroid-offset subtraction; C070's tested frozen-distiller angular cycle-closure objective; C071's additive log-volume readout correction; or C072's prototype-centroid readout centring, unless a new mathematical mechanism and a discriminating falsifier are supplied. These single implementations/10ep screens do not establish that all A-map, transport, basis, APG, covariance, readout, optimizer, or gradient-interaction mechanisms are exhausted. For C058, preserve the separate runtime-crash rule: the crashed raw-coordinate cycle closure was not performance-falsified; any revisit must solve its scale/positive-definiteness root cause rather than repeat the unstable raw penalty. [ref: C057-C072]

## Evidence index (knowledge_archive refs)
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
- C071 -> knowledge_archive/C071.md
- C072 -> knowledge_archive/C072.md