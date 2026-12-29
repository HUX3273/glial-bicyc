# C115 — SGAT research evidence

## Startup Read Manifest (actual reads this round)

| item | location / ref | version / blob | category | complete? |
|---|---|---|---|---|
| task / claim JSON | `session_agent.py list` + `claim --task-id evolve_C115_01_8c3da053` | task created 2026-12-29T10:01:59Z, generation 1 | constraint | yes |
| gate policy (live) | `task.gates` in claim JSON (10ep/30ep seed0; 200ep seeds [0,1]; v3_strict; coverage P0>=8, P3>=16) | 2026-12-29T10:01:59Z | constraint | yes |
| postmortem C114 | claim JSON `task.postmortem` (stage_summary, evidence manifest, failure_context) | C114 sha af9d604fdabb | raw evidence | yes |
| sibling failure summary | claim JSON `task.postmortem.sibling_failure_summary` (C113 sha ce8380ebdec8) | 10ep | raw evidence | yes |
| RESEARCH_CONSTITUTION.md | snapshot `ms_ddb83f5af3a6b004` | sha256 13996899… | constraint | yes |
| H6_CURRENT_ARCHITECTURE.md | snapshot `ms_ddb83f5af3a6b004` | sha256 297c93af… | source nav | yes |
| RESEARCH_KNOWLEDGE.md | snapshot `ms_ddb83f5af3a6b004` | sha256 ce38b98e… | history hypotheses | yes |
| CANDIDATE_HISTORY.md | snapshot `ms_ddb83f5af3a6b004` | sha256 79ba2ce0… | history index | yes |
| mechanism_fingerprints.json | snapshot `ms_ddb83f5af3a6b004` | 160 KB | history hypotheses | selective (C001–C114 keys queried by script; not full dump) |
| candidate_history.json | snapshot (path from task) | sha256 6a0402fb… | history | **not read directly** (CANDIDATE_HISTORY.md + fingerprints used) |
| knowledge_archive/C114.md | snapshot | 3217 B | raw evidence | yes |
| knowledge_archive/C113.md | snapshot | 3397 B | raw evidence | yes |
| knowledge_archive/C074.md | snapshot | first ~9 KB | history | partial |
| directions/B_ANCHOR.md, LONG_HORIZON_BRIEF.md | snapshot | 1808 B, 1282 B | historical hints | yes (non-binding) |
| other directions (A/C/D/E/F, INDEX) | snapshot | – | hints | not read |
| base source `bicyc.py` | worktree 0 @ d65df5f6 | – | source | yes |
| base source `bicyc_lebt_apg.py` | worktree 0 | – | source | yes |
| base source `bicyc_lebt.py` | worktree 0 | – | source | lines 1–68, 369–1756 |
| base source `bicyc_apg.py` | worktree 0 | – | source | yes |
| base source `lebt_controller.py` | worktree 0 | – | source | lines 449–1188, 2440–2597 |
| base source `h6_invariant_ops.py` | worktree 0 | – | source | lines 1–265, 534–783, 1023–1152 |
| base source `h6_c074_ttfc.py`, `h6_affine_support.py` | worktree 0 | – | source | yes |
| base source `apg_geometry.py` | worktree 0 | – | source | lines 1–328 |
| base source `pgq_state.py` | worktree 0 | – | source | yes |
| base source `glia61/config.py`, `fsccl74/run_h6_reset.py`, `criterions/ce.py` | worktree 0 | – | source | yes |
| `datasets/dataset_config.py` cifar100 order | worktree 0 | – | source | cifar100 entries |
| `main_incremental.py`, `incremental_learning.py` hooks | worktree 0 | – | source | head + grep |
| `tests/test_apg_onset.py`, `test_h6_ar_foundation.py` | worktree 0 | – | source/test | yes |
| `tests/test_h6_c074_ttfc.py` | worktree 0 | – | test style | partial |
| Controller verify results | `autoresearch-lifecycle/verify/<sha>/result.json` for C015 7dfec324, C074 3e2b5361, C076 6cbba1d9, C082 f51e3776, C085 8e773461, C101 08d06ee8, C109 fb8c6940, C110 6389063a, C111 bc059cba, C113 ce8380eb, C114 af9d604f (+ C032/C049/C050/C061–C064/C068/C087–C098 outcome table) | 10ep/30ep/200ep as present | raw evidence | matrix/deltas/counts read |
| `tools/autoresearch/remote_runner.py` | main repo | – | constraint/source | header, `diag_counts`, `extract_cell`, `run_job` |
| `tools/autoresearch/h6_rules.py` | main repo | – | constraint | `evaluate_mechanism_evidence` |
| remote evidence branches / GitHub PRs | not fetched | – | raw evidence | not read |
| `candidate_history.json`, other knowledge_archive files | snapshot | – | history | not read (fingerprints only) |

