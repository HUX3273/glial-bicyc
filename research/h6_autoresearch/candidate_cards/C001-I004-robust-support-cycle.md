# C001 iteration 4: robustly scaled Gaussian-support cycle

Parent checkpoint: `74e250b87cb59a5c49c60352ebf2acf5233c3d43` (retained score
0.839716). The previous support-cycle iteration crashed in Verify and was
automatically reverted.

## Observed failure

The raw squared round-trip residual was `D(A(z)) - z` over one sample per
stored class Gaussian. Remote logs show its mean rose to about 317 by P0 task
6 and 33,935 by P0 task 7; QMC-GC then failed Cholesky on the transported
covariance. P3 also ended in a QMC-GC Cholesky failure. Thus the frozen inverse
was poorly conditioned on some Gaussian support and the unbounded quadratic
residual destabilized A.

## Hypothesis

Extrapolation to old Gaussian support still needs a cycle constraint, but
poorly invertible support points must not dominate A updates. Normalize each
class's round-trip residual by its stored Gaussian RMS feature scale and use a
unit-threshold Huber penalty. The bounded tail gradient should retain useful
local cycle supervision while preventing the adapter from expanding old
covariances until QMC-GC loses positive definiteness.

## Mathematical statement

For each stored class `c`, draw `z_c ~ N(mu_c, Sigma_c)` and compute the
routed or unrouted cycle residual `r_c = D_g(A_g(z_c)) - z_c`. Let
`s_c = sqrt(tr(Sigma_c) / S)`. The support term is

    L_support = mean_{c,j} H_1(r_{c,j} / s_c)

where `H_1(q) = q^2/2` for `|q| <= 1`, and `|q| - 1/2` otherwise. The loss is
class-balanced and dimensionless. Its derivative with respect to a
standardized residual is bounded by one, unlike the prior squared loss. It is
added to the existing pair objective with the inherited `lambda_cycle`.

## Code path and ablation

`_h6_ar_support_cycle_context`, `_adapt_unrouted_quadrature`, and
`_adapt_routed` in `src/approach/bicyc_lebt.py` activate this only for H6-AR.
`src/approach/h6_gaussian_cycle.py` samples stored Gaussian support and
computes the normalized Huber cycle. Empty support is skipped before Gaussian
factorization. H6-AR without this term is the zero-support-cycle ablation;
the previous raw-MSE cycle is the unbounded-loss control.

## Generality, expectations, and falsifier

The rule uses only current stored Gaussian sufficient statistics, the current
task's frozen distiller and the existing LEBT router. It has no protocol or
sequence-index settings. The expected direction is lower P3 F_last and better
terminal coverage through stable Gaussian transport, while retaining
A_last/A_inc because the current-pair target remains primary. The hypothesis
is falsified if Verify still produces non-PD transported covariances, if P3
F_last/coverage does not improve, or if the pair metrics regress enough to
reduce overall search score.

## Trial record

Implementation SHA: assigned by `finish`.
10ep P0/P3 result and gate: pending.
Guard: pending if the frozen score rule invokes it.
