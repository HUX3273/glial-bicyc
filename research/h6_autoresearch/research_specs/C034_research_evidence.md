# C034 Research Evidence Index

Scope: read-only evidence used for the C033 postmortem and C034 TCP-APG design. Snapshot ID `ms_d17d86f78c8699b5`; source worktree HEAD `ed63fae6a767fac3e65b35af2155961e6e819f52`. “Observed” below means directly checked in an immutable artifact or current source. Attributed historical interpretations are labeled as such.

## E01 — Task, protocol and memory identity

- Task context: `D:/Desktop/H6 generalization/_ctx_evolve_C034_01_02c296e8.json`.
- Charter: `D:/Desktop/H6 generalization/h6-worker-gate/subagent_charter.md`; expected/observed SHA256 `8db8ff0bb7ba8b9e5ccc2f9716165137b55f4a52e57948156bb3e1394ddc2974`.
- Protocol: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/protocol/executor_protocol.md`; expected/observed SHA256 `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`.
- Snapshot root: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_d17d86f78c8699b5`; manifest `manifest.json`. Streamed SHA256 verification checked 41/41 files, all four `memory_hashes` matched, and `candidate_history.json` existed.
- Worktree: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C034_01_02c296e8_g1`; `git rev-parse HEAD` returned the declared base SHA and `git status --short` was empty before delivery. `git log`/`git diff` showed that the base differs from C015 only in `tools/autoresearch` harness files, not `src/approach`.
- Layer-1 files read from this snapshot: `RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md`, `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`.

## E02 — C033 immutable 10ep result and activation limitation

- Candidate code SHA: `696e31158e54846dc65f31251bd2b582de1203c1`; evidence commit: `673811d25f105a3d5e12ce5e8f1208c1ebc04845`; branch `autoresearch-evidence`; bundle root `research/h6_autoresearch/candidates/C033/10ep/`.
- `report.md` and task `stage_summary`: P0 A_last=19.020, A_inc=30.613, F_last=8.490; signed deltas `d_A_last=+1.490`, `d_A_inc=+0.518976190476188`, `d_F_last=+1.750`; coverage 8/10. P3 A_last=8.920, A_inc=21.852, F_last=12.450; signed deltas `+1.500`, `+0.9049097528718306`, `+0.33000000000000007`; coverage 14/20. Gate failed only on P3 coverage.
- `mechanism_diagnostics/diag_counts.json`: P0 `apg=348, lebt=10, pgq=19, pgq_eval=55`; P3 `apg=698, lebt=20, pgq=39, pgq_eval=210`. These establish generic file/module activity only.
- `per_seed/P3/seed0/run_manifest.json`: protocol P3, seed0, H6-AR, code/source/config identity matched; `acc_tag_sha256=979c1d72178fdf67bfaeadb87e25da189c58e995ff61bb4c14d4f02664a37438`; source manifest `5bdd168338659ca50fae55338de8f9d6dea87ea63519397b4e621c45ac547b48`.
- Bundle file listing contains no APG/LEBT candidate-specific JSONL and no C033 centre-Jacobian/C_slow counters. Therefore the run changed outcomes, but the intended transport's activation frequency and effect magnitude are **not verified** by this bundle.
- Snapshot `knowledge_archive/C033.md` contains the candidate design section but no stage postmortem increment. Metrics and task-level observations were consequently taken from the immutable evidence above rather than inferred from that design-only archive.

## E03 — C033 P3 raw terminal task analysis

Artifacts at evidence commit `673811d25f105a3d5e12ce5e8f1208c1ebc04845`:

- `per_seed/P3/seed0/acc_tag_matrix.json` (candidate), final row index 19.
- `per_seed/P3/seed0/b0_acc_tag_matrix.json` (matched B0), final row index 19.
- Parent comparator from E04 C015 evidence, final row index 19.

Observed candidate-minus-B0 terminal vector, in task order 0…19 (percentage points):

`[+2.6, +0.6, +0.8, +1.6, +5.8, 0.0, +5.6, +1.8, -0.6, +1.4, +1.0, -0.2, +9.2, -1.6, -3.2, +2.4, +3.0, -0.2, +3.8, -3.8]`.

Negative tasks are `{8,11,13,14,17,19}`, hence 14/20 coverage; task 5 ties and counts as covered under the Gate definition. Observed C033-minus-C015 terminal vector:

`[0.0, -1.8, -0.6, -0.4, +0.6, -0.2, -1.0, +0.2, +0.2, -2.2, -0.2, -0.6, +0.4, +0.4, -0.8, +1.0, 0.0, -1.4, -1.2, -1.2]`.

This supports broad/intermittent P3 terminal deterioration relative to C015, including newest-task loss `-1.2`; it does not identify gradient conflict as the cause. C034 uses this as a coverage-targeted observation, not causal proof.

## E04 — C015 parent short- and medium-horizon evidence

- Parent code SHA `7dfec3241f237c271ae61f773497d01d52c36b6f`; immutable 10ep evidence commit `9eb9dcb0cda05a874e3d034e1c8fa0d62366c7bd`; bundle root `research/h6_autoresearch/candidates/C015/10ep/`.
- Immutable `report.md`: P0 deltas `+1.440/+0.46909523809523535/+1.730`, coverage 8/10; P3 `+1.940/+0.9093623930678909/+0.740`, coverage 16/20. P3 candidate `acc_tag_sha256=6aebb298b9eb774c6a4a8f76d1fe1ed0067280dc67d77b2dad7648b7f993a757`.
- Snapshot `knowledge_archive/C015.md`, 30ep Worker postmortem (attributed historical report, not revalidated against a 30ep raw bundle in this round): P0 d_A_last `+0.020`, d_A_inc `+0.268187`, d_F_last `-0.430`, coverage 5/10; P3 `+1.350/+0.345842/+0.280`, coverage 13/20. APG support installation and non-degenerate weights were reported active. This establishes why no long-horizon claim may be inferred from C034 10ep.

## E05 — Adjacent APG/A-map designs and non-redundancy

All paths are under the validated snapshot `knowledge_archive/`:

- `C008.md`: reported 200ep failure; P0 A_last/A_inc `-1.475/-0.254`, P3 `-0.720/-0.893`, despite F_last gains. Do not repeat raw-displacement monotone exposure release.
- `C018.md`: APG K Jacobian transport was active at 10ep but P0 coverage fell to 7/10; all six aggregate changes versus C015 were slightly worse. C034 does not transport K.
- `C023.md`: exact K/P reset was active but coverage was P0 7/10, P3 14/20. C034 does not reset K/P.
- `C024.md`: current-class nullspace release from the extra P_old projector was active but coverage was P0 7/10, P3 14/20. C034 removes no class subspace and changes no P_old weight.
- `C029.md` and `C030.md`: A-map spherical objective and identity-risk normalization failed, often by trading acquisition against early-task retention. C034 changes neither A objective nor transport targets.
- `C013.md`, `C015.md`: support-confidence weighting history and dispatch lessons. C034 inherits C015 exactly and adds current-gradient measurements rather than another weighting.
- Snapshot directions `directions/E_APG.md` and `directions/LONG_HORIZON_BRIEF.md`: non-binding APG/A-map clue and the requirement for a task-age/APG long-horizon observable. C034 follows the clue with a different mathematical object.
- A snapshot-wide search found no prior applied PCGrad/per-sample transport-conflict candidate. Current source does contain a global flat-parameter conflict formula in the optional Stage-A diagnostic (`bicyc_apg.py:717-775`); it is not applied to training and may use diagnostic old validation images. C034 neither enables nor reuses that probe.

## E06 — Current APG forward/backward path (source baseline)

At base `ed63fae6a767fac3e65b35af2155961e6e819f52`:

- `fsccl74/run_h6_reset.py:397-448`: constructs `bicyc_lebt_apg`, H6 feature dimension 64, transport-aware APG and `apg_s<seed>.jsonl`; no new runner argument is needed.
- `src/approach/bicyc_apg.py:337-367`: `_current_operator()` obtains APG P. `bicyc_lebt_apg.py:566-593` applies inherited blend and C015 P_old calibration; C034 leaves this calculation unchanged.
- `bicyc_apg.py:385-435`: `_route_features`; `plastic` routes only features_cls and gives features_kd an identity view. `apg_geometry.py:325-346,412-422`: identity forward and `grad_output @ P.T` backward.
- `bicyc_apg.py:815-1102`: actual training loop; P is read before forward at lines 912-922, losses/backward at 924-979, clipping/SGD at 978-992, and APG state observes detached features after SGD at 1027-1033.
- `bicyc_lebt_apg.py:1-31`: explicit verified decomposition `g_backbone=P^T g_plastic+g_transport` for the transport-aware arm. This is the direct intervention point for Section 4 of the spec.

## E07 — Bidirectional loss and gradient boundaries

- `src/approach/bicyc.py:302-335`: official `distill_bidirectional(t, base_loss, features, distiller, adapter, images)` computes no_grad `z_old`, `D(z_new)` versus `z_old`, `A(z_old)` versus detached `z_new`, detached-inner cycles and optional pair preservation.
- `src/approach/bicyc_lebt.py:573-636`: dispatch between official and routed distillation; lambda handling is inherited.
- `bicyc_lebt.py:1024-1224`: `_distill_routed`; `D_g=ctl.wrap(distiller,"D")`, `A_g=ctl.wrap(adapter,"A")`; `z_old_hat=D_g(z_new)` carries the new-feature transport gradient, while the targets/cycle inner maps retain their explicit detach boundaries. The returned `kd` enters `base_loss+kd`.
- Consequently the custom dual-output node sees CE+AC through features_cls and the configured KD gradient through features_kd without altering classifier/distiller/adapter parameter gradients. C034 must not add a second autograd pass or modify these detach rules.

## E08 — LEBT/A-map/QMC state lifecycle (unchanged by C034)

- `src/approach/lebt_controller.py:779-1031`: `build(t,appr,trn_loader)` consumes stored `means/covs_raw`, creates U_old/U_new, updates `C_slow`, and writes P_A/P_D. These are detached persistent geometry states.
- `src/approach/bicyc_lebt.py:639-668`: adaptation dispatch; H6-AR QMC-GC chooses `_adapt_unrouted_quadrature` before LEBT onset and `_adapt_routed` afterward.
- `bicyc_lebt.py:1226-1630`: A_g adapter fitting and no_grad moment writes; QMC mapped clouds update means/covs and routed covs_raw. `src/approach/pgq_state.py:388-427`: QMC-GC regenerates a cloud, applies A_g under no_grad, estimates moments and discards the cloud.
- C034 adds no checkpoint state and does not modify any of these paths. Its only per-task state is a Python diagnostic ledger, reset and emitted as specified in the pseudocode.

## E09 — Canonical evaluation and strict Gate

- `fsccl74/run_h6_reset.py:81-102`: for LEBT-active H6, `patch_eval_official` bypasses the raw-gate readout and calls the official BiCyc eval; C034 does not change it.
- `src/approach/bicyc.py:680-714`: official normalized Mahalanobis readout uses stored means and `covs_inverted`; argmin distance produces TAG/TAW predictions.
- `run_h6_reset.py:104-119,460-462`: raw `acc_tag` matrix is retained and canonical metrics are computed through `src/official_metrics.py`; metric version in `tools/autoresearch/stage_config.json` is `bicyc-iclr2026-appx-a3.2-eq27-v1`.
- `tools/autoresearch/h6_rules.py:123-126`: signed deltas are candidate−B0 for A_last/A_inc and B0−candidate for F_last. `stage_config.json:349-375` and task gates: 10ep/30ep seed0 only, 200ep seeds0/1; all six deltas strictly positive; terminal coverage P0≥8/10 and P3≥16/20, with per-seed 200ep coverage. No Gate/evaluator file is in C034's implementation scope.

## E10 — C033 source delta reviewed for postmortem

Read-only diff `7dfec324…→696e311…` touched four algorithm files: `bicyc_lebt.py`, `glia61/config.py`, `h6_invariant_ops.py`, `lebt_controller.py` (233 insertions, 2 deletions). The C033 code formed centre Jacobians, estimated a QMC pushforward of persistent C_slow, committed `tau*T(C_slow)+(1-tau)*Sig_n`, and attempted to serialize C033 diagnostics through LEBT records. C034 starts from the C015 worktree, not this diff; it repeats no BOST code or configuration.

## Evidence gaps and limits

1. C033's immutable bundle lacks its intended transport counters; only outcome and generic module activity are observed.
2. No existing evidence measures the frequency or magnitude of per-sample plastic/transport conflict on real H6-AR batches. C034's counters are therefore part of the hypothesis test, not confirmation of the Failure Model.
3. C015 30ep and older candidate statements cited from knowledge archives are attributed historical postmortems; only C015/C033 10ep raw matrices were expanded in this round.
4. These gaps do not block implementation because the new operator, activation conditions, state boundaries and verification oracles are fully defined. They do block any claim that C033 failed because of gradient conflict or that C034 is already validated.