Missing/stale: none of the required memory snapshot files were missing;
`memory_freshness.stale = false` (frontier sha 7cc89fd4…, snapshot
`ms_ddb83f5af3a6b004`, updated 2026-12-29T10:20:56Z). `candidate_history.json`
was not opened directly; candidate metadata came from `CANDIDATE_HISTORY.md`
and `mechanism_fingerprints.json`.

## Tentative hypotheses written before reading frontier/history/directions

From the task's raw observations (C114 10ep terminal vector, C113/C074 verify
matrices) and the base source, before opening `RESEARCH_KNOWLEDGE.md`,
direction briefs or the archives:

- **T1 (activation regime).** H6-AR's stability mechanisms are switched on by
  hard-coded task indices (5, 6), so on P3 they act on 25/30 stored classes
  (rank-deficient old-class geometry) and for 75% of the chain instead of 50%.
  P3's thin cells (t8, t13, t14, t19) are consistent with a mis-specified
  operating regime. → became **C115**.
- **T2 (boundary refit budget).** The boundary adapter refit is run for
  `nepochs // 2` epochs (5/15/100 at 10/30/200ep) on a fixed-size paired set;
  the boundary operator's optimization size scales with the global budget
  (underfit at 10ep, overfit at 200ep, extrapolation to old-class Gaussians
  degrades with horizon). → became **C116**.
- **T3 (view-chord covariance).** Stored covariance is the pooled two-view
  covariance (includes 0.25 d d^T); under a two-view query statistic the chord
  term is partly double-counted. Checked and rejected: TTFC (the base readout)
  scores each *single* view against the pooled midpoint, for which the pooled
  covariance is the matching second moment; de-chording applies only to the
  PVQ (C101) base, not to C074.
- **T4 (cohort score scale).** Old transported vs newborn prototypes may have
  heterogeneous score scales (precision trace / expected self-distance).
  Rejected as duplicate: C046 equalised `tr(P_c)` and failed 10ep; C071 added
  the log-det volume term and collapsed.

## Source facts used

- `bicyc_lebt.Appr.pre_train_process` (base lines ~491–530):
  `lebt_active = bool(self.lebt_mode and int(t) >= int(self.lebt_start_task))`
  in the default `fixed` onset branch; `GLIA_LEBT_START_TASK=5` in
  `FROZEN_H6_EFF` (`glia61/config.py`).
- `bicyc_apg.Appr._apg_gate_open` (base lines ~369–383): default returns
  `t >= self.apg_start_task and t <= self.apg_end_task`; `GLIA_APG_START_TASK=6`.
- `lebt_controller.LEBTController.build` (base lines 824–830, 860–862): H6-AR
  uses `spectral_basis_mode="whitened_centers_fisher"`; old-space basis
  `whitened_centers_fisher_basis(centres=means[:n_old], covs=covs_raw[:n_old])`
  (`h6_invariant_ops.py` 547–601): `M = L^{-1} S_b L^{-T}` with
  `rank(S_b) <= n_old - 1`; rank selector `cover=0.90`, `max_rank=12`.
- `bicyc_lebt_apg.Appr._build_old_class_basis` (base lines 632–656): SVD of
  centred stored means, `k = min(16, vt.shape[0], S)`; support confidence
  `apg_support_confidence(means, covs, Q)` (`h6_invariant_ops.py` 164–203);
  `P_old = I - 0.5 Q_eff Q_eff^T`; composite
  `P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T`.
- `bicyc_lebt_apg.pre_train_process` (base lines 213–249): APG state init/reset
  happens every task via the super() chain regardless of the routing gate;
  `K` accumulates on every batch; only `_route_features` consults the gate.
- `remote_runner.run_job` (base): Controller invokes `run_h6_reset.py` with
  `--h6-variant H6-AR` and no onset flags → the dormant runner options
  (`--lebt-onset`, `--apg-onset`) are never active in formal cells.

## Historical experimental facts (from verify artifacts)

| candidate | stage | P0 coverage | P3 coverage | P0 deltas (A_inc/A_last/F_last) | P3 deltas |
|---|---|---|---|---|---|
| C015 7dfec324 | 10ep | 8/10 | 16/20 | +0.469/+1.44/+1.73 | +0.909/+1.94/+0.74 |
| C074 3e2b5361 | 10ep | 8/10 | 16/20 | +0.767/+1.99/+1.74 | +0.924/+1.78/+0.68 |
| C074 | 30ep | 7/10 | 14/20 | +1.198/+1.36/-0.23 | +1.192/+2.41/+0.52 |
| C076 6cbba1d9 | 10ep | 8/10 | 16/20 | +0.767/+1.94/+1.77 | +0.974/+1.77/+0.59 |
| C082/C085 GBLS | 10ep | 8/10 | 16/20 | +0.736/+1.78/+1.68 | +0.896/+1.51/+0.44 |
| C101 PVQ | 10ep | 8/10 | 16/20 | +0.828/+2.06/+1.60 | +0.965/+1.77/+0.59 |
| C109 SCC | 10ep | 8/10 | 14/20 | +0.69/+1.67/+1.53 | +0.948/+1.50/+0.48 |
| C111/C113 FNIR | 10ep | 8/10 | 15/20 | +0.811/+2.05/+1.64 | +0.977/+1.61/+0.39 |
| C114 PVT | 10ep | 8/10 | 12/20 | +1.824/+2.66/+0.78 | +1.074/+1.04/+0.43 |

