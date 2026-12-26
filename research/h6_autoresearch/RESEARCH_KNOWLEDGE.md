# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=56; latest=C056; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C049 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=011f30d245cc | 因果: Scoring actual returned U_old columns by Fisher Rayleigh q | 干预: LEBTController.build ca_old/ov_old routing energy profiles (an | 变化: v_old = diag(U_old^T C_slow U_old) for ca_old re
- C050 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0a743e5134d4 | 因果: Swapping branch weights to x P_D + D(x)(I-P_D) anchors con | 干预: LEBTSpectralTransport.forward branch weights on D only (via LE | 变化: D_g(x)=(1-m)x+m D(x) replaced by D_g^swap(x)=m x
- C051 [stage30_failed|10ep:STAGE_PASSED,30ep:ALGORITHM_GATE_FAILED] sha=8093fe68a0ed | 因果: The retention value of the LEBT new->old anchor is concent | 干预: Per-sample weighting of L_new2old inside bicyc_lebt._distill_r | 变化: L_new2old := mean_i w_i * mean_s (D_g(z_new_i)_s
- C052 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=05d40a109505 | 因果: Re-expressing the protection basis in the live frame by th | 干预: bicyc_lebt_apg._current_operator old-class projector basis Q o | 变化: Q_live = R^T Q with R = U V^T, C = Z_old_c^T Z_n
- C053 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=3d290c178ebc | 因果: Feeding the CE head radially equalised features (cosine cl | 干预: CE criterion input geometry on the LEBT-routed path (criterion | 变化: f~_i = (r_bar/r_i) f_i with r_bar = mean_j ||f_j
- C054 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=b7cf3414f9ed | 因果: Tangent-projecting the stored covariance at the class mean | 干预: Readout state only: self.covs_inverted rebuilt from Pi Sigma P | 变化: Sigma~_c = Pi_c Sigma_c Pi_c with Pi_c = I - u_c
- C055 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -
- C056 [agent_waiting|-] sha=- | 因果: [direction B] Support-extrapolation-aware affine A-map anc | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C051] C051 hypothesis that per-sample old-support-relevance reallocation of the LEBT new->old anchor lifts LEBT-era terminal coverage is
- [C051] C052 hypothesis that rotating the APG old-class projector basis into the live frame by paired-feature orthogonal Procrustes lifts
- [C051] Do not repeat mask/profile re-parameterisations of LEBT routing or D_g (C049, C050), anchor dose/geometry variants (C045, C047, C0
- [C051] Do not rely on _evaluate_raw_gate-only state (class_ca_states, covs_inverted_readout); rewrite only state consumed by the patched

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C051] Does the 30ep P0 acquisition deficit come from per-sample radial/norm drift of CE-trained features (C053) or from the raw-coordina
- [C051] Does transport-induced radial covariance inflation (trace 2.2x P0, 6.1x P3) deform the old-class readout metric enough to matter (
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C054 10ep (ALGORITHM_GATE_FAILED)): "C054 (TPRC, tangent-projected readout covariance, sha b7cf3414f9ed) failed 10ep seed0 v3_strict only on P3 coverage 15/20 < 16/20 while all six signed deltas were positive: P0 d_A_last/d_A_inc/d_F_last = +1.06/+0.312/+0.37 (coverage 8/10), P3 = +1.30/+0.566/+0.07 (coverage 15/20). Its P0 per-task matrix shows TPRC lifted all five LEBT-era tag diagonals vs C0"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- C007、C008、C009 三个不同 APG/LEBT 机制变体均在 P0 长程覆盖上反复失败，说明这是跨机制的共同瓶颈。 [ref: C009 30ep]
- C015 10ep seed0: P0 +1.44/+0.469/+1.73 coverage 8/10 (failing t5 -0.3, t9 -2.0); P3 +1.94/+0.909/+0.74 coverage 16/20 (failing t8 -0.8, t13 -2.0, t14 -2.4, t19 -2.6); covered tasks include P0 t1 0.0, t7 0.2, t8 0.4 and P3 t5 0.2, t11 0.4. [ref: C054 10ep]
- C015 30ep seed0: P0 +0.02/+0.268/-0.43 coverage 5/10; P3 +1.35/+0.346/+0.28 coverage 13/20. C051 30ep seed0: P0 -0.15/+0.229/-0.35 coverage 5/10 with LEBT-era diag t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2; P3 +1.53/+0.363/+0.67 coverage 13/20. [ref: C054 10ep]
- R93 verified identity on all six verified 200ep matrices: F_last = P_w - A_last exactly (truncation inactive), so signed d_F_last = d_A_last - d_Pw. [ref: C054 10ep]
- C047 (affine-quotient anchor) 10ep: P0 +1.65/+0.499/+0.45 coverage 8/10; P3 +1.89/+1.348/-3.83 coverage 12/20; mean P3 peak gain d_Pw = +5.72 exceeded d_A_last +1.89, mechanically failing d_F_last. [ref: C054 10ep]
- C045 (bypass-detached D_g) 10ep: P0 +1.70/+0.526/+1.14 coverage 9/10; P3 +1.62/+0.956/-1.00 coverage 14/20. [ref: C054 10ep]
- C042 (remove adapter loss_ac in boundary fit only) 10ep: P0 +1.07/+0.26/+2.01 coverage 7/10; P3 +1.79/+0.879/+0.60 coverage 15/20. [ref: C054 10ep]
- C051/C052/C053 per-task terminal MAD vs C015 is only 0.24-0.45 pp (P0) and 0.45-0.74 pp (P3) while P0 coverage falls to 6/10 (C052) and P3 to 14-15/20, demonstrating high sensitivity of borderline tasks to small trajectory perturbations. [ref: C054 10ep]
- C015 30ep within-class covariance trace grew P0 273.6->605.2 (2.2x) and P3 325.8->1984.6 (6.1x) with between-class scatter flat; raw feature second moment s2_mean spans 4.41-15.42 (R10 ledger). [ref: C054 10ep]
- Source audit of all C001-C054 evidence snapshots: bicyc.py was edited only by C027; no prior candidate changed the backbone loss_ac call or functional, and no prior candidate removed the inner detach of L_cycle_new to close backbone feature gradients. [ref: C054 10ep]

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
- C054 TPRC hypothesis that tangent-projecting stored readout covariances removes radial covariance inflation as a binding cause of old-task retention loss is falsified at 10ep: P3 coverage 15/20 and F_last delta dropped from +0.74 (C015) to +0.07 while P0 old tasks t0/t1 flipped negative; the metric change redistributed margins rather than lifting coverage. [ref: C054 10ep]
- C053 RAH hypothesis that radial-equalized CE head features fix LEBT-era newest-task acquisition is falsified at 10ep: P0 t9 tag diag -2.2 and P3 t19 -3.2 did not improve vs C015 (-2.0/-2.6), and P3 coverage fell to 15/20. [ref: C054 10ep]
- C052 Procrustes live-frame rotation of APG old-class projector Q did not lift coverage (P0 6/10, P3 14/20) despite active rotation telemetry. [ref: C054 10ep]
- C051 SRWA per-sample anchor reweighting passed 10ep but failed 30ep (P0 5/10, P3 13/20), falsifying that fixed-dose per-sample reallocation prevents long-horizon collapse. [ref: C054 10ep]
- The recurring assumption that any verified, active single-term perturbation on the C015 lineage preserves the exact 10ep coverage margin is falsified across C049-C054; most land at P0 7-8/10 and P3 13-15/20. [ref: C054 10ep]
- C054 TPRC readout precision rewrite was active (fallbacks=0, precision_rel_change>0 on routed tasks) yet did not lift P3 terminal coverage (15/20) and reduced P0 F_last margin. [ref: C054 10ep]
- C053 RAH criterion path was active (calls>0, nonunit_fraction>0) yet LEBT-era newest-task diag deficits were unchanged. [ref: C054 10ep]
- C051 SRWA anchor weighting was active at 30ep (anchored_batches>0, unit-mean weights) yet P0 coverage stayed 5/10 and P3 13/20. [ref: C054 10ep]
- C015 APG support-refresh prior was active at every post-task-0 boundary (support_installed=1, non-degenerate pold weights) yet did not prevent the 30ep P0 coverage collapse (5/10). [ref: C054 10ep]

## Cross-experiment lessons
- **R368 clean foundation:** QMC-GC + C003 class-centre discriminative LEBT basis + native H6 APG ON, registered as H6-AR. It is the clean source identity; do not silently substitute SGCP/ODGP/SBGCP/C019 trees or infer source identity from a PR title. Its 10ep signal was mixed: P0 A_last/A_inc/F_last deltas +1.330/+0.372/+1.290, coverage 8/10; P3 ... [ref: legacy baseline/R3xx synthesis]
- 候选专属诊断不能只写泛用 apg/pgq 行数。remote_runner 只汇总四种 JSONL 行数，因此 A/B 分别在 apg_s<seed>.jsonl 写 c041_xpas_summary 与 c042_pure_transport_adapter_fit，同时以单测验证真实激活字段。 [ref: C040 10ep]
- Readout-only covariance/precision edits (C046, C054) redistribute old-vs-new margins in a near zero-sum way instead of jointly lifting acquisition and retention; keep readout state and evaluator fixed when testing training-time mechanisms. [ref: C054 10ep]
- R93 identity F_last = P_w - A_last implies any candidate that raises peak accuracy more than final accuracy mechanically fails d_F_last > 0 (C047: d_Pw +5.72 vs d_A_last +1.89 -> d_F_last -3.83). [ref: C054 10ep]
- Verified activation and clean engineering do not imply gate success (C049-C054): every candidate must be judged on per-task terminal coverage and six signed deltas, not aggregate score alone. [ref: C054 10ep]
- Source-level audit across all 54 prior candidates exposed untouched structural channels: backbone loss_ac has never been changed, and L_cycle_new's inner detach leaves backbone features and inner D with exactly zero cycle gradient. [ref: C054 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Does the raw Cholesky variance hinge in backbone loss_ac actually shut off or distort the covariance spectrum in real H6-AR trajectories once feature second moment grows, and does a unit-sphere trace-normalized logdet(I+M) isotropy penalty reduce trace/norm inflation while improving LEBT-era diag? [ref: C054 10ep]
- Does closing the inner detach of L_cycle_new reduce the detached round-trip residual ||A_g(D_g(z_new))-z_new|| and align live features with A_g-transported prototypes without imposing L_new2old-style coordinate pull? [ref: C054 10ep]
- Why does C015 lose its early-task forgetting advantage at 30ep P0 (positive forg_d on t1, t3, t5, t6) while P3 F_last remains positive? [ref: C054 10ep]
- What are the relative contributions of APG projection P, L_new2old anchor, and LEBT transport to the negative LEBT-era diag deltas at 30ep P0? [ref: C054 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not rely on _evaluate_raw_gate-only state (class_ca_states, covs_inverted_readout) under the official runner. [ref: C049 10ep]
- Do not repeat readout covariance/precision shape, trace, tangent-projection or self-distance edits (C036 inert, C043, C046, C054) without a genuinely new readout-level mechanism. [ref: C054 10ep]
- Do not repeat CE-head radial equalization (C053) or cross-set angular repulsion (C041). [ref: C054 10ep]
- Do not repeat anchor dose/geometry/reweighting variants on L_new2old or spherical A-map regression targets (C029, C045, C047, C051). [ref: C054 10ep]
- Do not repeat QMC moment closures or post-pushforward covariance/prototype overrides (C011, C016, C019, C021, C026, C028, C032, C038, C039, C042, C043, C044, C048). [ref: C054 10ep]
- Do not repeat LEBT mask/profile or APG projector-basis edits without a genuinely new dominant-channel mechanism (C049, C050, C052, C024, C040). [ref: C054 10ep]
- Do not add task-index or protocol-literal branches, edit protected harness/evaluator/B0/pins files, run GPU experiments/extra seeds, or push Worker branches to GitHub. [ref: C054 10ep]

## Evidence index (knowledge_archive refs)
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
- C053 -> knowledge_archive/C053.md
- C054 -> knowledge_archive/C054.md