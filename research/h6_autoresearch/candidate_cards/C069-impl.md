# C069 — TRD: Affine-Centroid-Consistent Transport Write (implementation card)

- **cid**: C069
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `14e1fdc2d40255765476832fdd9e8fb461056d5a`
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

The persistent cross-task competition deficit of the C015 lineage
(negative dgap change vs B0 with strongly positive within-task dtaw; thin cells
P0 t5/t9 and P3 t8/t13/t14/t19) is partly caused by a systematic per-boundary
translation discrepancy between the deployed boundary transport map `A_g` and
its own ridge-affine drift teacher `T_aff` on the stored old-class centres.
The discrepancy is copied into every transported class mean and compounds
additively over hops. Subtracting the measured mean discrepancy from every
transported class mean at the boundary state write is a pure translation gauge
fix and should lift the thin cross-task cells.

## Mathematical mechanism

(1) `e_c = A_g(mu_c) − (mu_c W + b)`; (2) `delta = (1/C) sum_c e_c`;
(3) `mu_c^{new} = mean(A_g(X_c)) − delta`. Pure translation drift -> delta ~ 0
(no spurious fire); constant map offset error -> removed exactly; centroid of
the transported state aligns with `mean_c T_aff(mu_c)` up to curvature. The
refit objective, optimizer, masks, covariance write and canonical readout are
untouched; `delta` is computed under `no_grad` and adds no parameters.

## Code changes

- `src/approach/h6_c069_trd.py` (new): `flag_enabled`, `centroid_shift`,
  `apply_debias`, `TRDTracker`, `make_record`.
- `src/approach/bicyc_lebt.py`: import + computation of `_trd_shift` after
  `adapter.eval()` and before the `no_grad` state write; `h6_c069_trd` record
  emitted via `_apg_emit`; write loop mean debiased via `apply_debias`
  (also the `adaptation_strategy=="mean"` branch).
- `src/approach/h6_invariant_ops.py`: `use_trd_transport_debias: bool = False`
  appended last to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: `use_trd_transport_debias=True` on the
  `H6-AR` entry only.
- `tests/test_h6_c069_trd.py` (new): Verification Contract V1–V8.

## Telemetry (activation / effect counters)

`h6_c069_trd` records via `_apg_emit`: `trd_calls` (=1 per boundary),
`trd_classes`, `trd_shift_norm`, `trd_shift_rel`, `trd_shift_cos_disp`,
`trd_resid_rms`, `trd_resid_rms_rel`.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The persistent cross-task competition deficit (dgap < 0 with dtaw > 0) of the C015 lineage is partly caused by a systematic per-boundary translation discrepancy between the deployed boundary transport map A_g and its own ridge-affine drift teacher T_aff on the stored old-class support, which compounds additively over hops; subtracting the measured mean discrepancy delta from every transported class mean at the boundary state write is a pure translation gauge fix that lifts the thin cross-task cells.", "falsifier": "trd_shift_rel ~ 0 on every LEBT-active boundary with unchanged metrics (inert), or verified non-zero trd_calls/trd_shift_rel yet any of the six P0/P3 10ep signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3), or a consistent thin-cell regression vs the C015 parent.", "activation_counts": ["trd_calls", "trd_classes"], "effect_counters": ["trd_shift_norm", "trd_shift_rel", "trd_shift_cos_disp", "trd_resid_rms_rel"]} -->

## Falsifier summary

Inert (trd_shift_rel ~ 0 with unchanged metrics); active-but-non-binding
(non-zero trd_calls/trd_shift_rel yet six signed deltas not all > 0 or coverage
below 8/10 / 16/20); harmful (consistent thin-cell regression vs C015).
Formal 10ep/30ep/200ep Gate verdicts are Controller-owned.