C074 P3 terminal deltas by task: [1.0, 2.0, 1.0, 1.6, 5.2, 0.6, 7.2, 2.0,
-0.8, 3.8, 1.0, 0.0, 8.6, -2.6, -1.0, 0.6, 3.2, 1.0, 4.2, -3.0]; P0:
[4.2, 0.9, 3.4, 1.6, 3.7, -0.4, 6.5, 0.5, 1.2, -1.7]. C113 loses the same P3
cells (t5 -0.2, t8 -0.6, t13 -3.4, t14 -2.2, t19 -3.6); C114 loses P3 t0–t2,
t9, t13–t15, t19. C074/C101 pass 10ep at exactly 8/10 and 16/20.

C114 (failed reference) 10ep: P0 8/10 (+1.824/+2.66/+0.78), P3 12/20
(+1.074/+1.04/+0.43), gate reason only `coverage P3 seed0 12/20 < 16/20`.
Sibling C113 (FNIR): P0 8/10, P3 15/20, gate reason only
`coverage P3 seed0 15/20 < 16/20`.

## Novelty / duplicate check (7-field fingerprint)

- `failure_source`: P3 terminal coverage deficit with persistent thin cells
  (t8/t13/t14/t19) caused by activating stability mechanisms in a
  rank-deficient old-class regime on P3.
- `core_hypothesis`: task-index activation is a protocol-dependent constant;
  stored-class-count activation aligns the operating regime.
- `intervened_mechanism`: activation indicators in `bicyc_lebt.pre_train_process`
  and `bicyc_apg._apg_gate_open` (native H6-AR config flag).
- `key_math_change`: `1[t>=5] -> 1[n_old>=50]`, `1[t>=6] -> 1[n_old>=60]`.
- `expected_path`: same protected-subspace coverage fraction at onset across
  protocols; P0 bit-identical; P3 t8/t5–t11 shift into the pre-onset regime.
- `falsifying_prediction`: P3 coverage <= 16/20 with unchanged thin cells
  while P0 is identical; or P3 mean deltas degrade.
- Compared with fingerprints C001–C114: no candidate changes the activation
  gate; C001 (`use_continuous_gate`/`use_drift_refresh`) is a smooth gate on
  different operators and failed 30ep on the foundation lineage; C062/C061
  changed the LEBT basis geometry (different object, failed 10ep). The
  dormant runner flags (`--lebt-onset`, `--apg-onset`) were never used by a
  formal candidate and are unreachable from `remote_runner.run_job`.

## Risk statement

P3 tasks 5–9 currently carry positive deltas (mean +2.56) under LEBT/APG; with
the state gate they enter the pre-onset regime (whose tasks 0–4 average
+2.16), so the P3 mean may shift slightly while t8 (currently -0.8) is the
cell most likely to flip positive. If the early P3 activation is actually
helping, the candidate fails on P3 coverage; the falsifier distinguishes the
two cases.

## Server CPU verification (round r2 final payload, 2026-12-29)

- Fresh exact-named remote dir `/tmp/h6_c115task_c115_r2`; base
  `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` from `git archive` + 11-file
  payload overlay (`src/approach/h6_c115_state_gate.py`,
  `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `glia61/config.py`,
  `h6_invariant_ops.py`, `tests/test_h6_c115_state_gate.py`, 4 research files,
  candidate card); per-file SHA256 on the server: **0 mismatches**.
- Local + remote AST parse: rc=0.
- `tests/test_h6_c115_state_gate.py`: 10/10 OK, rc=0.
- 17-module related regression (`test_h6_c015_support_pold_calibration`,
  `test_h6_invariant_ops`, `test_h6_c009_separability_apg_exposure`,
  `test_h6_c074_ttfc`, `test_h6_affine_support`, `test_r341_pgq`,
  `test_scope_inert`, `test_r346_capsules`, `test_r342_1_readout_parity`,
  `test_r352_readout_scope`, `test_r343_stage1_wiring`,
  `test_official_metrics`, `test_apg_onset`, `test_apg_refresh_cadence`,
  `test_apg_subspace`, `test_lamb_inert`, `test_dose_schedule`):
  112 tests, 112 OK, rc=0.
- Remote dir removed (rc=0). Evidence JSON: `_evidence_C115/server_test_C115_r2.json`.
- No GPU training run by Worker; formal 10ep/30ep/200ep experiments pending
  Controller.
