# C129 MGBR — research evidence and startup read manifest

## 1. Startup Read Manifest (this session, read-only)

| Path / ref | Kind | Used for | Complete |
|---|---|---|---|
| CLI `session_agent.py list --root glial-bicyc` (task `evolve_C129_01_a9a7d379`) | task contract | gates, output_schema, variant_candidates/worktrees, postmortem, memory_freshness (snapshot `ms_2e123fde1f0da0d0`, frontier sha `c239ffb1…`), research_frontier, in_progress_research_intents | yes |
| `autoresearch-lifecycle/memory_snapshots/ms_2e123fde1f0da0d0/RESEARCH_CONSTITUTION.md` | constraints | immutable constraints (P0/P3, seeds, gates owned by Controller, no task-id dependence) | yes |
| `…/H6_CURRENT_ARCHITECTURE.md` | source navigation | entry points, mechanism modules, pitfalls | yes |
| `…/RESEARCH_KNOWLEDGE.md` | curated memory (frontier + findings) | historical facts, do-not-repeat, open questions | yes |
| `…/CANDIDATE_HISTORY.md` | index | status of C001–C130 | yes (table) |
| `…/candidate_history.json` | index | C121–C130 stage summaries (verdicts, coverage, deltas) | yes |
| `…/mechanism_fingerprints.json` | historical hypotheses | keyword search (readout/covariance/scale/trace/anchor) over C001–C128 | partial (scripted search) |
| `…/directions/A_A_MAP.md` | direction hint (binding false) | checked; not followed | yes |
| `autoresearch-lifecycle/memory/knowledge_archive/C126.md` | history | 200ep newborn-collapse forensics, C126 NPCT failure, stored-covariance condition numbers, 10ep gate calibration lesson | yes |
| `…/knowledge_archive/C085.md` | history | GBLS (trace gauge inside LEBT statistics) hypothesis/status | yes |
| `…/knowledge_archive/C127.md`, `reports/C127.md` | history | sibling failure: GUARD_FAILED, empty-op diagnosis, 10ep metrics equal to C122 | yes |
| `reports/C123.md` | history | C123 OCT (off-support contraction) 10ep metrics and GUARD_FAILED | head |
| `reports/{C045,C046,C057,C064,C082,C085,C083,C111,C113}.md` | history | stage deltas/coverage of the closest prior mechanisms | extracted summaries |
| `autoresearch-lifecycle/validation/{C008,C074,C101,C113,C120,C121,C122,C128}/200ep/result.json` | raw evidence | 200ep verdicts, coverage, deltas, tail statistics | yes (fields) |
| `…/validation/C128/{30ep,10ep}/result.json` | raw evidence | 30ep/10ep verdicts + srdh/avp telemetry | yes (fields) |
| evidence commit `8f2236bf7d0cf5bd6019169e24256aaa620c59a3` (C128 200ep): `report.md`, `result.json`, `mechanism_diagnostics/diag_counts.json`, `per_seed/{P0,P3}/seed{0,1}/{acc_tag_matrix,b0_acc_tag_matrix}.json` | raw evidence | per-task D/I/R profile, srdh/avp telemetry, 200ep failure signature | yes |
| evidence commit `d2f60be65` (C128 30ep), `3c15c6d89` (C128 10ep): `diag_counts.json`, `acc_tag_matrix.json` | raw evidence | 10ep/30ep per-task diagonal profile and telemetry | yes |
| evidence commit `96f11c833093464215c52af232fcca57f171b92f` (C127 10ep): `diag_counts.json`, `source_snapshot/src/approach/{bicyc_lebt.py,glia61/config.py,h6_invariant_ops.py,h6_c127_r2v.py}` | raw evidence | empty-op root cause of C127 | yes (relevant parts) |
| evidence commit `7f08d218e` (C074 200ep), `62b0c696d` (C101 200ep): `diag_counts.json` | raw evidence | 200ep telemetry of earlier lineage | yes |
| commits `443217c7f` (C128), `4befe30fe` (C122), `d28ebcdc` (C127), `98630fa47` (C120), `1777e158c` (base) | source | C128 diff, C122 port, base tree | yes (diffs) |
| worktree `…_g1` source: `src/approach/bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc.py`, `h6_c074_ttfc.py`, `h6_invariant_ops.py` (angular SCC, hooks), `lebt_controller.py` (transport/mask build/wrap), `pgq_state.py` (map_class), `glia61/config.py`, `ar_policy.py`, `criterions/ce.py`, `fsccl74/run_h6_reset.py`, `src/main_incremental.py` | source | deployed eval path, routed anchor, CE saturation, config | relevant parts |
| `tools/autoresearch/{h6_guard.py,h6_rules.py,remote_runner.py}` | harness (read-only) | mechanism_evidence guard contract, diag_counts aggregation (max over records) | relevant parts |

