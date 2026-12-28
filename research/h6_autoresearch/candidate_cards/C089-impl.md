# C089 — RGC-APG (Version-Bound) Implementation Card

- **candidate_id**: `C089` (variant_key **A**, `variant_worktrees[0]`)
- **base commit**: `a0337b1ed6ceb72d6ee62127c1325c2e5c2af1e9` (parent lineage C074 `3e2b5361`; source tree identical to C074, harness synced)
- **kind**: evolve (failed reference C087; sibling C088; parent C074)
- **manual research**: `MR-20261228T064421Z-c19005` (binding)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR's APG plastic-channel operator `P_t` protects old-class directions but
cannot distinguish reliable current-task discriminative directions from noisy
or weakly supported ones; it attenuates the CE+AC feature gradient on
directions the current task still needs (C076: CE retention ~85% vs KD 100%,
CE/KD ratio falling to ~0.86 late in P3). RGC-APG estimates split-half
current-task Fisher bases over a 10-step window, measures their principal-angle
consensus `D`, and applies a trace-normalized within-class metric `H` only on
the residual `R = I - D`, scaled by the reliability mass `gamma`. Every batch
composes the **live** parent `P_t` with the immutable window metric:
`C_t = H^{1/2} P_t H^{1/2}`. Window version and batch snapshot ID are separate
clocks; version/tensor mismatches fail closed before backward.

## Code changes

- `src/approach/h6_rgc_apg.py` (new): `RGCSnapshot`, `build_snapshot`,
  `RGCTracker` (10-step window, monotonic version, task reset), `bind_parent`,
  `_RGCGradient`, `route_gradient_snapshot`.
- `src/approach/bicyc_apg.py`: `_route_gradient` extension point; `_route_features`
  uses it for CE/AC; `_apg_batch_record` copies `rgc_*` probe fields;
  `train_backbone` calls `_rgc_after_optimizer_step` only after
  `optimizer.step()` and `self._apg.form(...)`; emits per-batch records while
  tracker active.
- `src/approach/bicyc_lebt_apg.py`: creates `RGCTracker` when
  `use_rgc_apg_version_bound` or alias `RGC-APG`; `_current_parent_operator`
  keeps the complete H6 parent; `_current_operator` rebinds live parent per
  batch; `_route_gradient` verifies snapshot version/tensor and routes through
  one immutable snapshot; `_rgc_after_optimizer_step` observes after
  optimizer/APG update; `h6_rgc_*` telemetry.
- `src/approach/glia61/config.py`: `H6-AR` entry enables
  `use_rgc_apg_version_bound=True` (official stable `candidate_variant`);
  `RGC-APG` kept as identical alias; `candidate_h6_config_ids()` includes it.
- `src/approach/h6_invariant_ops.py`: appended-last flag
  `use_rgc_apg_version_bound: bool = False`.
- `src/approach/pgq_state.py`: registers `RGC-APG` in `VARIANT_TO_MODE`.
- `src/approach/bicyc_lebt.py`, `src/approach/lebt_controller.py`,
  `fsccl74/run_h6_reset.py`: H6-AR-only guard parity for the `RGC-APG` alias.
- `tests/test_h6_rgc_apg.py` (new): algebra, cadence, task reset, live-parent
  rebind, exact autograd, production override, fail-closed mismatch, H6-AR
  flag and PGQ registration.

## Manual requirements

All 11 points of `MR-20261228T064421Z-c19005` are addressed in
`research/h6_autoresearch/variants/C089/research_spec.md` §7 and
`research_evidence.md` §1. One interface conflict is resolved explicitly:
the manual's `GLIA_H6_VARIANT=RGC-APG` launch would not activate under the
official `candidate_variant=H6-AR`; the mechanism is therefore enabled on the
`H6-AR` entry (with `RGC-APG` alias identical). CPU tests are executed in
this round; no 30ep/200ep run is requested.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's APG plastic-channel parent operator P_t is built from persistent old-class geometry and cannot separate reliable current-task discriminative directions from noisy or weakly supported ones; a split-half Fisher principal-angle reliability gate D with complementary within-class metric H on R=I-D, composed per batch as C_t=H^{1/2}P_tH^{1/2}, restores conditioned plastic updates on the residual while leaving the parent untouched on reliable directions.", "falsifier": "Inert if rgc_version=0 or rgc_bound_batches=0 on a cell; otherwise any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or any rgc_version_mismatches > 0 / routed tensor mismatch, or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"rgc_bound_batches": 1, "rgc_version": 1}} -->
