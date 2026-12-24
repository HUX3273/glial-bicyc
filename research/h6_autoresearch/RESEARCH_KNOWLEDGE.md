# H6 Research Knowledge (curated core — bounded summary)

Layer-1 summary only. Full candidate postmortems and unvalidated design
records live in `knowledge_archive/<cid>.md` (read selectively on demand);
direction briefs in `directions/`. Raw matrices live on `autoresearch-evidence`.
Budget cap: 12000 chars.

## Current scientific bottleneck
Raise A_last/A_inc jointly with >=80% per-task terminal coverage (P0 >= 8/10, P3 >= 16/20) and long-horizon robustness. Recent C020-C024 candidates repeatedly improved mean signed deltas while missing per-task terminal coverage (C022 closest: P0 9/10, P3 15/20); mean-score gains without coverage transfer are the active bottleneck.

## Verified findings (constraining observations)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C015, the development parent, had 10ep coverage 8/10 and 16/20 and newest-task deltas -2.0 and -2.6; C023 coverage fell to 7/10 and 14/20 and newest-task deltas to -2.3 and -3.4. [ref: C023 10ep]
- The C015 source computes an additional old-class protection matrix R=Q diag(w) Q^T inside _current_operator and mixes P_old=I-alpha R with native APG on the CE/anti-collapse gradient channel. [ref: C023 10ep]
- C024 CPU-only server validation passed 29/29 targeted tests: 8 C024, 9 C015, 9 R341 QMC-GC and 3 C009 regressions, plus py_compile and diff checks; this is implementation evidence, not algorithmic efficacy evidence. [ref: C023 10ep]
- C024's spatial nullspace release was active in official apg_s0.jsonl yet failed 10ep terminal coverage (P0 7/10, P3 14/20) with all six aggregate deltas positive but slightly worse than C015. [ref: C024 10ep]
- Nine consecutive C015-parent candidates (C016-C024) produced six positive aggregate deltas while failing terminal coverage, showing the failure is a persistent coverage/forgetting-mode problem, not a plasticity deficit. [ref: C024 10ep]
- C005 (unconditional A-map momentum carry) was active but destabilized long-horizon P0 coverage (30ep 4/10); C020 (scalar alignment-gated carry) was active but failed strict 10ep coverage (7/10, 15/20). [ref: C024 10ep]
- C015 computes an orthonormal old-class basis Q and per-direction Fisher confidence c_j=b_j/(b_j+w_j) at every adaptation boundary via _install_apg_support_prior. [ref: C024 10ep]
- The A-map adapter MLP (Linear(S,mS)->GELU->Linear(mS,S)) is rebuilt from scratch at every boundary, so its SGD momentum is reset to zero even though the boundary transport objective is structurally identical at each new operating point. [ref: C024 10ep]
- On the server, jittor_env provides torch 1.12.1+cu102 and torchmetrics 0.11.4; C025's new test file passes 7/7 and the C015 parent regression passes 9/9 on CPU. [ref: C024 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 10ep 六项全正可预测 30ep P0 覆盖稳定的推断对 C009 不成立。 [ref: C009 30ep]
- The specific C023 hypothesis that exactly resetting APG activity covariance and cached P at each old-class boundary is sufficient to recover strict 10ep terminal coverage is falsified by P0 7/10 and P3 14/20. [ref: C023 10ep]
- The inference that six positive aggregate signed deltas imply satisfaction of the independent 80% terminal coverage gate is falsified again by C023. [ref: C023 10ep]
- C023 does not falsify every possible encoder-metric correspondence or every APG mechanism; its negative result is limited to the implemented exact reset and one seed at 10ep. [ref: C023 10ep]
- C023's K/P reset genuinely executed and subsequently relearned nonzero activity while retaining the support prior, yet it failed the coverage target and degraded C015's newest-task margins; it is active-but-ineffective for the stated gate objective. [ref: C023 10ep]
- Preserving Gaussian support and relative P_old calibration during the activity reset did not by itself prevent terminal task loss, so state-channel preservation cannot be treated as evidence of acquisition protection. [ref: C023 10ep]
- Releasing the current-class discriminative subspace from the extra old-class projector (C024) is sufficient for strict 80% terminal coverage — falsified: six positive deltas coexisted with failing coverage and newest-task margins worse than C015. [ref: C024 10ep]
- A single scalar alignment gate on full A-map momentum transport (C020) recovers strict terminal coverage — falsified by C020's 7/10 and 15/20 coverage. [ref: C024 10ep]
- C024 spatial nullspace projector release: active in apg_s0.jsonl but did not recover C015's 8/10 and 16/20 coverage and slightly worsened all six deltas. [ref: C024 10ep]
- C005 unconditional full-momentum carry and C020 scalar-gated full-momentum carry: both active, both direction-uniform, both failed terminal coverage. [ref: C024 10ep]

