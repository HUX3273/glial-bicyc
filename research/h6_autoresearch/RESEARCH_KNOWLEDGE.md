# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=82; latest=C082; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C075 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ef8a149bf8db | 因果: Replacing the frozen terminal backbone state with its equa | 干预: H6-AR backbone task-boundary state transition in bicyc_apg.App | 变化: theta_{N-1} -> theta_bar = (1/tail(N)) sum_{e=st
- C076 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=6cbba1d98c55 | 因果: Representing each class as two view-conditioned Gaussian c | 干预: Auxiliary two-component view prototype state (self._vmmp_means | 变化: s_c(x)=0.5[d_c^pool(u_+)+d_c^pool(u_-)] (pooled 
- C077 [superseded|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C078 [superseded|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C079 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C080 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C081 [stage10_running|-] sha=b95457ee4e68 | 因果: The mismatch between the anchor's Euclidean metric and the | 干预: Training-time new-to-old distillation anchor inside bicyc_lebt | 变化: L_new2old = mean e^2 -> (S / tr P_D) * mean e^T 
- C082 [stage10_running|-] sha=f51e37762ae0 | 因果: Gauge-fixing each stored covariance to unit mean diagonal  | 干预: LEBT/APG state sufficient statistics: lebt_controller.LEBTCont | 变化: mean_c Sigma_c -> mean_c Sigma_c/(tr(Sigma_c)/S)

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C076] C076 VMMP hypothesis (collapsing two deterministic view-conditioned feature distributions into one pooled Gaussian mixes the view
- [C076] C075 BTWA hypothesis (averaging the backbone floating state over the final low-LR epoch tail before prototype creation/transport r
- [C076] Do not repeat C076 VMMP (two-component view mixture prototype state + matched-view readout) or C074 TTFC as standalone fixes for 3
- [C076] Do not repeat C075 BTWA (boundary tail weight averaging) as a P3 coverage fix: 10ep coverage 15/20 despite six positive deltas.

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C076] Does re-measuring the anchor in the P_D metric (C081 SPMA) lift the immediate accuracy on LEBT-active tasks (t>=5) at 30ep and 200
- [C076] How large is the per-class covariance gauge spread on real H6-AR states at 30ep/200ep (gbls_gauge_cv), and how much does gauge bal
- [C076] Is the 200ep P3 second-half immediate collapse driven mainly by the D-anchor identity pin (C081) or by age-biased routing masks (C

### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）
- C081 [stage10_running]: On H6-AR's LEBT-active tasks the new-to-old distillation anchor L_new2old = mean_b ||D_g(z_new)
- C082 [stage10_running]: The boundary transport re-estimates each stored old-class covariance from the mapped QMC cloud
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C076 30ep (ALGORITHM_GATE_FAILED)): "Evolve task for the failed candidate C076 (VMMP, view-conditioned two-component mixture prototype state + matched-view readout) and its sibling C075 (BTWA, boundary tail weight averaging of the backbone floating state), both parented on C074 (TTFC two-view readout, base 3e2b5361) and both single-seed seed0 v3_strict. C076 PASSED the 10ep screen (P0 +0.767/+1"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C076 (VMMP) 10ep seed0 STAGE_PASSED: P0 d_A_inc +0.7671, d_A_last +1.94, d_F_last +1.77, coverage 8/10; P3 +0.9738, +1.77, +0.59, coverage 16/20 (evidence commit ea46f2e8). [ref: C076 30ep]
- C074 200ep immediate (diagonal) deltas from raw acc_tag matrices: P0 s0 [0.1,2.5,0.9,0.8,2.2,-1.2,-3.9,-5.7,-4.2,-4.4]; P0 s1 [0.0,2.2,1.7,2.4,1.0,-1.4,-2.3,-5.7,-7.7,-4.0]; P3 s0 [0.6,0.8,-4.4,0.8,2.6,-3.2,-2.6,1.4,-6.0,-6.8,-5.8,-15.2,-10.6,-14.6,-13.8,-16.4,-17.8,-15.6,-22.4,-15.6]; P3 s1 ... [ref: C076 30ep]
- Source fact (base 22650455): on LEBT-active tasks the backbone feature gradient has exactly two channels - CE+loss_ac routed by the APG operator P on features_cls, and L_new2old = mean ||D_g(z_new)-z_old||^2 via D_g = ctl.wrap(distiller,'D') with D_g(x) = x + (D(x)-x) P_D; the default MSE metric branch is the one H6-AR uses. [ref: C076 30ep]
- Source fact: P_D = U_old diag(M_D) U_old^T with M_D = 0.15 + 0.85*core + 0.55*bridge (floors floor_A=floor_D=0.15, bridge_D=0.55), so on plastic modes D_g(x)=0.85x+0.15D(x) and the Euclidean anchor is a raw coordinate pin z_new~z_old there. [ref: C076 30ep]
- Source fact: lebt_controller.build sets Sig = appr.covs_raw[:n_old].mean(0) -> trace-normalised Sig_n -> C_slow (EMA tau=0.5) -> v_old/v_new -> ca/ov -> M_A/M_D/P_A/P_D/W_cyc; apg_support_confidence uses within = mean_c q_j^T Sigma_c q_j on self.covs -> conf -> pold_w. Per-hop covariance trace grows ~1.09-1.10x (C069 archive), so older classes carry larger ... [ref: C076 30ep]
- Source fact: H6-AR active build() calls build_full_discriminative_basis(centres, covs=...) with grad_z=None -> class-centre scatter zc^T zc/B; whitened_centers_fisher_basis is NOT on the active build path (only reachable through extract_subspace_and_weights). [ref: C076 30ep]
- Activation counts (C076 30ep diag_counts): P0 apg 968 / lebt 10 / pgq 19 / pgq_eval 55; P3 apg 1938 / lebt 20 / pgq 39 / pgq_eval 210 (VMMP telemetry was emitted into the apg JSONL; the inherited stack ran to valid matrices). [ref: C076 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C051 SRWA anchor weighting was active at 30ep (anchored_batches>0, unit-mean weights) yet P0 coverage stayed 5/10 and P3 13/20. [ref: C054 10ep]
- TTFC is active on the canonical readout path and reduces forgetting (P3 F_last +5.19, early-task terminal gains) but does not protect late-task acquisition at 200ep; net coverage fails. [ref: C074 200ep]
- C075 BTWA hypothesis (averaging the backbone floating state over the final low-LR epoch tail before prototype creation/transport reduces terminal frame variance and composed boundary transport drift) is falsified at 10ep seed0 v3_strict: P3 coverage 15/20 < 16/20 despite all six signed deltas positive - tail averaging did not lift the thin P3 cells (t13 ... [ref: C076 30ep]
- The shared assumption of C074/C076 that further readout/view-representation alignment (query two-view mean, then per-view mixture components) is sufficient for the coverage gate is not supported: both 30ep runs fail P0 coverage (7/10) and P0 F_last, and C074 200ep shows the residual deficit is an acquisition collapse on LEBT-active tasks (diag -3..-23), not ... [ref: C076 30ep]
- C076 VMMP was active on the canonical eval path and in the prototype state (telemetry emitted per stage; diag_counts show the inherited stack running to valid matrices; P3 coverage rose 14/20 -> 18/20 vs C074 30ep), yet P0 d_F_last (-0.35) and P0 coverage (7/10) failed: active but not sufficient on P0 retention. [ref: C076 30ep]
- C075 BTWA was wired at every task boundary and ran to valid matrices with all six 10ep deltas positive, yet P3 coverage stayed 15/20: active but not sufficient for coverage. [ref: C076 30ep]
- The inherited C015/C074 stack (QMC-GC quadrature state, whitened-Fisher-configured LEBT basis [active path = class-centre scatter], APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings without preventing the coverage failures. [ref: C076 30ep]

## Cross-experiment lessons
- **R368 clean foundation:** QMC-GC + C003 class-centre discriminative LEBT basis + native H6 APG ON, registered as H6-AR. It is the clean source identity; do not silently substitute SGCP/ODGP/SBGCP/C019 trees or infer source identity from a PR title. Its 10ep signal was mixed: P0 A_last/A_inc/F_last deltas +1.330/+0.372/+1.290, coverage 8/10; P3 ... [ref: legacy baseline/R3xx synthesis]
- P0 t7/t9 and P3 second-half t10-t19 are the hard coverage cells at 200ep; mechanism design must target boundary-accumulated state/representation drift rather than further readout alignment. [ref: C074 200ep]
- Per-hop boundary transport dilates the stored covariance trace (~1.09-1.10x/hop); because classes born at different tasks carry different gauges, the active cross-class covariance averages (slow-Ca Sig, APG support-confidence within term) are age-weighted - the oldest classes dominate the LEBT mask geometry and pold_w as boundaries accumulate. [ref: C076 30ep]
- The H6-AR active build path uses the class-centre scatter (grad_z=None -> build_full_discriminative_basis else-branch), not whitened_centers_fisher_basis; mechanism claims must be checked against the code path actually executed, not the configured basis name. [ref: C076 30ep]
- Per-task terminal deltas at 30ep are noisy (SE ~1.5 pp per task); coverage >= 8/10 needs a broad positive shift, so narrow single-cell fixes are not enough - mechanisms should shift the whole per-task profile in a protocol-generic way. [ref: C076 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Can a mechanism preserve C074's early forgetting gains while restoring late-task acquisition/plasticity across 20 boundaries? [ref: C074 200ep]
- How large is the per-class covariance gauge spread on real H6-AR states at 30ep/200ep (gbls_gauge_cv), and how much does gauge balancing change the slow-Ca mean covariance (gbls_sw_delta_rel) and the APG support confidence? Does it lift the thin cells (C082 GBLS)? [ref: C076 30ep]
- Is the 200ep P3 second-half immediate collapse driven mainly by the D-anchor identity pin (C081) or by age-biased routing masks (C082), or by neither (remaining: backbone parameter drift / APG projection)? [ref: C076 30ep]
- Can a mechanism preserve C074's early P3 forgetting gain (F_last +5.19) while restoring late-task acquisition across 20 boundaries? [ref: C076 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C074 TTFC pooled two-view readout alignment alone as a claimed fix for 200ep A_last/coverage; it already fails 30ep and 200ep. [ref: C074 200ep]
- Do not treat a 10ep/30ep pass or positive aggregate deltas as predicting 200ep success. [ref: C074 200ep]
- Do not repeat C075 BTWA (boundary tail weight averaging) as a P3 coverage fix: 10ep coverage 15/20 despite six positive deltas. [ref: C076 30ep]
- Do not repeat C071 log-volume readout bias, C072 prototype-centroid centring, C069 boundary-write centroid subtraction, C070 angular cycle closure, C073 clean-view boundary refit, C043/C046/C054 readout precision edits or C058 raw-coordinate cycle closure without a materially new mathematical object. [ref: C076 30ep]
- Do not treat a 10ep/30ep pass or positive aggregate deltas as predicting 200ep success; do not describe single-seed 10ep/30ep evidence as cross-seed robustness. [ref: C076 30ep]
- Do not add task-index or protocol-literal branches, modify protected harness/evaluator/B0/pins/FROZEN_H6_EFF files, run Worker GPU training, or push Worker branches to GitHub. [ref: C076 30ep]

## Evidence index (knowledge_archive refs)
- C065 -> knowledge_archive/C065.md
- C066 -> knowledge_archive/C066.md
- C067 -> knowledge_archive/C067.md
- C068 -> knowledge_archive/C068.md
- C069 -> knowledge_archive/C069.md
- C070 -> knowledge_archive/C070.md
- C071 -> knowledge_archive/C071.md
- C072 -> knowledge_archive/C072.md
- C073 -> knowledge_archive/C073.md
- C074 -> knowledge_archive/C074.md
- C075 -> knowledge_archive/C075.md
- C076 -> knowledge_archive/C076.md