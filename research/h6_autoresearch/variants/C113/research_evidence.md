# C113 PVQ-FNIR — Research Evidence and Startup Read Manifest

## A. Startup Read Manifest (files actually read this session)

Task `evolve_C113_01_0077f7ca` (kind `evolve`, dual-variant bundle, algorithm_count=2,
variant_candidates `[C113, C114]`, generation 1, claimed 2026-12-29T08:21:38Z),
`worktree_base_sha = bcf041045a3cf692d1c5156a11b00e29fe0a0cf4`,
snapshot `ms_e9b80dd64f7900d3`, `memory_freshness.stale=false`,
`frontier_sha256=bbfb62e5cd1711aa03d1b16a0438620736a19a864105bd08e4cea5b91b973618`.
Variant A worktree: `autoresearch-lifecycle/worktrees/evolve_C113_01_0077f7ca_g1`.

| Item | Location / ref | Category | Read |
|---|---|---|---|
| Task record: gates (10ep/30ep/200ep v3_strict), postmortem C111, sibling summary C112, output_schema, variant_contract, manual_research, memory_freshness | `session_agent.py list` + `claim` JSON | constraint / raw evidence | full (JSON parsed) |
| `RESEARCH_CONSTITUTION.md` | snapshot `ms_e9b80dd64f7900d3` | constraint | full (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | same snapshot | source navigation | full (48 lines) |
| `RESEARCH_KNOWLEDGE.md` incl. `CURRENT_RESEARCH_FRONTIER` block | same snapshot | historical hypotheses (index) | full (119 lines) |
| `candidate_history.json` | same snapshot | historical index | full parsed (10 entries: C105–C114) |
| `mechanism_fingerprints.json` | same snapshot | mechanism dedup | queried C043/C044/C046/C050/C051/C052/C053/C055–C058/C060–C067/C071–C074/C076/C092–C114 + keyword scans (not full dump) |
| `knowledge_archive/` | same snapshot | historical postmortems | C111 full; C101/C073/C063/C067/C076/C092/C093/C094/C098/C103/C104/C109/C110/C112 targeted sections and grep hits; C089–C106 headers; not all C001–C088 |
| C111 10ep evidence: `result.json`, `report.md`, `mechanism_diagnostics/diag_counts.json` | `git show b9b55b3d974fc23f54612e38034d6b2c296bec16` (evidence branch) | raw Gate/metric evidence | full (result parsed per-task; diag all fnir fields) |
| C112 10ep evidence: `result.json`, `diag_counts.json` | `git show b6942fe7dd39e069b95c8245c8723562c8e8893e` | sibling failure evidence | targeted (result deltas/gate, c112 counters) |
| C101 PVQ evidence: `C101_PVQ_200EP_BRAIN_REPORT.md`, 10ep/30ep `result.json`, `200ep/mechanism_diagnostics/diag_counts.json`, `200ep_full/matrices/taskwise_report.md` | branch `evidence/C101-PVQ-200ep` | raw Gate/metric + taskwise evidence | report full; taskwise full; result/diag targeted |
| C074 TTFC 10ep/30ep `result.json` | `origin/autoresearch-evidence` | parent evidence | targeted (deltas, coverage, terminal deltas) |
| Brain manual target: `H6_PVQ_FNIR_EXECUTOR_TASKBOOK.md`, `src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py`, `src/approach/h6_c101_pvq.py` | `origin/brain/C111-PVQ-FNIR` @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b` | user requirement / source | full for listed files |
| C111 auto-port commit `bc059cbae313fd94e8d3050dcd8fec51fb8146e5` | local git `git show --stat`, diffs of `bicyc.py`, `bicyc_apg.py`, `bicyc_lebt_apg.py`, `glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py`, `run_h6_reset.py`, config diff; research files | historical implementation / evidence | full diffs; research files read |
| C101 commit `08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b` | local git `git show` (PVQ diffs, config, invariant_ops, tests) | historical source | full diff |
| Base tree identity | `git diff --stat 09f9b235 bcf04104` (empty => same tree), `git log bcf04104` | constraint | verified |
| H6 source in worktree A/B at base `bcf04104` | `bicyc.py`, `bicyc_apg.py` (train_backbone, `_route_features`, `_current_operator`, pre_train_process), `bicyc_lebt.py` (`distill_bidirectional`, `_distill_routed`, `create_distributions`, `_adapt_routed` header), `bicyc_lebt_apg.py` (`eval`, `post_train_process`, `_current_operator`, `_build_old_class_basis`), `apg_geometry.py` (APG class, refresh_operator, route_gradient), `glia61/config.py` (FROZEN_H6_EFF, config table), `ar_policy.py` + `ar_policy_overrides.json`, `h6_invariant_ops.py` (H6InvariantConfig), `pgq_state.py` (VARIANT_TO_MODE), `criterions/ce.py`, `fsccl74/run_h6_reset.py` (argv/env allowlists), `lebt_controller.py` (`LEBTSpectralTransport`, `wrap`) | source facts | targeted sections (all listed) |
| Manual research request `MR-20261229T064436Z-849563` | `task.manual_research` in claim JSON (binding=true, verification_anchors) | user requirement | full |
| Server manual `D:\Desktop\H6 generalization\服务器使用手册.txt` | local file | environment | full (27 lines) |
| `directions/*.md`, `CANDIDATE_HISTORY.md` full, raw B0 matrices, validation JSONs, most `knowledge_archive/C001–C088` | snapshot / lifecycle | historical | **not read** (outside dedup scope; direction F only, no fixed-direction mandate) |

Missing/stale notes: no listed snapshot file was missing; `memory_freshness.stale=false`
and `frontier_sha256` matched the live memory hash at claim (`checked_utc
2026-12-29T08:21:48Z`). `task.agent_feedback` was null.

Read-order note: the claim JSON (which carries the `CURRENT_RESEARCH_FRONTIER` block)
was visible before source reading; tentative hypotheses were nevertheless written from
the raw C111 10ep telemetry and source code before consulting
`candidate_history.json`/`mechanism_fingerprints.json`:

- *Tentative H1*: APG attenuation of the CE feature gradient is the acquisition loss
  channel (manual target FNIR). Source: `P_eff` in `bicyc_lebt_apg._current_operator`
  and `GradientPrecondition` backward `grad @ P.T`; C111 telemetry.
- *Tentative H2* (independent, became C114): the training side optimises single-view
  features while PVQ consumes the pooled two-view statistic; the pooled statistic is
  never optimised, so new-task information enters the representation with view-chord
  noise and an anchor target that does not match the stored pooled prototypes.
  Source: `create_distributions` concatenating both views, `bicyc.py` eval PVQ branch,
  `bicyc_apg.train_backbone` single-view `features` and `_distill_routed` `z_old =
  self.old_model(images)`.

## B. Source facts verified (base `bcf04104` = C074 `3e2b5361` + harness `320acf09`)

1. `bicyc_apg.Appr.train_backbone`: `features = self.model(images)`; early-epoch
   detach `if epoch < int(nepochs*0.01): features.detach()`; `_route_features(features,
   t, P_np)` gives `features_cls = route_gradient(features, P)` (identity forward,
   backward `grad @ P.T`) and `features_kd = features.view_as(features)`; CE on
   `features_cls`; `distill_bidirectional(t, cls_loss, features_kd, ...)`;
   `alpha * loss_ac(features_cls, beta)`; `total_loss.backward()`; handles removed in
   `finally`; `clip_grad_norm_(flat_params, 1.0)`.
2. `bicyc_lebt_apg.Appr._current_operator`: `P = (1-blend) I + blend P_APG`
   (`apg_blend=0.10` via `ar_policy_overrides.json`), then mixed `apg_old_mix=0.75`
   with `P_old = I - apg_old_proj_eff * Q_eff Q_eff^T` (`apg_old_proj=0.5`, `Q`
   top-16 old-class between-class directions, `Q_eff = Q sqrt(pold_weights)`),
   matching `P_eff = 0.25 P_APG + 0.75 P_old` with `0.475` if all weights 1.
3. Only `L_new2old = MSE(D_g(z_new), z_old)` carries KD gradient into the backbone;
   `L_old2new` has detached target `z_new`; cycle terms have detached targets; on
   `t >= 5` `_distill_routed` is used, on `1..4` `bicyc.Appr.distill_bidirectional`.
4. `bicyc.Appr.create_distributions` builds each new class mean/covariance from the
   concatenation of `f(x)` and `f(flip(x))` (2N rows); `run_h6_reset.py` passes
   `--normalize` (so `norm_cov` is applied) and `--lambda-bi 2.95`,
   `--lambda-cycle 2.0`, `--pair-preserve --lambda-pair 0.05`, `--alpha 1.0
   --beta 1.0`, `--lr 0.1`, `--lr-backbone 0.01`, `--lr-adapter 0.01`.
5. `bicyc.Appr.eval` bayes branch under C101 PVQ scores
   `q_c(normalize(0.5(z_+ + z_-)))` with `means`, `covs_inverted`,
   `is_normalization=True`; TTFC accumulators kept for telemetry.
6. `task.manual_research.verification_anchors` require `H6-AR-FNIR`, files
   `src/approach/h6_functional_innovation.py` and
   `tests/test_h6_functional_innovation.py`, telemetry `h6_functional_innovation`,
   source branch `brain/C111-PVQ-FNIR` @ `bf657daaf204bb31f33a1c47e21bcf22c3d9dc6b`.

## C. Evidence table (raw numbers used)

C111 FNIR 10ep seed0 (`b9b55b3d`, sha `bc059cba`), vs matched Official B0:

| Protocol | d_A_last | d_A_inc | d_F_last | coverage | gate |
|---|---:|---:|---:|---:|---|
| P0 | +2.050 | +0.811 | +1.640 | 8/10 | pass |
| P3 | +1.610 | +0.977 | +0.390 | 15/20 | fail (coverage) |

P3 terminal deltas (20): `+1.8,+1.4,+1.6,+1.6,+5.8,-0.2,+7.0,+2.0,-0.6,+4.0,0.0,+0.2,
+8.6,-3.4,-2.2,+0.4,+2.4,+0.6,+4.8,-3.6`; uncovered (D<0): t5, t8, t13, t14, t19.
P0 terminal deltas (10): `+4.0,+1.3,+3.2,+1.6,+3.9,-1.0,+6.0,+0.8,+1.7,-1.0`;
uncovered t5, t9.

C111 FNIR telemetry (`diag_counts.json`, P0 / P3): activation frac 1.0/1.0, fail_closed
0/0, negative_sample_frac 0/0, raw_norm_mean 0.0328/0.0390, lost_norm_mean
0.00249/0.00461, corr_norm_mean 7.94e-5/2.17e-4, mean_gate_mean 0.1167/0.0580,
max_gen_eig_mean 10.82/24.62, old_rank_mean 64/64, old_classes 90/95,
old_trace_mean 1.41e-3/1.17e-3, new_trace_mean 0.277/0.389, corr_raw_cos_mean
0.636/0.658, route_match_rel ~6.5e-8, apg_sym_err 0.

C101 PVQ parent: 10ep PASS (P0 +2.06/+0.828/+1.60 cov 8/10; P3 +1.77/+0.965/+0.59 cov
16/20); 30ep FAIL (P0 d_F_last −0.92 cov 6/10; P3 d_F_last −0.01 cov 16/20); 200ep vs
B0-H6WEIGHT six 2-seed means positive (P0 +1.054/+0.215/+0.970, P3
+0.342/+0.205/+4.765) but coverage P0 6/10, P3 9–10/20; task decomposition P0 I
−1.00/R +1.22pp, P3 I −7.34/R +7.55pp.

C074 TTFC parent: 10ep PASS (P0 +1.99/+0.767/+1.74 cov 8/10; P3 +1.78/+0.924/+0.68 cov
16/20); 30ep FAIL (P0 d_F_last −0.23 cov 7/10; P3 cov 14/20); 200ep FAIL (P0 cov 6/10
both seeds, P3 9–10/20).

C112 sibling TLGC 10ep (`b6942fe7`, sha `62694636`): P0 +1.33/+0.511/+0.05 cov 7/10;
P3 +0.53/−0.067/+1.13 cov 13/20; gate reasons coverage P0 7/10, P3 13/20, P3 d_A_inc
not > 0; telemetry c112_mu_innov_mean 0.280/0.427, c112_cov_rel_mean 0.208/0.226,
c112_trace_ratio_mean 0.933/0.950, classes 90/95.

## D. Mechanism-level deduplication (7-field fingerprint, C113)

1. failure_source: APG attenuates part of the current-task CE feature gradient along
   old-class-protected directions; the task-local linear-head CE cannot distinguish
   directions functionally invisible to old Mahalanobis margins from directions that
   move old decision boundaries.
2. core_hypothesis: bounded reinvestment of the APG-suppressed CE component filtered
   by the generalized spectrum of current-task empirical CE Fisher vs stored old-margin
   Jacobian Fisher recovers late-task acquisition without touching retention paths or
   the frozen PVQ readout.
3. intervened_mechanism: CE-only feature gradient at the shared 64-D tensor in
   `bicyc_apg.Appr.train_backbone` via a temporary backward hook; uses exact `P_np`
   and stored `means`/`covs_inverted`.
4. key_math_change: `g_corr = D_att R^{-1/2} Q diag(lambda_k/(1+lambda_k)) Q^T R^{1/2}
   g_lost` with `R = F_old/tr(F_old) + I/S`, `g_lost = D_att g_CE`, bounded by
   `||g_lost||` and row-masked by `<g_CE,i, g_corr,i> >= 0`; `g_CE,new = g_routed +
   g_corr`.
5. expected_path: recover suppressed CE energy only in directions with high current CE
   Fisher per unit old-margin sensitivity → lift late-task diagonal `I_t`, especially
   P3 t14/t19 and P0 t9, preserving KD/AC/readout.
6. falsifying_prediction: signatures (a)–(f) in `research_spec.md` §8.
7. verification_result: Worker Stage 0 CPU only; formal 10ep/30ep/200ep are
   Controller-owned. Prior C111 10ep: six positive deltas, P0 8/10, P3 15/20 (coverage
   fail), telemetry active but correction 0.24%/0.56% of raw CE norm, old rank 64.

Nearest historical mechanisms: C110 RGF additive angular loss (failed severely; not a
gradient reinvestment); C109/C099/C065/C034 CE/KD conflict surgery (do not touch KD
here); C087–C089 APG operator edits (operator untouched here); C100–C103/C094–C098
anchor/readout metric edits (anchor untouched); C105/C106/C112 transport/basis edits
(transport untouched). No previous candidate decomposes the attenuated CE gradient by
old-readout functional sensitivity × current-batch CE Fisher.

## E. Revision notes

- No core mathematics was changed relative to the Brain target `bf657daa`: the helper
  is byte-identical and the wiring is the verified C111 port.
- Base alignment: `bcf04104` has the same tree as C111's parent `09f9b235`
  (`git diff --stat` empty); C113's `src/approach`, `tests`, `fsccl74` diffs are
  identical to C111 `bc059cba`.
- Manual anchor deviation (same as C111): the Controller runs `--h6-variant H6-AR`, so
  the flag is enabled on the registered `H6-AR` entry and `H6-AR-FNIR` is an exact
  identical alias; a literal alias-only registration would leave FNIR off in formal
  runs.
