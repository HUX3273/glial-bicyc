# C130 SCTW — research evidence and startup read manifest

## 1. Startup Read Manifest (this session, read-only)

| Path / ref | Kind | Used for | Complete |
|---|---|---|---|
| CLI `session_agent.py list --root glial-bicyc` (task `evolve_C129_01_a9a7d379`) | task contract | gates, output_schema, variant_candidates/worktrees, postmortem, memory_freshness (snapshot `ms_2e123fde1f0da0d0`, frontier sha `c239ffb1…`), research_frontier, in_progress_research_intents | yes |
| `autoresearch-lifecycle/memory_snapshots/ms_2e123fde1f0da0d0/RESEARCH_CONSTITUTION.md` | constraints | immutable constraints (P0/P3, seeds, gates owned by Controller, no task-id dependence) | yes |
| `…/H6_CURRENT_ARCHITECTURE.md` | source navigation | entry points, mechanism modules, pitfalls | yes |
| `…/RESEARCH_KNOWLEDGE.md` | curated memory | historical facts, do-not-repeat, open questions | yes |
| `…/CANDIDATE_HISTORY.md`, `…/candidate_history.json` | index | C001–C130 status and stage summaries | yes |
| `…/mechanism_fingerprints.json` | historical hypotheses | keyword search (readout/covariance/scale/trace) over C001–C128 | partial (scripted search) |
| `…/directions/A_A_MAP.md` | direction hint (binding false) | checked; not followed | yes |
| `autoresearch-lifecycle/memory/knowledge_archive/C126.md` | history | 200ep newborn-collapse forensics; stored-covariance condition numbers (newborn ~395 vs aged ~80); 10ep gate calibration lesson | yes |
| `…/knowledge_archive/C085.md` | history | GBLS (unit-trace gauge inside LEBT statistics) hypothesis/status | yes |
| `…/knowledge_archive/C127.md`, `reports/C127.md` | history | sibling failure: GUARD_FAILED empty op; 10ep metrics equal to C122 | yes |
| `reports/C123.md` | history | C123 OCT (off-support contraction) 10ep metrics + GUARD_FAILED | head |
| `reports/{C045,C046,C057,C064,C082,C085,C083,C111,C113}.md` | history | stage deltas/coverage of the closest prior mechanisms | extracted summaries |
| `autoresearch-lifecycle/validation/{C008,C074,C101,C113,C120,C121,C122,C128}/200ep/result.json` | raw evidence | 200ep verdicts, coverage, deltas, tail statistics | yes (fields) |
| `…/validation/C128/{30ep,10ep}/result.json` | raw evidence | 30ep/10ep verdicts + srdh/avp telemetry | yes (fields) |
| evidence commit `8f2236bf7d0cf5bd6019169e24256aaa620c59a3` (C128 200ep): `report.md`, `result.json`, `diag_counts.json`, `per_seed/{P0,P3}/seed{0,1}/{acc_tag_matrix,b0_acc_tag_matrix}.json` | raw evidence | per-task D/I/R profile, 200ep failure signature, avp/srdh telemetry | yes |
| evidence commits `d2f60be65` (C128 30ep), `3c15c6d89` (C128 10ep): `diag_counts.json`, `acc_tag_matrix.json` | raw evidence | 10ep/30ep diagonal profile and telemetry | yes |
| evidence commit `96f11c833093464215c52af232fcca57f171b92f` (C127 10ep): `diag_counts.json`, `source_snapshot/src/approach/*` | raw evidence | empty-op root cause of C127 | yes (relevant parts) |
| evidence commits `7f08d218e` (C074 200ep), `62b0c696d` (C101 200ep): `diag_counts.json` | raw evidence | 200ep telemetry of earlier lineage | yes |
| commits `443217c7f` (C128), `4befe30fe` (C122), `d28ebcdc` (C127), `98630fa47` (C120), `1777e158c` (base) | source | diffs, C122 port, base tree | yes (diffs) |
| worktree `…_v2_g1` source: `src/approach/bicyc_lebt.py`, `bicyc.py` (eval, shrink_cov, create_distributions), `lebt_controller.py` (P_A build, wrap), `pgq_state.py` (map_class), `h6_c074_ttfc.py`, `glia61/config.py`, `fsccl74/run_h6_reset.py`, `src/main_incremental.py`, `criterions/ce.py` | source | deployed readout metric, boundary write, routed map, config | relevant parts |
| `tools/autoresearch/{h6_guard.py,h6_rules.py,remote_runner.py}` | harness (read-only) | mechanism_evidence guard contract, diag_counts aggregation (max over records) | relevant parts |

Missing / not read: raw server-side `apg_s*.jsonl` / `pgq_eval_s*.jsonl`
(not in evidence bundles); direction briefs B–F; knowledge_archive for
candidates other than C126/C127/C085/C123 (fingerprint search only);
`task.memory_live_path` was not opened separately — `memory_freshness` reports
`stale: false` and the snapshot frontier hash equals the live hash
`c239ffb1f94eb91181bc76e87b224323db74136e56c0d8291d968ee7ca651aa8`.

## 2. Source facts (base `1777e158c`)

1. `fsccl74/run_h6_reset.py:patch_eval_official()` replaces
   `bicyc_lebt.Appr.eval`; when `lebt_active` is true the deployed evaluation
   is `bicyc.Appr.eval` (L2-normalised Mahalanobis with C074 TTFC two-view
   averaging; `is_normalization=True` because the runner passes
   `--normalize`).  `_evaluate_raw_gate` is dead code in the official runner.
