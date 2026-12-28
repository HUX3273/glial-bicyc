# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=94; latest=C094; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C087 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=17520ad75308 | 因果: Reserving the current task's generalized-Fisher discrimina | 干预: Effective APG plastic-channel operator returned by bicyc_lebt_ | 变化: P -> P_acq = U_t U_t^T + (I - U_t U_t^T) P (I - 
- C088 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a4b587fe0cd0 | 因果: Whitening the CE feature gradient by the current task's re | 干预: CE/AC plastic-channel feature-gradient operator: compose the p | 变化: P -> C = M~ P with M~ = S (S_W + rho tr(S_W)/S I
- C089 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=909cf745dcc3 | 因果: A split-half Fisher principal-angle reliability gate D and | 干预: Effective APG plastic-channel operator returned by bicyc_lebt_ | 变化: P_t -> C_t = H^{1/2} P_t H^{1/2}, H = I + gamma 
- C090 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ad5b29e22730 | 因果: A one-sided, scale-free support SNR-preservation penalty o | 干预: Boundary adapter refit loss in bicyc_lebt._adapt_unrouted_quad | 变化: L_refit -> L_parent + lambda_snr * mean(z_new^2)
- C091 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dfd61c3e5a77 | 因果: The old-memory overlap reference for the D-router core/bri | 干预: LEBTController.build() D-router core/bridge gating: ov_old = _ | 变化: ov_old reference e_old (zero outside top k_eff<=
- C092 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0ebde93260a2 | 因果: A one-sided competition margin relu(d_own - d_old_min) on  | 干预: Training loss on the raw feature tensor in bicyc_apg.Appr.trai | 变化: total_loss += 1.0 * mean_i relu( (u_i - mhat_{y_
- C093 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C094 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C087] C087 AR-APG hypothesis (reserving the current task's online generalized-Fisher subspace inside the APG plastic operator via P_acq
- [C087] C088 AQW hypothesis (global current-task within-class inverse-square-root whitening of the CE feature gradient) is not supported a
- [C087] Do not repeat C087 AR-APG's hard orthogonal projection P_acq = U_t U_t^T + Q_t P Q_t without a materially new mechanism; it failed
- [C087] Do not repeat C088 AQW's global within-class inverse-square-root whitening M~ P of the CE feature gradient without a materially ne

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C087] Does C089 RGC-APG pass the 10ep seed0 P0/P3 strict coverage gate (P0 >=8/10, P3 >=16/20) and keep rgc_version_mismatches=0 with rg
- [C087] Does C090 SPTR activate on real H6-AR boundaries (c090_snr_ratio_max > 1) and preserve or improve terminal coverage on the thin ce
- [C087] Which channel dominates the long-horizon coverage bottleneck: CE plastic-channel attenuation (C087/C088/C089), boundary transport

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C087 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for failed reference C087 (AR-APG, 10ep seed0 ALGORITHM_GATE_FAILED) and sibling C088 (AQW, 10ep seed0 ALGORITHM_GATE_FAILED) on parent C074 (base 3e2b5361 / worktree base a0337b1e), with manual research MR-20261228T064421Z-c19005. C087 produced valid canonical metrics with all six P0/P3 signed deltas positive (P0 d_A_last +1.790, d_A_inc +0.734,"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- Evidence commit 2ca43bc4a141473127b386dde87502f9c5e5b145 was synced and verified for C010 10ep. [ref: C010 10ep]
- C088 AQW sibling 10ep seed0 failed only on P3 coverage 15/20 < 16/20 with all six signed deltas positive (task failure_context). [ref: C087 10ep]
- Parent C074 TTFC 10ep seed0 passed both protocols (P0 +1.990/+0.767/+1.740 coverage 8/10; P3 +1.780/+0.924/+0.680 coverage 16/20) and failed 30ep/200ep with coverage collapse; its 10ep thin cells were P0 t5/t9 and P3 t8/t13/t14/t19 (t11 tie counted). [ref: C087 10ep]
- C076 200ep diagnostic (not official gate evidence): CE retention after APG ~85% vs KD 100%, CE/KD feature-gradient ratio after APG 1.507/1.463 (T7-T10) -> 0.873/0.856 (T11-T20), APG operator trace ~59/64 min eig ~0.60; within-class scatter growth ~13x vs between-class ~1.6x, old between/within SNR 0.63 -> 0.19. [ref: C087 10ep]
- Source fact (base a0337b1e): bicyc_apg._route_features routes CE/AC through route_gradient and leaves KD as an identity view; train_backbone reads P_np=_current_operator() before forward and calls _apg.form after optimizer.step(); bicyc_lebt_apg._current_operator composes 0.975 I + 0.025 P_apg - 0.375 g_sep Q_old diag(pold_w) Q_old^T. [ref: C087 10ep]
- Source fact: glia61/config.py H6-AR entry is the stable candidate_variant used by Controller; the user's RGC-APG branch added a separate RGC-APG variant that would not activate under --h6-variant H6-AR, so C089 enables use_rgc_apg_version_bound on H6-AR and keeps RGC-APG as an identical alias. [ref: C087 10ep]
- Source fact: boundary adapter refit loops (_adapt_unrouted_quadrature, _adapt_routed) fit A on current-task pairs with an affine mean-support anchor but no constraint on local covariance dilation; stored old_means/old_covs are available at both loops. [ref: C087 10ep]
- Memory freshness at claim: snapshot ms_84237648e90acebc stale=false; live frontier sha256 32f57d2f8d3bcc701a08be02097cf4879ca813a5e38306b322764c7cc291a835 and knowledge sha256 matched pinned values. [ref: C087 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- C084 FDT was active on the boundary write map (old Gaussians transported by the frame-decomposed map) and moved metrics below the parent on both protocols; active but ineffective at 10ep. [ref: C083 10ep]
- The inherited C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC two-view readout) stayed active in both siblings without preventing the gate failures. [ref: C083 10ep]
- C087 AR-APG hypothesis (reserving the current task's online generalized-Fisher subspace inside the APG plastic operator via P_acq = U_t U_t^T + Q_t P Q_t restores acquisition while keeping protection) is not supported at 10ep seed0: all six signed deltas were positive but terminal coverage fell to P0 7/10 and P3 13/20; scope is single-seed 10ep screening, ... [ref: C087 10ep]
- C088 AQW hypothesis (global current-task within-class inverse-square-root whitening of the CE feature gradient) is not supported at 10ep seed0 P3 coverage (15/20 < 16/20) despite six positive signed deltas; scope single-seed 10ep screening. [ref: C087 10ep]
- The implicit assumption that positive six aggregate deltas from a CE-channel modification preserve the parent's 10ep coverage margin (P0 8/10, P3 16/20) is refuted by both C087 and C088. [ref: C087 10ep]
- C087 and C088 produced valid canonical matrices and positive six aggregate deltas, so their CE-channel edits moved aggregate metrics, but they did not preserve terminal coverage on thin cells; task failure_context is controller gate metrics only, so no claim is made here about their internal activation counters. [ref: C087 10ep]
- Inherited C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) remained active in C087/C088 without preventing coverage failure. [ref: C087 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- Changes to the CE plastic-channel operator can move aggregate metrics while flipping thin coverage cells; coverage must be read from per-task terminal deltas before attributing benefit to an acquisition mechanism. [ref: C087 10ep]
- Windowed statistics and per-batch parent operators are two clocks; C087's operator/telemetry version mismatch must be eliminated structurally (immutable snapshots, per-batch bind, fail-closed version/tensor checks) rather than documented after the fact. [ref: C087 10ep]
- The boundary transport map is fit on current-task pairs and extrapolated to stored old-class Gaussians; its within-class covariance dilation relative to between-class scatter is a distinct, previously unpenalized error channel (C076: 13x vs 1.6x, SNR 0.63 -> 0.19). [ref: C087 10ep]
- Single-seed 10ep screening is not cross-seed robustness and cannot predict 30ep/200ep (C074 passed 10ep and failed both longer budgets). [ref: C087 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Can a mechanism preserve C074's early P3 forgetting gain (F_last +5.19) while restoring late-task acquisition across 20 boundaries? [ref: C076 30ep]
- Does C089 RGC-APG pass the 10ep seed0 P0/P3 strict coverage gate (P0 >=8/10, P3 >=16/20) and keep rgc_version_mismatches=0 with rgc_bound_batches>0 on all cells? [ref: C087 10ep]
- Does C090 SPTR activate on real H6-AR boundaries (c090_snr_ratio_max > 1) and preserve or improve terminal coverage on the thin cells? [ref: C087 10ep]
- Which channel dominates the long-horizon coverage bottleneck: CE plastic-channel attenuation (C087/C088/C089), boundary transport within-class covariance dilation (C090), or boundary feature-state drift? [ref: C087 10ep]
- Would either mechanism survive 30ep/200ep if it passes 10ep, given C074's 10ep-to-30ep/200ep degradation? No 30ep/200ep run is authorized in this round. [ref: C087 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not add task-index or protocol-literal branches, modify protected files, run Worker GPU training, or push Worker branches to GitHub. [ref: C083 10ep]
- Do not repeat C088 AQW's global within-class inverse-square-root whitening M~ P of the CE feature gradient without a materially new mechanism; it failed 10ep P3 coverage 15/20. [ref: C087 10ep]
- Do not repeat C074 TTFC alone as a claimed fix for 30ep/200ep coverage; it passed 10ep and failed 30ep/200ep. [ref: C087 10ep]
- Do not claim 30ep/200ep results or cross-seed robustness from single-seed 10ep screening; do not run seeds 2/3 or extra budgets. [ref: C087 10ep]
- Do not modify protected files (tools/autoresearch, official_metrics.py, dataset_config.py, identity_pins, B0 references), do not add task-index/protocol-literal branches, do not run Worker GPU training, and do not push Worker branches to GitHub. [ref: C087 10ep]
- Do not put candidate-specific counter names in activation_counts or a JSON list in effect_counters: use activation_counts in {pgq,pgq_eval,lebt,apg} and effect_counters as a dict over diag_counts keys (or {}). [ref: C087 10ep]

## Evidence index (knowledge_archive refs)
- C073 -> knowledge_archive/C073.md
- C074 -> knowledge_archive/C074.md
- C075 -> knowledge_archive/C075.md
- C076 -> knowledge_archive/C076.md
- C081 -> knowledge_archive/C081.md
- C082 -> knowledge_archive/C082.md
- C083 -> knowledge_archive/C083.md
- C084 -> knowledge_archive/C084.md
- C085 -> knowledge_archive/C085.md
- C086 -> knowledge_archive/C086.md
- C087 -> knowledge_archive/C087.md
- C088 -> knowledge_archive/C088.md