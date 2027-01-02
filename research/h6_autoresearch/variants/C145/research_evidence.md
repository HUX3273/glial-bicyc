# C145 AGO — research evidence

## 1. Startup Read Manifest (this round)

| # | item | source / ref | use | read |
| --- | --- | --- | --- | --- |
| 1 | task contract, `task.gates`, `output_schema`, `variant_candidates`, `worktree_base_sha` | claim result `evolve_C145_01_d135051f` (gen 1) and saved `_task_C145.json` | constraint | full |
| 2 | failed reference postmortem (C144, sha 3bd0838a4602) and sibling failure summary (C143, sha 6f2ef976f) | `task.postmortem` | raw evidence | full |
| 3 | `RESEARCH_CONSTITUTION.md` | snapshot `ms_14a26a35f1009a6e` | constraint | full |
| 4 | `H6_CURRENT_ARCHITECTURE.md` | snapshot | source navigation | full |
| 5 | `RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER`) | snapshot | historical hypotheses | full |
| 6 | `CANDIDATE_HISTORY.md` | snapshot | history | partial (rows for C047–C146) |
| 7 | `candidate_history.json` | snapshot | history | partial (structure + last 6) |
| 8 | `mechanism_fingerprints.json` | snapshot | dedup | partial (all 146 one-line labels; full records for C041/C045–C053/C058–C072/C081–C131/C132–C144) |
| 9 | `knowledge_archive/{C131,C132,C133,C134,C135,C136,C137,C138,C139,C140,C141,C142,C143,C144}.md`, `C110.md`, `C115.md` | snapshot | prior designs/results/dedup | partial/full as cited |
| 10 | `src/approach/bicyc_lebt.py`, `bicyc.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`, `h6_invariant_ops.py`, `lebt_controller.py`, `apg_geometry.py`, `h6_c120_vpl.py`, `h6_c074_ttfc.py`, `h6_affine_support.py`, `glia61/config.py`, `criterions/ce.py`, `fsccl74/run_h6_reset.py`, `fsccl74/run_b0_official.py`, `src/official_metrics.py` | worktree base `391d29f6c` | source facts | full for the cited modules; `bicyc_lebt.py`/`bicyc_apg.py`/`lebt_controller.py`/`h6_invariant_ops.py` read at the cited regions |
| 11 | `tools/autoresearch/h6_rules.py::evaluate_mechanism_evidence` | worktree | guard contract | full function |
| 12 | candidate commit diffs (`ar/C131-10ep`, `ar/C138-10ep`, `ar/C143-10ep`, `ar/C144-10ep` vs `98630fa47`) | local git (read-only) | source facts / port scope | full diff stats + cited hunks |
| 13 | 10ep/30ep/200ep validation artifacts `autoresearch-lifecycle/validation/{C122,C131,C137,C140,C143,C144}/.../result.json` | read-only | raw evidence | full (vectors, coverage, reasons, diag_counts) |
| 14 | 200ep/30ep evidence bundles: C122 200ep `648ade655`, C131 200ep `6762682c6`, C137 200ep `485bd8d4c`, C140 200ep `f6cac14b7`, C143 30ep `b02b4941d`, C144 200ep `689591f14`, C144 30ep `aea260e52` | `autoresearch-evidence` (git show) | raw matrices / diag | full matrices + diag_counts |
| 15 | archived C074 200ep P3 seed-0 state dump (`diag_full_{pre,post}_state.pt`, `diag_full_val_features.pt`) and telemetry (`P3_seed0_{lebt,apg,pgq_eval}_s0.jsonl`) | `_diag_C074/` (workspace, read-only) | offline probe | full probe scripts written this round (`_c145_analysis/probe{1..6}.py`) |
| 16 | `task.research_frontier`, `task.memory_freshness` (`stale=false`, snapshot = live frontier `e9e4c85c…`), `task.in_progress_research_intents` | claim result | constraint / dedup | full |
| 17 | `task.manual_research` | absent (null) | — | n/a |

