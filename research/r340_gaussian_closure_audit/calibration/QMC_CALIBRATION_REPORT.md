# R340 QMC design, parity and finite-sample calibration report

Offline/read-only. No training, optimizer, backward pass or parameter update.

## 1. Particle design

- Base design: scipy.stats.qmc.Sobol(d=64, scramble=True, seed=20261218), random_base2(11), ndtri clipped [1e-12,1-1e-12], then moment-matched to exact zero mean and unbiased sample covariance I (float64 whitening, cast float32).
- n = 2048 particles, d = 64, seed = 20261218, dtype float32.
- Whitened design Z SHA256: `1f1f13c3d8b6bcb43fcb2bf066ee0fb43a63d7a8296c9eb72fad3ccacb93994a` (mean |max| = 1.950e-09; cov Frobenius deviation from I = 1.415e-07).
- Independent reference design Z_ref (seed+1) SHA256: `88aee25e6fc1f70ae2f010fc2fd19c29d7aa409759e0de3dee20d38d5b23ae93`; used only for the design-null shape distribution and as the moment-matched Gaussian reference cloud.
- Projection directions: 128 fixed unit-norm random directions (seed 20261219); U SHA256 `63318090a98d645b8ac6e365b0bdf66abed1c63e3e53b85dc13284b3d24afb70`; max |unit norm - 1| = 5.96e-08.
- Nested prefix sizes for convergence: [512, 1024, 2048]. Prefix moment deviations: cov_fro_dev {'1024': 0.07248566299676895, '2048': 1.414835963942096e-07, '512': 0.15583837032318115}, mean_absmax {'1024': 0.0008021437679417431, '2048': 1.949956640601158e-09, '512': 0.001875887275673449}.

The whitening step makes the Gaussian projection operator idempotent on the design bank (`bank(mu,cov)` has exact empirical mean `mu` and unbiased covariance `cov`), so the projected path has no design-level moment drift; the identity-map floor is reported below.

## 2. Source and map parity

- Bundles verified: 270/270 complete bundles; 3780/3780 files SHA256/size matched; all state chains exact (max diff 0.0e+00); see `manifest/input_verification.json`.
- Map reconstruction parity vs archived R330 probe JSON: 120/120 exact within 1e-7 (max |diff support error| = 8.941e-08; mean/cov diagnostics max diff = 0.000e+00 / 0.000e+00).
- Routed H6 bundles: 120; unwrapped official adapter bundles (B0 + H6 tasks<5): 132. B0 and H6 tasks<5 archived probes omitted the transport block (84 + 48); their wrapper is verified by the exact one-hop state parity below.

## 3. One-hop QMC parity vs saved post-transport state and N=10000 MC variability

Stratified subset: 153 (run, class, hop) pairs spanning early/middle/late class births and both protocols (9 pairs per run x 18 runs; 153 ok). MC variability uses 8 independent N=10000 Gaussian draws through the same saved A_g map.

| QMC size | mean e_mu | median e_mu | p95 e_mu | mean e_cov | median e_cov | p95 e_cov | mean z_mu | p95 z_mu | mean z_cov | p95 z_cov | frac z<=3 (mu/cov) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 512 | 0.00991 | 0.00978 | 0.01303 | 0.06341 | 0.05895 | 0.09444 | 1.066 | 1.427 | 1.741 | 2.113 | 1.00 / 1.00 |
| 1024 | 0.00981 | 0.00948 | 0.01318 | 0.04578 | 0.04477 | 0.06311 | 1.055 | 1.401 | 1.269 | 1.472 | 1.00 / 1.00 |
| 2048 | 0.00977 | 0.00942 | 0.01319 | 0.03939 | 0.03896 | 0.05141 | 1.051 | 1.398 | 1.098 | 1.243 | 1.00 / 1.00 |

- N=10000 MC variability scale (mean across pairs): e_mu = 0.00934, e_cov = 0.03598.
- Saved post-transport state is itself one N=10000 draw: vs the MC-repeat mean its z is 1.116 (mean) / 1.136 (cov), with 1.00/1.00 of pairs z<=3.
- Pre-transport state chain max diff: 0.000e+00; birth covariance processing max |covs - (covs_raw + 1e-8 I)|: 0.000e+00; Cholesky jitter nonzero: 0 (max jitter 0.0e+00); fallback: 0.

Conclusion: one-hop QMC parity errors are of the same order as (slightly above 1x) the N=10000 MC sampling variability, all z <= 3, and covariance parity improves monotonically from 512 to 2048. Parity is acceptable; downstream continuous-vs-projected curves are not confounded by a wrapper, covariance-processing or source-identity error.

## 4. Design-null and identity-map floor

- Birth-Gaussian design-null shape (independent reference design, 1800 classes): SW1_norm mean 0.02435, p95 0.02549, p99 0.02582; skew_dim_absmean mean 0.02838; kurt_dim_absmean mean 0.07254.
- Identity-map two-path recursion floor (same Z design, all classes, sampled hops):

| hop | n | d_mu p50 | d_mu p95 | cov_fro p50 | cov_fro p95 | bures_norm p50 | bures_norm p95 | sw1_norm p50 | sw1_norm p95 |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1665 | 0.00e+00 | 0.00e+00 | 0.00e+00 | 0.00e+00 | 1.58e-08 | 1.14e-07 | 0.02437 | 0.02548 |
| 2 | 1530 | 2.59e-08 | 4.87e-08 | 1.38e-07 | 1.48e-07 | 3.00e-07 | 7.00e-07 | 0.02435 | 0.02543 |
| 3 | 1395 | 3.83e-08 | 6.90e-08 | 2.35e-07 | 2.56e-07 | 5.22e-07 | 1.13e-06 | 0.02436 | 0.02541 |
| 4 | 135 | 4.42e-08 | 9.43e-08 | 3.24e-07 | 3.62e-07 | 6.46e-07 | 1.62e-06 | 0.02437 | 0.02549 |
| 5 | 135 | 6.77e-08 | 1.03e-07 | 4.02e-07 | 4.46e-07 | 9.75e-07 | 1.94e-06 | 0.02429 | 0.02515 |
| 9 | 135 | 9.83e-08 | 1.64e-07 | 6.99e-07 | 7.59e-07 | 1.60e-06 | 2.86e-06 | 0.02412 | 0.02500 |
| 19 | 45 | 1.70e-07 | 2.24e-07 | 1.39e-06 | 1.52e-06 | 2.88e-06 | 4.22e-06 | 0.02430 | 0.02516 |

The identity-map moment floor stays below ~5e-6 (float32 rounding), i.e. five orders of magnitude below the observed hop>=2 divergence; the shape null is the finite-design baseline ~0.0244 (SW between two independent 2048-point Gaussian designs with identical moments).

