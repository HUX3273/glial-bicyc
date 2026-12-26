<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The deployed readout precision is built from raw-feature covariances while the readout compares L2-normalised features; projecting each stored covariance onto the tangent space at the class mean direction (Pi Sigma Pi) before shrink_cov -> norm_cov -> inv yields the marginal tangent precision, preserves the tangent second moment, and makes the old-class metric exactly invariant to transport-induced radial covariance inflation, improving terminal retention of transported old tasks.", "falsifier": "If any LEBT-active task lacks a c054_tprc record with fallbacks==0 and precision_rel_change>0, the mechanism is an empty op; if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or 30ep seed0 fails any signed delta/coverage threshold, or old-task terminal deltas do not improve relative to the parent, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

# C054 — TPRC: Tangent-Projected Readout Covariance (implementation card)

- **Candidate ID:** C054 (variant B)  **Parent:** C015 / H6-AR lineage  **Base:** `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`
- **Direction:** autonomous open_direction; readout-state geometry
- **Status:** IMPLEMENTATION_READY (formal gates are Controller-owned)

## Hypothesis (short)

The canonical readout compares `normalize(x)` with `normalize(mu_c)` and therefore only evaluates the
tangent block of `covs_inverted[c]`, but that precision is built from the stored RAW-feature covariance.
Its radial component along `u_c = mu_c/||mu_c||` (feature-norm variance and radial-tangent covariance)
enters the tangent block as a Schur-complement term (precision conditioned on the discarded radial
coordinate) and is inflated by boundary transport along the chain (trace P0 273.6->605.2, P3
325.8->1984.6 at 30ep). TPRC replaces `covs[c]` by `Pi_c Sigma_c Pi_c` before the unchanged
`shrink_cov(.,3) -> norm_cov -> inv` pipeline: marginal tangent precision, tangent second moment preserved
exactly, metric exactly invariant to radial inflation.

## Code map

- `src/approach/h6_c054_tprc.py` (new): `tprc_enabled(cfg, lebt_active)`, `tangent_project_covariance`
  (`Pi Sigma Pi`, `radial_fraction`, `trace_ratio`, degenerate-mean fallback, non-finite raises).
- `src/approach/bicyc_lebt_apg.py`: `__init__` flag; `pre_train_process` sets
  `_c054_tprc_active = tprc_enabled(cfg, lebt_active)` (state gate, no task index);
  `_c054_recompute_readout_precision()` mirrors the parent `train_loop` precision construction with the
  tangent-projected covariances and rewrites ONLY `self.covs_inverted`; `post_train_process` calls it before
  any eval and emits a `c054_tprc` record into `apg_s*.jsonl`.
- `src/approach/h6_invariant_ops.py`: appended `use_tangent_readout_covariance: bool = False`.
- `src/approach/glia61/config.py`: `H6-AR` sets `use_tangent_readout_covariance=True` only.
- `tests/test_h6_c054_tprc.py`: 7 CPU contract tests.

## Invariants

`self.covs`, `self.covs_raw`, `self.means` are untouched -> QMC transport clouds, LEBT `C_slow`/`P_A`/`P_D`/
`W_cyc`, APG support confidence and the separability gate stay parent-identical. Pre-LEBT tasks
(`lebt_active=False`) keep the parent precision -> rows 0..4 bit-identical to the parent. All training losses
are untouched.

## Verification (server CPU, independent copy)

5 payload files SHA256-verified (0 mismatches); AST rc=0; `tests/test_h6_c054_tprc.py` 7/7 OK;
13-module related regression 95/95 OK; remote temp dir removed. No GPU/training run by Worker.

## Formal experiment plan (Controller-owned)

10ep seed0 v3_strict (P0/P3) -> 30ep seed0 -> 200ep seeds [0,1]; audit `diag/apg_s0.jsonl` for one
`c054_tprc` record per routed task with `tprc_enabled=1`, `n_classes == seen classes`, `fallbacks == 0`,
`radial_fraction_mean > 0`, `precision_rel_change > 0`.

## Falsifiers

Dispatch invalid (missing `c054_tprc` record, `fallbacks>0`, or `precision_rel_change==0` everywhere, or
pre-LEBT rows changed); 10ep seed0 fails any signed delta or coverage (P0<8/10, P3<16/20); old-task terminal
deltas do not improve relative to the parent while active; 30ep seed0 fails any delta or coverage threshold;
200ep seeds [0,1] mean deltas not all >0 or per-seed coverage <80%.
