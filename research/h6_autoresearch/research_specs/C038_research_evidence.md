# C038 Evidence Index

All memory below is from the verified snapshot `ms_9038aaa7f6f88f3e`; all worktree source citations refer to assigned base `7ab2c900c93b4151a4bce88b1a72872fcc4271cf` (algorithm source diff against C015 `7dfec3241f237c271ae61f773497d01d52c36b6f` is empty). No current/live memory was mixed into this analysis.

## E00 — Identity and integrity checks

- Context: `D:/Desktop/H6 generalization/_ctx_evolve_C038_01_c5961789.json`.
- Charter: `D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`, SHA256 `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`.
- Protocol: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md`, SHA256 `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`.
- Snapshot root: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_9038aaa7f6f88f3e`.
- Snapshot manifest: `<snapshot>/manifest.json`; 51 total checks passed: all manifest file hashes, four core `memory_hashes`, Charter, protocol, and `history_ref` containment/existence. `charter_path_ok=true`, `history_ref_ok=true`, `errors=[]`.
- Worktree `git rev-parse HEAD` = `7ab2c900c93b4151a4bce88b1a72872fcc4271cf`; initial `git status --porcelain=v1 --untracked-files=all` was empty. `git log` shows parent C015 `7dfec3241f237c271ae61f773497d01d52c36b6f` followed by harness-only `7ab2c900`; `git diff 7dfec...HEAD -- src/approach fsccl74/run_h6_reset.py` is empty.

## E01 — Previous candidate C037, immutable 10ep experiment

- Snapshot postmortem: `<snapshot>/knowledge_archive/C037.md`; historical design record is a hypothesis, not experimental proof.
- Evidence branch/commit: `autoresearch-evidence`, `397aab21d7568d5201c4a8878286474ddeba91ca`.
- Candidate SHA: `d7aef4ab181d619e3519b168532bf6148a91dcdd`; parent `7dfec3241f237c271ae61f773497d01d52c36b6f`.
- Root in commit: `research/h6_autoresearch/candidates/C037/10ep/`.
- `result.json`: P0 candidate `A_last=18.73,A_inc=30.4902857143,F_last=8.64`, B0 `17.53,30.0936865079,10.24`; signed deltas `+1.20,+0.396599206349,+1.60`, coverage 7/10. P3 candidate `9.07,21.7868162613,12.20`, B0 `7.42,20.9473862295,12.78`; deltas `+1.65,+0.839430031785,+0.58`, coverage 16/20. Gate verdict `ALGORITHM_GATE_FAILED`, sole stated reason P0 coverage.
- P0 terminal deltas relative to B0: `[3.4,0.2,3.6,1.6,2.5,-1.0,4.2,-0.5,0.0,-2.0]`. P3 terminal deltas: `[0.0,1.2,0.8,1.2,4.4,-0.4,7.2,1.8,1.2,3.8,0.4,0.2,9.0,-2.6,-2.6,2.6,3.0,0.6,4.4,-3.2]`.
- Immutable C015 comparison at the same 10ep stage/protocol/seed: C037-minus-C015 terminal P0 `[0.0,0.2,0.4,0.6,-0.2,-0.7,-1.6,-0.7,-0.4,0.0]`; P3 `[-2.6,-1.2,-0.6,-0.8,-0.8,-0.6,0.6,0.2,2.0,0.2,-0.8,-0.2,0.2,-0.6,-0.2,1.2,0.0,-0.6,-0.6,-0.6]`. Five P0 and thirteen P3 tasks worsened.
- `mechanism_diagnostics/diag_counts.json`: only P0 `apg=357,lebt=10,pgq=19,pgq_eval=55`, P3 `apg=717,lebt=20,pgq=39,pgq_eval=210`. It does not contain C037 curvature counters; activation is unverified.
- `per_seed/{P0,P3}/seed0/{acc_tag_matrix,b0_acc_tag_matrix,metrics,b0_metrics,run_manifest}.json` are the authoritative raw matrices and identity records. `source_snapshot/src/approach/bicyc_lebt.py` shows the actual C037 curvature optimizer hook; no such change is inherited into C038's C015 base.

## E02 — C015 parent and long-horizon evidence