2. `bicyc.py:682-742` (eval): with normalization,
   `diff = normalize(features) - normalize(self.means)` and
   `dist = diff @ covs_inverted @ diff^T` (TTFC averages the two views);
   `covs_inverted = inv(symmetrize(shrink_cov(cov, 3)))` and
   `shrink_cov(cov, 3) = cov + 3 * mean_diag(cov) * I + 1e-8 I`
   (`bicyc.py:361-366, 747-761`).  Hence `P_c` scales as
   `1 / (4 mean_diag(Sigma_c))` and the per-class precision scale acts as a
   class-dependent inverse temperature in the argmin.
3. `bicyc_lebt.Appr._adapt_routed` (base lines 1548-1650): for every stored
   old class, `samples_new, _ = _pgq.map_class(c, old_means[c], old_covs[c],
   A_g, device)` (QMC-GC cloud through the routed map
   `A_g = x + (A(x)-x) P_A`, `P_A = (U_new * M_A) @ U_new^T`,
   `M_A = floor_A + (1-floor_A) ca_new`, `floor_A = 0.15`), then
   `mu_new = mean`, `cov_raw_new = cov(samples_new.T)`, `cov_new =
   shrink_cov(cov_raw_new, self.shrink)`, and writes `self.means[c]`,
   `self.covs[c]`, `self.covs_raw[c]`.
4. The refit pairs `(z_new, z_old)` are computed in the same function's
   adapter loop (`z_new = self.model(images)`, `z_old = self.old_model(images)`,
   both no_grad, `epoch == 0` covers the dataset once).
5. `bicyc_lebt.Appr.pre_train_process` runs before every task; `adapt_distributions`
   runs after training (t > 0) and before `create_distributions`; the newborn
   cohort is born after the boundary write.

## 3. Raw 200ep failure evidence (C128 `443217c7f49f`)

- Gate: ALGORITHM_GATE_FAILED; deltas P0 +0.285/+1.081/+0.830, P3
  +0.790/+0.487/+4.175; coverage P0 [6, 5]/10, P3 [10, 11]/20; research asset
  `RESEARCH_ASSET_RETENTION` (mean_R P0 +1.03, P3 +8.05; mean_I P0 -0.745,
  P3 -7.26; TailCoverage P0 0.0, P3 0.25).
- Per-task diagonal deltas (C128 200ep acc_tag vs b0_acc_tag):
  P0 s0 +0.1, +2.5, +1.1, +1.9, +2.3, -0.4, -3.6, -3.3, -4.5, -3.3;
  P3 s0 +0.6, +0.8, -4.4, +0.8, +1.8, -2.0, -5.0, +1.8, -5.6, -5.4, -3.2,
  -5.4, -8.4, -8.8, -9.6, -14.0, -12.6, -11.8, -18.4, -13.0.
- Same candidate 30ep P3 s0 late-task diagonal deltas: +3.0 (t14), +6.0, +6.4,
  +1.0, +7.4, +3.2 (t19) -> the collapse is 200ep-specific.
- C074 200ep pgq_eval (C126 archive): newborn queries classified as old rise
  13.4% (stage 1) -> 42-50% (stages 15-19), old queries -> newborn 4-10%.
- C074 200ep stored covariance condition numbers (C126 archive): newborn ~395
  (median) at birth, falling to ~80 as classes age through the transport map
  (the transport isotropises and rescales the old cohort).
- C082/C085: per-hop covariance-trace dilation ~1.09-1.10x per LEBT boundary.
- C122 (AVP) 200ep: coverage P0 [6, 6], P3 [8, 11]; deltas P0
  +1.020/+0.235/+1.175, P3 +0.030/-0.430/+3.920.

## 4. Historical candidate outcomes (closest mechanisms)

- C046 (eval-only per-class precision trace equalisation): 10ep P0 6/10, P3
  16/20 -> failed.
- C082/C085 (GBLS unit-trace gauge inside LEBT statistics): 10ep pass (8/10,
  16/20), 30ep fail (7/10, 14/20).
- C126 (NPCT newborn covariance spectral tempering at birth): 10ep P0 5/10,
  P3 12/20 -> failed.
- C112 (TLGC tangent-linear transport closure): 10ep P0 7/10, P3 13/20 ->
  failed.
- C123 (OCT off-support contraction blend): 10ep P0 10/10, P3 14/20 ->
  GUARD_FAILED (mechanism_evidence).
- C122 (AVP): 10ep formal pass (10/10, 16/20), 30ep Channel-B pass (9/10,
  12/20), 200ep fail.
- C128 (SRDH): 10ep pass (8/10, 16/20), 30ep Channel-B pass (10/10, 13/20),
  200ep fail.

## 5. Novelty statement

C130 corrects the *stored old-cohort covariance scale* at the boundary write
against the *measured* feature-scale change `r = E||z_new||^2/E||z_old||^2` of
the same refit pairs, with one scalar per boundary and a 5% dead zone.  It is
neither the per-class eval-time precision equalisation of C046 (which
destroys per-class scale information), nor the unit-trace normalisation of
internal LEBT sufficient statistics of C082/C085, nor the newborn-spectrum
tempering of C126, nor the tangent-linear closure of C112.  It leaves the
newborn cohort, all class means, all relative covariance shapes and the
training path untouched, and is an exact no-op when the transport is already
scale-consistent.
