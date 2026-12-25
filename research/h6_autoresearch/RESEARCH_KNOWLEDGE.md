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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C036 30ep (ALGORITHM_GATE_FAILED)): "C036 passed 10ep but failed 30ep with P0 d_F_last=-0.430 and coverage 5/10 plus P3 coverage 13/20. Its matrices are byte-identical to C015 at both stages and protocols, so the self-distance gauge changed no predictions and leaves the upstream retention defect unresolved. C037 therefore moves from readout scaling to adaptation-time A-map optimization: persist"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C035's immutable diag_counts.json contains only generic apg/lebt/pgq/pgq_eval counters; no c035_reactivation_ca_* diagnostic survives. [ref: C035 30ep]
- ca_protect_gate (bicyc_lebt.py:70) is clamp(1-0.08*minmax(ca),0.5,1); gate in [0.92,1.0], min-max normalized so only Ca ranking matters. [ref: C035 30ep]
- In the current worktree class_ca_states=zeros(100) has no production writer (C035's writer was reverted), so the Ca gate is exactly 1 on the C015 base. [ref: C035 30ep]
- C015 30ep old-class covariance trace grew (P0 273.6->605.2, P3 325.8->1984.6) with flat between-class scatter; old SNR fell (P0 0.525->0.265). [ref: C035 30ep]
- C016's scalar covariance birth-trace gauge on the QMC cloud was active from task 5 yet reduced 10ep coverage to P0 7/10, P3 12/20. [ref: C035 30ep]
- C015 per-task 30ep terminal deltas are broad: P0 [1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5] with five negative tasks. [ref: C035 30ep]
- C036 30ep P0 signed deltas were d_A_last=+0.020, d_A_inc=+0.2681865079, d_F_last=-0.430 with coverage 5/10; P3 deltas were +1.350/+0.3458424192/+0.280 with coverage 13/20. [ref: C036 30ep]
- Read-only immutable-evidence diffs show C036 and C015 acc_tag matrices are byte-identical for P0 and P3 at both 10ep and 30ep. [ref: C036 30ep]
- C036 immutable diag_counts contain only generic apg/lebt/pgq/pgq_eval counters, so candidate-specific gauge activation cannot be established from the retained bundle. [ref: C036 30ep]
- The C036 source gauge scales only eval-time inverse covariances and leaves training, transport, and stored moments unchanged. [ref: C036 30ep]
- Current C015-base adaptation constructs a fresh SGD optimizer and MultiStepLR in both routed and unrouted routes, with momentum=0.9, weight_decay=5e-4, and no second-moment state. [ref: C036 30ep]
- C020 cosine-gated momentum carry and C025 support-projected momentum carry failed strict 10ep coverage; C030 identity-risk normalization also reduced coverage and damaged older P3 tasks. [ref: C036 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- x [ref: C033 10ep]
- k [ref: C033 10ep]
- 4 [ref: C033 10ep]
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
- The specific claim that C036's clamped per-class self-distance gauge would improve terminal retention is falsified in effect: all archived C036 task accuracies equal C015 at 10ep and 30ep. [ref: C036 30ep]
- The assumption that implementing a per-class inverse-covariance gauge necessarily changes Mahalanobis decisions is falsified by the identical P0/P3 matrices; this does not settle whether self-distance miscalibration is a binding upstream cause. [ref: C036 30ep]
- The claim that full, cosine-gated, or support-projected momentum continuity is sufficient for strict terminal coverage is falsified by C005/C020/C025, without rejecting direction-free optimizer-state continuity. [ref: C036 30ep]
- The claim that identity-risk normalization of the A-map objective preserves C015's strict screen is falsified by C030's P3 d_F_last=-0.630 and reduced P0/P3 coverage. [ref: C036 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- Every new mechanism needs candidate-specific diagnostics that survive evidence sync; generic counters cannot establish activation. [ref: C035 30ep]
- Diff complete acc_tag matrices before attributing benefit or harm to an eval-only mechanism; equal aggregates can hide zero prediction changes. [ref: C036 30ep]
- A per-class scaling is not automatically a decision-relevant intervention: common scaling leaves Mahalanobis argmin unchanged, and generic counters do not prove numerical activation. [ref: C036 30ep]
- Do not transport stale gradient direction merely to obtain optimizer continuity; test independent state components such as second moments with fresh momentum. [ref: C036 30ep]
- Preserve parent SGD exactly under uniform second moments and bound coordinate amplification so a new preconditioner does not become an uncontrolled global dose change. [ref: C036 30ep]
- Evaluate oldest-half and per-task terminal deltas alongside all six canonical deltas because late-task acquisition can conceal early-task damage. [ref: C036 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will non-degenerate Ca persist at 30ep and 200ep without reproducing C015's coverage collapse or an A_inc/plasticity tradeoff? [ref: C034 10ep]
- What were C036's actual per-class g and clamp distributions, and was the path disabled, commonly scaled, or simply unable to flip argmin decisions? The retained bundle cannot distinguish these possibilities. [ref: C036 30ep]
- Are real routed and unrouted A-map gradient second moments sufficiently anisotropic and persistent for curvature-only continuity to affect transport composition? [ref: C036 30ep]
- Does persistent curvature from the unrouted objective remain useful after LEBT routing begins, or does the change in gradient distribution make the shared metric harmful? [ref: C036 30ep]
- Can bounded second-moment continuity improve oldest-task retention at 30ep and 200ep without reducing newest-task acquisition or A_inc? [ref: C036 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C016 scalar covariance-scale gauges on the QMC sampling cloud; active but coverage-reducing. [ref: C035 30ep]
- Do not repeat C036's self-distance inverse-covariance gauge or infer its activation from generic counters after the byte-identical C015 matrices. [ref: C036 30ep]
- Do not repeat C035 min-max/clamped Ca distance gates or other readout scalings without first proving that predictions can change. [ref: C036 30ep]
- Do not repeat C005 unconditional, C020 cosine-gated, or C025 support-projected momentum carry; C037 exports no momentum. [ref: C036 30ep]
- Do not repeat C030 identity-risk A-loss normalization or another global dose rescaling and present it as curvature continuity. [ref: C036 30ep]
- Do not repeat scalar QMC covariance gauges, affine-anchor variants, or APG weight tweaks as a substitute for testing the new second-moment mechanism. [ref: C036 30ep]
- Do not use task IDs, protocol-specific parameters, future data, replay, fixed-epoch candidate rules, or changes to B0, canonical evaluation, Gate, or protected tools. [ref: C036 30ep]

## Evidence index (knowledge_archive refs)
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
- C036 -> knowledge_archive/C036.md
