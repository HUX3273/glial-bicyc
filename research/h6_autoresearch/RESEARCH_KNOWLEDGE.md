# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=124; latest=C124; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C117 [stage10_failed|-] sha=de910c712611 | 因果: Carrying the task-phase adapter SGD momentum buffer into t | 干预: Adapter SGD momentum buffer transfer from bicyc_apg.Appr.train | 变化: b_0^refit = b_T^task (same theta=adapter_module,
- C118 [stage10_failed|-] sha=1ce95caf2ad8 | 因果: Reweighting real boundary-refit pairs by the bounded densi | 干预: Per-sample weighting of the primary pair-MSE term in bicyc_leb | 变化: loss_cur = mean_i ||A(z_old,i)-z_new,i||^2 -> su
- C119 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8dd3d15f5e3d | 因果: Replacing the linear influence by a concave, monotone, sca | 干预: The default (_w is None) L_new2old branch of bicyc_lebt.Appr._ | 变化: L_new2old = mean_i r_i -> mean_i 2 kappa s^2 (sq
- C120 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=98630fa47059 | 因果: The adapter's output layer is linear in its hidden feature | 干预: Post-refit closure of the adapter's last Linear layer in bicyc | 变化: min_{W2,b2} (1/N) sum_i ||W2 h_i + b2 - y_i||^2 
- C121 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=d6e0243b3989 | 因果: Solving the routed refit objective (routed targets U* = x  | 干预: Boundary refit linear output layer closure in bicyc_lebt.Appr. | 变化: W_LS = (HH + lam0 I)^{-1} HY* with routed target
- C122 [stage200_failed|10ep:STAGE_PASSED,30ep:STAGE_PASSED,200ep:ALGORITHM_GATE_FAILED] sha=4befe30fe9cf | 因果: Alternating variable projection on the routed refit object | 干预: Boundary refit adapter trunk and linear output layer in bicyc_ | 变化: W^(r) = (HH(theta_T^(r)) + lam0 I)^{-1} HY*(thet
- C123 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -
- C124 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C120] C120 VPL hypothesis that the exact ridge least-squares closure of the boundary adapter's linear output layer improves the deployed
- [C120] C119 RHA hypothesis that capping the per-sample influence of the anchor residual tail lifts 10ep coverage is not supported at 10ep
- [C120] Do not re-submit an unconstrained exact ridge closure of the boundary adapter's last layer on the un-routed pair objective (C120 V
- [C120] Do not treat a 96-99% boundary-pair MSE reduction or a positive 10ep Channel-B pass as evidence of improved deployed transport or

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C120] Does a support-bounded closure (C121 STVP) or a trunk-absorbed closure (C122 AVP) recover 30ep old-class retention without losing
- [C120] What are the realised deployment-support displacement (stvp_support_disp_rel vs unconstrained) and the linear-block weight norm (a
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C122 200ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C122 (AVP, alternating variable projection of the boundary transport refit, sha 4befe30fe9cf, parent C120 98630fa4 on the C074 lineage) and sibling C121 (STVP, support-trust-region variable projection, sha d6e0243b3989). Both are algorithmic gate failures (valid canonical acc_tag matrices, not runtime crashes): both passed 1"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C008 raw-displacement APG gate passed 10ep/30ep but failed 200ep with A_last=-1.475/-0.720 on P0/P3 [ref: C039 10ep]
- C121 STVP 200ep (sha d6e0243b3989): P0 3/10 (s0) and 6/10 (s1); P3 7/20 (s0) and 10/20 (s1); P0.d_A_last -0.74, P3.d_A_inc -0.1008, P3.d_A_last -1.0650; P3 s0 diagonal t5..t19 [-1.4, -2.4, -3.6, -5.6, -5.6, -5.6, -8.4, -8.6, -12.4, -14.6, -15.4, -13.6, -17.2, -22.0, -16.8] (same linear-in-hop collapse). [ref: C122 200ep]
- Lineage context: C074 TTFC 200ep P0 cov 6/10 both seeds, P3 cov 9-10/20; C101 PVQ 200ep P0 cov 6/10, P3 cov 9-10/20; C120 VPL 30ep P0 d_F_last -4.39 cov 3/10 with weight norm 6.5 -> 19.5/27.9; C046/C071/C072/C092 readout/competition edits failed 10ep (P0 6/10, catastrophic, P0 7/10 + P3 15/20, P3 14/20). [ref: C122 200ep]
- Source facts: adapter = Sequential(Linear(64,2048), GELU, Linear(2048,64)) refit for nepochs//2 epochs on current-task pairs; deployed A_g(x) = x + (adapter(x)-x) P_A with P_A = U_new diag(M_A) U_new^T, M_A in [0.15,1]; ridge-affine teacher T(x) = x W_aff + b_aff fitted on the same pairs with anchor weight C_old/N ~ 0.02; QMC-GC state write mu = ... [ref: C122 200ep]
- Synthetic CPU calibration of the exact adapter architecture (64->2048->64 GELU, SGD lr 0.01/mom 0.9/wd 5e-4/clip 1.0, 5-class 2250-pair cloud, 100 stored prototypes): stored-prototype Mahalanobis leverage median 1668 vs in-cloud 62.3; transported cloud keeps 21-30% of scatter, mean pairwise cosine 0.355 -> 0.72-0.74, hub cosine 0.60 -> 0.85-0.86; err_MLP ... [ref: C122 200ep]
- Both C122 and C121 are algorithmic Gate failures, not CANDIDATE_RUNTIME_ERROR: canonical acc_tag matrices and metric-based gate reasons exist for all four cells. [ref: C122 200ep]
- Stage-0 CPU verification this round: C123 server r1 10 payload files SHA256 0 mismatches, AST rc=0, new tests 12/12 OK, 18-module regression 126/126 OK; C124 server r1 11 payload files SHA256 0 mismatches, AST rc=0, new tests 11/11 OK, 18-module regression 126/126 OK; remote dirs removed rc=0. [ref: C122 200ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C121 STVP hypothesis that a deployment-support trust region on the closure recovers retention without loss is falsified at 200ep: P0 3/10 (s0) and 6/10 (s1), P3 7/20 and 10/20, P0 d_A_last -0.74, P3 d_A_inc -0.10, P3 d_A_last -1.065. [ref: C122 200ep]
- The shared premise of the C120-C122 boundary-closure family (that improving the in-support refit objective / its optimisation allocation addresses the binding long-horizon failure) is falsified at 200ep: both independent closures reproduce the parent C074's late-task acquisition collapse while improving retention only. [ref: C122 200ep]
- C122's monotone-guard semantics are not what the aggregate telemetry suggests at first reading: applied=1 can coexist with delta_w_norm=0 because the guard accepts the final objective equal to the initial one after the trunk moved; per-boundary JSONL telemetry is absent from the evidence bundle, so the P0 rejection conclusion rests on the exact equality ... [ref: C122 200ep]
- C122 AVP was active on all boundaries (avp_active=1, avp_applied=1, avp_trunk_steps 36 P0 / 18 P3) yet did not prevent the 200ep failure; on P0 the linear solves were inert by rejection and only the trunk epochs acted; on P3 the solve acted in the C120 high-norm direction. [ref: C122 200ep]
- C121 STVP was active at every boundary (support trust region, 10ep/30ep passes) yet failed 200ep on both protocols. [ref: C122 200ep]
- Inherited H6-AR mechanisms (TTFC readout ttfc_active=1, QMC-GC quadrature state, LEBT whitened-Fisher routing from t>=5, APG old-class projection from t>=6 with support refresh and separability gate, affine support teacher) stayed active in all four cells without preventing the late-task acquisition collapse. [ref: C122 200ep]
- The C122 2-epoch trunk refit with a frozen SGD last layer on P0 is a marginal, protocol-heterogeneous effect (P0 d_A_last -0.16 -> +0.235) that did not move terminal coverage (6/10 both). [ref: C122 200ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- The anchor-tail channel is not the binding 10ep bottleneck: RHA (C119) was active with positive aggregate deltas yet one coverage cell short on both protocols. [ref: C120 30ep]
- The 200ep failure is a redistribution of conserved aggregate accuracy from newborn to old tasks (row mean 42.5 vs 42.7) with a linear-in-hop immediate-accuracy deficit and positive newborn-to-next-hop jumps; a mechanism that only strengthens retention cannot clear terminal coverage. [ref: C122 200ep]
- A 10ep formal pass with 10/10 and 16/20 coverage does not predict 30ep or 200ep: coverage decayed monotonically 10/10 -> 9/10 -> 6/10 (P0) and 16/20 -> 12/20 -> 8-11/20 (P3). [ref: C122 200ep]
- The boundary adapter fitted on a narrow current-task cloud reverts to the mean of its targets off support: synthetic calibration of the exact architecture shows the stored prototype cloud keeps only 21-30% of its scatter and its hub cosine rises 0.60 -> 0.85, while the ridge-affine teacher on the same pairs is 7-19x more accurate on the stored prototypes — ... [ref: C122 200ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Is the 200ep acquisition collapse on LEBT-active tasks (diagonal -15..-22pp) independent of the boundary-closure retention channel? [ref: C120 30ep]
- Does restoring the affine displacement fraction in the state write (C123) or subtracting the centrality bias (C124) lift the late-task (P3 t>=10, P0 t>=7) terminal deltas without costing d_F_last? [ref: C122 200ep]
- Why did the C122 AVP monotone guard reject every P0 solve at 200ep while accepting P3 solves — is the routed ridge solve worse than the SGD endpoint on P0 because the trunk moved, or because the ridge/route target is misspecified at the 200ep scale? [ref: C122 200ep]
- Is the C122 P0-only 2-epoch frozen-last-layer trunk refit (which lifted P0 d_A_last to +0.235) a usable standalone mechanism, or is its coverage ceiling (6/10) fixed by the lineage-level acquisition deficit? [ref: C122 200ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C087/C088/C089 APG plastic-operator edits (AR-APG, AQW, RGC-APG) as P3 coverage fixes. [ref: C092 10ep]
- Do not re-submit plain affine/support-anchor re-parameterisation of the refit objective (C001-C004) as C123; C123 does not touch the refit objective. [ref: C122 200ep]
- Do not re-submit C046 precision-trace equalisation, C071 log-volume completion, C072 prototype-centroid centring, C054 tangent-projected covariance or C092 competition-margin hinge as C124; C124 is a per-class prototype-cloud centrality score offset, not a metric, coordinate or training edit. [ref: C122 200ep]
- Do not re-submit C069 centroid translation gauge or C070 angular cycle closure as C123; C123 restores the measured lost fraction of the affine displacement with a convex scatter-calibrated weight. [ref: C122 200ep]
- Do not treat a 10ep/30ep pass, positive aggregate deltas, active counters or nonzero telemetry as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed screen; do not tune w, the affine cap, the neighbourhood or any coefficient after a failed stage. [ref: C122 200ep]

## Evidence index (knowledge_archive refs)
- C111 -> knowledge_archive/C111.md
- C112 -> knowledge_archive/C112.md
- C113 -> knowledge_archive/C113.md
- C114 -> knowledge_archive/C114.md
- C115 -> knowledge_archive/C115.md
- C116 -> knowledge_archive/C116.md
- C117 -> knowledge_archive/C117.md
- C118 -> knowledge_archive/C118.md
- C119 -> knowledge_archive/C119.md
- C120 -> knowledge_archive/C120.md
- C121 -> knowledge_archive/C121.md
- C122 -> knowledge_archive/C122.md