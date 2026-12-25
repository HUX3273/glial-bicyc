# C037 Research Evidence Index

This file records provenance and verification anchors without duplicating full reports or matrices. Worktree abbreviation `WT` means:

`D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C037_01_46477bec_g1`

Snapshot abbreviation `MS` means:

`D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_e258fd7705c95400`

## E00 — Task identity, hashes, and clean baseline

- Task context: `D:/Desktop/H6 generalization/_ctx_evolve_C037_01_46477bec.json`.
- Candidate/generation: C037, generation 1; base SHA `5a214ae103179c2aa5ce665f33c4144210aedd44`.
- Charter: `D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`; verified SHA256 `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`.
- Protocol: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md`; verified SHA256 `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`.
- Memory manifest: `MS/manifest.json`; all 44 listed files passed streaming SHA256 verification. All four `task.memory_hashes` entries matched. `candidate.history_ref` resolves to an existing file inside this snapshot.
- `git rev-parse HEAD` equals the required base; `git status --short` was empty before research writes. `git log` shows base is C015 plus harness-only synchronization; `git diff --stat 7dfec3241f23..5a214ae10317` lists only `tools/autoresearch/*`, so algorithm source identity is the C015 parent.
- These checks establish source/evidence identity, not algorithmic validity.

## E01 — C036 immutable 30ep outcome

- Candidate code: `aec5e32e504e472c80e3c633ff8b5dc28303d068`.
- Evidence commit: `2952f13c1781a45ee49860056b5ef8cf67695a21`.
- Bundle root: `research/h6_autoresearch/candidates/C036/30ep/`.
- Key files: `report.md`, `result.json`, `mechanism_diagnostics/diag_counts.json`, `per_seed/{P0,P3}/seed0/{acc_tag_matrix.json,b0_acc_tag_matrix.json,metrics.json,run_manifest.json}`.
- Direct observations from `result.json`:
  - P0: candidate `A_last=34.120`, `A_inc=47.0159087302`, `F_last=9.560`; signed deltas `+0.020/+0.2681865079/-0.430`; coverage 5/10.
  - P3: candidate `A_last=21.490`, `A_inc=35.3008050408`, `F_last=10.920`; signed deltas `+1.350/+0.3458424192/+0.280`; coverage 13/20.
  - Gate: `ALGORITHM_GATE_FAILED`, v3_strict, seed0 only.
  - P0 terminal deltas: `[1.7,-0.8,1.4,-1.7,0.6,-1.2,-2.2,2.7,0.2,-0.5]`.
  - P3 terminal deltas: `[1.0,-3.4,-4.0,-0.2,-2.0,-1.6,2.4,-1.8,2.4,5.2,0.0,0.4,-0.6,5.8,3.6,0.2,8.2,3.2,5.6,2.6]`.
- `diag_counts.json`: P0 `apg=948,lebt=10,pgq=19,pgq_eval=55`; P3 `apg=1898,lebt=20,pgq=39,pgq_eval=210`. No C036-specific gauge field is preserved.
- Source snapshot: `source_snapshot/src/approach/bicyc_lebt.py`, functions `_c036_build_readout_cov` and `_evaluate_raw_gate`. It computes `g=tr(covs_inverted@covs)/D`, clamps it to `[0.25,4]`, and uses `covs_inverted_readout=covs_inverted/g` only in evaluation. Stored moments and training are untouched.

## E02 — C036 is prediction-inert relative to C015

- C015 30ep evidence commit: `f1c52725e45c6ede055e6f9ca15c93981cf1caee`.
- C036 10ep evidence commit: `e140d6b950795ecdda6830a9ac367e713f473f46`.
- C015 10ep evidence commit: `9eb9dcb0cda05a874e3d034e1c8fa0d62366c7bd`.
- Read-only `git diff --quiet` comparisons returned exit code 0 for all four pairs:
  - C036 vs C015, 30ep P0 and P3 `acc_tag_matrix.json`;
  - C036 vs C015, 10ep P0 and P3 `acc_tag_matrix.json`.
- Therefore every archived task accuracy is identical at both stages and protocols. This is stronger than matching aggregate metrics: the gauge changed no measured prediction outcomes.
- C036 10ep `report.md` shows the same passing parent values: P0 `+1.440/+0.469095/+1.730`, 8/10; P3 `+1.940/+0.909362/+0.740`, 16/20.
- Scientific boundary: the deployed gauge is insufficient/inert. The underlying question of whether self-distance miscalibration causes retention loss is not causally answered because there was no measured intervention effect.

## E03 — C015 parent failure and active APG evidence

- Archive: `MS/knowledge_archive/C015.md`, especially its 30ep increment.
- Direct reported observations: C015 passed 10ep at P0 8/10 and P3 16/20, then produced the same 30ep metrics/coverage as C036 above.
- APG was active, not an empty hook: all 9 P0 and 19 P3 post-task-0 boundaries installed support; non-unit P_old weights and substantial free-gain contraction were recorded.
- Reported association: old-class covariance trace and old-SNR trajectories worsened across hops. Because the normalized readout is scalar-scale invariant and the evidence is observational, this does not uniquely identify covariance as the root cause.
- C015 per-task terminal losses are broad rather than confined to the newest task, motivating age-indexed evaluation for C037.

## E04 — C020 cosine-gated momentum carry

- Archive: `MS/knowledge_archive/C020.md`.
- Candidate SHA: `1ab247e5d0069ed1f376a0cc2827978831476437`; 10ep evidence commit `af1a40240afc` as indexed there and in `MS/CANDIDATE_HISTORY.md`.
- Observed: all six 10ep aggregates positive but P0 coverage 7/10 and P3 15/20; strict Gate failed.
- Distinction for C037: C020 transported direction-conditioned momentum. C037 exports only gradient second moments and resets momentum every boundary.

## E05 — C025 support-projected momentum and C005 prior

- Archive: `MS/knowledge_archive/C025.md`.
- Candidate SHA: `b9678c46573e6a572f5d1bfbaf1c94dea37386dc`; 10ep evidence commit `07c23c4c78bc` as indexed in history.
- Observed: P0 coverage 6/10 and P3 14/20 despite positive aggregates, below C015's passing screen.
- C005 is documented in `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md` §4 and `MS/CANDIDATE_HISTORY.md`: unconditional momentum carry was active but failed 30ep P0 coverage at 4/10.
- These entries reject the tested full/gated/projected direction-carry designs, not the independent second-moment state proposed here.

## E06 — C030 A-objective normalization failure

- Archive: `MS/knowledge_archive/C030.md`.
- Candidate SHA: `7d9ef798277c4729b0b18de872586c9aae8400e0`; evidence commit `65e14b3d015de39de6c081cf659a587958e33f57`.
- Observed: 10ep P0 coverage 6/10; P3 `d_F_last=-0.630` and coverage 14/20. P3 diagonal acquisition improved while the oldest ten terminal tasks lost accuracy on average.
- Distinction for C037: no loss denominator or global learning-rate dose changes. Uniform-energy tensors exactly preserve parent SGD, and coordinate amplification is bounded by two.

## E07 — Assigned direction and long-horizon measurement requirements

- Direction brief: `MS/directions/A_A_MAP.md` (non-binding clue A).
- Reported forensic measurements: 30ep A optimizer steps per boundary 255 on P0 versus 120 on P3; boundaries 9 versus 19; total A steps approximately 2295 versus 2280. The brief proposes reset/composition dynamics as a candidate cause, not a verified conclusion.
- Long-horizon brief: `MS/directions/LONG_HORIZON_BRIEF.md`. It requires a concrete mechanism-linked prediction. C037 therefore uses age-indexed terminal accuracy, especially oldest-half terminal deltas, plus raw carried-state/gain trajectories.
- C037 follows the broad assigned A-map clue but replaces the previously failed momentum-state object with direction-free curvature state.

## E08 — Current source call chain, state, gradients, and evaluation

All paths below are relative to `WT` at base `5a214ae103179c2aa5ce665f33c4144210aedd44`.

- `fsccl74/run_h6_reset.py:345,404-448`: `H6-AR` uses QMC-GC diagnostics and `approach="bicyc_lebt_apg"`; APG JSONL is `diag/apg_s<seed>.jsonl`.
- `src/approach/bicyc_lebt_apg.py:58-93,169-210`: fused LEBT/APG approach and `candidate_h6_config` construction; `_apg_emit` is available through inheritance.
- `src/approach/bicyc_lebt.py:639-668`: `adapt_distributions` selects `_adapt_unrouted_quadrature` before LEBT onset and `_adapt_routed` afterward.
- `src/approach/bicyc_lebt.py:712-856,1226-1629`: both adaptation routes construct a fresh adapter and call `get_adapter_optimizer`; both warm start from `adapter_module`, use current-task `z_old/z_new` under `no_grad`, backpropagate through `A_g`, clip adapter gradients to norm 1, and call `optimizer.step()` followed by scheduler epoch steps.
- `src/approach/bicyc.py:261-266`: adapter parameterization is `Linear(S,32S)->GELU->Linear(32S,S)`; for S=64 the parameter shapes used in the contract follow directly.
- `src/approach/bicyc.py:339-365`: training order is backbone → adaptation → new distributions → inverse covariance construction.
- `src/approach/bicyc.py:673-676`: parent adapter optimizer is SGD `lr=self.lr_adapter`, `weight_decay=5e-4`, `momentum=0.9`; scheduler is `MultiStepLR(milestones=(30,60,90),gamma=0.1)`.
- `src/approach/bicyc.py:302-335` and `bicyc_lebt.py:1339-1448`: `z_new/z_old` targets are detached where specified; only the optimizer update changes under C037. Existing autograd and clipping remain intact.
- `src/approach/pgq_state.py:388-427`: QMC-GC regenerates the same deterministic cloud from stored Gaussian moments and applies `A_g` under `no_grad`; this is downstream of the optimizer and remains unchanged.
- `src/main_incremental.py:284-327`: canonical task loop calls `appr.train`, then `appr.eval` for every seen task and writes `acc_tag`.
- `src/official_metrics.py:10-50`: canonical A_last/A_inc/F_last are recomputed from the raw matrix. No change is authorized.
- `src/approach/bicyc_lebt_apg.py:324-417`: evaluation telemetry runs after the primary evaluation; C037 does not modify this path.

## E09 — Strict Gate and diagnostics constraints

- Task gates in `_ctx_evolve_C037_01_46477bec.json`: 10ep/30ep seed0 require all six signed deltas strictly positive and P0≥8/10, P3≥16/20. 200ep uses seeds 0/1, all six two-seed mean deltas strictly positive, and per-seed coverage thresholds.
- `WT/tools/autoresearch/stage_config.json` and `h6_rules.py:151-207,358-445` independently confirm these rules and the coverage formula from raw terminal rows.
- `WT/tools/autoresearch/remote_runner.py:162-174`: archived `diag_counts` contains only line counts for `pgq`, `pgq_eval`, `lebt`, and `apg` JSONL files.
- `WT/tools/autoresearch/h6_rules.py:668-705`: mechanism evidence checks declared generic counters but cannot replace raw mechanism attribution.
- Consequently C037 declares real generic activation counters in the card and requires candidate-specific `c037_curvature_*` fields in the APG JSONL and outer verification evidence. No protected harness change is proposed. The lack of archived raw C036 gauge records is a known evidence limitation, not a reason to infer activation from generic counts.

## E10 — Research-memory provenance and relevant gaps

- Layer 1 files read and hash-verified: `MS/RESEARCH_CONSTITUTION.md`, `MS/H6_CURRENT_ARCHITECTURE.md`, `MS/RESEARCH_KNOWLEDGE.md`, `MS/CANDIDATE_HISTORY.md`.
- Layer 2 files used: `MS/knowledge_archive/{C036,C035,C015,C010,C020,C025,C030,C034}.md`, plus the two direction briefs. Historical Worker explanations were treated as attributed hypotheses and checked against raw C036/C015 matrices and current source where design-critical.
- **Non-blocking gap 1:** C036's raw `g` distribution and clamp counts are absent from the immutable bundle. The exact reason for zero prediction changes (disabled path, common scale, or no flipped argmin) cannot be distinguished from retained evidence. Byte-identical predictions remain a verified fact.
- **Non-blocking gap 2:** no historical measurement establishes the anisotropy or persistence of A-map gradient second moments. C037 therefore treats non-unit `q` as an activation requirement and does not assume the effect exists.
- No missing definition blocks implementation: the candidate supplies its own state, formulas, lifecycle, diagnostics, and boundary rules.

## E11 — Independent mathematical check

A standard-library-only scalar check (no project import, test, training, or file write) verified:

- uniform and zero second moments give `q=1`;
- 1000 randomized magnitude cases plus zero keep `0<q≤2`;
- `v̂=[1,4]` gives `[1.2251482248098486,0.8830368808777233]`;
- after one EMA update, bias-corrected `v̂=g²` exactly.

This validates arithmetic properties only. It is not experimental evidence of retention or Gate success.
