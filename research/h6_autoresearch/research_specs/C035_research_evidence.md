# C035 Research Evidence Index

This file records the evidence actually used for the C035 design. Historical outcomes are separated from source facts and new scientific inference. No C035 formal experiment has been run or is claimed here.

## E01 — Task, Charter, protocol, snapshot, and worktree identity

- Task context: `D:/Desktop/H6 generalization/_ctx_evolve_C035_01_c9a173e9.json`
  - `task_id=evolve_C035_01_c9a173e9`, `candidate_id=C035`, `generation=1`.
  - Declared worktree base: `2e083453bab294b6b82b7c9c1698ed269c924fa5`.
  - Parent candidate: C015 at `7dfec3241f237c271ae61f773497d01d52c36b6f`.
- Charter: `D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`
  - Expected and verified SHA256: `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`.
- Protocol: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md`
  - Expected and verified SHA256: `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`.
- Memory snapshot: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_ea34c84b272801a1/`
  - `manifest.json` and every manifest-listed file were streamed through SHA256; 42 files matched.
  - All four `task.memory_hashes` matched, and `candidate.history_ref` exists inside the snapshot.
- Worktree: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C035_01_c9a173e9_g1`
  - Read-only `git rev-parse HEAD` returned the declared base exactly.
  - Initial `git status --short` was empty before research delivery.
  - `git diff --stat 7dfec324...2e083453 -- src/approach fsccl74/run_h6_reset.py` was empty, confirming algorithm identity with the C015 parent for the audited scope.

## E02 — C034 immutable 10ep result and diagnostics

- Candidate code SHA: `6662ec3bc01a15577ea9603753f8c0db9e70ea7c`.
- Immutable Evidence commit: `fce0e70f667673124562e0743fab327f30736663` on `autoresearch-evidence`.
- Bundle root: `research/h6_autoresearch/candidates/C034/10ep/`.
- Read via read-only `git show <evidence-commit>:<path>`:
  - `report.md`
  - `result.json`
  - `mechanism_diagnostics/diag_counts.json`
  - `per_seed/P3/seed0/run_manifest.json`

### Direct observations

- Gate: `ALGORITHM_GATE_FAILED`; reasons are P0 7/10 below 8/10 and P3 13/20 below 16/20. All six aggregate signed deltas were positive.
- P0: d_A_last=+1.310, d_A_inc=+0.42083730158730503, d_F_last=+1.710; candidate A_last=18.84, A_inc=30.51452380952381, F_last=8.53.
- P3: d_A_last=+1.570, d_A_inc=+0.8557357424137635, d_F_last=+0.270; candidate A_last=8.99, A_inc=21.803121971939312, F_last=12.51.
- P0 terminal deltas: `[2.8,0.3,3.0,1.4,2.7,-0.4,5.5,0.1,-0.2,-2.1]`.
- P3 terminal deltas: `[1.8,1.8,1.4,2.4,5.8,-1.2,6.2,1.4,-1.4,3.2,-1.2,0.6,9.2,-2.2,-3.2,2.2,3.2,-0.6,5.0,-3.0]`.
- Generic counts only: P0 `apg=358,lebt=10,pgq=19,pgq_eval=55`; P3 `apg=718,lebt=20,pgq=39,pgq_eval=210`.
- Result identity: `source_manifest_sha256=9bee78265335421cfcb5d2b6461d409873b5835c708b01391018a52f0870453c`; stage `10ep`, seed `[0]`, variant `H6-AR`.

### Derived comparison, not a new experiment

Against the C015 10ep values in E04, C034 changed P0 by -0.130 A_last delta, -0.048258 A_inc delta, -0.020 d_F_last, and one fewer covered task; P3 changed by -0.370, -0.053627, -0.470, and three fewer covered tasks. C034-specific conflict activation/effect values are absent, so the data do not establish whether its projection was active or why it changed outcomes.

## E03 — C034 intended mechanism source

- Immutable source path in the same Evidence commit:
  `source_snapshot/src/approach/apg_geometry.py`.
- Evidence-listed file SHA256: `e923a2c1478432528f05414b05c3b741b7fba2012808c27345745bc3d1b63453`.
- Audited functions: `project_transport_conflict_rows`, `TransportConflictPrecondition`, and `route_transport_conflict_gradient`.
- Verified intended math: per-row `H=G P^T`, conflict where `<H,T><0`, projection `Q=H-(<H,T>/||T||^2)T`, and combined feature gradient `Q+T`.
- Historical hypothesis and postmortem context:
  `memory_snapshots/ms_ea34c84b272801a1/knowledge_archive/C034.md`.
  This archive contains the design record, while the task JSON and immutable result provide the actual stage outcome.

**Use in C035:** avoid another gradient intervention and avoid interpreting generic APG counts as proof of the C034 mechanism. The newest-task negative delta also motivates a neutral class-birth rule rather than unconditional old-class protection.

## E04 — C015 parent and long-horizon record

- Snapshot archive: `memory_snapshots/ms_ea34c84b272801a1/knowledge_archive/C015.md`.
- Candidate SHA: `7dfec3241f237c271ae61f773497d01d52c36b6f`.
- Directly archived 10ep observations:
  - P0 d_A_last=+1.440, d_A_inc=+0.469095, d_F_last=+1.730, coverage 8/10.
  - P3 d_A_last=+1.940, d_A_inc=+0.909362, d_F_last=+0.740, coverage 16/20.
- Directly archived 30ep observations:
  - P0 d_A_last=+0.020, d_A_inc=+0.268187, d_F_last=-0.430, coverage 5/10.
  - P3 d_A_last=+1.350, d_A_inc=+0.345842, d_F_last=+0.280, coverage 13/20.
- The same archive reports active support installation and non-degenerate P_old weights, so the 30ep failure is not explained by an empty APG dispatch.
- Supporting context also read:
  - `knowledge_archive/C032.md` for aggregate-versus-coverage and missing-candidate-diagnostics lessons.
  - `knowledge_archive/C033.md` for the C015/C033 comparison and gradient-channel facts.

**Use in C035:** preserve the stronger C015 parent and require 30ep/200ep mechanism predictions. Do not describe C015's 10ep success as long-horizon evidence.

## E05 — Dormant Ca buffer and readout consumer (current worktree source)

All paths below are relative to the verified worktree at base `2e083453...`.

- `src/approach/bicyc_lebt.py:70-81` — `ca_protect_gate` uses min/max-normalized Ca, clamped `1-beta*u`; if span is at most `1e-8`, normalized Ca is zero and every gate is one.
- `src/approach/bicyc_lebt.py:453` — `self.class_ca_states = torch.zeros(100, device=self.device)`.
- `src/approach/bicyc_lebt.py:1710-1756` — `_evaluate_raw_gate` computes raw Mahalanobis distance, reads `self.class_ca_states[:n]`, multiplies distance by the gate, and returns TAw/TAg accuracy.
- A `Grep` audit for `class_ca_states` across `src/approach/*.py` found allocation and readers/snapshots, but no production writer. Readers include:
  - `src/approach/pgq_state.py:215-230` (`telemetry_scores`)
  - `src/approach/h6_margin.py:108-148` (`deployed_scores`, margin disabled in the registered arm)
  - `src/approach/lebt_controller.py:2527-2536` (freeze-hash snapshot)
- Read-only `git log -S'class_ca_states' -- src/approach/bicyc_lebt.py src/approach/lebt_controller.py` found only introduction commit `d6d598be`, consistent with the current no-writer audit.

**Source fact:** the deployed Ca gate is identically one in the parent. **New inference:** supplying a measured non-degenerate state may activate a useful readout degree of freedom; benefit is unproven until formal experiments.

## E06 — Native reactivation and adaptation data path

- `src/approach/bicyc_lebt.py:1701-1708` — `_reactivation(z_new,means)` L2-normalizes detached current features and stored means, computes cosine similarity, clamps at zero, and takes `sim.max(0).values` per old class.
- `src/approach/bicyc_lebt.py:1226-1454` — `_adapt_routed` clones `old_means`, computes `z_new` and `z_old` under `no_grad` on current batches, and trains the existing adapter. The proposed C035 insertion reads these tensors without altering the subsequent loss/backward path.
- `src/approach/bicyc_lebt.py:1490-1552` — transported old-class moments are written later under `no_grad`; C035 finalizes Ca before this transport, using the pre-transport means consistently.
- `src/approach/bicyc_lebt.py:890-917` — inherited prototype creation precedes PGQ `on_birth`; this is the insertion point for the neutral new-class Ca prior.
- `src/approach/bicyc_apg.py:917-1033` and `src/approach/bicyc_lebt_apg.py:1-31` — the actual fused backbone gradient is `P^T g_plastic+g_transport`. C035 does not touch this path.

**Use in C035:** the statistic and all required data already exist at a legal time point. No old images, future data, new gradient, or additional replay are needed.

## E07 — Configuration and dispatch identity

- `src/approach/h6_invariant_ops.py:27-148` — `H6InvariantConfig` defaults mechanism switches off; `use_apg_support_refresh` is currently the final field.
- `src/approach/glia61/config.py:349-361` — existing `H6-AR` configuration; C035 appends one opt-in flag here only.
- `src/approach/bicyc_lebt_apg.py:58-99,169-210` — subclass construction, H6 hook creation, and QMC-GC initialization.
- `fsccl74/run_h6_reset.py:404-458` — runner sets `bicyc_lebt_apg`, APG/PGQ/LEBT diagnostic paths, then calls `main_incremental.main(argv)`.
- No new runner argument or environment switch is necessary for C035.

## E08 — Canonical evaluation call path

- `src/approach/bicyc.py:339-365` — `train_loop` performs backbone training, old-prototype adaptation, new prototype creation, then computes `covs_inverted`.
- `src/main_incremental.py:284-313` — after `appr.train`, nested stage/task loops call `appr.eval` for train and test loaders and populate `acc_tag`.
- `src/approach/bicyc_lebt_apg.py:324-417` — subclass eval delegates to the LEBT/official path and records PGQ telemetry without changing returned accuracy.
- `src/approach/bicyc_lebt.py:859-886` — when LEBT is active and scope is not `train`, `_evaluate_raw_gate` is the primary readout.

**Implication:** C035 changes H6's algorithmic readout state, not `src/official_metrics.py`, raw-matrix definitions, canonical metric recomputation, or the Gate.

## E09 — Gate and long-horizon constraints

- Task JSON `task.candidate.gates` and `postmortem.stage_summary` are the immediate authority used for this candidate.
- `memory_snapshots/ms_ea34c84b272801a1/RESEARCH_CONSTITUTION.md` — P0/P3 definitions, seed restrictions, no replay/task-position/future information, and official B0 pairing.
- `memory_snapshots/ms_ea34c84b272801a1/directions/LONG_HORIZON_BRIEF.md` — requires a concrete long-horizon observable; C035 supplies Ca/gate trajectories and age-indexed terminal behavior.
- `memory_snapshots/ms_ea34c84b272801a1/directions/F_OPEN_DIRECTION.md` — permits a new source-grounded H6 mechanism with explicit differences and source paths.
- Strict policy: 10ep/30ep seed0 only; 200ep seeds0/1; all six signed deltas strictly positive and P0/P3 terminal coverage at least 8/10 and 16/20. C035 makes no change to these rules.

## E10 — Diagnostic retention limitation

- `tools/autoresearch/remote_runner.py:162-174` (read-only audit) — generic `diag_counts` counts lines in exactly `pgq`, `pgq_eval`, `lebt`, and `apg` JSONL files.
- `tools/autoresearch/evidence_sync.py:247-303` — immutable per-seed metrics and `mechanism_diagnostics/diag_counts.json` retain those generic counts; arbitrary raw candidate JSONL is not automatically included.
- `tools/autoresearch/h6_rules.py:664-705` — declared effect counters are looked up only in `diag_counts`.

**Design consequence:** do not declare nonexistent C035 generic counters. Emit one additional LEBT JSONL record per non-unit boundary so `lebt=T+B_nonunit` is a coarse immutable activation signal. Raw `c035_reactivation_ca_*` fields remain necessary for detailed analysis when run-directory JSONL is retained. Their absence from an immutable bundle would limit attribution but would not make the algorithm ambiguous.

## Evidence gaps and non-claims

1. C034-specific TCP-APG activation is missing; no confident causal attribution to that projection is made.
2. No existing formal experiment establishes that native reactivation is a beneficial class-readout calibration signal; this is C035's falsifiable hypothesis.
3. Current evidence synchronization does not guarantee raw candidate JSONL retention. The coarse extra-line contract is available, but fine-grained Ca trajectories may remain an evidence gap.
4. No C035 unit test, smoke test, training run, Gate result, or formal metric is asserted in these research deliverables.
