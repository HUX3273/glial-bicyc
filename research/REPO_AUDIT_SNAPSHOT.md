# Repository audit snapshot (Stage 0, CYCLE-01-FULL-EXECUTION)

Generated from the **actual working tree**, not from the Brain snapshot. The Brain snapshot
(`0aca7e52`, 45 tracked files, `STRUCTURALLY_CLEANED / RUNTIME_VALIDATION_PENDING`) is stale:
this branch has continued through R121–R142 and now has more files and closed runtime evidence.

| item | value |
|---|---|
| branch | `executor/h6-autoresearch` |
| HEAD | `7e0805edc1543d498d6afd7b9b9939bb2699e382` |
| tree | `f93e16082f31f86a783abe762890048b598d4881` |
| tracked files | 239 |
| `FROZEN_H6_EFF` recomputed SHA256 | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| `FROZEN_H6_EFF` keys | 27 |

## Gate 0 status in this campaign (already closed, evidence in the repo)

* 200ep × 3 seeds raw lower-triangular matrices recovered for H6-RESET and both official B0 arms;
  all three metrics recomputed with the single canonical evaluator in `src/official_metrics.py`.
* environment manifest, data identity, source manifests and per-run config hashes are on the server;
  bit-reproducibility verified across two commits (`53c0a114…` acc_tag sha256).
* the earlier historical claim (`A_inc = 67.593`) was corrected to the canonical value (66.026);
  the old summary is retained, not overwritten.
* **acceptance baseline**: the hyperparameter-matched official B0 (`B0-H6WEIGHT`, lambda_bi 2.95),
  not the paper-default 5.0 run (R137). This is now the default in `final_verdict.py`.

## Actual function signatures (extracted with ast, current files)

### `fsccl74/run_h6_reset.py`
```
  40  utc()
  44  write_json(path, obj)
  53  sha256_bytes(data)
  57  check_repo(repo)
  65  source_manifest(repo)
  81  patch_eval_official()
  86  official_eval(self, t, val_loader)
 104  collect_matrix(acc_tag_path, k, n_i)
 121  find_acc_tag(run_dir)
 128  parse_audit(path)
 153  main()
```

### `src/approach/bicyc_lebt_apg.py`
```
  55  __init__(self)
 151  pre_train_process(self, t, trn_loader)
 162  post_train_process(self, t, trn_loader)
 170  _build_task_conditioned_basis(self, t, trn_loader)
 237  _apg_frac_gain(self)
 255  _current_operator(self)
 273  _build_old_class_basis(self)
 292  _apg_emit(self, record)
 298  adapt_distributions(self, t, trn_loader, val_loader)
```

### `src/approach/bicyc_lebt.py`
```
  61  ca_protect_gate(dists, ca_states, beta)
  94  __init__(self)
 137  _budget_gain(self, t)
 153  begin_task(self, t)
 174  _law(self, q)
 211  observe(self, g_cls, g_kd)
 242  observe_param(self, metrics)
 260  observe_drift(self, old_mu, old_cov, new_mu, new_cov, task, apply)
 356  scale(self)
 364  __init__(self)
 477  pre_train_process(self, t, trn_loader)
 519  _task_scale(self, t)
 532  _frac_gain(self)
 548  _ln_scale(self, features)
 559  distill_bidirectional(self, t, base_loss, features, distiller, adapter, images)
 585  _distill_bidirectional_raw(self, t, base_loss, features, distiller, adapter, images)
 608  adapt_distributions(self, t, trn_loader, val_loader)
 629  eval(self, t, val_loader)
 659  create_distributions(self, t, trn_loader, val_loader, num_classes_in_t)
 772  _distill_routed(self, t, base_loss, features, distiller, adapter, images)
 921  _adapt_routed(self, t, trn_loader, val_loader)
 982  d_routed(u, _D, _P)
1181  _transport_overlap(self, A_g, means, covs, n_per)
1219  _transport_separability(self, A_g, means, covs, n_per)
1252  _reactivation(self, z_new, means, inv_covs)
1259  _evaluate_raw_gate(self, t, val_loader)
```

