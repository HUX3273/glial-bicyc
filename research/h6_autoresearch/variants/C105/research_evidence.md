# C105 — BRAS research evidence

## 1. Startup Read Manifest (this session, read-only)

| path / ref | kind | use | complete? |
|---|---|---|---|
| task JSON `evolve_C105_01_59f11882` (list output, `_claim_*.json`) | constraint | task contract, postmortem C104/C103, gates, base sha | yes |
| snapshot `ms_0e83809b9ed4e427/RESEARCH_CONSTITUTION.md` | constraint | immutable rules | yes |
| snapshot `.../H6_CURRENT_ARCHITECTURE.md` | source nav | module map | yes |
| snapshot `.../RESEARCH_KNOWLEDGE.md` (frontier block + curated core) | historical hypotheses | frontier/boundary conditions | yes |
| snapshot `.../CANDIDATE_HISTORY.md` | historical index | candidate lineage / verdicts | yes |
| snapshot `.../knowledge_archive/C103.md`, `C104.md` | historical hypotheses | postmortem targets | yes |
| snapshot `.../directions/A_A_MAP.md`, `LONG_HORIZON_BRIEF.md` | historical clue | lane A context (binding: false) | yes |
| snapshot `.../mechanism_fingerprints.json` (selective queries: C005/C013/C022/C023/C030/C037/C057/C058-C060/C068/C073-C076/C082/C085/C095-C104) | historical fingerprints | mechanism-level dedupe | partial (queried subset) |
| snapshot `.../candidate_history.json` (tail) | index | recent verdicts | partial |
| `autoresearch-lifecycle/verify/*/result.json` (C097 `ff3b4d0e`, C098 `fbae807f`, summary of all) | raw evidence | recent gate numbers / terminal vectors | partial |
| worktree `src/approach/bicyc_lebt.py` | source | `_adapt_routed`, `_distill_routed`, `_h6_affine_support_teacher`, `pre_train_process` | yes |
| worktree `src/approach/lebt_controller.py` (build, _collect, _hypergraph_basis, _consolidation, _overlap, wrap, ecafr) | source | exact refresh formulas | partial (build/pure ops/wrap read) |
| worktree `src/approach/h6_invariant_ops.py` | source | `H6InvariantConfig` | partial (config + router read) |
| worktree `src/approach/glia61/config.py` | source | H6-AR entry, FROZEN_H6_EFF | yes |
| worktree `src/approach/bicyc_lebt_apg.py`, `bicyc_apg.py`, `bicyc.py` | source | call graph, eval path | yes |
| worktree `src/approach/pgq_state.py` (QMC-GC map_class / telemetry) | source | transport consumer | partial |
| worktree `src/approach/h6_affine_support.py`, `h6_c074_ttfc.py` | source | anchor / view convention | yes |
| worktree `src/approach/apg_geometry.py` (operator/route) | source | APG dedupe | partial |
| worktree `fsccl74/run_h6_reset.py`, `src/main_incremental.py` (grep), `src/datasets/data_loader.py` (grep) | source | diag wiring, loader shuffle | partial |
| worktree `tests/test_h6_c074_ttfc.py` | source | test conventions | yes |
| live `tools/autoresearch/remote_runner.py` (diag_counts), `h6_rules.py` (coverage + mechanism guard), `lifecycle.py` (_normalize_mechanism_spec) | constraint/mechanism | telemetry aggregation contract | partial |
| `task.memory_freshness` (`stale=false`, snapshot `ms_0e83809b9ed4e427`), `task.in_progress_research_intents` (only this task), `task.research_frontier` (inline) | constraint | freshness | yes |
| `task.manual_research` | — | null (not a manual-research round) | n/a |

Not read (and why): `CANDIDATE_HISTORY` full knowledge archive files for
C001–C085 (only fingerprints/history table consulted); live memory
`autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md` (snapshot declared
fresh, snapshot copy read instead); `RESEARCH_DIRECTIONS` briefs other than
lane A / long-horizon.

## 2. Source facts verified this round

- `LEBTController.build()` is called from `bicyc_lebt.Appr.pre_train_process`
  (only when `self.lebt_active`, i.e. `t >= GLIA_LEBT_START_TASK = 5` for
  H6-AR); it collects `Z` with `_collect(appr, trn_loader)` using
  `appr.model` — at that moment the *pre-task* model — and builds
  `U_new = _hypergraph_basis(Z, k_act=8)`, `M_A = floor_A + (1-floor_A) ca_new`
  with `ca_new` from `v_new = diag(U_new^T C_slow U_new)`, and
  `P_A = (U_new * M_A) U_new^T` (`lebt_controller.py:779-1031`).