Missing / not read: the remaining `knowledge_archive/*.md` entries and the
full per-candidate fingerprints beyond the cited ones (only one-line labels
were scanned for the dedup table); `CANDIDATE_HISTORY.md` was read only for the
C047–C146 rows; the live `autoresearch-lifecycle/memory/` files were not
opened beyond the snapshot (freshness check says the snapshot equals live).

## 2. Quantitative evidence used by the hypothesis

### 2.1 200ep gate facts (validation/evidence)

| cand | P0 vector (A_inc/A_last/F_last) | P0 cov | P3 vector | P3 cov |
| --- | --- | --- | --- | --- |
| C122 | +1.020 / +0.235 / +1.175 | [6,6] | +0.030 / -0.430 / +3.920 | [8,11] |
| C131 | +1.377 / +1.890 / +1.810 | [8,7] | +0.796 / +0.980 / +6.045 | [13,11] |
| C137 | +1.378 / +1.955 / +1.945 | [8,6] | +0.744 / +0.805 / +6.055 | [13,11] |
| C140 | +1.206 / +1.195 / +1.020 | [7,7] | +0.582 / +0.110 / +3.510 | [10,12] |
| C144 | +1.077 / +1.345 / +0.925 | [6,7] | +1.040 / +1.520 / +6.840 | [12,12] |

C131 10ep seed-0 (STAGE_PASSED): P0 +0.887/+2.640/+1.470 cov 10/10; P3
+1.364/+2.470/+0.690 cov 16/20.  C131 30ep seed-0: P0 8/10, P3 12/20
(Channel B).

### 2.2 Per-task shape (recomputed from the evidence matrices this round)

* C144 200ep P3 s0 terminal deltas: `[+13.3, +8.0, +9.4, +13.6, +15.0, +5.5,
  +8.1, +2.7, +3.9, +5.1, -1.0, -2.2, +3.3, -4.9, -1.0, +0.3, -7.4, -14.6,
  -8.5, -18.2]`; s1 `[+8.8, +4.8, +8.6, +12.6, +14.2, +5.0, +9.6, +2.0, +5.8,
  +8.0, -5.2, -2.4, +3.0, -5.0, -0.4, +3.0, -5.6, -14.4, -10.6, -14.8]`.
* C144 200ep P0 s0 terminal deltas: `[+2.1, +3.0, +3.5, -2.1, +1.2, +1.0,
  +1.3, -1.5, -1.7, -1.1]`; s1 `[+4.6, +5.1, +5.4, +4.6, +4.5, +3.5, 0.0,
  -2.6, -1.5, -2.4]`.
* Newborn diagonal deltas (`diag_c - diag_b`) C131 200ep P3 s0 t5..t19:
  `[-0.8, -2.0, -2.2, -9.0, -4.6, -4.2, -10.4, -9.0, -9.8, -16.2, -16.0,
  -12.6, -22.0, -23.2, -20.6]`; C144 s0 `[-1.0, -2.0, -2.4, -7.6, -2.6, -3.4,
  -11.4, -8.8, -11.6, -18.0, -14.4, -14.2, -22.0, -21.8, -21.6]`.
* **Post-birth recovery** (`a[t+k,t] - a[t,t]`): C144 200ep P3 s0 t14
  `[0, +8.0, +9.8, +6.2, +8.4, +7.6]` vs B0 `[0, -3.6, -3.6, -7.2, -7.4,
  -8.8]`; t15 `+7.6` vs `-1.8`; t16 `+5.8` vs `+1.8`; t17 `+2.4` vs `-3.2`;
  t18 `+9.6` vs `-5.8`.  In P0 the candidate decays slightly less than B0
  (t04 `-16.1` vs `-13.0`) — the recovery is a P3 late-chain phenomenon.

### 2.3 Offline probe of the C074 200ep P3 s0 t19 state (this round)

* deployed accuracy on 250 newborn validation features: **0.488**; cosine
  0.516; 5-way newborn accuracy 0.844.
* own cosine mean 0.483 vs max over 95 old prototypes 0.471
  (`frac old > own = 0.484`); capture old-vs-newborn 121 : 7.
* aged readout class constant `s_c = m^T P m` median 0.864 (t0..t4 0.78-0.81,
  5-hop 0.86, 18-hop 0.84, newborn 1.008/1.065/0.995/0.958/0.974).
