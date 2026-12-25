# H6 Research Knowledge (curated core — bounded summary)

<!-- CURRENT_RESEARCH_FRONTIER_BEGIN -->
## CURRENT_RESEARCH_FRONTIER (跨窗口科研前沿 — 每轮先读，反重复研究)
- 状态边界: candidates=46; latest=C046; 机制指纹全集见快照 `mechanism_fingerprints.json` (按需脚本检索，勿全量倒入上下文)。
- 当前核心科学问题: 用同一套 H6 内部机制与配置实现跨协议（P0/P3）与长程泛化；不是为 P0/P3 各调一套参数。

### 近期候选机制指纹与结果（按因果假设/干预机制比对，而非名称）
- C039 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=0d53e79455da | 因果: A trace-one full-support QMC pushforward of persistent LEB | 干预: After the parent's routed QMC-GC state write, evaluate the sam | 变化: For fixed QMC Z and each old Gaussian, X_c=mu_c+
- C040 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=aec7be4a4e4f | 因果: Transport decay based on effective discriminative rank of  | 干预: Compute effective rank from eigenvalues of between-class scatt | 变化: Let Sb = Mc^T @ Mc / (C-1) be between-class scat
- C041 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=505a1652de79 | 因果: Task-local CE 只对当前任务 local_C 类的随机线性头优化未归一化特征，不惩罚新类特征与旧类原型的 | 干预: 在 bicyc_lebt_apg.Appr 覆写 distill_bidirectional：先调用 super() 得到  | 变化: 令 u_i=z_i/||z_i||，m_c=normalize(A_g(mu_c))（detac
- C042 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=63e18f45e3e7 | 因果: 边界 transport-adapter 的目标把点态搬运回归 MSE(A_g(z_old),z_new) 与表示反 | 干预: 在 bicyc_lebt.Appr 增加 _pure_transport_adapter_fit_enabled（读 _h6 | 变化: 父适配损失为 L_parent(θ)=MSE(A_g(z^-),z^+)+αL_ac(A_g(Z
- C043 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=d79b64a78e74 | 因果: Pooling each transported old-class correlation halfway to  | 干预: Post-boundary rewrite of self.covs[:n_old] correlation shapes  | 变化: Sigma~_c=diag(s_c)[(1-rho)R_c+rho R_pool]diag(s_
- C044 [stage10_failed|10ep:ALGORITHM_GATE_FAILED] sha=a91dcbaba189 | 因果: Within-boundary Polyak-Ruppert tail EMA of adapter paramet | 干预: Snapshot/update/install EMA of boundary-local adapter inside b | 变化: theta_bar_k=beta*theta_bar_{k-1}+(1-beta)*theta_
- C045 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -
- C046 [agent_waiting|-] sha=- | 因果: [direction A] Boundary-local A-map dynamics / optimizer-st | 干预: -

### 近期已证伪 / 禁区边界（不满足新理论依据不得换名复活）
- [C042] C042 hypothesis that removing alpha*loss_ac only from both boundary transport-adapter loops yields a variance-unbiased map that im
- [C042] Implicit C042 assumption that a more variance-unbiased adapter objective preserves A_last while improving F_last: falsified on P0
- [C042] Do not repeat C042's deletion of loss_ac from adapter fitting as if it were a coverage fix; it improved P0 F_last but lost P0 A_la
- [C042] Do not repeat C041 XPAS cross-prototype angular repulsion or earlier APG scalar/rank/fraction decay, per-sample projection, moment

### 未解决问题与新假设线索（下一轮输入，非方向指令）
- [C042] Does C015's 30ep coverage collapse come mainly from old-class covariance-shape noise, class-mean transport drift, adapter-map esti
- [C042] How much of the 10ep weakest-task tail (P0 t5/t9, P3 t8/t13/t14/t19) is acquisition-limited peak deficit versus forgetting? C015 t
- [C042] Can the six positive deltas from C042 be retained while restoring P0 A_last and adding coverage margin, or are A_last/A_inc/F_last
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
- Latest Worker postmortem diagnosis (working hypothesis to test or challenge, NOT a Controller directive; ref: C043 10ep (ALGORITHM_GATE_FAILED)): "Evolve postmortem for failed C043 (parent C015, sha d79b64a78e74) with sibling C044 (sha a91dcbaba189) and the shared parent C015 (sha 7dfec3241f23). C043 tested cross-class pooled correlation-shape shrinkage of transported old-class covariances (Sigma~_c = diag(s_c)[(1-rho)R_c + rho R_pool]diag(s_c), rho=0.5, preserving diagonal/trace) and failed 10ep seed0"

## Verified findings (evidence-linked observations & attributed priors, see provenance above)
- C001-C004 (affine/support-anchor family, legacy strict gate): all failed 30ep confirmation; C004 30ep mean deltas P0 A_last -0.300, A_inc +0.003, F_last -0.640 (coverage 5/10) and P3 A_last +0.855, A_inc +0.372, F_last +0.095 (coverage 13/20). Affine anchor re-parameterization did not produce protocol-general long-horizon gains. [ref: legacy baseline/R3xx synthesis]
- C004 v2 counterfactual (diagnostic only, original record unchanged): 4/6 positive and no catastrophic metric threshold, but P0 coverage 50% exactly; demonstrates coverage/terminal stability is a recurring failure axis. [ref: legacy baseline/R3xx synthesis]
- 30ep P0 覆盖刚达下限并不能预测 200ep 的 A_last/A_inc 稳定性。 [ref: C008 200ep]
- C043 10ep seed0 result (gate ALGORITHM_GATE_FAILED): P0 d_A_inc=-0.2954, d_A_last=-0.1100, d_F_last=-0.0700, coverage 4/10; P3 d_A_inc=+0.2980, d_A_last=+0.6800, d_F_last=+0.3700, coverage 14/20. Evidence: research/h6_autoresearch/candidates/C043/10ep/result.json. [ref: C043 10ep]
- Sibling C044 10ep seed0 result (gate ALGORITHM_GATE_FAILED): P0 d_A_inc=+0.2977, d_A_last=+1.0700, d_F_last=+1.5900, coverage 7/10; P3 d_A_inc=-0.2732, d_A_last=+0.0400, d_F_last=-2.9200, coverage 12/20. Evidence: research/h6_autoresearch/candidates/C044/10ep/result.json. [ref: C043 10ep]
- Parent C015 10ep seed0 passed with coverage exactly 8/10 (P0 +1.440/+0.469/+1.730) and 16/20 (P3 +1.940/+0.909/+0.740); C015 30ep failed with P0 coverage 5/10, d_F_last=-0.430 and P3 coverage 13/20; 30ep old-class raw covariance trace grew P0 273.6->605.2 (2.2x) and P3 325.8->1984.6 (6.1x). Evidence: C015 result.json and knowledge_archive/C015.md. [ref: C043 10ep]
- Per-task terminal deltas vs B0: C015 P0 [3.4,0.0,3.2,1.0,2.7,-0.3,5.8,0.2,0.4,-2.0], P3 [2.6,2.4,1.4,2.0,5.2,0.2,6.6,1.6,-0.8,3.6,1.2,0.4,8.8,-2.0,-2.4,1.4,3.0,1.2,5.0,-2.6]; C042 P0 [3.8,0.2,3.2,1.0,2.0,-0.9,4.1,-0.2,0.0,-2.5], P3 [3.8,1.8,2.0,2.0,4.0,0.2,6.6,1.6,-0.8,4.0,-0.8,0.8,9.0,-2.0,-3.4,3.0,2.6,1.4,3.2,-3.2]; C043 P0 ... [ref: C043 10ep]
- Newest-task terminal tasks carry zero forgetting (per_task_forgetting=0 at t9 P0 / t19 P3 in C015 and C043) yet negative terminal deltas (-2.0/-2.6 C015; -1.7/-5.0 C043), so they are acquisition/peak deficits; P3 t8 in C015 has peak +3.2 but excess forgetting +4.0; P3 t14 has introduction deficit diag -4.2 (C015). [ref: C043 10ep]
- Source audit: patch_eval_official's official_eval calls super(bicyc_lebt.Appr, self).eval which resolves to bicyc.Appr.eval consuming self.means and self.covs_inverted; in _distill_routed every KD term except L_new2old detaches z_new, and D_g(x)=x+(D(x)-x)@P_D has Jacobian (I-P_D)+J_D P_D with P_D eigenvalue floor 0.15. Evidence: ... [ref: C043 10ep]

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
- C043 implicit assumption that rewriting self.covs[:n_old] after transport affects only readout estimation noise: falsified behaviorally because self.covs also feeds the next boundary's QMC sampling clouds and LEBT/APG geometry, and the rewrite degraded early and mid tasks broadly (P0 t1 -2.1, t5 -1.4, t7 -0.6). [ref: C043 10ep]
- C044 hypothesis that within-boundary Polyak-Ruppert tail EMA (beta=0.95) of adapter parameters yields lower-variance transport maps that improve retention: falsified at 10ep seed0 on P3 (d_A_inc=-0.273, d_F_last=-2.920, coverage 12/20) and on P0 coverage (7/10), with P3 t0 -10.2, t10 -4.0, t13 -3.4, t14 -4.0. [ref: C043 10ep]
- The recurring assumption that positive aggregate signed deltas (C041, C042) imply terminal task coverage is again refuted by C043/C044's per-task vectors; coverage remains an independent binding gate. [ref: C043 10ep]
- C043's covariance-shape pooling executed after transport in both adaptation routes and moved readout correlation shapes, yet produced broad terminal degradation rather than thin-tail improvement; because the immutable evidence keeps only generic diag_counts, the exact per-boundary magnitude of shape changes is not reconstructable from the bundle. [ref: C043 10ep]
- C044's adapter EMA executed within both boundary adaptation loops (the mechanism replaces last iterate by a weighted average), yet on P3 it destabilized retention severely (d_F_last=-2.92) and dropped coverage to 12/20 while P0 aggregate metrics stayed positive; the failure is protocol-asymmetric and points to transport-estimator bias amplification over 19 ... [ref: C043 10ep]
- C043 and C044 confirm that state-side covariance edits and optimizer-trajectory edits are active but do not lift the thin coverage tail; the C015 parent remains at the threshold boundary (8/10, 16/20) and collapses at 30ep. [ref: C043 10ep]

## Cross-experiment lessons
- **R344 QMC-GC is a useful numerical foundation, not a complete solution.** R343 rejected persistent PGQ particle-cloud retention: it changed intermediate state geometry but produced essentially zero old-query decision/terminal-accuracy benefit over QMC-GC. The common deterministic, moment-whitened Gaussian cubature estimator had a separate positive ... [ref: legacy baseline/R3xx synthesis]
- A 10ep seed0 pass is fragile and single-seed screening cannot establish robustness; coverage must be protected on both protocols simultaneously, and 30ep/200ep outcomes remain open. [ref: C042 10ep]
- The newest task on each protocol (P0 t9, P3 t19) has zero forgetting yet negative terminal delta in C015 and C043 — a pure acquisition/peak deficit; distinguishing peak/introduction (diag) deltas from forgetting deltas is essential for attributing failures to acquisition versus retention. [ref: C043 10ep]
- Only buffers actually read by the canonical official_eval path (self.means, self.covs_inverted) change acc_tag; earlier candidates writing to unused buffers were inert (C035/C036). Verification must include a canonical-path check, not only unit-level state mutations. [ref: C043 10ep]
- Evidence auditability remains limited when bundles expose only generic diag_counts; new candidates must emit candidate-specific JSONL records (C045: c045_bds_new2old_bypass_detach; C046: c046_readout_precision_trace_equalization) into the official apg/lebt channels. [ref: C043 10ep]

## Open questions
- Which mechanism yields simultaneous P0/P3 200ep gains on A_last, A_inc and F_last without terminal coverage collapse? [ref: legacy baseline/R3xx synthesis]
- A: boundary-local A-map optimizer continuity (beyond C005 carry). [ref: legacy baseline/R3xx synthesis]
- Will transport decay reduce covariance accumulation at 30ep and 200ep? [ref: C039 10ep]
- Will 10ep coverage improvements from a state-side mechanism survive 30ep P0 d_F_last and 200ep two-seed per-seed coverage gates? [ref: C042 10ep]
- Does C015's 30ep collapse come mainly from transported covariance drift (trace 2.2x/6.1x), class-mean transport drift, adapter map error, backbone feature plasticity, or unit-sphere readout scale bias? C043/C044 falsified two specific implementations but did not settle the category. [ref: C043 10ep]
- Can the thin coverage tail be lifted while keeping all six signed deltas positive on both protocols simultaneously, or are A_last/A_inc/F_last and terminal coverage coupled under the current H6 objective? [ref: C043 10ep]
- Will 10ep coverage gains, if any, persist through 30ep seed0 and 200ep two-seed per-seed coverage gates? [ref: C043 10ep]

## Do-not-repeat (and conditions to revisit)
- Do not repeat plain affine anchor re-parameterization without new mechanism. [ref: legacy baseline/R3xx synthesis]
- Do not run seed1 at 10ep/30ep or seeds 2/3 anywhere. [ref: legacy baseline/R3xx synthesis]
- Do not describe single-seed screening as cross-seed robustness. [ref: legacy baseline/R3xx synthesis]
- Plain affine anchor reparameterization [ref: C007 design]
- 不要只以 30ep 覆盖达标推断 200ep 终验。 [ref: C008 200ep]
- Do not repeat C043's cross-class pooled correlation-shape rewrite of self.covs as if it were a covariance-noise fix: it lost P0 coverage to 4/10 and flipped P0 deltas negative. [ref: C043 10ep]
- Do not repeat C044's within-boundary adapter-parameter EMA (beta=0.95) as a transport-map variance fix: it collapsed P3 d_F_last to -2.92 with coverage 12/20. [ref: C043 10ep]
- Do not repeat C042's loss_ac deletion, C041's XPAS angular repulsion, or earlier momentum/curvature/covariance-closure/APG-state families without a genuinely new mathematical object and distinguishing verification. [ref: C043 10ep]
- Do not modify means, covariance state, adapter fitting, losses, evaluator, B0, gates or identity pins in the same candidate as a readout-only or Jacobian-only mechanism; do not add protocol/task-index/seed/budget-specific branches. [ref: C043 10ep]
- Do not claim Gate success from unit tests, server CPU tests, preflight or submit; formal 10ep/30ep/200ep adjudication remains Controller-owned, and single-seed screening is not robustness evidence. [ref: C043 10ep]

## Evidence index (knowledge_archive refs)
- C033 -> knowledge_archive/C033.md
- C034 -> knowledge_archive/C034.md
- C035 -> knowledge_archive/C035.md
- C036 -> knowledge_archive/C036.md
- C037 -> knowledge_archive/C037.md
- C038 -> knowledge_archive/C038.md
- C039 -> knowledge_archive/C039.md
- C040 -> knowledge_archive/C040.md
- C041 -> knowledge_archive/C041.md
- C042 -> knowledge_archive/C042.md
- C043 -> knowledge_archive/C043.md
- C044 -> knowledge_archive/C044.md