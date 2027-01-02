# C146 CFA — research evidence

## 1. Startup Read Manifest (this round, shared with variant C145)

The session reads below were performed once for task
`evolve_C145_01_d135051f` and serve both variants; each variant's claims are
checked against them independently.

| # | item | source / ref | use | read |
| --- | --- | --- | --- | --- |
| 1 | task contract, `task.gates`, `output_schema`, `variant_candidates`, `worktree_base_sha` | claim result `evolve_C145_01_d135051f` (gen 1), `_task_C145.json` | constraint | full |
| 2 | failed reference postmortem (C144, sha 3bd0838a4602) and sibling failure summary (C143, sha 6f2ef976f) | `task.postmortem` | raw evidence | full |
| 3 | `RESEARCH_CONSTITUTION.md` | snapshot `ms_14a26a35f1009a6e` | constraint | full |
| 4 | `H6_CURRENT_ARCHITECTURE.md` | snapshot | source navigation | full |
| 5 | `RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER`) | snapshot | historical hypotheses | full |
| 6 | `CANDIDATE_HISTORY.md` | snapshot | history | partial (rows C047–C146) |
| 7 | `candidate_history.json` | snapshot | history | partial |
| 8 | `mechanism_fingerprints.json` | snapshot | dedup | partial (all 146 labels; full records for the anchor/gate/state families) |
| 9 | `knowledge_archive/{C131..C144}.md`, `C110.md`, `C115.md` | snapshot | prior designs/results | partial/full as cited |
| 10 | `src/approach/{bicyc_lebt,bicyc,bicyc_lebt_apg,bicyc_apg,h6_invariant_ops,lebt_controller,apg_geometry,h6_c120_vpl,h6_c074_ttfc,h6_affine_support}.py`, `glia61/config.py`, `criterions/ce.py`, `fsccl74/run_h6_reset.py`, `fsccl74/run_b0_official.py`, `src/official_metrics.py` | worktree base `391d29f6c` | source facts | full for the cited modules; large modules at the cited regions |
| 11 | `tools/autoresearch/h6_rules.py::evaluate_mechanism_evidence` | worktree | guard contract | full function |
| 12 | C131/C138/C143/C144 commit diffs vs `98630fa47` | local git (read-only) | source facts / port scope | full diff stats + cited hunks (incl. full `h6_c138_bca.py`) |
| 13 | validation artifacts `{C122,C131,C137,C140,C143,C144}/.../result.json` | read-only | raw evidence | full |
| 14 | evidence bundles C122/C131/C137/C140 200ep, C143/C144 30ep, C144 200ep | `autoresearch-evidence` | raw matrices / diag | full matrices + diag_counts |
| 15 | `_diag_C074` state dump and telemetry | workspace (read-only) | offline probe | full probe scripts `_c145_analysis/probe{1..6}.py` |
| 16 | `task.research_frontier`, `task.memory_freshness` (`stale=false`), `task.in_progress_research_intents` | claim result | constraint / dedup | full |
| 17 | `task.manual_research` | absent (null) | — | n/a |

Missing / not read: remaining `knowledge_archive/*.md`, full per-candidate
fingerprints beyond the cited ones (labels only for the rest),
`CANDIDATE_HISTORY.md` outside the C047–C146 rows, the live memory directory
beyond the freshness-equal snapshot.

## 2. Evidence used by the hypothesis

### 2.1 200ep / 30ep gate facts

| cand | P0 vector (A_inc/A_last/F_last) | P0 cov | P3 vector | P3 cov |
| --- | --- | --- | --- | --- |
| C122 (200ep) | +1.020 / +0.235 / +1.175 | [6,6] | +0.030 / -0.430 / +3.920 | [8,11] |
| C131 (200ep) | +1.377 / +1.890 / +1.810 | [8,7] | +0.796 / +0.980 / +6.045 | [13,11] |
| C135 (200ep) | +0.951 / +0.045 / +0.985 | [6,6] | -0.272 / -0.755 / +3.350 | [8,11] |
| C136 (200ep) | +1.001 / +0.090 / +1.010 | [6,6] | -0.007 / -0.380 / +3.685 | [9,10] |
| C138 (200ep) | -1.638 / -8.395 / -14.180 | [2,2] | -5.864 / -13.945 / -19.995 | [5,4] |
| C140 (200ep) | +1.206 / +1.195 / +1.020 | [7,7] | +0.582 / +0.110 / +3.510 | [10,12] |
| C143 (30ep) | +1.881 / +2.090 / -4.670 | 8/10 | +2.113 / +2.220 / -7.710 | 11/20 |
| C144 (200ep) | +1.077 / +1.345 / +0.925 | [6,7] | +1.040 / +1.520 / +6.840 | [12,12] |

