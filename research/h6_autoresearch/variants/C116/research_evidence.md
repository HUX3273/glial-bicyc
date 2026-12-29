# C116 — HIBR research evidence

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
| base source `bicyc.py` | worktree 1 @ d65df5f6 | – | source | yes |
| base source `bicyc_lebt_apg.py` | worktree 1 | – | source | yes |
| base source `bicyc_lebt.py` | worktree 1 | – | source | lines 1–68, 369–1756 (both refit loops read in full) |
| base source `bicyc_apg.py` | worktree 1 | – | source | yes |
| base source `lebt_controller.py` | worktree 1 | – | source | lines 449–1188, 2440–2597 |
| base source `h6_invariant_ops.py` | worktree 1 | – | source | lines 1–265, 534–783, 1023–1152 |
| base source `h6_c074_ttfc.py`, `h6_affine_support.py` | worktree 1 | – | source | yes |
| base source `apg_geometry.py` | worktree 1 | – | source | lines 1–328 |
| base source `pgq_state.py` | worktree 1 | – | source | yes |
| base source `glia61/config.py`, `fsccl74/run_h6_reset.py`, `criterions/ce.py` | worktree 1 | – | source | yes |
| `datasets/dataset_config.py` cifar100 order | worktree 1 | – | source | cifar100 entries |
| `main_incremental.py`, `incremental_learning.py` hooks | worktree 1 | – | source | head + grep |
| `tests/test_apg_onset.py`, `test_h6_ar_foundation.py` | worktree 1 | – | source/test | yes |
| `tests/test_h6_c074_ttfc.py` | worktree 1 | – | test style | partial |
| Controller verify results | `autoresearch-lifecycle/verify/<sha>/result.json` for C015 7dfec324, C074 3e2b5361, C076 6cbba1d9, C082 f51e3776, C085 8e773461, C101 08d06ee8, C109 fb8c6940, C110 6389063a, C111 bc059cba, C113 ce8380eb, C114 af9d604f, C057 123d95c8, C044 a91dcbab, C070 b57061ef, C073 0139ce87, C106 dc3cbc1e (+ outcome table of 115 verified 10ep runs) | 10ep/30ep/200ep as present | raw evidence | matrix/deltas/counts read |
| `tools/autoresearch/remote_runner.py` | main repo | – | constraint/source | header, `diag_counts`, `extract_cell`, `run_job` |
| `tools/autoresearch/h6_rules.py` | main repo | – | constraint | `evaluate_mechanism_evidence` |
| remote evidence branches / GitHub PRs | not fetched | – | raw evidence | not read |

Missing/stale: none of the required memory snapshot files were missing;
`memory_freshness.stale = false` (frontier sha 7cc89fd4…, snapshot
`ms_ddb83f5af3a6b004`, updated 2026-12-29T10:20:56Z).

## Tentative hypotheses written before reading frontier/history/directions

- **T1 (activation regime).** Hard-coded task-index activation of LEBT/APG is
  protocol-dependent (P3 onset at 25/30 stored classes, active 75% of the
  chain). → became C115 (the sibling candidate, different worktree).
- **T2 (boundary refit budget).** The boundary adapter refit runs
  `nepochs // 2` epochs on a fixed-size paired set, so its optimization size
  scales with the global budget (5/15/100 epochs; 45/135/900 steps P3,
  95/285/1900 P0) while the fitted map is applied to out-of-support old-class
  Gaussians. → became **C116**.
- **T3 (view-chord covariance).** Rejected: TTFC scores single views against
  the pooled midpoint, for which the pooled covariance is the matching second
  moment; de-chording applies only to the PVQ base.
- **T4 (cohort score scale).** Rejected as duplicate of C046 (precision-trace
  equalisation, failed 10ep) and C071 (log-det completion, collapsed).

## Source facts used

- `bicyc_lebt.Appr._adapt_unrouted_quadrature` (base lines 712–856): refit
  loop `for epoch in range(self.nepochs // 2)` with
  `loss_cur = F.mse_loss(adapter(z_old), z_new)`, optional probe/margin terms,
  affine support anchor `_h6_affine_support_teacher`, `alpha * loss_ac`,
  `get_adapter_optimizer(adapter.parameters())` (SGD lr 0.01, momentum 0.9,
  wd 5e-4, MultiStepLR milestones (30, 60, 90) epochs).
- `bicyc_lebt.Appr._adapt_routed` (base lines 1226–1629): same loop bound with
  routed `A_g`, shadow/ECAF/RMAR/margin terms; `_h6_affine_support_teacher`
  active on H6-AR (`GLIA_H6_VARIANT == "H6-AR"`).
- `bicyc.py` `train_loop`: `if t > 0 and self.adaptation_strategy != "none":
  self.adapt_distributions(...)`; `--shrink` default 0.0; `get_adapter_optimizer`
  milestones `(30, 60, 90)`.
- `fsccl74/run_h6_reset.py`: `--nepochs` passed by Controller (10/30/200);
  `--batch-size 256`; P3 2500 images/task -> 9 batches/epoch; P0 5000 -> 19.
- `remote_runner.STAGES`: 10ep/30ep/200ep stage definitions; `run_job` builds
  `--nepochs <epochs> --h6-variant H6-AR ...`.
