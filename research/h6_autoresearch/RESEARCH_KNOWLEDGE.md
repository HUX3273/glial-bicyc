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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C029 10ep (ALGORITHM_GATE_FAILED)): "C029 failed the official 10ep seed0 screen: P0 signed deltas were +1.860/+0.809468/+1.410 with coverage 8/10, whereas P3 was -0.030/+0.325840/-6.240 with coverage 8/20. Immutable terminal matrices show protocol- and age-structured retention damage, not a global plasticity deficit: relative to C015, P3 tasks 0/9/10 changed by -20.4/-19.2/-15.0 points while ta"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C028 P3 terminal losses were concentrated on many early/intermediate tasks while tasks 18/19 improved strongly; newest-task gains did not prevent broad retention loss. [ref: C028 10ep]
- The C028 evidence commit d6221c7178002250af8afe126fd100c7c189ecd5 contains raw matrices and generic diag_counts but no per-class inverse-projection residual/acceptance records. [ref: C028 10ep]
- In the C015 parent, direct A supervision is F.mse_loss(z_new_hat,z_new.detach()) in _distill_routed and F.mse_loss(z_old_to_new,z_new) in _adapt_routed; raw z_new_hat also feeds cycle/pair geometry and QMC transport. [ref: C028 10ep]
- The normalized readout maps x to x/||x||, making positive radial rescaling of an A output invisible to classification. [ref: C028 10ep]
- C029 code d4e936ecf6aa0556794b95736477594f6fb6d74e and evidence b7df2119730fd683f93db29dd9ceb31278064c4f are immutable and identity-matched; its v3_strict gate failed on P3 A_last, P3 F_last and P3 coverage. [ref: C029 10ep]
- C029 P0 candidate metrics were A_last=19.39, A_inc=30.9031547619, F_last=8.83 against B0 17.53/30.0936865079/10.24; P3 candidate metrics were 7.39/21.2732259335/19.02 against B0 7.42/20.9473862295/12.78. [ref: C029 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20, so long-horizon robustness remains unresolved. [ref: C029 10ep]
- In the real C015 path, direct A supervision is raw-coordinate MSE in _distill_routed and _adapt_routed; raw A_g output also feeds cycle/pair geometry and QMC-GC transport. [ref: C029 10ep]
- C029 replaces that direct A loss with target-norm spherical MSE, whose Jacobian has an exact positive-radial null direction. C030 does not inherit that objective. [ref: C029 10ep]
- The isolated base 540750deb187911386487654f3a668fbe4225f36 has no algorithm-source difference from parent C015 7dfec3241f237c271ae61f773497d01d52c36b6f; differences are lifecycle harness files only. [ref: C029 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 10ep 六项全正可预测 30ep P0 覆盖稳定的推断对 C009 不成立。 [ref: C009 30ep]
- The expectation that improving late-task acquisition can compensate for old-support degradation is falsified by C028's strong tasks 18/19 alongside severe P3 A_last, A_inc, F_last and coverage failures. [ref: C028 10ep]
- C028 changed official outcomes through the candidate source path, but its intended residual-reduction mechanism cannot be graded from the immutable generic counters; the specific implementation is rejected without claiming that residual reduction was measured. [ref: C028 10ep]
- C027 and C028 both demonstrated that strong newest-task acquisition can coexist with early-task retention loss; neither supplies a sufficient stability-plasticity mechanism. [ref: C028 10ep]
- C029's specific claim that target-norm spherical A regression preserves or improves C015's strict 10ep screen is falsified by P3 A_last=-0.030, F_last signed delta=-6.240 and coverage 8/20. [ref: C029 10ep]
- The expectation that readout-aligned angular supervision necessarily improves protocol-general retention is falsified for this implementation; the broader readout-aligned family is not declared impossible. [ref: C029 10ep]
- Strong late-task acquisition cannot compensate for broad early/intermediate task retention loss: C029 improved several late P3 tasks while coverage collapsed from C015's 16/20 to 8/20. [ref: C029 10ep]
- C029's source path changed official outcomes and was therefore not an inert candidate, but its intended spherical non-unit-scale and chord effects are not auditable from the retained generic counters; it is classified as an ineffective implementation with incomplete mechanism-specific evidence, not as proof of measured radial collapse. [ref: C029 10ep]
- C015 APG support calibration remains part of the parent and passed 10ep but did not prevent its 30ep coverage failure; C030 does not modify or reattribute that mechanism. [ref: C029 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Mechanism-specific telemetry must enter immutable evidence; generic apg/lebt/pgq line counts cannot establish residual reduction or correction magnitude. [ref: C028 10ep]
- The A-map objective itself remains a separate source-level lever: normalized readout geometry and raw-coordinate regression are not equivalent. [ref: C028 10ep]
- A normalized readout's radial invariance does not imply that removing radial A-map supervision is safe for recursive Gaussian transport and QMC feedback. [ref: C029 10ep]
- Gate reasons are observations, not causal explanations; the age-indexed matrices motivate the Failure Model, while missing spherical telemetry prevents a stronger causal claim. [ref: C029 10ep]
- A useful normalization reference should be the identity map's actual transport risk rather than an arbitrary feature scale; C030 preserves the raw residual geometry that C029 discarded. [ref: C029 10ep]
- Mechanism-specific call and effect records must be serialized through the official LEBT JSONL path; configuration flags and generic module counts are insufficient. [ref: C029 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Will any C029 10ep benefit survive C015's known 30ep coverage failure and the two-seed 200ep gate? [ref: C028 10ep]
- Did C029 actually exhibit progressive radial contraction, angular drift, or an interaction of both? Its immutable bundle cannot answer this without spherical telemetry. [ref: C029 10ep]
- Does identity-risk normalization preserve C015's 10ep margins while avoiding small-displacement gradient amplification? [ref: C029 10ep]
- Will stable identity-normalized A residuals predict improved early-task terminal coverage at 30ep and two-seed 200ep rather than only changing short-horizon loss magnitudes? [ref: C029 10ep]
- Is raw A-objective dose variation a binding cause of C015's long-horizon failure, or will active normalization reveal that support extrapolation remains dominant? [ref: C029 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C028 frozen-D QMC inverse projection, C027 two-sided adapter cycle gradients or C026 A(mu) centre closure as a new candidate. [ref: C028 10ep]
- Do not add task-index/protocol-specific rules, replay, future information, new loss coefficients, unauthorized seeds or evaluator/B0/Gate changes. [ref: C028 10ep]
- Do not retune C029 with a radial coefficient or another spherical dose; its specific implementation failed decisively on P3. [ref: C029 10ep]
- Do not repeat C028 frozen-D inverse projection, C027 two-sided adapter cycle gradients or C026 centre-mean closure as a new candidate. [ref: C029 10ep]
- Do not reopen closed covariance replacements/gauges, momentum carries, APG-state/projector interventions or LEBT mask reweightings as a coverage fix. [ref: C029 10ep]
- Do not infer activation or benefit from config flags, generic diag_counts, CPU tests, six positive aggregates or single-seed screening alone. [ref: C029 10ep]
- Do not add task-index/protocol-specific logic, replay, future information, new loss coefficients, unauthorized seeds or evaluator/B0/Gate changes. [ref: C029 10ep]

## Evidence index (knowledge_archive refs)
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
- C029 -> knowledge_archive/C029.md
