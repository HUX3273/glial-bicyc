# C039 Evidence Index

Scope: C039 scientific design only. Historical conclusions distinguish immutable experiment observations from researcher hypotheses. All memory is from verified snapshot `ms_c0c99f9e8aff4756`; no live memory was substituted. Current source is assigned worktree base `51b4c770668521a1ae5c3915b0234b76cd552cde`.

## E00 — Identity and integrity verification

- Context: `D:/Desktop/H6 generalization/_ctx_evolve_C039_01_6521ba07.json`.
- Charter: `D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`; SHA256 verified `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`; `charter_path_ok=true`.
- Protocol: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md`; SHA256 verified `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`.
- Snapshot: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_c0c99f9e8aff4756`; `manifest.json` and all 46 listed file hashes passed streaming hash checks; all four core `memory_hashes` matched. `candidate.history_ref` points to existing `candidate_history.json` in this snapshot.
- Worktree `git rev-parse HEAD` = assigned base `51b4c770668521a1ae5c3915b0234b76cd552cde`; initial `git status --short` was empty. Candidate id C039/generation 1 matches context.
- Read-only source diff `7dfec3241f237c271ae61f773497d01d52c36b6f..51b4c770...` for `lebt_controller.py`, `h6_invariant_ops.py`, `glia61/config.py` was empty. C038's `git diff --stat` was separately used to identify its RACE scope; it is not inherited.

## E01 — Previous candidate C038, immutable 10ep evidence

