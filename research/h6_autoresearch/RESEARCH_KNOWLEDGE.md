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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C025 10ep (ALGORITHM_GATE_FAILED)): "C025's support-weighted A-map momentum carry failed the 10ep seed0 screen on coverage, not on the six aggregate signs: P0 deltas +1.350/+0.458/+1.670 with 6/10 coverage and P3 +1.500/+0.858/+0.340 with 14/20, versus active parent C015's passing 8/10 and 16/20. This rejects the specific claim that complement-projected optimizer velocity is sufficient for cove"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- Nine consecutive C015-parent candidates (C016-C024) produced six positive aggregate deltas while failing terminal coverage, showing the failure is a persistent coverage/forgetting-mode problem, not a plasticity deficit. [ref: C024 10ep]
- C005 (unconditional A-map momentum carry) was active but destabilized long-horizon P0 coverage (30ep 4/10); C020 (scalar alignment-gated carry) was active but failed strict 10ep coverage (7/10, 15/20). [ref: C024 10ep]
- C015 computes an orthonormal old-class basis Q and per-direction Fisher confidence c_j=b_j/(b_j+w_j) at every adaptation boundary via _install_apg_support_prior. [ref: C024 10ep]
- The A-map adapter MLP (Linear(S,mS)->GELU->Linear(mS,S)) is rebuilt from scratch at every boundary, so its SGD momentum is reset to zero even though the boundary transport objective is structurally identical at each new operating point. [ref: C024 10ep]
- On the server, jittor_env provides torch 1.12.1+cu102 and torchmetrics 0.11.4; C025's new test file passes 7/7 and the C015 parent regression passes 9/9 on CPU. [ref: C024 10ep]
- C025 failed v3_strict 10ep seed0 solely on terminal coverage while all six signed aggregate deltas remained positive; its coverage was below C015's passing screen. [ref: C025 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20, so long-horizon retention remains open. [ref: C025 10ep]
- The real H6-AR path constructs QuadratureState in bicyc_lebt_apg, calls map_class from _adapt_routed, then writes samples_new.mean and torch.cov into means/covs/covs_raw. [ref: C025 10ep]
- The QMC design is centred and whitened; therefore an affine A-map has zero Jensen mean residual up to numerical precision. [ref: C025 10ep]
- C026's remote independent-copy verification passed 27 targeted CPU tests and a final 6/6 C026 recheck, with all seven payload files matching SHA256; no training was launched. [ref: C025 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C023 does not falsify every possible encoder-metric correspondence or every APG mechanism; its negative result is limited to the implemented exact reset and one seed at 10ep. [ref: C023 10ep]
- Preserving Gaussian support and relative P_old calibration during the activity reset did not by itself prevent terminal task loss, so state-channel preservation cannot be treated as evidence of acquisition protection. [ref: C023 10ep]
- Releasing the current-class discriminative subspace from the extra old-class projector (C024) is sufficient for strict 80% terminal coverage — falsified: six positive deltas coexisted with failing coverage and newest-task margins worse than C015. [ref: C024 10ep]
- A single scalar alignment gate on full A-map momentum transport (C020) recovers strict terminal coverage — falsified by C020's 7/10 and 15/20 coverage. [ref: C024 10ep]
- C024 spatial nullspace projector release: active in apg_s0.jsonl but did not recover C015's 8/10 and 16/20 coverage and slightly worsened all six deltas. [ref: C024 10ep]
- C005 unconditional full-momentum carry and C020 scalar-gated full-momentum carry: both active, both direction-uniform, both failed terminal coverage. [ref: C024 10ep]
- C025's specific support-complement-projected SGD momentum transport is sufficient to preserve or recover strict 10ep terminal coverage is falsified by P0 6/10 and P3 14/20. [ref: C025 10ep]
- The inference that six positive aggregate deltas imply the independent 80% coverage gate is again falsified by C025. [ref: C025 10ep]
- C025 joined the C005/C020 momentum-continuity family as an active implementation but did not solve terminal coverage; C026 retains none of its optimizer state or transport code. [ref: C025 10ep]
- C016/C019/C021 establish that the tested covariance-gauge and covariance-replacement mechanisms do not provide the desired coverage fix; C026 deliberately leaves covariance unchanged. [ref: C025 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Direction-uniform A-map momentum transport (C005, C020) cannot separate velocity components that are harmless to well-kept old classes from components that drag protected old Gaussians; the transport must be direction-selective. [ref: C024 10ep]
- The C014/C015 support geometry already supplies a free per-direction weighting (S_c=I-Q diag(c) Q^T) that is a contraction, is near identity on weakly supported directions and near zero on well-protected old directions, and costs no new hyperparameter. [ref: C024 10ep]
- Do not convert a coverage-only gate observation into an unsupported causal story; isolate a different mathematical object and provide direct activation/effect telemetry. [ref: C025 10ep]
- Transport mean and transport covariance are separable state choices: a rigid translation changes the former while preserving the latter and every centred higher moment. [ref: C025 10ep]
- CPU tests establish implementation correctness only, never algorithmic acceptance or long-horizon robustness. [ref: C025 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Whether the contraction_ratio on real boundaries is meaningfully below 1 (non-degenerate projector) or saturates near 1, which would make C025 behave like a plain carry. [ref: C024 10ep]
- Does support-weighted transport meet the strict 10ep/30ep/200ep coverage gates? [ref: C025 design]
- Is the on-boundary contraction_ratio meaningfully below 1 (non-degenerate) in practice? [ref: C025 design]
- Are nonlinear Jensen residuals on real boundaries materially nonzero, and does removing them improve terminal coverage rather than discard beneficial distributional transport? [ref: C025 10ep]
- Does centre-composition recursion reduce age-dependent terminal losses at 30ep and 200ep under the strict per-seed rules? [ref: C025 10ep]
- If C026 fails despite nonzero residuals, is the Jensen term beneficial calibration rather than accumulated drift? [ref: C025 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C022's raw-SNR LEBT mask as a standalone coverage fix. [ref: C022 10ep]
- Do not free the current-class subspace from the extra old-class projector as a coverage fix (C024 falsified this). [ref: C024 10ep]
- Do not carry full A-map momentum uniformly (C005/C020). [ref: C025 design]
- Do not add another downstream readout/mask/covariance/projector tweak on C015 expecting a coverage fix (C016-C024). [ref: C025 design]
- Do not reopen the closed covariance-closure, basis, APG-state, or projector-release families to fix coverage. [ref: C025 design]
- Do not repeat C005/C020/C025 full, scalar-gated or support-projected A-map momentum carry as a new coverage fix. [ref: C025 10ep]
- Do not repeat C016 scalar covariance gauge, C019 global-affine covariance replacement, C021 local-Jacobian covariance replacement, C022 SNR mask, C023 APG-state reset or C024 projector release. [ref: C025 10ep]
- Do not claim success from unit tests, six positive means, a config flag or single-seed screening alone; do not add seeds, replay, future information or protocol-specific rules. [ref: C025 10ep]

## Evidence index (knowledge_archive refs)
- C014 -> knowledge_archive/C014.md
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
