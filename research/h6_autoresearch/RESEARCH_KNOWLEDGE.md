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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C027 10ep (ALGORITHM_GATE_FAILED)): "C027's adapter-only two-sided cycle graph failed the official 10ep seed0 screen: P0 signed deltas were +1.320/+0.665210/+1.160 with coverage 8/10, while P3 was +0.700/+0.720532/-1.070 with coverage 12/20. Raw terminal matrices show that P3 newest task19 improved to +3.2 while eight early/intermediate tasks were negative, so a pure plasticity deficit does not"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 13/20, leaving long-horizon retention unresolved. [ref: C026 10ep]
- In the actual parent source, stop(D(z_new)) blocks D from L_cycle_new and stop(A(z_old)) blocks A from L_cycle_old; direct KD and all cycle forward values can be preserved while changing only that graph. [ref: C026 10ep]
- Protocol SHA256 and all 34 snapshot manifest files plus four core memory hashes and history_ref verified successfully. Worktree HEAD bf96791d7b5348b2868a6176a72c43408707b768 has C015 7dfec3241f237c271ae61f773497d01d52c36b6f as parent and differs only in harness files. [ref: C026 10ep]
- C027 10ep P0 passed all local metric/coverage conditions at 8/10; P3 failed d_F_last=-1.070 and coverage 12/20. [ref: C027 10ep]
- C027 P3 terminal deltas were negative at tasks 0,1,2,5,8,14,15,16; task19 was +3.2, whereas C015's newest-task delta was -2.6. [ref: C027 10ep]
- C027 evidence commit 8d65be4e3b8a6b0b874e23f5cd467fe3da8657dd contains raw matrices and source snapshots but only generic mechanism diag_counts; inner-gradient and per-mode residual effects are not directly auditable from that bundle. [ref: C027 10ep]
- The real C015 transport path is _adapt_routed -> QuadratureState.map_class -> empirical mean/torch.cov state writes; QMC-GC regenerates X from the stored Gaussian and maps Y=A_g(X). [ref: C027 10ep]
- The parent old-cycle geometry is measured through U_old and W_cyc on D_g(A_g(z_old))-z_old; C028 uses the same basis and weights on old-class QMC support. [ref: C027 10ep]
- Protocol SHA256, all 35 snapshot manifest files, four core memory hashes and history_ref matched; the isolated worktree was clean and had no algorithm-scope diff from C015. [ref: C027 10ep]
- Seven payload hashes matched on an independent server copy based on C015 7dfec3241f237c271ae61f773497d01d52c36b6f; C028 8/8, C015 9/9 and R341 9/9 CPU tests passed, totaling 26/26. [ref: C027 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 10ep 六项全正可预测 30ep P0 覆盖稳定的推断对 C009 不成立。 [ref: C009 30ep]
- The hypothesis that removing Jensen mean increments must improve centre-composition stability is not supported; the discarded residual may be beneficial calibration, but the bundle cannot quantify its magnitude. [ref: C026 10ep]
- Six positive or mostly positive aggregate deltas are not evidence of terminal coverage, again confirmed by C026. [ref: C026 10ep]
- C026 centre-mean closure was wired into the real QMC map/state-write path and changed official outcomes, but failed coverage and P0 A_inc; per-class activation magnitude is not fully auditable because raw Jensen diagnostics were not included in the immutable bundle. [ref: C026 10ep]
- C027 does not inherit C026 mean closure, C025 momentum transport, covariance interventions, basis changes or APG projector/state modifications. [ref: C026 10ep]
- Restoring both inner adapter cycle gradients is sufficient to preserve strict 10ep P3 retention and coverage is falsified by C027's negative P3 d_F_last and 12/20 coverage. [ref: C027 10ep]
- The assumption that two-sided cycle gradients necessarily reduce inverse inconsistency remains unverified rather than validated because the required residual and gradient telemetry were not retained in the immutable bundle. [ref: C027 10ep]
- A newest-task improvement alone cannot establish a better stability-plasticity tradeoff: C027 improved P3 task19 while losing four covered tasks relative to C015. [ref: C027 10ep]
- C027 changed official outcomes through the real routed cycle source path, but its specific two-sided training graph was ineffective for the strict objective; direct inner-gradient activation magnitude is not available in the bundle. [ref: C027 10ep]
- C018 APG K transport, C023 activity reset and C024 current-subspace release were separately active but did not recover strict coverage, so C028 does not add another APG-state intervention. [ref: C027 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Cycle loss magnitude alone is insufficient when stop-gradient prevents one member of each composition from receiving that objective. [ref: C026 10ep]
- A stability intervention need not add backbone regularization: differentiating D(z_new.detach()) trains the inner adapter while preserving the parent's backbone cycle boundary. [ref: C026 10ep]
- Changing a cycle graph can improve newest-task acquisition while worsening early-task retention; inspect the full terminal matrix before naming a failure model. [ref: C027 10ep]
- Source dispatch and changed metrics do not prove the intended mechanism changed inverse residuals; mechanism-specific raw telemetry is required. [ref: C027 10ep]
- A frozen-D correction on old support separates state-closure inverse consistency from C027's joint parameter-training intervention. [ref: C027 10ep]
- A numerical projection should be judged by actual nonlinear residual decrease, not only a linearised Gauss-Newton step. [ref: C027 10ep]
- Unit tests and positive aggregate deltas do not replace independent terminal coverage or Controller Gate adjudication. [ref: C027 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Quantitative ov_new distribution difference between P0 and P3. [ref: C010 design]
- Does the mechanism reduce residual growth and task-age coverage loss at 30ep and 200ep, or is inverse inconsistency not the binding failure mode? [ref: C026 10ep]
- Did C027 actually lower routed cycle residuals, and was D-anchor disturbance responsible for its P3 early-task losses? The current bundle cannot answer this directly. [ref: C027 10ep]
- Is the trained routed D a sufficiently accurate inverse teacher on stored old-class QMC clouds, which are outside its current-sample training support? [ref: C027 10ep]
- Do accepted residual reductions improve readout-relevant mean/covariance transport, or can Euclidean inverse consistency still move class decisions adversely? [ref: C027 10ep]
- Does any 10ep benefit survive C015's known 30ep coverage collapse and two-seed 200ep evaluation? [ref: C027 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C005/C020/C025 momentum carry, C016-C024 downstream covariance/basis/APG-mask/projector tweaks, or C024 current-subspace release as a coverage fix. [ref: C026 10ep]
- Do not add backbone cycle gradients, new loss weights, task-index/protocol-specific rules, replay, future information or extra seeds. [ref: C026 10ep]
- Do not repeat C027 two-sided adapter cycle gradients or merely ablate one restored gradient as a new candidate. [ref: C027 10ep]
- Do not repeat C026 A(mu) centre-mean closure or assume nonlinear Jensen residuals are harmful. [ref: C027 10ep]
- Do not repeat C005/C020/C025 momentum transport, C016-C024 covariance/basis/APG-state/projector variants, or C015 APG weight recalibration as a new coverage fix. [ref: C027 10ep]
- Do not add backbone cycle gradients, new loss weights, task-index/protocol-specific logic, replay, future information, unauthorized seeds or evaluator/B0 changes. [ref: C027 10ep]
- Do not claim mechanism activation from a config flag or generic pgq counts; require actual per-class residual and acceptance records. [ref: C027 10ep]

## Evidence index (knowledge_archive refs)
- C016 -> knowledge_archive/C016.md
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