### 2.2 C138 BCA telemetry (the failed complement of CFA)

C138 200ep `diag_counts` (per seed, P0/P3): `bca_active 1.0`,
`bca_batches_delta 3400/1600`, `bca_dose_delta 0.9005-0.9017 / 0.8989-0.8997`,
`bca_removed_share_delta 0.834-0.843 / 0.840-0.843`,
`bca_within_share_delta 0.918-0.938`, `bca_l_inst_delta 0.314-0.370`,
`bca_l_cc_delta 0.023-0.025`, `bca_l_within_delta 0.291-0.347`.
At 30ep: `bca_dose_delta 0.209/0.226`, `bca_removed_share_delta
0.162/0.176`, `bca_within_share_delta 0.783/0.868` — and C138 passed 10ep and
30ep (30ep: P0 +1.097/+1.590/+0.370, P3 +0.881/+1.690/-0.180).
So: the within-class share is 0.92-0.94 of the anchor; removing ~84 % of it
collapsed the 200ep run, while a ~16-22 % removal at 30ep still passed.  The
centroid share (1 - within) is 0.06-0.08 in the measured anchor loss at 200ep;
CFA removes only that component from the backbone (and 1 - g of it before
mastery).

### 2.3 Newborn-capture geometry (C074 200ep P3 s0 t19 state)

* deployed accuracy 0.488; cosine 0.516; 5-way newborn accuracy 0.844.
* own cosine 0.483 vs max-old 0.471; capture to old classes 121/128 errors.
* newborn prototypes' nearest-old cosine 0.692-0.894; old-old mean 0.593;
  old-newborn mean 0.496.
* old-model alignment with the current task's old-frame centroids 0.689
  (C144 `btcd_align_old`), post-transport 0.556.
* per-class mean residual magnitude vs per-sample residual: the centroid
  component of the residual is a minority share (~6-8 % of the anchor loss in
  the C138 measurements), so CFA is a *surgical* removal rather than a dose
  reduction.

### 2.4 Per-task profile (recomputed)

* C144 200ep P3 s0 terminal deltas: `[+13.3, +8.0, +9.4, +13.6, +15.0, +5.5,
  +8.1, +2.7, +3.9, +5.1, -1.0, -2.2, +3.3, -4.9, -1.0, +0.3, -7.4, -14.6,
  -8.5, -18.2]`; newborn diagonal deltas C131 P3 s0 t5..t19 `[-0.8, -2.0,
  -2.2, -9.0, -4.6, -4.2, -10.4, -9.0, -9.8, -16.2, -16.0, -12.6, -22.0,
  -23.2, -20.6]`.
* Post-birth recovery +5..+11 pp one boundary after birth in P3 (C144 s0 t14
  +8.0, t15 +7.6, t16 +5.8, t18 +9.6) vs B0 decay -1.8..-9.0.

## 3. Source locations (base `391d29f6c`)

* `src/approach/bicyc_lebt.py`: `_distill_routed` — the only backbone-reaching
  KD term is the default `L_new2old = F.mse_loss(z_old_hat, z_old)` branch
  (`_w is None`, no metric/posterior/angular transport flags on H6-AR);
  `L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair` have detached targets.
* `src/approach/bicyc_apg.py::train_backbone`: `targets` is the batch's local
  label tensor (`targets - task_offset[t]`) and is available before
  `distill_bidirectional`.
* `src/approach/h6_c131_mgo.py`: mastery-integrated epochs `_mgo_D` and the
  quadratic ramp `open_fraction` (the same observable family as C138's dose).
* `src/approach/h6_c138_bca.py` (read from `ar/C138-10ep`): the decomposition
  and the `z_new.detach()` distiller-side pattern that CFA mirrors.

## 4. Historical comparison (dedup)

CFA is the orthogonal complement of C138 BCA (C138 removed the within-class
component from the backbone; CFA removes the centroid component).  No prior
candidate contains a class-centroid-only anchor release (searched the
fingerprints for `centroid`, `class-conditional`, `anchor decomposition`:
only C138 matches, and it is the opposite half).  C138's 200ep collapse is
the direct evidence that the within-class half is load-bearing, and its
30ep/200ep telemetry gives the centroid share (6-8 % of the anchor loss) that
bounds the expected dose of CFA.