- `A_g = ctl.wrap(adapter, "A")` is `x + (Anet(x) - x) @ P_A`
  (`LEBTSpectralTransport`, `lebt_controller.py:433-447, 2506-2515`), cached by
  `(id(net), which, ctl.version)`; `build()` does `self.version += 1` and
  resets `_wrap_cache` (`:1138-1139`).
- `_adapt_routed` runs `self.model.eval()` and warm-starts the adapter from
  `self.adapter_module`, then `A_g = ctl.wrap(adapter, "A")`
  (`bicyc_lebt.py:1226-1266`), trains the boundary refit
  (`MSE(A_g(z_old), z_new)` + affine support anchor + `loss_ac`), and pushes
  every stored old-class Gaussian through `A_g` via `_pgq.map_class`
  (`:1490-1552`).
- `_collect` is `@torch.no_grad()`, sets `appr.model.eval()`, concatenates
  batches until `sum >= n_collect` (`lebt_controller.py:701-708`);
  `trn_loader` is built with `shuffle=True` (`datasets/data_loader.py:157`).
- `diag_counts` aggregates numeric fields of every `h6_*` record in
  `diag/apg_s*.jsonl` / `pgq*.jsonl` / `lebt_s*.jsonl` as their maximum
  (`tools/autoresearch/remote_runner.py:323-366`); `_apg_emit` writes to the
  apg JSONL (`bicyc_apg.py:519-541`).

## 3. Historical context and dedupe

- Postmortem targets: C104 (UAC, sha `71740bf9`) 10ep `ALGORITHM_GATE_FAILED`
  only by `coverage P3 seed0 15/20 < 16/20` with all six deltas positive
  (P0 +1.95/+0.76/+1.78; P3 +1.73/+0.96/+0.50); sibling C103 (DMA, sha
  `af0f3e6c`) failed 10ep with `P0.d_F_last -1.33`, `P3.d_F_last -3.15`,
  coverage 6/10, 12/20.  Parent C074 (`3e2b5361`): 10ep P0 8/10, P3 16/20;
  30ep P0 `d_F_last -0.23` cov 7/10; 200ep P0 A_last -0.16 cov 6/10, P3
  F_last +5.19 cov 9-10/20 with -16 pp T11-T19 acquisition collapse.
- Lane-A prior attempts touching the same object and their outcomes:
  C057 (horizon-relative adapter-refit milestones, failed 10ep), C037
  (A-map curvature second-moment continuity, failed 10ep), C030
  (identity-normalised A regression, failed 10ep), C068 (companion identity
  init, failed 10ep), C023 (APG boundary metric reset, failed 10ep), C086
  (drift-triggered APG refresh, failed 10ep), C014/C015 (APG support refresh —
  in the foundation), C049/C050/C061/C062 (basis statistics at build time,
  failed 10ep).
- Mechanism-level difference from every prior fingerprint: no candidate
  rebuilds the **LEBT A-router's new-space basis `U_new` (and its
  `M_A/P_A/W_cyc_new`)** from the *post-training* activity before the boundary
  transport.  Prior basis candidates change *what statistic* builds the basis
  at `build()` time; prior APG refresh candidates rebuild the APG operator;
  C023 resets APG's K; none refreshes the LEBT router frame at the boundary.
- The parent already contains an affine-support teacher anchor
  (`h6_affine_support.py`, weight `n_old / n_pairs`); the refresh leaves it
  untouched.

## 4. Engineering verification recorded (this round)

- Local: AST parse OK for all 5 changed/new files; `tests/test_h6_c105_bras.py`
  10/10 OK; `test_h6_invariant_ops`, `test_scope_inert`,
  `test_r343_stage1_wiring` 33/33 OK.
- Server CPU (independent exact-named dir `/tmp/h6_c105task_c105_r1`, base
  `e30d8bdc` via `git archive`, 5-file payload, payload SHA256 0 mismatches,
  remote AST rc=0, new tests 10/10 rc=0, 16 related regression modules
  112/112 rc=0, remote dir removed; see
  `_evidence_evolve_C105_01_59f11882/server_test_C105_r1.json`).
