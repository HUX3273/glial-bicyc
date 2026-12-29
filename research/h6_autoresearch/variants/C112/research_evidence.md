# C112 TLGC — Research Evidence and Startup Read Manifest

## A. Startup Read Manifest (files actually read this session)

Snapshot: `autoresearch-lifecycle/memory_snapshots/ms_84a6b15d31b08609`
(`memory_snapshot_id=ms_84a6b15d31b08609`, `memory_freshness.stale=false`,
`frontier_sha256=6fc7a2ce0b65d54dfc74d5e3bc6a76467ce32d9c4c14e5bfcec2bcd42a9c8b99`,
task `evolve_C111_01_b2921524`, claim `generation=1`,
`worktree_base_sha=09f9b2352a684f4dbdde5efc00e7fa7b6478ed5d`).

| Item | Location / ref | Category | Read |
|---|---|---|---|
| Task record: gates, postmortem C110, sibling C109, output_schema, variant contract, memory_freshness, in_progress intents | `session_agent.py list` output + `_evidence_evolve_C111_01_b2921524/claim.json` | constraint / raw evidence | full (JSON parsed) |
| `RESEARCH_CONSTITUTION.md` | snapshot | constraint | full (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | snapshot | source navigation | full (48 lines) |
| `RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER`) | snapshot | historical hypotheses (read after source review) | full (118 lines) |
| `candidate_history.json` | snapshot | historical index | parsed (10 entries: C103–C112) |
| `mechanism_fingerprints.json` | snapshot | mechanism dedup | queried C101/C109/C110/C104/C105/C106/C098–C103/C107/C108 + keyword scan (not full dump) |
| C110 evidence `report.md`, `result.json` (head) | evidence commit `1a315516` (read-only `git show`) | raw Gate/metric evidence | targeted |
| C109 evidence `report.md` | evidence commit `fe24343e` | raw Gate/metric evidence | full report |
| Knowledge archive `C110.md`, `C109.md`, `C101.md`, `C074.md` (200ep section), `C093.md`; C104/C105/C106/C095/C096/C098/C074 30ep via grep | snapshot `knowledge_archive/` | historical hypotheses / do-not-repeat | as listed |
| C074 30ep/200ep results | `knowledge_archive/C074.md` | raw observations | 200ep section full; 30ep via grep |
| C107 TLGC design record (cancelled round `evolve_C107_01_5bced14c`) | worktree `evolve_C107_01_5bced14c_g1`: `research_spec.md`, `research_pseudocode.md`, `research_evidence.md`, `C107-impl.md`, `src/approach/h6_c107_tlgc.py`, `tests/test_h6_c107_tlgc.py`, `git diff` | source / prior design (never formally evaluated) | full for spec/pseudocode/card/module/tests |
| H6 source in worktree B at base `09f9b235`: `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py`, `bicyc.py`, `pgq_state.py`, `lebt_controller.py`, `apg_geometry.py`, `glia61/config.py`, `h6_invariant_ops.py`, `official_metrics.py`, `fsccl74/run_h6_reset.py` | worktree B | source facts | targeted sections listed in §B; `apg_geometry.py`, `official_metrics.py`, `run_h6_reset.py` full |
| Automation memory | `.workbuddy-ai/memory/automations/7044be3d-…/memory.md` | prior run history | lines 1–125 |
| `directions/*.md`, `CANDIDATE_HISTORY.md` (full), most `knowledge_archive/C001–C092`, raw B0 matrices, validation JSONs | snapshot / lifecycle | historical / evidence | **not read** |

`task.memory_freshness.stale=false`; `in_progress_research_intents` lists C107/C108/C111/C112.
`task.manual_research` is `null`; the user manual request `MR-20261229T064436Z-849563`
concerns C111 PVQ-FNIR only and does not bind C112. The frontier block was present in
the task JSON before the source review; the hypothesis was re-derived from source paths
and raw C110/C109/C074 evidence.

## B. Source facts verified (base `09f9b235` = C074 `3e2b5361` + harness `320acf09`)

