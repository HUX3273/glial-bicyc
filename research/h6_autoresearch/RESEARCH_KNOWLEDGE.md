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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C034 10ep (ALGORITHM_GATE_FAILED)): "C034 retained six positive 10ep aggregate deltas but terminal coverage fell to P0 7/10 and P3 13/20, with every aggregate delta weaker than C015 and P3's newest terminal delta at -3.0 versus B0. Its bundle lacks candidate-specific conflict-projection records, so activation and causal attribution remain unresolved. C035 therefore preserves C015's learning/tra"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C033-minus-B0 P3 terminal deltas were negative on tasks 8, 11, 13, 14, 17 and 19; the newest-task delta was -3.8 against B0 and -1.2 against C015. [ref: C033 10ep]
- The C033 evidence bundle contains generic apg/lebt/pgq/pgq_eval counts but no candidate-specific centre-Jacobian or C_slow transport counters. [ref: C033 10ep]
- The current transport-aware source computes backbone feature gradient P^T g_plastic + g_transport; the plastic CE/AC channel is APG-routed and the transport channel is added unmodified. [ref: C033 10ep]
- C015 passed 10ep but its archived 30ep postmortem reports P0 d_F_last -0.43 and coverage 5/10 plus P3 coverage 13/20, so short-horizon success is not long-horizon evidence. [ref: C033 10ep]
- C034 10ep seed0 produced P0 deltas +1.310 A_last, +0.420837 A_inc, +1.710 d_F_last with 7/10 coverage, and P3 deltas +1.570, +0.855736, +0.270 with 13/20 coverage; all aggregates were positive but both coverage gates failed. [ref: C034 10ep]
- Relative to C015, C034 lost 0.130/0.370 A_last delta on P0/P3, 0.048258/0.053627 A_inc delta, 0.020/0.470 d_F_last delta, and one/three covered tasks; P3 task 19 had terminal delta -3.0 against B0. [ref: C034 10ep]
- C034 immutable Evidence commit fce0e70f667673124562e0743fab327f30736663 contains generic apg/lebt/pgq/pgq_eval counts but no C034-specific conflict or removed-norm records. [ref: C034 10ep]
- C015 passed 10ep at P0 8/10 and P3 16/20 but failed 30ep with P0 d_F_last=-0.43 and 5/10 coverage plus P3 13/20 coverage. [ref: C034 10ep]
- At base 2e083453bab294b6b82b7c9c1698ed269c924fa5, class_ca_states is initialized to zeros and no production writer exists; ca_protect_gate is therefore exactly one. [ref: C034 10ep]
- The current source already provides detached per-class pattern completion through _reactivation(z_new, old_means), and _evaluate_raw_gate consumes class_ca_states using bounded multiplicative distance gates. [ref: C034 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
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
- C033's specific centre-Jacobian C_slow transport was sufficient to preserve C015's strict 10ep terminal coverage: this is falsified by P3 coverage 14/20 versus C015's 16/20, without rejecting every possible covariant transport. [ref: C033 10ep]
- Six strictly positive aggregate signed deltas imply adequate per-task retention: C033 again falsifies this inference through its independent P3 coverage failure. [ref: C033 10ep]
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

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Do not inherit a failed candidate when the declared development parent is the stronger C015 checkpoint. [ref: C033 10ep]
- A useful long-horizon candidate needs a mechanism-specific trajectory and an age-indexed terminal prediction, not only a 10ep target. [ref: C033 10ep]
- Preserve C015's successful parent mechanisms and evaluate terminal task vectors independently of aggregate deltas before choosing an intervention. [ref: C034 10ep]
- Do not infer candidate-specific activation from generic counters or changed outcomes; every new mechanism needs an auditable state/effect path. [ref: C034 10ep]
- A readout protection rule must avoid systematically assigning newborn classes the least favorable prior, particularly after C034's P3 newest-task loss. [ref: C034 10ep]
- Short-budget success requires an explicit 30ep/200ep trajectory prediction and per-seed coverage evaluation, not an assumption of persistence. [ref: C034 10ep]
- A verified dormant state is a cleaner single-factor target than stacking another transport or gradient modification on an already interacting H6 system. [ref: C034 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Will the official server run_dir APG JSONL remain available for postmortem task-end analysis, or will external cleanup leave activation evidence unavailable? [ref: C033 10ep]
- Does native pattern-completion reactivation identify classes that benefit from a small readout advantage, rather than merely feature-space similarity? [ref: C034 10ep]
- Will lower-median birth assignment preserve newest-task acquisition while broadening old-task terminal coverage on both protocols? [ref: C034 10ep]
- Will non-degenerate Ca persist at 30ep and 200ep without reproducing C015's coverage collapse or an A_inc/plasticity tradeoff? [ref: C034 10ep]
- Will raw C035 JSONL diagnostics remain available for fine-grained postmortem analysis, given that protected evidence synchronization retains only generic counts? [ref: C034 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not inherit or retune C033 BOST centre-Jacobian C_slow transport as if its P3 coverage failure had not occurred. [ref: C033 10ep]
- Do not use task IDs, task positions, protocol labels, future information, old-image replay, extra seeds or modifications to B0, evaluator, Gate or Controller. [ref: C033 10ep]
- Do not retune C034 TCP-APG or relabel another per-sample gradient projector as a new candidate without resolving its activation evidence and parent regressions. [ref: C034 10ep]
- Do not assign zero or minimum Ca automatically to newborn classes, which would hard-code an anti-new readout prior. [ref: C034 10ep]
- Do not use class age, task index, protocol identity, future accuracy, replay, or a fixed epoch schedule to control Ca. [ref: C034 10ep]
- Do not change QMC-GC, A-map objectives, LEBT routing, APG support/P_old, losses, official metrics, B0, Gate, or seed policy in this single-factor candidate. [ref: C034 10ep]
- Do not claim mechanism activation or scientific benefit from generic counters, unit tests, positive aggregate deltas, or single-seed screening alone. [ref: C034 10ep]

## Evidence index (knowledge_archive refs)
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
- C033 -> knowledge_archive/C033.md
- C034 -> knowledge_archive/C034.md
