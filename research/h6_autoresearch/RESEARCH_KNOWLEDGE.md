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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C037 10ep (ALGORITHM_GATE_FAILED)): "C037 passed all six 10ep signed deltas but failed P0 coverage 7/10, worsening five P0 and thirteen P3 terminal tasks versus C015; generic retained counters cannot prove curvature activation. C015's distributed 30ep retention loss remains the stronger parent problem. C038 therefore preserves QMC-GC support and tests bounded residual closure rather than anothe"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- Read-only immutable-evidence diffs show C036 and C015 acc_tag matrices are byte-identical for P0 and P3 at both 10ep and 30ep. [ref: C036 30ep]
- C036 immutable diag_counts contain only generic apg/lebt/pgq/pgq_eval counters, so candidate-specific gauge activation cannot be established from the retained bundle. [ref: C036 30ep]
- The C036 source gauge scales only eval-time inverse covariances and leaves training, transport, and stored moments unchanged. [ref: C036 30ep]
- Current C015-base adaptation constructs a fresh SGD optimizer and MultiStepLR in both routed and unrouted routes, with momentum=0.9, weight_decay=5e-4, and no second-moment state. [ref: C036 30ep]
- C020 cosine-gated momentum carry and C025 support-projected momentum carry failed strict 10ep coverage; C030 identity-risk normalization also reduced coverage and damaged older P3 tasks. [ref: C036 30ep]
- C037 10ep P0 signed deltas were +1.20 A_last, +0.396599 A_inc, +1.60 F_last with coverage 7/10; P3 were +1.65/+0.839430/+0.58 with coverage 16/20. [ref: C037 10ep]
- C037's immutable diag_counts contain only generic apg/lebt/pgq/pgq_eval counts, not candidate-specific curvature activation or effect records. [ref: C037 10ep]
- C015 passed 10ep with P0/P3 coverage 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.430, P0 coverage 5/10 and P3 coverage 13/20. [ref: C037 10ep]
- C026 mean closure, C016 scalar covariance gauge, C021 Jacobian covariance replacement, C028 inverse projection, C031 margin correction, C032 raw-moment synchronization and C033 C_slow transport each failed their strict coverage target. [ref: C037 10ep]
- Audited C015-base map_class computes Y=A_g(X) under no-grad and stores empirical Y mean/covariance; routed covs_raw receives unshrunk mapped covariance. [ref: C037 10ep]
- The current adapter is trained on current-task pairs old_model(images)->model(images), and run_h6_reset installs the official normalized-Mahalanobis evaluation path. [ref: C037 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 7 [ref: C034 10ep]
- ) [ref: C034 10ep]
- _ [ref: C034 10ep]
- + [ref: C035 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- The specific claim that C036's clamped per-class self-distance gauge would improve terminal retention is falsified in effect: all archived C036 task accuracies equal C015 at 10ep and 30ep. [ref: C036 30ep]
- The assumption that implementing a per-class inverse-covariance gauge necessarily changes Mahalanobis decisions is falsified by the identical P0/P3 matrices; this does not settle whether self-distance miscalibration is a binding upstream cause. [ref: C036 30ep]
- The claim that full, cosine-gated, or support-projected momentum continuity is sufficient for strict terminal coverage is falsified by C005/C020/C025, without rejecting direction-free optimizer-state continuity. [ref: C036 30ep]
- The claim that identity-risk normalization of the A-map objective preserves C015's strict screen is falsified by C030's P3 d_F_last=-0.630 and reduced P0/P3 coverage. [ref: C036 30ep]
- C037's curvature-only optimizer continuity is sufficient for strict 10ep terminal coverage is rejected by P0 7/10, without claiming active curvature was verified. [ref: C037 10ep]
- Replacing QMC nonlinear means with A(mu) improves coverage is rejected by C026's 6/10 and 9/20. [ref: C037 10ep]
- Scalar birth-trace covariance correction is the binding retention lever is rejected for C016 by active non-unit gauges and P0/P3 coverage 7/10 and 12/20. [ref: C037 10ep]
- Local-Jacobian covariance substitution preserves old-class support is rejected by C021's early-task and F_last collapse. [ref: C037 10ep]
- A post-hoc Euclidean inverse-QMC projection improves the stability-plasticity tradeoff is rejected by C028's severe early-task losses and P3 coverage 8/20. [ref: C037 10ep]
- Positive aggregate signed deltas imply terminal task coverage is repeatedly falsified by C037, C031 and C032. [ref: C037 10ep]
- : [ref: C037 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Preserve parent SGD exactly under uniform second moments and bound coordinate amplification so a new preconditioner does not become an uncontrolled global dose change. [ref: C036 30ep]
- Evaluate oldest-half and per-task terminal deltas alongside all six canonical deltas because late-task acquisition can conceal early-task damage. [ref: C036 30ep]
- Preserve QMC-GC's mapped support instead of substituting centre, tangent-Jacobian or shell covariance surrogates. [ref: C037 10ep]
- Measure a candidate-specific residual and its actual state changes in retained JSONL before interpreting Gate outcomes. [ref: C037 10ep]
- Separate residual mean correction from residual covariance augmentation and prove bounded mean movement, PSD and trace conservation. [ref: C037 10ep]
- Keep routed covs_raw semantics and official normalized-Mahalanobis evaluation unchanged so the intervention is attributable to state estimation. [ref: C037 10ep]
- Evaluate oldest-half and newest-task terminal deltas alongside all six canonical deltas; do not infer long-horizon success from 10ep. [ref: C037 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does support-weighted transport meet the strict 10ep/30ep/200ep coverage gates? [ref: C025 design]
- Can bounded second-moment continuity improve oldest-task retention at 30ep and 200ep without reducing newest-task acquisition or A_inc? [ref: C036 30ep]
- Is the final raw-adapter residual against current new-backbone targets a useful proxy for old-class Gaussian transport error? [ref: C037 10ep]
- Do post-onset residuals have nonzero means and sufficient anisotropy to change stored states materially? [ref: C037 10ep]
- Does residual closure improve old-task terminal coverage without suppressing newest-task acquisition? [ref: C037 10ep]
- Do residual correction norms and trace ratios remain bounded at 30ep and 200ep, and across both final seeds? [ref: C037 10ep]
- Can the intended residual statistics be retained completely in the existing pgq_s JSONL evidence path? [ref: C037 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat scalar QMC covariance gauges, affine-anchor variants, or APG weight tweaks as a substitute for testing the new second-moment mechanism. [ref: C036 30ep]
- Do not use task IDs, protocol-specific parameters, future data, replay, fixed-epoch candidate rules, or changes to B0, canonical evaluation, Gate, or protected tools. [ref: C036 30ep]
- Do not repeat C037 curvature-only optimizer carry or C005/C020/C025 momentum continuity as a new candidate. [ref: C037 10ep]
- Do not replace QMC means with A(mu), covariance with local Jacobians, or covariance shells as C026/C021/C016 did. [ref: C037 10ep]
- Do not repeat C028 Euclidean inverse-QMC projection, C031 margin correction, C032 pre-onset raw-moment synchronization or C033 C_slow transport. [ref: C037 10ep]
- Do not infer activation or scientific benefit from generic counters, config flags, CPU tests or six positive aggregate deltas alone. [ref: C037 10ep]
- Do not add replay, future/held-out information, task-index/protocol-specific rules, new losses, readout changes, extra seeds or protected-file modifications. [ref: C037 10ep]

## Evidence index (knowledge_archive refs)
- C026 -> knowledge_archive/C026.md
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
