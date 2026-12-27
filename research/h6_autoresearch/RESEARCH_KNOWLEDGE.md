# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=86; latest=C086; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C079 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C080 [superseded|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C081 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b95457ee4e68 | 因果: The mismatch between the anchor's Euclidean metric and the | 干预: Training-time new-to-old distillation anchor inside bicyc_lebt | 变化: L_new2old = mean e^2 -> (S / tr P_D) * mean e^T 
- C082 [stage10_failed|10ep:GUARD_FAILED] sha=f51e37762ae0 | 因果: Gauge-fixing each stored covariance to unit mean diagonal  | 干预: LEBT/APG state sufficient statistics: lebt_controller.LEBTCont | 变化: mean_c Sigma_c -> mean_c Sigma_c/(tr(Sigma_c)/S)
- C083 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b19f9be15545 | 因果: Releasing the anchor bypass pin exactly on the current tas | 干预: D-router matrix of the new->old anchor inside bicyc_lebt._dist | 变化: P_D -> P_D^rel = P_D + (I-P_D)^{1/2} Q (I-P_D)^{
- C084 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c6455cdf17a3 | 因果: Decomposing the boundary transport into the ridge-affine f | 干预: Boundary state write map in bicyc_lebt._adapt_routed: old Gaus | 变化: A_g(x) = x + (A(x)-x)P_A  ->  A_g^FDT(x) = x + (
- C085 [stage10_running|-] sha=8e773461b9a7 | 因果: Gauge-fixing each stored covariance to unit mean diagonal  | 干预: LEBT/APG state sufficient statistics: lebt_controller.LEBTCont | 变化: mean_c Sigma_c -> mean_c Sigma_c/(tr(Sigma_c)/S)
- C086 [stage10_running|-] sha=2b3ac986702e | 因果: Rebuilding the APG operator when the same-probe frame-moti | 干预: APG operator refresh trigger inside bicyc_apg.train_backbone ( | 变化: refresh cadence: fixed step count only (step % 1

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C083] C083 DSR hypothesis (releasing the D-anchor bypass pin on the current task's online between-class discriminant subspace Q, rank <=
- [C083] C084 FDT hypothesis (decomposing the boundary transport into a unit-gain ridge-affine frame carrier plus P_A-routed residual remov
- [C083] Do not repeat C083 DSR (P_D bypass release on an online between-class discriminant subspace) or C084 FDT (frame-decomposed boundar
- [C083] Do not treat C082 GBLS as falsified or exhausted: it passed the 10ep metric gate, was rejected only by the evidence-schema guard,

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C083] Do C083 DSR and C084 FDT fail the same way at 30ep/200ep, or would their mechanisms help at longer budgets? Their 10ep failure blo
- [C083] Does GBLS (resubmitted as C085 with a compliant evidence block) pass the 30ep and 200ep confirmation stages, given C082 passed the
- [C083] Does the drift-triggered APG refresh (C086) actually fire on real H6-AR runs (drf_events > 0), and does it improve the thin P3 lat

### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C082 10ep (GUARD_FAILED)): "Evolve task for the failed candidate C082 (GBLS, gauge-balanced LEBT sufficient statistics) and its sibling C081 (SPMA, P_D-metric new->old anchor) on parent C074 (TTFC, base 3e2b5361), single-seed seed0 v3_strict. C082 is NOT an algorithm gate failure: its 10ep canonical result satisfies the strict gate (verify f51e37762ae0 result.json gate_verdict STAGE_PA"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- Source fact: H6-AR active build() uses the class-centre scatter (grad_z=None) for U_old; whitened_centers_fisher_basis is not on the active path. [ref: C082 10ep]
- C082 GBLS 10ep canonical metrics satisfied the strict gate (P0 +0.736/+1.78/+1.68 cov 8/10; P3 +0.896/+1.51/+0.44 cov 16/20) but the bundle failed the evidence-schema guard because activation_counts contained gbls_sites_total (not a diag_counts key) and effect_counters was a list; GBLS is explicitly NOT falsified. [ref: C083 10ep]
- Source facts (base c69709ac): H6-AR active build() calls build_full_discriminative_basis with grad_z=None, which falls to the raw class-centre scatter and does not invoke whitened_centers_fisher_basis; D_g(x)=x+(D(x)-x)P_D with M_D=0.15+0.85 core+0.55 bridge; A_g(x)=x+(A(x)-x)P_A with M_A=0.15+0.85 ca_new; APG operator P=(I+beta K)^(-1/2)+free_gain F ... [ref: C083 10ep]
- Gate policy live in task.gates: 10ep/30ep seed0 v3_strict (six signed deltas strictly > 0 and terminal coverage P0 >= 8/10, P3 >= 16/20); 200ep seeds [0,1] two-seed mean six deltas > 0 and per-seed coverage >= 8/10 and >= 16/20. [ref: C083 10ep]
- C082 10ep canonical result f51e37762ae0 is STAGE_PASSED: P0 d_A_inc +0.7364 / d_A_last +1.78 / d_F_last +1.68, coverage 8/10; P3 +0.8962 / +1.51 / +0.44, coverage 16/20 (all six deltas > 0). [ref: C082 10ep_guard_bug_remediated]
- C082 10ep GUARD_FAILED was a harness schema bug, not an algorithm failure: prepromotion_guard.json had 9/10 checks true and mechanism_evidence AttributeError("'list' object has no attribute 'items'") from list-form effect_counters on the candidate card. [ref: C082 10ep_guard_bug_remediated]
- C082 server h6_c082_gbls telemetry is active on both cells (P0 s0 gbls_gauge_cv 0.2696, gbls_sw_delta_rel 0.9235, gbls_sites_total 14; P3 s0 0.3414, 0.9672, 34). Read-only replay with df2d45ed guard passes 10/10 (evidence _c082_guard_replay.json). [ref: C082 10ep_guard_bug_remediated]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- 9 [ref: C039 10ep]
- The inherited C015/C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC readout) stayed active in both siblings. [ref: C082 10ep]
- C083 DSR hypothesis (releasing the D-anchor bypass pin on the current task's online between-class discriminant subspace Q, rank <= C-1, lifts LEBT-era acquisition while the complement keeps retention) is not supported at 10ep seed0: A_inc fell below the parent on both protocols, P3 d_F_last turned negative (-0.08 vs +0.68) and P3 coverage dropped 16 -> 13. ... [ref: C083 10ep]
- C084 FDT hypothesis (decomposing the boundary transport into a unit-gain ridge-affine frame carrier plus P_A-routed residual removes the closed-mode frame lag without cost) is not supported at 10ep seed0: coverage fell on both protocols (P0 7/10, P3 15/20) and P3 d_F_last was -0.66. Scope: single-seed 10ep screening. [ref: C083 10ep]
- The recurring assumption that a training-path change to the LEBT/APG boundary geometry preserves the parent's zero-margin P3 coverage (16/20) is again refuted: both C083 and C084 kept some positive aggregate deltas while losing coverage cells. [ref: C083 10ep]
- C083 DSR was active on the training path (online discriminant projector installed and its released P_D used by the D anchor) and moved all six canonical cells below the parent; active but ineffective/harmful at 10ep. [ref: C083 10ep]
- C084 FDT was active on the boundary write map (old Gaussians transported by the frame-decomposed map) and moved metrics below the parent on both protocols; active but ineffective at 10ep. [ref: C083 10ep]
- The inherited C074 stack (QMC-GC quadrature state, class-centre-scatter LEBT basis, APG support refresh, amap separability gate, affine support anchor, TTFC two-view readout) stayed active in both siblings without preventing the gate failures. [ref: C083 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 融合 evolve 任务首次在 C009 失败后正确创建（C010），复盘与新候选在同一任务中完成。 [ref: C009 30ep]
- A dead code path (DriftAdaptiveRefresher/use_drift_refresh, no caller in src/) is not an active mechanism; wiring it with an explicit scale-free same-input probe drift measure (C086) is a genuinely untested lever, distinct from the anchor/transport families that just failed. [ref: C083 10ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- H6_MECHANISM_EVIDENCE effect_counters must be a dict {counter_name: minimum} (or legacy list-of-names coerced to strictly positive), not a raw JSON list; activation_counts must list diag_counts keys. Submission-time card validation must match the post-training guard schema so malformed cards fail before GPU training. [ref: C082 10ep_guard_bug_remediated]
- Candidate-specific counters emitted into h6_* telemetry JSONL must be aggregated into diag_counts; otherwise mechanism-effect guards cannot verify them and active mechanisms are misclassified as inert. [ref: C082 10ep_guard_bug_remediated]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Can a mechanism preserve C074's early P3 forgetting gain (F_last +5.19) while restoring late-task acquisition across 20 boundaries? [ref: C076 30ep]
- Does GBLS (resubmitted as C085 with a compliant evidence block) pass the 30ep and 200ep confirmation stages, given C082 passed the strict 10ep metric gate? [ref: C083 10ep]
- Does the drift-triggered APG refresh (C086) actually fire on real H6-AR runs (drf_events > 0), and does it improve the thin P3 late cells without losing retention? [ref: C083 10ep]
- What is the actual per-class covariance gauge spread (g085_gauge_cv, g085_sw_delta_rel) on real H6-AR states at 10/30/200ep, and does it grow with task index as predicted? [ref: C083 10ep]
- Is the D-anchor pin's retention benefit separable from its acquisition cost at 200ep (e.g., releasing only after a budget threshold or on a different subspace than rank C-1)? [ref: C083 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要用 10ep 全正推断 30ep 或 200ep 收益；不要用单 seed 声称跨种子稳健性。 [ref: C009 30ep]
- Do not treat C082 GBLS as falsified or exhausted: it passed the 10ep metric gate, was rejected only by the evidence-schema guard, and is being resubmitted as C085 with a compliant evidence block. [ref: C083 10ep]
- Do not put candidate-specific counter names in activation_counts or a JSON list in effect_counters: use activation_counts in {pgq, pgq_eval, lebt, apg} and effect_counters as a dict over the same keys (or {}), emitting custom counters only to the telemetry JSONL. [ref: C083 10ep]
- Do not repeat C074 TTFC alone, C073 CVT, C069/C070/C071/C072 or C081 SPMA as coverage fixes (carried forward). [ref: C083 10ep]
- Do not add task-index or protocol-literal branches, modify protected files, run Worker GPU training, or push Worker branches to GitHub. [ref: C083 10ep]
- Do not record C082 GBLS as algorithm-falsified at 10ep: its canonical gate passed and the GUARD_FAILED was a harness schema/telemetry-aggregation bug fixed in df2d45ed; await real 30ep/200ep results before any falsification claim. [ref: C082 10ep_guard_bug_remediated]

## Evidence index (knowledge_archive refs)
- C071 -> knowledge_archive/C071.md
- C072 -> knowledge_archive/C072.md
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