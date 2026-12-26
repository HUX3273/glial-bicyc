# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=58; latest=C058; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C051 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=8093fe68a0ed | 因果: The retention value of the LEBT new->old anchor is concent | 干预: Per-sample weighting of L_new2old inside bicyc_lebt._distill_r | 变化: L_new2old := mean_i w_i * mean_s (D_g(z_new_i)_s
- C052 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=05d40a109505 | 因果: Re-expressing the protection basis in the live frame by th | 干预: bicyc_lebt_apg._current_operator old-class projector basis Q o | 变化: Q_live = R^T Q with R = U V^T, C = Z_old_c^T Z_n
- C053 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=3d290c178ebc | 因果: Feeding the CE head radially equalised features (cosine cl | 干预: CE criterion input geometry on the LEBT-routed path (criterion | 变化: f~_i = (r_bar/r_i) f_i with r_bar = mean_j ||f_j
- C054 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b7cf3414f9ed | 因果: Tangent-projecting the stored covariance at the class mean | 干预: Readout state only: self.covs_inverted rebuilt from Pi Sigma P | 变化: Sigma~_c = Pi_c Sigma_c Pi_c with Pi_c = I - u_c
- C055 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=10c5dc0b95cd | 因果: A unit-sphere trace-normalized rotation-equivariant covari | 干预: Backbone anti-collapse scalar alpha*loss_ac(features_cls, beta | 变化: loss_ac = -mean min(L_kk, beta) on raw Cholesky 
- C056 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=7218be86dade | 因果: Removing only the inner detach of L_cycle_new keeps forwar | 干预: Autograd connectivity of L_cycle_new in bicyc_lebt.Appr._disti | 变化: r_new = A_g(D_g(z_new)) - sg(z_new) instead of A
- C057 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C058 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C054] C054 TPRC hypothesis that tangent-projecting stored readout covariances removes radial covariance inflation as a binding cause of
- [C054] C053 RAH hypothesis that radial-equalized CE head features fix LEBT-era newest-task acquisition is falsified at 10ep: P0 t9 tag di
- [C054] Do not repeat readout covariance/precision shape, trace, tangent-projection or self-distance edits (C036 inert, C043, C046, C054)
- [C054] Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041).

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C054] Which H6-internal mechanism lifts both LEBT-era acquisition (tag diagonals) and terminal coverage simultaneously on P0 (>=8/10) an
- [C054] Does the raw Cholesky variance hinge in backbone loss_ac actually shut off or distort the covariance spectrum in real H6-AR trajec
- [C054] Does closing the inner detach of L_cycle_new reduce the detached round-trip residual ||A_g(D_g(z_new))-z_new|| and align live feat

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C056 10ep (ALGORITHM_GATE_FAILED)): "C056 (CCFG, cycle-closed feature gradient on the LEBT new-space cycle, sha 7218be86dade, parent C015 7dfec3241f23) failed the 10ep seed0 v3_strict screen: gate reasons P3.d_A_inc -0.0731, P3.d_A_last -0.1300, P3.d_F_last -0.2200, coverage P0 7/10 < 8/10 and P3 9/20 < 16/20. Its P0 vector stayed positive (+0.560/+0.183/+1.510) with terminal deltas [3.2,0.0,2."

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 没有 C007 200ep 结果，也没有 10ep/30ep seed1 结果；不能把这些结果描述为跨种子稳健性或统计显著性证据。 [ref: C007 30ep]
- C042 (remove adapter loss_ac in boundary fit only) 10ep: P0 +1.07/+0.26/+2.01 coverage 7/10; P3 +1.79/+0.879/+0.60 coverage 15/20. [ref: C054 10ep]
- C055 10ep seed0: P0 +1.48/+0.559/+1.52 cov 7/10 terminal deltas [3.5,-0.1,2.4,1.4,2.4,-0.9,6.0,0.0,2.0,-1.9]; P3 +1.64/+0.971/+0.33 cov 16/20 terminal deltas [2.0,1.4,1.2,2.0,5.2,0.6,6.6,1.6,-1.4,3.0,0.6,0.0,8.6,-2.6,-2.8,1.8,2.0,0.8,5.2,-3.0]; only gate reason P0 coverage 7/10. [ref: C056 10ep]
- C015 parent 10ep seed0: P0 8/10 (+1.44/+0.469/+1.73) terminal deltas [3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0]; P3 16/20 (+1.94/+0.909/+0.74) terminal deltas [2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]; 30ep: P0 5/10 (+0.02/+0.268/-0.43), P3 13/20 (+1.35/+0.346/+0.28) with early P3 tasks t1..t5 at ... [ref: C056 10ep]
- C051 30ep seed0 (SRWA): P0 -0.15/+0.229/-0.35 cov 5/10; P3 +1.53/+0.363/+0.67 cov 13/20; P0 LEBT-era diag t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2. [ref: C056 10ep]
- C015 30ep within-class covariance trace grew P0 273.6->605.2 (2.2x, 9 boundaries) and P3 325.8->1984.6 (6.1x, 19 boundaries) with flat between-class scatter; per-hop factor 1.092 (P0) vs 1.100 (P3). [ref: C056 10ep]
- R358 forensics: 30ep boundary A optimizer steps 255 (P0) vs 120 (P3); boundaries 9 vs 19; total A steps ~2295 vs ~2280; class transports 450 vs 950. [ref: C056 10ep]
- Source audit (base ce092b7b): bicyc.Appr.get_optimizer is horizon-relative (0.3/0.6/0.9 x nepochs), bicyc.Appr.get_adapter_optimizer is absolute (30,60,90) = 0.3/0.6/0.9 x (200//2); boundary/backbone integrated LR ratio 1.50 at 10/30ep vs 0.50 at 200ep. [ref: C056 10ep]
- Source audit (base ce092b7b): the boundary refit in both _adapt_unrouted_quadrature and _adapt_routed keeps only MSE + alpha*loss_ac + affine-center anchor (weight n_old/n_pairs) and drops lambda_cycle=2.0 and lambda_pair=0.05; no C001-C056 candidate changed get_adapter_optimizer or that refit objective. [ref: C056 10ep]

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
- C015 APG support-refresh prior was active at every post-task-0 boundary (support_installed=1, non-degenerate pold weights) yet did not prevent the 30ep P0 coverage collapse (5/10). [ref: C054 10ep]
- C056 CCFG hypothesis that closing the inner detach of L_cycle_new (route cycle gradients into backbone features and inner D via (J_Ag J_Dg - I)) improves LEBT-era terminal coverage without hurting retention is falsified at 10ep: P3 aggregate deltas turned negative (-0.130/-0.073/-0.220) and P3 coverage fell to 9/20, while P0 improved only modestly (cov 7/10 ... [ref: C056 10ep]
- C055 USIA hypothesis that replacing the saturated raw-Cholesky loss_ac by a unit-sphere trace-normalised logdet isotropy penalty lifts LEBT-era acquisition across protocols is falsified at 10ep on P0 coverage (7/10 < 8/10, t1 -0.1, t5 -0.9, t9 -1.9) despite passing P3 (16/20) and keeping all six deltas positive. [ref: C056 10ep]
- The recurring assumption that any verified, active single-term perturbation on the C015 lineage preserves its 10ep coverage margin (8/10, 16/20) is falsified again by both C055 and C056. [ref: C056 10ep]
- C056 CCFG: verified forward-identical, gradient-active change on the LEBT new-space cycle (parent gradient [z_new, D, A] = [None, None, non-None], closed path non-zero on all three in the C056 validation), yet the 10ep gate failed with P3 aggregate deltas negative and P3 coverage 9/20. [ref: C056 10ep]
- C055 USIA: backbone isotropy penalty active on LEBT-era tasks (gradient_norm telemetry non-zero where parent loss_ac saturates), yet P0 coverage stayed 7/10 with t1/t5/t9 negative while P3 stayed 16/20. [ref: C056 10ep]
- C015's APG support-refresh calibration and separability gate remain active (support_installed=1 at every post-task-0 boundary) yet did not prevent the 30ep P0 collapse (5/10) nor the 10ep zero-margin cliff. [ref: C056 10ep]

## Cross-experiment lessons
- **Affine/support-anchor family C001–C004:** repeated ridge/covariance-aware reparameterizations did not survive 30ep; do not revisit without a genuinely new mathematical mechanism. [ref: legacy baseline/R3xx synthesis]
- 模块激活、机制发生、机制有益是三个不同层级；通用 lebt 计数只能证明第一层，不能证明 Fisher 几何稳定了旧类路由。 [ref: C007 30ep]
- APG 暴露增益必须有下界且应基于读出相关的旧类判别性，而非随任务跳数单调累积的原始位移。 [ref: C008 200ep]
- 表示学习的反坍缩正则与 transport-map 拟合不是同一目标。C042 的数值测试显示 alpha*loss_ac 会抬高低方差映射坐标的方差，而纯 pair-MSE 仍能学习映射，提供了可检验的方差偏置通道。 [ref: C040 10ep]
- Cycle/composition gradients on the backbone are protocol-fragile: closing the inner detach of L_cycle_new (C056) flipped P3 aggregates negative and cut P3 coverage to 9/20 while P0 stayed positive, showing that changing backbone feature gradients at LEBT-era tasks is not a stable lever across task granularity. [ref: C056 10ep]
- The boundary-local A-map refit is a distinct, less explored channel: it is the only phase acting once per boundary on every stored old-class Gaussian, its optimizer schedule is budget-dependent (absolute milestones 30/60/90 vs horizon-relative backbone), and its objective drops the joint cycle term on the old-class support; both are source-verified and ... [ref: C056 10ep]
- Both active candidates (C055, C056) still show the classic pattern: positive P0 aggregates coexist with coverage failure, and P3 behaves differently from P0; future candidates must state per-task terminal predictions rather than aggregate expectations. [ref: C056 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Does the old-class protection basis Q stay aligned with the live backbone frame within a routed task? [ref: C049 10ep]
- Does the boundary A-map refit's 3x budget-dependent LR dose (absolute milestones 30/60/90) or its missing old-support cycle consistency contribute to the 30ep coverage collapse (P0 5/10, P3 13/20) and per-hop covariance expansion (2.2x/6.1x)? [ref: C056 10ep]
- Why does P3 keep F_last positive at 30ep while P0 turns negative, and why do early pre-onset P3 tasks erode at 30ep (-3.4 t1, -4.0 t2) after being positive at 10ep? [ref: C056 10ep]
- Does the frozen distiller D_g extrapolate usefully on stored old-class support, or is its extrapolation too biased to serve as a prototype target? [ref: C056 10ep]
- Can any boundary-local perturbation keep the exact 10ep margin while systematically lifting the borderline tasks rather than reshuffling them? [ref: C056 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041). [ref: C054 10ep]
- Do not repeat closing/altering the autograd connectivity of L_cycle_new in backbone training (C056 CCFG, C027) or bypass-detaching D_g (C045). [ref: C056 10ep]
- Do not repeat backbone loss_ac replacements (C055 USIA) or readout covariance/precision/prototype writes (C036 inert, C043, C046, C048, C054). [ref: C056 10ep]
- Do not repeat optimizer-state carry on the boundary adapter (C005, C020, C025, C037, C044) or anchor dose/geometry variants (C029, C045, C047, C051) as if untried. [ref: C056 10ep]
- Do not repeat mask/profile edits of LEBT routing or D_g (C049, C050), QMC/transport closures (C011, C016, C026, C028, C032, C033, C039, C042, C043, C044, C048) or APG projector-basis/free-gain edits (C024, C040, C052). [ref: C056 10ep]
- Do not interpret six positive aggregate deltas as terminal coverage; do not add task-index or protocol-literal branches, modify protected harness/evaluator/B0/pins files, run extra seeds/budgets, or push Worker branches to GitHub. [ref: C056 10ep]

## Evidence index (knowledge_archive refs)
- C045 -> knowledge_archive/C045.md
- C046 -> knowledge_archive/C046.md
- C047 -> knowledge_archive/C047.md
- C048 -> knowledge_archive/C048.md
- C049 -> knowledge_archive/C049.md
- C050 -> knowledge_archive/C050.md
- C051 -> knowledge_archive/C051.md
- C052 -> knowledge_archive/C052.md
- C053 -> knowledge_archive/C053.md
- C054 -> knowledge_archive/C054.md
- C055 -> knowledge_archive/C055.md
- C056 -> knowledge_archive/C056.md