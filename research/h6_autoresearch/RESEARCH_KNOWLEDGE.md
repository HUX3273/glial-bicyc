# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=122; latest=C122; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C115 [stage10_manual_pending|-] sha=f673b3004a9c | 因果: Replacing the task-index activation indicators with a stor | 干预: Activation gates: bicyc_lebt.Appr.pre_train_process lebt_activ | 变化: lebt_active = 1[t>=5] -> 1[n_old(t)>=50]; apg_ga
- C116 [stage10_manual_pending|-] sha=c1601b5e5629 | 因果: Fitting the boundary operator to a fixed convergence state | 干预: Epoch bound and stopping rule of the two boundary adapter refi | 变化: for epoch in range(nepochs // 2) -> for epoch in
- C117 [stage10_failed|-] sha=de910c712611 | 因果: Carrying the task-phase adapter SGD momentum buffer into t | 干预: Adapter SGD momentum buffer transfer from bicyc_apg.Appr.train | 变化: b_0^refit = b_T^task (same theta=adapter_module,
- C118 [stage10_failed|-] sha=1ce95caf2ad8 | 因果: Reweighting real boundary-refit pairs by the bounded densi | 干预: Per-sample weighting of the primary pair-MSE term in bicyc_leb | 变化: loss_cur = mean_i ||A(z_old,i)-z_new,i||^2 -> su
- C119 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8dd3d15f5e3d | 因果: Replacing the linear influence by a concave, monotone, sca | 干预: The default (_w is None) L_new2old branch of bicyc_lebt.Appr._ | 变化: L_new2old = mean_i r_i -> mean_i 2 kappa s^2 (sq
- C120 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=98630fa47059 | 因果: The adapter's output layer is linear in its hidden feature | 干预: Post-refit closure of the adapter's last Linear layer in bicyc | 变化: min_{W2,b2} (1/N) sum_i ||W2 h_i + b2 - y_i||^2 
- C121 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -
- C122 [agent_waiting|-] sha=- | 因果: [direction D] Discriminative LEBT routing-basis dynamics ( | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C117] C118 CSWR (density-ratio responsibility reweighting w=p_old/(p_old+q_t) of the boundary-refit pair MSE): the raw canonical 10ep ar
- [C117] NOT falsified: C117 AMOC (task-phase adapter SGD momentum carry into the boundary refit). No training step ran (all logged attempt
- [C117] Do not re-submit the specific bounded density-ratio responsibility reweighting w = p_old/(p_old+q_t) of the boundary-refit pair MS
- [C117] Do not place C117 AMOC in do_not_repeat and do not describe it as algorithm-falsified or crashed: it has no canonical metrics (dir

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C117] What is the exact root cause of the recurring verify-artifact vs Controller experiment_identity_hash mismatch (dirty worktree guar
- [C117] Does C117 AMOC (momentum carry on identical adapter parameters/hyperparameters) improve the boundary transport map once it is actu
- [C117] Does bounding the per-sample influence of the anchor tail (C119 RHA) reduce the 200ep diagonal collapse on LEBT-active tasks while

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C120 30ep (ALGORITHM_GATE_FAILED)): "Evolve round for the failed reference C120 (VPL, sha 98630fa4, parent C074 3e2b5361) and sibling C119 (RHA, sha 8dd3d15f, parent C074). C120 10ep seed0 was STAGE_PASSED only via the exploratory Channel B (P0 9/10 d_A_inc +0.607 / d_A_last +2.260 / d_F_last +1.880; P3 13/20 +1.822/+2.420/-0.120; formal reasons P3 d_F_last -0.12 and P3 coverage 13/20, already"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C119 (RHA, sibling) 10ep seed0 (evidence/C119/10ep/result.json): ALGORITHM_GATE_FAILED only on coverage (P0 7/10, P3 15/20); six signed deltas positive (P0 +0.716/+1.710/+1.600; P3 +0.943/+1.660/+0.550); RHA active: rha_active=1, rha_calls 170/80, rha_weight_mean 0.8975/0.9036, rha_tail_frac_mean 0.0059/0.1197, rha_fallback_calls 0. [ref: C120 30ep]
- C074 parent canonical: 10ep formal pass (P0 8/10 +0.767/+1.990/+1.740; P3 16/20 +0.924/+1.780/+0.680); 30ep fail (P0 7/10 +1.198/+1.360/-0.230; P3 14/20 +1.192/+2.410/+0.520); 200ep fail (2-seed mean P0 +0.897/-0.160/+0.825, per-seed coverage 6/10; P3 +0.277/+0.200/+5.190, coverage 9-10/20). 200ep P3 seed0 diagonal deltas t0..t4 >= 0 and LEBT-active t>=5 ... [ref: C120 30ep]
- C116 raw 10ep STAGE_PASSED (a2bf6297db95): +1 refit epoch lifted all six deltas (P0 +1.000/+2.040/+1.860 cov 8/10; P3 +1.016/+1.870/+0.770 cov 16/20); c116_refit_stopped_early=0 -> refit is optimization-limited. [ref: C120 30ep]
- Source facts (base 98630fa4): adapter = Sequential(Linear(64,2048), GELU, Linear(2048,64)); refit runs nepochs//2 epochs (5/15/100 at 10/30/200ep; P0 19 batches/epoch, P3 9) of SGD lr 0.01, momentum 0.9, wd 5e-4, clip 1.0; loss = F.mse_loss(A_g(z_old), z_new) + support_weight * support_anchor_loss(A_g, old_means, w_aff, b_aff) + alpha * loss_ac; A_g(x) = x ... [ref: C120 30ep]
- Source algebra verified in unit tests: the routed pair loss ||A_W(x)-y||^2 equals ordinary least squares with routed target U* = x + (y-x) P^{-1} (P^2 cancels from the normal equations), and C120 solved the un-routed target y and guarded the un-routed MSE. [ref: C120 30ep]
- Stage-0 server CPU (fresh /tmp/h6_c121task_c121_r1 and /tmp/h6_c121task_c122_r1, base 98630fa4 git archive + 10-file payload, SHA256 0 mismatches, AST rc=0): C121 new tests 8/8 OK and 17-module regression 119/119 OK; C122 new tests 7/7 OK and 17-module regression 119/119 OK; remote dirs removed. [ref: C120 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C118 CSWR: the surviving verify log records the canonical 10ep metrics but no per-boundary telemetry (verify/1ce95caf2ad8 artifact is absent and the exp worktree was removed); the mechanism's realized weight ESS / logp gap / fallback counts on CIFAR-100 boundaries cannot be recovered from the surviving record. [ref: C117 10ep]
- Inherited C074 mechanisms (TTFC readout, LEBT routing from t>=5, APG old-class projection from t>=6, QMC-GC transport) remained active in C118's raw artifact; activation is not evidence of benefit (P3 F_last -2.87). [ref: C117 10ep]
- C120 VPL hypothesis that the exact ridge least-squares closure of the boundary adapter's linear output layer improves the deployed transport map and therefore retention is falsified at 30ep seed0: with the mechanism active at every boundary (vpl_applied=1, fallback=0) and pair MSE reduced 96-99% (0.658 -> 0.034 P0; 1.482 -> 0.033 P3), P0 collapsed to ... [ref: C120 30ep]
- C119 RHA hypothesis that capping the per-sample influence of the anchor residual tail lifts 10ep coverage is not supported at 10ep seed0: all six deltas positive but coverage P0 7/10 and P3 15/20 (both below C074 8/10 and 16/20) with active weights (rha_weight_mean 0.90, tail fraction 0.6% P0 / 12.0% P3). [ref: C120 30ep]
- C120 VPL was active at every boundary on both protocols (vpl_active=1, vpl_applied=1, vpl_fallback=0) and harmful at 30ep (P0 d_F_last -4.39, coverage 3/10); activation and a large pair-MSE reduction did not imply benefit. [ref: C120 30ep]
- C119 RHA was active (rha_calls 170 P0 / 80 P3, rha_weight_mean ~0.90, rha_fallback_calls 0) yet slightly below C074 on both coverage cells at 10ep. [ref: C120 30ep]
- Inherited H6-AR mechanisms (TTFC readout, LEBT routing from t>=5, APG old-class projection from t>=6, QMC-GC transport, affine support teacher, APG support refresh) remained active in both C119/C120 artifacts without preventing the failures. [ref: C120 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- C117's momentum-carry hypothesis remains untested; do not treat its record as falsification and do not put it in do_not_repeat. [ref: C117 10ep]
- Solving the un-routed least-squares problem while the deployed map is routed by P_A is a specification error: the routed loss equals ordinary least squares with target U* = x + (y - x) P^{-1}, and the quadratic routed support-anchor term belongs to the same normal equations. [ref: C120 30ep]
- A 3-4x last-layer weight-norm increase with a 96-99% pair-MSE drop is a warning sign of linear-block compensation on low-variance hidden directions and of off-support extrapolation risk. [ref: C120 30ep]
- The 10ep Channel-B pass (exploratory tail) of C120 did not predict 30ep: P3 coverage was already 13/20 vs the parent 16/20 at 10ep. [ref: C120 30ep]
- The anchor-tail channel is not the binding 10ep bottleneck: RHA (C119) was active with positive aggregate deltas yet one coverage cell short on both protocols. [ref: C120 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- 衰减重叠模态的 A-map 输运强度能否同时保住 P0 覆盖与 P3 正收益。 [ref: C009 30ep]
- Does a support-bounded closure (C121 STVP) or a trunk-absorbed closure (C122 AVP) recover 30ep old-class retention without losing the refit optimisation gain? [ref: C120 30ep]
- What are the realised deployment-support displacement (stvp_support_disp_rel vs unconstrained) and the linear-block weight norm (avp_w_norm_s0..s2) on real CIFAR-100 boundaries? [ref: C120 30ep]
- Is the residual pair MSE after the exact linear solve (0.034/0.033 at 30ep) reducible by a few trunk epochs at equal weight norm, or is the hidden width 2048 itself the limit? [ref: C120 30ep]
- Do C121/C122 pass the formal 10ep Channel A gate (six deltas > 0 and coverage 8/10 P0, 16/20 P3)? [ref: C120 30ep]
- Is the 200ep acquisition collapse on LEBT-active tasks (diagonal -15..-22pp) independent of the boundary-closure retention channel? [ref: C120 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not re-submit C115 SGAT stored-class-count activation (LEBT n_old>=50, APG n_old>=60): canonical 10ep P3 coverage 11/20 with negative P3 d_A_inc/d_F_last. [ref: C117 10ep]
- Do not claim a 10ep single-seed screen pass as long-horizon or coverage robustness evidence; C074 passed 10ep and failed 30ep/200ep. [ref: C117 10ep]
- Do not re-submit an unconstrained exact ridge closure of the boundary adapter's last layer on the un-routed pair objective (C120 VPL): 30ep P0 d_F_last -4.39, coverage 3/10, P3 d_F_last -1.68 with active closure. [ref: C120 30ep]
- Do not treat a 96-99% boundary-pair MSE reduction or a positive 10ep Channel-B pass as evidence of improved deployed transport or long-horizon retention. [ref: C120 30ep]
- Do not re-submit C119 RHA (Huberized anchor residual) as a 10ep coverage fix: 7/10 P0, 15/20 P3 with active weights. [ref: C120 30ep]
- Do not claim a 10ep single-seed screen pass as long-horizon or coverage robustness evidence; C074 and C120 passed 10ep and failed 30ep. [ref: C120 30ep]

## Evidence index (knowledge_archive refs)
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
- C119 -> knowledge_archive/C119.md
- C120 -> knowledge_archive/C120.md