# H6 Current Architecture (source-level reference)

Referenced candidate scope: `src/approach`, `fsccl74/run_h6_reset.py`, `tests`,
`research/h6_autoresearch`.  Protected/immutable: `tools/autoresearch/*`,
`src/official_metrics.py`, `src/datasets/dataset_config.py`,
`fsccl74/run_b0_official.py`.  The repository itself is the source of truth;
read the actual files before designing a mechanism.  Reading discipline: read only modules, callers, state read/write sites, gradient paths and tests relevant to this candidate (plus both sides for cross-module changes); never re-scan all of src/approach or treat this overview as code.

## Entry and arm identity
- `fsccl74/run_h6_reset.py` constructs the H6 arm; `--h6-variant H6-AR` is the
  current research entry. The QMC-GC + C003 discriminative LEBT basis + native
  APG ON combination is a historically selected **working foundation**, not a
  proven optimum, immutable architecture, or mandatory parent for every future
  candidate. Re-check its exact source ancestry and compare it with other valid
  H6-internal bases when task evidence warrants it. A task's supplied parent
  SHA is an implementation starting point, not evidence that the parent is the
  best scientific foundation. Any algorithm change must preserve the registered
  variant key `GLIA_H6_VARIANT` identity for the official metrics audit.

## Mechanism modules (inspect current code for exact signatures)
- `src/approach/bicyc_lebt.py`, `bicyc_lebt_apg.py`: boundary-local A-map /
  optimizer continuity, LEBT basis geometry, native APG routing.
- `src/approach/pgq_state.py`: prototypical Gaussian queue state, support
  routing, old-class Gaussian transport and moment accumulation.
- `src/approach/` may contain additional modules added by candidates; read the
  current diff from the foundation rather than relying on this summary.
- `fsccl61/pipeline` / `fsccl74`: training pipeline and evaluation glue; do
  not edit these unless explicitly inside approved mutable scope (only
  `fsccl74/run_h6_reset.py` is approved).

## Evaluation identity
- Canonical metrics are recomputed from raw task-level `acc_tag` matrices by
  `src/official_metrics.py`; `metric_definition_version` and `frozen_base_hash`
  live in `tools/autoresearch/stage_config.json`.
- Mechanism telemetry (`diag_counts`) must show that the new term is actually
  non-zero (activation counters plus effect counters on every per-seed cell).
- Candidate card must declare `<!-- H6_MECHANISM_EVIDENCE {...} -->` with
  hypothesis, activation_counts, effect_counters and falsifier.

## Known engineering pitfalls from earlier candidates
- Optimizer/scheduler reset and per-boundary step partition differ between
  protocols (P0 9x255 vs P3 19x120); mechanism must be protocol-generic.
- Fit/apply support mismatch (fitting A on current-task pairs then applying to
  old-Gaussian support) produced regressions; check support extrapolation.
- Scalar search_score can look positive while one protocol regresses; gates
  evaluate all six protocol-metric cells.
- Evidence sync uses branch `autoresearch-evidence`; live status uses branch
  `autoresearch-live`; never edit historical bundles.
