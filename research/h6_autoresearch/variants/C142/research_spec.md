# C142 TRI — tangent–radial isotropy of the stored class covariance

Task: `evolve_C141_01_6e41ccf1` (generation 1, variant B, candidate `C142`).
Worktree base: `worktree_base_sha = 6198a4ef5ca75677b5dd6cb88cc47279985b5a2e`
(= C120 `98630fa47` + harness sync `24678f06be47`).
Development parent ported verbatim from `ar/C131-10ep` (`32e8ad6e7`): C122 AVP
+ C131 MGO (C131 200ep: P0 `+1.377/+1.890/+1.810` cov `[8,7]/10`; P3
`+0.796/+0.980/+6.045` cov `[13,11]/20`; 10ep/30ep STAGE_PASSED).  Failed
reference C140 = C131 + VGR; sibling C139 = 10ep GUARD_FAILED (telemetry).

## 1. Problem and hypothesis

### 1.1 The newborn capture is a state-geometry defect of the stored covariance

C140 200ep (ALGORITHM_GATE_FAILED on coverage): P0 deltas
`+1.206/+1.195/+1.020` cov `[7,7]/10`, P3 `+0.582/+0.110/+3.510` cov
`[10,12]/20.  Per-task matrices show a retention surplus on early tasks
(`+8..+17 pp`) and a newborn acquisition deficit at late hops (P3 s0 diag
deltas t13..t19 `-12.6/-10.2/-6.6/-13.6/-20.6/-11.0/-13.6`).

The C076 200ep diagnostic dump (`_c076_diag200_wt`, P3 seed0 task 19, 95 old +
5 newborn classes) shows where the newborn queries go: replaying the deployed
readout on the 250 newborn validation features gives 0.488, and **121 of the
128 wrong queries are predicted as old classes**.  The stored state itself
carries a measurable asymmetry: the **variance along each class's own mean
direction relative to the mean tangential variance** is 2.14 for the aged
cohort and 1.31 for the newborn cohort (P3 s0; 6.61 vs 5.16 on P0 s0), with a
radial–tangential cross term `||Q Sigma m||` of the same order.

The deployed readout L2-normalises both the query `u` and every prototype
`m_c` (`--normalize`), so the radial direction is a **readout-null** direction:
only tangential second moments can move a normalised query.  The stored
covariance nevertheless carries this radial mode into the metric
`P_c = inv(norm_cov(shrink_cov(Sigma_c, 3)))`, where it appears as the
query-independent class constant `s_c = m_c^T P_c m_c` (aged 0.84-0.86 vs
newborn ~1.00 on P3; 0.61-0.67 vs 0.68-0.72 on P0) and as a radial–tangential
mixing term.  **Hypothesis C142:** the stored second moments are expressed in
a frame the readout does not use; writing them in the readout's own
(normalised, tangent-at-mean) frame at every covariance write removes the
radial-inflation defect at its source, equalises the prototype metric across
cohorts and restores the newborn/old competition without touching any loss,
optimizer, prototype mean, transport map or scoring rule.

## 2. Mathematical derivation

For class `c` with mean `mu_c`, `m = mu_c/||mu_c||`, `Q = I - m m^T` and
symmetric PSD covariance `Sigma`:

```
tau       = tr(Q Sigma Q) / (S - 1)          (mean tangential variance)
Sigma~    = Q Sigma Q + tau m m^T
```

Properties:

1. **Tangent block preserved**: `Q Sigma~ Q = Q Sigma Q` — every angular second
   moment the normalised readout consumes is unchanged.
2. **Radial mode equalised**: `m` is an eigenvector of `Sigma~` with eigenvalue
   `tau` (before: `m^T Sigma m` and a cross term `Q Sigma m`).  After the
   unchanged `shrink_cov(.,3) -> norm_cov -> inv` pipeline the prototype
   metric `s_c = m^T P~ m` moves from the radially-inflated deficit
   (aged 0.84-0.86) to the cohort-typical value `~1` (measured: aged 1.001,
   newborn 1.000 on P3 s0; 1.004 vs 1.006 on P0 s0), i.e. the aged cohort's
   constant readout bonus disappears at its source.
3. **PSD and scale-equivariant**: `Q Sigma Q` is PSD and `tau > 0`, so
   `Sigma~` is PSD; `Sigma -> alpha Sigma` gives `Sigma~ -> alpha Sigma~`.
4. **Idempotent**: `Sigma~` is already tangent–radial isotropic
   (`tau' = tau`, `Q Sigma~ m = 0`), so a second application is the identity.
