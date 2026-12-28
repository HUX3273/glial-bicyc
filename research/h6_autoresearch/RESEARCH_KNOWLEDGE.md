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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C092 10ep (ALGORITHM_GATE_FAILED)): "Evolve task for failed reference C092 (CMG: readout-geometry old-prototype competition margin) and sibling C091 (FSOR: full-support slow-Ca ov_old reference for the LEBT D-router), both on parent C074, single-seed 10ep seed0 screening. Both produced valid canonical matrices with all six P0/P3 signed deltas positive and failed only on P3 terminal coverage 14/"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C091 FSOR was active: c091_ov_before_mean 0.948/0.973 -> c091_ov_after_mean 0.576/0.728, c091_md_delta_mean 0.088/0.101, c091_core_mass_before 3.93/2.10 -> after 22.03/23.26. [ref: C092 10ep]
- Parent C074 TTFC 10ep seed0 passed (P0 +1.990/+0.767/+1.740 cov 8/10; P3 +1.780/+0.924/+0.680 cov 16/20), failed 30ep (P0 d_F_last -0.23 cov 7/10; P3 cov 14/20) and 200ep (P0 d_A_last -0.16 cov 6/10; P3 cov 9-10/20). [ref: C092 10ep]
- P3 per-task decomposition (C074/C089/C091/C092 matrices): t19 diagonal equals terminal (-3.0..-3.2); t13 immediate +2.4..+3.8 but terminal -2.0..-3.0; t14 immediate -3.8..-4.4 with partial recovery to -1.0..-2.6; t8 immediate +2.4..+3.4 but terminal -0.8..-3.2. [ref: C092 10ep]
- Source fact (base 951d503c): bicyc_apg.py:858-859 builds flat_params = model + criterion + distiller + adapter; line 978 applies torch.nn.utils.clip_grad_norm_(flat_params, 1.0). [ref: C092 10ep]
- C089 P3 APG profile telemetry (400 rows): private (distiller+adapter) pre-clip norm exceeds shared (backbone+classifier) from task 1 onward; t13 backbone 46.7 / classifier 11.7 / distiller 177.2 / adapter 86.3 with clip_scale 0.00546; t19 49.0/10.4/194.5/108.1 with clip_scale 0.00493. [ref: C092 10ep]
- C089 P3 feature-level APG probes: grad_cls_norm_before ~0.01 vs grad_distill_norm_before ~0.08-0.12 on LEBT-active tasks (KD anchor dominates the shared feature gradient). [ref: C092 10ep]
- Readout source fact (bicyc.py eval + shrink_cov(cov,3) + norm_cov): features/means are L2-normalised; the precision is inv(norm_cov(sym(cov + 3*diag_mean*I + 1e-8 I))), so the ridge dominates and the readout is close to 2(1 - cos(u, m_c)). [ref: C092 10ep]
- Manual research MR-20261228T092122Z-794da3 (binding): P3 failures are concentrated and split into acquisition (t19) vs relative retention collapse (t13/t14); DABC branch candidate/H6-AR-DABC HEAD a09a261b (parent 3e2b5361) provides h6_dabc_clip.py + bicyc_apg/config/pgq wiring + 12 tests + taskbook. [ref: C092 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- “六项聚合 signed deltas 全正意味着 terminal task coverage 达标”再次被 C040 否证；其六个 delta 全正而 P0/P3 各少 1 个覆盖任务。 [ref: C040 10ep]
- C092 hypothesis that a one-sided readout-geometry competition-margin hinge relu(d_own - d_old_min) on current-task features alone lifts the P3 thin cells is not supported at 10ep seed0: P3 coverage 14/20 despite six positive signed deltas and hinge activation on 94-98% of samples (scope single-seed screening). [ref: C092 10ep]
- C091 hypothesis that restoring the full-support slow-Ca energy share as the ov_old reference (raising M_D on bulk modes) alone lifts the P3 thin cells is not supported at 10ep seed0: P3 coverage 14/20 despite active ov/M_D changes on every boundary (scope single-seed screening). [ref: C092 10ep]
- The assumption that six positive aggregate deltas plus an active thin-cell-targeted mechanism preserve or restore P3 coverage is again not supported by C091 and C092. [ref: C092 10ep]
- The inherited assumption that the C074 stack (QMC-GC, whitened_centers_fisher LEBT basis, APG support refresh, amap separability, affine support anchor, TTFC) suffices for P3 coverage is not supported when any new thin-cell edit perturbs the trajectory (C089-C092 all 14-15/20). [ref: C092 10ep]
- C092 CMG hinge active (violation fraction 0.937/0.978, hinge mean 0.341/0.489) but P3 coverage stayed 14/20. [ref: C092 10ep]
- C091 FSOR ov_old reference active (ov_before 0.948/0.973, md_delta_mean 0.088/0.101, core mass 3.9->22.0 / 2.1->23.3) but P3 coverage stayed 14/20. [ref: C092 10ep]
- Inherited C074 stack (QMC-GC quadrature state, whitened_centers_fisher LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings without preventing the coverage failures. [ref: C092 10ep]
- C074 TTFC readout-only alignment was active and passed 10ep but was insufficient at 30ep/200ep (P0 d_F_last -0.23, P0/P3 coverage shortfalls). [ref: C092 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- P3 coverage failures split into immediate acquisition deficit (t19/t14) and post-training relative retention collapse (t13/t8); a single margin or operator edit does not address both modes. [ref: C092 10ep]
- The parent C074 passes 10ep at exactly 16/20 on P3, so any perturbation that flips one or two positive cells fails; per-task terminal delta vectors must be read alongside the six aggregates. [ref: C092 10ep]
- Source-level gradient-budget coupling is a concrete untested lever: one global clip over shared (model+criterion) and private (distiller+adapter) blocks with private gradients 4-6x larger starves the shared update (C093 DABC). [ref: C092 10ep]
- The deployed readout is cosine-dominated because the 3*diag_mean ridge dominates the precision; an anchor that references stored old-class memory geometry rather than raw coordinates is a distinct retention lever (C094 MRAA). [ref: C092 10ep]
- Single-seed 10ep remains a screen only; C074 passed 10ep and failed 30ep/200ep, so neither candidate may be described as validated beyond implementation. [ref: C092 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Would either mechanism survive 30ep/200ep if it passes 10ep, given C074's 10ep-to-30ep/200ep degradation? No 30ep/200ep run is authorized in this round. [ref: C087 10ep]
- Does MRAA (memory-referenced angular anchor, C094) improve relative retention cells (t13/t8) and F_last without hurting immediate/diagonal cells at 10ep seed0? [ref: C092 10ep]
- Are the two mechanisms empirically distinguishable through telemetry (DABC: shared/private post-clip norm and strategy fractions; MRAA: c094_mraa_loss_mean/absdiff_mean) and through per-task diagonal vs terminal deltas? [ref: C092 10ep]
- Would either candidate survive 30ep seed0 and 200ep seeds [0,1] if 10ep passes, given C074 passed 10ep then failed both? [ref: C092 10ep]
- Baseline identity caveat raised in the manual taskbook (B0-H6WEIGHT reference vs Official-B0) is Controller-owned and unresolved in Worker scope. [ref: C092 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not put candidate-specific counter names in activation_counts or a JSON list in effect_counters: use activation_counts in {pgq,pgq_eval,lebt,apg} and effect_counters as a dict over diag_counts keys (or {}). [ref: C087 10ep]
- Do not repeat C092 CMG's one-sided competition-margin hinge relu(d_own - d_old_min) in readout geometry without a materially new mechanism. [ref: C092 10ep]
- Do not repeat C091 FSOR's full-support slow-Ca ov_old reference change for the LEBT D-router without a materially new mechanism. [ref: C092 10ep]
- Do not repeat C087/C088/C089 APG plastic-operator edits (AR-APG, AQW, RGC-APG) as P3 coverage fixes. [ref: C092 10ep]
- Do not repeat C090 SPTR boundary-refit SNR penalty or C084/C073 boundary transport-write edits as P3 coverage fixes. [ref: C092 10ep]
- Do not treat a six-positive 10ep screen or active mechanism telemetry as coverage/gate success, and do not claim 30ep/200ep from 10ep. [ref: C092 10ep]
- Do not modify protected files, add task-index or protocol-literal branches, run Worker GPU training, or push Worker branches to GitHub. [ref: C092 10ep]

## Evidence index (knowledge_archive refs)
- C081 -> knowledge_archive/C081.md
- C082 -> knowledge_archive/C082.md
- C083 -> knowledge_archive/C083.md
- C084 -> knowledge_archive/C084.md
- C085 -> knowledge_archive/C085.md
- C086 -> knowledge_archive/C086.md
- C087 -> knowledge_archive/C087.md
- C088 -> knowledge_archive/C088.md
- C089 -> knowledge_archive/C089.md
- C090 -> knowledge_archive/C090.md
- C091 -> knowledge_archive/C091.md
- C092 -> knowledge_archive/C092.md