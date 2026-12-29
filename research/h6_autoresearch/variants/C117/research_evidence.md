# C117 — AMOC research evidence

## Startup Read Manifest (actual reads this round)

| item | location / ref | version / blob | category | complete? |
|---|---|---|---|---|
| task + claim JSON | `session_agent.py list` / `claim --task-id evolve_C117_01_d74004b2` | task created 2026-12-29T12:52:35Z; claimed generation 1; `variant_candidates=[C117,C118]`; base `9d4ac14ece884f642771785a7a7ad73f0dbcfb71` | constraint | yes |
| live gate policy | claim JSON `task.gates` (10ep/30ep seed0 v4_dual_channel, 200ep seeds [0,1], coverage P0>=8/10 P3>=16/20) + `task.output_schema` | 2026-12-29T12:52:35Z | constraint | yes |
| postmortem / failure context | claim JSON `task.postmortem` (C115 sha 96a8e502f3e1, sibling C116 sha a2bf6297db95, both recorded `stage10_failed: 10ep verification retries exhausted (12 attempts): INFRA_RETRYING`) | `failure_observation_source=controller_gate_metrics_only` | raw evidence (pointer) | yes |
| RESEARCH_CONSTITUTION.md | snapshot `ms_3ac4df9b38f42a64` | sha256 715c7a9b… | constraint | yes |
| H6_CURRENT_ARCHITECTURE.md | snapshot | sha256 297c93af… | source nav | yes |
| RESEARCH_KNOWLEDGE.md (+ CURRENT_RESEARCH_FRONTIER block) | snapshot | sha256 4aa86fb9…; `memory_freshness.stale=false`, frontier sha 2526df6b… | history hypotheses | yes |
| CANDIDATE_HISTORY.md | snapshot | sha256 64d67861… | history index | yes |
| candidate_history.json | snapshot | 10 recent entries (C109–C116 incl. C115/C116 status/fields) | history | partial (recent entries) |
| mechanism_fingerprints.json | snapshot | 118 entries; keyword queries for adapter/a-map/optimizer/momentum/boundary/continuity/refit/scheduler + backbone + parameter-anchor + readout-metric + transport families; entries C005/C015/C020/C025/C037/C042/C044/C057/C058/C069/C070/C084/C090/C105/C106/C112/C115/C116 inspected | history hypotheses | selective (script queries, not full dump) |
| directions/A_A_MAP.md, directions/LONG_HORIZON_BRIEF.md | snapshot | 1892 B / 1282 B | historical hints (binding:false) | yes |
| knowledge_archive C015/C020/C025/C037/C057/C105/C106/C115/C116 (head/summary), C074 (design + increments) | snapshot | various | history/raw evidence | partial (targeted sections) |
| knowledge_archive C005.md | snapshot | absent from snapshot (`ls` no C005.md) | history | **missing**; used git show b5fbe4b52064 diff instead |
| C115/C116 raw canonical artifacts | main repo `autoresearch-lifecycle/verify/96a8e502f3e1/result.json`, `autoresearch-lifecycle/verify/a2bf6297db95/result.json`; logs `reports/verify_10ep_C115.log`, `verify_10ep_C116.log`, `reports/C115.md`, `C116.md` | measured 2026-12-29; ok=true, head matches | raw evidence | yes |
| controller log around C115/C116 | `autoresearch-lifecycle/logs/controller.log` lines ~68169–68236 | 2026-12-29 | raw evidence | targeted lines yes |
| C115/C116 task output JSON | `autoresearch-lifecycle/agents/tasks/evolve_C115_01_8c3da053.output.json` | submitted bundles (C115/C116 design/hypotheses/lessons) | raw evidence | partial (C115 output fields) |
| C074 10ep canonical result | `autoresearch-lifecycle/verify/3e2b536147e6/result.json` + per_seed matrix/terminal deltas | 10ep seed0 | raw evidence | yes |
| other verify artifacts (vectors/terminal deltas) | `verify/*/result.json` for C074,C076,C082,C085,C101,C104,C111,C113,C115,C116,C057,C042,C069,C070,C084,C090,C105,C106 | 10ep | raw evidence | summary fields/vectors read |
| base source `bicyc_lebt.py` | worktree 0 @ `9d4ac14e` | lines 369–788, 890–1023, 1024–1756 (both refit loops, transport write, readout) | source | targeted full coverage |
| base source `bicyc_apg.py` | worktree 0 | lines 60–359, 815–1102 (train_backbone optimizer/param groups/checkpoint) | source | targeted |
| base source `bicyc_lebt_apg.py` | worktree 0 | full (703 lines: pre/post hooks, operator, adapt) | source | yes |
| base source `bicyc.py` | worktree 0 | lines 120–230, 286–372, 372–505, 540–820 (init, distill_bidirectional, train_backbone, optimizers, eval) | source | targeted |
| base source `h6_invariant_ops.py` | worktree 0 | lines 28–192 + tail config hook methods | source | targeted |
| base source `glia61/config.py` | worktree 0 | full (FROZEN_H6_EFF, candidate configs incl. H6-AR) | source | yes |
| base source `h6_affine_support.py`, `h6_c074_ttfc.py`, `pgq_state.py` (lines 1–420), `lebt_controller.py` (433–478, 779–1065, 2436–2530) | worktree 0 | `9d4ac14e` | source | targeted |
| `fsccl74/run_h6_reset.py` | worktree 0 | lines 1–520 (protocols, argv hyperparameters, env, identity) | source | targeted |
| `research/r358_forensics/R358_OFFLINE_REPORT.md` | worktree 0 | lines 1–131+ keyword lines (A-optimizer steps 255/120 @30ep, 85/40 @10ep, 17/8 batches/epoch, boundaries 9/19) | raw evidence | targeted |
| `tools/autoresearch/remote_runner.py` (`diag_counts`), `h6_rules.py` (`evaluate_mechanism_evidence`), `lifecycle.py` (`stage10_gate_artifact`, `_finish_stage10_experiment`) | main repo `tools/autoresearch` | live harness | constraint/source | targeted |
| `tests/test_h6_c074_ttfc.py` | worktree 0 | test style reference | test style | partial |

