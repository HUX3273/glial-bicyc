# H6 Research Knowledge (curated core — bounded summary)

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C038 10ep (ALGORITHM_GATE_FAILED)): "C038 passed all six 10ep signed deltas but failed P3 terminal coverage at 15/20, with a thin +0.10 d_F_last margin and interspersed old-task losses; its retained generic counters cannot establish RACE activation or a causal residual failure model. C015 remains the stronger parent and still fails 30ep coverage. C039 therefore changes a distinct state object:"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C037's immutable diag_counts contain only generic apg/lebt/pgq/pgq_eval counts, not candidate-specific curvature activation or effect records. [ref: C037 10ep]
- C015 passed 10ep with P0/P3 coverage 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.430, P0 coverage 5/10 and P3 coverage 13/20. [ref: C037 10ep]
- C026 mean closure, C016 scalar covariance gauge, C021 Jacobian covariance replacement, C028 inverse projection, C031 margin correction, C032 raw-moment synchronization and C033 C_slow transport each failed their strict coverage target. [ref: C037 10ep]
- Audited C015-base map_class computes Y=A_g(X) under no-grad and stores empirical Y mean/covariance; routed covs_raw receives unshrunk mapped covariance. [ref: C037 10ep]
- The current adapter is trained on current-task pairs old_model(images)->model(images), and run_h6_reset installs the official normalized-Mahalanobis evaluation path. [ref: C037 10ep]
- C038 10ep seed0 produced P0 deltas +1.160/+0.321325/+1.120 with 8/10 coverage and P3 deltas +1.420/+0.804494/+0.100 with 15/20 coverage; only P3 coverage failed v3_strict. [ref: C038 10ep]
- C038's immutable diag_counts contain generic apg/lebt/pgq/pgq_eval counters but no RACE-specific residual activation/effect records. [ref: C038 10ep]
- C015 passed 10ep with 8/10 and 16/20 coverage but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20. [ref: C038 10ep]
- C033 centre-Jacobian C_slow transport produced 10ep P0 coverage 8/10 and P3 14/20; P3 newest-task terminal delta was -3.8. [ref: C038 10ep]
- The current build blends prior C_slow with current normalized within-class scatter, while routed adaptation transports means/covs/covs_raw through the actual A_g before the next build. [ref: C038 10ep]
- The current source's QMC-GC map uses fixed Z, per-class safe Cholesky and A_g under no-grad; the official normalized-Mahalanobis readout is separately preserved by run_h6_reset. [ref: C038 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- ) [ref: C034 10ep]
- _ [ref: C034 10ep]
- + [ref: C035 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- The claim that identity-risk normalization of the A-map objective preserves C015's strict screen is falsified by C030's P3 d_F_last=-0.630 and reduced P0/P3 coverage. [ref: C036 30ep]
- C037's curvature-only optimizer continuity is sufficient for strict 10ep terminal coverage is rejected by P0 7/10, without claiming active curvature was verified. [ref: C037 10ep]
- Replacing QMC nonlinear means with A(mu) improves coverage is rejected by C026's 6/10 and 9/20. [ref: C037 10ep]
- Scalar birth-trace covariance correction is the binding retention lever is rejected for C016 by active non-unit gauges and P0/P3 coverage 7/10 and 12/20. [ref: C037 10ep]
- Local-Jacobian covariance substitution preserves old-class support is rejected by C021's early-task and F_last collapse. [ref: C037 10ep]
- A post-hoc Euclidean inverse-QMC projection improves the stability-plasticity tradeoff is rejected by C028's severe early-task losses and P3 coverage 8/20. [ref: C037 10ep]
- Positive aggregate signed deltas imply terminal task coverage is repeatedly falsified by C037, C031 and C032. [ref: C037 10ep]
- : [ref: C037 10ep]
- The specific C038 hypothesis that bounded target-residual mean/covariance augmentation is sufficient for strict 10ep coverage is rejected by P3 coverage 15/20, without claiming verified residual activation or rejecting every residual statistic. [ref: C038 10ep]
- C033's centre-Jacobian C_slow transport was sufficient to preserve C015 terminal coverage: rejected by P3 14/20 and newest-task loss, not a rejection of all covariant slow-state updates. [ref: C038 10ep]
- Six positive aggregate signed deltas imply terminal task coverage: falsified again by C038 and C033. [ref: C038 10ep]
- C015's 10ep pass is sufficient evidence of 30ep durability: falsified by its P0 sign flip and coverage collapse. [ref: C038 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Measure a candidate-specific residual and its actual state changes in retained JSONL before interpreting Gate outcomes. [ref: C037 10ep]
- Keep routed covs_raw semantics and official normalized-Mahalanobis evaluation unchanged so the intervention is attributable to state estimation. [ref: C037 10ep]
- Evaluate oldest-half and newest-task terminal deltas alongside all six canonical deltas; do not infer long-horizon success from 10ep. [ref: C037 10ep]
- Require candidate-specific serialized state/effect counters before assigning causal failure or benefit. [ref: C038 10ep]
- Separate full-support orientation transport from scalar-dose normalization when updating persistent routing covariance. [ref: C038 10ep]
- Do not replace Gaussian means/covariances with centre, tangent-Jacobian or scalar-gauge surrogates to repair routing history. [ref: C038 10ep]
- Inspect oldest/interspersed and newest terminal task deltas alongside all six canonical metrics at every budget. [ref: C038 10ep]
- Keep C015's training, QMC-GC, APG and official readout intact when testing a single LEBT state object. [ref: C038 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does residual closure improve old-task terminal coverage without suppressing newest-task acquisition? [ref: C037 10ep]
- Do residual correction norms and trace ratios remain bounded at 30ep and 200ep, and across both final seeds? [ref: C037 10ep]
- Can the intended residual statistics be retained completely in the existing pgq_s JSONL evidence path? [ref: C037 10ep]
- How large is the mixed-frame C_slow error on real P0/P3 boundaries, and is it a binding cause of terminal coverage loss? [ref: C038 10ep]
- Does full-support QMC orientation transport avoid C033's P3 newest-task and F_last costs once trace is normalized? [ref: C038 10ep]
- Do finite unit-trace C_slow updates improve oldest/interspersed terminal tasks at 30ep and on both 200ep seeds? [ref: C038 10ep]
- Will the retained evidence path preserve complete c039 records, unlike C033/C038's generic-only bundles? [ref: C038 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not replace QMC means with A(mu), covariance with local Jacobians, or covariance shells as C026/C021/C016 did. [ref: C037 10ep]
- Do not infer activation or scientific benefit from generic counters, config flags, CPU tests or six positive aggregate deltas alone. [ref: C037 10ep]
- Do not add replay, future/held-out information, task-index/protocol-specific rules, new losses, readout changes, extra seeds or protected-file modifications. [ref: C037 10ep]
- Do not repeat C038 residual mean/covariance augmentation or infer its activation from generic counters. [ref: C038 10ep]
- Do not repeat C033 centre-Jacobian C_slow transport or an unnormalized scalar-dose variant. [ref: C038 10ep]
- Do not repeat C016 scalar covariance gauges, C021 tangent covariance replacement, C026 mean closure or C032 raw-moment synchronization. [ref: C038 10ep]
- Do not repeat C007/C012/C017 basis changes or C022 SNR mask reweighting as a new candidate. [ref: C038 10ep]
- Do not introduce task IDs, protocol-specific parameters, replay, future information, extra seeds, readout changes or protected-file edits. [ref: C038 10ep]

## Evidence index (knowledge_archive refs)
- C027 -> knowledge_archive/C027.md
- C028 -> knowledge_archive/C028.md
- C029 -> knowledge_archive/C029.md
- C030 -> knowledge_archive/C030.md
- C031 -> knowledge_archive/C031.md
- C032 -> knowledge_archive/C032.md
- C033 -> knowledge_archive/C033.md
- C034 -> knowledge_archive/C034.md
- C035 -> knowledge_archive/C035.md
- C036 -> knowledge_archive/C036.md
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