5. **Identity when already isotropic**: if `Sigma = Q Sigma Q + a m m^T` with
   `a = tau`, the map returns `Sigma` (measured `delta_fro = 0`).
6. **No training change**: only the stored `covs` / `covs_raw` rows written at
   birth and at transport are transformed; the mean write, the transport map
   `A_g`, the losses, the optimizer, the readout rule and the view convention
   are untouched.  The transform is applied before the PGQ birth cloud is
   generated from the stored Gaussian, so the quadrature state matches the
   stored covariance.
7. **Budget monotonicity**: the radial inflation accumulates with the
   transport history, so the transform's effect grows with the budget.

### 2.1 Offline replay on the 200ep dumps

Applying the transform to all stored covariances of the C076 200ep post-task
state and re-running the deployed `shrink(3) -> norm_cov -> inv` pipeline:

| dump | s_c aged before → after | s_c newborn before → after | rad/tan aged | readout acc (newborn val) |
| --- | --- | --- | --- | --- |
| P3 s0 | 0.860 → 1.001 | 1.000 → 1.000 | 2.14 → 1.00 | 0.488 → 0.572 |
| P3 s1 | 0.836 → 1.005 | 0.996 → 1.006 | 2.35 → 1.00 | 0.500 → 0.556 |
| P0 s0 | 0.613 → 1.004 | 0.677 → 1.006 | 6.61 → 1.00 | 0.562 → 0.576 |
| P0 s1 | 0.674 → 1.001 | 0.718 → 0.997 | 4.96 → 1.00 | 0.646 → 0.668 |

## 3. Mechanism path and code mapping

| step | location | content |
| --- | --- | --- |
| module | `src/approach/h6_c142_tri.py` (new) | `flag_enabled`, `tangent_radial_isotropy_one`, `apply_rows`, `StatsAccumulator`, `telemetry_record` |
| flag | `src/approach/h6_invariant_ops.py` | `H6InvariantConfig.use_tangent_radial_covariance_isotropy: bool = False` (appended last) |
| enable | `src/approach/glia61/config.py` | H6-AR only: `use_tangent_radial_covariance_isotropy=True` |
| birth write | `src/approach/bicyc_lebt.py::Appr.create_distributions` | after `super().create_distributions(...)`, before the PGQ birth block: `apply_rows(means, covs, covs_raw, n_seen - n_new, n_seen)`; telemetry `h6_c142_tri` phase `birth` |
| transport (routed) | `src/approach/bicyc_lebt.py::Appr._adapt_routed` | inside the class loop, after the covariance write is computed (post shrink / C004 block) and before `self.means[c]/self.covs[c]` are stored: `tangent_radial_isotropy_one(mu_new, cov_new)` and the same on `cov_raw_new`; telemetry phase `boundary_routed` |
| transport (unrouted) | `src/approach/bicyc_lebt.py::Appr._adapt_unrouted_quadrature` | same per-class transform on `cov_new`; telemetry phase `boundary_unrouted` |
| tests | `tests/test_h6_c142_tri.py` (new, 9 tests) | flag, algebra, premise, fail-closed, apply_rows, telemetry, wiring |

## 4. Invariants

* Flag off (legacy, or `GLIA_H6_TRI=0`) -> no call, covariances bit-identical
  to the parent.
* Only `covs` / `covs_raw` rows are rewritten; means, transport map, losses,
  optimizer, APG state, readout rule and view convention are untouched.
* Fail-closed per class: zero/non-finite mean or non-finite covariance keeps
  the parent covariance bit-for-bit (`changed = 0`).
* dtype/shape/device preserved; `Sigma~` symmetric PSD; no task index, class
  count, protocol literal or fitted constant enters the rule.
