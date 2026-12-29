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
- C113 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=ce8380ebdec8 | 因果: Bounded reinvestment of the APG-suppressed CE component, f | 干预: CE-only feature gradient at the shared 64-D feature tensor in  | 变化: g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambd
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C111 10ep (ALGORITHM_GATE_FAILED)): "Evolve round for failed reference C111 (PVQ-FNIR, sha bc059cba) and sibling C112 (TLGC, sha 62694636), both on parent C074 (3e2b5361) and both 10ep seed0 v3_strict ALGORITHM_GATE_FAILED with valid canonical matrices (not runtime crashes). C111 was the exact manual target MR-20261229T064436Z-849563 (brain/C111-PVQ-FNIR @ bf657daa): P0 d_A_last +2.050, d_A_inc"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- RESOLVED BASELINE IDENTITY (2026-12-29, closed): B0-H6WEIGHT is the official BiCyc B0 after hyperparameter search and is the better-performing version of Official-B0. It is the sole official acceptance comparator for all gates; no separate Official-B0 identity gap exists and this must not be re-litigated.
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C088 AQW sibling 10ep seed0 failed only on P3 coverage 15/20 < 16/20 with all six signed deltas positive (task failure_context). [ref: C087 10ep]
- C111 telemetry (diag_counts P0/P3): fnir_activation_frac 1.0/1.0, fail_closed 0/0, negative_sample_frac 0/0, raw_norm_mean 0.0328/0.0390, lost_norm_mean 0.00249/0.00461, corr_norm_mean 7.94e-5/2.17e-4, mean_gate_mean 0.1167/0.0580, max_gen_eig_mean 10.82/24.62, old_rank_mean 64/64, old_classes 90/95, corr_raw_cos_mean 0.636/0.658. [ref: C111 10ep]
- Exact C101 PVQ parent 10ep: P0 +2.06/+0.828/+1.60 coverage 8/10; P3 +1.77/+0.965/+0.59 coverage 16/20 (STAGE_PASSED); 30ep FAIL (P0 d_F_last -0.92 cov 6/10; P3 d_F_last -0.01 cov 16/20); 200ep vs B0-H6WEIGHT six 2-seed means positive but coverage P0 6/10, P3 9-10/20; task decomposition P0 I -1.00/R +1.22pp, P3 I -7.34/R +7.55pp. [ref: C111 10ep]
- C112 TLGC 10ep seed0 (sha 62694636, evidence b6942fe7): P0 +1.33/+0.511/+0.05 cov 7/10; P3 +0.53/-0.067/+1.13 cov 13/20; gate reasons coverage P0 7/10, P3 13/20, P3 d_A_inc not > 0; telemetry c112_mu_innov_mean 0.280/0.427, c112_cov_rel_mean 0.208/0.226, c112_trace_ratio_mean 0.933/0.950. [ref: C111 10ep]
- C074 TTFC parent: 10ep PASS (P0 8/10, P3 16/20); 30ep FAIL (P0 d_F_last -0.23 cov 7/10; P3 cov 14/20); 200ep FAIL (P0 cov 6/10 both seeds; P3 cov 9-10/20 with late-task immediate collapse). [ref: C111 10ep]
- Source fact: H6-AR composite APG operator P_eff = 0.25 P_APG + 0.75 P_old with top-16 old-class between-class Q and pold weights; only L_new2old = MSE(D_g(z_new), z_old) carries KD gradient into the backbone; stored prototype means equal the mean of pooled two-view features 0.5(f(x)+f(flip x)). [ref: C111 10ep]
- Stage-0 CPU verification this round: C113 server r1 17 payload files SHA256 0 mismatches, AST rc=0, new tests 22/22 (FNIR 11 + PVQ 11), 17-module regression 123/123; C114 server r2 18 payload files SHA256 0 mismatches, AST rc=0, new tests 20/20 (PVT 9 + PVQ 11), 17-module regression 123/123; remote dirs removed. [ref: C111 10ep]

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
- < [ref: C094 10ep]
- C109 SCC was active on routed batches (scc_active) and kept all six aggregate deltas positive but did not lift P3 coverage above 14/20; conflict removal alone does not clear the coverage cells. [ref: C110 10ep]
- C074 TTFC and C101 PVQ are active on the canonical readout path and improve 10ep/early-stage metrics, but do not prevent late-task immediate acquisition collapse at 200ep. [ref: C110 10ep]
- C112 TLGC hypothesis that replacing the QMC cloud-moment closure with the tangent-linear closure (A_g(mu), sym(J Sigma J^T)) reduces protocol-length-dependent state distortion enough to improve terminal coverage is not supported at 10ep seed0: despite active closure innovation (mu_innov_mean 0.280/0.427, cov_rel_mean 0.208/0.226) coverage fell to P0 7/10 ... [ref: C111 10ep]
- C111 FNIR hypothesis is NOT listed as falsified: the operator was active on all routed batches and all six signed deltas were positive; only P3 terminal coverage missed by one cell (15/20 vs 16/20). The stronger claim 'FNIR as dosed by the continuous gate is sufficient to clear P3 coverage at 10ep' is unsupported by the single-seed screen, but the mechanism ... [ref: C111 10ep]
- C111 FNIR was active on 100% of routed batches with zero fail-closed and zero safety masking, but its correction norm was only 0.24%/0.56% of the raw CE gradient norm because the old-class margin Fisher is full rank (64/64) and the trace-normalised generalized gate concentrates most spectral mass below the gate (mean gate 0.117/0.058); thin P3 cells ... [ref: C111 10ep]
- C112 TLGC was active on every boundary (closure innovation nonzero: mu_innov 0.280/0.427, cov_rel 0.208/0.226, trace_ratio 0.933/0.950) yet P3 d_A_inc turned negative and coverage dropped to 13/20: the tangent closure traded acquisition for F_last (P0 +0.05, P3 +1.13). [ref: C111 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Single-seed 10ep/30ep results remain screening evidence only and must not be described as cross-seed robustness. [ref: C083 10ep]
- Six positive aggregate signed deltas can coexist with a coverage gate failure: C111's aggregate means improved over the exact C101 PVQ parent while thin P3 cells t5/t10/t13/t14/t19 moved down; per-task terminal delta vectors must be read alongside aggregate deltas. [ref: C111 10ep]
- C111 is a near-miss, not a falsified mechanism; C112 TLGC changed stored moments strongly (cov_rel ~0.21-0.23) and improved F_last but lost P3 acquisition (d_A_inc -0.067) and coverage (13/20), showing closure-rule replacement shifts the acquisition/retention trade-off rather than clearing coverage. [ref: C111 10ep]
- The C101 PVQ readout and stored prototypes consume the pooled two-view statistic 0.5(f(x)+f(flip x)) while training losses and the frozen old teacher consume single-view features; eval telemetry measures a nonzero convention gap (pool shift 0.044-0.086, flip chord 0.50-0.76), motivating C114 PVT as a training-side statistic-parity mechanism distinct from ... [ref: C111 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does the exact manual target FNIR (C113) reproduce its 10ep six-positive-delta / P3 15-of-20 coverage outcome or cross 16/20 under the current harness, and does any 10ep gain survive 30ep/200ep? [ref: C111 10ep]
- Does C114 PVT (pooled two-view training statistic + pooled frozen teacher) lift late-task immediate acquisition I_t on P3 t14/t19 and P0 t9 while preserving PVQ relative retention R_t? [ref: C111 10ep]
- What is the batch-level view-chord magnitude (pvt_view_chord_mean) and pooled old-teacher delta (pvt_old_pool_delta_mean) on real H6-AR training batches, and how much does the doubled BatchNorm running-statistic update per optimizer step affect the trajectory? [ref: C111 10ep]
- Which mechanism lifts the recurring P3 terminal cells t5/t8/t13/t14/t19 without sacrificing early tasks, given that many 10ep all-positive candidates miss 16/20 by one or two cells? [ref: C111 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not re-open the Official-B0 vs B0-H6WEIGHT baseline identity question or request a separate Official-B0 comparison; B0-H6WEIGHT is the resolved official acceptance baseline.
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not modify readout, evaluation, B0, Gate, or protected files [ref: C039 10ep]
- Do not tune FNIR coefficients, rank or gate form after the C111 10ep coverage miss; the manual taskbook forbids tuning after a failed stage. [ref: C111 10ep]
- Do not re-submit C112 TLGC tangent-linear closure replacing QMC cloud moments without a materially new mechanism (P3 d_A_inc -0.067, coverage 13/20). [ref: C111 10ep]
- Do not describe C111/C113 as falsified: all six signed deltas were positive and only P3 coverage missed by one cell; do not list the FNIR mechanism as a permanent do-not-repeat. [ref: C111 10ep]
- Do not add additive full-rank feature-shaping losses (C110 RGF destroyed all six deltas and coverage), CE/KD conflict surgery (C099/C109), APG operator edits (C087-C089), anchor metric/dose/decision edits (C094-C098, C100-C103), or boundary-refit pooling (C106) as substitutes for PVT. [ref: C111 10ep]
- Do not treat six positive aggregate deltas, active counters or nonzero telemetry as coverage or gate success; do not claim 30ep/200ep robustness from a single-seed 10ep screen. [ref: C111 10ep]

## Evidence index (knowledge_archive refs)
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
- C111 -> knowledge_archive/C111.md
- C112 -> knowledge_archive/C112.md