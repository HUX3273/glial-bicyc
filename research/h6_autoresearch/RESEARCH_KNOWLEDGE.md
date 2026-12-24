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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C032 10ep (ALGORITHM_GATE_FAILED)): "C032 had six positive 10ep aggregates but failed terminal coverage on both protocols, and its generic retained counters cannot establish raw-write activation or downstream effects. Relative to C015 it lost P3 terminal accuracy on 12 tasks. C033 tests a different source-grounded state defect: LEBT's persistent C_slow is blended across feature frames without a"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- The actual C015 pre-onset path computes Y=A(X), writes mean(Y) to means and shrink_cov(Cov(Y),shrink) to covs but not covs_raw; the routed path explicitly writes Cov(Y) to covs_raw. [ref: C031 10ep]
- LEBTController.build consumes covs_raw for its covariance spectrum, C_slow and whitened-centre Fisher basis together with current means, and explicitly requires covs_raw to describe the current feature frame. [ref: C031 10ep]
- C032 changes only the H6-AR pre-onset raw-moment write and JSONL telemetry; QMC-GC, QMC-GC-C003, PGQ and legacy controls leave the flag off. [ref: C031 10ep]
- Server r5 independently archived the assigned base, overlaid all five payload files and matched every SHA256; CPU main tests ran 26/26 OK and AR dispatch tests 2/2 OK, with py_compile and import/dispatch RC=0. [ref: C031 10ep]
- No official experiment has run for C032, so no C032 accuracy, coverage, Gate or long-horizon benefit is claimed. [ref: C031 10ep]
- C032 10ep seed0 P0 deltas were +1.480 A_last, +0.554147 A_inc, +1.630 F_last with coverage 7/10; P3 deltas were +1.610, +1.053877, +0.260 with coverage 15/20. [ref: C032 10ep]
- C032-minus-C015 P3 terminal changes were negative on 12 of 20 tasks; C032 did not recover C015's 16/20 P3 coverage. [ref: C032 10ep]
- C032 evidence commit 7e725366c4bda290384acc2cfe0e8f87198a75b1 contains only generic apg/lebt/pgq/pgq_eval activation counts, not candidate-specific raw-write records. [ref: C032 10ep]
- C015 passed 10ep with coverage 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10, plus P3 coverage 13/20. [ref: C032 10ep]
- Base lebt_controller.py computes C_slow=tau*C_slow+(1-tau)*Sig_n, while bicyc_lebt.py transports old-class moments through A_g without transforming C_slow. [ref: C032 10ep]
- Worktree c7032156761d231220a568ef25ccfca748b83e0b is algorithmically identical to C015 parent 7dfec3241f237c271ae61f773497d01d52c36b6f; C032 is not inherited. [ref: C032 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- The expectation that six positive aggregate signed deltas are sufficient for the strict objective is again falsified by C031's P3 coverage failure. [ref: C031 10ep]
- C031's intended residual decrease and accepted-correction magnitude cannot be graded from generic retained counters, so its mechanism-specific effect is unverified rather than declared measured. [ref: C031 10ep]
- The pre-existing raw covariance/mean frame mismatch is directly established by source, but its performance effect has not yet been experimentally isolated; C032 is the required intervention. [ref: C031 10ep]
- C032's exact pre-onset raw-covariance synchronization is sufficient to recover strict 10ep terminal coverage: it failed P0 7/10 and P3 15/20. [ref: C032 10ep]
- Six positive aggregate signed deltas imply adequate per-task terminal retention: C032 again falsifies that inference on both protocols. [ref: C032 10ep]
- C012's actually dispatched ordered-QR whitened-Fisher basis is a coverage fix: its 10ep A_last and A_inc were negative on both protocols. [ref: C032 10ep]
- C017's previous-basis inertia and C022's raw-SNR mask reallocation are sufficient for strict coverage: both failed their 10ep targets. [ref: C032 10ep]
- C [ref: C032 10ep]
- 0 [ref: C032 10ep]
- 3 [ref: C032 10ep]
- 2 [ref: C032 10ep]
- h [ref: C032 10ep]
- a [ref: C032 10ep]
- n [ref: C032 10ep]
- g [ref: C032 10ep]
- e [ref: C032 10ep]
- d [ref: C032 10ep]
- o [ref: C032 10ep]
- f [ref: C032 10ep]
- i [ref: C032 10ep]
- l [ref: C032 10ep]
- u [ref: C032 10ep]
- t [ref: C032 10ep]
- m [ref: C032 10ep]
- s [ref: C032 10ep]
- r [ref: C032 10ep]
- , [ref: C032 10ep]
- b [ref: C032 10ep]
- p [ref: C032 10ep]
- - [ref: C032 10ep]
- w [ref: C032 10ep]
- v [ref: C032 10ep]
- 1 [ref: C032 10ep]
- 5 [ref: C032 10ep]
- q [ref: C032 10ep]
- y [ref: C032 10ep]
- . [ref: C032 10ep]
- ' [ref: C032 10ep]
- ; [ref: C032 10ep]
- / [ref: C032 10ep]
- j [ref: C032 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Mechanism-specific records must be serialized through the actual PGQ JSONL evidence path rather than inferred from generic line counts. [ref: C031 10ep]
- The historical full-foundation equality assertion must not be rewritten to accommodate an evolved candidate; the inherited C015 delta and the single new C032 delta should be distinguished explicitly. [ref: C031 10ep]
- Treat gate coverage failures as observations and derive the failure model from source and task matrices, not from gate text alone. [ref: C032 10ep]
- Preserve the passing C015 parent rather than inheriting C032's unsuccessful raw-moment assignment. [ref: C032 10ep]
- Transport persistent state covariantly with the actual boundary adapter before mixing it with current-frame statistics. [ref: C032 10ep]
- Do not repeat whitened-Fisher/ordered-QR basis swaps, basis inertia, mask reweighting, scalar covariance gauges, or APG K transport as a substitute for this distinct state-law test. [ref: C032 10ep]
- Serialize candidate-specific activation and effect records through the real lebt_s0.jsonl path on every eligible boundary. [ref: C032 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Will the repair preserve new-class acquisition and avoid C015's known 30ep collapse, rather than merely changing old-class state diagnostics? [ref: C031 10ep]
- Can future experiments collect C032 counters for every pre-onset boundary and correlate them with canonical task-age outcomes without turning telemetry into a training signal? [ref: C031 10ep]
- Does the mixed-frame C_slow update materially contribute to C015/C032 terminal task loss? [ref: C032 10ep]
- Are centre Jacobians an adequate first-order approximation to the nonlinear mapped-cloud covariance at real boundaries? [ref: C032 10ep]
- Does boundary-covariant slow-state transport improve terminal coverage without suppressing new-class acquisition? [ref: C032 10ep]
- Does any short-horizon improvement survive C015's 30ep failure and the two-seed 200ep gate? [ref: C032 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C028 Euclidean frozen-D inverse projection or merely retune its step/acceptance threshold. [ref: C030 10ep]
- Do not alter the historical full-foundation equality test or inherited C015 configuration merely to make the old assertion pass. [ref: C031 10ep]
- Do not inherit C032's pre-onset synchronous raw-moment closure or retune its covariance repair. [ref: C032 10ep]
- Do not repeat C012 ordered-QR whitened-Fisher dispatch, C017 basis inertia, C022 SNR mask reallocation, C016 scalar covariance gauge, or C019 affine covariance substitution. [ref: C032 10ep]
- Do not add APG K transport/reset, cycle-gradient rewiring, inverse QMC projection, A-loss normalization, or a new loss to BOST. [ref: C032 10ep]
- Do not use task IDs, task positions, protocol labels, future information, old-sample replay, extra seeds, or modifications to evaluator, B0, Gate or Controller. [ref: C032 10ep]
- Do not infer mechanism activation from configuration flags, generic diag_counts, in-memory records, unit tests, positive aggregates, or single-seed screening. [ref: C032 10ep]

## Evidence index (knowledge_archive refs)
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
- C032 -> knowledge_archive/C032.md