* Idempotent and scale-equivariant.

## 5. Verification contract

* `tests/test_h6_c142_tri.py` (9 tests): flag/env; projection algebra (m
  eigenvector with eigenvalue tau, tangential block preserved, PSD,
  idempotence, scale equivariance); deployed-pipeline prototype metric moves
  from the radial-inflation deficit to ~1; radial inflation removed while the
  tangential block is kept; fail-closed degenerate inputs; `apply_rows` only
  touches `[lo, hi)` of `covs` and `covs_raw`; accumulator/telemetry fields;
  source wiring in all three write sites.
* Related regression on an independent server CPU copy: the same 20-module
  set as variant A (C122/C131 ports, TTFC, VPL, invariant ops, PGQ,
  scope-inert, capsules, readout parity/scope, stage-1 wiring, official
  metrics, APG onset/refresh/subspace, lamb inert, C015/C009 support).
* Formal stages 10ep seed0, 30ep seed0, 200ep seeds [0,1] under the live
  `task.gates`; Controller-owned.

## 6. Falsification conditions

1. **Premise rejected**: at 200ep the radial/tangential variance ratio of the
   stored covariances is within `1e-3` of 1 for both cohorts, or
   `tri_delta_fro_mean <= 1e-9` and `tri_changed == 0` on every cell.
2. **Inert**: `tri_active == 0`, `tri_applied == 0` or `tri_classes == 0` on
   any cell; or the flag-off path differs from the parent.
3. **Active but ineffective**: `tri_ratio_max > 1.05` at 200ep without
   late-task diagonal/terminal improvement relative to C131/C140 200ep, or
   with `tri_ratio_after_max_dev > 1e-3` (the transform failed to equalise).
4. **Harmful**: any 10ep signed delta `<= 0` or coverage shortfall; or
   `d_F_last <= 0` at 30ep/200ep without a coverage gain; or old-class
   terminal accuracy collapse (the tangential block is preserved, so any
   collapse would falsify the radial-mode hypothesis).
5. **Invariant violation**: means, transport map, losses or readout rule
   changed by the flag; or `Sigma~` non-PSD / non-symmetric.

## 7. Experiment plan (Controller-owned)

10ep seed0 -> 30ep seed0 -> 200ep seeds [0,1] under the live `task.gates`
(`v4_dual_channel`), P0/P3, matched B0 per seed.  Observe the six canonical
deltas, per-seed terminal coverage, the late-hop diagonal/terminal profile and
the `h6_c142_tri` counters (`tri_ratio_mean/max`, `tri_delta_fro_mean`,
`tri_ratio_after_max_dev`, `tri_classes`, `tri_changed`).

## 8. Novelty (7-field comparison with prior state/readout candidates)

* C054 (TPRC, 10ep P0 8/10, P3 15/20, all six deltas positive) projected the
  stored covariance with `Pi Sigma Pi` (radial variance set to 0 before the
  shrink) — the radial variance target is the shrink level, not the
  tangential mean, and it was not applied at the transport write of the
  lineage (C122/C131 base).
* C135 (LCT) replaced the transported covariance by the linearised regression
  second moment (failed 200ep); C130 (SCTW) applied a scalar trace gauge
  (failed 200ep); C137 (CNCT) tempered the newborn correlation condition
  number at birth (failed 200ep); C125 (ADG) rescaled the old prototype
  angular dispersion (failed 10ep); C126 (NPCT) tempered the newborn precision
  (failed 10ep).
* C142 changes the *shape* of the stored covariance at every write: it
  preserves the tangential block exactly, removes the radial–tangential cross
  term and sets the radial variance to the tangential mean (a
  trace-of-tangent-preserving projection), with measured radial/tangential
  ratios 2.14/1.31 (P3) and 6.61/5.16 (P0).

## 9. Candidate card (body marker)

`research/h6_autoresearch/candidate_cards/C142-impl.md` carries the
`<!-- H6_MECHANISM_EVIDENCE {...} -->` block with `activation_counts`
`["lebt", "pgq", "apg", "tri_active"]` and effect counters `tri_classes`,
`tri_applied`, `tri_ratio_max`.