1. `bicyc_lebt.Appr._adapt_routed` (line 1226+): `A_g = ctl.wrap(adapter, "A")` where
   `LEBTSpectralTransport.forward(x) = x + (net(x) − x) @ P` (`lebt_controller.py`
   433–446); for each old class `_pgq.map_class(c, old_means[c], old_covs[c], A_g,
   device)` maps the deterministic QMC cloud; then `mu_new = samples_new.mean(0)`,
   `cov_raw_new = torch.cov(samples_new.t())`, `cov_new = self.shrink_cov(cov_raw_new,
   self.shrink)`, and `self.means[c] = mu_new`, `self.covs[c] = cov_new`,
   `self.covs_raw[c] = cov_raw_new` (lines 1510–1552).
2. `bicyc_lebt.Appr._adapt_unrouted_quadrature` (line 712+): pre-LEBT copy for tasks
   1–4; uses `adapter` (unwrapped) as the map, writes `means[c]`/`covs[c]` with
   `shrink_cov`, does not refresh `covs_raw` (base lines 828–839).
3. `pgq_state.QuadratureState` (QMC-GC mode): deterministic whitened Sobol design `Z`
   with exact sample mean 0 and covariance I; `map_class` applies the map to `X = mu +
   Z L^T` (`L = chol(Sigma)`).
4. `LEBTController.build` (line 779+): `Sig = appr.covs_raw[:n_old].mean(0)` (794),
   `C_slow` EMA (905), `M_A/P_A` (1007/1030), `M_D/P_D` (1017/1031), `U_old` from
   `discriminative_old_basis` in `whitened_centers_fisher` mode.
5. Canonical readout: `fsccl74/run_h6_reset.py::patch_eval_official` (81–101) routes
   LEBT-active stages to `bicyc.Appr.eval`; `--normalize` is always passed; with C074
   TTFC the score is `0.5[q_c(u_+) + q_c(u_-)]` with `u = z/||z||`,
   `m_c = normalize(mu_c)`, `P_c = inv(norm_cov(shrink_cov(Sigma_c,3)))`.
6. `bicyc_lebt.Appr._distill_routed` (1024+): `D_g = ctl.wrap(distiller, "D")`,
   `A_g = ctl.wrap(adapter, "A")`; only backbone-reaching KD term is
   `L_new2old = F.mse_loss(z_old_hat, z_old)`; `lambda_bi=2.95`, `lambda_cycle=2.0`,
   `lambda_pair=0.05`, `alpha=beta=1.0`.
7. `glia61/config.py` FROZEN_H6_EFF: `GLIA_LEBT_START_TASK=5`,
   `GLIA_APG_START_TASK=6`, `GLIA_LAMBDA_BI=2.95`, `GLIA_LEBT_FLOOR_A=0.15`,
   `GLIA_LEBT_N=512`; H6-AR entry enables `qmc_gaussian_closure`,
   `use_amap_separability_apg`, `use_apg_support_refresh`,
   `use_two_view_flip_consistent_readout`.
8. `stage_config.json`: `candidate_variant = "H6-AR"`, coverage_required P0 8 / P3 16,
   seeds 10ep [0], 30ep [0], 200ep [0,1].

## C. Historical evidence used

- **C074 TTFC** (`3e2b5361`): 10ep PASS — P0 `+1.99/+0.767/+1.74` cov 8/10; P3
  `+1.78/+0.924/+0.68` cov 16/20 (misses P3 t8 −0.8, t13 −2.6, t14 −1.0, t19 −3.0;
  P0 t5 −0.4, t9 −1.7). 30ep FAIL — P0 cov 7/10, `d_F_last −0.23`; P3 cov 14/20,
  `+2.41/+1.192/+0.52`. 200ep FAIL — P0 cov 6/10 both seeds, `d_A_last −0.16`; P3 cov
  9–10/20 with late-task immediate acquisition collapse (seed0 terminal t11 −5.6 …
  t19 −15.6; immediate −8.2/−8.9 mean).