### `src/approach/bicyc_apg.py`
```
  60  apg_gate_open(n_old, need, end_task, t)
  72  extra_parser(args)
  92  __init__(self)
 238  pre_train_process(self, t, trn_loader)
 337  _current_operator(self)
 368  _apg_gate_open(self, t)
 384  _route_features(self, features, t, P_np)
 426  _kd_hook(grad)
 438  _apg_param_norm(params)
 446  _apg_group_params(param_groups, names)
 452  _apg_is_profile_batch(self, batch_idx, num_batches)
 455  _apg_capture_gradients(self, param_groups, batch_idx, num_batches)
 491  _apg_capture_postclip(self, param_groups)
 498  _apg_capture_updates(self, param_groups)
 510  _apg_open_log(self)
 518  _apg_emit(self, record)
 542  _apg_batch_record(self, t, epoch, batch, q, P_np, probe_cls, probe_kd, refreshed_delta)
 587  _stage_a_flat_grad(loss, params)
 597  _stage_a_feature_stats(self, features)
 609  _stage_a_capture_old_val(self, t, val_loader)
 640  _stage_a_old_val_risk(self)
 716  _stage_a_pre(self, cls_loss, kd_loss, flat_params, t, epoch, batch, features)
 748  _stage_a_post(self, rec, features_before, features_after, cls_loss_after)
 777  _save_func_checkpoint(self, t, epoch)
 814  train_backbone(self, t, trn_loader, val_loader, num_classes_in_t)
 936  _ce_loss_fn(z_)
```

### `src/approach/dose_schedule.py`
```
  43  frac_dose(mode, kappa, n_old, n_new)
  62  is_reference(mode, kappa)
```

### `src/approach/h6_invariant_ops.py`
```
  84  compute_effective_rank(features, eps)
  98  safe_sym_eigh(mat, eps)
 117  __init__(self, cfg)
 124  update_and_get_gates(self, features, num_seen_classes, task_idx_fallback)
 158  __init__(self, cfg)
 164  step_and_check(self, z_curr, z_anchor, epoch_idx, batch_idx, legacy_refresh_epochs)
 190  __init__(self, cfg, legacy_k, floor_a, floor_d, bridge_d)
 200  extract_subspace_and_weights(self, z, labels, grad_z)
 251  build_routed_projections(self, u_old, w_old, u_new, w_new)
 269  __init__(self, cfg, base_lambda_bi, base_lambda_cyc)
 276  compute_effective_lambda_bi(self, num_new_classes, num_old_classes)
 284  forward(self, z_old, z_new, a_old_to_new, d_new_to_old, num_new_classes, num_old_classes, linear_A, linear_D)
 316  __init__(self, cfg)
 321  transport_and_shrink_covariances(self, old_covs, transform_matrix, hop_counts, sample_counts, min_eig)
 346  compute_angular_scc_and_separation(self, z_old, z_new, old_means_prev, old_means_curr)
 370  __init__(self, cfg, legacy_old_k, legacy_blend)
 376  get_adaptive_old_k(self, num_old_classes)
 385  compute_calibrated_bayes_logits(self, features, means, covs, hop_counts, num_old_classes)
 415  fuse_readout_logits(self, bayes_logits, raw_mahal_logits, g_apg)
 435  __init__(self)
 439  log_task_diagnostics(self, task_id, num_seen_classes, features, covs, logits, targets, num_old_classes, linear_A, linear_D)
```

## New module status

* `src/approach/h6_invariant_ops.py`: Brain reference implementation transcribed verbatim;
  all switches default OFF; **not wired into any training path** (wiring is the next Stage 0 step).