Missing/stale/unaligned:
- Memory snapshot predates the raw C115/C116 verify artifacts in the sense that
  `RESEARCH_KNOWLEDGE.md` lists both as `stage10_failed|-` with no verdict; the
  actual canonical artifacts exist and were read directly (see §2).  Snapshot
  `memory_freshness.stale=false` refers to frontier/hash freshness, not to the
  controller's misclassification.
- `knowledge_archive/C005.md` is absent from the snapshot; C005 design/code
  reconstructed from `git show b5fbe4b52064`.
- `autoresearch-lifecycle/evidence/C115` and `C116` directories do not exist
  (Controller never archived them because it classified both as INFRA_RETRYING);
  `task.postmortem.evidence` fields are null.  This is recorded, not claimed.
- No manual research requirements (`task.manual_research = null`,
  `task.user_requirements = null`).
- GitHub PRs not fetched; read-only local artifacts sufficient.

## Tentative hypotheses formed before reading frontier/direction/history

Written from `task` raw observations + current source before opening
`RESEARCH_KNOWLEDGE.md` / direction briefs:

- **T1 (optimizer-state continuity, phase split).**  The task-phase adapter
  optimizer and the boundary-refit optimizer are the same SGD law on the same
  parameter vector, but the refit starts from an empty momentum state.  On P3
  the refit has 40 steps (10ep) / 120 steps (30ep) vs 85 / 255 on P0 at 19 vs
  9 boundaries: the cold-start transient is a larger fraction of each P3
  boundary map.  → became **C117**.
- **T2 (covariate-shift weighting).**  The refit minimizes risk on current-task
  pairs while the map is applied to stored old-class Gaussians (different
  distribution); bounded density-ratio weights `p_old/(p_old+q)` could align
  the regression with the old-support overlap distribution.  → became **C118**
  (sibling candidate, independent worktree).
- **T3 (cross-boundary momentum carry).**  Rejected after source check and
  history: each boundary re-creates the adapter from a newly task-trained
  `adapter_module`, so previous-boundary buffers are in mismatched tangent
  coordinates; C005/C020/C025/C037 already implemented variants of that and
  failed 10ep/30ep.
- **T4 (state-count activation gating).**  Already C115; its raw canonical
  artifact shows P3 coverage 11/20 and negative P3 d_A_inc/d_F_last → do not
  revive.

## Source facts used (base `9d4ac14e`)

- `bicyc_apg.Appr.train_backbone` creates `optimizer, lr_scheduler =
  self.get_optimizer(flat_params, t, self.wd)` (`bicyc.py:665–672`:
  `SGD(lr=lr, weight_decay=wd, momentum=0.9)`; `lr=0.1`, `if t>0 and not
  pretrained: lr *= 0.1` → **0.01** for t>0; runner args `--weight-decay 5e-4`,
  `--momentum 0.9`, `--lr 0.1`, `--lr-adapter 0.01`).  The adapter is part of
  `flat_params`; at end `self.adapter_module = copy.deepcopy(adapter).eval()`.
- `bicyc_lebt.Appr._adapt_unrouted_quadrature` (`bicyc_lebt.py:712–856`) and
  `_adapt_routed` (`1226–1629`): `adapter = self._build_mlp()`;
  `adapter.load_state_dict(self.adapter_module.state_dict(), strict=True)`;
  `optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())`
  (`bicyc.py:674–677`: `SGD(lr=self.lr_adapter=0.01, weight_decay=5e-4,
  momentum=0.9)`, MultiStepLR milestones `(30,60,90)`); refit loop
  `for epoch in range(self.nepochs // 2)`; per step
  `loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()`;
  `lr_scheduler.step()` per epoch.  New optimizer has empty state → cold start.
- Parameter order/architecture identical across capture and restore:
  `_build_mlp` = `Sequential(Linear(S,32S), GELU(), Linear(32S,S))` (4 tensors),
  strict state_dict warm start guarantees exact `θ_0 = θ_T`.
