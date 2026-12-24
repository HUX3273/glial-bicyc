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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C028 10ep (ALGORITHM_GATE_FAILED)): "C028 failed the official 10ep seed0 screen: P0 signed deltas were +1.850/+0.609262/-0.170 with coverage 8/10, while P3 were -1.940/-1.754930/-11.560 with coverage 8/20. Immutable terminal matrices show an age-structured failure rather than a global plasticity deficit: P3 tasks 0, 9 and 10 were -17.8, -15.0 and -13.8 points relative to B0, whereas tasks 18/19"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C027 evidence commit 8d65be4e3b8a6b0b874e23f5cd467fe3da8657dd contains raw matrices and source snapshots but only generic mechanism diag_counts; inner-gradient and per-mode residual effects are not directly auditable from that bundle. [ref: C027 10ep]
- The real C015 transport path is _adapt_routed -> QuadratureState.map_class -> empirical mean/torch.cov state writes; QMC-GC regenerates X from the stored Gaussian and maps Y=A_g(X). [ref: C027 10ep]
- The parent old-cycle geometry is measured through U_old and W_cyc on D_g(A_g(z_old))-z_old; C028 uses the same basis and weights on old-class QMC support. [ref: C027 10ep]
- Protocol SHA256, all 35 snapshot manifest files, four core memory hashes and history_ref matched; the isolated worktree was clean and had no algorithm-scope diff from C015. [ref: C027 10ep]
- Seven payload hashes matched on an independent server copy based on C015 7dfec3241f237c271ae61f773497d01d52c36b6f; C028 8/8, C015 9/9 and R341 9/9 CPU tests passed, totaling 26/26. [ref: C027 10ep]
- C028 failed P0 d_F_last and all three P3 signed deltas, with terminal coverage P0 8/10 and P3 8/20 at 10ep seed0. [ref: C028 10ep]
- C028 P3 terminal losses were concentrated on many early/intermediate tasks while tasks 18/19 improved strongly; newest-task gains did not prevent broad retention loss. [ref: C028 10ep]
- The C028 evidence commit d6221c7178002250af8afe126fd100c7c189ecd5 contains raw matrices and generic diag_counts but no per-class inverse-projection residual/acceptance records. [ref: C028 10ep]
- In the C015 parent, direct A supervision is F.mse_loss(z_new_hat,z_new.detach()) in _distill_routed and F.mse_loss(z_old_to_new,z_new) in _adapt_routed; raw z_new_hat also feeds cycle/pair geometry and QMC transport. [ref: C028 10ep]
- The normalized readout maps x to x/||x||, making positive radial rescaling of an A output invisible to classification. [ref: C028 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- C009 的 h6_apg_separability 门控路径已激活，但未改善 P0 30ep 终端覆盖，就候选卡目标而言是 active but ineffective。 [ref: C009 30ep]
- The assumption that two-sided cycle gradients necessarily reduce inverse inconsistency remains unverified rather than validated because the required residual and gradient telemetry were not retained in the immutable bundle. [ref: C027 10ep]
- A newest-task improvement alone cannot establish a better stability-plasticity tradeoff: C027 improved P3 task19 while losing four covered tasks relative to C015. [ref: C027 10ep]
- C027 changed official outcomes through the real routed cycle source path, but its specific two-sided training graph was ineffective for the strict objective; direct inner-gradient activation magnitude is not available in the bundle. [ref: C027 10ep]
- C018 APG K transport, C023 activity reset and C024 current-subspace release were separately active but did not recover strict coverage, so C028 does not add another APG-state intervention. [ref: C027 10ep]
- C028's specific frozen-D, actual-residual-accepted one-step QMC inverse projection is sufficient to improve strict 10ep retention is falsified by P3 d_F_last=-11.560 and coverage 8/20, together with negative P0 d_F_last. [ref: C028 10ep]
- The expectation that improving late-task acquisition can compensate for old-support degradation is falsified by C028's strong tasks 18/19 alongside severe P3 A_last, A_inc, F_last and coverage failures. [ref: C028 10ep]
- C028 changed official outcomes through the candidate source path, but its intended residual-reduction mechanism cannot be graded from the immutable generic counters; the specific implementation is rejected without claiming that residual reduction was measured. [ref: C028 10ep]
- C027 and C028 both demonstrated that strong newest-task acquisition can coexist with early-task retention loss; neither supplies a sufficient stability-plasticity mechanism. [ref: C028 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- A numerical projection should be judged by actual nonlinear residual decrease, not only a linearised Gauss-Newton step. [ref: C027 10ep]
- Unit tests and positive aggregate deltas do not replace independent terminal coverage or Controller Gate adjudication. [ref: C027 10ep]
- A Gate failure description is not a causal explanation; C028's raw task-age pattern, not the Gate text alone, motivates the old-support/readout failure model. [ref: C028 10ep]
- Mechanism-specific telemetry must enter immutable evidence; generic apg/lebt/pgq line counts cannot establish residual reduction or correction magnitude. [ref: C028 10ep]
- D-guided post-hoc cloud correction, C027 cycle-gradient restoration and C026 centre closure are distinct failed implementations and should not be collapsed into one generic transport conclusion. [ref: C028 10ep]
- The A-map objective itself remains a separate source-level lever: normalized readout geometry and raw-coordinate regression are not equivalent. [ref: C028 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does improved A/D inverse consistency recover strict terminal coverage without sacrificing A_inc or newest-task acquisition? [ref: C026 10ep]
- Do accepted residual reductions improve readout-relevant mean/covariance transport, or can Euclidean inverse consistency still move class decisions adversely? [ref: C027 10ep]
- Does any 10ep benefit survive C015's known 30ep coverage collapse and two-seed 200ep evaluation? [ref: C027 10ep]
- Did C028 actually reduce routed inverse residuals, and if so why did that Euclidean correction damage readout-relevant old-class decisions? [ref: C028 10ep]
- Does removing radial A-map regression gradients reduce accumulated angular old-centre drift without weakening optimization conditioning or newest-task acquisition? [ref: C028 10ep]
- Will any C029 10ep benefit survive C015's known 30ep coverage failure and the two-seed 200ep gate? [ref: C028 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not carry full A-map momentum uniformly (C005/C020). [ref: C025 design]
- Do not add backbone cycle gradients, new loss weights, task-index/protocol-specific logic, replay, future information, unauthorized seeds or evaluator/B0 changes. [ref: C027 10ep]
- Do not claim mechanism activation from a config flag or generic pgq counts; require actual per-class residual and acceptance records. [ref: C027 10ep]
- Do not repeat C028 frozen-D QMC inverse projection, C027 two-sided adapter cycle gradients or C026 A(mu) centre closure as a new candidate. [ref: C028 10ep]
- Do not repeat the closed covariance replacements/gauges, momentum carries, APG-state/projector interventions or LEBT mask reweightings as a coverage fix. [ref: C028 10ep]
- Do not infer mechanism activation from a config flag or generic diag_counts, and do not treat six positive aggregate deltas as sufficient without terminal coverage. [ref: C028 10ep]
- Do not add task-index/protocol-specific rules, replay, future information, new loss coefficients, unauthorized seeds or evaluator/B0/Gate changes. [ref: C028 10ep]

## Evidence index (knowledge_archive refs)
- C017 -> knowledge_archive/C017.md
- C018 -> knowledge_archive/C018.md
- C019 -> knowledge_archive/C019.md
- C020 -> knowledge_archive/C020.md
- C021 -> knowledge_archive/C021.md
- C022 -> knowledge_archive/C022.md
- C023 -> knowledge_archive/C023.md
- C024 -> knowledge_archive/C024.md
- C025 -> knowledge_archive/C025.md
- C026 -> knowledge_archive/C026.md
- C027 -> knowledge_archive/C027.md
- C028 -> knowledge_archive/C028.md
