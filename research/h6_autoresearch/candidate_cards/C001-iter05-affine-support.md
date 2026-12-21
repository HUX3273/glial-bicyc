# C001 iteration 5 - paired-data affine support anchor

- **Parent:** `659971656200c06c478d426a6b84969e2fd411e4`
- **Observed failure:** Iteration 4's per-class RMS-normalized Gaussian cycle kept P0/P3 `A_last` and `A_inc` above B0, but P3 `F_last` worsened by 0.34 (13.12 vs 12.78). The stronger raw cycle had already caused large loss growth and QMC-GC Cholesky failures. The adapter still learns its primary map from current-task pairs, then extrapolates to stored old Gaussian support.
- **Hypothesis:** A ridge-affine extension fitted from the same current-task old/new feature pairs is a lower-variance teacher for old class centres than unconstrained nonlinear extrapolation. A weak center anchor should reduce out-of-support center drift and P3 forgetting without changing the current-pair objective or Gaussian transport.
- **Math:** For paired features `X = z_old` and `Y = z_new`, fit `W = solve(Xc.T @ Xc / N + ridge * I, Xc.T @ Yc / N)`, `b = mean(Y) - mean(X) @ W`, with `ridge = sqrt(float32_epsilon) * trace(Xc.T @ Xc / N) / d`. Add `C/N * mean_c ||A(mu_c) - (mu_c @ W + b)||^2` to the existing adapter loss, where `C` is the old-center count and `N` is the current-task training-example count. The ratio treats each stored center as one additional support observation.
- **Code path:** `h6_affine_support.fit_ridge_affine` and `support_anchor_loss`; `Appr._h6_affine_support_teacher`, `_adapt_unrouted_quadrature`, and `_adapt_routed` in `src/approach/bicyc_lebt.py`.
- **Protocol-generalization argument:** The teacher uses only current-task train-pair features and stored Gaussian means. Its weight comes from observed support counts; there are no task IDs, task positions, protocol branches, old images, or evaluation inputs.
- **Expected effect:** Lower P3 `F_last` by reducing nonlinear drift of old class centers, while leaving `A_last` and `A_inc` near the H6-AR foundation. The anchor is applied before and after LEBT routing using the same objective.
- **Falsifier:** P3 `F_last` does not improve, or either protocol loses its `A_last`/`A_inc` gains or terminal coverage.
- **Ablation:** Remove the center-anchor term while keeping the fitted teacher and all other code fixed; this isolates the anchor from its affine fit.
- **Implementation SHA:** Recorded by `autoresearch.py finish`.
- **Evidence / verdict:** Pending the fixed 10ep P0/P3 Verify and Guard.