## Cross-experiment lessons
- **R368 clean foundation:** QMC-GC + C003 class-centre discriminative LEBT basis + native H6 APG ON, registered as H6-AR. It is the clean source identity; do not silently substitute SGCP/ODGP/SBGCP/C019 trees or infer source identity from a PR title. Its 10ep signal was mixed: P0 A_last/A_inc/F_last deltas +1.330/+0.372/+1.290, coverage 8/10; P3 ... [ref: legacy baseline/R3xx synthesis]
- The exact APG activity reset should not be repeated as a standalone coverage fix; the next intervention must act on a different mathematical object. [ref: C023 10ep]
- A useful open-direction candidate should isolate the extra C009/C015 projector from native APG and measure both its current-class nullspace and residual old-class protection. [ref: C023 10ep]
- On the C015 parent, positive aggregate deltas are necessary but not sufficient; the binding constraint is terminal task coverage, which nine straight candidates failed while keeping all six deltas positive. [ref: C024 10ep]
- Direction-uniform A-map momentum transport (C005, C020) cannot separate velocity components that are harmless to well-kept old classes from components that drag protected old Gaussians; the transport must be direction-selective. [ref: C024 10ep]
- The C014/C015 support geometry already supplies a free per-direction weighting (S_c=I-Q diag(c) Q^T) that is a contraction, is near identity on weakly supported directions and near zero on well-protected old directions, and costs no new hyperparameter. [ref: C024 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will C015 avoid the 30ep/200ep regression observed in C009/C008? [ref: C015 design]
- Are old/new overlap measurements predictive of terminal task coverage under the default-off controlled ablation? [ref: C024 design]
- Whether support-weighted momentum transport recovers C015's 8/10 and 16/20 coverage while keeping all six deltas positive at 10ep. [ref: C024 10ep]
- Whether the per-direction contraction avoids C005's long-horizon coverage collapse at 30ep and 200ep. [ref: C024 10ep]
- Whether the contraction_ratio on real boundaries is meaningfully below 1 (non-degenerate projector) or saturates near 1, which would make C025 behave like a plain carry. [ref: C024 10ep]
- Does support-weighted transport meet the strict 10ep/30ep/200ep coverage gates? [ref: C025 design]
- Is the on-boundary contraction_ratio meaningfully below 1 (non-degenerate) in practice? [ref: C025 design]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not interpret CPU tests, a config flag or six positive aggregate deltas as experimental success or long-horizon/cross-seed robustness. [ref: C023 10ep]
- Do not modify protected lifecycle, Controller, evaluator, dataset, B0 or evidence files, and do not claim success from unit tests or aggregate metrics alone. [ref: C024 design]
- Do not transport the full A-map momentum uniformly across feature directions (C005, C020 already failed). [ref: C024 10ep]
- Do not add another downstream readout/mask/covariance/projector tweak on the C015 parent expecting it to fix terminal coverage (C016-C024 all failed coverage). [ref: C024 10ep]
- Do not free the current-class subspace from the extra old-class projector as a coverage fix (C024 falsified this). [ref: C024 10ep]
- Do not carry full A-map momentum uniformly (C005/C020). [ref: C025 design]
- Do not add another downstream readout/mask/covariance/projector tweak on C015 expecting a coverage fix (C016-C024). [ref: C025 design]
- Do not reopen the closed covariance-closure, basis, APG-state, or projector-release families to fix coverage. [ref: C025 design]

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
