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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C039 10ep (ALGORITHM_GATE_FAILED)): "C039 failed P0 coverage 7/10 with active trace-normalized C_slow transport; covariance scale growth persisted. C038 failed P3 coverage 15/20 with thin F margin. C015 passed 10ep but collapsed at 30ep with transport covariance accumulation. The late-chain plasticity deficit (R115/R122/R123) is caused by transport strength, not distillation weight. C031's raw"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C038's immutable diag_counts contain generic apg/lebt/pgq/pgq_eval counters but no RACE-specific residual activation/effect records. [ref: C038 10ep]
- C015 passed 10ep with 8/10 and 16/20 coverage but failed 30ep with P0 d_F_last=-0.43 and coverage 5/10 plus P3 coverage 13/20. [ref: C038 10ep]
- C033 centre-Jacobian C_slow transport produced 10ep P0 coverage 8/10 and P3 14/20; P3 newest-task terminal delta was -3.8. [ref: C038 10ep]
- The current build blends prior C_slow with current normalized within-class scatter, while routed adaptation transports means/covs/covs_raw through the actual A_g before the next build. [ref: C038 10ep]
- The current source's QMC-GC map uses fixed Z, per-class safe Cholesky and A_g under no-grad; the official normalized-Mahalanobis readout is separately preserved by run_h6_reset. [ref: C038 10ep]
- C039 10ep seed0: P0 d_A_last=+1.490, d_A_inc=+0.520, d_F_last=+1.650, coverage 7/10; P3 d_A_last=+1.760, d_A_inc=+0.974, d_F_last=+0.520, coverage 17/20 [ref: C039 10ep]
- C039 diag_counts contain only generic apg/lebt/pgq/pgq_eval counters; no candidate-specific activation records [ref: C039 10ep]
- C015 10ep passed with P0 coverage 8/10 and P3 16/20; 30ep failed with P0 coverage 5/10 and P3 13/20 [ref: C039 10ep]
- C015 30ep P0 raw old-class covariance trace grew from 273.6 (task5) to 605.2 (task9); P3 from 325.8 to 1984.6 [ref: C039 10ep]
- C015's APG support calibration was active (support_installed=1 at all boundaries) but did not prevent covariance accumulation [ref: C039 10ep]
- R115: removing negative peak deficits on tasks 6-9 would leave zero tasks worse than baseline; A_last headroom +1.58 vs official [ref: C039 10ep]
- R123: transport causes late-chain deficit; aligned control without transport learns last two tasks +3.4..+4.0 pp better than official [ref: C039 10ep]
- C008 raw-displacement APG gate passed 10ep/30ep but failed 200ep with A_last=-1.475/-0.720 on P0/P3 [ref: C039 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- Local-Jacobian covariance substitution preserves old-class support is rejected by C021's early-task and F_last collapse. [ref: C037 10ep]
- A post-hoc Euclidean inverse-QMC projection improves the stability-plasticity tradeoff is rejected by C028's severe early-task losses and P3 coverage 8/20. [ref: C037 10ep]
- Positive aggregate signed deltas imply terminal task coverage is repeatedly falsified by C037, C031 and C032. [ref: C037 10ep]
- : [ref: C037 10ep]
- The specific C038 hypothesis that bounded target-residual mean/covariance augmentation is sufficient for strict 10ep coverage is rejected by P3 coverage 15/20, without claiming verified residual activation or rejecting every residual statistic. [ref: C038 10ep]
- C033's centre-Jacobian C_slow transport was sufficient to preserve C015 terminal coverage: rejected by P3 14/20 and newest-task loss, not a rejection of all covariant slow-state updates. [ref: C038 10ep]
- Six positive aggregate signed deltas imply terminal task coverage: falsified again by C038 and C033. [ref: C038 10ep]
- C015's 10ep pass is sufficient evidence of 30ep durability: falsified by its P0 sign flip and coverage collapse. [ref: C038 10ep]
- C039: trace-normalized full-support QMC C_slow transport is sufficient for strict 10ep coverage — rejected by P0 coverage 7/10 [ref: C039 10ep]
- C038: bounded target-residual mean/covariance augmentation is sufficient for strict 10ep coverage — rejected by P3 coverage 15/20 [ref: C039 10ep]
- C015: max-normalized P_old calibration prevents 30ep coverage collapse — rejected by P0 5/10 and P3 13/20 at 30ep [ref: C039 10ep]
- C008: raw-displacement monotone APG release preserves A_last/A_inc at 200ep — rejected by P0 d_A_last=-1.475, P3 d_A_last=-0.720 [ref: C039 10ep]
- Six positive aggregate signed deltas imply terminal task coverage — falsified by C037, C038, C039 [ref: C039 10ep]
- 9 [ref: C039 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Inspect oldest/interspersed and newest terminal task deltas alongside all six canonical metrics at every budget. [ref: C038 10ep]
- Keep C015's training, QMC-GC, APG and official readout intact when testing a single LEBT state object. [ref: C038 10ep]
- Transport strength decay must be based on discriminative subspace occupancy, not raw class count [ref: C039 10ep]
- Active mechanism != effective mechanism: verify both activation counters and terminal coverage [ref: C039 10ep]
- Covariance accumulation is a transport feedback effect, not a readout effect (readout is scale-invariant) [ref: C039 10ep]
- Late-chain plasticity deficit requires long-horizon validation; 10ep pass does not predict 30ep survival [ref: C039 10ep]
- Single-factor isolation is essential: C040 changes only the transport decay function, not support weights, losses, or evaluation [ref: C039 10ep]
- Eigenvalue analysis of between-class scatter provides a protocol-generic measure of discriminative subspace occupancy [ref: C039 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Will C015 avoid the 30ep/200ep regression observed in C009/C008? [ref: C015 design]
- Do finite unit-trace C_slow updates improve oldest/interspersed terminal tasks at 30ep and on both 200ep seeds? [ref: C038 10ep]
- Will the retained evidence path preserve complete c039 records, unlike C033/C038's generic-only bundles? [ref: C038 10ep]
- Does effective rank of Sb eigenvalues provide a better decay signal than raw class fraction? [ref: C039 10ep]
- Will cubic decay on effective rank preserve early retention while recovering late plasticity? [ref: C039 10ep]
- Does the eigenvalue spectrum of Sb show meaningful discriminative structure across protocols? [ref: C039 10ep]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Is the 90% coverage threshold for effective rank optimal, or does it need protocol-specific tuning? [ref: C039 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C033 centre-Jacobian C_slow transport or an unnormalized scalar-dose variant. [ref: C038 10ep]
- Do not repeat C016 scalar covariance gauges, C021 tangent covariance replacement, C026 mean closure or C032 raw-moment synchronization. [ref: C038 10ep]
- Do not repeat C007/C012/C017 basis changes or C022 SNR mask reweighting as a new candidate. [ref: C038 10ep]
- Do not introduce task IDs, protocol-specific parameters, replay, future information, extra seeds, readout changes or protected-file edits. [ref: C038 10ep]
- Do not repeat C031's raw class fraction decay without subspace-aware modification [ref: C039 10ep]
- Do not repeat C008's raw-displacement monotone APG release [ref: C039 10ep]
- Do not repeat C039's trace-normalized C_slow transport without addressing covariance scale growth [ref: C039 10ep]
- Do not repeat C038's residual mean/covariance augmentation [ref: C039 10ep]
- Do not infer activation from generic counters alone; require candidate-specific diagnostics [ref: C039 10ep]
- Do not modify readout, evaluation, B0, Gate, or protected files [ref: C039 10ep]

## Evidence index (knowledge_archive refs)
- C028 -> knowledge_archive/C028.md
- C029 -> knowledge_archive/C029.md
- C030 -> knowledge_archive/C030.md
- C031 -> knowledge_archive/C031.md
- C032 -> knowledge_archive/C032.md
- C033 -> knowledge_archive/C033.md
- C034 -> knowledge_archive/C034.md
- C035 -> knowledge_archive/C035.md
- C036 -> knowledge_archive/C036.md
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
- C039 -> knowledge_archive/C039.md
