# C076 — VMMP: evidence register and startup read manifest

## 0. Task and identity anchors

- Task: `evolve_C075_01_e4b5ad93`, dual-variant bundle, generation 1 after
  claim; this candidate is `C076` (variant B, `variant_worktrees[1]`).
- Worktree base: `3e2b536147e670a70c746673df5307fc30363518` (C074), same base
  as C075; C074 parent is C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`).
- Memory snapshot: `ms_d055ce8b9d093aa5`; `memory_freshness.stale=false`
  (2026-12-27T06:50:13Z); frontier sha256
  `46bc301a2804740e5b7c52b10bc5717c68ac632b0d4685552e7b53d772592534`;
  live knowledge sha256
  `9a965c874d099b3691364ca3da4fda931c2c324dda919d052f21618db09eb28c`.
- C074 parent result: 10ep seed0 passed both protocols (P0 +1.99/+0.767/+1.74
  cov 8/10; P3 +1.78/+0.924/+0.68 cov 16/20); 30ep seed0 failed
  `P0.d_F_last=-0.23` and coverage P0 7/10 / P3 14/20, with P3
  `A_last=+2.41`, `A_inc=+1.19`, `d_F_last=+0.52` and P0
  `A_last=+1.36`, `A_inc=+1.20`.

## 1. Startup Read Manifest (actual reads)

Paths are relative to snapshot `ms_d055ce8b9d093aa5` unless noted; SHA256
prefixes are for files actually read; "partial" indicates chunked reading.

| Path / ref | SHA256 (prefix) | Purpose | Extent |
|---|---|---|---|
| claim JSON / task via official `list`/`claim` | n/a | task contract, gates, postmortem, variant paths | structured fields read; token not recorded in notes |
| snapshot `RESEARCH_CONSTITUTION.md` | `139968998dd5a7d4` | immutable constraints | complete (39 lines) |
| snapshot `H6_CURRENT_ARCHITECTURE.md` | `297c93afe4c5ce3c` | module navigation | complete (48 lines) |
| snapshot `manifest.json` | `b983f80a149ffc7a` | inventory | complete |
| snapshot `RESEARCH_KNOWLEDGE.md` | `9a965c874d099b36` | Layer-1 frontier/index (after source/task observations) | lines 1-116 |
| snapshot `knowledge_archive/C074.md`, `C073.md` | `c87d465829dc7df1`, `459a1ca75ab8ac0f` | failed parent/sibling view hypotheses | complete |
| snapshot `knowledge_archive/C069.md`, `C070.md`, `C071.md`, `C072.md` | `6c7a699f714afbf9`, `6771c2f653292e2c`, `b7e532fc5495af35`, `1eee88b6a458f211` | recent readout/state failure boundaries | complete |
| snapshot `mechanism_fingerprints.json` | `c1a52ce68d75218c` | duplicate/novelty scan | partial: scripted summaries C001-C076 + keyword scan, not line-by-line raw |
| snapshot `directions/E_APG.md`, `LONG_HORIZON_BRIEF.md` | `0ef21d32bef3684b`, `fb935e3fa04530b5` | non-binding clues, read after initial hypothesis | complete |
| `autoresearch-lifecycle/validation/C074/30ep/result.json`, `report.md` | n/a | 30ep failure metrics and matrices | parsed all protocols / matrices |
| `autoresearch-lifecycle/evidence/C074/10ep/result.json` | n/a | 10ep pass metrics and matrices | parsed protocols / per-seed fields |
| worktree base `src/approach/bicyc.py` | `b90f29bc1135b218` | create_distributions pooled two-view build, eval, train_loop | partial (lines 61-780) |
| worktree base `src/approach/bicyc_lebt.py` | `5f5faa3e570af53c` | adaptation/QMC transport paths | partial (lines 369-1756) |
| worktree base `src/approach/bicyc_apg.py` | `4c2af1164f8056a8` | train_backbone / APG path | partial (lines 1-380, 505-554, 717-1102) |
| worktree base `src/approach/bicyc_lebt_apg.py` | `7d1ba92af6d24eb3` | canonical eval routing / post_train telemetry | partial (lines 1-703) |
| worktree base `src/approach/lebt_controller.py` | `0cb677ae881e97ed` | LEBT controller / basis / masks | partial (lines 1-360, 433-1188, 2506-2597) |
| worktree base `src/approach/apg_geometry.py` | `f9b20ece86358a2a` | APG operator | complete (477 lines) |
| worktree base `src/approach/pgq_state.py` | `0e7ffdd41a859400` | QMC cloud_from_gaussian / map_class | partial (lines 311-440) |
| worktree base `src/approach/h6_invariant_ops.py` | `d9b4880b9e2d8e2c` | config and helpers | partial (lines 1-260) |
| worktree base `src/approach/h6_c074_ttfc.py` | `97019f3fcc497e12` | C074 TTFC baseline readout | complete |
| worktree base `src/approach/glia61/config.py` | `556929fc78355e2a` | H6-AR flag table | complete |
| worktree base `src/official_metrics.py` | `cca7a43b3ef96a07` | canonical metrics | complete |
| worktree base `fsccl74/run_h6_reset.py` | `76eac84d09af3924` | eval patch and runner mode | partial (lines 1-140 + grep) |
| worktree base `tests/test_h6_c074_ttfc.py` | `2076df4bbf03b591` | CPU integration test style | complete |
| base C074 research files/card | n/a | format reference | complete |

### Missing / stale / unread

- No C074 200ep result; no local `validation/C073` raw bundle (only report and
  archive).
- No external literature or remote PR fetch was performed; evidence is local
  read-only lifecycle and source.
- `mechanism_fingerprints.json` was summarized/script-scanned, not read raw
  line-by-line; large source files were read only in relevant chunks.
- Snapshot freshness was checked at claim (`stale=false`, hashes match); the
  frontier is a lossy index, not an exhaustive map.

## 2. Source facts used by this design (base `3e2b5361`)

| Fact | File / lines | Detail |
|---|---|---|
| two-view prototype build | `src/approach/bicyc.py:549-594` | `create_distributions` fills `class_features` with `feats` and `feats_flip` (`torch.flip(images, dims=(3,))`), computes one pooled `mu = class_features.mean(0)` and `cov_raw = torch.cov(class_features.T)` per class; only one mean/cov is stored |
| canonical readout | `src/approach/bicyc.py:681-742` | `Appr.eval` single forward; normalized Mahalanobis `diff^T covs_inverted diff`; C074 TTFC branch averages two-view quadratic using pooled means/precisions |
| readout precision pipeline | `src/approach/bicyc.py:359-366` | `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))`; parent `covs` built from pooled `cov_raw` |
| H6-AR readout routing | `fsccl74/run_h6_reset.py:81-101` | `patch_eval_official` routes LEBT-active stages to `bicyc.Appr.eval` (official readout) |
| old-class transport | `src/approach/bicyc_lebt.py:1226-1629` | `_adapt_routed` fits boundary A_g and writes old-class means/covs from QMC cloud moments; `_adapt_unrouted_quadrature` (712-856) does the pre-onset copy |
| QMC cloud | `src/approach/pgq_state.py:341-427` | `cloud_from_gaussian(mu,cov)` deterministic `X = mu + Z L^T`; `map_class` maps cloud through A_g and computes moments |
| telemetry hook | `src/approach/bicyc_lebt_apg.py:419-457` | `post_train_process` emits per-stage records via `_apg_emit`; C074 TTFC block already there |
| H6-AR config | `src/approach/glia61/config.py:354-362` | H6-AR has `use_two_view_flip_consistent_readout=True`; no per-view prototype state |

## 3. Historical evidence and novelty check

- C074 TTFC (readout-only, pooled prototype + averaged pooled quadratic)
  passed 10ep and failed 30ep; it did not store per-view means/covariances or
  transport separate view modes.
- C060 VMWB (view-matched birth moments) used one unflipped mean and average
  within-view covariance at birth; it changed only birth moments, not the
  prototype into two components, did not track/transport view components
  across boundaries, and failed 10ep coverage 7/10 / 14/20.
- C071 LVC and C072 MCC are additive per-class logdet bias and centroid
  centring; neither represents view-conditioned class geometry.
- C043/C046/C054 edited the pooled metric matrix (pooled correlation,
  trace equalization, tangent projection); VMMP instead maintains separate
  view-conditioned sufficient statistics and precisions, with matched-view
  scoring. No fingerprint among C001-C074 describes a two-component
  view-mixture prototype state or matched-view two-Gaussian readout.
- C073 changed the boundary refit view covariate; C074 changed query scoring;
  neither transported two view components through the boundary map.

## 4. Direct observables (new telemetry contract)

`_apg_emit` record `h6_c076_vmmp` per stage (in `apg_s0.jsonl` when the APG
diagnostic path is enabled; `apg` is already a harness diag key):

- `vmmp_active` = 1
- `vmmp_queries_delta`, `vmmp_changed_delta`, `vmmp_changed_frac_delta`
  (argmin changes vs the parent pooled single-view score on the same query
  features)
- `vmmp_view_disagree_delta`, `vmmp_view_disagree_frac_delta` (fraction of
  queries where the plus-view and minus-view matched argmins differ)
- `vmmp_view_shift_mean`, `vmmp_view_shift_max`, `vmmp_classes` (mean/max
  `||normalize(mu_c^+) - normalize(mu_c^-)||` over stored classes at task end)

Falsifier mapping: `vmmp_active == 0` or zero changed/view-disagreement on all
stages -> inert; active yet six signed deltas not all > 0 or coverage below
8/10 / 16/20 -> active but non-binding/falsified; systematic thin-cell or
acquisition regression -> harmful.
