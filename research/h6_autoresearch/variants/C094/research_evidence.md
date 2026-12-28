# C094 — MRAA research evidence

## 1. Startup Read Manifest (actual reads this session)

| Path / ref | Version / id | Category | Read | Use |
|---|---|---|---|---|
| `_claim_C093.json` (claim result + task JSON) | task `evolve_C093_01_b547ceac`, gen 1, base `951d503c81e9c15eb8930eab2e484bed990d809b`, snapshot `ms_b865bb58e9c04a67` | constraint | full | contract, gates, postmortem, manual_research |
| `task.manual_research` | `MR-20261228T092122Z-794da3`, `binding: true` | user_requirements | full (3873 chars) | R1-R5 below |
| `task.memory_freshness` | `stale=false`, frontier sha `614637f8...c949443` | constraint | full | snapshot freshness |
| snapshot `RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md` | ms_b865bb58e9c04a67 | constraint / navigation | full | immutable constraints, code map |
| snapshot `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`, `mechanism_fingerprints.json` | ms_b865bb58e9c04a67 | historical hypotheses | full / selective (C005, C051, C053, C060-C068, C073-C076, C081-C092) | dedup, failure boundaries |
| snapshot `knowledge_archive/{C074,C089,C090,C091,C092}.md` | ms_b865bb58e9c04a67 | historical hypotheses | full | parent and recent failure analysis |
| `autoresearch-lifecycle/verify/{dfd61c3e5a77,0ebde93260a2,909cf745dcc3,ad5b29e22730}/result.json` + `evidence/C09{1,2}/10ep/mechanism_diagnostics/diag_counts.json` | local Controller verify/evidence | raw evidence | full for matrices/diag summaries | thin cells, activation counters |
| `_rgcapg_brain_export_wt/.../C089/10ep_full/telemetry/P3/seed0/diag/{apg,lebt,pgq_eval}_s0.jsonl` | export worktree | raw evidence | aggregated/sampled | feature-gradient probes (`grad_cls_norm_before` ~0.01 vs `grad_distill_norm_before` ~0.08-0.12), private/shared norms, per-class accuracy |
| worktree base `951d503c` `src/approach/{bicyc.py,bicyc_apg.py,bicyc_lebt.py,bicyc_lebt_apg.py,lebt_controller.py,h6_invariant_ops.py,glia61/config.py,pgq_state.py}` | base `951d503c` (src identical to C074 `3e2b5361`) | source | selective sections | readout arithmetic (`eval`, `shrink_cov`, `norm_cov`), `_distill_routed`, `post_train_process`, config |
| worktree base `fsccl74/{run_h6_reset.py,run_b0_official.py}` | base `951d503c` | source | selective | active hyperparameters, B0 arms |
| `_dabc_inspect/repo.git` branch `dabc` (`candidate/H6-AR-DABC` `a09a261b`) | read-only temp bare repo | manual deliverable | taskbook + diffs | C093 only; confirms independence of C094 |

Missing / not read: `task.agent_feedback` null; live memory file not read separately
(snapshot fresh); C091/C092 raw telemetry JSONL not present locally; C089/C090 P0 telemetry
not scanned; full C074 30ep/200ep evidence only via knowledge archive summary.

## 2. Source locations (base `951d503c`)

- `src/approach/bicyc.py:682-745`: canonical eval readout — `features`/`means` are L2
  normalised when `is_normalization`, distance is `(u - m_c)^T covs_inverted[c] (u - m_c)`;
  TTFC branch averages the quadratic form over two views.
- `src/approach/bicyc.py:363-365,747-761`: `covs[i] = sym(shrink_cov(covs[i], 3))`,
  `covs = norm_cov(covs)`, `covs_inverted = inv(covs)`; `shrink_cov(cov, 3) = cov +
  3*diag_mean*I + 1e-8 I`; `norm_cov` divides by `sqrt(diag_i diag_j)`. Because the ridge
  `3*diag_mean*I` dominates, the precision is close to identity and the readout is
  dominated by `2(1 - cos(u, m_c))`; the cosine profile to stored means is the leading
  discriminant.
- `src/approach/bicyc_lebt.py:1024-1224`: `_distill_routed` — `z_old = old_model(images)`
  under `no_grad`; `z_new = features` (identity-view `features_kd`); `L_new2old` through
  `D_g`; `L_old2new` through `A_g`; cycles/pair/engram; `kd = lam_bi*(...)` returned as
  `base_loss + kd, kd`.
- `src/approach/bicyc_lebt.py:573-636`: pre-LEBT `distill_bidirectional` path (official
  BiCyc), never reaches `_distill_routed`.
- `src/approach/bicyc_apg.py:921-952`: training loop calls
  `distill_bidirectional(..., features=features_kd, ...)`; `total_loss.backward()` at
  970; `clip_grad_norm_(flat_params, 1.0)` at 978.
- `src/approach/glia61/config.py:354-362`: `H6-AR` entry; `stage_config.json:16`
  `candidate_variant: "H6-AR"`.