- Snapshot archive: `<snapshot>/knowledge_archive/C015.md`.
- C015 code: `7dfec3241f237c271ae61f773497d01d52c36b6f`; immutable 10ep evidence commit `9eb9dcb0cda0` (full SHA not supplied by task index; commit abbreviation is the evidence lookup reference, not a fabricated full SHA).
- `research/h6_autoresearch/candidates/C015/10ep/result.json` at that evidence commit: P0 `+1.44/+0.469095238095/+1.73`, coverage 8/10; P3 `+1.94/+0.909362393068/+0.74`, coverage 16/20; `STAGE_PASSED` under `v3_strict` seed0.
- C015 30ep reported in snapshot archive: P0 `+0.020/+0.2681865079/-0.430`, coverage 5/10; P3 `+1.350/+0.3458424192/+0.280`, coverage 13/20. P0 terminal deltas `[1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5]`.
- C015 raw covariance trace growth: P0 `273.6->605.2`, P3 `325.8->1984.6`, with falling old SNR. This is an observed diagnostic trajectory, not evidence that scalar covariance is the causal bottleneck; C016's active scalar gauge worsened coverage.

## E03 — C026 mean closure

- Snapshot: `<snapshot>/knowledge_archive/C026.md`; candidate `e17aab53bcdf5b41f554ab1d110deca33378c1b9`; evidence commit `3c19bfcefafc` (abbreviated as indexed).
- 10ep P0 `+0.540/-0.0178/+1.230`, coverage 6/10; P3 `+0.430/+0.057/+1.770`, coverage 9/20. Replacing QMC nonlinear mean with `A(mu)` is rejected; bundle lacks per-class Jensen-norm records, so residual magnitude is unverified.

## E04 — C016 scalar covariance gauge

- Snapshot: `<snapshot>/knowledge_archive/C016.md`; candidate `1bb0b11cc14f75e7fe03ae6ace0679b1cccb4a23`.
- 10ep P0 coverage 7/10, P3 12/20 despite all six positive deltas. `cov_gauge_applied_count=n_old`, non-unit scales, zero clipping from task5; scalar covariance gauge was active but harmful for coverage. Do not repeat it.

## E05 — C021 local-Jacobian covariance replacement

- Snapshot: `<snapshot>/knowledge_archive/C021.md`; candidate `968a0f5edbf3c52bb428c5e6746280d3880197a1`.
- 10ep P0 `+0.380/-0.260504/-5.55`, coverage 5/10; P3 `+0.400/+0.172290/-6.78`, coverage 10/20. Early tasks were damaged while newest tasks could improve. Do not replace mapped QMC covariance with a local tangent surrogate.

## E06 — C028, C031, C032, C033 related state/post-hoc mechanisms

- C028 `<snapshot>/knowledge_archive/C028.md`, candidate `3847c595e032c198d013200038b9063b2bf1dfbc`, evidence `d6221c7178002250af8afe126fd100c7c189ecd5`: P3 `d_A_last=-1.940,d_A_inc=-1.754930,d_F_last=-11.560`, coverage 8/20; early tasks 0/9/10 lost 17.8/15.0/13.8 points, newest 18/19 improved. Frozen-D inverse projection and generic-only activation evidence are not to be repeated.
- C031 `<snapshot>/knowledge_archive/C031.md`, candidate `671664cc791eddff391b555152c2a9d694346cf0`, evidence `e94a878f1a9e6a7c121b0d5cff7266b5f8e4c503`: all six positive but P3 coverage 13/20; 13 P3 terminal tasks worse than C015. Generic-only records do not verify accepted margin residual.
- C032 `<snapshot>/knowledge_archive/C032.md`, candidate `bfb30903025057e1a1683ecf45e2d8ba07811b37`, evidence `7e725366c4bda290384acc2cfe0e8f87198a75b1`: all six positive but P0 7/10,P3 15/20; do not inherit its pre-onset raw-covariance synchronization.
- C033 `<snapshot>/knowledge_archive/C033.md`, candidate `696e31158e54846dc65f31251bd2b582de1203c1`: P0 coverage 8/10, P3 14/20; P3 F_last and newest task worsened. Do not repeat centre-Jacobian C_slow transport.

