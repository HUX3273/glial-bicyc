# C007 iteration 1 — within-class-whitened Fisher geometry for the LEBT old-space basis

<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"Whitening the stored class-centre between-class scatter by the stored within-class covariance yields a stable, information-bearing old-space discriminative basis; cumulative Fisher-energy rank selection reduces P0 long-horizon basis rotation and terminal coverage loss without protocol-specific tuning.","activation_counts":["lebt"],"effect_counters":{"lebt":1},"falsifier":"If the new Fisher basis is active (lebt diagnostics non-zero) but neither P0 nor P3 shows a positive A_last/A_inc/F_last signal at 10ep, or P0 terminal coverage collapses at 30ep, the hypothesis is falsified."} -->

- **Parent:** `5aca234927e9` (clean H6-AR foundation: QMC-GC + C003 + native APG ON)
- **Direction:** D — discriminative LEBT routing-basis geometry (class-centre basis stability / rank / rotation)
- **Observed bottleneck:** C001–C004 (affine/support-anchor family) and C005 (A-map momentum-carry family) both show a recurring failure axis: P3 short-horizon gains do not survive into P0 long-horizon coverage. C005 30ep P0 coverage was 4/10 (0.40 < 0.50 gate) while P3 stayed positive. The protected old-space basis is therefore a plausible common cause even though the two families changed different downstream operators.

## Scientific hypothesis

C003 builds the old-space discriminative basis from the raw between-class scatter of stored class centres, `S_b = C^-1 Σ_c (μ_c - μ̄)(μ_c - μ̄)^T`, in raw feature coordinates. Its eigendirections are biased toward high-variance nuisance directions: a direction with large within-class variance but little class separation can dominate `S_b`. The adaptive rank is the participation ratio `pr = tr(S_b)^2 / tr(S_b^2)`, which is sensitive to the condition number of `S_b`; as old-class count grows (P0 accumulates 50 old classes versus P3 25 at comparable onset indices), the resulting basis can rotate abruptly across boundaries. An abruptly rotating protection subspace is a mathematically sufficient mechanism for old-class Gaussian coverage loss.

## Mathematical derivation

Let stored old-class Gaussians be `(μ_c, Σ_c)`. Define within-class scatter `S_w = C^-1 Σ_c Σ_c` and a scale-free ridge `λ = ρ · tr(S_w)/S` with `ρ = 0.05`. With `A = S_w + (λ + ε)I = L L^T`, the whitened between-class operator is

`M = L^-1 S_b L^-T`,

whose eigenvectors are `A`-orthonormal Fisher directions `v_k = L^-T w_k`. Directions with high within-class variance are downweighted by `L^-1`; `M` therefore measures class separation per unit within-class uncertainty. We take the full basis `U = svd(L^-T W).U` (S×S, preserving every downstream S-dimensional consumer), and select rank by cumulative discriminative energy `Σ_{k≤K} p_k ≥ 0.90`, clipped to the registered `[2, 12]` bounds. Soft mask weights use the existing relative-eigenvalue gamma=2 path, so no new downstream semantics are introduced.

## Code path (actual mechanism)

1. `src/approach/h6_invariant_ops.py`: `H6InvariantConfig` gains `fisher_reg_rel`, `fisher_cover`; `DiscriminativeSpectralRouter.whitened_centers_fisher_basis()` computes the whitened Fisher basis and cover-based rank; `build_full_discriminative_basis()` dispatches mode `whitened_centers_fisher`; `extract_subspace_and_weights()` keeps the NEW-task subspace on C003's `efm_grad` statistic (the geometry change is deliberately old-space only); `discriminative_old_basis()` accepts `covs`.
2. `src/approach/lebt_controller.py` `build()`: for the new mode, passes `appr.covs_raw[:n_old]` (stored old-class covariances) together with stored centres; fail-closed behaviour is retained for H6-AR.
3. `src/approach/glia61/config.py`: `H6-AR` variant selects `spectral_basis_mode="whitened_centers_fisher"` with `fisher_reg_rel=0.05`, `fisher_cover=0.90`; all other H6-AR settings (QMC-GC state transport, native APG, min/max rank 2/12, soft mask) are unchanged.

## Protocol-generalization argument

The operator uses only stored old-class means and covariances — no task IDs, task positions, future information, old images, exemplars, or protocol branches. The ridge is relative to feature scale (`tr(S_w)/S`) and the rank criterion is a cumulative energy threshold, both dimensionless and budget-agnostic. The same code path runs for P0 and P3; class-count differences enter only through the observed statistics, exactly as the algorithm should see them.

## Predicted effects

- 10ep: at least one of six P0/P3 seed0 mean deltas positive; non-catastrophic on all metrics and coverage.
- 30ep: stabilised basis rotation should improve P0 terminal coverage (the recurring failure axis) without surrendering P3 gains.
- 200ep: if the mechanism is genuinely causal, all six paired two-seed comparisons beat B0; otherwise the falsifier applies.

## Falsifier / ablation

Falsified if `lebt` diagnostics show the router active but no positive 10ep signal, or if P0 terminal coverage again drops below 50% at 30ep. Ablation: set `spectral_basis_mode="efm_grad"` in H6-AR while keeping all other code fixed; that restores the exact C003 basis geometry and isolates the whitening/cover contribution.

## Evidence / verdict

Pending Controller-verified 10ep P0/P3 seed0 results. Implementation SHA and immutable evidence are assigned by the Controller, not by this card.
