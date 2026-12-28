# C092 — CMG: old-prototype competition margin on current-task features (implementation card)

- **cid**: C092
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `eb04bccd237c33d4325f4ee81015fb6b0e891713` (parent lineage C074 `3e2b5361`)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

C074's thin-cell terminal losses (P0 t5/t9; P3 t8/t13/t14/t19) are
**cross-task absorption**: within-task accuracy (`acc_taw`) is at or above
B0 on nearly every cell (P3 t19 +12.0, t8 +13.6, t14 +2.6, t13 0.0; P0 t9
0.0) yet stored old-class prototypes win the full argmin on those queries by
up to +15.0pp more than B0.  During LEBT-active training nothing asks a
current-task feature to be closer to its own class centroid than to the
nearest stored old prototype in the readout's own metric; the only terms
touching the feature tensor are the APG-routed CE/AC channel and the KD
anchor (a raw coordinate pin on the plastic modes of `P_D`).

## Mathematical mechanism

```
u_i      = normalize(z_i)                          (differentiable)
m_c      = normalize(mu_c),  P_c = covs_inverted[c] (detached)
d_old,i  = min_{c<=n_old} (u_i - m_c)^T P_c (u_i - m_c)
mhat_c   = normalize(running mean of current-class features)  (detached)
d_own,i  = (u_i - mhat_{y_i})^T P_bar (u_i - mhat_{y_i}),  P_bar = mean_c P_c
L_CMG    = mean_i relu(d_own,i - d_old,i)          (margin 0, weight 1.0)
total_loss += L_CMG
```

- one-sided hinge: zero (and zero gradient) whenever the sample already
  satisfies the margin; gradient flows only through `u_i`;
- exact canonical readout geometry (normalized features/means,
  `covs_inverted`); no tuned scalar, no task index, no class count, no
  protocol literal; flag off -> bit-identical parent.

## Code changes

- `src/approach/h6_c092_cmg.py` (new): `flag_enabled`, `update_running`,
  `running_directions`, `competition_margin_loss`.
- `src/approach/h6_invariant_ops.py`: appended-last flag
  `use_competition_margin: bool = False`.
- `src/approach/glia61/config.py`: flag enabled on the `H6-AR` entry only.
- `src/approach/bicyc_lebt_apg.py`: `_c092_competition_margin` hook (gates,
  per-task running centroids, telemetry counters) + `post_train_process`
  emits `h6_c092_cmg` via `_apg_emit`.
- `src/approach/bicyc_apg.py`: `train_backbone` calls the hook after
  `distill_bidirectional` and adds its loss to `total_loss` / `kd_loss`.
- `tests/test_h6_c092_cmg.py` (new): Verification Contract V1–V7.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "C074's thin-cell terminal losses are cross-task absorption (old-class prototypes win new-task queries by up to +15.0pp more than B0 while within-task taw is above B0). A one-sided hinge relu(d_own - d_old_min) on the raw feature tensor, evaluated in the exact canonical readout geometry against the nearest stored old-class prototype with the detached running class centroid as positive anchor, penalises exactly the absorbed samples during LEBT-active training and should lift the thin terminal cells without touching masks, transport, anchor or readout.", "falsifier": "c092_cmg_violation_frac == 0 (or hook never active) on every LEBT-active task (inert); or active telemetry yet any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or absorption not reduced / coverage below parent.", "activation_counts": ["apg"], "effect_counters": {}} -->

## Falsifier summary

Inert (hinge never fires); active but non-binding (six signed deltas not all
> 0 or coverage below 8/10 / 16/20); wrong direction (absorption not reduced
/ thin cells regress); harmful (aggregate regression).  Formal
10ep/30ep/200ep Gate verdicts are Controller-owned.