## E07 — Core memory and research constraints

- `<snapshot>/RESEARCH_CONSTITUTION.md`: P0/P3, seed policy, H6-only and protected evidence rules.
- `<snapshot>/H6_CURRENT_ARCHITECTURE.md`: H6-AR is QMC-GC + discriminative LEBT + APG; actual source must supersede this summary.
- `<snapshot>/RESEARCH_KNOWLEDGE.md`: curated verified observations and do-not-repeat list. Some archive fields are truncated one-character lines; such fragments were not used as evidence.
- `<snapshot>/CANDIDATE_HISTORY.md`: candidate direction/verdict index.
- `<snapshot>/directions/C_TRANSPORT.md`: non-binding composition-aware closure clue and transport failure notes.
- `<snapshot>/directions/LONG_HORIZON_BRIEF.md`: required mechanism-linked long-horizon observable, selected here as residual correction/trace trajectory and oldest-half terminal tail.

## E08 — Current source call chain and state facts

All paths are under the assigned worktree:

- `src/approach/pgq_state.py:311-427`: `QuadratureState` owns fixed `Z`; `cloud_from_gaussian` uses `X=mu+Z L^T`; `map_class` computes `Y=A_g(X)` under `torch.no_grad()` and returns Y/meta. `record_task` appends JSONL.
- `src/approach/bicyc_lebt.py:639-668`: dispatch selects `_adapt_unrouted_quadrature` pre-onset and `_adapt_routed` post-onset.
- `src/approach/bicyc_lebt.py:712-856`: raw adapter trained using `F.mse_loss(adapter(z_old),z_new)` on current training data; old class mapping at `827-840`; no pre-onset `covs_raw` write.
- `src/approach/bicyc_lebt.py:1226-1629`: routed adapter/A_g training, mapping at `1496-1512`; `means/covs` from Y mean/covariance and `covs_raw[c]=cov_raw_new` at `1547-1552`.
- `src/approach/lebt_controller.py:437-446`: deployed routed map `x+(net(x)-x)@P`.
- `src/approach/lebt_controller.py:779-1184`: build consumes stored means/covs_raw and constructs `C_slow/U_old/U_new/P_A/P_D/M_A/M_D`.
- `src/approach/bicyc.py:339-365`: adapter/prototype lifecycle and `covs_inverted` computation; `681-714` official normalized-Mahalanobis evaluation; `673-676` fresh SGD/momentum=0.9.
- `src/approach/bicyc.py:371-498`: final adapter warm start/training pairs and current backbone training.
- `src/approach/glia61/config.py:349-369`: current H6-AR fields: whitened-centre Fisher, QMC-GC, separability APG and APG support refresh.
- `src/approach/bicyc_lebt_apg.py:192-210,250-322`: QMC construction and real support-prior diagnostics.
- `fsccl74/run_h6_reset.py:81-101,290-345,404-448`: H6-AR env, `patch_eval_official`, QMC diagnostic paths, official invocation with `--normalize`.
- `tools/autoresearch/h6_rules.py:95-141,151-187`: canonical per-seed metrics, signed deltas and coverage recomputation; `tools/autoresearch/stage_config.json:46-48,161,340-374` frozen identity and v3_strict gates. Protected files were read only.

## E09 — Mathematical independent check

A standalone standard-library numerical check (no project import/file write) verified that for residual energies `[0.25,0.50,0.75]`, the trace-preserving gain rule gives weights `[0.6923076923,0.9230769231,1.1538461538]` and `sum(w*v)=1.5=sum(v)`; uniform and zero-energy inputs give unit/no-op behavior. This verifies algebra only, not experimental benefit.

## Evidence limitations

C037's curvature activation is not auditable from retained generic counters; no 30ep/200ep C037 result exists. No immutable raw residual against the new-backbone target was retained for C015/C037, so the hypothesis that this residual is a useful correction is unverified. RACE therefore mandates real per-class mechanism JSONL counters and does not claim residual reduction from QMC skew/kurtosis or generic counters. Causal benefit, 30ep/200ep behavior and seed1 robustness are unknown until Controller experiments.
