# C106 — 2VBR research evidence

## 1. Startup Read Manifest (this session, read-only)

| path / ref | kind | use | complete? |
|---|---|---|---|
| task JSON `evolve_C105_01_59f11882` (list output, claim result) | constraint | task contract, postmortem C104/C103, gates, base sha | yes |
| snapshot `ms_0e83809b9ed4e427/RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md` | constraint / nav | immutable rules, module map | yes |
| snapshot `.../RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md` | historical hypotheses / index | frontier, lineage | yes |
| snapshot `.../knowledge_archive/C103.md`, `C104.md`, `directions/A_A_MAP.md`, `LONG_HORIZON_BRIEF.md` | historical | postmortem targets, lanes, long-horizon diagnostics | yes |
| snapshot `.../mechanism_fingerprints.json` (selective: C005/C013/C022/C023/C030/C037/C057/C058-C060/C068/C073-C076/C082/C085/C095-C104) | fingerprints | dedupe | partial |
| `autoresearch-lifecycle/verify/*/result.json` (C097, C098, summary) | raw evidence | recent gate numbers / terminal vectors | partial |
| worktree `src/approach/bicyc_lebt.py` (`_distill_routed`, `_adapt_routed`, `_adapt_unrouted_quadrature`, `_h6_affine_support_teacher`, `create_distributions`, `adapt_distributions`) | source | exact refit pair sites | yes |
| worktree `src/approach/bicyc.py` (`create_distributions`, `shrink_cov`, `norm_cov`, `get_adapter_optimizer`, `eval`) | source | pooled two-view prototype estimator, readout | partial |
| worktree `src/approach/h6_affine_support.py` | source | paired ridge-affine teacher | yes |
| worktree `src/approach/h6_c074_ttfc.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py` | source | view-convention precedent, eval hooks | yes |
| worktree `src/approach/pgq_state.py` (`make_quadrature_design`, `map_class`) | source | QMC-GC transport consumer | partial |
| worktree `src/approach/lebt_controller.py` (`build`, `wrap`, `_collect`, `_hypergraph_basis`) | source | boundary mask context | partial |
| worktree `src/approach/glia61/config.py`, `h6_invariant_ops.py` | source | H6-AR config, flag placement | yes |
| worktree `src/datasets/data_loader.py` (grep), `src/main_incremental.py` (grep), `fsccl74/run_h6_reset.py` | source | loader shuffle, diag paths, identity fields | partial |
| worktree `tests/test_h6_c074_ttfc.py` | source | CPU test conventions | yes |
| tools `remote_runner.py` (`diag_counts`), `h6_rules.py` (coverage, mechanism guard), `lifecycle.py` (`_normalize_mechanism_spec`) | constraint/mechanism | telemetry aggregation & guard semantics | partial |
| `task.memory_freshness` (stale=false), `task.in_progress_research_intents`, `task.research_frontier` | constraint | freshness | yes |
| `task.manual_research` | — | null | n/a |

Not read: full knowledge archives of older candidates (fingerprints/history
table only); live memory file (fresh snapshot used); other direction briefs.

## 2. Source facts verified this round

- `bicyc.Appr.create_distributions` (`bicyc.py:550-594`) fills a per-class
  buffer with `feats = self.model(images)` and `feats_flip =
  self.model(torch.flip(images, dims=(3,)))` and computes the mean and
  `torch.cov` over the concatenated 2n features: every stored prototype mean
  and covariance is a two-view pooled statistic.
- `bicyc_lebt.Appr._adapt_routed` (`bicyc_lebt.py:1226-1454`) creates a
  shuffled `DataLoader` over `trn_loader.dataset` and in each batch computes
  `z_new = self.model(images); z_old = self.old_model(images)` (single view,
  `with torch.no_grad()`), then trains the adapter on
  `F.mse_loss(A_g(z_old), z_new)` + affine support anchor + `alpha*loss_ac`.
- `bicyc_lebt.Appr._adapt_unrouted_quadrature` (`:712-856`) uses the identical
  single-view pair construction for the pre-onset boundaries (t = 1..4 for
  H6-AR).
- `bicyc_lebt.Appr._h6_affine_support_teacher` (`:670-707`) fits the ridge
  affine teacher on single-view `old_model(images)` / `model(images)` pairs.
- `bicyc.Appr.get_adapter_optimizer` (`bicyc.py:674-677`): SGD momentum 0.9,
  lr_adapter 0.01, wd 5e-4, `MultiStepLR(30,60,90)`; refit length
  `self.nepochs // 2` epochs.
- `C074 TTFC` already applies the two-view convention on the *official readout
  branch* (`bicyc.Appr.eval`); the boundary refit pair construction is a
  different site and was never view-pooled.
- `diag_counts` aggregates numeric fields of `h6_*` records in
  `diag/apg_s*.jsonl` etc. by maximum (`remote_runner.py:323-366`).

## 3. Historical context and dedupe

- Postmortem targets: C104 (UAC, `71740bf9`) 10ep failed only on
  `coverage P3 seed0 15/20` with all six deltas positive; sibling C103 (DMA,
  `af0f3e6c`) failed 10ep (`P0.d_F_last -1.33`, `P3.d_F_last -3.15`,
  coverage 6/10, 12/20).  Parent C074 (`3e2b5361`): 10ep P0 8/10, P3 16/20
  (uncovered P0 t5/t9; P3 t8/t13/t14/t19); 30ep P0 `d_F_last -0.23` cov 7/10;
  200ep P0 A_last -0.16 cov 6/10, P3 F_last +5.19 cov 9-10/20 tail
  acquisition collapse.
- View-convention family: C074 TTFC (query-side readout, parent, passed 10ep
  / failed 30ep & 200ep), C101 PVQ (pooled raw query readout, passed 10ep /
  failed 30ep), C073 CVT (boundary refit on clean val/test view instead of
  the augmented train view, failed 10ep), C060 VMWB (birth estimator on
  unflipped view, failed 10ep), C076 view-conditioned mixture prototypes
  (failed 30ep).
- Mechanism-level difference: C106 does not touch the readout, does not
  re-estimate prototypes at birth, and does not change the covariate *view
  augmentation* (C073 replaced the train transform by the clean view).  It
  changes the *functional* of the regression pair — single-view features ->
  two-view pooled features `0.5(f(x)+f(flip x))` — on both sides of the
  boundary refit and the paired affine teacher, so the fitted map is the map
  between the same pooled statistics that the stored prototypes are.  No
  prior fingerprint covers this site/functional change (the view-family
  candidates all act on the readout or on the birth/view mixture, not on the
  boundary-refit pair functional).

## 4. Engineering verification recorded (this round)

- Local: AST parse OK for all 5 changed/new files; `tests/test_h6_c106_2vbr.py`
  7/7 OK; `test_h6_invariant_ops`, `test_scope_inert`,
  `test_r343_stage1_wiring` 33/33 OK.
- Server CPU (independent exact-named dir `/tmp/h6_c105task_c106_r1`, base
  `e30d8bdc` via `git archive`, 5-file payload, payload SHA256 0 mismatches,
  remote AST rc=0, new tests 7/7 rc=0, 16 related regression modules 112/112
  rc=0, remote dir removed; see
  `_evidence_evolve_C105_01_59f11882/server_test_C106_r1.json`).