* aged radial/tangential covariance ratio median 2.06 (1 hop 1.31, 3 hops
  2.35, 6 hops 2.10, 18 hops 2.20); s_c saturates after ~3 hops.
* per-class covariance trace: aged 627..910, newborn 681..1132.
* newborn prototypes sit close to specific old prototypes (nearest old cosine
  0.894/0.807/0.692/0.774/0.723; old-old mean 0.593).
* `tcov` correlation condition number (deployed) 2.5-2.9 -> the readout is
  almost a cosine nearest-prototype rule.
* dropping the per-class constant lifts newborn accuracy 0.488 -> 0.736, which
  is the zero-sum channel C141/C142/C143 already paid for in F_last.

### 2.4 LEBT controller state over hops (C074 200ep P3 s0 `lebt` jsonl)

| task | n_old | rank | within trace | between trace | SNR | P_A trace | P_D trace | M_A mean | bridge |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | 25 | 6 | 123.1 | 85.9 | 0.698 | 40.0 | 32.5 | 0.625 | 0.553 |
| 9 | 45 | 7 | 253.4 | 83.1 | 0.328 | 39.6 | 32.0 | 0.619 | 0.530 |
| 12 | 60 | 11 | 299.4 | 70.9 | 0.237 | 38.8 | 31.7 | 0.607 | 0.489 |
| 15 | 75 | 12 | 440.4 | 94.0 | 0.214 | 38.7 | 31.0 | 0.605 | 0.467 |
| 19 | 95 | 12 | 686.3 | 131.5 | 0.192 | 38.7 | 30.6 | 0.605 | 0.460 |

`M_A_mean ~ 0.60` and `tr(P_A)/S ~ 0.60` at late hops: the A-gate is a
near-uniform 0.6 damping of the adapter residual (the consolidation profile
flattens as `C_slow` whitens).  `M_D_mean` is similar before MGO opens it.

### 2.5 C131 MGO telemetry (already in the stack)

C131 200ep `diag_counts`: `mgo_open_frac_delta 0.917` (P0) / `0.911` (P3),
`mgo_m_mean_delta 0.837` / `0.834`, `mgo_mastery_epochs 170.9` / `172.1`,
`mgo_bypass_dim 32.0` / `31.9`.  After MGO the backbone is released for ~85 %
of each task, so the boundary transport must track a larger per-boundary
frame motion while `P_A` still damps its residual by ~40 %.

## 3. Source locations (base `391d29f6c`)

* `src/approach/lebt_controller.py`: `LEBTSpectralTransport.forward` (line
  ~445), `wrap` (~2506), `build` (M_A = floor_A + (1-floor_A)*ca_new,
  ~1007-1031), `_consolidation` (~736).
* `src/approach/bicyc_lebt.py`: `_adapt_routed` (A_g construction at
  `A_g = ctl.wrap(adapter, "A")`, refit loop, QMC write loop
  `_pgq.map_class(c, old_means[c], old_covs[c], A_g, ...)`),
  `_distill_routed` (D_g, MGO hook), `pre_train_process` (MGO reset).
* `src/approach/h6_c131_mgo.py`: `update`, `open_fraction`, `open_gate_map`
  (the mastery observable reused by AGO).
* `src/approach/pgq_state.py`: `QuadratureState.map_class` (cloud push-forward
  through the map given).

## 4. Historical comparison (dedup)

Closest prior objects: C131 (opened `P_D`), C129/C045/C083 (bypass `I-P_D`),
C121/C122 (solve the routed objective without changing `P_A`), C105 (rebuild
`U_new`/`P_A`), C144 (refit hinge, inactive: `btcd_gain -0.0046`,
`btcd_hinge 2.8e-4`), C143 (newborn radial covariance parity, 30ep failure
F_last -4.67/-7.71).  None of them modifies the *gate* `P_A` of the deployed
boundary adapter map; no candidate in the 146-candidate fingerprint set contains
an `P_A`-opening mechanism (searched `P_A`, `adapter gate`, `M_A`).
