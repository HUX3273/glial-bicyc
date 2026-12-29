# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=120; latest=C120; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C113 [stage200_manual_pending|10ep:STAGE_PASSED,30ep:STAGE_PASSED] sha=ce8380ebdec8 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
- C114 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=af9d604fdabb | 因果: Optimising the pooled two-view statistic and using the poo | 干预: bicyc_apg.Appr.train_backbone feature computation (one extra p | 变化: z_new = f(x) -> 0.5(f(x)+f(flip x)); z_old = f_o
- C115 [stage10_manual_pending|-] sha=f673b3004a9c | 因果: Replacing the task-index activation indicators with a stor | 干预: Activation gates: bicyc_lebt.Appr.pre_train_process lebt_activ | 变化: lebt_active = 1[t>=5] -> 1[n_old(t)>=50]; apg_ga
- C116 [stage10_manual_pending|-] sha=c1601b5e5629 | 因果: Fitting the boundary operator to a fixed convergence state | 干预: Epoch bound and stopping rule of the two boundary adapter refi | 变化: for epoch in range(nepochs // 2) -> for epoch in
- C117 [stage10_failed|-] sha=de910c712611 | 因果: Carrying the task-phase adapter SGD momentum buffer into t | 干预: Adapter SGD momentum buffer transfer from bicyc_apg.Appr.train | 变化: b_0^refit = b_T^task (same theta=adapter_module,
- C118 [stage10_failed|-] sha=1ce95caf2ad8 | 因果: Reweighting real boundary-refit pairs by the bounded densi | 干预: Per-sample weighting of the primary pair-MSE term in bicyc_leb | 变化: loss_cur = mean_i ||A(z_old,i)-z_new,i||^2 -> su
- C119 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -
- C120 [agent_waiting|-] sha=- | 因果: [direction C] Composition-aware Gaussian transport and mom | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C115] C115 SGAT hypothesis that replacing fixed task-index activation of LEBT/APG with stored-class-count thresholds (LEBT n_old>=50, AP
- [C115] C116's implicit 10ep expectation that the plateau stopping rule would actively terminate refits is falsified by its own telemetry:
- [C115] Do not re-submit C115 SGAT (stored-class-count gated LEBT n_old>=50 / APG n_old>=60 delaying P3 onset to tasks 10/12): canonical 1
- [C115] Do not place C116 HIBR in do_not_repeat or describe it as algorithm-falsified or crashed: its raw canonical 10ep artifact is STAGE

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C115] What is the exact root cause of the experiment_identity_hash mismatch between candidate-worktree verify artifacts and the Controll
- [C115] Does C116 HIBR (code identity a2bf6297db95, raw 10ep STAGE_PASSED) pass 30ep seed0 and 200ep seeds [0,1] once formally adjudicated
- [C115] Do C117 AMOC and C118 CSWR clear the strict 10ep seed0 gate on P0/P3, which of the recurring thin cells move, and do their boundar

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C117 10ep (EXPERIMENT_INCOMPLETE)): "Evolve round for nominal failed reference C117 (AMOC, sha de910c71261112facf23df2005eb93f4ed865781) and sibling C118 (CSWR, sha 1ce95caf2ad88bc9982a4bdde00fe79f5f979dca), both on parent C074 (3e2b5361), both recorded by Controller as stage10_failed after 17/12 attempts with EXPERIMENT_INCOMPLETE and gate=None. Direct inspection of autoresearch-lifecycle/repo"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C074 TTFC parent: 10ep PASS (P0 8/10, P3 16/20); 30ep FAIL (P0 d_F_last -0.23 cov 7/10; P3 cov 14/20); 200ep FAIL (P0 cov 6/10 both seeds; P3 cov 9-10/20 with late-task immediate collapse). [ref: C111 10ep]
- C074 30ep: P0 +1.198/+1.360/-0.230 cov 7/10; P3 +1.192/+2.410/+0.520 cov 14/20; 200ep P0 cov 6/10, P3 9-10/20. C076 200ep diagnostic rerun (aea505e8) shows immediate (diagonal) accuracy collapse on LEBT-active tasks deepening with task index and budget (P3 s0 t5 -3.2 -> t11 -15.2 -> t18 -22.4; P0 s0 t5 -1.2 -> t7 -5.7), B0 flat. [ref: C117 10ep]
- C116 raw 10ep STAGE_PASSED (verify/a2bf6297db95): P0 +0.9995/+2.0400/+1.8600 cov 8/10; P3 +1.0157/+1.8700/+0.7700 cov 16/20; telemetry c116_refit_epochs_run=6, c116_refit_epochs_cap=6, c116_refit_stopped_early=0 on both protocols -> the refit is optimization-limited and the plateau rule never fired. [ref: C117 10ep]
- Source fact (base 419a499d): bicyc_lebt._distill_routed default branch line 1139 L_new2old = F.mse_loss(z_old_hat, z_old); only L_new2old sends gradient to the backbone features z_new (z_new appears detached in L_old2new, both cycles and L_pair); lambda_bi=2.95, lambda_cycle=2.0. [ref: C117 10ep]
- Source fact: adapter = Sequential(Linear(S, 32*S), GELU, Linear(32*S, S)) with S=64 (hidden 2048); boundary refit warm-starts from adapter_module and runs nepochs//2 epochs of SGD lr 0.01, momentum 0.9, wd 5e-4, clip 1.0, milestones (30,60,90); 10ep refit steps 95 (P0, 19 batches/epoch) / 45 (P3, 9 batches/epoch); 9/19 boundaries. [ref: C117 10ep]
- C119 Stage-0 server CPU (fresh /tmp/h6_c119task_c119_r1, base 419a499d archive + 11-file payload, SHA256 0 mismatches, AST rc=0): tests/test_h6_c119_rha.py 10/10 OK, 16-module regression 112/112 OK, remote dir removed. [ref: C117 10ep]
- C120 Stage-0 server CPU (fresh /tmp/h6_c119task_c120_r1, base 419a499d archive + 9-file payload, SHA256 0 mismatches, AST rc=0): tests/test_h6_c120_vpl.py 7/7 OK, 16-module regression 112/112 OK, remote dir removed. [ref: C117 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- C113 FNIR was active on 100% of routed batches with zero fail-closed yet missed P3 coverage by one cell (15/20). [ref: C114 10ep]
- Inherited C074 mechanisms remained active in both raw artifacts (diag_counts: apg 358-367 / 718-737 records, lebt 10/20, pgq 19/39, pgq_eval 55/210) without removing the recurring P3 thin cells t8/t13/t14/t19 or P0 t5/t9; activation counts are not evidence of benefit. [ref: C115 10ep]
- C118 CSWR (density-ratio responsibility reweighting w=p_old/(p_old+q_t) of the boundary-refit pair MSE): the raw canonical 10ep artifact computed on identical algorithm code (head 6d4909b98b80) shows ALGORITHM_GATE_FAILED with P3 d_F_last -2.870 (parent +0.680), P3 d_A_inc +0.0364 and coverage 12/20 (parent 16/20), P0 coverage 7/10 -> the hypothesis that ... [ref: C117 10ep]
- NOT falsified: C117 AMOC (task-phase adapter SGD momentum carry into the boundary refit). No training step ran (all logged attempts died on the dirty-tree guard) and no canonical metrics exist; per 5B this is an infrastructure/identity failure, not an algorithm failure, and must not be placed in do_not_repeat. [ref: C117 10ep]
- C117 AMOC never activated: the experiment worktree was dirty at dispatch so h6_verify refused to measure; zero refit steps ran and no c117_* telemetry was produced (no evidence about the mechanism's effect either way). [ref: C117 10ep]
- C118 CSWR: the surviving verify log records the canonical 10ep metrics but no per-boundary telemetry (verify/1ce95caf2ad8 artifact is absent and the exp worktree was removed); the mechanism's realized weight ESS / logp gap / fallback counts on CIFAR-100 boundaries cannot be recovered from the surviving record. [ref: C117 10ep]
- Inherited C074 mechanisms (TTFC readout, LEBT routing from t>=5, APG old-class projection from t>=6, QMC-GC transport) remained active in C118's raw artifact; activation is not evidence of benefit (P3 F_last -2.87). [ref: C117 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- 10ep passes are not predictive of long-horizon success (C074, C076, C082, C101); every candidate must keep the 30ep/200ep confirmation boundary explicit. [ref: C110 10ep]
- C118's raw canonical artifact (same algorithm code) indicates that bounded density-ratio reweighting of the boundary-refit pairs damages P3 retention severely (d_F_last -2.87, coverage 12/20) even though P0 A_last/A_inc rose; support-extrapolation reweighting in 64-D is fragile and should not be re-submitted without a fundamentally different density ... [ref: C117 10ep]
- C117's momentum-carry hypothesis remains untested; do not treat its record as falsification and do not put it in do_not_repeat. [ref: C117 10ep]
- The only refit-side change with positive 10ep evidence is C116 (+1 epoch lifting all six deltas with zero plateau stops), which identifies refit under-optimization as a binding constraint; C120 (VPL) targets exactly that constraint with an exact linear-block solve rather than more steps, while C119 (RHA) targets the anchor's linear influence tail. [ref: C117 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does C117 AMOC (momentum carry on identical adapter parameters/hyperparameters) improve the boundary transport map once it is actually evaluated on clean worktrees? It remains untested. [ref: C117 10ep]
- Does bounding the per-sample influence of the anchor tail (C119 RHA) reduce the 200ep diagonal collapse on LEBT-active tasks while preserving the C074 retention advantage? Requires the formal 10ep/30ep/200ep ladder. [ref: C117 10ep]
- Does an exact variable-projection closure of the adapter's linear output layer (C120 VPL) improve the deployed transport map beyond the fixed 45/95-step SGD budget, or is the SGD endpoint already near the ridge optimum (vpl_rel_improve ~ 0)? [ref: C117 10ep]
- Are the 10ep coverage gate failures (P3 14-15/20 in most of C060-C118) dominated by task-level noise on 1-2 thin cells, or by a systematic LEBT-active acquisition deficit? [ref: C117 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not claim 10ep single-seed pass or six positive aggregate deltas as coverage/long-horizon success; C074 passed 10ep and failed 30ep/200ep. [ref: C115 10ep]
- Do not re-submit the specific bounded density-ratio responsibility reweighting w = p_old/(p_old+q_t) of the boundary-refit pair MSE (C118 CSWR) without a fundamentally different density estimator and a mechanism that protects P3 retention: raw canonical 10ep artifact shows P3 d_F_last -2.870 and coverage 12/20 vs parent 16/20 (formal verdict ... [ref: C117 10ep]
- Do not place C117 AMOC in do_not_repeat and do not describe it as algorithm-falsified or crashed: it has no canonical metrics (dirty-tree guard, 0 training steps); its hypothesis is untested. [ref: C117 10ep]
- Do not re-submit C115 SGAT stored-class-count activation (LEBT n_old>=50, APG n_old>=60): canonical 10ep P3 coverage 11/20 with negative P3 d_A_inc/d_F_last. [ref: C117 10ep]
- Do not claim a 10ep single-seed screen pass as long-horizon or coverage robustness evidence; C074 passed 10ep and failed 30ep/200ep. [ref: C117 10ep]

## Evidence index (knowledge_archive refs)
- C105 -> knowledge_archive/C105.md
- C106 -> knowledge_archive/C106.md
- C109 -> knowledge_archive/C109.md
- C110 -> knowledge_archive/C110.md
- C111 -> knowledge_archive/C111.md
- C112 -> knowledge_archive/C112.md
- C113 -> knowledge_archive/C113.md
- C114 -> knowledge_archive/C114.md
- C115 -> knowledge_archive/C115.md
- C116 -> knowledge_archive/C116.md
- C117 -> knowledge_archive/C117.md
- C118 -> knowledge_archive/C118.md