# C141 PRN — candidate implementation card (variant A)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The deployed L2-normalised Mahalanobis readout d_c(u) = (u - m_c)^T P_c (u - m_c) contains the query-independent class constant s_c = m_c^T P_c m_c. Aged classes have s_c < 1 because their transported covariance carries excess variance along their own mean direction (radial/tangential variance ratio 2.14 vs 1.31 newborn on P3 seed0 200ep; 6.61 vs 5.16 on P0 seed0), newborn classes have s_c ~ 1, so s_c acts as a hidden class prior of size ~0.14 (P3) / ~0.05 (P0) - the size of the newborn decision margin - and the wrong newborn predictions are exactly the classes with the smaller s_c (s_pred - s_true = -0.14). Rescaling each stored precision P_c -> P_c / s_c removes the constant from the ranking exactly while preserving the zero level set, the eigen-structure and positive scale equivariance.", "falsifier": "prn_active == 0 or prn_applied == 0 or prn_classes == 0 anywhere; or at 200ep prn_scale_gap <= 1e-3 and prn_scale_dev_max <= 1e-4 on every cell (premise rejected); or prn_scale_dev_max > 1e-3 without late-task diagonal/terminal improvement relative to C131/C140 200ep; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep without a coverage gain.", "activation_counts": ["lebt", "pgq", "apg", "prn_active"], "effect_counters": {"prn_classes": 1.0, "prn_applied": 1.0, "prn_scale_dev_max": 0.0001}} -->

## Hypothesis

The 200ep failures of the lineage (C131 coverage `[8,7]/10`, `[13,11]/20`;
C140 `[7,7]/10`, `[10,12]/20`; C137 `[8,6]/10`, `[13,11]/20`) are newborn
acquisition deficits at late hops: on the C076 200ep P3 seed0 state dump
(task 19) 121 of the 128 wrong newborn validation queries are predicted as
**old** classes.  The deployed readout `d_c(u) = (u - m_c)^T P_c (u - m_c)`
contains the query-independent class constant `s_c = m_c^T P_c m_c`; because
the stored precisions are anisotropic, `s_c` is 0.84-0.86 for the aged cohort
and ~1.00 for the newborn cohort (P3) / 0.61-0.67 vs 0.68-0.72 (P0), i.e. the
aged cohort receives a constant distance bonus equal to the newborn decision
margin.  **Hypothesis C141:** normalising each precision by its prototype's
Mahalanobis norm removes that hidden prior and restores the newborn/old
competition.

## Mechanism

```
s_c   = m_c^T P_c m_c        m_c = normalize(means[c])   (float64)
P~_c  = P_c / s_c            (fail-closed: s_c finite and > 1e-8)
d~_c  = (u - m_c)^T P~_c (u - m_c) = d_c(u) / s_c
```

Properties: `d~_c(m_c) = 0`, `m_c^T P~_c m_c = 1` for every class; invariant
to `P_c -> alpha P_c`; eigen-structure preserved; the constant term becomes
+1 for every class; TTFC (`0.5[d_c(u_+) + d_c(u_-)]`) has the same constant so
the normalisation applies verbatim.  Eval-side only: `means`, `covs`,
`covs_raw`, transport, losses, optimizer and view convention are untouched.
Offline replay on the C076 200ep newborn validation features: 0.488 -> 0.740
(P3 s0), 0.500 -> 0.696 (P3 s1), 0.562 -> 0.672 (P0 s0), 0.646 -> 0.706
(P0 s1).

## Code changes

* `src/approach/h6_c141_prn.py` (new): `flag_enabled`,
  `prototype_referenced_precision`, `telemetry_record`.
* `src/approach/h6_invariant_ops.py`: appended flag
  `use_prototype_referenced_precision: bool = False`.
* `src/approach/glia61/config.py`: enables the flag on `H6-AR` only.
* `src/approach/bicyc_lebt_apg.py`: import + `post_train_process` hook that
  rewrites `self.covs_inverted` once per task and emits `h6_c141_prn`
  telemetry via `_apg_emit` (guarded, fail-closed).
* `tests/test_h6_c141_prn.py` (new, 10 tests).
* Development-parent port (documented, verbatim from `ar/C131-10ep`
  `32e8ad6e7`): `src/approach/h6_c122_avp.py` (C122 AVP),
  `src/approach/h6_c131_mgo.py` (C131 MGO), their wiring in
  `bicyc_lebt.py` / `h6_invariant_ops.py` / `glia61/config.py` and tests
  `tests/test_h6_c122_avp.py`, `tests/test_h6_c131_mgo.py`.

## Verification

Local CPU: `tests/test_h6_c141_prn.py` 10/10 OK; 20-module related regression
(see `research_evidence.md`) OK on the worktree.  Independent server CPU copy
(fresh `/tmp` directory per candidate, payload SHA256 verified, AST parse,
new tests + regression, cleanup) is run by the Worker before delivery.
Formal 10ep/30ep/200ep stages are Controller-owned; no GPU training here.

## Falsifiers

Inert counters; `prn_scale_gap <= 1e-3` and `prn_scale_dev_max <= 1e-4` at
200ep (premise rejected); active correction without late-task diagonal /
terminal improvement; any 10ep signed delta <= 0 or coverage shortfall;
`d_F_last <= 0` at 30ep/200ep without a coverage gain; old-class collapse.
