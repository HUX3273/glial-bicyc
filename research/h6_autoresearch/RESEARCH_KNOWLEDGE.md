# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=52; latest=C052; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C045 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=c5e63369d135 | 因果: The non-parametric identity-bypass Jacobian term (I - P_D) | 干预: Autograd Jacobian of the new-to-old distillation transport map | 变化: D_g^bd(x)=sg(x)+(D(x)-sg(x))P_D: forward identic
- C046 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=52d1328fc20b | 因果: In dist_c = (u-m_c)^T P_c (u-m_c) on unit vectors, the ori | 干预: Eval-only rescaled precision matrices: at the end of post_trai | 变化: P'_c = (tau*/tau_c) P_c with tau_c = tr(P_c), ta
- C047 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=6363456743f9 | 因果: Decompose the boundary feature change into a closed-form r | 干预: _distill_routed feature-facing L_new2old (the only LEBT term t | 变化: L_new2old_eff = MSE(D_g(z_new.detach()), z_old) 
- C048 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=8e809b25315a | 因果: The exact optimum of the mean squared chordal distance on  | 干预: QMC prototype write in _adapt_unrouted_quadrature and _adapt_r | 变化: mu_new = (s/||s||) * ||mean_i Y_i|| with s = mea
- C049 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=011f30d245cc | 因果: Scoring actual returned U_old columns by Fisher Rayleigh q | 干预: LEBTController.build ca_old/ov_old routing energy profiles (an | 变化: v_old = diag(U_old^T C_slow U_old) for ca_old re
- C050 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0a743e5134d4 | 因果: Swapping branch weights to x P_D + D(x)(I-P_D) anchors con | 干预: LEBTSpectralTransport.forward branch weights on D only (via LE | 变化: D_g(x)=(1-m)x+m D(x) replaced by D_g^swap(x)=m x
- C051 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -
- C052 [agent_waiting|-] sha=- | 因果: [direction E] APG long-horizon readout exposure and intera | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C047] C047's hypothesis that anchoring features to a closed-form affine frame map R(z_old) while D trains on detached features would pre
- [C047] C048's hypothesis that replacing QMC prototype means by spherical Frechet directions (preserving norms/clouds/covariances) would i
- [C047] Do not repeat C045's blanket removal of the identity bypass or C047's affine-target relaxation without a mechanism that explicitly
- [C047] Do not repeat C048's spherical Frechet prototype rewrite, C046's readout precision trace equalization, C043's correlation pooling

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C047] Can routing-energy alignment (C049) or branch-polarity allocation (C050) lift thin terminal coverage without the P3 forgetting pen
- [C047] At 30ep, does the C015 P0 collapse persist even when D protection follows Fisher Rayleigh quotients (C049) or core identity anchor
- [C047] How do fmrp_md_l1 / FMRP route protected mass (C049) and PSST identity-gate trace fraction / feature-gradient norms (C050) relate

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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C049 10ep (ALGORITHM_GATE_FAILED)): "C049 (FMRP, sha 011f30d2) and sibling C050 (PSST, sha 0a743e51) both failed the 10ep seed0 v3_strict gate for the same structural reason: the C015 lineage's thin terminal coverage sits on LEBT-era tasks and mask-side perturbations of the LEBT routing / D_g branches do not lift it. C049 re-scored the LEBT routing energy profile from raw C_slow profiles to act"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C008 raw-displacement APG gate passed 10ep/30ep but failed 200ep with A_last=-1.475/-0.720 on P0/P3 [ref: C039 10ep]
- C049 (FMRP) and C050 (PSST) are implemented independently in separate worktrees from the same base, each with real src/approach changes, and each passed server CPU tests with SHA256-verified snapshots (C049 new 6/6 + regression 81/81; C050 new 8/8 + regression 81/81). [ref: C047 10ep]
- C049 10ep seed0 vector: P0 d_A_last +1.520, d_A_inc +0.540, d_F_last +1.680, coverage 7/10; P3 d_A_last +1.820, d_A_inc +1.008, d_F_last -0.060, coverage 13/20; gate ALGORITHM_GATE_FAILED on P3 d_F_last and both coverages. [ref: C049 10ep]
- C050 10ep seed0 vector: P0 +0.310/+0.177/+0.420, coverage 5/10; P3 +0.820/+0.778/-0.490, coverage 10/20; all six signed deltas positive but coverage far below threshold. [ref: C049 10ep]
- C049 terminal per-task deltas: P0 [3.5, 1.1, 3.6, 2.1, 2.4, -1.7, 5.4, -0.8, 0.8, -1.2]; P3 [1.8, 2.8, 0.6, 2.2, 4.2, 0.6, 5.6, 1.8, -0.6, 6.0, -1.8, -0.4, 6.4, -3.8, -4.0, 3.4, 7.0, -1.2, 8.0, -2.2]: all failures (except P0 t1 tie-is-covered) are on LEBT-era tasks t>=5 while every t0-t4 task is covered on both protocols. [ref: C049 10ep]
- C015 parent 10ep: P0 8/10, P3 16/20 (vector +1.44/+0.469/+1.73 and +1.94/+0.909/+0.74); 30ep: P0 5/10, P3 13/20 (d_F_last P0 -0.43). [ref: C049 10ep]
- H6-AR composite operator arithmetic from source and C040 archive: P = 0.25*((1-0.10) I + 0.10 P_APG) + 0.75*(I - 0.5*gain Q w Q^T) = 0.975 I + 0.025 P_APG - 0.375 gain Q w Q^T. [ref: C049 10ep]
- During a routed task the stored old-class prototypes means[:n_old] and old_model(x) share the previous feature frame; the boundary adapter A_g transports them at the next boundary. [ref: C049 10ep]
- C035 and C036 10ep vectors are bit-identical to C015 (e.g. P0.d_A_inc 0.46909523809523535) because official runs patch eval to the official normalized readout and never execute _evaluate_raw_gate, leaving their readout-state changes inert. [ref: C049 10ep]

