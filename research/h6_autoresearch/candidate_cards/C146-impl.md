# C146 CFA — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "On LEBT-active tasks the only backbone-reaching distillation term L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2 splits exactly into a class-centroid component L_cc and a within-class component L_within. The old model maps the new classes onto arbitrary old-class regions (old-prototype/centroid alignment 0.689 before transport), so L_cc pins each new cluster's centroid onto that captured placement. C138 showed that removing the within-class component from the backbone collapses (200ep P0 -1.638/-8.395/-14.180); the complementary centroid component (6-8 % of the anchor) is untested. Releasing only L_cc from the backbone after mastery (keeping the full anchor for the distiller and L_within for the backbone) frees the new clusters' placement without weakening the frame consistency.", "falsifier": "cfa_active == 0 or cfa_batches_delta == 0 anywhere; or cfa_removed_share_delta == 0 on every 200ep LEBT cell; or active at 200ep (cfa_dose_delta >= 0.9, cfa_removed_share_delta >= 0.05) without late-task newborn-diagonal / post-birth-recovery improvement relative to C131/C144; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep.", "activation_counts": ["cfa_active", "lebt"], "effect_counters": {"cfa_batches_delta": 1.0, "cfa_centroid_share_delta": 0.001}} -->

## Hypothesis

Evolve round after C144 (BTCD) failed the 200ep gate on **coverage only**
(P0 `[6,7]/10`, P3 `[12,12]/20`, six positive mean deltas) and sibling C143
(CRB) failed the 30ep gate with `d_F_last` -4.67/-7.71.

On LEBT-active tasks the only backbone-reaching KD term is
`L_new2old = mean_i ||D_g(z_new_i) - z_old_i||^2`.  With the batch's own CE
labels it splits **exactly** into a class-centroid component `L_cc` and a
within-class component `L_within`.  The frozen old model never saw the new
classes and maps their images onto arbitrary old-class regions (pre-transport
old-prototype / current-centroid alignment 0.689; newborn prototypes sit at
cosine 0.692-0.894 from their nearest old prototype vs old-old 0.593), so
`L_cc` is the force that pulls each new cluster's centroid onto that captured
placement.  C138 removed the *within-class* half from the backbone after
mastery and the 200ep run collapsed (P0 -1.638/-8.395/-14.180, coverage
2/10), showing `L_within` is load-bearing for the frame and covariance
consistency that the boundary transport needs.  The complementary half is
untested (`L_within` share 0.92-0.94, i.e. `L_cc` is 6-8 % of the anchor).

**Mechanism:** release only the centroid component on the backbone after CE
mastery, keep `L_within` on the backbone and give the distiller the full
anchor.

## Mechanism

```
r_i = D_g(z_new_i) - z_old_i
rbar_c = mean_{i in c} r_i                       (labels = the batch's CE targets)
L_inst = L_cc + L_within                         (exact orthogonal split)
g(D)   = min(1, (D / 20)^2)                      (D = mastery-integrated epochs)
L_eff  = L_within(z_new)
       + (1 - g) * L_cc(z_new)
       + g * L_cc(D_g(z_new.detach()) - z_old.detach())
```

`g = 0` -> `L_eff = L_inst` (exact parent MSE).  `g = 1` -> the backbone
gradient is `dL_within/dz_new` only; the distiller still receives the full
anchor gradient (`L_within(z_new) + L_cc(D_g(z_new.detach()))` has the same
parameter gradient as `L_inst`).

## Code changes

- `src/approach/h6_c146_cfa.py` (new): `flag_enabled`, `mastery_dose`,
  `class_decomposition`, `anchor_loss`, `reset_task`, `accumulate`,
  `telemetry_record`.
- `src/approach/bicyc_lebt.py`: import; `_distill_routed` default anchor
  branch calls `anchor_loss` when the flag is on.
- `src/approach/bicyc_apg.py`: import; `train_backbone` stashes
  `self._h6_cur_targets = targets`.
- `src/approach/bicyc_lebt_apg.py`: import; accumulator reset in
  `pre_train_process`, telemetry in `post_train_process`.
- `src/approach/h6_invariant_ops.py`: `use_c146_centroid_free_anchor`
  (appended last, default False).
- `src/approach/glia61/config.py`: flag enabled on `H6-AR` only.
- `tests/test_h6_c146_cfa.py` (new): T1-T6.
- Development parent ported verbatim from `ar/C131-10ep`: `h6_c122_avp.py`,
  `h6_c131_mgo.py`, their wiring, config fields and tests.

## Verification

* Local: AST/import clean; new tests 6/6; 20-module regression 140 tests OK.
* Server CPU (fresh `/tmp/h6_c145task_c146_t1`, base `391d29f6c`, 11 payload
  files SHA256 0 mismatches, remote AST rc=0, dir removed): new tests 6/6,
  19-module regression 119/119.
* Formal 10ep / 30ep / 200ep experiments: Controller-owned; gate semantics
  per live `task.gates`.
