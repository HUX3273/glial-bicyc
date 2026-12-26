# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=54; latest=C054; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C047 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6363456743f9 | 因果: Decompose the boundary feature change into a closed-form r | 干预: _distill_routed feature-facing L_new2old (the only LEBT term t | 变化: L_new2old_eff = MSE(D_g(z_new.detach()), z_old) 
- C048 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8e809b25315a | 因果: The exact optimum of the mean squared chordal distance on  | 干预: QMC prototype write in _adapt_unrouted_quadrature and _adapt_r | 变化: mu_new = (s/||s||) * ||mean_i Y_i|| with s = mea
- C049 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=011f30d245cc | 因果: Scoring actual returned U_old columns by Fisher Rayleigh q | 干预: LEBTController.build ca_old/ov_old routing energy profiles (an | 变化: v_old = diag(U_old^T C_slow U_old) for ca_old re
- C050 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0a743e5134d4 | 因果: Swapping branch weights to x P_D + D(x)(I-P_D) anchors con | 干预: LEBTSpectralTransport.forward branch weights on D only (via LE | 变化: D_g(x)=(1-m)x+m D(x) replaced by D_g^swap(x)=m x
- C051 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=8093fe68a0ed | 因果: The retention value of the LEBT new->old anchor is concent | 干预: Per-sample weighting of L_new2old inside bicyc_lebt._distill_r | 变化: L_new2old := mean_i w_i * mean_s (D_g(z_new_i)_s
- C052 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=05d40a109505 | 因果: Re-expressing the protection basis in the live frame by th | 干预: bicyc_lebt_apg._current_operator old-class projector basis Q o | 变化: Q_live = R^T Q with R = U V^T, C = Z_old_c^T Z_n
- C053 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -
- C054 [agent_waiting|-] sha=- | 因果: [direction F] New source-grounded mechanisms beyond the fi | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C049] FMRP (C049): reallocating LEBT D-mask protection from raw C_slow variance to actual-column Fisher Rayleigh quotients fails to impr
- [C049] PSST (C050): inverting the branch weights of D_g so consolidated modes take the identity anchor and plastic modes delegate to D we
- [C049] Do not repeat Fisher-Rayleigh routing-profile reallocation (C049) or D_g branch-polarity swap (C050), or any further mask/profile
- [C049] Do not use the dynamic APG activity state channel (K, P_APG) as the carrier of an expected effect: its composite weight is 0.025.

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C049] Is the LEBT-era acquisition deficit (P0 t9 -2.0, P3 t19 -2.6 at 10ep; P3 30ep birth deltas t4 -3.4, t10 -6.4) set by the new->old
- [C049] Does the old-class protection basis Q stay aligned with the live backbone frame within a routed task?
- [C049] Can any non-inert mechanism on the C015 lineage keep the exact 10ep margin (8/10, 16/20) and also survive 30ep, where the parent P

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C051 30ep (ALGORITHM_GATE_FAILED)): "C051 (SRWA, sample-conditional new->old anchor reweighting, sha 8093fe68a0ed) passed the 10ep screen and failed the 30ep confirmation: P0 d_A_last -0.150, d_A_inc +0.229, d_F_last -0.350, coverage 5/10; P3 d_A_last +1.530, d_A_inc +0.363, d_F_last +0.670, coverage 13/20 (gate reasons P0.d_A_last and P0.d_F_last not > 0, both coverages below 80%). Its 30ep P0"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- During a routed task the stored old-class prototypes means[:n_old] and old_model(x) share the previous feature frame; the boundary adapter A_g transports them at the next boundary. [ref: C049 10ep]
- C035 and C036 10ep vectors are bit-identical to C015 (e.g. P0.d_A_inc 0.46909523809523535) because official runs patch eval to the official normalized readout and never execute _evaluate_raw_gate, leaving their readout-state changes inert. [ref: C049 10ep]
- C051 30ep seed0 vector: P0 d_A_last -0.150, d_A_inc +0.229, d_F_last -0.350, coverage 5/10; P3 +1.530/+0.363/+0.670, coverage 13/20; gate ALGORITHM_GATE_FAILED. [ref: C051 30ep]
- C051 30ep P0 terminal deltas [2.4, -0.8, 1.3, -1.8, 0.3, -1.8, -2.1, 2.1, 0.1, -1.2]; diag deltas on LEBT-era tasks t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2; P3 terminal deltas [1.2,-3.8,-2.2,-0.6,-2.8,0.4,2.4,-0.8,2.4,5.8,0.2,-0.6,-1.8,5.8,4.0,0.0,8.4,4.4,6.4,1.8]. [ref: C051 30ep]
- C052 10ep seed0 vector: P0 +1.37/+0.45/+1.75, coverage 6/10; P3 +1.91/+0.89/+0.76, coverage 14/20; fails coverage only. [ref: C051 30ep]
- C015 parent 10ep seed0: P0 8/10 (+1.44/+0.469/+1.73), terminal deltas [3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]; P3 16/20 (+1.94/+0.909/+0.74), terminal deltas [2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]; 30ep P0 5/10 (+0.02/+0.268/-0.43), P3 13/20 (+1.35/+0.346/+0.28). [ref: C051 30ep]
- C045 (bypass-detached D_g) 10ep: P0 9/10 (+0.53/+1.70/+1.14) but P3 14/20 with d_F_last -1.00; C047 (affine-frame anchor) 10ep: P0 8/10, P3 12/20, d_F_last -3.83; C046 (precision trace equalisation): P0 6/10, P3 16/20. [ref: C051 30ep]
- Canonical readout (bicyc.Appr.eval with is_normalization=True) compares F.normalize(features) with F.normalize(means) under covs_inverted = inv(norm_cov(shrink_cov(covs, 3))); the acquisition CE head is affine on raw features; C015 30ep within-class trace grew P0 273.6->605.2 and P3 325.8->1984.6 with between-class scatter flat. [ref: C051 30ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- 30ep 通过即可预测 200ep 成功的推断对 C008 不成立。 [ref: C008 200ep]
- C040 的 activation_counts 只声明通用 apg/pgq，effect_counters={}；通用行数无法区分父机制和 C040 自身贡献，后续候选必须提供独立的结构化边界/任务记录。 [ref: C040 10ep]
- Historical inertness note: C035/C036's readout-state mechanisms are empty ops under the official runner (identical vectors to C015), because the patched eval never reads class_ca_states / covs_inverted_readout. [ref: C049 10ep]
- C051 hypothesis that per-sample old-support-relevance reallocation of the LEBT new->old anchor lifts LEBT-era terminal coverage is falsified at 30ep: P0 coverage stayed 5/10 and d_A_last/d_F_last turned negative despite active weighting (anchored_batches>0, unit-mean weights). [ref: C051 30ep]
- C052 hypothesis that rotating the APG old-class projector basis into the live frame by paired-feature orthogonal Procrustes lifts terminal coverage is falsified at 10ep: coverage 6/10 (P0) and 14/20 (P3) with aggregate deltas essentially unchanged from the parent. [ref: C051 30ep]
- The recurring assumption that a verified, active perturbation of a single loss term, projector or anchor keeps the C015 10ep margin is falsified again: at 30ep the P0 aggregate advantage collapses to ~0 even when the mechanism is active. [ref: C051 30ep]
- C051 SRWA anchor weighting: active on the routed path (unit-mean per-sample weights from max cosine of z_old to stored old means) and slightly improved the 30ep aggregate over the parent (P0 d_A_last +0.229 vs +0.020, d_F_last -0.350 vs -0.430; P3 +1.530/+0.363/+0.670 vs +1.350/+0.346/+0.280) yet coverage stayed 5/10 and 13/20. [ref: C051 30ep]
- C052 Procrustes live-frame basis rotation: active with finite frob_dev/basis_subspace_shift telemetry yet left P0/P3 aggregates nearly identical to the parent and coverage at 6/10 and 14/20. [ref: C051 30ep]
- C015 APG support-refresh calibration remains active (support_installed=1 at every post-task-0 boundary, non-degenerate pold weights) but did not prevent the 30ep P0 collapse. [ref: C051 30ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- Verified engineering execution (SHA-verified server CPU tests, 81/81 regression) is orthogonal to gate outcome; both C049 and C050 were clean implementations that still failed screening by coverage. [ref: C049 10ep]
- The newest LEBT-era task fails with zero forgetting in nearly every candidate (P0 t9 -2.0, P3 t19 -2.6 at 10ep for C015); releasing the raw-coordinate anchor raises it (C045 t9 +1.2, C047 t19 +9.2) but costs P3 retention, so the acquisition objective geometry is a frontier-shifting target rather than anchor dose. [ref: C051 30ep]
- At 30ep the P0 LEBT-era diag accuracy is below B0 on all five tasks while raw within-class covariance trace grows 2-6x; both the acquisition head (raw-feature affine CE) and the readout precision (raw-covariance metric on normalised features) consume coordinates the canonical readout discards or distorts. [ref: C051 30ep]
- Verified activation and clean engineering are orthogonal to gate outcome: C051 and C052 both had verified activation/telemetry and failed; readout-state edits must land in covs_inverted to be active (C035/C036 were inert). [ref: C051 30ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- If both C051 and C052 fail with verified activation, should the next round isolate transport-map error on stored old support rather than training-loss allocation or projector-frame geometry? [ref: C049 10ep]
- Does the 30ep P0 acquisition deficit come from per-sample radial/norm drift of CE-trained features (C053) or from the raw-coordinate anchor? [ref: C051 30ep]
- Does transport-induced radial covariance inflation (trace 2.2x P0, 6.1x P3) deform the old-class readout metric enough to matter (C054)? [ref: C051 30ep]
- Can any non-inert mechanism on the C015 lineage keep the exact 10ep margin (8/10, 16/20) and lift the 30ep coverage (P0 5/10, P3 13/20)? [ref: C051 30ep]
- Which per-task terminal margins are irreducible single-seed noise vs systematic: why do C051 and C052 keep the same aggregate deltas while flipping different tasks? [ref: C051 30ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要在 A/B 独立正式实验前合并 XPAS 与 pure-transport adapter fitting，也不要让一个候选依赖另一个候选的开关才能工作。 [ref: C040 10ep]
- Do not interpret six positive aggregate deltas as terminal coverage; inspect per-task terminal deltas on LEBT-era tasks. [ref: C049 10ep]
- Do not add task-index or protocol-literal branches, modify protected harness/evaluator/B0 files, run extra seeds/budgets, or push Worker branches to GitHub. [ref: C049 10ep]
- Do not repeat mask/profile re-parameterisations of LEBT routing or D_g (C049, C050), anchor dose/geometry variants (C045, C047, C051), transport closures (C011, C016, C026, C028, C032, C033, C039, C042, C043, C044, C048) or the Procrustes protection basis (C052) without a genuinely new dominant-channel mechanism. [ref: C051 30ep]
- Do not rely on _evaluate_raw_gate-only state (class_ca_states, covs_inverted_readout); rewrite only state consumed by the patched official eval (means, covs, covs_inverted). [ref: C051 30ep]
- Do not interpret six positive aggregate deltas as terminal coverage; inspect per-task terminal deltas and coverage counts on LEBT-era tasks. [ref: C051 30ep]

## Evidence index (knowledge_archive refs)
- C041 -> knowledge_archive/C041.md
- C042 -> knowledge_archive/C042.md
- C043 -> knowledge_archive/C043.md
- C044 -> knowledge_archive/C044.md
- C045 -> knowledge_archive/C045.md
- C046 -> knowledge_archive/C046.md
- C047 -> knowledge_archive/C047.md
- C048 -> knowledge_archive/C048.md
- C049 -> knowledge_archive/C049.md
- C050 -> knowledge_archive/C050.md
- C051 -> knowledge_archive/C051.md
- C052 -> knowledge_archive/C052.md