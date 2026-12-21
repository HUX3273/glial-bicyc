# C001 iteration 3: Gaussian-support cycle for A fitting

Parent baseline checkpoint: 025f153e1a89. This is the next trial after the
discarded scheduler-continuity iteration. The checkout is clean at its
automatic revert commit before this change.

## Observed failure

The retained foundation fits A on current-task old/new feature pairs, then
applies A to stored old-class Gaussians. The previous attempt to carry the
adapter scheduler across boundaries scored -2.784: P3 A_last -2.22, A_inc
-1.379, F_last +12.79, with terminal coverage 4/20. A single global schedule
therefore harmed the protocol with more boundary fits.

## Hypothesis

The adaptation-stage A map can drift on the old-Gaussian support because its
pair loss sees only current-task examples. At each adaptation batch, draw one
sample from each stored class Gaussian and add a pointwise round-trip loss
through the current adapter and frozen distiller. This directly supervises
the support where H6 transports old prototypes while leaving the current-pair
target intact.

## Mathematical statement

For stored old-class statistics G_c = N(mu_c, Sigma_c), current routed adapter
A_g, and frozen routed distiller D_g, use

    L_support = (1/C_old) sum_c E_{z~G_c} ||D_g(A_g(z)) - z||_2^2.

The adaptation objective adds lambda_cycle * L_support to the existing current
pair objective, using the inherited cycle coefficient. In LEBT mode,
D_g(v)=v+(D(v)-v)P_D; before LEBT routing it is the raw distiller. The D
parameters are frozen, but its input Jacobian stays live, so this term updates
only A. One sample per stored class gives an unbiased class-balanced estimate
and keeps memory bounded.

## Code path

`_adapt_unrouted_quadrature` and `_adapt_routed` in
`src/approach/bicyc_lebt.py` add the same cycle term. The helper in
`src/approach/h6_gaussian_cycle.py` samples from the stored Gaussian Cholesky
factors and computes the pointwise cycle. `H6-AR` alone activates this path.

## Expected direction and generality

The left-inverse constraint should reduce unsupported movement of old class
representations over repeated Gaussian transports, lowering F_last and
improving terminal coverage. Since the current-pair loss remains unchanged,
A_last and A_inc should be retained. The rule uses only stored Gaussian
sufficient statistics, the current task's frozen D map, and the existing H6
router; its weight is the existing cycle coefficient and it does not depend
on the protocol or boundary index.

## Falsifier and ablation

The hypothesis is falsified if the support-cycle loss is active but P3 F_last
or coverage does not improve, or if either A metric declines enough to offset
retention. The foundation H6-AR arm, with this added term absent, is the
zero-support-cycle ablation under the same frozen evaluation protocol.

## Trial record

Implementation SHA: assigned by `finish`.
10ep Verify evidence: pending.
Guard evidence: pending if the frozen score rule invokes Guard.