- **C110 RGF** (`6389063a`, failed reference): 10ep P0 `−1.45/−1.40/−5.52` cov 3/10;
  P3 `−2.00/−3.16/−33.08` cov 4/20. Additive angular objective destructive.
- **C109 SCC** (`fb8c6940`, sibling): 10ep P0 `+1.670/+0.690/+1.530` cov 8/10; P3
  `+1.500/+0.948/+0.480` cov 14/20; failed only P3 coverage.
- **C105 UBAS** (`0a13211ab497`): 10ep P3 cov 14/20, all six positive. **C106 2VBR**
  (`dc3cbc1edcab`): 10ep P3 cov 14/20, all six positive. Both edited boundary/basis
  objects, not the closure rule.
- **Closure-edit antecedents**: C011 rank-one skew injection; C016 covariance trace
  gauge; C026 rigid cloud translation (Jensen mean removal preserving cloud
  covariance); C028 frozen-D Gauss-Newton inverse residual projection; C032 raw-moment
  restoration; C033 `C_slow` transport (centre-Jacobian covariance mentioned only as an
  open question); C042/C043 correlation pooling; C044 adapter Polyak averaging; C048
  spherical Fréchet write; C082/C085 GBLS covariance gauge in cross-class averages.
  None replaces the closure rule by `(A(mu), sym(J Sigma J^T))`; per-hop covariance
  trace growth ~1.09–1.10× recorded in C069/C082/C084 archives.
- **Cancelled round C107 TLGC**: implementation and 7 local tests were prepared on
  2026-12-29 morning (base `8257ad1a`, same `src/approach`/`tests` blobs as the current
  base) but the task was cancelled before server verification or submission (manual
  promotion of C101 PVQ to 200ep). C112 carries this design forward under the current
  task/base with renamed module/telemetry (`h6_c112_tlgc`, `GLIA_H6_C112`, `c112_*`).
  No formal Gate result exists for TLGC.

## D. Novelty / dedup (7-field fingerprint)

`failure_source`: the moment-matched Gaussian closure of the boundary pushforward adds
per-hop curvature dispersion/Jensen drift to stored old-class moments.
`core_hypothesis`: tangent-linear closure at the class centre removes the compounding
closure bias and composes exactly. `intervened_mechanism`: sufficient-statistics write
in `_adapt_routed` / `_adapt_unrouted_quadrature`. `key_math_change`:
`(mean(A(X)), cov(A(X))) -> (A(mu), sym(J Sigma J^T))`. `expected_path`: less distorted
stored precision/centres across 15–19 hops → terminal retention of fragile P3 cells and
late-task accuracy. `falsifying_prediction`: closure innovation ~0 (inert), or any
delta/coverage regression. No candidate in C001–C110 has this intervened object + math
change; C111 (FNIR) acts on the CE feature gradient, not the boundary state write.

## E. Engineering verification (server CPU, this session)

Script `_run_server_cpu_test_c111.py` (base archive `09f9b235`, fresh remote dir
`/tmp/h6_c111task_c112_r1`, overlay of the 9 payload files, SHA256 verified per file,
remote AST rc=0, remote dir removed):

- C112 r1 (final): payload 9 files, SHA256 mismatches 0; remote AST rc=0; new tests
  `tests.test_h6_c112_tlgc` **7/7 OK** (rc=0); 16-module related regression **112 tests
  OK** (rc=0); remote dir removed rc=0.
- Local: AST parse all modified files OK; local unittest `tests.test_h6_c112_tlgc` 7/7
  OK.

Evidence JSON: `_evidence_evolve_C111_01_b2921524/server_test_C112_r1.json`.

## F. Missing / not read

`directions/C_TRANSPORT.md` and `directions/LONG_HORIZON_BRIEF.md` were not read this
session (direction clues are non-binding; the closure-rule design was re-verified from
the source and the archived closure-edit history). `CANDIDATE_HISTORY.md` not read in
full. No GPU training or formal experiment was run by this Worker.