Missing / not read: raw server-side `apg_s*.jsonl` / `lebt_s*.jsonl` (not
included in evidence bundles); direction briefs B–F; knowledge_archive for
candidates other than C126/C127/C085/C123 (fingerprint search only);
`task.memory_live_path` was not opened separately — `memory_freshness` reports
`stale: false` and the snapshot frontier hash equals the live hash
`c239ffb1f94eb91181bc76e87b224323db74136e56c0d8291d968ee7ca651aa8`.

## 2. Source facts (base `1777e158c`)

1. `fsccl74/run_h6_reset.py:patch_eval_official()` replaces
   `bicyc_lebt.Appr.eval`; when `lebt_active` is true the deployed evaluation
   calls `super(bicyc_lebt.Appr, self).eval` -> `bicyc.Appr.eval`
   (L2-normalised Mahalanobis, C074 TTFC two-view averaging when
   `use_two_view_flip_consistent_readout` is on, which H6-AR sets True).
   `bicyc_lebt.Appr._evaluate_raw_gate` is therefore not executed by the
   official runner (C127's hook sat there: `r2v_active` absent from
   `diag_counts`, 10ep metrics bit-identical to C122).
2. `bicyc_lebt.Appr._distill_routed` builds `D_g = ctl.wrap(distiller, "D")`
   with `LEBTSpectralTransport.forward(x) = x + (net(x) - x) @ P_D`
   (`lebt_controller.py:433-448`); `P_D = (U_old * M_D) @ U_old^T`,
   `M_D = floor_D + (1-floor_D)*core + bridge_D*bridge`, `floor_D=0.15`,
   `bridge_D=0.55` (`lebt_controller.py:1017-1031`); input Jacobian
   `(I - P_D) + J_D P_D`.
3. `L_new2old = F.mse_loss(z_old_hat, z_old)` with `lambda_bi = 2.95`
   (`FROZEN_H6_EFF`), `lambda_cycle = 2.0`, `lambda_pair = 0.05` (runner argv);
   only `L_new2old` carries KD gradient into the backbone (`L_old2new` and the
   cycles have detached targets; the angular SCC term carries a small
   cosine-profile gradient).
4. Pre-LEBT (t < 5) uses the official `bicyc.Appr.distill_bidirectional`
   (free MLP distiller, no spectral bypass).
5. `criterions/ce.py`: `CE(nb_classes, S)` = `nn.Linear(S, local_C)` trained
   with cross-entropy on the current task only; `train_backbone` optimises
   `model + criterion + distiller + adapter` with SGD `lr = 0.01` (t > 0),
   momentum 0.9, MultiStepLR at 0.3/0.6/0.9 of `nepochs`.
6. `loss_ac(features, beta=1.0)` clamps the Cholesky diagonal at `beta = 1.0`
   (`bicyc.py:32-38`).

## 3. Raw 200ep failure evidence (C128 `443217c7f49f`)

- Gate: ALGORITHM_GATE_FAILED; deltas P0 +0.285/+1.081/+0.830, P3
  +0.790/+0.487/+4.175; coverage P0 [6, 5]/10, P3 [10, 11]/20; research asset
  `RESEARCH_ASSET_RETENTION` (mean_R P0 +1.03, P3 +8.05; mean_I P0 -0.745,
  P3 -7.26; TailI P0 -4.05, P3 -14.38; TailCoverage P0 0.0, P3 0.25).