- `_h6_affine_support_teacher` weight `n_centres / n_pairs` = (5t)/(2500) =
  (10t)/(5000) = t/500 in both protocols (protocol-invariant already).

## Historical experimental facts (from verify artifacts)

| candidate | stage | P0 cov | P3 cov | P0 deltas (A_inc/A_last/F_last) | P3 deltas | note |
|---|---|---|---|---|---|---|
| C074 3e2b5361 | 10ep | 8/10 | 16/20 | +0.767/+1.99/+1.74 | +0.924/+1.78/+0.68 | pass |
| C074 | 30ep | 7/10 | 14/20 | +1.198/+1.36/-0.23 | +1.192/+2.41/+0.52 | P0 F_last flips |
| C101 08d06ee8 | 10ep | 8/10 | 16/20 | +0.828/+2.06/+1.60 | +0.965/+1.77/+0.59 | pass |
| C101 | 30ep | 6/10 | 16/20 | – /– / -0.92 | – /– / -0.01 | F_last flips |
| C057 123d95c8 | 10ep | 5/10 | 8/20 | -0.552/+0.13/-1.23 | -2.746/-1.29/-11.02 | refit LR schedule change: catastrophic |
| C044 a91dcbab | 10ep | 7/10 | 12/20 | +0.298/+1.07/+1.59 | -0.273/+0.04/-2.92 | refit tail EMA |
| C070 b57061ef | 10ep | 6/10 | 14/20 | +0.421/+1.31/+1.35 | +0.785/+1.59/+0.04 | refit angular cycle closure |
| C073 0139ce87 | 10ep | 8/10 | 13/20 | +0.451/+1.47/+2.19 | +0.818/+1.23/+1.00 | clean-view refit pairs |
| C106 dc3cbc1e | 10ep | 9/10 | 14/20 | +0.702/+1.89/+0.80 | +1.036/+1.58/+0.01 | two-view refit pairs |
| C114 af9d604f | 10ep | 8/10 | 12/20 | +1.824/+2.66/+0.78 | +1.074/+1.04/+0.43 | failed reference |

C074/C101 pass 10ep at exactly 8/10 and 16/20 and fail 30ep/200ep with F_last
or coverage degradation as the per-task / per-boundary optimization budgets
grow; C057 shows the boundary refit is sensitive at 10ep (its fractional
milestones shortened effective 10ep fitting and collapsed P0/P3).

## Novelty / duplicate check (7-field fingerprint)

- `failure_source`: boundary adapter optimization size is tied to the global
  training budget (`nepochs // 2` epochs: 5/15/100 at 10/30/200ep) while the
  fitted map is extrapolated to out-of-support old-class Gaussians.
- `core_hypothesis`: fitting the boundary operator to a fixed convergence
  state (fixed 6-epoch cap + plateau stop) removes the budget dependence.
- `intervened_mechanism`: epoch bound and stopping rule of the two boundary
  refit loops in `bicyc_lebt.Appr` (native H6-AR config flag).
- `key_math_change`: `E = nepochs // 2` -> `E <= 6` with plateau stop on
  `rel_e = (L_{e-1} - L_e)/|L_{e-1}| < 0.01` for 2 consecutive epochs.
- `expected_path`: 200ep boundary over-fit removed (fewer refit steps than
  100), 10ep refit reaches its plateau (5 -> up to 6 epochs); horizon-invariant
  transport quality.
- `falsifying_prediction`: `c116_refit_epochs_run` equals `nepochs // 2` at
  30ep/200ep or 10ep coverage drops below the parent.
- Compared with fingerprints C001–C114: C057 (LR milestones of the refit),
  C044 (tail EMA of adapter weights), C070 (refit cycle loss), C073/C106
  (refit pairs) all change *what* the refit optimises; C086 changes the APG
  operator refresh cadence. None changes the refit *epoch budget* with a
  convergence gate.

## Risk statement

The 10ep boundary budget changes from 5 to at most 6 epochs (P3 45 -> <=54
steps; P0 95 -> <=114 steps). C057 shows that boundary-refit changes can be
harmful at 10ep, so the cap is deliberately kept one epoch above the verified
10ep reference; the mechanism's substantive effect is at 30ep (15 -> <=6) and
200ep (100 -> <=6). If the 10ep extension degrades coverage, the candidate
fails the screen; the falsifier records that explicitly.

## Server CPU verification (round r2 final payload, 2026-12-29)

- Fresh exact-named remote dir `/tmp/h6_c115task_c116_r2`; base
  `d65df5f6a7798a45a5325b06dafd2b8f0eecb1ab` from `git archive` + 10-file
  payload overlay (`src/approach/h6_c116_refit_gate.py`, `bicyc_lebt.py`,
  `glia61/config.py`, `h6_invariant_ops.py`,
  `tests/test_h6_c116_refit_gate.py`, 4 research files, candidate card);
  per-file SHA256 on the server: **0 mismatches**.
- Local + remote AST parse: rc=0.
- `tests/test_h6_c116_refit_gate.py`: 11/11 OK, rc=0.
- 17-module related regression (same module list as C115): 112 tests,
  112 OK, rc=0.
- Remote dir removed (rc=0). Evidence JSON: `_evidence_C116/server_test_C116_r2.json`.
- No GPU training run by Worker; formal 10ep/30ep/200ep experiments pending
  Controller.
