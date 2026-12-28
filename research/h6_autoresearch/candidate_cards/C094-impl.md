# C094 — MRAA: Memory-Referenced Angular Anchor (implementation card)

- **cid**: C094
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `951d503c81e9c15eb8930eab2e484bed990d809b` (C074 TTFC + harness sync b54ff770)
- **parent**: C074 (`3e2b536147e670a70c746673df5307fc30363518`)
- **manual research**: `MR-20261228T092122Z-794da3` (binding)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The P3 coverage shortfall has two distinct modes: immediate acquisition deficit (t19,
t14) and post-training relative retention collapse (t13 immediate +2.4..+3.8 but terminal
-2.0..-3.0; t8 similar). C094 targets the retention mode with a mechanism that is not a
gradient-budget or clipping change (that is C093). The canonical readout classifies by
`(u - m_c)^T P_c (u - m_c)` on L2-normalised features/means; because `P_c` is built with
a `3 * diag_mean` ridge, it is close to identity and the readout is dominated by
`2(1 - cos(u, m_c))`. Yet the only stability anchor on the shared feature tensor is the
coordinate MSE `||D_g(z_new) - z_old||^2` through a freshly re-initialised distiller,
which never references the stored old-class means whose geometry the readout evaluates
(and dominates the shared feature gradient ~8-12:1 over routed CE/AC). A two-sided
memory-referenced angular anchor that keeps the current model's cosine profile to all
stored old-class means equal to the pre-task old-model profile on the current batch
preserves the readout-relevant relation to stored memory without pinning raw
coordinates.

## Mathematical mechanism

```
u_new = normalize(z_new)            # z_new = features (gradient path)
u_old = normalize(z_old)            # old_model(images), detached
m_c   = normalize(mu_c)             # stored old-class means, detached
s_new[i,c] = u_new_i . m_c,  s_old[i,c] = u_old_i . m_c
L_MRAA = (1/(B*n_old)) * sum_{i,c} (s_new[i,c] - s_old[i,c])^2
```

With the near-isotropic precision of the deployed readout,
`L_MRAA = (1/4) * mean_{i,c} (d_c(u_new_i) - d_c(u_old_i))^2` in the isotropic limit:
the term penalises the drift of the readout distances of current-task samples to every
stored old prototype relative to the old model. Positive-rescaling invariant
(`normalize=True`), invariant to duplicating old-class means, zero iff
`s_new == s_old`, gradient only through `z_new`, fixed unit weight
`ANCHOR_WEIGHT = 1.0`, no task index / class count / protocol literal. Active only on
LEBT-active tasks (`_distill_routed`), where stored old means exist.

## Code changes

- `src/approach/h6_c094_mraa.py` (new): `flag_enabled` (`GLIA_H6_C094=0` kill switch),
  `memory_referenced_anchor` (validation, detached targets, cosine-profile MSE, stats).
- `src/approach/bicyc_lebt.py`: import; `Appr._c094_mraa_term(t, z_new, z_old)` with
  per-task stats accumulator and exception safety; call in `_distill_routed` after
  `L_engram`; `kd = kd + _mraa_term`.
- `src/approach/bicyc_lebt_apg.py`: task-end `h6_c094_mraa` telemetry event via
  `_apg_emit` and accumulator reset in `post_train_process`.
- `src/approach/h6_invariant_ops.py`: appended-last `use_mraa_anchor: bool = False`.
- `src/approach/glia61/config.py`: enabled on the registered `H6-AR` entry (the
  Controller runs `--h6-variant H6-AR`); `H6-AR-MRAA` kept as an identical alias and in
  `candidate_h6_config_ids()`.
- `src/approach/pgq_state.py`: `VARIANT_TO_MODE["H6-AR-MRAA"] = "qmc_gaussian_closure"`.
- `tests/test_h6_c094_mraa.py`: 12 tests (flag gating, exact formula, zero condition,
  gradient path, scaling invariance, class-count averaging, shape validation, config
  identity, hook dispatch/stats/reset, inert without old classes, source wiring).

## Manual research response

- R1/R2: the two P3 failure modes are accepted as raw observations; C094 answers the
  retention question ("which acquired task advantages must be preserved in later
  training") with a memory-referenced angular anchor, not a gradient-enhancement or
  RGC/SPTR scaling; acquisition is addressed by the independent C093 (DABC).
- R3: acknowledged as C093's hypothesis; MRAA leaves clipping, loss weights, optimizer
  and lr untouched.
- R4: the user branch `candidate/H6-AR-DABC` belongs to C093; C094 is the independent
  second candidate required by the dual-candidate contract. Baseline identity caveat
  (`B0-H6WEIGHT` vs `Official-B0`) recorded, Controller-owned.
- R5: base already includes b54ff770; server CPU tests/regression run; formal 10ep
  seed0 P0/P3 is Controller-scheduled; no 30ep/200ep.

## Verification summary

- Local AST ok; server CPU (fresh dir `/tmp/h6_c093_task_c094_r1`, 7 payload files,
  SHA256 mismatches 0, remote AST rc=0): `tests/test_h6_c094_mraa.py` 12/12 OK (rc=0);
  15-module regression 108 tests, 107 pass, 1 pre-existing failure
  `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
  reproduced on pristine base `951d503c`; remote dir removed. Logs:
  `_evidence_C093/server_test_C094_r1.json`.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The canonical readout is cosine-to-prototypes while the only stability anchor on the shared feature tensor is a coordinate MSE through a fresh distiller that never references stored old-class means; a two-sided memory-referenced angular anchor matching the current model's cosine profile to all stored old-class means against the pre-task profile preserves readout-relevant memory geometry and reduces relative retention collapse of acquired tasks without blocking acquisition.", "falsifier": "c094_mraa_batches == 0 or c094_mraa_loss_sum == 0 on every task (inert); or verified active MRAA telemetry (c094_mraa_batches > 0, c094_mraa_loss_sum > 0, c094_mraa_pairs > 0) yet any of the six P0/P3 10ep/30ep signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or retention cells t13/t8 and F_last fail to improve while aggregates move.", "activation_counts": ["apg", "lebt"], "effect_counters": {"c094_mraa_batches": 1.0, "c094_mraa_pairs": 1.0, "c094_mraa_loss_sum": 1e-09}} -->

## Falsifier summary

Inert (term never fires); active but non-binding at 10ep seed0 (any signed delta <= 0 or
coverage below 8/10 / 16/20); wrong side (aggregates move but t13/t8 retention or F_last
does not improve); over-constraint (immediate cells degrade); or 30ep/200ep gate failure
after a 10ep pass. Formal Gate verdicts are Controller-owned.