- Snapshot archive: `<snapshot>/knowledge_archive/C038.md`; task postmortem in context.
- Candidate: C038 SHA `e15c7d1de77ac4e04d2696d5739d369c924338f6`, parent C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`.
- Evidence: branch `autoresearch-evidence`, commit `426feb10b2200c3e661963ce2cefe67a5981c2a1`, bundle root `research/h6_autoresearch/candidates/C038/10ep/`.
- `result.json` and `report.md`: P0 signed deltas `d_A_last=+1.160,d_A_inc=+0.321325,d_F_last=+1.120`, coverage 8/10; P3 `+1.420,+0.804494,+0.100`, coverage 15/20. Sole formal Gate reason: P3 coverage below 16/20. P3 terminal deltas include tasks 0,8,11,13,14 negative; newest task 19 is +1.8, not a universal newest-task failure.
- `mechanism_diagnostics/diag_counts.json`: P0 `apg=348,lebt=10,pgq=19,pgq_eval=55`; P3 `apg=698,lebt=20,pgq=39,pgq_eval=210`. No RACE-specific activation/effect records are retained in the immutable bundle. Therefore RACE's mathematical activation and causal failure model are not established by generic counters.
- Source identity: `source_manifest.json` records 52 files and `source_snapshot/`; actual C038 RACE implementation was audited from read-only candidate diff (not adopted into C039).
- Interpretation: six positive aggregates do not guarantee terminal coverage; C039 requires per-boundary serialized evidence and does not repeat residual mean/covariance augmentation.

## E02 — C015 parent and horizon evidence

- Snapshot archive: `<snapshot>/knowledge_archive/C015.md`; history index `<snapshot>/CANDIDATE_HISTORY.md`.
- Parent code: C015 `7dfec3241f237c271ae61f773497d01d52c36b6f`.
- 10ep immutable evidence commit `9eb9dcb0cda0` (abbreviation supplied by history index; no full SHA invented). C015 P0 `+1.440/+0.469095/+1.730`, coverage 8/10; P3 `+1.940/+0.909362/+0.740`, coverage 16/20, `STAGE_PASSED`.
- 30ep immutable evidence commit `e046e0ba7c69c015d7ebe9968b6ba2fbd91d254d`, located by read-only `git log` for `research/h6_autoresearch/candidates/C015/30ep/report.md`. Snapshot archive records P0 `+0.020/+0.268187/-0.430`, coverage 5/10; P3 `+1.350/+0.345842/+0.280`, coverage 13/20.
- C015 diagnostics reported in its full archive: old raw within-covariance trace grows P0 273.6->605.2 and P3 325.8->1984.6 while old SNR falls. This is observational motivation, not proof that scalar covariance is causal. C016's scalar gauge worsened coverage.
- Current C015 source identity at assigned base was verified directly, not inferred from the architecture summary.

## E03 — C033 slow-state transport, the closest historical mechanism

- Snapshot archive: `<snapshot>/knowledge_archive/C033.md`.
- Candidate C033 SHA `696e31158e54846dc65f31251bd2b582de1203c1`; evidence commit `673811d25f10` (indexed abbreviation).
- `result.json` at that commit: P0 `+1.490/+0.518976/+1.750`, coverage 8/10; P3 `+1.500/+0.904910/+0.330`, coverage 14/20. P3 newest-task terminal delta -3.8. Relative to C015, P3 coverage fell two tasks and d_F_last decreased 0.410.
- Actual candidate-only diff (`7dfec...696e...`) shows `c033_jacobian_bank` at centres, `c033_transport_slow_cov` with mean Jacobian pushforward and `c033_commit`: `updated=tau*transported+(1-tau)*Sig_n`, without trace normalization of transported state.
- Its retained bundle contains generic counters only; intended centre-Jacobian effect magnitude is unverified. C039 therefore does not claim C033's implementation was active beyond source/outcome evidence.
- C039's substantive difference: actual full-support nonlinear QMC covariance through routed A_g plus independent unit-trace normalization, not another centre-Jacobian/dose variant.

## E04 — LEBT basis and mask failures (excluded designs)

- `<snapshot>/knowledge_archive/C007.md`: whitened-centre Fisher with cumulative-cover rank failed 30ep, P0 4/10 and negative A_last/F_last; dedicated rotation/rank evidence was inadequate.
- `<snapshot>/knowledge_archive/C012.md`: correctly dispatched eigen-ordered whitened Fisher failed 10ep P0 4/10, P3 8/20 with negative A_last/A_inc. C039 does not revisit this dispatch.
- `<snapshot>/knowledge_archive/C017.md`: basis inertia failed 10ep P0 7/10 and P3 15/20; basis-specific records were not serialized. Do not infer active stabilization from indirect rank trajectories.
- `<snapshot>/knowledge_archive/C022.md`: raw-feature SNR mask failed P3 10ep coverage 15/20; C039 does not change masks or bases.
- `<snapshot>/directions/D_LEBT.md` and `LONG_HORIZON_BRIEF.md`: non-binding clues. The selected hypothesis follows the D clue's geometry family but is specifically a slow-state frame/transport law, not the failed basis-inertia proposal.

## E05 — Other covariance/transport failure boundaries

- `<snapshot>/RESEARCH_KNOWLEDGE.md`: C016 scalar covariance gauge, C021 local-Jacobian covariance replacement and C026 nonlinear mean replacement failed strict coverage. C028 inverse-QMC projection, C031 margin correction, C032 raw-moment synchronization and C033 C_slow transport are also listed as failed specific mechanisms.
- C016 archive: scalar gauge active but P0/P3 10ep coverage 7/10 and 12/20. C039's normalization acts on the separate routing-history operator, not the readout Gaussian covariance.
- C021 archive: local tangent covariance replacement damaged early tasks; C039 uses full support, not tangent substitution.
- C026 archive: `A(mu)` mean closure P0/P3 coverage 6/10 and 9/20; C039 does not alter Gaussian means.

## E06 — Actual source call chain, state and gradient audit

All paths below are in the assigned worktree; line numbers are at base SHA.

- `src/approach/lebt_controller.py:440-446`: actual routed map is `x+(net(x)-x)@P`; P is detached float32 buffer. C039 must use this same `A_g` for QMC support.
- `src/approach/lebt_controller.py:450-479`: `C_slow` initialized to None and is a `[S,S]` persistent ambient operator.
- `src/approach/lebt_controller.py:779-861`: `build()` constructs old-space state from stored means/covs_raw and the configured discriminative basis.
- `src/approach/lebt_controller.py:904-914`: current recurrence is `C_slow = Sig_n` if None, else `tau*C_slow+(1-tau)*Sig_n`; `v_old/v_new` are diagonal projections of C_slow. `e_cur_old/e_cur_new`, overlap and `M_A/M_D/P_A/P_D` follow at `995-1031`. This is the source-level frame mismatch addressed by C039.
- `src/approach/bicyc_lebt.py:491-530`: pre-train builds LEBT only when active. Registered onset=5 is read from `glia61/config.py:20-47`; it is an existing structural condition, not a new task-specific rule.
- `src/approach/bicyc_lebt.py:1024-1053`: `_distill_routed` uses `z_old` from old_model under no-grad, current `features`, and routed D_g/A_g. Loss gradients pass through the routed map; C039 adds no loss and no gradient path.
- `src/approach/bicyc_lebt.py:1226-1267`: routed adapter training creates/warm-starts adapter, gets its normal optimizer, snapshots old means/covs, and wraps the adapter in A_g.
- `src/approach/bicyc_lebt.py:1323-1448`: current-task A-map training uses no-grad z_old/z_new and optimizer gradients through A_g; C039 is post-training only.
- `src/approach/bicyc_lebt.py:1490-1552`: full/diag state write uses `pgq.map_class(c,old_means[c],old_covs[c],A_g,device)` under no-grad; writes empirical `mu_new`, `cov_raw_new`, readout `cov_new`, and `covs_raw[c]=cov_raw_new`. C039 commit belongs after this entire loop, not inside per-class state writes.
- `src/approach/bicyc_lebt.py:1586-1597`: existing PGQ adapt diagnostics; the new C039 commit should follow this block.
- `src/approach/pgq_state.py:91-134`: `safe_cholesky_pgq` returns L, jitter and fallback with finite fail-closed behavior.
- `src/approach/pgq_state.py:311-427`: `QuadratureState` owns fixed Z, `cloud_from_gaussian` uses `mu+Z L^T`, `map_class` evaluates A_g under no-grad and returns mapped Y. `_Z_on` supplies fixed float32 design; no new random support is needed.
- `src/approach/bicyc_lebt.py:890-962`: class birth and `create_distributions` writes `ctl.glial_diag(t)` to `GLIA_DIAG_PATH`.
- `src/approach/lebt_controller.py:2284` onward: `glial_diag(t)` selects the same-task build record; C039 must merge/validate its record here to avoid the C017/C033 observability failures.
- `src/approach/bicyc_lebt_apg.py:212-322`: APG support refresh follows the LEBT build and uses stored means/covs; it is independent of C_slow. `adapt_distributions` at `627-666` calls parent then measures mean/cov changes.
- `src/approach/bicyc.py`: existing `covs_inverted` path shrinks covariances and applies `norm_cov` when normalization is enabled. C039 leaves readout covariance untouched.
- `fsccl74/run_h6_reset.py:81-101`: `patch_eval_official` invokes the inherited official evaluator when LEBT active and snapshots LEBT before/after; the official path is not replaced by C039.

## E07 — Configuration, dispatch and Gate verification

- `src/approach/glia61/config.py:354-365`: current H6-AR enables whitened-centre Fisher, adaptive rank, soft spectral mask, QMC-GC, separability APG and support refresh. C039 appends only its own default-off config flag and enables it in H6-AR.
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig` is the correct location for the new flag; spectral helpers are not changed.
- `fsccl74/run_h6_reset.py`: sets `GLIA_DIAG_PATH`, QMC diagnostic paths, variant identity and official normalized-Mahalanobis evaluation.
- `tools/autoresearch/stage_config.json` and task candidate.gates: 10ep/30ep seed0 require all six P0/P3 signed deltas strictly positive and terminal coverage P0>=8/10, P3>=16/20. 200ep seeds0/1 require positive two-seed mean deltas and per-seed coverage thresholds. No gate was edited.
- `tools/autoresearch/stage_config.json` reports `metric_definition_version=bicyc-iclr2026-appx-a3.2-eq27-v1`. Controller owns canonical metrics and Gate verdicts.

## E08 — Layered memory and evidence usage

- Layer 1 read in full: `<snapshot>/RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md`, `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`.
- Layer 2 read: C038 full archive, C015 full archive, D brief and long-horizon brief; related C007, C012, C017, C018, C022, C023, C033 and C034 archives. C018/C023/C034 were used only as adjacent state/telemetry failure evidence, not as design templates.
- Layer 3 read on demand: immutable C038 result/report/diag/source manifest, C033 result and candidate-only source diff, current source call paths. No full unrelated evidence archive was loaded.
- Some archive short/long/protocol sections are corrupted into one-character fragments; these were not used as evidence. The complete numeric metric sections and immutable raw artifacts were used instead.

## Evidence gaps and non-blocking uncertainty

There is no retained per-boundary C_slow tensor trajectory or C033-specific effect counter in the available immutable bundles, so the size of the mixed-frame error and C033's activation magnitude are not directly measurable. C039 therefore mandates serialized pre/post shape, frame correction, trace, PSD and commit records rather than asserting that mixed-frame drift is already proven causal. This is an evidence gap for attribution, not an implementation-blocking ambiguity: the actual state recurrence, QMC support and map are fully specified by current source.
