# C112 — TLGC: Tangent-Linear Gaussian Closure for Old-Class Moment Transport

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary transport writes the QMC sample moments (mean(A(X)), cov(A(X))) of each stored old-class Gaussian; for the nonlinear routed adapter this adds a per-hop curvature dispersion (Cov(r(X))) and Jensen mean drift to the memory state that compound across the 15-19 P3 boundaries. Replacing the closure by the tangent-linear (extended-Kalman) closure (A(mu), sym(J_A(mu) Sigma J_A(mu)^T)) removes the per-hop curvature term and composes exactly for the first-order flow, reducing stored-precision distortion and improving old-class terminal retention.", "falsifier": "c112_cov_rel_mean ~ 0 and c112_mu_innov_mean ~ 0 on real boundaries (map effectively affine on class clouds; mechanism inert), or the flag-off path is not bit-identical to the parent, or any 10ep signed delta <= 0 / coverage below 8/10 P0 or 16/20 P3, or active telemetry with no long-horizon change at 30ep/200ep.", "activation_counts": ["apg", "lebt"], "effect_counters": {"c112_mu_innov_mean": 0.0001, "c112_cov_rel_mean": 0.0001, "c112_trace_ratio_mean": 0.0001}} -->

- **Candidate ID**: C112 (variant index 1 / B)
- **Config**: `H6-AR` (single new flag `use_tangent_linear_closure=True` on top of C074 TTFC)
- **New module**: `src/approach/h6_c112_tlgc.py` (`tangent_jacobian`,
  `tangent_linear_moments`, `closure_innovation`, `TLGStats`)
- **Telemetry event**: `h6_c112_tlgc` (`c112_classes`, `c112_mu_innov_mean/max`,
  `c112_cov_rel_mean/max`, `c112_trace_ratio_mean/min/max`, `c112_refit_epochs`)
- **Tests**: `tests/test_h6_c112_tlgc.py` (7 unittest cases, V1–V7)
- **Parent base**: `09f9b235` (C074 `3e2b5361` + harness sync)

## Mechanism

H6-AR stores each old-class prototype as a Gaussian `(mu_c, Sigma_c)` and at every task
boundary maps a deterministic QMC cloud `X ~ N(mu_c, Sigma_c)` through the routed
adapter `A_g` (residual MLP under the spectral mask `P_A`), writing the sample moments
`mu' = mean(A_g(X))`, `Sigma' = cov(A_g(X))`. For a nonlinear map this closure equals the
tangent flow plus curvature terms (`mean(Y) = A(mu) + E[r(X)]`,
`cov(Y) = J Sigma J^T + Cov(r(X)) + cross terms`), re-created at every hop and
compounded over the 15–19 P3 boundaries.

C112 replaces the closure rule by the tangent-linear closure at the class centre:

```
parent:  mu'_c = mean(A_g(X)),  Sigma'_c = cov(A_g(X)),  X = mu_c + Z L_c^T
C112:    mu'_c = A_g(mu_c),     Sigma'_c = sym(J_c Sigma_c J_c^T),
         J_c = d A_g / d z |_{mu_c}   (S x S, S = 64)
```

* PSD preserved (`J Sigma J^T >= 0`), symmetry exact via `_sym`.
* Composition exact for the first-order flow:
  `D(A_2 o A_1)(mu) = J_2(A_1(mu)) J_1(mu)`.
* Affine limit: cloud and tangent moments coincide (CPU test V3).
* QMC cloud moments are still computed for telemetry only; per-boundary innovation
  `c112_mu_innov_*`, `c112_cov_rel_*`, `c112_trace_ratio_*` certifies whether the map is
  nonlinear on the class clouds.
* Wired in both `bicyc_lebt.Appr._adapt_routed` (LEBT-active tasks, map `A_g`) and
  `_adapt_unrouted_quadrature` (pre-LEBT tasks 1–4, map `adapter`), writing through the
  unchanged `shrink_cov` and `covs_raw` semantics. Flag off = parent bit-for-bit; no
  extra RNG; fail-closed on non-finite Jacobian/moments.

## Independence from C111 (FNIR)

C111 acts on the training-time CE feature gradient at the shared 64-D tensor using the
stored old-class margin Fisher and the current-batch CE Fisher (acquisition/optimization
mechanism). C112 acts on the boundary state-transition rule that maps stored Gaussian
moments through the nonlinear adapter (state-transport closure mechanism). Different
failure source (APG suppression of CE acquisition vs curvature/Jensen closure bias
compounding across hops), different mathematical object (generalized Fisher eigenfilter
vs Jacobian congruence), different action path (backward feature hook vs stored-state
write), different telemetry and falsifier. C112 does not touch the CE gradient or the
APG operator; C111 does not touch the boundary transport.