* `tests/test_h6_invariant_ops.py`: 6 smoke tests; run on the server with torch 3.10:
  `PYTHONPATH=/tmp/h6smoke python -m unittest test_h6_invariant_ops -v` -> **6/6 OK**,
  covering legacy fallbacks, n_old in {0,5,10,50,95}, fp32/fp16, forward and backward.
* `FROZEN_H6_EFF` and its hash are unchanged by this addition.

## Protocol label conflict to resolve before Stage 1

The Brain directive defines **P1 = B0_T10, P2 = B0_T20, P3 = B50_T10**. The existing campaign
uses **P0 = T10** and **P3 = T20**. Existing P3 is therefore the Brain P2, and the Brain P3
(warm-start 50 + 10×5) is a genuinely new protocol not yet pre-registered in this branch. I will
not silently redefine P3: the mapping and the new protocol need to be added as an explicit
registry migration before any C001–C007 screening run.


## R144 update — protocol ruling and CYCLE-01 wiring (Stage A)

**Protocol IDs are LOCKED to the existing ledger; nothing renamed.** The temporary
P1/P2/P3 labels from the previous directive are withdrawn. Final mapping:

| ID | definition | state |
|---|---|---|
| `P0` | CIFAR-100 cold-start B0_T10 (10x10) | unchanged, 3 budgets complete |
| `P3` | CIFAR-100 cold-start B0_T20 (20x5) | unchanged, 3 budgets complete |
| (next free) | warm-start B50_T10 (50 base + 10x5) | NEW, to be pre-registered before any run |

`P4` is occupied in the ledger by the withdrawn T5 protocol (15 archived rows),
so the warm-start protocol will take the next unused id, not P4. No code or CSV
ID was renamed. Acceptance baseline remains `B0-H6WEIGHT` (lambda_bi 2.95), the
default of `final_verdict.py`; H6-RESET canonical A_inc=66.026 stays diagnostic.

**Wiring completed (all switches default OFF = `--h6-variant legacy`).**

* `config.py`: `candidate_h6_config()` / `candidate_h6_config_ids()` registry for
  C001..C007, added AFTER `FROZEN_H6_EFF`. The frozen dict and its hash are
  untouched (recomputed on site: `2d93f81d...b287`).
* `run_h6_reset.py`: `--h6-variant` (default `legacy`). In legacy mode NO new key
  enters `run_cfg`, `cand_keys`, or argv -> `run_config_hash` is bit-identical to
  historical runs. Telemetry path env is set only for non-legacy variants.
* `h6_invariant_ops.py`: added `H6InvariantHooks` facade. With cfg=None it builds
  nothing, writes nothing and every method returns None/"not enabled".
* `bicyc_lebt_apg.py`: facade constructed in `__init__`; structural gate hook in
  `pre_train_process` (gates computed but LEBT activation override deliberately
  deferred to Brain review); adaptive `OLD_K` wired at `_build_old_class_basis`
  (the real OLD_K=16 site); telemetry.json persisted in `post_train_process`.
* `bicyc_lebt.py`: scale-normalised lambda_bi wired at `distill_bidirectional`
  (real loss entry); covariance-conditioning telemetry at the `_adapt_routed`
  adaptation point.

**Three audited divergences from the Brain snapshot (wired to real anchors).**

1. Bayes readout lives in the official base class (`bicyc.py::_safe_mvn`/`eval`);
   APG performs gradient routing, not logit readout. Module 5's
   `calibrated_logits`/`fuse_logits` are exposed on the facade but NOT inserted
   into a readout that does not exist at that site — insertion point needs the
   Brain's line-by-line decision.
2. `task_scales` length-10 overflow is already fixed in `_task_scale()` (index-safe,
   neutral 1.0 past the list); no crash in T20.
3. LEBT/APG absolute-index gates already have state-based alternatives in this
   branch (C18 ready/count, C21 count, C25 energy, C28 apg count/never). C001's
   PR-based continuous gate is an ADDITIONAL rule, not a replacement of an
   unguarded hard-coded index.
