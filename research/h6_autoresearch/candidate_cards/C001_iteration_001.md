# C001 iteration 001 — QMC Gaussian support affine fitting

**Parent:** `025f153e1a89ed4252bd802929629903f35e21e8`  
**Observed failure:** H6-AR's matched 10ep P3 cell improves A_last by 1.42 points and A_inc by 0.856, but F_last is 0.23 points worse and terminal coverage is 12/20 (below 14/20). R358 measured that current-pair fit residual is much smaller than displacement on old Gaussian support; the offline report labels its accuracy link non-causal.

## Hypothesis

The current-task pair objective leaves the within-class behavior of A underconstrained on stored old-class Gaussians. A can keep the class mean displacement needed to track representation drift while acting approximately as a translation across each old class's Gaussian support. Penalizing variation in displacement across paired QMC support points should reduce old covariance distortion and forgetting without weakening the current-pair fit term.

## Mathematical update

For old class (c), let (x_{c,0},x_{c,1}) be two points from its stored Gaussian and (d_A(x)=A_g(x)-x). Use

\[
L_{\mathrm{aff}} = \operatorname{mean}_{c,p}
\frac{\|d_A(x_{c,0})-d_A(x_{c,1})\|_2^2}
     {\|x_{c,0}-x_{c,1}\|_2^2+\epsilon}.
\]

The added objective is

\[
L = L_{\mathrm{pair}} +
\frac{C_{\mathrm{old}}}{C_{\mathrm{old}}+C_{\mathrm{current}}}
\operatorname{Var}(z_{\mathrm{new}}) L_{\mathrm{aff}}.
\]

The support term is dimensionless before multiplication by current feature variance, so it has the same units as the pair MSE. The coefficient is the old-class share of represented class mass. It constrains only variation of displacement within a class; its mean remains free.

## Code path and generality

`GaussianSupportPairStream` uses the existing QMC-GC design and stored means/covariances. `Appr._adapt_unrouted_quadrature` and `Appr._adapt_routed` apply the penalty in H6 adapter training, while retaining the existing pair objective and covariance closure. The rule depends on class counts and Gaussian sufficient statistics, not protocol identity, task position, or images.

## Expected effect

Reduce P3 F_last and raise P3 terminal coverage while retaining positive P3 A_last/A_inc deltas; maintain or improve P0's three baseline deltas. The promotion falsifier is failure to beat B0 on every metric in both protocols with required coverage. A near-term mechanistic falsifier is a non-finite support loss or no decline from the logged first to last normalized support displacement variance within an adaptation boundary.

## Isolating ablation

The matched foundation is the ablation: set the support-affine contribution to zero while retaining the same QMC-GC, C003, native APG, data order, runner settings, and canonical evaluation.

## Implementation and evidence

- Implementation SHA: assigned by `autoresearch.py finish`.
- Evidence: `autoresearch-lifecycle/verify/<finished-sha>/result.json` after the required 10ep P0/P3 screen.
- Verdict: pending verification.