- `R358_OFFLINE_REPORT.md` lines 129–131: "one optimizer step per `trn_loader`
  batch (17 P0 / 8 P3 per epoch) … A steps/boundary: 85/40 (10ep), 255/120
  (30ep)"; boundaries 9 vs 19; total ~2295 vs ~2280 at 30ep.

## Historical evidence and novelty check

- **C005** (`b5fbe4b52064`, direction A "carry only SGD momentum buffers across
  H6-AR boundaries"): `restore_momentum_state` into every boundary refit
  optimizer from `self._h6_a_optimizer_state` captured at the previous boundary;
  passed 10ep, failed 30ep P0 coverage 4/10 (knowledge archive / fingerprints).
  Carried state is from a different parameter point (previous boundary vs
  freshly task-trained `adapter_module`), so not an exact continuation.
- **C020** (`1ab247e5d006`, aligned momentum transport with cosine sign gate) and
  **C025** (`b9678c46573e`, support-complement projected carry) failed 10ep
  (C025 P0 cov 6/10, P3 14/20); **C037** (`d7aef4ab181d`, diagonal second-moment
  curvature continuity + fresh momentum) failed 10ep.  All are cross-boundary
  parameter-coordinate transfers; AMOC is within-task phase continuity on the
  identical parameter vector and identical optimizer hyperparameters.
- **C116** (`a2bf6297db95`, HIBR): fixed 6-epoch refit cap + plateau stop.  Raw
  verify artifact: `ok=true`, `gate_verdict=STAGE_PASSED`, `gate_pass_10ep=true`,
  vector P0 +0.9995/+2.0400/+1.8600 cov 8/10; P3 +1.0157/+1.8700/+0.7700 cov
  16/20; telemetry `c116_refit_epochs_run=6`, `c116_refit_stopped_early=0` on
  both protocols → at 10ep the realized change was 5→6 refit epochs (+1 epoch),
  not plateau stopping.  Controller classified both C115 and C116 12× as
  `INFRA_RETRYING` (`gate=None`) because `stage10_gate_artifact(sha)` rejected
  the artifact identity (`experiment_identity_hash` cff9c56f…/d80a6a28… in
  result.json vs controller-expected e9c87616…/091cdf13… in experiment handle);
  no `CANDIDATE_RUNTIME_ERROR` traceback exists.  C116 is NOT falsified; per
  §5B infra fault should be repaired and the same code identity recovered.
- **C074** (`3e2b536147e6`) parent 10ep: P0 +0.7666/+1.9900/+1.7400 cov 8/10;
  P3 +0.9240/+1.7800/+0.6800 cov 16/20; 30ep P0 +1.198/+1.360/-0.230 cov 7/10,
  P3 +1.192/+2.410/+0.520 cov 14/20; 200ep P0 cov 6/10, P3 cov 9–10/20.
- **C057/C044** boundary-refit schedule/averaging edits failed 10ep (see spec
  §2); none transferred the task-phase momentum into the same-parameter refit.

## Raw C115/C116 evidence details (correcting the controller label)

| candidate | controller record | raw canonical artifact | implication |
|---|---|---|---|
| C115 `96a8e502f3e1` | stage10_failed, 12 attempts INFRA_RETRYING, gate=None | `verify/96a8e502f3e1/result.json`: `ok=true`, head=96a8e502…, `gate_verdict=ALGORITHM_GATE_FAILED`, reasons P3.d_A_inc -0.1494, P3.d_F_last -0.1100, coverage P3 11/20; P0 vector +0.7666/+1.9900/+1.7400 cov 8/10 (bit-identical to C074); telemetry c115_lebt_deferred=1, c115_apg_deferred=1 max on P3 | C115 hypothesis (delay LEBT to n_old>=50 / APG to n_old>=60 on P3) is falsified by canonical metrics: delaying onset to tasks 10/12 destroyed P3 coverage (16→11/20) and flipped P3 d_A_inc/d_F_last negative |
| C116 `a2bf6297db95` | stage10_failed, 12 attempts INFRA_RETRYING, gate=None | `verify/a2bf6297db95/result.json`: `ok=true`, head=a2bf6297…, `gate_verdict=STAGE_PASSED`, vector P0 +0.9995/+2.0400/+1.8600 cov 8/10; P3 +1.0157/+1.8700/+0.7700 cov 16/20; `c116_refit_epochs_run=6`, `c116_refit_stopped_early=0`, cap 6 | Controller never evaluated the gate due identity-plumbing mismatch; raw canonical metrics pass the 10ep strict gate. Plateau rule inactive; effect came from 5→6 epochs. Unresolved (not falsified, not formally accepted) |

## Verification Contract test mapping

`tests/test_h6_c117_amoc.py`: V1 flag/config (test_v1_flag_config), V2 capture
exactness (test_v2_capture_snapshot), V3 restore equals uninterrupted SGD
(test_v3_restore_equals_uninterrupted_sgd), V4 fail-closed (test_v4_fail_closed),
V5 update norm + telemetry fields (test_v5_update_norm_and_telemetry), V6 source
wiring (test_v6_source_wiring).  Server CPU verification result is recorded in
`scientific_fields.json` (`mechanism_fingerprint.verification_result`) and the
bundle `verification_plan`.
