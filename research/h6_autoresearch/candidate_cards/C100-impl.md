# C100 — MSKD: Moment-Sufficient Knowledge Distillation anchor (implementation card)

- **cid**: C100
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `d7f2b93ca2feb7b62e087da5393352b91561f9f3` (C074 + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

H6-AR's only backbone-reaching KD term is the instance-wise MSE
`L_new2old = mean||D_g(z_new) - z_old||²`. Its exact expansion contains
`−2 tr(Cov(D_g(z_new), z_old))`, a sample-pairing term that depends on
arbitrary row correspondence and is not part of H6's moment-based memory
(class Gaussian mean/cov) or its quadratic normalized readout. Replacing the
paired MSE with the permutation-invariant squared 2-Wasserstein
(Bures–Wasserstein) distance between the two batch empirical Gaussians,
`W2²/S = [||Δμ||² + tr(Σ_new+Σ_old − 2(Σ_old^{1/2}Σ_newΣ_old^{1/2})^{1/2})]/S`,
removes the non-memory pairing excess (≥ 0 by optimal coupling) while still
matching the batch mean and covariance geometry; `lambda_bi`, all other KD
terms, masks, transport, prototypes, readout, optimizer and clip are
untouched.

## Mathematical mechanism

```
mu_new = mean_b D_g(z_new)_b,   Sigma_new = cov_b D_g(z_new)
mu_old = mean_b z_old_b,        Sigma_old = cov_b z_old  (detached)
L_MSKD = ( ||mu_new-mu_old||^2 + tr(Sigma_new)+tr(Sigma_old)
           - 2 tr((Sigma_old^{1/2} Sigma_new Sigma_old^{1/2})^{1/2}) ) / S
```

- `L_MSKD >= 0`, zero iff batch means and covariances match; identity input →
  zero.
- Permutation invariant (no pairing); parent `parent_mse − L_MSKD >= 0` is
  logged as `c100_pairing_excess`.
- Gauge-homogeneous degree 2: `z -> alpha z` scales both parent MSE and
  `L_MSKD` by `alpha²`.
- Shared scale-adaptive jitter `eps=1e-6` on both covariances keeps both PSD
  square roots differentiable (identity stays zero); fp16 promoted to fp32;
  non-finite/shape/B<2 raises (fail-closed).

## Code changes

- `src/approach/h6_c100_mskd.py` (new): `flag_enabled` (`GLIA_H6_MSKD=0`
  kill switch), `bures_wasserstein_anchor`, `MomentAnchorStats`.
- `src/approach/bicyc_lebt.py`: imports module; in `_distill_routed` default
  D-anchor branch replaces `L_new2old = F.mse_loss(z_old_hat, z_old)` with
  `bures_wasserstein_anchor(z_old_hat, z_old)` when the H6 flag is enabled
  and updates `_c100_acc`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_moment_sufficient_anchor: bool = False`.
- `src/approach/glia61/config.py`: `use_moment_sufficient_anchor=True` on
  `H6-AR` only; `FROZEN_H6_EFF` hash unchanged.
- `src/approach/bicyc_lebt_apg.py`: imports module; `__init__` creates
  `self._c100_acc = MomentAnchorStats()` when flag active; `post_train_process`
  emits one `h6_c100_mskd` record per LEBT-active task via `_apg_emit` and
  resets.
- `tests/test_h6_c100_mskd.py`: 10 CPU tests (V1–V10 in spec).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6-AR's backbone-reaching KD anchor L_new2old = mean||D_g(z_new)-z_old||^2 is an instance-wise paired MSE whose expansion contains a non-memory cross-covariance pairing term; H6's stored memory and readout use only class Gaussian means and covariances. Replacing the paired MSE by the permutation-invariant squared Bures-Wasserstein distance between the D-mapped and teacher batch Gaussians (mean + covariance, same MSE units and degree-2 gauge) removes the pairing excess to free current-task acquisition while preserving the batch feature geometry used by the canonical readout.", "falsifier": "c100_w2_ratio_mean approx 1 and c100_pairing_excess_mean approx 0 on LEBT tasks (moment anchor equals parent MSE, inert); or active moment anchor (w2_ratio_mean materially < 1, positive pairing excess) yet any of six P0/P3 10ep/30ep seed0 signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3); or d_F_last / P3 t8-t13 relative retention collapses while acquisition improves; or P3 t14/t19 and P0 t9 diagonals fail to improve despite large pairing excess.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## Verification contract summary

- V1 identity zero; V2 translation decomposition; V3 Bures covariance
  scaling formula; V4 degree-2 gauge homogeneity; V5 permutation invariance
  vs non-invariant parent MSE; V6 float64 finite-difference gradient check;
  V7 fail-closed validation; V8 autograd through companion map; V9 H6-AR flag
  / kill switch / frozen hash / stats accumulator; V10 source wiring.
- Server CPU: 16-module related regression; numbers in
  `research_evidence.md` §5 and bundle `verification_plan`.

## Falsifier summary

Inert (`w2_ratio≈1`), active but non-binding (any signed delta <=0 or
coverage shortfall), retention collapse, acquisition non-response, or
protocol-specific/long-horizon reversal. Formal 10ep seed0 screen, 30ep
seed0 confirmation and 200ep seeds [0,1] are Controller-owned.
