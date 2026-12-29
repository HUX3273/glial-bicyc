# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=116; latest=C116; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C109 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=fb8c6940be1f | 因果: Symmetric removal of each objective's opposing component ( | 干预: bicyc_apg.Appr.train_backbone feature-tensor hook after CE/KD/ | 变化: if <g_c,g_k><0: g_c_perp=g_c-(d/||g_k||^2)g_k, g
- C110 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6389063a75e3 | 因果: Adding a bounded, scale-free, label-aware class-conditiona | 干预: bicyc_apg.Appr.train_backbone total_loss on features_kd; new h | 变化: L_RGF = mean_i(1-<u_i,m_{y_i}>) + mean_{c<c'}(1-
- C111 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=bc059cbae313 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
- C112 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6269463618e5 | 因果: Replacing the cloud-moment closure by the tangent-linear ( | 干预: Stored old-class sufficient-statistics write in bicyc_lebt.App | 变化: (mean(A(X)), cov(A(X))) -> (A(mu), sym(J Sigma J
- C113 [stage30_manual_pending|10ep:STAGE_PASSED] sha=ce8380ebdec8 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
- C114 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=af9d604fdabb | 因果: Optimising the pooled two-view statistic and using the poo | 干预: bicyc_apg.Appr.train_backbone feature computation (one extra p | 变化: z_new = f(x) -> 0.5(f(x)+f(flip x)); z_old = f_o
- C115 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C116 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C111] C112 TLGC hypothesis that replacing the QMC cloud-moment closure with the tangent-linear closure (A_g(mu), sym(J Sigma J^T)) reduc
- [C111] C111 FNIR hypothesis is NOT listed as falsified: the operator was active on all routed batches and all six signed deltas were posi
- [C111] Do not tune FNIR coefficients, rank or gate form after the C111 10ep coverage miss; the manual taskbook forbids tuning after a fai
- [C111] Do not re-submit C112 TLGC tangent-linear closure replacing QMC cloud moments without a materially new mechanism (P3 d_A_inc -0.06

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C111] Does the exact manual target FNIR (C113) reproduce its 10ep six-positive-delta / P3 15-of-20 coverage outcome or cross 16/20 under
- [C111] Does C114 PVT (pooled two-view training statistic + pooled frozen teacher) lift late-task immediate acquisition I_t on P3 t14/t19
- [C111] What is the batch-level view-chord magnitude (pvt_view_chord_mean) and pooled old-teacher delta (pvt_old_pool_delta_mean) on real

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C114 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C114 (PVT, sha af9d604f, 10ep seed0) and sibling C113 (exact C111 PVQ-FNIR, sha ce8380eb, 10ep seed0), both on parent C074 (3e2b5361) and both ALGORITHM_GATE_FAILED with valid canonical matrices (not runtime crashes). C114 failed only on P3 terminal coverage 12/20 < 16/20 despite all six signed deltas positive (P0 +1.824/+2."

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C114 telemetry (diag_counts P0/P3): pvt_active 1.0/1.0, pvt_activation_frac 1.0/1.0, pvt_fail_closed 0/0, pvt_view_chord_mean_mean 0.683/0.572, pvt_old_pool_delta_mean_mean 0.347/0.305, pvt_pool_norm_ratio_mean 0.971/0.992, pvt_view_cosine_mean_mean 0.885/0.968, ttfc_active 1.0, sep_loss 0.034/0.170, support_conf_mean 0.332/0.444. [ref: C114 10ep]
- Sibling C113 (exact C111 PVQ-FNIR) 10ep seed0: P0 d_A_inc +0.811, d_A_last +2.050, d_F_last +1.640, coverage 8/10; P3 +0.977/+1.610/+0.390, coverage 15/20; single gate reason coverage P3 15/20; P3 terminal losses t5 (-0.2), t8 (-0.6), t13 (-3.4), t14 (-2.2), t19 (-3.6). [ref: C114 10ep]
- Parent C074 10ep pass: P0 8/10 (+0.767/+1.990/+1.740), P3 16/20 (+0.924/+1.780/+0.680); 30ep fail (P0 d_F_last -0.23, coverage 7/10; P3 coverage 14/20); 200ep fail (P0 coverage 6/10; P3 coverage 9-10/20). C101 PVQ 10ep pass (P0 8/10 +0.828/+2.06/+1.60; P3 16/20 +0.965/+1.77/+0.59) then 30ep fail (P0 d_F_last -0.92, coverage 6/10). [ref: C114 10ep]
- Across 115 verified 10ep runs the modal coverage pair is (P0 7/10, P3 15/20) or (8/10, 15/20); only 9 reach (8/10, 16/20). The H6-AR lineage terminal vector is nearly invariant: P0 losses t5/t9, P3 losses t8/t13/t14/t19 within about 1 pp across C074/C076/C082/C085/C101/C109/C111/C113. [ref: C114 10ep]
- Source facts (base d65df5f6): H6-AR activation gates are fixed task indices GLIA_LEBT_START_TASK=5 and GLIA_APG_START_TASK=6 (bicyc_lebt.pre_train_process, bicyc_apg._apg_gate_open); LEBT old-space basis is the whitened Fisher basis of stored centres with rank <= n_old-1 and cover 0.90 / max_rank 12; APG protection basis Q is the top-16 SVD of centred ... [ref: C114 10ep]
- Engineering verification this round (server CPU, fresh exact-named dirs): C115 11 payload files SHA256 0 mismatches, AST rc=0, new tests 10/10 OK, 17-module regression 112/112 OK; C116 10 payload files SHA256 0 mismatches, AST rc=0, new tests 11/11 OK, 17-module regression 112/112 OK; remote dirs removed. [ref: C114 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- < [ref: C094 10ep]
- C112 TLGC was active on every boundary (closure innovation nonzero: mu_innov 0.280/0.427, cov_rel 0.208/0.226, trace_ratio 0.933/0.950) yet P3 d_A_inc turned negative and coverage dropped to 13/20: the tangent closure traded acquisition for F_last (P0 +0.05, P3 +1.13). [ref: C111 10ep]
- C114 PVT hypothesis that training on the pooled two-view statistic (student and frozen old teacher) lifts late-task acquisition and coverage on top of the PVQ readout is falsified at 10ep seed0 on P3: although P0 improved strongly (d_A_last +2.66 vs parent +1.99; d_A_inc +1.82 vs +0.77), P3 coverage fell to 12/20 from the parent 16/20 with new early-task ... [ref: C114 10ep]
- C113/C111 FNIR hypothesis that bounded reinvestment of the APG-suppressed CE component clears the P3 coverage gate is falsified at 10ep seed0 (15/20 < 16/20; all six signed deltas stayed positive); this is a single-seed screen failure, and because the correction norm was only 0.24%/0.56% of the raw CE norm it does not prove the readout-margin-Fisher family ... [ref: C114 10ep]
- The implicit claim that the shared P3 thin cells t8/t13/t14/t19 can be removed by readout-side or training-side statistic changes alone (PVQ/FNIR/PVT) is not supported: every such variant stayed within one or two cells of the parent's 16/20. [ref: C114 10ep]
- C114 PVT was active on 100% of routed batches (pvt_active=1, pvt_activation_frac=1.0, fail_closed=0) with nonzero view chord (0.68/0.57) and pooled-teacher shift (0.35/0.30) yet reduced P3 coverage to 12/20. [ref: C114 10ep]
- C113 FNIR was active on 100% of routed batches with zero fail-closed yet missed P3 coverage by one cell (15/20). [ref: C114 10ep]
- H6-AR APG support prior, amap separability gate and TTFC readout were active in both cells (support_installed=1, exposure_gain max 1.0, sep_loss 0.034/0.170) without preventing the P3 thin cells. [ref: C114 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Pooled two-view training (C114 PVT) can lift P0 acquisition and A_last substantially while lowering P3 terminal coverage: aggregate mean gains and per-task coverage can move in opposite directions, so coverage must be read from the per-task terminal vector, not from the six deltas. [ref: C114 10ep]
- C074/C076/C082/C085/C101/C109/C111/C113 all share the same P3 losing cells t8/t13/t14/t19 and P0 t5/t9 within about 1 pp: the H6-AR terminal vector is structurally fixed, so single-mechanism statistic edits mostly reshuffle noise around 14-16/20. [ref: C114 10ep]
- The parent C074 sits exactly at the coverage threshold (8/10, 16/20); mechanisms whose 10ep trajectory perturbation is large (PVT, FNIR, SCC, TLGC, DABC) lose one to four cells, so conservative or invariance-type changes have a better chance of preserving the threshold. [ref: C114 10ep]
- Fixed task-index activation (5/6) and budget-proportional boundary refits (nepochs//2) are protocol/budget constants inside the H6-AR entry; they violate the mechanism-generality requirement and are directly testable as invariants (C115, C116). [ref: C114 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Does FNIR recover late-task immediate acquisition I_t on P3 t14/t19 and preserve PVQ relative retention R_t/F_last at 10ep, 30ep and 200ep? [ref: C110 10ep]
- Does aligning LEBT/APG activation to the stored-class state (C115: n_old >= 50/60) lift P3 coverage while leaving P0 bit-identical? [ref: C114 10ep]
- Does capping the boundary adapter refit at a horizon-invariant convergence state (C116: <= 6 epochs) remove the 30ep/200ep forgetting/coverage degradation of the lineage? [ref: C114 10ep]
- Why does pooled-view training (C114) improve P0 but hurt P3 early tasks t0-t2: doubled BN running-stat updates per step or halved view diversity per batch? [ref: C114 10ep]
- Does the small FNIR correction norm (0.24%/0.56% of CE norm) explain the C111/C113 near-miss, i.e. would a materially different readout-margin mechanism with larger leverage clear 16/20? [ref: C114 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not treat six positive aggregate deltas, active counters or nonzero telemetry as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed 10ep screen. [ref: C111 10ep]
- Do not re-submit C114 PVT (pooled two-view training statistic + pooled old teacher) as a coverage fix without a materially new mechanism: it reduced P3 coverage from 16/20 to 12/20 (P3 d_A_last +1.04 vs parent +1.78, d_F_last +0.43 vs +0.68) and added early-task losses t0-t2. [ref: C114 10ep]
- Do not tune FNIR coefficients/rank/gate after the C111/C113 10ep coverage miss, and do not re-submit C112 TLGC tangent-linear closure (P3 d_A_inc -0.067, coverage 13/20). [ref: C114 10ep]
- Do not add additive full-rank feature-shaping losses (C110 RGF), CE/KD conflict surgery (C099/C109), APG operator edits (C087-C089), anchor metric/dose/decision edits (C094-C098, C100-C103), or boundary-refit pooling (C106) as substitutes. [ref: C114 10ep]
- Do not describe C113/C114 as runtime crashes: both produced valid canonical matrices and failed only the P3 coverage cell (15/20, 12/20). [ref: C114 10ep]

## Evidence index (knowledge_archive refs)
- C101 -> knowledge_archive/C101.md
- C102 -> knowledge_archive/C102.md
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