- Per-task diagonal deltas `I_t` (computed from `acc_tag_matrix.json` vs
  `b0_acc_tag_matrix.json`):
  - P0 s0: +0.1, +2.5, +1.1, +1.9, +2.3, -0.4, -3.6, -3.3, -4.5, -3.3.
  - P0 s1: 0.0, +2.2, +2.5, +3.0, +1.1, -1.6, -1.7, -5.5, -5.7, -2.0.
  - P3 s0: +0.6, +0.8, -4.4, +0.8, +1.8, -2.0, -5.0, +1.8, -5.6, -5.4, -3.2,
    -5.4, -8.4, -8.8, -9.6, -14.0, -12.6, -11.8, -18.4, -13.0.
  - P3 s1: -0.2, +1.0, +3.0, -0.8, 0.0, -6.0, -8.0, -3.6, -4.2, -12.2, -6.6,
    -12.2, -13.0, -12.6, -10.0, -12.6, -18.0, -15.4, -22.4, -14.8.
- Same candidate at 30ep P3 s0 `I_t` late tasks: +3.0 (t14), +6.0, +6.4, +1.0,
  +7.4, +3.2 (t19); 10ep P3 s0 late tasks mixed positive. The collapse is a
  200ep phenomenon.
- C128 SRDH telemetry (200ep): `srdh_ema_mean_delta` max-task 4.27 (P0) /
  16.38 (P3) vs `srdh_ref` 2.74 / 3.24 -> dose ~0.80 (P0) / ~0.44 (P3); at
  30ep `srdh_ema_mean` 13.9 / 61.8 vs ref 4.38 / 4.71 -> dose ~0.56 / ~0.28
  (i.e. SRDH was *more* active at 30ep than at 200ep, yet 30ep was healthy).
- C122 (AVP) 200ep for comparison: coverage P0 [6, 6], P3 [8, 11]; deltas P0
  +1.020/+0.235/+1.175, P3 +0.030/-0.430/+3.920.

## 4. Historical candidate outcomes (closest mechanisms)

- C045 (bypass-detached D gradient, all times): 10ep P0 9/10, P3 14/20, P3
  d_F_last -1.00 -> ALGORITHM_GATE_FAILED.
- C083 (DSR, release bypass on current-task subspace Q, all times): 10ep P0
  8/10, P3 13/20 -> failed.
- C064 (KD ramp 0.5 -> 1.0 within task): 10ep P0 6/10, P3 15/20 -> failed.
- C128 (SRDH, scale-referenced KD dose): 10ep pass (P0 8/10, P3 16/20), 30ep
  Channel-B pass (P0 10/10, P3 13/20), 200ep fail (see above).
- C122 (AVP): 10ep formal pass (10/10, 16/20), 30ep Channel-B pass (9/10,
  12/20), 200ep fail.
- C057 (horizon-relative adapter schedule): 10ep P0 5/10, P3 8/20 -> failed.
- C046 (eval-only per-class precision trace equalisation): 10ep P0 6/10,
  P3 16/20 -> failed.
- C082/C085 (GBLS trace gauge inside LEBT statistics): 10ep pass (8/10, 16/20),
  30ep fail (7/10, 14/20).

## 5. Novelty statement

C129's intervention object is the *identity-bypass Jacobian* `(I - P_D)` of the
routed D map, and its activation signal is the task's own *mastery-integrated*
training time `D` from the CE loss.  No prior candidate gates a stability
mechanism on CE mastery; C045/C083 act on the same Jacobian at all times and
fail the 10ep screen; C128 scales the anchor loss value by a feature-scale
dose that is larger at 30ep than at 200ep; C064 uses the opposite temporal
profile with an epoch fraction.  The mechanism is an exact no-op while
`D <= 8` mastery-epochs (the 10ep regime) and releases only after a long
post-saturation horizon (the 200ep regime).
