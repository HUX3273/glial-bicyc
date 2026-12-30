# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=128; latest=C128; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C121 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=d6e0243b3989 | 因果: Solving the routed refit objective (routed targets U* = x  | 干预: Boundary refit linear output layer closure in bicyc_lebt.Appr. | 变化: W_LS = (HH + lam0 I)^{-1} HY* with routed target
- C122 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=4befe30fe9cf | 因果: Alternating variable projection on the routed refit object | 干预: Boundary refit adapter trunk and linear output layer in bicyc_ | 变化: W^(r) = (HH(theta_T^(r)) + lam0 I)^{-1} HY*(thet
- C123 [stage10_failed|10ep:GUARD_FAILED] sha=6d6c4e672495 | 因果: Restoring the measured lost fraction of the ridge-affine t | 干预: Boundary state-write map A_g in bicyc_lebt.Appr._adapt_routed  | 变化: A_g(x) -> A_OCT(x) = x + (1-w)(adapter(x)-x)P + 
- C124 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=2e94b3fe0a0d | 因果: Subtracting the shift-free prototype-cloud centrality bias | 干预: Canonical readout distance matrix in bicyc.Appr.eval (bayes br | 变化: q_c(u) -> q_c(u) - (kappa_c - mean_{c'} kappa_{c
- C125 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=73431cbeb3c2 | 因果: Restoring the transported old-class cohort's unit-sphere a | 干预: Stored old-class prototype means self.means[:n_old] after the  | 变化: mu_c(s) = mubar' + s (mu'_c - mubar'), s = uniqu
- C126 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=db16338d501b | 因果: Tempering the newborn covariance shape at birth by the sta | 干预: Newborn rows of self.covs written by bicyc_lebt.Appr.create_di | 变化: cov' = m V diag(lambda_i^gamma / mean_j lambda_j
- C127 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C128 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C124] C124 HCR hypothesis that subtracting the shift-free per-class prototype-cloud centrality bias kappa_c - mean(kappa) (weight 1) fro
- [C124] The C123 OCT scatter-contraction premise (that the deployed boundary map contracts the stored prototype cloud's scatter at the ope
- [C124] Do not re-submit C124's per-class centrality score offset (kappa_c - mean kappa at weight 1) as a readout-competition fix: 10ep P0
- [C124] Do not re-submit C123's scatter-ratio-gated affine-teacher blend as-is: its dose vanished (oct_w=0 on P0) because the deployed tra

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C124] What are the real per-boundary adg_disp_pre, adg_disp_post, adg_factor and adg_hub_after values on CIFAR-100 H6-AR at 10/30/200ep,
- [C124] What are the real newborn-covariance precision condition numbers cond(P_c) and trace excess tr(P_c)/S at birth on 10/30/200ep, and
[frontier compacted; see mechanism_fingerprints.json]
<!-- CURRENT_RESEARCH_FRONTIER_END -->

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C126 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C126 (NPCT, newborn covariance spectral tempering at birth, sha db16338d501b, parent C122 4befe30f) and sibling C125 (ADG, transported-prototype angular dispersion gauge, sha 73431cbeb3c2, parent C122). C126 failed the 10ep seed0 screening gate as an ALGORITHM_GATE_FAILED (not a crash): P0 d_A_inc -1.1396, P3 d_A_inc -0."

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- Evidence commit 2ca43bc4a141473127b386dde87502f9c5e5b145 was synced and verified for C010 10ep. [ref: C010 10ep]
- C125 (ADG, sha 73431cbeb3c2) 10ep seed0 ALGORITHM_GATE_FAILED on coverage only (P3 15/20) with all six signed deltas positive. [ref: C126 10ep]
- C122 (AVP, sha 4befe30fe9cf) 200ep seeds [0,1] ALGORITHM_GATE_FAILED: P0 +1.0202/+0.2350/+1.1750 coverage 6/10 both seeds; P3 +0.0301/-0.4300/+3.9200 coverage 8/20 (s0) and 11/20 (s1); P3 s0 diagonal delta -2.0 (t5) .. -19.6 (t18), one-hop recovery t15 45.8 -> 60.4, t16 49.4 -> 60.4, t18 42.2 -> 51.0; row mean 42.47 vs B0 42.72. [ref: C126 10ep]
- C074 200ep P3 s0 pgq_eval telemetry (labels swapped in file; decoded by old_count/new_count): newborn queries classified as old 13.4% (stage 1) -> 42-50% (stages 15-19); old queries classified as newborn 4.4-9.8%; stage 19 per-class newborn accuracy 33/49/81/54/53% with margins -62.9/-15.1/+80.9/+3.3/+21.4. [ref: C126 10ep]
- Source fact (base fe4a04f36): the deployed readout on LEBT-active tasks is _evaluate_raw_gate (raw features, no L2 normalisation, dist = (u-m)^T covs_inverted (u-m), ca_protect_gate with class_ca_states all zeros => gate 1.0); create_distributions pools f(x) and f(flip(x)) into each prototype; h6_c074_ttfc is consulted only in bicyc.Appr.eval, which is ... [ref: C126 10ep]
- C074 200ep apg_s0.jsonl: K_trace P3 1.10e5 (t4) -> 4.45e6 (t19), q_mean 1.23 -> 9.98; P0 1.35e5 -> 2.49e5, q 1.50 -> 2.40; mean KD/CE feature-gradient norm ratio P3 0.38 (t6) -> 1.14 (t19), P0 0.43 (t6) -> 0.87 (t9). [ref: C126 10ep]
- C122 diag_counts ttfc_flip_dist_mean_delta: 10ep 0.505 P0 / 0.440 P3; 30ep 0.721 / 0.692; 200ep 0.576 P0 / 0.760 P3 s0. [ref: C126 10ep]
- Server CPU verification this round (fresh /tmp/h6_c127task_c127_r1 and /tmp/h6_c127task_c128_r1, base fe4a04f36 archive + 12-file payload each, SHA256 0 mismatches, remote AST rc=0, dirs removed rc=0): C127 new tests 7/7 OK, 18-module regression 126/126 OK; C128 new tests 7/7 OK, 18-module regression 126/126 OK. [ref: C126 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- + [ref: C035 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- < [ref: C094 10ep]
- Inherited H6-AR mechanisms (TTFC two-view readout, LEBT whitened-class-centre routing from t>=5, APG old-class projection from t>=6 with support refresh and separability gate, QMC-GC transport, affine support teacher, C120/C122 boundary closures) stayed active in all four C122 200ep cells without preventing the late-task newborn diagonal collapse. [ref: C124 10ep]
- C126 NPCT hypothesis that tempering the newborn covariance spectrum at birth with gamma = 1/(1 + ln cond(P_c)) removes the newborn metric handicap is falsified at 10ep seed0: P0 5/10 with d_A_inc -1.1396 and P3 12/20 with d_A_inc -0.4265. Because gamma is already ~0.25 at cond 20, the dose was not a no-op at the screen; this falsifies the unreferenced ... [ref: C126 10ep]
- C125 ADG hypothesis that restoring the transported old-class cohort's unit-sphere angular dispersion lifts 10ep coverage is not supported: P3 15/20 with all six signed deltas positive (coverage-only failure). [ref: C126 10ep]
- The working assumption that readout/view alignment has been exhausted by C074 TTFC and C076 VMMP is not supported by the source: neither mechanism was wired into the deployed LEBT readout (_evaluate_raw_gate) where the 200ep collapse occurs. [ref: C126 10ep]
- C126 NPCT was active at 10ep (newborn covariance tempered) and harmful: P0 5/10, P3 12/20, both d_A_inc negative. [ref: C126 10ep]
- C125 ADG was near-neutral at 10ep (P0 identical to C122, P3 14-15/20) and did not lift the thin P3 coverage cell. [ref: C126 10ep]
- The inherited H6-AR stack (QMC-GC transport, LEBT routing from t=5, APG old-class protection from t=6 with support refresh and separability gate, C074 TTFC on the official readout, C120 VPL / C122 AVP boundary closures) stayed active in all four C122 200ep cells without preventing the newborn collapse. [ref: C126 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- Before declaring a mechanism family exhausted, verify the code path actually executed: C074 TTFC and C076 VMMP were wired only into bicyc.Appr.eval, which is bypassed from the LEBT onset on, so the deployed raw readout never received either. [ref: C126 10ep]
- The deployed LEBT readout is raw unnormalised Mahalanobis with correlation precision and an inert Ca gate; newborn queries are captured by old prototypes (13% -> 42-50%) while old->new leakage is 4-10%. [ref: C126 10ep]
- At 200ep the raw-coordinate distillation anchor's force grows relative to CE as the feature second moment drifts (KD/CE gradient ratio 0.38 -> 1.14 on P3, 0.43 -> 0.87 on P0), because the anchor is homogeneous of degree 2 in the feature scale while CE is a softmax objective. [ref: C126 10ep]
- Coverage failures with all six deltas positive (C125) show the 10ep P3 cell is decided by one or two tasks; mechanisms should shift the whole per-task profile rather than a narrow cell. [ref: C126 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- How to measure composition error of Gaussian transport chains directly (optimizer continuity vs transport composition vs expressive basis)? [ref: legacy baseline/R3xx synthesis]
- Is the 200ep newborn collapse primarily a deployed-readout view-consistency defect (C127) or a training-side KD/CE force drift (C128), or neither (remaining: stored-covariance cohort asymmetry - newborn covariance cond ~395 at birth vs hop-isotropised old covariances ~80 - and old-cohort crowding)? [ref: C126 10ep]
- What are the realised srdh dose values at 10/30/200ep, i.e. how large is the feature-scale drift at 10ep and 30ep? [ref: C126 10ep]
- Does two-view scoring change the raw readout's 10ep late-stage row-mean advantage (+2.5pp at stage 19) and what is the realised margin gain at 200ep? [ref: C126 10ep]
- Why did the per-class newborn margins at stage 19 split into strongly negative (-62.9, -15.1) and strongly positive (+80.9, +21.4) classes - semantic overlap with old classes or a class-specific readout geometry effect? [ref: C126 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not re-submit the boundary transport closure family (C120 VPL, C121 STVP, C122 AVP) as a 200ep coverage fix; all pass 10ep/30ep and fail 200ep on the same late-task newborn collapse. [ref: C124 10ep]
- Do not treat a 10ep/30ep pass, positive aggregate deltas, active counters or nonzero telemetry as coverage or long-horizon success; do not tune the gauge bounds, gamma form or any coefficient after a failed stage. [ref: C124 10ep]
- Do not re-submit C126 NPCT's unreferenced spectral tempering gamma = 1/(1 + ln cond(P_c)) as a 10ep-safe intervention: it is not a no-op at moderate condition numbers (10ep P0 5/10, d_A_inc -1.14). [ref: C126 10ep]
- Do not re-submit C125 ADG's angular-dispersion gauge as a coverage fix (P3 15/20 at 10ep). [ref: C126 10ep]
- Do not treat 'readout/view alignment exhausted' as established by C074/C076: neither mechanism ran on the deployed LEBT readout. [ref: C126 10ep]
- Do not claim a 10ep single-seed pass, positive aggregate deltas or active counters as long-horizon coverage success; do not tune dose constants after a failed stage. [ref: C126 10ep]

## Evidence index (knowledge_archive refs)
- C115 -> knowledge_archive/C115.md
- C116 -> knowledge_archive/C116.md
- C117 -> knowledge_archive/C117.md
- C118 -> knowledge_archive/C118.md
- C119 -> knowledge_archive/C119.md
- C120 -> knowledge_archive/C120.md
- C121 -> knowledge_archive/C121.md
- C122 -> knowledge_archive/C122.md
- C123 -> knowledge_archive/C123.md
- C124 -> knowledge_archive/C124.md
- C125 -> knowledge_archive/C125.md
- C126 -> knowledge_archive/C126.md