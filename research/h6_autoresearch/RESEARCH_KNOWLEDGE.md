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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C026 10ep (ALGORITHM_GATE_FAILED)): "C026's nonlinear QMC centre-mean closure failed the 10ep seed0 screen: P0 d_A_inc=-0.0178 and coverage was 6/10, P3 coverage 9/20, despite five positive aggregate deltas. Raw terminal matrices show broad degradation rather than a single outlier, including P3 task0 -7.2 and newest task19 -6.0. I reject this specific centre-closure as a coverage fix, but not e"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C019 evidence bundle is remote_verified and has candidate SHA 77ecf575e83b and evidence commit 592c32ec8d6d. [ref: C019 10ep]
- C025 failed v3_strict 10ep seed0 solely on terminal coverage while all six signed aggregate deltas remained positive; its coverage was below C015's passing screen. [ref: C025 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20, so long-horizon retention remains open. [ref: C025 10ep]
- The real H6-AR path constructs QuadratureState in bicyc_lebt_apg, calls map_class from _adapt_routed, then writes samples_new.mean and torch.cov into means/covs/covs_raw. [ref: C025 10ep]
- The QMC design is centred and whitened; therefore an affine A-map has zero Jensen mean residual up to numerical precision. [ref: C025 10ep]
- C026's remote independent-copy verification passed 27 targeted CPU tests and a final 6/6 C026 recheck, with all seven payload files matching SHA256; no training was launched. [ref: C025 10ep]
- C026 official 10ep seed0: P0 d_A_last=+0.540, d_A_inc=-0.0178, d_F_last=+1.230, coverage 6/10; P3 +0.430/+0.057/+1.770, coverage 9/20. [ref: C026 10ep]
- C026 raw terminal deltas are negative on P0 tasks 4,5,8,9 and on eleven P3 tasks; this is not a one-task coverage failure. [ref: C026 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 13/20, leaving long-horizon retention unresolved. [ref: C026 10ep]
- In the actual parent source, stop(D(z_new)) blocks D from L_cycle_new and stop(A(z_old)) blocks A from L_cycle_old; direct KD and all cycle forward values can be preserved while changing only that graph. [ref: C026 10ep]
- Protocol SHA256 and all 34 snapshot manifest files plus four core memory hashes and history_ref verified successfully. Worktree HEAD bf96791d7b5348b2868a6176a72c43408707b768 has C015 7dfec3241f237c271ae61f773497d01d52c36b6f as parent and differs only in harness files. [ref: C026 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- C005 unconditional full-momentum carry and C020 scalar-gated full-momentum carry: both active, both direction-uniform, both failed terminal coverage. [ref: C024 10ep]
- C025's specific support-complement-projected SGD momentum transport is sufficient to preserve or recover strict 10ep terminal coverage is falsified by P0 6/10 and P3 14/20. [ref: C025 10ep]
- The inference that six positive aggregate deltas imply the independent 80% coverage gate is again falsified by C025. [ref: C025 10ep]
- C025 joined the C005/C020 momentum-continuity family as an active implementation but did not solve terminal coverage; C026 retains none of its optimizer state or transport code. [ref: C025 10ep]
- C016/C019/C021 establish that the tested covariance-gauge and covariance-replacement mechanisms do not provide the desired coverage fix; C026 deliberately leaves covariance unchanged. [ref: C025 10ep]
- Replacing the QMC nonlinear pushforward mean by A(mu) through rigid cloud translation is sufficient to preserve or recover strict 10ep coverage is falsified by C026's 6/10 and 9/20. [ref: C026 10ep]
- The hypothesis that removing Jensen mean increments must improve centre-composition stability is not supported; the discarded residual may be beneficial calibration, but the bundle cannot quantify its magnitude. [ref: C026 10ep]
- Six positive or mostly positive aggregate deltas are not evidence of terminal coverage, again confirmed by C026. [ref: C026 10ep]
- C026 centre-mean closure was wired into the real QMC map/state-write path and changed official outcomes, but failed coverage and P0 A_inc; per-class activation magnitude is not fully auditable because raw Jensen diagnostics were not included in the immutable bundle. [ref: C026 10ep]
- C027 does not inherit C026 mean closure, C025 momentum transport, covariance interventions, basis changes or APG projector/state modifications. [ref: C026 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Do not convert a coverage-only gate observation into an unsupported causal story; isolate a different mathematical object and provide direct activation/effect telemetry. [ref: C025 10ep]
- Transport mean and transport covariance are separable state choices: a rigid translation changes the former while preserving the latter and every centred higher moment. [ref: C025 10ep]
- CPU tests establish implementation correctness only, never algorithmic acceptance or long-horizon robustness. [ref: C025 10ep]
- A configured transport intervention and changed metrics do not replace mechanism-specific raw activation evidence; future bundles should retain the per-class counters needed to grade the hypothesis. [ref: C026 10ep]
- Cycle loss magnitude alone is insufficient when stop-gradient prevents one member of each composition from receiving that objective. [ref: C026 10ep]
- A stability intervention need not add backbone regularization: differentiating D(z_new.detach()) trains the inner adapter while preserving the parent's backbone cycle boundary. [ref: C026 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Quantitative ov_new distribution difference between P0 and P3. [ref: C010 design]
- Is the on-boundary contraction_ratio meaningfully below 1 (non-degenerate) in practice? [ref: C025 design]
- Does centre-composition recursion reduce age-dependent terminal losses at 30ep and 200ep under the strict per-seed rules? [ref: C025 10ep]
- If C026 fails despite nonzero residuals, is the Jensen term beneficial calibration rather than accumulated drift? [ref: C025 10ep]
- Do nonzero two-sided inner gradients reduce the actual routed per-mode cycle residuals relative to C015? [ref: C026 10ep]
- Does improved A/D inverse consistency recover strict terminal coverage without sacrificing A_inc or newest-task acquisition? [ref: C026 10ep]
- Does the mechanism reduce residual growth and task-age coverage loss at 30ep and 200ep, or is inverse inconsistency not the binding failure mode? [ref: C026 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not carry full A-map momentum uniformly (C005/C020). [ref: C025 design]
- Do not repeat C005/C020/C025 full, scalar-gated or support-projected A-map momentum carry as a new coverage fix. [ref: C025 10ep]
- Do not repeat C016 scalar covariance gauge, C019 global-affine covariance replacement, C021 local-Jacobian covariance replacement, C022 SNR mask, C023 APG-state reset or C024 projector release. [ref: C025 10ep]
- Do not claim success from unit tests, six positive means, a config flag or single-seed screening alone; do not add seeds, replay, future information or protocol-specific rules. [ref: C025 10ep]
- Do not repeat C026 centre-mean closure or assume Jensen residuals are harmful without direct residual evidence. [ref: C026 10ep]
- Do not repeat C005/C020/C025 momentum carry, C016-C024 downstream covariance/basis/APG-mask/projector tweaks, or C024 current-subspace release as a coverage fix. [ref: C026 10ep]
- Do not add backbone cycle gradients, new loss weights, task-index/protocol-specific rules, replay, future information or extra seeds. [ref: C026 10ep]

## Evidence index (knowledge_archive refs)
- C015 -> knowledge_archive/C015.md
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
