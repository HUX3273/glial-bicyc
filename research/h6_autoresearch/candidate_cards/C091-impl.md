# C091 — FSOR: full-support slow-Ca overlap reference for the D-router gate (implementation card)

- **cid**: C091
- **variant_key**: A (`variant_worktrees[0]`)
- **base**: `eb04bccd237c33d4325f4ee81015fb6b0e891713` (parent lineage C074 `3e2b5361`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

C074's thin-cell terminal losses (P0 t5/t9; P3 t8/t13/t14/t19) are
**cross-task absorption**: the candidate's within-task accuracy (`acc_taw`)
is at or above B0 on nearly every cell (P3 t19 +12.0, t8 +13.6, t14 +2.6),
yet old-class prototypes win the full argmin on those queries up to +15.0pp
more than B0.  One source is the D-router core/bridge gate:
`ov_old = _overlap(e_cur_old, e_old)` uses the soft-mask truncated energy
profile `e_old` returned by `build_full_discriminative_basis` (zero outside
the top `k_eff <= 12` modes).  `_overlap` clamps at `1e-12`, so on ≥52 of 64
modes `ov_old = sigmoid(>=20) = 1`: `core = ca_old*(1-ov_old) = 0`,
`bridge = ca_old`, `M_D = 0.15 + 0.55*ca_old` instead of the core value
`0.15 + 0.85*ca_old`.  The raw identity pin `1 - M_D` is therefore stronger
than the mask semantics intend on the bulk modes, keeping new-task features
inside the old-frame region.

## Mathematical mechanism

```
parent:  ov_old = _overlap(e_cur_old, e_old)                 # e_old == 0 outside top k_eff<=12
FSOR:    ov_old = _overlap(e_cur_old, v_old / sum(v_old))    # full-support slow-Ca share
         core = ca_old (1 - ov_old);  bridge = ca_old ov_old
         M_D  = floor_D + (1 - floor_D) core + bridge_D bridge
delta:   M_D' - M_D = (1 - floor_D - bridge_D) * ca_old * (ov_old - ov') = 0.30 ca_old (ov_old - ov') >= 0
```

- identical to the reference the A-side already uses:
  `ov_new = _overlap(e_cur_new, v_new / v_new.sum())`;
- reduces to the parent bit-for-bit when the flag is off;
- no new parameter, no task index, no class count, no protocol literal;
- `M_D ∈ [floor_D, 1]`; `ca_old == 0` modes unchanged.

## Code changes

- `src/approach/h6_c091_fsor.py` (new): `flag_enabled`, `full_support_reference`,
  `overlap`, `saturated_fraction`, `d_router_stats`, `fsor_telemetry`.
- `src/approach/h6_invariant_ops.py`: appended-last flag
  `use_full_support_overlap_ref: bool = False`.
- `src/approach/glia61/config.py`: flag enabled on the `H6-AR` entry only.
- `src/approach/lebt_controller.py`: `build()` computes `ov_old` against the
  full-support reference when the flag is on and fills
  `self._c091_fsor_stats`; parent arithmetic otherwise.
- `src/approach/bicyc_lebt_apg.py`: `pre_train_process` emits one
  `h6_c091_fsor` record per LEBT-active boundary via `_apg_emit`.
- `tests/test_h6_c091_fsor.py` (new): Verification Contract V1–V7.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "With the discriminative-basis router wired in, the D-router core/bridge gate is saturated to bridge on the >=52 modes outside the top-k_eff<=12 soft-mask support (e_old==0 -> log clamp -> ov_old==1), lowering M_D from floor_D+(1-floor_D)*ca_old to floor_D+bridge_D*ca_old and strengthening the raw identity pin; restoring the full-support slow-Ca overlap reference v_old/sum(v_old) (already used by the A-side ov_new) raises M_D by 0.30*ca_old*(1-ov') >= 0 and should relieve the cross-task absorption of new-task queries by old prototypes on the thin coverage cells.", "falsifier": "c091_ov_changed_frac == 0 or c091_md_delta_mean == 0 on every boundary (inert); or active telemetry yet any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or thin-cell absorption not reduced / coverage below parent.", "activation_counts": ["apg"], "effect_counters": {}} -->

## Falsifier summary

Inert (reference coincides with e_old); active but non-binding (six signed
deltas not all > 0 or coverage below 8/10 / 16/20); wrong direction
(absorption not reduced, coverage below parent); harmful (aggregate
regression).  Formal 10ep/30ep/200ep Gate verdicts are Controller-owned.
