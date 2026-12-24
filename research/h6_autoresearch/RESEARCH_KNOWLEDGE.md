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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C030 10ep (ALGORITHM_GATE_FAILED)): "C030 failed the official 10ep seed0 screen: P0 signed deltas were +1.210/+0.318020/+1.590 with coverage 6/10, and P3 deltas were +1.500/+0.775071/-0.630 with coverage 14/20, both below C015's passing coverage. Immutable matrices show that P3 acquisition improved by 1.13 points on average relative to C015 while the oldest ten terminal tasks lost 0.98 points o"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20, so long-horizon robustness remains unresolved. [ref: C029 10ep]
- In the real C015 path, direct A supervision is raw-coordinate MSE in _distill_routed and _adapt_routed; raw A_g output also feeds cycle/pair geometry and QMC-GC transport. [ref: C029 10ep]
- C029 replaces that direct A loss with target-norm spherical MSE, whose Jacobian has an exact positive-radial null direction. C030 does not inherit that objective. [ref: C029 10ep]
- The isolated base 540750deb187911386487654f3a668fbe4225f36 has no algorithm-source difference from parent C015 7dfec3241f237c271ae61f773497d01d52c36b6f; differences are lifecycle harness files only. [ref: C029 10ep]
- C030 code 7d9ef798277c4729b0b18de872586c9aae8400e0 and evidence 65e14b3d015de39de6c081cf659a587958e33f57 are identity-matched; the strict 10ep Gate failed on P3.d_F_last and P0/P3 coverage. [ref: C030 10ep]
- Relative to C015, C030 P3 diagonal acquisition increased by 1.13 points on average while terminal accuracy on the oldest ten tasks decreased by 0.98 points; late-task gains did not prevent broad early-task losses. [ref: C030 10ep]
- C030's immutable diag_counts contain generic apg/lebt/pgq counts but no c030 identity/relative-loss activation or effect records; changed outcomes do not certify the intended normalization magnitude. [ref: C030 10ep]
- The C015 parent path transports QMC class clouds through A_g and writes empirical means/covariances; C028 established that frozen-D Euclidean inverse correction can damage retention, and C027 explicitly identified decision-aware inverse residuals as a distinct unresolved direction. [ref: C030 10ep]
- The C031 independent server copy matched all six code/test payload SHA256 hashes and passed 27/27 CPU tests plus import/dispatch and compilation checks; no training was launched. [ref: C030 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- The expectation that readout-aligned angular supervision necessarily improves protocol-general retention is falsified for this implementation; the broader readout-aligned family is not declared impossible. [ref: C029 10ep]
- Strong late-task acquisition cannot compensate for broad early/intermediate task retention loss: C029 improved several late P3 tasks while coverage collapsed from C015's 16/20 to 8/20. [ref: C029 10ep]
- C029's source path changed official outcomes and was therefore not an inert candidate, but its intended spherical non-unit-scale and chord effects are not auditable from the retained generic counters; it is classified as an ineffective implementation with incomplete mechanism-specific evidence, not as proof of measured radial collapse. [ref: C029 10ep]
- C015 APG support calibration remains part of the parent and passed 10ep but did not prevent its 30ep coverage failure; C030 does not modify or reattribute that mechanism. [ref: C029 10ep]
- C030's specific claim that identity-risk-normalized direct A regression preserves C015's strict 10ep screen is falsified by P3.d_F_last=-0.630, P0 coverage 6/10 and P3 coverage 14/20. [ref: C030 10ep]
- The expectation that a scale-invariant A objective is sufficient for protocol-general terminal retention is not supported; improved P3 acquisition coexisted with early-task retention loss. [ref: C030 10ep]
- Six positive aggregate deltas do not imply terminal coverage: C030 retained five positive signed deltas but failed both coverage gates. [ref: C030 10ep]
- C030's candidate source path was active enough to change official outcomes but was ineffective for the strict objective; its intended normalization effect cannot be quantified from retained generic counters. [ref: C030 10ep]
- C015 APG support calibration remains inherited and passed 10ep previously, but its known 30ep coverage failure is not solved by C030 or assumed solved by C031. [ref: C030 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- A useful normalization reference should be the identity map's actual transport risk rather than an arbitrary feature scale; C030 preserves the raw residual geometry that C029 discarded. [ref: C029 10ep]
- Mechanism-specific call and effect records must be serialized through the official LEBT JSONL path; configuration flags and generic module counts are insufficient. [ref: C029 10ep]
- A changed optimization dose is not a substitute for preserving old-class decision geometry. [ref: C030 10ep]
- Late-task acquisition is not a sufficient stability-plasticity signal; age-indexed terminal matrices and independent coverage remain binding. [ref: C030 10ep]
- Decision-aware inverse consistency is a different mathematical object from C028's Euclidean inverse projection and from C029/C030's A-objective changes. [ref: C030 10ep]
- Per-class accepted/rejected residuals and coordinate safeguards must be serialized so a numerical correction can be distinguished from an inert or harmful one. [ref: C030 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Does identity-risk normalization preserve C015's 10ep margins while avoiding small-displacement gradient amplification? [ref: C029 10ep]
- Is raw A-objective dose variation a binding cause of C015's long-horizon failure, or will active normalization reveal that support extrapolation remains dominant? [ref: C029 10ep]
- Do frozen-D readout-margin residuals have nonzero correctable magnitude on real old-class QMC clouds, or do most proposals reject? [ref: C030 10ep]
- Do accepted margin corrections improve early/task-age terminal retention without degrading new-class acquisition? [ref: C030 10ep]
- Does the coordinate non-worsening safeguard prevent decision-equivalent inverse drift, or does it reject too many useful corrections? [ref: C030 10ep]
- Will any 10ep improvement survive C015's known 30ep failure and the two-seed 200ep gate? [ref: C030 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C026 A(mu) centre-mean closure or assume nonlinear Jensen residuals are harmful. [ref: C027 10ep]
- Do not infer activation or benefit from config flags, generic diag_counts, CPU tests, six positive aggregates or single-seed screening alone. [ref: C029 10ep]
- Do not add task-index/protocol-specific logic, replay, future information, new loss coefficients, unauthorized seeds or evaluator/B0/Gate changes. [ref: C029 10ep]
- Do not repeat C030 identity-risk normalization, C029 spherical A regression, or another A-loss denominator/scale search. [ref: C030 10ep]
- Do not repeat C028 Euclidean frozen-D inverse projection or merely retune its step/acceptance threshold. [ref: C030 10ep]
- Do not stack this candidate with covariance, momentum, APG-state/projector, basis or cycle-gradient interventions and attribute the result to readout-margin closure. [ref: C030 10ep]
- Do not infer mechanism benefit from config flags, generic counters, CPU tests or single-seed aggregates; do not add task-index/protocol-specific rules, replay, future information or unauthorized seeds. [ref: C030 10ep]

## Evidence index (knowledge_archive refs)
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
- C029 -> knowledge_archive/C029.md
- C030 -> knowledge_archive/C030.md
