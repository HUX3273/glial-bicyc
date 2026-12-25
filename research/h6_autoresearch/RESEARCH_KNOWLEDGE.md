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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C035 30ep (ALGORITHM_GATE_FAILED)): "C035 (reactivation-Ca readout) failed 30ep with P0 d_F_last=-0.43, P0 coverage 5/10, P3 13/20. Decisive new finding: C035's 30ep P0 and P3 acc_tag matrices are identical cell-for-cell to its parent C015, so its Ca mechanism changed zero predictions. Source math explains why: ca_protect_gate is min-max normalized and clamped to [0.92,1] (beta=0.08), so it can"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C034 immutable Evidence commit fce0e70f667673124562e0743fab327f30736663 contains generic apg/lebt/pgq/pgq_eval counts but no C034-specific conflict or removed-norm records. [ref: C034 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and 5/10 coverage plus P3 13/20 coverage. [ref: C034 10ep]
- At base 2e083453bab294b6b82b7c9c1698ed269c924fa5, class_ca_states is initialized to zeros and no production writer exists; ca_protect_gate is therefore exactly one. [ref: C034 10ep]
- The current source already provides detached per-class pattern completion through _reactivation(z_new, old_means), and _evaluate_raw_gate consumes class_ca_states using bounded multiplicative distance gates. [ref: C034 10ep]
- C035 30ep P0 and P3 acc_tag_matrix are identical cell-for-cell to C015 30ep (Evidence commits e046e0ba and f1c52725); C035 changed zero predictions. [ref: C035 30ep]
- C035 30ep failed v3_strict: P0 d_A_last=+0.020, d_A_inc=+0.268187, d_F_last=-0.430, coverage 5/10; P3 +1.350/+0.345842/+0.280, coverage 13/20. [ref: C035 30ep]
- C035's immutable diag_counts.json contains only generic apg/lebt/pgq/pgq_eval counters; no c035_reactivation_ca_* diagnostic survives. [ref: C035 30ep]
- ca_protect_gate (bicyc_lebt.py:70) is clamp(1-0.08*minmax(ca),0.5,1); gate in [0.92,1.0], min-max normalized so only Ca ranking matters. [ref: C035 30ep]
- In the current worktree class_ca_states=zeros(100) has no production writer (C035's writer was reverted), so the Ca gate is exactly 1 on the C015 base. [ref: C035 30ep]
- C015 30ep old-class covariance trace grew (P0 273.6->605.2, P3 325.8->1984.6) with flat between-class scatter; old SNR fell (P0 0.525->0.265). [ref: C035 30ep]
- C016's scalar covariance birth-trace gauge on the QMC cloud was active from task 5 yet reduced 10ep coverage to P0 7/10, P3 12/20. [ref: C035 30ep]
- C015 per-task 30ep terminal deltas are broad: P0 [1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5] with five negative tasks. [ref: C035 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- j [ref: C032 10ep]
- A downstream persistent-state correction can be assumed effective merely because generic APG/LEBT/PGQ counters are nonzero and official outcomes changed: the missing C033-specific records make that inference invalid. [ref: C033 10ep]
- z [ref: C033 10ep]
- x [ref: C033 10ep]
- k [ref: C033 10ep]
- 4 [ref: C033 10ep]
- The deployed C034 TCP-APG candidate was sufficient to preserve C015's strict 10ep terminal coverage: this is falsified by P0 7/10 versus 8/10 and P3 13/20 versus 16/20, without rejecting every possible conflict projection. [ref: C034 10ep]
- Six strictly positive aggregate deltas imply adequate per-task terminal retention: C034 again falsifies that inference on both protocols. [ref: C034 10ep]
- Generic APG activity can establish that C034's intended per-sample conflict mechanism was active and effective: the missing candidate-specific diagnostics falsify that evidentiary inference. [ref: C034 10ep]
- C015's strict 10ep coverage success was sufficient evidence of 30ep stability: its 30ep P0 sign flip and coverage collapse falsify that inference. [ref: C034 10ep]
- ( [ref: C034 10ep]
- 8 [ref: C034 10ep]
- 7 [ref: C034 10ep]
- ) [ref: C034 10ep]
- _ [ref: C034 10ep]
- C035's hypothesis that recomputing old-class Ca from reactivation and assigning newborns a median prior would improve terminal coverage is falsified in effect: its 30ep matrices are identical to C015, so the mechanism was inert, not beneficial. [ref: C035 30ep]
- The assumption that a min-max-normalized, clamp(beta=0.08) multiplicative distance gate can materially change Mahalanobis argmax readout is falsified: it only acts when competing raw distances are within ~8.7%. [ref: C035 30ep]
- C016's hypothesis that scalar covariance scale is the binding retention lever is falsified at 10ep: active cloud gauge reduced coverage. [ref: C035 30ep]
- + [ref: C035 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- A verified dormant state is a cleaner single-factor target than stacking another transport or gradient modification on an already interacting H6 system. [ref: C034 10ep]
- Byte-identical terminal matrices are the strongest possible evidence that a readout mechanism is inert; always diff acc_tag against the parent before mechanistic attribution. [ref: C035 30ep]
- A min-max-normalized, tightly clamped multiplicative gate on distances is mathematically near-inert for argmax readout; verify a mechanism can actually flip predictions before running it. [ref: C035 30ep]
- The live readout decision variable is the per-class Mahalanobis covariance normalization, not the Ca gate or the QMC cloud scale. [ref: C035 30ep]
- Eval-only interventions cannot degrade acquisition the way sampling-cloud perturbations (C016) did; isolate retention fixes from the training/transport path. [ref: C035 30ep]
- Every new mechanism needs candidate-specific diagnostics that survive evidence sync; generic counters cannot establish activation. [ref: C035 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Will non-degenerate Ca persist at 30ep and 200ep without reproducing C015's coverage collapse or an A_inc/plasticity tradeoff? [ref: C034 10ep]
- Will raw C035 JSONL diagnostics remain available for fine-grained postmortem analysis, given that protected evidence synchronization retains only generic counts? [ref: C034 10ep]
- Does the readout covariance S_c=norm_cov(sym(shrink_cov(Sigma,3))) actually produce self-distances that depart from D on real P0/P3 data (i.e. is g_c materially non-unit)? [ref: C035 30ep]
- Is self-distance mis-calibration a binding cause of the 30ep coverage collapse, or only a downstream symptom of upstream representation drift? [ref: C035 30ep]
- Does the correlation (norm_cov) normalization preserve the tr(S^-1 Sigma)=D identity, or must the gauge target be re-derived under correlation scaling? [ref: C035 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not claim mechanism activation or scientific benefit from generic counters, unit tests, positive aggregate deltas, or single-seed screening alone. [ref: C034 10ep]
- Do not repeat C035-style min-max+clamp multiplicative distance gates for readout retention; they are provably near-inert. [ref: C035 30ep]
- Do not repeat C016 scalar covariance-scale gauges on the QMC sampling cloud; active but coverage-reducing. [ref: C035 30ep]
- Do not re-enter closed families (affine anchors C001-C004, basis geometry C007/C012/C017, APG release C008, separability gate C009, transport residuals C010/C011, QMC closure C026/C032, C_slow transport C033, TCP-APG C034) without a materially new mathematical object. [ref: C035 30ep]
- Do not infer mechanism activation or benefit from generic counters or positive aggregate deltas; require candidate-specific diagnostics and per-task terminal coverage. [ref: C035 30ep]
- Do not use task_id, task position, protocol label, future info, replay, or fixed-epoch schedules; do not modify protected evaluator/B0/Gate/Controller files. [ref: C035 30ep]

## Evidence index (knowledge_archive refs)
- C024 -> knowledge_archive/C024.md
- C025 -> knowledge_archive/C025.md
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
