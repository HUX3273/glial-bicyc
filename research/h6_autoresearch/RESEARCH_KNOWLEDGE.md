# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=112; latest=C112; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C105 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0a13211ab497 | 因果: rebuilding the new-space basis U_new (with M_A, P_A, W_cyc | 干预: LEBTController new-space A-router state (U_new, ca_new, ov_new | 变化: U_new, P_A: HypergraphBasis(Z_pre = f_old(D_t), 
- C106 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=dc3cbc1edcab | 因果: pooling both sides of every boundary-refit pair over the t | 干预: the per-batch paired feature construction inside bicyc_lebt.Ap | 变化: (z_old, z_new) = (f_old(x), f_t(x)) -> (0.5(f_ol
- C107 [agent_retry|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C108 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C109 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=fb8c6940be1f | 因果: Symmetric removal of each objective's opposing component ( | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook after CE/KD/ | 变化: if <g_c,g_k><0: g_c_perp=g_c-(d/||g_k||^2)g_k, g
- C110 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6389063a75e3 | 因果: Adding a bounded, scale-free, label-aware class-conditiona | 干预: bicyc_apg.Appr.train_backbone total_loss on features_kd; new h | 变化: L_RGF = mean_i(1-<u_i,m_{y_i}>) + mean_{c<c'}(1-
- C111 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -
- C112 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C104] C103 DMA hypothesis that protecting the readout's old-class argmin decision structure (decision-margin anchor with margin 0.05, no
- [C104] C104 UAC hypothesis is NOT falsified by its 10ep outcome and must not be listed as refuted: all six signed deltas are positive (P0
- [C104] Do not re-submit C103's decision-margin anchor or tune its margin / mix it with the coordinate anchor: it failed 10ep with d_F_las
- [C104] Do not describe C104 as an algorithmically falsified design: it failed only the P3 coverage count (15/20) with all six deltas posi

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C104] Is the C104 routed-vs-unrouted collapse gap positive on real batches, and does the C104 relocation close one P3 terminal cell at 3
- [C104] Does rebuilding the LEBT A-router basis from post-training activity change the transported prototypes' alignment measurably (c105_
- [C104] Does the single-view vs two-view functional mismatch in the boundary refit matter at all (is c106_view_gap_new materially nonzero

### 在研 / 未落地候选意图（避免跨轮重复与并行撞车）
- C107 [agent_retry]: [direction C] Composition-aware Gaussian transport and moment-closure accumulation
- C108 [agent_waiting]: [direction C] Composition-aware Gaussian transport and moment-closure accumulation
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C110 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C110 (RGF readout-geometry Fisher objective, sha 6389063a) and sibling C109 (SCC symmetric CE/KD conflict removal, sha fb8c6940), both on parent C074 (3e2b5361) and both 10ep seed0 v3_strict ALGORITHM_GATE_FAILED with valid canonical matrices (not runtime crashes). C110 failed all six signed deltas and both coverage counts:"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- Source fact: the terminal acc_tag row for t>=5 is computed by bicyc_lebt.Appr._evaluate_raw_gate (raw-feature Mahalanobis with covs_inverted = inv(norm_cov(shrink_cov(cov, 3)))), and class_ca_states stays all-zero so the Ca gate is 1.0 in H6-AR. [ref: C104 10ep]
- C109 SCC 10ep seed0 (sha fb8c6940): P0 +1.670/+0.690/+1.530 coverage 8/10; P3 +1.500/+0.948/+0.480 coverage 14/20; only gate reason coverage P3 14/20 < 16/20. [ref: C110 10ep]
- C074 TTFC parent (sha 3e2b5361): 10ep PASS (P0 8/10, P3 16/20); 30ep FAIL (P0 d_F_last -0.23, cov 7/10; P3 cov 14/20); 200ep FAIL (P0 d_A_last -0.16, cov 6/10 both seeds; P3 cov 9-10/20, late-task immediate collapse). [ref: C110 10ep]
- C101 PVQ (sha 08d06ee8): 10ep PASS; 30ep FAIL (P0 d_F_last -0.92 cov 6/10, P3 d_F_last -0.01 cov 16/20); 200ep positive aggregate metric deltas vs B0-H6WEIGHT with P0 cov 6/10 and P3 cov 9-10/20; task decomposition I=-1.00/-7.34pp, R=+1.22/+7.55pp. [ref: C110 10ep]
- Recent 10ep all-positive-delta candidates (C094-C098, C104, C109) still land at P3 coverage 14-15/20; the binding constraint is the P3 16/20 terminal coverage count, concentrated on t5/t8/t13/t14/t19 (P0 t5/t9). [ref: C110 10ep]
- Source facts: train_backbone CE reads route_gradient(features, P) (identity forward, backward grad @ P.T); P_eff = 0.25 P_APG + 0.75 (I - 0.475 Q Q^T) with Q top-16 old-class between-class directions; the only backbone-reaching KD term is L_new2old = MSE(D_g(z_new), z_old) with lambda_bi=2.95; patch_eval_official makes bicyc.Appr.eval the canonical readout ... [ref: C110 10ep]
- C110 is an algorithmic Gate failure, not CANDIDATE_RUNTIME_ERROR: canonical acc_tag matrices exist and all eight gate reasons are metric-based. [ref: C110 10ep]
- Stage-0 CPU verification this round: C111 server r2 16 payload files SHA256 0 mismatches, AST rc=0, new tests 11/11, 16-module regression 112/112; C112 server r1 9 payload files SHA256 0 mismatches, AST rc=0, new tests 7/7, 16-module regression 112/112. [ref: C110 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C104 UAC was active and improved all six aggregate deltas on both protocols, yet did not lift the P3 coverage count above 15/20; one P3 terminal cell stayed below the matched B0 row. [ref: C104 10ep]
- C109 SCC is NOT falsified by its 10ep outcome: all six signed deltas are positive and only P3 coverage 14/20 missed the gate; its conflict-removal hypothesis remains open rather than refuted. [ref: C110 10ep]
- C074 TTFC and C101 PVQ long-horizon sufficiency claims are refuted at 30ep/200ep: readout-convention improvements pass 10ep but fail 30ep and yield poor terminal coverage at 200ep (C074 P0 cov 6/10; C101 P0 6/10, P3 9-10/20). [ref: C110 10ep]
- Prior C099 Pareto premise that CE/KD frequently conflict destructively was already refuted by its own positive mean cosine telemetry (0.049/0.063); C109 addressed the remaining symmetric-removal question, not the Pareto premise. [ref: C110 10ep]
- C110 RGF was active on every batch (rgf_active=1, rgf_calls 2230 P0 / 1870 P3, rgf_loss ~0.145) yet severely harmful: within/between angular shaping on raw features conflicts with the coordinate KD anchor and the stored Gaussian geometry, collapsing both acquisition and retention. [ref: C110 10ep]
- C109 SCC was active on routed batches (scc_active) and kept all six aggregate deltas positive but did not lift P3 coverage above 14/20; conflict removal alone does not clear the coverage cells. [ref: C110 10ep]
- The inherited C074 stack (QMC-GC quadrature state, whitened_centers_fisher-requested LEBT basis that actually dispatches class-centre scatter, APG support refresh + separability gate, TTFC readout) stayed active in C110/C109 without preventing the coverage shortfall; C101 PVQ readout gains are horizon-dependent. [ref: C110 10ep]
- C074 TTFC and C101 PVQ are active on the canonical readout path and improve 10ep/early-stage metrics, but do not prevent late-task immediate acquisition collapse at 200ep. [ref: C110 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Active mechanism != effective mechanism: verify both activation counters and terminal coverage [ref: C039 10ep]
- The user manual request MR-20261229T064436Z-849563 and Brain branch brain/C111-PVQ-FNIR define C111 as the exact PVQ-FNIR implementation; the Controller evaluates with --h6-variant H6-AR, so the candidate flag must be enabled on H6-AR with H6-AR-FNIR as an identical alias (same resolution as C109/C110). [ref: C110 10ep]
- 10ep passes are not predictive of long-horizon success (C074, C076, C082, C101); every candidate must keep the 30ep/200ep confirmation boundary explicit. [ref: C110 10ep]
- Readout-convention gains (TTFC, PVQ) are horizon-dependent estimator effects and cannot substitute for training-side acquisition mechanisms; C111 therefore keeps PVQ frozen as the parent and adds only a CE-gradient reinvestment. [ref: C110 10ep]
- For a state-side mechanism such as C112 TLGC, the closure innovation telemetry (mu_innov, cov_rel, trace_ratio against the retained QMC cloud moments) is the direct falsifier of whether the moment closure rule is non-inert on real boundaries. [ref: C110 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Does FNIR recover late-task immediate acquisition I_t on P3 t14/t19 and preserve PVQ relative retention R_t/F_last at 10ep, 30ep and 200ep? [ref: C110 10ep]
- On real P0/P3 boundaries, is the QMC Gaussian closure materially different from the tangent-linear closure (c112_mu_innov_mean, c112_cov_rel_mean, c112_trace_ratio_mean), and does tangent closure improve terminal coverage? [ref: C110 10ep]
- Which mechanism lifts the recurring P3 terminal cells t5/t8/t13/t14/t19 without sacrificing early tasks, given that many 10ep all-positive candidates miss 16/20 by one or two tasks? [ref: C110 10ep]
- Does the P3 coverage barrier require a mechanism that simultaneously improves late-task acquisition and old-task relative retention rather than trading one for the other? [ref: C110 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not treat a 10ep/30ep pass or positive aggregate deltas as predicting 200ep success. [ref: C074 200ep]
- Do not re-submit C101 PVQ alone as a coverage fix or describe readout-convention edits as training-side improvements; PVQ is only the frozen parent of C111. [ref: C110 10ep]
- Do not re-submit closure edits that patch a scalar/rank-one/projection coordinate of the cloud-moment state (C011/C016/C026/C028/C032/C042/C043/C048) as TLGC; C112 is the closure-rule replacement (A(mu), sym(J Sigma J^T)). [ref: C110 10ep]
- Do not add additive feature-shaping losses (C110), CE/KD conflict surgery (C099/C109), anchor metric/moment/decision edits (C100-C103), readout metric-matrix edits (C046/C053/C054/C071/C072), APG operator edits (C087-C089), clip-budget reallocation (C093) or covariance gauge edits (C082/C085) into C111 or C112 without a materially new mechanism. [ref: C110 10ep]
- Do not treat six positive aggregate deltas, active counters or nonzero telemetry as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed 10ep screen; do not tune after a failed stage. [ref: C110 10ep]

## Evidence index (knowledge_archive refs)
- C097 -> knowledge_archive/C097.md
- C098 -> knowledge_archive/C098.md
- C099 -> knowledge_archive/C099.md
- C100 -> knowledge_archive/C100.md
- C101 -> knowledge_archive/C101.md
- C102 -> knowledge_archive/C102.md
- C103 -> knowledge_archive/C103.md
- C104 -> knowledge_archive/C104.md
- C105 -> knowledge_archive/C105.md
- C106 -> knowledge_archive/C106.md
- C109 -> knowledge_archive/C109.md
- C110 -> knowledge_archive/C110.md