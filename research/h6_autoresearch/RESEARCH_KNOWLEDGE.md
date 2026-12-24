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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C033 10ep (ALGORITHM_GATE_FAILED)): "C033 retained all six positive 10ep aggregate deltas but failed P3 terminal coverage at 14/20. Relative to C015, P0 changed only slightly while P3 lost 0.440 A_last, 0.004453 A_inc, 0.410 d_F_last and two covered tasks. Its immutable bundle lacks C033-specific transport records, so centre-Jacobian activation magnitude is unverified. C034 therefore returns to"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C032-minus-C015 P3 terminal changes were negative on 12 of 20 tasks; C032 did not recover C015's 16/20 P3 coverage. [ref: C032 10ep]
- C032 evidence commit 7e725366c4bda290384acc2cfe0e8f87198a75b1 contains only generic apg/lebt/pgq/pgq_eval activation counts, not candidate-specific raw-write records. [ref: C032 10ep]
- C015 passed 10ep with coverage 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10, plus P3 coverage 13/20. [ref: C032 10ep]
- Base lebt_controller.py computes C_slow=tau*C_slow+(1-tau)*Sig_n, while bicyc_lebt.py transports old-class moments through A_g without transforming C_slow. [ref: C032 10ep]
- Worktree c7032156761d231220a568ef25ccfca748b83e0b is algorithmically identical to C015 parent 7dfec3241f237c271ae61f773497d01d52c36b6f; C032 is not inherited. [ref: C032 10ep]
- C033 10ep P0 signed deltas were +1.490 A_last, +0.518976 A_inc and +1.750 d_F_last with coverage 8/10. [ref: C033 10ep]
- C033 10ep P3 signed deltas were +1.500 A_last, +0.904910 A_inc and +0.330 d_F_last, but coverage was 14/20 below the required 16/20. [ref: C033 10ep]
- Relative to C015, C033 P3 changed by -0.440 A_last, -0.004453 A_inc and -0.410 d_F_last, with terminal coverage falling from 16/20 to 14/20. [ref: C033 10ep]
- C033-minus-B0 P3 terminal deltas were negative on tasks 8, 11, 13, 14, 17 and 19; the newest-task delta was -3.8 against B0 and -1.2 against C015. [ref: C033 10ep]
- The C033 evidence bundle contains generic apg/lebt/pgq/pgq_eval counts but no candidate-specific centre-Jacobian or C_slow transport counters. [ref: C033 10ep]
- The current transport-aware source computes backbone feature gradient P^T g_plastic + g_transport; the plastic CE/AC channel is APG-routed and the transport channel is added unmodified. [ref: C033 10ep]
- C015 passed 10ep but its archived 30ep postmortem reports P0 d_F_last -0.43 and coverage 5/10 plus P3 coverage 13/20, so short-horizon success is not long-horizon evidence. [ref: C033 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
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
- C033's specific centre-Jacobian C_slow transport was sufficient to preserve C015's strict 10ep terminal coverage: this is falsified by P3 coverage 14/20 versus C015's 16/20, without rejecting every possible covariant transport. [ref: C033 10ep]
- Six strictly positive aggregate signed deltas imply adequate per-task retention: C033 again falsifies this inference through its independent P3 coverage failure. [ref: C033 10ep]
- A downstream persistent-state correction can be assumed effective merely because generic APG/LEBT/PGQ counters are nonzero and official outcomes changed: the missing C033-specific records make that inference invalid. [ref: C033 10ep]
- z [ref: C033 10ep]
- x [ref: C033 10ep]
- k [ref: C033 10ep]
- 4 [ref: C033 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Do not repeat whitened-Fisher/ordered-QR basis swaps, basis inertia, mask reweighting, scalar covariance gauges, or APG K transport as a substitute for this distinct state-law test. [ref: C032 10ep]
- Serialize candidate-specific activation and effect records through the real lebt_s0.jsonl path on every eligible boundary. [ref: C032 10ep]
- Evaluate terminal task vectors and coverage independently of aggregate deltas before selecting the next mechanism. [ref: C033 10ep]
- Distinguish changed outcomes from verified activation of the intended mathematical operator; preserve candidate-specific diagnostics. [ref: C033 10ep]
- Do not inherit a failed candidate when the declared development parent is the stronger C015 checkpoint. [ref: C033 10ep]
- An APG intervention should specify which gradient channel changes, which parameter gradients remain untouched, and how plasticity loss is observed. [ref: C033 10ep]
- A useful long-horizon candidate needs a mechanism-specific trajectory and an age-indexed terminal prediction, not only a 10ep target. [ref: C033 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Does any short-horizon improvement survive C015's 30ep failure and the two-seed 200ep gate? [ref: C032 10ep]
- How frequent and large are negative per-sample inner products between APG-routed plastic gradients and transport gradients on real H6-AR batches? [ref: C033 10ep]
- Does removing that opposition improve old-task terminal margins without suppressing newest-task acquisition and A_inc? [ref: C033 10ep]
- Can a feature-space non-conflict guarantee produce useful backbone parameter updates despite the unknown backbone Jacobian metric? [ref: C033 10ep]
- Will any short-budget coverage gain survive C015's 30ep failure mode and the two-seed 200ep Gate? [ref: C033 10ep]
- Will the official server run_dir APG JSONL remain available for postmortem task-end analysis, or will external cleanup leave activation evidence unavailable? [ref: C033 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not add APG K transport/reset, cycle-gradient rewiring, inverse QMC projection, A-loss normalization, or a new loss to BOST. [ref: C032 10ep]
- Do not infer mechanism activation from configuration flags, generic diag_counts, in-memory records, unit tests, positive aggregates, or single-seed screening. [ref: C032 10ep]
- Do not inherit or retune C033 BOST centre-Jacobian C_slow transport as if its P3 coverage failure had not occurred. [ref: C033 10ep]
- Do not repeat C008 monotone exposure, C018 K transport, C023 K/P reset or C024 static current-class nullspace release under a new name. [ref: C033 10ep]
- Do not change C015 support/P_old calibration, QMC-GC closure, A-map objectives, LEBT routing or the official readout in this single-factor candidate. [ref: C033 10ep]
- Do not infer mechanism activation or benefit from configuration flags, generic diag_counts, unit tests or six positive aggregate deltas alone. [ref: C033 10ep]
- Do not use task IDs, task positions, protocol labels, future information, old-image replay, extra seeds or modifications to B0, evaluator, Gate or Controller. [ref: C033 10ep]

## Evidence index (knowledge_archive refs)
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
- C033 -> knowledge_archive/C033.md
