# C093 — DABC: Dominance-Aware Block Clipping (implementation card)

- **cid**: C093
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `951d503c81e9c15eb8930eab2e484bed990d809b` (C074 TTFC + harness sync b54ff770)
- **parent**: C074 (`3e2b536147e670a70c746673df5307fc30363518`)
- **manual research**: `MR-20261228T092122Z-794da3` (binding)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR clips the concatenated gradient of `model + criterion + distiller + adapter` into
one global L2 ball (`clip_grad_norm_(flat_params, 1.0)`). On P3 late tasks the private KD
modules (distiller + adapter) carry much larger pre-clip gradient norm than the shared
model + classifier block (C089/C090 telemetry: private > shared on ~95% of P3 profile
rows; shared post-clip norm mean 0.355, task 13 0.262, task 19 0.249), so the shared
representation's update budget is starved and immediate acquisition on recurring thin
cells (t19/t14) is suppressed. DABC reallocates the *same* global trust-region bound only
when the private block dominates: each block is capped at `tau/sqrt(2)`. When the shared
block dominates, or the combined norm is inside the ball, the exact parent global clip is
used. Loss, optimizer, learning rate, schedule, masks, transport, anchors and readout are
unchanged.

## Mathematical mechanism

```
g_S = grad_{model,criterion} L,  g_P = grad_{distiller,adapter} L
n_S = ||g_S||, n_P = ||g_P||, n = sqrt(n_S^2 + n_P^2), tau = 1.0
n <= tau                      -> no clip (exact no-op)
n > tau, n_P <= n_S           -> parent global clip min(1, tau/(n+1e-6)) g
n > tau, n_P > n_S > 0        -> r = tau/sqrt(2); g'_S = min(1, r/n_S) g_S; g'_P = min(1, r/n_P) g_P
```

Norm bound: `||g'_S||^2 + ||g'_P||^2 <= 2 r^2 = tau^2`. Continuity at `n_P = n_S`:
`tau/n = tau/(sqrt(2) n_S) = r/n_S`. Isotropic per block; no new tuned scalar.

## Code changes

- `src/approach/h6_dabc_clip.py` (new): `validate_parameter_partition`,
  `dominance_aware_block_clip` (full per-batch trace; raises on bound violation or
  non-finite gradients).
- `src/approach/bicyc_apg.py`: `_clip_training_gradients` replaces the single global clip
  in `train_backbone` when `use_dominance_aware_block_clip` is on (flag off = exact
  parent path); per-batch `dabc_clip` trace in `_apg_batch_record`; per-task
  `h6_dabc_task_summary` event; `param_groups.clip_scale` tagged reference under DABC.
- `src/approach/h6_invariant_ops.py`: appended-last `use_dominance_aware_block_clip: bool = False`.
- `src/approach/glia61/config.py`: enabled on the registered `H6-AR` entry (the Controller
  runs `--h6-variant H6-AR`); `H6-AR-DABC` kept as an identical alias and in
  `candidate_h6_config_ids()`.
- `src/approach/pgq_state.py`: `VARIANT_TO_MODE["H6-AR-DABC"] = "qmc_gaussian_closure"`.
- `tests/test_h6_dabc_clip.py`: 12 tests (geometry, boundary, no-op, partition,
  non-finite, config identity, production dispatch, batch identity, legacy inertness).

## Manual research response

- R1/R2: the two P3 failure modes (immediate acquisition vs relative retention collapse)
  are accepted as raw observations; C093 addresses the acquisition/shared-budget side and
  leaves the retention side to the independent Candidate B (C094, MRAA), not to a second
  gradient-budget tweak.
- R3: DABC rule implemented exactly (same total bound, only private-dominant branch
  changes, exact fallback otherwise).
- R4: user branch `candidate/H6-AR-DABC` HEAD `a09a261b` ported onto base `951d503c`
  (src/approach + tests identical to C074; harness b54ff770 already present); activation
  adapted to the live Controller variant `H6-AR` (same pattern as C089's port of the
  RGC-APG branch); baseline-identity caveat (`B0-H6WEIGHT` vs `Official-B0`) recorded,
  Controller-owned, not altered.
- R5: tests, foundation tests and regression run on server CPU; partition/norm/config
  invariants asserted; formal 10ep seed0 P0/P3 is Controller-scheduled; no 30ep/200ep.

## Verification summary

- Local AST ok; server CPU (fresh dir `/tmp/h6_c093_task_c093_r1`, 6 payload files,
  SHA256 mismatches 0, remote AST rc=0): `tests/test_h6_dabc_clip.py` 12/12 OK (rc=0);
  15-module regression 108 tests, 107 pass, 1 pre-existing failure
  `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
  reproduced on pristine base `951d503c`; remote dir removed. Logs:
  `_evidence_C093/server_test_C093_r1.json`.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's single global L2 clip over model+criterion+distiller+adapter lets private KD gradients dominate the shared update budget on P3 late tasks; dominance-aware equal-radius (1/sqrt(2)) reallocation of the same global bound only when private dominates restores shared acquisition without increasing the total step budget.", "falsifier": "private_dominant_fraction == 0 or mean_shared_scale == mean_global_reference_scale on every task (inert); or verified active DABC telemetry (batches > 0, private_dominant_fraction > 0, max_global_post_norm <= 1) yet any of the six P0/P3 10ep/30ep signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or global_post_norm > 1 + 1e-5 on any batch.", "activation_counts": ["apg", "lebt"], "effect_counters": {"batches": 1.0, "private_dominant_fraction": 1e-06, "max_global_post_norm": 1e-06}} -->

## Falsifier summary

Inert (DABC never fires); active but insufficient at 10ep seed0 (any signed delta <= 0 or
coverage below 8/10 / 16/20); retention trade-off (immediate cells improve but F_last or
t13/t8 relative retention worsens); bound violation; or 30ep/200ep gate failure after a
10ep pass. Formal Gate verdicts are Controller-owned.
