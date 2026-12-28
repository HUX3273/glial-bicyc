# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=100; latest=C100; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C093 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a951d35178db | 因果: Dominance-aware reallocation of the same global gradient b | 干预: bicyc_apg.Appr.train_backbone gradient clipping: single clip_g | 变化: g' = min(1, tau/(n+1e-6)) g  ->  if n>tau and n_
- C094 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=f8a563fabb51 | 因果: Matching the new model's cosine profile to all stored old- | 干预: Training loss in bicyc_lebt._distill_routed on LEBT-active tas | 变化: kd -> kd + 1.0 * mean_{i,c}(u_new_i . m_c - u_ol
- C095 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=e82121891343 | 因果: MRAA feature-gradient norm decays as ~1/sqrt(C) with old-c | 干预: Scalar rescaling of the existing MRAA loss in bicyc_lebt._dist | 变化: L_MRAA -> sqrt(C/C0) * L_MRAA, with C0 = stored 
- C096 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=33bb31f15a9a | 因果: Null-control hypothesis: fixing the cardinality multiplier | 干预: Same MRAA term in bicyc_lebt._distill_routed with applied mult | 变化: L_MRAA-CTRL = 1.0 * L_MRAA; counterfactual scale
- C097 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ff3b4d0e093d | 因果: Expressing the backbone anchor in feature-scale-relative u | 干预: The LEBT new->old anchor term L_new2old in bicyc_lebt.Appr._di | 变化: L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 
- C098 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=fbae807f5fd4 | 因果: Evaluating the post-transport separability ratio in a comm | 干预: The scalar sep_loss that drives exposure_gain = 1/(1+sep_loss) | 变化: sep_loss = clip(1 - [sbn/(sbn+sw)]/[sb/(sb+sw)],
- C099 [stage10_running|-] sha=6a7d402fc618 | 因果: Norm-preserving minimum-norm convex combination (two-objec | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook on features  | 变化: g_in -> g_in - g_c - g_k + g_new; if <g_c,g_k><0
- C100 [stage10_running|-] sha=dba21753357e | 因果: Replacing the paired MSE anchor by the permutation-invaria | 干预: bicyc_lebt.Appr._distill_routed default L_new2old branch (the  | 变化: L_new2old = mean_{b,s}(D_g(z_new)-z_old)^2 -> (1

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C098] C098 hypothesis that evaluating the APG separability gate in a common gauge restores late-task release and lifts P3 terminal cover
- [C098] C097 hypothesis that normalising the backbone anchor by frozen-teacher feature power restores late-task plasticity/coverage is not
- [C098] Do not re-submit C098 gauge-consistent separability gate or C097 scale-gauge-normalised anchor without a materially new mechanism;
- [C098] Do not re-submit MRAA/MRAA-CC/fixed-unit control (C094/C095/C096) or DABC clip reallocation (C093) without new theory; DABC falsif

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C098] What is the actual incidence, cosine distribution and alpha of CE/KD feature-gradient conflict on LEBT-active batches in H6-AR (C0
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C098 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C098 (GSG, gauge-consistent APG separability exposure gate, sha fbae807f5fd4b33413646c89dcd9d861bb7494e1, parent C074 3e2b5361) and sibling C097 (SGNA, teacher-feature-power scale-gauge normalised new->old anchor, sha ff3b4d0e093d71e6799f605802d3e44504ee87c5). Both are valid canonical 10ep seed0 v3_strict runs (not runtime c"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C096 (fixed-unit control) 10ep seed0: P0 +1.860/+0.756/+1.750 cov 8/10; P3 +1.580/+0.941/+0.590 cov 15/20 — identical canonical matrices to C094 (f8a563fa), confirming the control is an exact parent reproduction. [ref: C095 10ep]
- C098 GSG activation telemetry (evidence diag_counts): P0 c098_gsg_active 1.0, calls 9, sep_gauge 0.0718 vs legacy 0.0607, gauge_excess 0.0119, sbn/sb 1.2125, swn/sw 1.2282; P3 active 1.0, calls 19, sep_gauge 0.0324 vs legacy 0.0863, gauge_excess 0.0324, sbn/sb 1.3995, swn/sw 1.2533; exposure_gain stayed 1.0 on both protocols. [ref: C098 10ep]
- C097 SGNA activation telemetry: P0 c097_sgna_active 1.0, batches 850, ref2 8.6736, s2_last 17.2458, growth_max 2.1553, weaken_max 0.5360, factor_mean 0.9760; P3 active 1.0, batches 1200, ref2 10.6702, s2_last 41.3062, growth_max 4.1339, weaken_max 0.7581, factor_mean 0.9797. [ref: C098 10ep]
- Taskwise I/R/D decomposition (C096 P3, manual research): t8 I +3.0 / R -4.4 / D -1.4; t10 -2.0/+1.8/-0.2; t13 +2.6/-4.8/-2.2; t14 -4.2/+1.8/-2.4; t19 -3.6/0.0/-3.6; recurring thin P3 cells t8/t13 are retention-shaped and t14/t19 acquisition-shaped. [ref: C098 10ep]
- Source fact: in H6-AR only L_new2old = F.mse_loss(D_g(z_new), z_old) carries KD gradient into the backbone; features_cls = route_gradient(features, P) feeds CE and features_kd = view_as(features) is the identity KD path; flat_params (model+criterion+distiller+adapter) share one global clip_grad_norm_(...,1.0). [ref: C098 10ep]
- Parent C074 TTFC passed 10ep (P0 8/10, P3 16/20) but failed 30ep (P0 d_F_last -0.23 cov 7/10; P3 +1.192/+2.410/+0.520 cov 14/20) and 200ep (P0 d_A_last -0.16 cov 6/10; P3 cov 9-10/20 with late-task immediate collapse); C076 VMMP passed 10ep, 30ep P3 18/20 but P0 d_F_last -0.35 cov 7/10. [ref: C098 10ep]
- Baseline identity caveat: inspected h6_verify.py / b0_10ep.json use B0-H6WEIGHT, not Official-B0; all 10ep numbers in this lineage are diagnostic screening unless Controller confirms matched Official-B0 identity. [ref: C098 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- < [ref: C094 10ep]
- C097 hypothesis that normalising the backbone anchor by frozen-teacher feature power restores late-task plasticity/coverage is not supported at 10ep seed0: factor_mean was only 0.976 (P0) / 0.980 (P3) despite growth_max 2.155 / 4.134, P0 coverage fell to 7/10 and P3 stayed 15/20. [ref: C098 10ep]
- The recurring proxy assumption that six positive aggregate signed deltas plus active mechanism telemetry imply terminal coverage >=80% is again not supported (C095/C096/C097/C098 all 15/20 or lower P3 coverage). [ref: C098 10ep]
- Scope note: these are single-seed 10ep screening gate failures on valid canonical matrices; no runtime crash or long-horizon reversal claim is made here, and failure does not prove the broader mechanism families invalid. [ref: C098 10ep]
- C098 GSG was active on every routed boundary (P0 9 calls, P3 19 calls; c098_gsg_active 1.0) and changed the separability ratio gauge, yet its gauge excess was small (0.0119 P0 / 0.0324 P3), sep_gauge stayed small (0.0718 / 0.0324) and exposure_gain remained 1.0 on all stages; P3 coverage stayed 15/20 with the same recurring thin cells. [ref: C098 10ep]
- C097 SGNA was active (850 P0 / 1200 P3 batches; growth_max 2.155 / 4.134; weaken_max 0.536 / 0.758) yet factor_mean was near 1.0 (0.976 / 0.980) so the anchor dose was almost unchanged; P0 coverage fell 7/10 and P3 stayed 15/20. [ref: C098 10ep]
- Inherited C074 stack (QMC-GC quadrature state, whitened_centers_fisher-requested LEBT basis that dispatches class-centre scatter, APG support refresh, amap separability gate, affine support anchor, TTFC two-view readout) remained active in both failed candidates without preventing the coverage shortfall. [ref: C098 10ep]
- C074 TTFC readout-only alignment passed 10ep but was insufficient at 30ep/200ep; C076 VMMP view-mixture passed 10ep and achieved 30ep P3 18/20 but still failed 30ep P0 d_F_last -0.35 and coverage 7/10. [ref: C098 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- The 10ep coverage gate is a per-task Pareto criterion while aggregate deltas are redistributive: all six signed deltas positive can coexist with 15/20 coverage because wins (+1 to +8 pp on some tasks) offset losses on recurring thin cells t5/t8/t13/t14/t19. [ref: C098 10ep]
- The I/R/D decomposition from the manual research is a necessary diagnosis tool: t8/t13 (positive diagonal, negative R) and t10/t14/t19 (negative diagonal, partial/no recovery) require different causal explanations and cannot be fixed by a single global dose change. [ref: C098 10ep]
- Two objective-level routes are now separately testable from the same evidence: directional conflict between CE and KD gradients at the shared feature tensor (C099) and statistical over-parameterisation of the anchor itself via non-memory sample pairing (C100); neither is a coefficient variant of the other. [ref: C098 10ep]
- The baseline identity caveat (B0-H6WEIGHT vs Official-B0) must remain attached to every 10ep number; passing the live gate is still screening evidence, not a promotion. [ref: C098 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- If conflict is frequent, does the norm-preserving merge improve P3 t14/t19 and P0 t9 diagonals and preserve P3 t8/t13 relative retention without dropping d_F_last? [ref: C098 10ep]
- How large is the parent-MSE minus Bures-Wasserstein excess on real batches (C100 c100_pairing_excess_mean / c100_w2_ratio_mean), and does removing it improve acquisition while keeping Gaussian retention geometry? [ref: C098 10ep]
- Does batch-level moment matching under-protect class-conditional memory (higher moments / class assignment) and thus hurt retention? [ref: C098 10ep]
- Do any 10ep-positive mechanisms survive 30ep seed0 and 200ep seeds [0,1], given the C074 10ep pass -> 30ep/200ep failure and C076 30ep P3 18/20 but P0 failure? [ref: C098 10ep]
- Is the B0-H6WEIGHT vs Official-B0 reference identity resolved Controller-side, or do 10ep screens remain diagnostic only? [ref: C098 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not re-submit C098 gauge-consistent separability gate or C097 scale-gauge-normalised anchor without a materially new mechanism; their 10ep coverage failures and telemetry effect sizes are recorded. [ref: C098 10ep]
- Do not re-submit MRAA/MRAA-CC/fixed-unit control (C094/C095/C096) or DABC clip reallocation (C093) without new theory; DABC falsified norm-dominance reallocation and MRAA variants did not change the P3 coverage set. [ref: C098 10ep]
- Do not repeat APG operator edits (C087/C088/C089), CMG hinge (C092), FSOR (C091), D-router edits (C049/C050/C061/C083) or old-base families (whitened-Fisher basis etc.) as coverage fixes. [ref: C098 10ep]
- Do not tune gate/anchor scales, Pareto alpha/fallback thresholds or add forcing coefficients after a gate failure. [ref: C098 10ep]
- Do not treat six positive aggregate signed deltas, active counters, or nonzero auxiliary losses as coverage or gate success. [ref: C098 10ep]
- Do not modify protected files, add task-index/protocol literals, run Worker GPU training, or push Worker branches to GitHub. [ref: C098 10ep]

## Evidence index (knowledge_archive refs)
- C087 -> knowledge_archive/C087.md
- C088 -> knowledge_archive/C088.md
- C089 -> knowledge_archive/C089.md
- C090 -> knowledge_archive/C090.md
- C091 -> knowledge_archive/C091.md
- C092 -> knowledge_archive/C092.md
- C093 -> knowledge_archive/C093.md
- C094 -> knowledge_archive/C094.md
- C095 -> knowledge_archive/C095.md
- C096 -> knowledge_archive/C096.md
- C097 -> knowledge_archive/C097.md
- C098 -> knowledge_archive/C098.md