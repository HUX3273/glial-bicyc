# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=50; latest=C050; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C043 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d79b64a78e74 | 因果: Pooling each transported old-class correlation halfway to  | 干预: Post-boundary rewrite of self.covs[:n_old] correlation shapes  | 变化: Sigma~_c=diag(s_c)[(1-rho)R_c+rho R_pool]diag(s_
- C044 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a91dcbaba189 | 因果: Within-boundary Polyak-Ruppert tail EMA of adapter paramet | 干预: Snapshot/update/install EMA of boundary-local adapter inside b | 变化: theta_bar_k=beta*theta_bar_{k-1}+(1-beta)*theta_
- C045 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c5e63369d135 | 因果: The non-parametric identity-bypass Jacobian term (I - P_D) | 干预: Autograd Jacobian of the new-to-old distillation transport map | 变化: D_g^bd(x)=sg(x)+(D(x)-sg(x))P_D: forward identic
- C046 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=52d1328fc20b | 因果: In dist_c = (u-m_c)^T P_c (u-m_c) on unit vectors, the ori | 干预: Eval-only rescaled precision matrices: at the end of post_trai | 变化: P'_c = (tau*/tau_c) P_c with tau_c = tr(P_c), ta
- C047 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6363456743f9 | 因果: Decompose the boundary feature change into a closed-form r | 干预: _distill_routed feature-facing L_new2old (the only LEBT term t | 变化: L_new2old_eff = MSE(D_g(z_new.detach()), z_old) 
- C048 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8e809b25315a | 因果: The exact optimum of the mean squared chordal distance on  | 干预: QMC prototype write in _adapt_unrouted_quadrature and _adapt_r | 变化: mu_new = (s/||s||) * ||mean_i Y_i|| with s = mea
- C049 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -
- C050 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C045] C045's hypothesis that removing the entire feature-gradient bypass would improve terminal coverage on both protocols is falsified
- [C045] C046's hypothesis that equalizing per-class precision traces would preserve terminal coverage is falsified on P0: coverage fell to
- [C045] Do not repeat C045's blanket removal of the (I-P_D) feature-gradient bypass without a replacement feature anchor; it produced P3 p
- [C045] Do not repeat C046's eval-only precision trace equalization on covs_inverted; it distorted P0 newborn basins.

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C045] Which component dominates the 30ep collapse: transported covariance drift, class-mean transport drift, adapter map error, backbone
- [C045] Can thin coverage be lifted while all six signed deltas stay positive on both protocols simultaneously, or are A_last/A_inc/F_last
- [C045] How large is the affine-explained fraction of the boundary feature change on real late tasks, and how large is the angular correct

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C047 10ep (ALGORITHM_GATE_FAILED)): "C047 (AFQC, sha 6363456743f9, evidence commit 6e7f05e4) failed 10ep with P0 coverage 8/10 (all six deltas positive on P0 but P3 d_F_last -3.83 and coverage 12/20 < 16/20). Its affine-quotient feature anchor freed global affine frame motion and drove large P3 late-task acquisition gains (t16-t19 terminal deltas +8.0, +9.4, +12.8, +9.2 relative to B0), but pos"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 基线 8d02c33f 的完整 discover 有 186 个测试，其中 test_h6_autoresearch_reliability.py 与 test_h6_ar_foundation.py 已存在 14 failures+1 error；两个候选均在排除这两个预先失败模块后的全部其余测试上保持通过，未新增失败。 [ref: C040 10ep]
- The canonical evaluator normalizes features and prototypes, so a stored prototype's radial scale is readout-null and its unit direction is the decision-relevant quantity. [ref: C045 10ep]
- AFQC's affine solve is exact at rho=0 for any linear frame motion (verified 1e-6) and D-parameter gradients are bit-identical to the parent (verified 1e-6); SFPC's direction is per-point radial-scale invariant and equal to the Euclidean direction when all radial scales are equal (verified 1e-5). [ref: C045 10ep]
- C047 (AFQC) and C048 (SFPC) both failed the formal 10ep v3_strict seed0 gate: C047 failed P3 d_F_last (-3.83) and P3 coverage (12/20 < 16/20); C048 failed five signed deltas and both coverages (6/10, 6/20). [ref: C047 10ep]
- C047's feature-side affine-frame relaxation produced very large positive P3 diagonal/peak acquisition gains (late tasks +8..+14 peak delta) but severe post-introduction forgetting, proving acquisition and retention decouple. [ref: C047 10ep]
- C015 (parent commit 7dfec324, whose src/approach matches this task's base c28212c7) passed 10ep (8/10, 16/20) and failed 30ep (P0 5/10 with d_F_last -0.43, P3 13/20). [ref: C047 10ep]
- Source audit on base c28212c7: LEBT D_g(x)=x+(D(x)-x)P_D is the only distillation term carrying backbone-feature gradient; P_D applies identity weight 1-M_D,j largest on low-M_D plastic modes. Also, active H6-AR build passes no grad_z to discriminative_old_basis, so build_full_discriminative_basis falls through to unwhitened S_b scatter eigenbasis and does ... [ref: C047 10ep]
- C049 (FMRP) and C050 (PSST) are implemented independently in separate worktrees from the same base, each with real src/approach changes, and each passed server CPU tests with SHA256-verified snapshots (C049 new 6/6 + regression 81/81; C050 new 8/8 + regression 81/81). [ref: C047 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]
- C046's eval-only precision trace equalization was active (applied events on both protocols) but ineffective on P0 coverage. [ref: C045 10ep]
- C015's APG support-refresh / P_old calibration was active (support_installed on all post-task-0 boundaries, non-degenerate pold weights) but did not prevent the 30ep coverage collapse or change the covariance trace trajectory. [ref: C045 10ep]
- C047's hypothesis that anchoring features to a closed-form affine frame map R(z_old) while D trains on detached features would preserve P3 retention is falsified at 10ep: P3 d_F_last fell to -3.83 and coverage to 12/20 despite large acquisition gains. [ref: C047 10ep]
- C048's hypothesis that replacing QMC prototype means by spherical Frechet directions (preserving norms/clouds/covariances) would improve cross-protocol retention is falsified at 10ep: coverage collapsed to 6/10 and 6/20 and d_F_last to -2.19 and -10.10. [ref: C047 10ep]
- The recurring assumption that aggregate six-positive or near-positive deltas imply terminal task coverage is again refuted by C047 (P0/P3 aggregate A_last/A_inc positive, P3 coverage 12/20) and C048's imbalanced gains/losses. [ref: C047 10ep]
- C047's AFQC feature anchor was active (high affine-explained shifts and large P3 feature gains) yet ineffective for retention: relaxing the coordinate anchor without re-aligning transport protection caused P3 excess forgetting. [ref: C047 10ep]
- C048's SFPC prototype write modification was active and bit-tested, yet distorted the Mahalanobis readout landscape enough to collapse coverage on both protocols. [ref: C047 10ep]
- C015's inherited whitened-Fisher label and C_slow-derived mask do not guarantee discriminative routing: on the active base path U_old is an S_b eigenbasis while ca_old follows raw C_slow. [ref: C047 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Do not trade retention blindly for acquisition: C045 and C047 both proved that removing or relaxing the coordinate anchor yields large peak gains but heavy P3 post-introduction forgetting; mechanisms must strengthen or reallocate the anchor rather than merely weaken it. [ref: C047 10ep]
- Verify the actual source call path before reasoning about a named mechanism: H6-AR's spectral_basis_mode label says whitened_centers_fisher, but the active build call path returns unwhitened S_b eigenvectors; mechanisms must be grounded in actual tensors. [ref: C047 10ep]
- Positive aggregate deltas and module activation counts are not terminal coverage: six positive aggregate deltas (C041, C042) or high peaks (C047) repeatedly coexist with failing per-task coverage. [ref: C047 10ep]
- Distinguish prototype/target geometry edits from routing allocation edits: C048 shows rewriting prototype directions can be catastrophic even when norms and covariances are preserved; C049 and C050 leave stored prototypes and covariance states untouched. [ref: C047 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Can routing-energy alignment (C049) or branch-polarity allocation (C050) lift thin terminal coverage without the P3 forgetting penalty of C045/C047? [ref: C047 10ep]
- At 30ep, does the C015 P0 collapse persist even when D protection follows Fisher Rayleigh quotients (C049) or core identity anchors (C050), indicating that prototype/covariance transport is the dominant 30ep bottleneck? [ref: C047 10ep]
- How do fmrp_md_l1 / FMRP route protected mass (C049) and PSST identity-gate trace fraction / feature-gradient norms (C050) relate to per-task forgetting and terminal coverage on P0 vs P3? [ref: C047 10ep]
- If both candidates fail for the same retention signature, should the next round isolate transport-map error on stored old support rather than feature- or mask-side objectives? [ref: C047 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C046's eval-only precision trace equalization on covs_inverted; it distorted P0 newborn basins. [ref: C045 10ep]
- Do not claim Gate success from unit tests, server CPU tests, preflight or submit; formal adjudication is Controller-owned. [ref: C045 10ep]
- Do not repeat C045's blanket removal of the identity bypass or C047's affine-target relaxation without a mechanism that explicitly preserves core coordinate anchoring. [ref: C047 10ep]
- Do not repeat C048's spherical Frechet prototype rewrite, C046's readout precision trace equalization, C043's correlation pooling or C016/C019/C021/C026 state-closure rewrites as prototype/readout fixes without a genuinely new mechanism. [ref: C047 10ep]
- Do not rely on the whitened_centers_fisher string label in logs as proof that whitened_centers_fisher_basis ran; inspect actual build_full_discriminative_basis dispatch. [ref: C047 10ep]
- Do not add task-index/protocol-specific rules, modify protected evaluator/B0/gates/identity_pins/stage_config, run extra seeds or budgets in Worker, or push branches to GitHub. [ref: C047 10ep]

## Evidence index (knowledge_archive refs)
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
- C039 -> knowledge_archive/C039.md
- C040 -> knowledge_archive/C040.md
- C041 -> knowledge_archive/C041.md
- C042 -> knowledge_archive/C042.md
- C043 -> knowledge_archive/C043.md
- C044 -> knowledge_archive/C044.md
- C045 -> knowledge_archive/C045.md
- C046 -> knowledge_archive/C046.md
- C047 -> knowledge_archive/C047.md
- C048 -> knowledge_archive/C048.md