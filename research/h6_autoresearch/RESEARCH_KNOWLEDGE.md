# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=118; latest=C118; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C111 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=bc059cbae313 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
- C112 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6269463618e5 | 因果: Replacing the cloud-moment closure by the tangent-linear ( | 干预: Stored old-class sufficient-statistics write in bicyc_lebt.App | 变化: (mean(A(X)), cov(A(X))) -> (A(mu), sym(J Sigma J
- C113 [stage200_manual_pending|10ep:STAGE_PASSED,30ep:STAGE_PASSED] sha=ce8380ebdec8 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
- C114 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=af9d604fdabb | 因果: Optimising the pooled two-view statistic and using the poo | 干预: bicyc_apg.Appr.train_backbone feature computation (one extra p | 变化: z_new = f(x) -> 0.5(f(x)+f(flip x)); z_old = f_o
- C115 [stage10_failed|-] sha=96a8e502f3e1 | 因果: Replacing the task-index activation indicators with a stor | 干预: Activation gates: bicyc_lebt.Appr.pre_train_process lebt_activ | 变化: lebt_active = 1[t>=5] -> 1[n_old(t)>=50]; apg_ga
- C116 [stage10_failed|-] sha=a2bf6297db95 | 因果: Fitting the boundary operator to a fixed convergence state | 干预: Epoch bound and stopping rule of the two boundary adapter refi | 变化: for epoch in range(nepochs // 2) -> for epoch in
- C117 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C118 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C114] C114 PVT hypothesis that training on the pooled two-view statistic (student and frozen old teacher) lifts late-task acquisition an
- [C114] C113/C111 FNIR hypothesis that bounded reinvestment of the APG-suppressed CE component clears the P3 coverage gate is falsified at
- [C114] Do not re-submit C114 PVT (pooled two-view training statistic + pooled old teacher) as a coverage fix without a materially new mec
- [C114] Do not tune FNIR coefficients/rank/gate after the C111/C113 10ep coverage miss, and do not re-submit C112 TLGC tangent-linear clos

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C114] Which mechanism lifts the four recurring P3 cells t8/t13/t14/t19 (and P0 t5/t9) by at least 2 pp without losing the existing +4..+
- [C114] Does aligning LEBT/APG activation to the stored-class state (C115: n_old >= 50/60) lift P3 coverage while leaving P0 bit-identical
- [C114] Does capping the boundary adapter refit at a horizon-invariant convergence state (C116: <= 6 epochs) remove the 30ep/200ep forgett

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C115 10ep (INFRA_RETRYING)): "Evolve round for nominal failed reference C115 (SGAT, sha 96a8e502f3e1) and sibling C116 (HIBR, sha a2bf6297db95), both on parent C074 (3e2b5361), both recorded by Controller as stage10_failed after 12 attempts INFRA_RETRYING with gate=None. Direct inspection of the canonical artifacts in autoresearch-lifecycle/verify/<sha>/result.json shows otherwise: both"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- Across 115 verified 10ep runs the modal coverage pair is (P0 7/10, P3 15/20) or (8/10, 15/20); only 9 reach (8/10, 16/20). The H6-AR lineage terminal vector is nearly invariant: P0 losses t5/t9, P3 losses t8/t13/t14/t19 within about 1 pp across C074/C076/C082/C085/C101/C109/C111/C113. [ref: C114 10ep]
- C115 mechanism telemetry (diag_counts): c115_gate_active=1, c115_lebt_state_threshold=50, c115_apg_state_threshold=60, c115_lebt_deferred max=1 and c115_apg_deferred max=1 on P3 (0 on P0), c115_n_old max 90 (P0) / 95 (P3); C115 P0 deferred=0 consistent with P0 bit-identical reproduction. [ref: C115 10ep]
- C074 parent canonical metrics: 10ep P0 8/10 +0.7666/+1.9900/+1.7400, P3 16/20 +0.9240/+1.7800/+0.6800; 30ep P0 +1.198/+1.360/-0.230 cov 7/10, P3 +1.192/+2.410/+0.520 cov 14/20; 200ep P0 coverage 6/10, P3 coverage 9-10/20; recurring P3 thin cells t8/t13/t14/t19 and P0 t5/t9. [ref: C115 10ep]
- Source facts (base 9d4ac14e): bicyc_apg.Appr.train_backbone uses get_optimizer with SGD lr=0.1 (t=0) / 0.01 (t>0), wd=5e-4, momentum=0.9 on flat_params including adapter; boundary refit in bicyc_lebt warm-starts adapter from adapter_module and uses get_adapter_optimizer SGD lr_adapter=0.01, wd=5e-4, momentum=0.9 with fresh empty state; refit loops run ... [ref: C115 10ep]
- Code in both candidate worktrees adds real src/approach changes and independent mechanisms: C117 new h6_c117_amoc.py + bicyc_apg capture + both bicyc_lebt refit restores; C118 new h6_c118_cswr.py + both bicyc_lebt refit weighted pair losses; H6-AR config flags enabled per worktree only; no protected/tools/identity_pins edits. [ref: C115 10ep]
- Stage-0 engineering verification (server CPU, fresh exact-named dirs, base 9d4ac14e git archive, per-file SHA256 verified): C117 r1/r2 11-file payload 0 mismatches, AST rc=0, new tests 6/6 OK, 16-module related regression 112/112 OK; C118 r1/r2 10-file payload 0 mismatches, AST rc=0, new tests 7/7 OK, 16-module related regression 112/112 OK; remote dirs ... [ref: C115 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- = [ref: C035 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- < [ref: C094 10ep]
- H6-AR APG support prior, amap separability gate and TTFC readout were active in both cells (support_installed=1, exposure_gain max 1.0, sep_loss 0.034/0.170) without preventing the P3 thin cells. [ref: C114 10ep]
- C115 SGAT hypothesis that replacing fixed task-index activation of LEBT/APG with stored-class-count thresholds (LEBT n_old>=50, APG n_old>=60) makes the P3 operating point protocol-invariant and improves P3 coverage is falsified at 10ep seed0 by the canonical artifact: delaying P3 LEBT onset to task 10 and APG onset to task 12 dropped P3 terminal coverage ... [ref: C115 10ep]
- C116's implicit 10ep expectation that the plateau stopping rule would actively terminate refits is falsified by its own telemetry: c116_refit_stopped_early=0 and c116_refit_epochs_run=6 on both P0 and P3, so the realized 10ep change was solely the fixed 5->6 epoch refit extension; the plateau rule's effect remains untested at 30ep/200ep where the parent ... [ref: C115 10ep]
- C115 state-gated activation was active on P0/P3 (c115_gate_active=1; P3 deferred flags=1) but ineffective/harmful: P0 reproduced bit-for-bit and P3 metrics/coverage failed (11/20), showing the deferred onset itself caused the P3 loss. [ref: C115 10ep]
- C116 refit gate was active on both protocols (c116_gate_active=1, epochs_run=6=cap) but its plateau branch never fired (stopped_early=0); only the implicit 5->6 epoch extension was active and the raw canonical metrics passed the 10ep strict gate, so the mechanism was active only as an optimization-dose perturbation at 10ep. [ref: C115 10ep]
- Inherited C074 mechanisms remained active in both raw artifacts (diag_counts: apg 358-367 / 718-737 records, lebt 10/20, pgq 19/39, pgq_eval 55/210) without removing the recurring P3 thin cells t8/t13/t14/t19 or P0 t5/t9; activation counts are not evidence of benefit. [ref: C115 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- C116's telemetry shows the plateau rule never fired at 10ep (stopped_early=0, epochs_run=6): the raw STAGE_PASSED must be attributed to the fixed 6-epoch cap's implicit +1 epoch extension at 10ep (5->6, +20% boundary optimization), not to convergence gating; papers/postmortems must verify mechanism activation counters before attributing causal credit. [ref: C115 10ep]
- Boundary A-map refit optimization/objective is a sensitive but promising lever: +1 refit epoch shifted all six 10ep deltas positive in the raw C116 artifact while a harsher schedule change (C057 fractional LR milestones) failed catastrophically; protocol-dependent refit step budgets (85 vs 40 at 10ep; 255 vs 120 at 30ep) and 9 vs 19 boundaries remain the ... [ref: C115 10ep]
- The 10ep screen sits exactly at the coverage threshold (8/10, 16/20) with a nearly invariant thin-cell vector (P3 t8/t13/t14/t19, P0 t5/t9); aggregate six-delta gains without per-task terminal coverage are insufficient, and single-seed 10ep must never be stated as long-horizon robustness. [ref: C115 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Why do the same razor-thin cells fail across all candidates (P0 t5/t9, P3 t8/t13/t14/t19)? [ref: C071 10ep]
- Do C117 AMOC and C118 CSWR clear the strict 10ep seed0 gate on P0/P3, which of the recurring thin cells move, and do their boundary-level telemetry (c117_restored_buffers/momentum_norm/predicted_offset_norm; c118_weight_ess_frac/logp_gap_mean/fallback_batches) confirm non-degenerate operation on real CIFAR-100 runs? [ref: C115 10ep]
- Does the P3 benefit of fixed-index early onset (C115 evidence) imply earlier onset could help, or was t5/6 already optimal for P0 vs P3? Why did delaying P3 activation destroy coverage while P0 remained identical? [ref: C115 10ep]
- Why does the 10ep->30ep transition reverse aggregate gains on the H6-AR lineage (C074/C101) and which boundary-state quantity (transport map error, covariance shape, optimizer state) best predicts it? [ref: C115 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not place C116 HIBR in do_not_repeat or describe it as algorithm-falsified or crashed: its raw canonical 10ep artifact is STAGE_PASSED (ok=true) and the controller record is an INFRA_RETRYING identity-plumbing fault; recover by fixing the harness, not by altering the algorithm. [ref: C115 10ep]
- Do not re-submit cross-boundary momentum/second-moment carry into re-created adapter parameters (C005/C020/C025/C037 family) as a new mechanism; only same-parameter continuation (C117) is distinct. [ref: C115 10ep]
- Do not re-submit C057 fractional boundary-refit LR milestones (catastrophic 10ep failure) or C044 within-boundary Polyak tail EMA without new mathematics. [ref: C115 10ep]
- Do not describe C115/C116 as runtime crashes (no CANDIDATE_RUNTIME_ERROR traceback) or claim a Controller Gate verdict for them beyond the raw canonical artifacts; the controller classification is INFRA_RETRYING with gate=None. [ref: C115 10ep]
- Do not claim 10ep single-seed pass or six positive aggregate deltas as coverage/long-horizon success; C074 passed 10ep and failed 30ep/200ep. [ref: C115 10ep]

## Evidence index (knowledge_archive refs)
- C103 -> knowledge_archive/C103.md
- C104 -> knowledge_archive/C104.md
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