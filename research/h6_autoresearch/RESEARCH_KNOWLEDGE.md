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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C031 10ep (ALGORITHM_GATE_FAILED)): "C031 failed the official v3_strict 10ep seed0 screen only on P3 terminal coverage, 13/20 < 16/20. P0 deltas were +1.410/+0.457901/+1.740 with coverage 8/10 and P3 deltas were +1.690/+0.911807/+0.460, so positive aggregates did not establish task-level retention. Against C015, C031 P3 terminal accuracy decreased on 13 tasks and increased on five (mean -0.25 p"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- The normalized readout maps x to x/||x||, making positive radial rescaling of an A output invisible to classification. [ref: C028 10ep]
- The C031 independent server copy matched all six code/test payload SHA256 hashes and passed 27/27 CPU tests plus import/dispatch and compilation checks; no training was launched. [ref: C030 10ep]
- C031 code 671664cc791eddff391b555152c2a9d694346cf0 and evidence e94a878f1a9e6a7c121b0d5cff7266b5f8e4c503 show official 10ep P0 coverage 8/10 and P3 coverage 13/20 with all six signed deltas positive. [ref: C031 10ep]
- Immutable C031/C015 matrices give P3 C031-minus-C015 terminal changes with 13 negative and five positive tasks, mean -0.25; mean diagonal change is +0.09. [ref: C031 10ep]
- C031 retained diag_counts are generic apg/lebt/pgq/pgq_eval counts and do not contain candidate-specific accepted/rejected readout-margin records. [ref: C031 10ep]
- Assigned base bd4f542113f514daf36d2ccd4cb551b0a50cba35 has no algorithm-source or test diff from parent C015 7dfec3241f237c271ae61f773497d01d52c36b6f. [ref: C031 10ep]
- The actual C015 pre-onset path computes Y=A(X), writes mean(Y) to means and shrink_cov(Cov(Y),shrink) to covs but not covs_raw; the routed path explicitly writes Cov(Y) to covs_raw. [ref: C031 10ep]
- LEBTController.build consumes covs_raw for its covariance spectrum, C_slow and whitened-centre Fisher basis together with current means, and explicitly requires covs_raw to describe the current feature frame. [ref: C031 10ep]
- C032 changes only the H6-AR pre-onset raw-moment write and JSONL telemetry; QMC-GC, QMC-GC-C003, PGQ and legacy controls leave the flag off. [ref: C031 10ep]
- Server r5 independently archived the assigned base, overlaid all five payload files and matched every SHA256; CPU main tests ran 26/26 OK and AR dispatch tests 2/2 OK, with py_compile and import/dispatch RC=0. [ref: C031 10ep]
- No official experiment has run for C032, so no C032 accuracy, coverage, Gate or long-horizon benefit is claimed. [ref: C031 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 10ep 六项全正可预测 30ep P0 覆盖稳定的推断对 C009 不成立。 [ref: C009 30ep]
- Six positive aggregate deltas do not imply terminal coverage: C030 retained five positive signed deltas but failed both coverage gates. [ref: C030 10ep]
- C030's candidate source path was active enough to change official outcomes but was ineffective for the strict objective; its intended normalization effect cannot be quantified from retained generic counters. [ref: C030 10ep]
- C015 APG support calibration remains inherited and passed 10ep previously, but its known 30ep coverage failure is not solved by C030 or assumed solved by C031. [ref: C030 10ep]
- C031's claim that exact nearest/runner-up readout-margin correction with a coordinate non-worsening safeguard would recover C015 strict 10ep coverage is falsified for this implementation by P3 coverage 13/20 and no terminal improvement over C015. [ref: C031 10ep]
- The expectation that six positive aggregate signed deltas are sufficient for the strict objective is again falsified by C031's P3 coverage failure. [ref: C031 10ep]
- The initial C032 fixture assumption that translation gives Cov(Y)=Cov(Z) was falsified by the actual QMC formula X=mu+Z L^T; the corrected reference is L Cov(Z)L^T. This was a test-oracle error, not evidence about the algorithmic hypothesis. [ref: C031 10ep]
- C031 changed official outcomes enough to reduce P3 terminal coverage but did not improve on C015; its specific decision-margin post-processing is ineffective for the strict objective. [ref: C031 10ep]
- C031's intended residual decrease and accepted-correction magnitude cannot be graded from generic retained counters, so its mechanism-specific effect is unverified rather than declared measured. [ref: C031 10ep]
- The pre-existing raw covariance/mean frame mismatch is directly established by source, but its performance effect has not yet been experimentally isolated; C032 is the required intervention. [ref: C031 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Coverage must be evaluated independently of aggregate deltas; positive A_last/A_inc/F_last can coexist with broad task-level loss. [ref: C031 10ep]
- Gate text identifies a failed condition, not its causal mechanism; raw task matrices and actual source/state consumers are required. [ref: C031 10ep]
- A coherent transported state includes raw covariance as well as means and shrunk/readout covariance; comparing only the latter can hide mixed-frame Fisher inputs. [ref: C031 10ep]
- Mechanism-specific records must be serialized through the actual PGQ JSONL evidence path rather than inferred from generic line counts. [ref: C031 10ep]
- Independent algebraic covariance oracles require numerical tolerances, not bitwise equality across different floating-point reduction orders. [ref: C031 10ep]
- The historical full-foundation equality assertion must not be rewritten to accommodate an evolved candidate; the inherited C015 delta and the single new C032 delta should be distinguished explicitly. [ref: C031 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Will any 10ep improvement survive C015's known 30ep failure and the two-seed 200ep gate? [ref: C030 10ep]
- Does repairing pre-onset raw-moment frame coherence improve P3 terminal coverage to at least 16/20 while retaining all six positive deltas and P0 coverage at least 8/10? [ref: C031 10ep]
- Do measured non-identity raw-state writes alter later LEBT Fisher bases and C_slow in a way that reduces early/task-age terminal loss at 30ep and two-seed 200ep? [ref: C031 10ep]
- Will the repair preserve new-class acquisition and avoid C015's known 30ep collapse, rather than merely changing old-class state diagnostics? [ref: C031 10ep]
- Can future experiments collect C032 counters for every pre-onset boundary and correlate them with canonical task-age outcomes without turning telemetry into a training signal? [ref: C031 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not stack this candidate with covariance, momentum, APG-state/projector, basis or cycle-gradient interventions and attribute the result to readout-margin closure. [ref: C030 10ep]
- Do not repeat C031's decision-margin QMC projection or merely tune its step/acceptance rule; do not repeat C028's Euclidean inverse projection or C029/C030 A-objective scale changes. [ref: C031 10ep]
- Do not introduce covariance gauges, momentum carry, APG-state/projector changes, basis replacement or cycle-gradient changes and attribute their effects to this single raw-moment closure. [ref: C031 10ep]
- Do not infer mechanism activation or scientific benefit from config flags, generic diag_counts, CPU tests, six positive aggregates or a single-seed screen alone. [ref: C031 10ep]
- Do not modify protected evaluator, B0, dataset, Gate, Controller or queue files; do not add task-index/protocol-specific logic, replay, future information or unauthorized seeds. [ref: C031 10ep]
- Do not alter the historical full-foundation equality test or inherited C015 configuration merely to make the old assertion pass. [ref: C031 10ep]

## Evidence index (knowledge_archive refs)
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
- C031 -> knowledge_archive/C031.md
