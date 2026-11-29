# R1-S3 Bug/Fix Log

Every entry records: reproduction, root cause, failing test before the fix,
passing test after the fix, whether mathematical update semantics changed, and
whether earlier runs must be invalidated.

## B1 — APG β was hardcoded to 10.0

- **Reproduction:** `bicyc_apg.py` constructed `APG(..., beta=10.0, ...)` and
  `extra_parser` had no β argument. `--apg-beta 1` was rejected.
- **Root cause:** R1-S only needed the frozen β=10 reference; the constructor
  was never parameterized.
- **Before:** `--apg-beta` unknown; C2/C3 β=1/3 could not be launched.
- **After:** `--apg-beta` (default 10.0) reaches `APG(beta=...)`; default runs
  and old B0–B4 configs are unchanged.
- **Semantics:** no change at default 10.0. β=1/3 are new configuration IDs
  (C2b1/C2b3/C3b1/C3b3/C4b1/C4b3/C5b1); no old result is relabeled.
- **Rerun:** none of R1-S; new arms only.

## B2 — Per-group gradient/update ledger added

- **Reproduction:** R1-S diagnostics only had feature-path `grad_cls` and
  `grad_distill` norms; there was no per-parameter-group ledger to detect
  accidental coupling.
- **Root cause:** instrumentation gap, not a mechanism bug.
- **Before:** no group-level gradient/update data.
- **After:** `_apg_capture_gradients/postclip/updates` sample four semantic
  groups every 100 batches and at the last batch; records are in the existing
  APG JSONL under `param_groups`.
- **Semantics:** none; it only reads `p.grad` and `p.data` and clones at sample
  points. No RNG, no gradient write.
- **Rerun:** none.

## B3 — LEBT `glial_diag` did not report P_D

- **Reproduction:** `glial_diag(t)` reported `P_A_trace` but not `P_D`; the
  transport audit needs both routers.
- **Root cause:** diagnostic omission.
- **Before:** `P_D` only in `records`, not in the per-task JSONL.
- **After:** adds `P_A_fro`, `P_D_trace`, `P_D_fro`.
- **Semantics:** none.
- **Rerun:** none.

## B4 — LEBT `probe()` silently dropped unregistered keys (local vs server)

- **Reproduction:** server R1-S copy has `lst = self._ecafr_probe.get(key)`;
  an unregistered ECAF-R3 key such as `r3_edge` was dropped. Local branch has
  a lazy `setdefault` fix.
- **Root cause:** probe registry was pre-populated for older keys only.
- **Before:** missing loss-scale entries in ECAF diagnostics.
- **After:** local controller uses lazy dict creation; mechanism losses and
  gradients are unchanged. Server R1-S3 copy was synchronized to the local
  version for this round.
- **Semantics:** diagnostics only.
- **Rerun:** no R1-S mechanism rerun required; C1 is rerun on the synchronized
  worktree so the formal table uses one code version.

## B5 — C5 naive adapter hook

- **Reproduction:** APG only routed the backbone feature tensor. LEBT's adapter
  phase is a separate optimizer, so a C5 that only routed `features_kd` would
  not be "APG on all LEBT trainable updates".
- **Root cause:** functional definition gap, not a crash.
- **Before:** `lebt_apg_naive` would differ from C3 only on the backbone KD
  feature gradient.
- **After:** C5 sets `ctl.apg_adapter_operator = P`; `_adapt_routed` applies
  `route_gradient(A_g(z_old), P)` before the adapter MSE. C3/C4 do not set the
  attribute, so their adapter path is bit-for-bit the original LEBT path.
- **Semantics:** C5 is a diagnostic arm; C3/C4 unchanged. This is a new
  configuration ID, not a fix to an old arm.
- **Rerun:** C5 only.

## B6 — No algorithm-semantic bug found in the audited path

The audit found no evidence that LEBT's `P_A/P_D` silently modify backbone
parameters, that APG is applied twice, that transport gradients are zeroed, or
that `optimizer.step()` order differs from the official loop. No R1-S run is
invalidated by a mechanism bug. The only code-version difference relative to
the R1-S server copy is the diagnostics-only `probe()` fix (B4); C1 is rerun to
avoid mixing code versions.
