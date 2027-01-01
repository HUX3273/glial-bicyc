# C140 VGR — research evidence

Task `candidate_C139_01_0f682485` (variant B / C140), base
`f9b4d9f0414c9feaf17ddbe0f98d496fe287f4ee`, claim generation 1.

## Startup Read Manifest

Same session-wide startup read as variant A (the two hypotheses were formed
from the task contract, the base source and the recomputed C137/C138 200ep
matrices before the frontier/history scan). Items actually read:

| # | path / ref | kind | read | use |
| --- | --- | --- | --- | --- |
| 1 | `autoresearch-lifecycle/agents/tasks/candidate_C139_01_0f682485.json` via `session_agent.py list` + `_claim_C139.json` | task contract | full (relevant fields) | gates, output_schema, variant mapping, failure_context |
| 2 | snapshot `ms_3d4b08a1018fa102/RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md` | constraint / navigation | complete | immutable constraints, module map, known pitfalls (support mismatch) |
| 3 | base `fsccl74/run_h6_reset.py` | source | complete | runner args (`nepochs`, `lr_adapter`, `weight-decay`, vary-normalize), protocols |
| 4 | base `src/approach/bicyc_lebt.py` | source | complete | both refit loops (`_adapt_unrouted_quadrature`, `_adapt_routed`), `nepochs // 2`, map objects, state write |
| 5 | base `src/approach/bicyc.py`, `bicyc_lebt_apg.py`, `bicyc_apg.py` | source | complete / 180-508 & 815-1102 | `get_adapter_optimizer`, `train_backbone`, `eval`, `create_distributions` |
| 6 | base `src/approach/h6_c074_ttfc.py`, `h6_c120_vpl.py`, `pgq_state.py` | source | complete | readout convention, VPL closure flag, QMC transport |
| 7 | base `src/approach/glia61/config.py`, `h6_invariant_ops.py` | source | partial (flags, dataclass) | H6-AR flag table |
| 8 | base `src/approach/lebt_controller.py` | source | 779-1198 + def list | masks `P_A/P_D`, bases used by `wrap` |
| 9 | base `src/datasets/data_loader.py`, `src/datasets/memory_dataset.py`, `src/approach/mvgb.py`, `src/main_incremental.py` | source | get_loaders 113-163, get_transforms 358-400, item format, task loop 190-320 | val split (10%), deterministic eval transform, val_loader identity |
| 10 | `tools/autoresearch/{h6_guard,h6_rules,remote_runner,lifecycle}.py` | harness (read-only) | guard complete, `evaluate_mechanism_evidence`, `diag_counts`, changed_files/scope checks | declared counter semantics, bundle contract |
| 11 | `tools/autoresearch/reference/b0_200ep.json` | original evidence | P0/P3 matrices | B0 reference |
| 12 | `autoresearch-lifecycle/evidence/C137/200ep/{result.json,report.md}` and `evidence/{C131,C135,C136}/200ep/result.json` | original evidence | matrices, diag_counts, coverage | per-task profiles, lineage comparison |
| 13 | snapshot `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`, `candidate_history.json`, `mechanism_fingerprints.json` | historical hypothesis | complete / statuses / all `key_math_change` | de-duplication, do-not-repeat boundaries |
| 14 | snapshot `knowledge_archive/{C137,C138,C136,C131,C120,C122,C128,C116}.md` (C116 via C120/C122 postmortems and the `c116` records) | historical hypothesis | C137/C138/C136 complete, others partial | prior 200ep postmortem; C116 cap-6 plateau rule; C120 VPL failure |
| 15 | git `diff f9b4d9f04..f738b7b8a973` | source identity | complete for the ported hunks | verbatim development-parent port (C122 AVP + C131 MGO) |
| 16 | `task.manual_research` / `task.user_requirements` | constraint | absent (`null`) | no manual requirements |

Not read in full: raw telemetry JSONL on the evidence branch; `stage_config.json`
(gates taken from live `task.gates`); the full text of unrelated candidate
archives (index-level scan only).

## Source facts used (base `f9b4d9f04`)

* Both boundary refit loops iterate `for epoch in range(self.nepochs // 2)`
  (bicyc_lebt.py:769 and :1337 in the base file), with
  `get_adapter_optimizer(adapter.parameters())` = SGD lr `lr_adapter` (0.01),
  momentum 0.9, wd 5e-4, `MultiStepLR(milestones=(30, 60, 90), gamma=0.1)`.
* The deployed map is `adapter` in `_adapt_unrouted_quadrature` (t < LEBT
  onset) and `A_g = ctl.wrap(adapter, "A")` in `_adapt_routed`; the old
  prototypes are pushed by that map (`_pgq.map_class(c, old_means[c],
  old_covs[c], A_g, self.device)`, or `A_g(samples)` on the pre-onset path).
* The training pair loss is `loss_cur = F.mse_loss(z_old_to_new, z_new)`
  (routed loop: optionally `h6_adapter_metric.rmar_loss` when that
  default-off hook is enabled).
