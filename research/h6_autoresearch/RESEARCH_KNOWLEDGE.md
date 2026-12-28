# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=96; latest=C096; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C089 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=909cf745dcc3 | 因果: A split-half Fisher principal-angle reliability gate D and | 干预: Effective APG plastic-channel operator returned by bicyc_lebt_ | 变化: P_t -> C_t = H^{1/2} P_t H^{1/2}, H = I + gamma 
- C090 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ad5b29e22730 | 因果: A one-sided, scale-free support SNR-preservation penalty o | 干预: Boundary adapter refit loss in bicyc_lebt._adapt_unrouted_quad | 变化: L_refit -> L_parent + lambda_snr * mean(z_new^2)
- C091 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dfd61c3e5a77 | 因果: The old-memory overlap reference for the D-router core/bri | 干预: LEBTController.build() D-router core/bridge gating: ov_old = _ | 变化: ov_old reference e_old (zero outside top k_eff<=
- C092 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0ebde93260a2 | 因果: A one-sided competition margin relu(d_own - d_old_min) on  | 干预: Training loss on the raw feature tensor in bicyc_apg.Appr.trai | 变化: total_loss += 1.0 * mean_i relu( (u_i - mhat_{y_
- C093 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a951d35178db | 因果: Dominance-aware reallocation of the same global gradient b | 干预: bicyc_apg.Appr.train_backbone gradient clipping: single clip_g | 变化: g' = min(1, tau/(n+1e-6)) g  ->  if n>tau and n_
- C094 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=f8a563fabb51 | 因果: Matching the new model's cosine profile to all stored old- | 干预: Training loss in bicyc_lebt._distill_routed on LEBT-active tas | 变化: kd -> kd + 1.0 * mean_{i,c}(u_new_i . m_c - u_ol
- C095 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C096 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C092] C092 hypothesis that a one-sided readout-geometry competition-margin hinge relu(d_own - d_old_min) on current-task features alone
- [C092] C091 hypothesis that restoring the full-support slow-Ca energy share as the ov_old reference (raising M_D on bulk modes) alone lif
- [C092] Do not repeat C092 CMG's one-sided competition-margin hinge relu(d_own - d_old_min) in readout geometry without a materially new m
- [C092] Do not repeat C091 FSOR's full-support slow-Ca ov_old reference change for the LEBT D-router without a materially new mechanism.

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C092] Does DABC (shared/private clipping reallocation, C093) lift immediate acquisition cells (t19/t14) and P3 terminal coverage to >= 1
- [C092] Does MRAA (memory-referenced angular anchor, C094) improve relative retention cells (t13/t8) and F_last without hurting immediate/
- [C092] Are the two mechanisms empirically distinguishable through telemetry (DABC: shared/private post-clip norm and strategy fractions;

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C094 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C094 (MRAA, 10ep seed0 vs B0-H6WEIGHT diagnostic screening) and sibling C093 (DABC). C094 produced six positive aggregate signed deltas but failed the strict gate only on P3 terminal coverage 15/20 < 16/20 (P0 d_A_last +1.860, d_A_inc +0.756, d_F_last +1.750, coverage 8/10; P3 d_A_last +1.580, d_A_inc +0.941, d_F_last +0.590"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C089 P3 feature-level APG probes: grad_cls_norm_before ~0.01 vs grad_distill_norm_before ~0.08-0.12 on LEBT-active tasks (KD anchor dominates the shared feature gradient). [ref: C092 10ep]
- C093 DABC 10ep seed0 was active (per Brain design record: P0 2,230 batch traces and 1,530 private-dominant balanced clips; P3 1,870 traces and 1,520 balanced clips; global post-norm <= 1; P3 shared scaling up to 15.82x) yet P0 d_A_inc -1.9737, d_A_last -2.3200, coverage 1/10 and P3 d_A_inc -3.1964, d_A_last -2.4300, coverage 6/20; gradient-norm dominance is ... [ref: C094 10ep]
- Brain design record for C095 reports P3 old-memory geometry at task boundaries as old classes grow: t5 C=25 SNR 0.66625 within energy 160.79 P_D trace 30.53; t19 C=95 SNR 0.42234 within energy 1078.25 P_D trace 11.13 (source: manual research / H6_AR_MRAA_CC_BRAIN_DESIGN.md; raw per-batch JSONL not present in the immutable evidence bundle). [ref: C094 10ep]
- Parent C074 TTFC passed 10ep seed0 (P0 +1.990/+0.767/+1.740 cov 8/10; P3 +1.780/+0.924/+0.680 cov 16/20) but failed 30ep and 200ep; P3 thin cells t8/t13/t14/t19 recur across C074/C089-C094; 10ep single-seed screening is not long-horizon evidence. [ref: C094 10ep]
- Baseline identity caveat: the 10ep reference used by the harness in this lineage is B0-H6WEIGHT, not Official-B0; all C093/C094 numbers and any C095/C096 screen are diagnostic screening unless the Controller confirms matched Official-B0 identity. [ref: C094 10ep]
- C095 is a faithful port of candidate/H6-AR-MRAA-CC @ 26ffb626 (parent C094 f8a563fa) onto base fc93a035: L_MRAA-CC = sqrt(C/C0) * L_MRAA with C0 captured at first active MRAA batch, plus exact analytical feature-gradient norm telemetry verified against autograd; server CPU 15/15 new tests OK. [ref: C094 10ep]
- C096 is the paired fixed-unit-cardinality ablation control: L_CTRL = 1.0 * L_MRAA with the same run-fixed C0, counterfactual sqrt(C/C0) scale and analytical feature-gradient telemetry; server CPU 16/16 new tests OK. [ref: C094 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- The assumption that six positive aggregate deltas plus an active thin-cell-targeted mechanism preserve or restore P3 coverage is again not supported by C091 and C092. [ref: C092 10ep]
- C092 CMG hinge active (violation fraction 0.937/0.978, hinge mean 0.341/0.489) but P3 coverage stayed 14/20. [ref: C092 10ep]
- C091 FSOR ov_old reference active (ov_before 0.948/0.973, md_delta_mean 0.088/0.101, core mass 3.9->22.0 / 2.1->23.3) but P3 coverage stayed 14/20. [ref: C092 10ep]
- Inherited C074 stack (QMC-GC quadrature state, whitened_centers_fisher LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings without preventing the coverage failures. [ref: C092 10ep]
- C074 TTFC readout-only alignment was active and passed 10ep but was insufficient at 30ep/200ep (P0 d_F_last -0.23, P0/P3 coverage shortfalls). [ref: C092 10ep]
- C094 hypothesis that adding the unit-weight MRAA angular anchor is sufficient to keep P3 terminal coverage >= 16/20 and restore late retention cells is not supported at 10ep seed0: MRAA was active yet P3 coverage was 15/20 and t8/t13 had negative relative retention (R -4.4/-4.8). This rejects the tested fixed-weight dose at this screen, not the entire MRAA ... [ref: C094 10ep]
- C093 DABC hypothesis that private-block gradient-norm dominance justifies reallocating the shared/private update budget under the same global clip bound is falsified at 10ep seed0: despite strong activation and norm bounds, six signed deltas were negative and coverage collapsed to 1/10 (P0) and 6/20 (P3). [ref: C094 10ep]
- The proxy assumption that a nonzero MRAA scalar loss or nonzero activation count implies sufficient feature-gradient protection strength is not supported: C094 remained active on every P3 LEBT task while the target geometry continued to degrade; direct gradient-norm telemetry is required. [ref: C094 10ep]
- < [ref: C094 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- Six positive aggregate signed deltas do not imply terminal coverage gate success: C094 passed all six metric deltas yet failed only P3 coverage 15/20; taskwise diagonal/terminal decomposition is required to separate retention-shaped (t8/t13) from acquisition-shaped (t14/t19) failures. [ref: C094 10ep]
- Strong activation with negative metrics is a mechanism falsification, not an activation bug: C093 DABC reached up to 15.82x shared-block scaling on P3 and still collapsed coverage, so norm dominance is not a valid reallocation criterion and radius tuning should not continue. [ref: C094 10ep]
- A paired fixed-unit ablation (C096) with identical base objective and telemetry is the clean way to attribute any C095 change to cardinality compensation rather than to instrumentation or objective differences; however, it intentionally conflicts with the general A/B independence rule and must be reported as C095 plus control. [ref: C094 10ep]
- Single-seed 10ep is screening only: C074 passed 10ep and failed 30ep/200ep, so no long-horizon claim may be made before those stages run. [ref: C094 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Does sqrt(C/C0) compensation restore the effective feature-gradient scale and improve late retention cells t8/t13 and F_last without degrading immediate acquisition cells t14/t19? [ref: C094 10ep]
- Do t14/t19 acquisition failures share any causal relation to MRAA cardinality, or do they require a separate acquisition-side mechanism independent of MRAA? [ref: C094 10ep]
- Does C096 exactly reproduce C094's 10ep canonical metrics (control check) and does C095 differ from C096 only in the predicted retention/gradient direction? [ref: C094 10ep]
- Will any 10ep pass survive 30ep seed0 and 200ep seeds [0,1], given C074's 10ep-to-long-horizon degradation? [ref: C094 10ep]
- When will the Controller resolve the B0-H6WEIGHT vs Official-B0 baseline identity so screening results can be labeled formally? [ref: C094 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not modify protected files, add task-index or protocol-literal branches, run Worker GPU training, or push Worker branches to GitHub. [ref: C092 10ep]
- Do not tune DABC radii or revive dominance-aware shared/private clipping reallocation without a new independent directional-conflict result; C093 already falsified the norm-dominance premise at 10ep seed0. [ref: C094 10ep]
- Do not treat MRAA activation counts or nonzero scalar loss as proof of adequate protection strength; measure the analytical feature-gradient norm directly. [ref: C094 10ep]
- Do not tune the C095 sqrt(C/C0) multiplier in place after a gate failure; the taskbook requires stopping on any protocol failure. [ref: C094 10ep]
- Do not claim 30ep/200ep robustness or cross-seed evidence from a single-seed 10ep screen; C074 passed 10ep and failed both longer stages. [ref: C094 10ep]
- Do not present C096 as an unrelated independent algorithm: it is intentionally the paired fixed-unit ablation control for C095 per binding manual research, and the A/B independence conflict must remain explicit. [ref: C094 10ep]

## Evidence index (knowledge_archive refs)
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
- C093 -> knowledge_archive/C093.md
- C094 -> knowledge_archive/C094.md