## Falsified mechanisms and failure boundaries
- "Re-parameterizing affine support anchors repeatedly" is not a path to protocol-general improvement (C001-C004). [ref: legacy baseline/R3xx synthesis]
- "Momentum carry that improves 10ep" is not sufficient for 30ep (C005). [ref: legacy baseline/R3xx synthesis]
- “within-class-whitened Fisher 基加 cumulative Fisher-energy rank 选择可减少 P0 长程基旋转和终端覆盖损失”在所测试实现中未获支持：P0 30ep 覆盖仅 4/10，且较 10ep 的 7/10 下降。 [ref: C007 30ep]
- “10ep 六项全正可预示 30ep 的跨协议收益”对 C007 不成立：P0 的 A_last 与 F_last 在 30ep 反号。 [ref: C007 30ep]
- “只改旧空间判别基几何就足以消除反复出现的 P0 终端覆盖瓶颈”作为充分性主张被本次结果 falsify；这不等于证明基几何不是影响因素。 [ref: C007 30ep]
- “LEBT 计数非零即说明新机制有效”这一推断不成立；C007 提供了激活但确认阶段失败的明确反例。 [ref: C007 30ep]
- : [ref: C037 10ep]
- 9 [ref: C039 10ep]
- C046's eval-only precision trace equalization was active (applied events on both protocols) but ineffective on P0 coverage. [ref: C045 10ep]
- C048's SFPC prototype write modification was active and bit-tested, yet distorted the Mahalanobis readout landscape enough to collapse coverage on both protocols. [ref: C047 10ep]
- C015's inherited whitened-Fisher label and C_slow-derived mask do not guarantee discriminative routing: on the active base path U_old is an S_b eigenbasis while ca_old follows raw C_slow. [ref: C047 10ep]
- FMRP (C049): reallocating LEBT D-mask protection from raw C_slow variance to actual-column Fisher Rayleigh quotients fails to improve 10ep coverage or P3 F_last (P0 7/10, P3 13/20, P3 d_F_last -0.06). [ref: C049 10ep]
- PSST (C050): inverting the branch weights of D_g so consolidated modes take the identity anchor and plastic modes delegate to D weakens every aggregate delta and coverage (5/10, 10/20, P3 d_F_last -0.49). [ref: C049 10ep]
- The recurring claim that a mask/profile re-parameterization of the LEBT routing or D_g branch geometry is sufficient to lift the C015 lineage above the 10ep coverage threshold is falsified again. [ref: C049 10ep]
- C049 FMRP routing profile: active on CPU fixtures and changed the routing basis profiles/P_D, yet on the official 10ep run it only nudged aggregate deltas (P0 d_A_last +1.52 vs parent +1.44) and flipped P3 d_F_last from +0.74 to -0.06 without lifting coverage. [ref: C049 10ep]
- C050 PSST branch-polarity swap: active on D_g with verified weights, all six deltas still positive but uniformly weaker than the parent, coverage dropped to 5/10 and 10/20. [ref: C049 10ep]
- Historical inertness note: C035/C036's readout-state mechanisms are empty ops under the official runner (identical vectors to C015), because the patched eval never reads class_ca_states / covs_inverted_readout. [ref: C049 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- On the C015 lineage, mask/profile perturbations of the LEBT routing or D_g branches (C049, C050, C016-C024, C040) repeatedly keep six aggregate deltas near-positive while failing terminal coverage; the binding quantity is per-task terminal coverage on LEBT-era tasks (t>=5), not the six aggregate deltas. [ref: C049 10ep]
- The composite APG operator is dominated by the static old-class projector (0.375 of the CE feature gradient) while the dynamic APG-state channel carries 2.5%; mechanistic edits must target the dominant channel or the training objective, not the APG activity state. [ref: C049 10ep]
- Only state consumed by the patched official eval (means, covs, covs_inverted) or by the training losses can change canonical metrics; state read only by _evaluate_raw_gate (class_ca_states, covs_inverted_readout) is inert in official runs. [ref: C049 10ep]
- Verified engineering execution (SHA-verified server CPU tests, 81/81 regression) is orthogonal to gate outcome; both C049 and C050 were clean implementations that still failed screening by coverage. [ref: C049 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- Which diagnostics predict 10ep->30ep drop (terminal coverage, P0 vs P3 gap, long-horizon update-direction drift)? [ref: legacy baseline/R3xx synthesis]
- Can routing-energy alignment (C049) or branch-polarity allocation (C050) lift thin terminal coverage without the P3 forgetting penalty of C045/C047? [ref: C047 10ep]
- Is the LEBT-era acquisition deficit (P0 t9 -2.0, P3 t19 -2.6 at 10ep; P3 30ep birth deltas t4 -3.4, t10 -6.4) set by the new->old anchor's total dose or by its uniform per-sample allocation? [ref: C049 10ep]
- Does the old-class protection basis Q stay aligned with the live backbone frame within a routed task? [ref: C049 10ep]
- Can any non-inert mechanism on the C015 lineage keep the exact 10ep margin (8/10, 16/20) and also survive 30ep, where the parent P0 collapses to 5/10? [ref: C049 10ep]
- If both C051 and C052 fail with verified activation, should the next round isolate transport-map error on stored old support rather than training-loss allocation or projector-frame geometry? [ref: C049 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- Do not repeat C038's residual mean/covariance augmentation [ref: C039 10ep]
- Do not add task-index/protocol-specific rules, modify protected evaluator/B0/gates/identity_pins/stage_config, run extra seeds or budgets in Worker, or push branches to GitHub. [ref: C047 10ep]
- Do not repeat Fisher-Rayleigh routing-profile reallocation (C049) or D_g branch-polarity swap (C050), or any further mask/profile re-parameterization of the LEBT routing/D_g geometry without a genuinely new dominant-channel mechanism. [ref: C049 10ep]
- Do not use the dynamic APG activity state channel (K, P_APG) as the carrier of an expected effect: its composite weight is 0.025. [ref: C049 10ep]
- Do not rely on _evaluate_raw_gate-only state (class_ca_states, covs_inverted_readout) under the official runner. [ref: C049 10ep]
- Do not interpret six positive aggregate deltas as terminal coverage; inspect per-task terminal deltas on LEBT-era tasks. [ref: C049 10ep]
- Do not add task-index or protocol-literal branches, modify protected harness/evaluator/B0 files, run extra seeds/budgets, or push Worker branches to GitHub. [ref: C049 10ep]

## Evidence index (knowledge_archive refs)
- C039 -> knowledge_archive/C039.md
- C040 -> knowledge_archive/C040.md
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