* `adapt_distributions(t, trn_loader, val_loader)` receives the task's own
  validation loader; `val_loader.dataset` is a deterministic-transformed
  memory dataset (`MemoryDataset.__getitem__` returns `(x, y)`), so direct
  indexing is RNG-free.
* `torch.utils.data.DataLoader` iterators draw a base seed from the global
  RNG even with `num_workers=0`; VGR therefore builds batches by direct
  indexing instead of creating a loader.
* The base C120 enables `use_refit_last_layer_varpro=True`; the documented
  development-parent port replaces it by C122 AVP (which is rejected by its
  monotone guard at 200ep P3: `avp_w_norm_final == before == 6.93`,
  `avp_pair_rel_improve 0.020` in C137 diag_counts) and adds C131 MGO
  (`mgo_open_frac 0.911`).

## Quantitative evidence (archived)

* Refit budget scaling: `nepochs // 2` = 5 / 15 / 100 epochs at 10 / 30 /
  200ep; P3 has 2250-2500 pairs and 9 batches, P0 4500-5000 pairs and 19
  batches (C116/C120/C122 archives + source).
* C116 (HIBR) 10ep: +1 refit epoch lifted all six deltas;
  `c116_refit_stopped_early = 0` (training-loss plateau never fired; the cap
  was 6 > 5 epochs at 10ep) [C120 archive].
* C120 (single-shot VPL closure): 30ep P0 `d_F_last -4.39`, coverage 3/10;
  200ep P0 `-1.920/-11.465/-16.315`, P3 `-9.216/-11.300/-15.645`; C122 AVP
  fixed it (10ep formal pass P0 10/10, P3 16/20; 30ep Channel-B pass;
  200ep P0 `+1.020/+0.235/+1.175` cov `[6,6]`, P3 `+0.030/-0.430/+3.920` cov
  `[8,11]`) [C120/C122/C131 archives].
* C131 (C122 + MGO) 200ep: P0 `+1.377/+1.890/+1.810` cov `[8,7]`, P3
  `+0.796/+0.980/+6.045` cov `[13,11]`; C137 (C122 + MGO + CNCT) 200ep: P0
  `+1.378/+1.955/+1.945` cov `[8,6]`, P3 `+0.744/+0.805/+6.055` cov
  `[13,11]` [evidence result.json, failure_context].
* 200ep P3 s0 per-task terminal deltas (C137):
  `+17.0/+9.6/+8.4/+13.4/+14.8/+5.0/+8.2/+3.2/+2.0/+3.6/-2.6/+0.2/+2.8/
  -5.2/+0.6/-1.2/-8.2/-15.6/-6.6/-20.2`; diagonal:
  `+0.6/+0.8/-4.4/+0.8/+2.2/-1.4/-2.0/-2.2/-9.2/-5.6/-3.8/-9.8/-8.8/-10.8/
  -16.2/-15.8/-12.6/-22.4/-23.8/-20.2` [recomputed vs `reference/b0_200ep.json`].
* C074 200ep P3 s0 archived telemetry: newborn->old capture 13.4% (stage 1)
  -> 36.6% (10) -> 50.2% (17); old->new leak 4-10%; train accuracy saturates
  ~87% by epoch ~20; feature effective rank 6-14; feature-scale growth
  K_trace 1.10e5 (t3) -> 4.45e6 (t19) [C131/C136/C137 archives].
* At 30ep there is no hop trend in the P3 diagonal (C122 t17..t19
  `+0.8/+5.8/+1.4`) while 10ep and 30ep pass the gates [C136 archive].
* C074 10ep foundation pass (P0 8/10, P3 16/20); C101/C076/C074 all show
  readout-convention gains are horizon-dependent [C101/C074 archives].

## Implementation evidence (this round)

* `src/approach/h6_c140_vgr.py`: `flag_enabled`, `make_static_batches`,
  `pair_mse`, `RefitGate` (snapshot/restore, `observe`, `stats`),
  `telemetry_record`.
* Wiring in `src/approach/bicyc_lebt.py`: gate creation in both refit loops
  (map = `adapter` / `A_g`), per-epoch training-loss accumulation, `observe`
  after `lr_scheduler.step()`, `break` on stop, telemetry via `_apg_emit`.
  Flag declared in `h6_invariant_ops.py`, enabled on `H6-AR` only in
  `glia61/config.py`.
* Development-parent port identical to variant A: `h6_c122_avp.py`,
  `h6_c131_mgo.py`, their tests and wiring, verbatim from commit
  `f738b7b8a973`.
* Unit tests `tests/test_h6_c140_vgr.py`: 10 tests; local and independent
  server CPU runs pass.
* Telemetry counters: `vgr_active`, `vgr_total_epochs`, `vgr_epochs_run`,
  `vgr_stopped_early`, `vgr_best_epoch`, `vgr_best_val_mse`,
  `vgr_final_val_mse`, `vgr_final_train_mse`, `vgr_gap_last`, `vgr_gap_max`,
  `vgr_val_evals`, `vgr_val_batches`, `vgr_applied`.
