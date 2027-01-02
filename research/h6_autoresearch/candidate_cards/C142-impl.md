# C142 TRI — candidate implementation card (variant B)

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The deployed readout L2-normalises queries and prototypes, so the radial direction of a stored class covariance is a readout-null mode; yet the stored covariances are raw-feature covariances whose variance along the class mean is 2.14x (P3 seed0 200ep) / 6.61x (P0 seed0) the mean tangential variance for the aged cohort versus 1.31x / 5.16x for the newborn cohort, with a nonzero radial-tangential cross term. That mode enters the readout precision as the query-independent class constant s_c = m_c^T P_c m_c (aged 0.84-0.86 vs newborn ~1.00 on P3), biasing the old/newborn competition. Writing every stored covariance in the readout's tangent-at-mean frame, Sigma~ = Q Sigma Q + tau m m^T with tau = tr(Q Sigma Q)/(S-1), preserves the tangential block, equalises the radial variance and removes the bias at its source.", "falsifier": "tri_active == 0 or tri_applied == 0 or tri_classes == 0 anywhere; or at 200ep the radial/tangential variance ratio is within 1e-3 of 1 for both cohorts (premise rejected) or tri_delta_fro_mean <= 1e-9 with tri_changed == 0 on every cell; or tri_ratio_max > 1.05 at 200ep without late-task diagonal/terminal improvement relative to C131/C140 200ep; or tri_ratio_after_max_dev > 1e-3; or any 10ep signed delta <= 0 / coverage P0 < 8/10 / P3 < 16/20; or d_F_last <= 0 at 30ep/200ep without a coverage gain.", "activation_counts": ["lebt", "pgq", "apg", "tri_active"], "effect_counters": {"tri_classes": 1.0, "tri_applied": 1.0, "tri_ratio_max": 1.0001}} -->

## Hypothesis

C140 200ep (ALGORITHM_GATE_FAILED on coverage: P0 `[7,7]/10`, P3 `[10,12]/20`)
and C131 (`[8,7]/10`, `[13,11]/20`) fail on late-hop newborn acquisition; on
the C076 200ep P3 seed0 state dump 121 of 128 wrong newborn validation queries
are predicted as **old** classes.  The deployed readout normalises queries and
prototypes (`--normalize`), so the radial direction of each stored covariance
is a readout-null mode — yet the stored covariances carry a large radial
variance: the ratio of the variance along the class mean to the mean
tangential variance is **2.14 (aged) vs 1.31 (newborn)** on P3 seed0 (6.61 vs
5.16 on P0 seed0), with a nonzero radial–tangential cross term.  That radial
mode enters `P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))` as the
query-independent constant `s_c = m_c^T P_c m_c` (aged 0.84-0.86, newborn
~1.00), i.e. a hidden class prior against the newborn cohort.  **Hypothesis
C142:** writing every stored covariance in the readout's own tangent-at-mean
frame removes the radial-inflation defect at its source.

## Mechanism

```
m      = mu / ||mu||,  Q = I - m m^T
tau    = tr(Q Sigma Q) / (S - 1)              # mean tangential variance
Sigma~ = Q Sigma Q + tau m m^T                # covs and covs_raw
```

Tangential block preserved exactly (`Q Sigma~ Q = Q Sigma Q`); `m` becomes an
eigenvector with eigenvalue `tau`; PSD, symmetric, scale-equivariant,
idempotent, identity when already isotropic; after the unchanged
shrink(3)→norm_cov→inv pipeline `s_c` moves to the cohort-typical ~1 (measured
aged 0.86→1.001, newborn 1.000→1.000 on P3 s0).  Offline replay on the C076
200ep state: newborn validation accuracy 0.488 → 0.572 (P3 s0), 0.500 → 0.556
(P3 s1), 0.562 → 0.576 (P0 s0), 0.646 → 0.668 (P0 s1).  Applied at every
covariance write: class birth (`create_distributions`, before the PGQ birth
cloud), routed transport (`_adapt_routed`) and unrouted transport
(`_adapt_unrouted_quadrature`).  Means, transport map, losses, optimizer and
readout rule are untouched.

## Code changes

* `src/approach/h6_c142_tri.py` (new): `flag_enabled`,
  `tangent_radial_isotropy_one`, `apply_rows`, `StatsAccumulator`,
  `telemetry_record`.
* `src/approach/h6_invariant_ops.py`: appended flag
  `use_tangent_radial_covariance_isotropy: bool = False`.
* `src/approach/glia61/config.py`: enables the flag on `H6-AR` only.
* `src/approach/bicyc_lebt.py`: import; TRI at birth (newborn rows before PGQ
  birth) and inside both transport loops (per class on `cov_new` and
  `cov_raw_new`), with `h6_c142_tri` telemetry emitted via `_apg_emit`
  (phases `birth`, `boundary_routed`, `boundary_unrouted`; guarded,
  fail-closed).
* `tests/test_h6_c142_tri.py` (new, 9 tests).
* Development-parent port (documented, verbatim from `ar/C131-10ep`
  `32e8ad6e7`): `src/approach/h6_c122_avp.py` (C122 AVP),
  `src/approach/h6_c131_mgo.py` (C131 MGO), their wiring and tests
  `tests/test_h6_c122_avp.py`, `tests/test_h6_c131_mgo.py`.

## Verification

Local CPU: `tests/test_h6_c142_tri.py` 9/9 OK; 20-module related regression
OK on the worktree.  Independent server CPU copy (fresh `/tmp` dir per
candidate, payload SHA256 verified, AST parse, new tests + regression,
cleanup) is run by the Worker before delivery.  Formal 10ep/30ep/200ep stages
are Controller-owned; no GPU training here.

## Falsifiers

Inert counters; radial/tangential ratio within 1e-3 of 1 at 200ep (premise
rejected); `tri_ratio_after_max_dev > 1e-3` (transform failed); active
transform without late-task diagonal/terminal improvement; any 10ep signed
delta <= 0 or coverage shortfall; `d_F_last <= 0` at 30ep/200ep without a
coverage gain; old-class collapse.
