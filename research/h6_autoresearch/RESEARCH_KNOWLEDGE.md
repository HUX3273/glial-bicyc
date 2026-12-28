# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=98; latest=C098; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C091 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dfd61c3e5a77 | 因果: The old-memory overlap reference for the D-router core/bri | 干预: LEBTController.build() D-router core/bridge gating: ov_old = _ | 变化: ov_old reference e_old (zero outside top k_eff<=
- C092 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0ebde93260a2 | 因果: A one-sided competition margin relu(d_own - d_old_min) on  | 干预: Training loss on the raw feature tensor in bicyc_apg.Appr.trai | 变化: total_loss += 1.0 * mean_i relu( (u_i - mhat_{y_
- C093 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a951d35178db | 因果: Dominance-aware reallocation of the same global gradient b | 干预: bicyc_apg.Appr.train_backbone gradient clipping: single clip_g | 变化: g' = min(1, tau/(n+1e-6)) g  ->  if n>tau and n_
- C094 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=f8a563fabb51 | 因果: Matching the new model's cosine profile to all stored old- | 干预: Training loss in bicyc_lebt._distill_routed on LEBT-active tas | 变化: kd -> kd + 1.0 * mean_{i,c}(u_new_i . m_c - u_ol
- C095 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=e82121891343 | 因果: MRAA feature-gradient norm decays as ~1/sqrt(C) with old-c | 干预: Scalar rescaling of the existing MRAA loss in bicyc_lebt._dist | 变化: L_MRAA -> sqrt(C/C0) * L_MRAA, with C0 = stored 
- C096 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=33bb31f15a9a | 因果: Null-control hypothesis: fixing the cardinality multiplier | 干预: Same MRAA term in bicyc_lebt._distill_routed with applied mult | 变化: L_MRAA-CTRL = 1.0 * L_MRAA; counterfactual scale
- C097 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -
- C098 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C094] C094 hypothesis that adding the unit-weight MRAA angular anchor is sufficient to keep P3 terminal coverage >= 16/20 and restore la
- [C094] C093 DABC hypothesis that private-block gradient-norm dominance justifies reallocating the shared/private update budget under the
- [C094] Do not tune DABC radii or revive dominance-aware shared/private clipping reallocation without a new independent directional-confli
- [C094] Do not treat MRAA activation counts or nonzero scalar loss as proof of adequate protection strength; measure the analytical featur

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C094] Does the uncompensated MRAA analytical feature-gradient norm actually decay approximately as 1/sqrt(C) as stored old classes grow
- [C094] Does sqrt(C/C0) compensation restore the effective feature-gradient scale and improve late retention cells t8/t13 and F_last witho
- [C094] Do t14/t19 acquisition failures share any causal relation to MRAA cardinality, or do they require a separate acquisition-side mech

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C095 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C095 (MRAA-CC, sha e8212189) and sibling C096 (fixed-unit cardinality control, sha 33bb31f1), both 10ep seed0 v3_strict ALGORITHM_GATE_FAILED on the single reason 'coverage P3 seed0 15/20 < 16/20 (80%)' with all six signed deltas positive (C095 P0 +1.780/+0.742/+1.730 cov 8/10, P3 +1.690/+0.951/+0.700 cov 15/20; C096 P0 +1.8"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C088 AQW sibling 10ep seed0 failed only on P3 coverage 15/20 < 16/20 with all six signed deltas positive (task failure_context). [ref: C087 10ep]
- Per-task P3 terminal deltas (candidate - B0, pp) for C095: [+2.0,+2.4,+1.2,+1.6,+5.0,-0.2,+7.2,+2.0,-1.2,+4.6,+0.8,0.0,+8.2,-2.2,-1.4,+0.4,+2.0,+1.2,+4.0,-3.8]; the aggregate gain is redistributive (wins of +5..+8 on some tasks, losses of 0.2..3.8 on others). [ref: C095 10ep]
- Immediate (diagonal) accuracy deficits at P3 t14 (-4.2) and t19 (-3.8) and P0 t9 (-2.0) are acquisition-shaped (t19's terminal equals its diagonal); t8 (diag +2.8 -> terminal -1.2) and t13 (diag +3.0 -> terminal -2.2) are relative-retention-shaped. [ref: C095 10ep]
- Source facts: L_new2old = MSE(D_g(z_new), z_old) is the only KD term whose gradient reaches the backbone (bicyc_lebt.py _distill_routed); the canonical readout normalises queries and prototypes (scale-gauge invariant) and P_c = inv(norm_cov(cov + 3 d I)) is invariant to per-class scalar covariance scaling; the stored within-class energy grows 160.79 (P3 t5) ... [ref: C095 10ep]
- Source facts: the APG exposure gate exposure_gain = 1/(1+sep_loss) is emitted as 1.0 at late tasks (apg_old_proj_eff = 0.5), while amap_separability_loss compares post-transport sbn with pre-transport sw (h6_invariant_ops.py:246-261); the gate hence cannot see damage smaller than the dilation. [ref: C095 10ep]
- Parent C074 TTFC passed 10ep (P0 8/10, P3 16/20) but failed 30ep (P0 d_F_last -0.23 cov 7/10; P3 +1.192/+2.410/+0.520 cov 14/20) and 200ep (P0 d_A_last -0.16 cov 6/10; P3 A_last +0.20, F_last +5.19, cov 9-10/20, t16-t19 immediate -12..-23); C085 GBLS passed 10ep (P0 8/10, P3 16/20). [ref: C095 10ep]
- This round's engineering: C097 SGNA and C098 GSG each verified in an independent fresh server CPU directory (payload SHA256 0 mismatches, remote AST rc=0, new tests 7/7 each, 16-module related regression 112/112 rc=0, directories removed); local identical results; no GPU training; no GitHub push. [ref: C095 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 6 [ref: C035 30ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- C074 TTFC readout-only alignment was active and passed 10ep but was insufficient at 30ep/200ep (P0 d_F_last -0.23, P0/P3 coverage shortfalls). [ref: C092 10ep]
- < [ref: C094 10ep]
- C095's cardinality-dilution hypothesis that the class-averaged MRAA feature-gradient norm decays approximately as 1/sqrt(C) is falsified by C096's direct analytical measurement (0.000248 at C<=90 P0, 0.000460 at C<=95 P3: growth, not decay) and by C095's applied sqrt(C/C0) compensation (mean 1.34/1.95, loss x1.09/x1.52) leaving the coverage set and the gate ... [ref: C095 10ep]
- The claim that cardinality compensation of the MRAA angular anchor restores P3 terminal coverage at the 10ep seed0 screen is not supported: C095 coverage P3 15/20 (identical uncovered set to C094/C096 apart from the t5 marginal shift), P0 8/10. [ref: C095 10ep]
- The proxy assumption that activation counters and nonzero auxiliary loss values establish effective protection strength is again not supported: MRAA-CC was active on all late LEBT tasks while P3 t8/t13 relative retention stayed negative. [ref: C095 10ep]
- C095 MRAA-CC was active (170 P0 / 80 P3 batches; scale mean 1.342 / 1.949; effective loss sum 1.638 / 5.678; analytical feature-gradient norm mean 0.000271 / 0.000784) yet P3 coverage stayed 15/20 and P0 8/10. [ref: C095 10ep]
- C096 fixed-unit control was active (same batches/pairs; gradient norm 0.000248 / 0.000460) and reproduced C094 exactly, so its telemetry is a valid null measurement of the uncompensated norm. [ref: C095 10ep]
- The inherited C074 stack (QMC-GC quadrature state, whitened_centers_fisher-requested LEBT basis that actually dispatches the class-centre scatter, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings without preventing the P3 coverage shortfall. [ref: C095 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Two distinct failure shapes coexist and need different mechanisms: acquisition deficits at the newest tasks (P0 t9, P3 t14/t19, terminal == diagonal for t19) and relative-retention deficits of LEBT-era tasks (P3 t8/t13, positive diagonal but negative terminal). [ref: C095 10ep]
- Feature-scale gauge drift is a concrete, measurable cross-protocol confound: the raw-coordinate anchor scales as alpha^2 while the readout/CE are scale-invariant, and the transport dilates the stored statistics ~1.145x per hop (6.7x on P3 vs 1.7x on P0 at 10ep); any statistic that mixes pre- and post-transport frames (such as the APG separability ratio ... [ref: C095 10ep]
- Active-but-insufficient is the norm in this lineage (C091, C092, C094, C095 all had positive deltas, active telemetry and P3 coverage 14-15/20): the report must separate activation from protection strength and from coverage. [ref: C095 10ep]
- Single-seed 10ep remains a screen: C074 passed 10ep and failed 30ep/200ep, so neither new candidate may be described as validated beyond implementation. [ref: C095 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will any 10ep pass survive 30ep seed0 and 200ep seeds [0,1], given C074's 10ep-to-long-horizon degradation? [ref: C094 10ep]
- Does the APG exposure gate actually fire at late tasks once its ratio is evaluated in a common gauge (C098 c098_sep_gauge / c098_gain_gauge), and does the released protection (~25% of the old-class suppression) improve t14/t19 without hurting t8/t13 retention? [ref: C095 10ep]
- Are the P3 thin cells t8/t13 (retention) and t14/t19 (acquisition) causally independent, and which mechanism lifts one without the other? [ref: C095 10ep]
- Does either mechanism survive 30ep seed0 and 200ep seeds [0,1], given the parent C074's 10ep->long-horizon degradation and its 200ep late-task acquisition collapse? [ref: C095 10ep]
- Is the B0-H6WEIGHT vs Official-B0 reference identity resolved Controller-side, or do 10ep screens remain diagnostic screening only? [ref: C095 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not re-submit MRAA-CC's sqrt(C/C0) scalar compensation or the fixed-unit MRAA control (C094/C095/C096) without a materially new mechanism; the dilution premise is refuted by direct gradient-norm measurement and the dose is not the binding factor. [ref: C095 10ep]
- Do not mix card effect_counters as a JSON list or reference diag_counts keys outside the four generic counters without emitting them in h6_* telemetry records. [ref: C095 10ep]
- Do not treat six positive aggregate signed deltas, active counters or a nonzero auxiliary loss as coverage or gate success. [ref: C095 10ep]
- Do not repeat DABC clip reallocation (C093, P0 1/10 P3 6/20), CMG margin hinge (C092), FSOR ov_old reference (C091), AR-APG/AQW/RGC-APG APG operator edits (C087/C088/C089), SPTR boundary-refit SNR penalty (C090), FDT affine-carrier transport (C084), DSR bypass release (C083), CVT clean-view refit (C073), or the old-base families (whitened-Fisher basis, ... [ref: C095 10ep]
- Do not modify protected files, add task-index/protocol-literal branches, run Worker GPU training, or push Worker branches to GitHub. [ref: C095 10ep]

## Evidence index (knowledge_archive refs)
- C085 -> knowledge_archive/C085.md
- C086 -> knowledge_archive/C086.md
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