- `fsccl74/run_h6_reset.py:405-440`: active argv (`--lambda-bi 2.95`, `--lambda-cycle 2.0`,
  `--pair-preserve --lambda-pair 0.05`, `--batch-size 256`, `--lr 0.1`, `--weight-decay
  5e-4`, `--alpha 1.0 --beta 1.0`, `--normalize --rotation`).

## 3. Historical evidence and mechanism-level dedup

Recent failures (all 10ep seed0, six deltas positive where noted):
- C074 TTFC (parent, readout two-view): 10ep pass (P0 8/10, P3 16/20), 30ep fail (P0 d_F_last
  -0.23, cov 7/10; P3 14/20), 200ep fail (P0 d_A_last -0.16, cov 6/10; P3 9-10/20).
- C089 RGC-APG: P3 15/20; C090 SPTR: P3 14/20; C091 FSOR: P0 9/10, P3 14/20 (active:
  `c091_ov_before_mean` 0.948/0.973, `c091_md_delta_mean` 0.0879/0.1011); C092 CMG: P0
  8/10, P3 14/20 (active: `c092_cmg_violation_frac` 0.937/0.978, `c092_cmg_hinge_mean`
  0.341/0.489).
- P3 thin cells across C074/C089-C092: t19 diagonal = terminal (-2.2..-3.2), t13 immediate
  +2.4..+3.8 but terminal -2.0..-3.0, t14 immediate -3.8..-4.4 with partial recovery, t8
  immediate +2.4..+3.4 but terminal -0.8..-3.2.

Mechanism-level distinction of MRAA (7-field check against the closest prior work):
- C020/C021/C022/C023 changed the *D-direction target* (posterior/angular/decision space)
  of `L_new2old` through `D_g`; MRAA is a direct loss on the shared feature tensor
  `z_new` that references the stored old-class means and does not pass through `D_g`.
- C081 SPMA changed the metric of the coordinate anchor to `P_D`; C083 DSR released a
  subspace of `P_D`; C091 FSOR changed the `ov_old` support; all are operator/mask edits
  inside `L_new2old`. MRAA leaves `D_g`, `P_D`, `M_D` untouched.
- C092 CMG added a one-sided hinge `relu(d_own - d_old_min)` pushing current-task
  features away from old prototypes; MRAA is a two-sided *profile preservation* matching
  the old model's cosine-to-all-old-prototypes profile, not a competition margin, and
  does not need per-class centroids or `covs_inverted`.
- C051 SRWA re-weighted the coordinate `L_new2old` per sample by old-support cosine; MRAA
  is an additive angular-profile term whose gradient direction is the cosine-profile
  residual, not a scalar reweighting of coordinate MSE.
- C065 FGC projected the KD feature gradient away from the CE gradient (PCGrad); MRAA
  changes the stability objective itself (relational geometry) and adds no projection.
- C063 parameter-space anchor / C064 within-task KD time ramp / C005-C057 boundary
  optimizer continuity: different objects (parameters / schedule / adapter optimizer).
- C060 VMWB and C076 VMMP changed prototype birth/view representation; C074 TTFC changed
  the readout; MRAA changes the training-time anchor geometry.
- C093 DABC (this round's sibling) changes gradient-clipping budget allocation; MRAA
  changes the anchor loss and does not touch clipping, optimizer or lr.

## 4. MRAA implementation evidence (this round)

- Files: `src/approach/h6_c094_mraa.py` (new), `src/approach/bicyc_lebt.py` (import,
  `_c094_mraa_term`, call in `_distill_routed`, `kd = kd + _mraa_term`),
  `src/approach/bicyc_lebt_apg.py` (`h6_c094_mraa` task-end emit),
  `src/approach/h6_invariant_ops.py` (`use_mraa_anchor: bool = False`),
  `src/approach/glia61/config.py` (`H6-AR` flag + `H6-AR-MRAA` alias + ids),
  `src/approach/pgq_state.py` (`VARIANT_TO_MODE`), `tests/test_h6_c094_mraa.py` (new).
- Local + server CPU verification: 12/12 new tests OK (rc=0); 15-module regression 108
  tests, 107 pass, 1 pre-existing failure
  `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
  reproduced on pristine base `951d503c` on local and server; payload SHA256 mismatches 0
  (7 files), remote AST rc=0, remote dir `/tmp/h6_c093_task_c094_r1` removed. Logs:
  `_evidence_C093/server_test_C094_r1.json`.

## 5. Manual research requirements — response (see spec §9 for detail)

- R1/R2: MRAA answers the retention question (protect acquired task advantages in later
  training) with a non-gradient-budget mechanism; acquisition is addressed by C093 (DABC).
- R3: acknowledged as C093's hypothesis; MRAA does not touch clipping/loss weights/
  optimizer/lr and is not a second gradient-enhancement scheme.
- R4: user branch is C093 only; MRAA is the independent second candidate required by the
  dual-candidate contract and the manual requirement's second question.
- R5: base already includes b54ff770; server CPU tests/regression run; formal 10ep is
  Controller-scheduled; no 30ep/200ep.
