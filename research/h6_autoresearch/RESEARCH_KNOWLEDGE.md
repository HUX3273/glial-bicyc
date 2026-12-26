# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=60; latest=C060; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C053 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=3d290c178ebc | 因果: Feeding the CE head radially equalised features (cosine cl | 干预: CE criterion input geometry on the LEBT-routed path (criterion | 变化: f~_i = (r_bar/r_i) f_i with r_bar = mean_j ||f_j
- C054 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b7cf3414f9ed | 因果: Tangent-projecting the stored covariance at the class mean | 干预: Readout state only: self.covs_inverted rebuilt from Pi Sigma P | 变化: Sigma~_c = Pi_c Sigma_c Pi_c with Pi_c = I - u_c
- C055 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=10c5dc0b95cd | 因果: A unit-sphere trace-normalized rotation-equivariant covari | 干预: Backbone anti-collapse scalar alpha*loss_ac(features_cls, beta | 变化: loss_ac = -mean min(L_kk, beta) on raw Cholesky 
- C056 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=7218be86dade | 因果: Removing only the inner detach of L_cycle_new keeps forwar | 干预: Autograd connectivity of L_cycle_new in bicyc_lebt.Appr._disti | 变化: r_new = A_g(D_g(z_new)) - sg(z_new) instead of A
- C057 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=123d95c8bcf1 | 因果: Making the boundary A-map optimizer schedule horizon-relat | 干预: bicyc_lebt.Appr.get_adapter_optimizer schedule (MultiStepLR mi | 变化: M_p=(30,60,90) absolute -> M(n)=(int(0.3H),int(0
- C058 [stage10_failed|10ep:CANDIDATE_RUNTIME_ERROR] sha=b7739d2f85a8 | 因果: Adding a frozen-distiller cycle-closure penalty ||D_g(A_g( | 干预: Boundary-local adapter refit loss in bicyc_lebt.Appr._adapt_un | 变化: L_refit += (lambda_cycle/lambda_bi) * mean_{c, l
- C059 [stage10_running|-] sha=098e865b1b19 | 因果: Adding a gauge-free (translation-, rotation- and scale-inv | 干预: Boundary-local adapter refit loss only (bicyc_lebt.Appr._adapt | 变化: L_refit_new = L_refit_parent + w * ||G(Y) - G(M)
- C060 [stage10_running|-] sha=76967ced9bb5 | 因果: Estimating newborn prototypes at birth with the unflipped  | 干预: Newborn sufficient-statistic estimation at class birth in H6-A | 变化: mu_new_birth = mean(F0) instead of 0.5*(mean(F0)

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C058] C057 HRS hypothesis ('boundary refit is over-driven at 10/30ep by non-horizon-relative milestones so cutting its integrated LR 3.3
- [C058] C058 OSCC hypothesis ('adding frozen-D cycle-closure ||D_g(A_g(u))-u||^2 with weight lambda_cycle/lambda_bi on stored Gaussian pro
- [C058] Do not repeat C057-style horizon-relative or otherwise reduced boundary adapter LR dose (cutting integrated LR at 10/30ep collapse
- [C058] Do not repeat C058-style unnormalized raw-feature cycle-closure penalties ||D_g(A(u)) - u||^2 on stored Gaussian probes (caused 43

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C058] Does reducing off-support prototype constellation shape distortion (C059 PGST) actually reduce canonical dgap (cross-task tag-taw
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C058 10ep (CANDIDATE_RUNTIME_ERROR)): "Task evolve_C059_01_0ad8ebff evolves from failed siblings C057 (HRS, sha 123d95c8bcf1, parent C015 7dfec3241f23) and C058 (OSCC, sha b7739d2f85a8, parent C015) at stage 10ep (seed0, v3_strict, matched official B0). C057 failed ALGORITHM_GATE_FAILED catastrophically: P0 d_A_last +0.13, d_A_inc -0.5522, d_F_last -1.23, coverage 5/10; P3 d_A_last -1.29, d_A_inc"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C045 (bypass-detached D_g) 10ep: P0 +1.70/+0.526/+1.14 coverage 9/10; P3 +1.62/+0.956/-1.00 coverage 14/20. [ref: C054 10ep]
- Canonical acc_tag readout identity verified in source: run_h6_reset.patch_eval_official (lines 81-101) routes lebt_active evaluations to super(bicyc_lebt.Appr, self).eval which via MRO resolves to bicyc.Appr.eval (lines 681-714): L2-normalized chord diff, P_c = inv(norm_cov(shrink_cov(self.covs[c],3))), argmin distance. Hence C035 (class_ca_states) and C036 ... [ref: C058 10ep]
- New canonical decomposition from immutable acc_tag and acc_taw files vs B0 seed0 (b0_10ep.json / b0_30ep.json): 10ep P0 mean dtaw=+2.35 (10/10 tasks positive) and mean dgap=-0.91; 10ep P3 mean dtaw=+3.98 and mean dgap=-2.04 (t8 dtaw +13.6 / dgap -14.4 / dtag -0.8; t19 +11.0 / -13.6 / -2.6). 30ep P3 early tasks t1..t5 have dtaw [-0.2,0.0,2.2,-0.6,-0.6] but ... [ref: C058 10ep]
- Source-verified newborn prototype pooling (bicyc.py:549-594, never modified by C001-C058 per AST diff touch map): create_distributions uses val_loader.dataset.transform (val_dset and tst_dset both built with tst_transform in data_loader.py:351-352, no flip transform), stacks f(images) and f(torch.flip(images,dims=(3,))) into 2n rows and takes ... [ref: C058 10ep]
- Memory snapshot and live policy consistency: snapshot ms_3c5db4b701a5ee6c passed all four memory_hashes SHA256 checks and task.memory_freshness.stale == false with frontier sha256 3b76c898... matching live RESEARCH_KNOWLEDGE.md at claim check. Live task.gates and stage_config.json match prompt's v3_strict summary (10/30ep seeds [0], 200ep seeds [0,1], ... [ref: C058 10ep]
- C015 APG/separability telemetry from server apg_s0.jsonl: use_amap_separability_apg exposure_gain equaled exactly 1.0 (sep_loss 0.0) on 6/9 P0 boundaries (t1-t6) and 13/19 P3 boundaries, and on other boundaries stayed in [0.9205, 0.9882]; P_old uses ~0.75 weight in _current_operator with apg_old_mix=0.75 while P_APG has effective blend weight ... [ref: C058 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- The recurring assumption that any verified, active single-term perturbation on the C015 lineage preserves its 10ep coverage margin (8/10, 16/20) is falsified again by both C055 and C056. [ref: C056 10ep]
- C057 HRS: MultiStepLR milestones verifiably changed ((1,3,4) at 10ep) and boundary updates executed every step, yet the resulting smaller, annealed boundary updates were strongly harmful to cross-task prototype separation rather than beneficial. [ref: C058 10ep]
- C058 OSCC: c058_support_cycle records show calls/steps executed and cycle_res_final consistently below cycle_res_warm on every completed boundary (penalty gradient genuinely active and optimizing its target), yet it failed to stabilize transported state and produced scale blow-up and crash — textbook proof that 'target loss decreased' != 'mechanism ... [ref: C058 10ep]
- C015 amap separability exposure gain (use_amap_separability_apg): flag enabled and code path runs at every boundary, but sep_loss is exactly 0 (gain=1.0) on 13/19 P3 boundaries and 6/9 P0 boundaries and <=0.08 loss otherwise (gain >= 0.92), so its effective modulation of proj is tiny most of the time (amap_separability_loss reuses pre-transport sw and ... [ref: C058 10ep]
- C015 APG support-refresh prior and P_old: active with support_installed=1 at all post-task-0 boundaries (C015 task_end free_gain_removed_total reaches 7.34 on P0 10ep and 18.13 on P3 10ep), and P_old has 0.75 mix weight, yet they coexist with systematic negative dgap (cross-task interference) and 30ep coverage collapse — active protection is not preventing ... [ref: C058 10ep]
- Parent affine support center anchor in boundary refit (_h6_affine_support_teacher, active on H6-AR with weight n_old/n_pairs): active on every refit step, but weight ~0.01-0.04 anchors point positions toward a current-pair ridge teacher without controlling relational prototype constellation shape or birth view-pooling bias. [ref: C058 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Active mechanism != effective mechanism: verify both activation counters and terminal coverage [ref: C039 10ep]
- Statistical estimators at state birth must match the distribution consumed at inference: pooling augmented/flipped views into one Gaussian when evaluation is single-view injects an exact ANOVA between-group variance term alpha_n*d*d^T and mean bias -d/2. Birth moments are algorithm state, not just a readout detail. [ref: C058 10ep]
- Verify the production readout call chain before designing or claiming readout mechanisms: run_h6_reset.patch_eval_official bypasses _evaluate_raw_gate on lebt_active stages and uses OfficialAppr.eval with self.means and self.covs_inverted. C035/C036's 10ep inertness was a direct consequence of editing unused state paths. [ref: C058 10ep]
- Keep Worker unit tests decoupled from private test-harness assumptions (no __new__ fixtures missing real __init__ buffers, no re-backward through freed graphs, no zero weight into builders that reject zero weight) and verify the complete payload SHA256 manifest on an independent base tree on server CPU. [ref: C058 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Does view-matched newborn moment initialization (C060 VMWB) measurably improve canonical dgap relative to pooled birth, and does its cohort telemetry show that flip asymmetry norm ||d|| / between_var_frac varies systematically across task cohorts or budgets (10 vs 30ep)? [ref: C058 10ep]
- Why does P3 30ep produce strong positive terminal gains on late tasks t13..t19 (+5.8..+8.2) while early tasks t1..t5 erode specifically through cross-task gap dgap (-1.0..-4.0) with non-negative dtaw? Does old-cohort precision anisotropy make early prototypes absorb late-task features? [ref: C058 10ep]
- Which H6-internal mechanism lifts BOTH LEBT-era acquisition (diag margins) and terminal coverage simultaneously at 30ep/200ep without touching the repeatedly falsified QMC closure, loss_ac, cycle-gradient connectivity or readout precision write families? [ref: C058 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041). [ref: C054 10ep]
- Do not repeat LEBT mask/profile/basis polarity edits (C010, C012, C017, C022, C049, C050), APG projector-basis/free-gain/frame-rotation/effective-rank edits (C008, C009, C013, C024, C040, C052), optimizer-state/momentum/curvature carry on boundary adapter (C005, C020, C025, C037, C044) or affine anchor reparameterizations / anchor dose & geometry variants ... [ref: C058 10ep]
- Do not edit only state variables not consumed by canonical OfficialAppr.eval (covs_inverted_readout, class_ca_states, _official_history) and claim a readout mechanism; always verify patch_eval_official path first. [ref: C058 10ep]
- Do not interpret six positive aggregate deltas as terminal coverage or module activation as mechanism benefit; do not describe single-seed 10/30ep results as cross-seed robustness; do not add task-index/protocol-literal/num_tasks branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF, run Worker GPU training or extra seeds, or push Worker ... [ref: C058 10ep]

## Evidence index (knowledge_archive refs)
- C047 -> knowledge_archive/C047.md
- C048 -> knowledge_archive/C048.md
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