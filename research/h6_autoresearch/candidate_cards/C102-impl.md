# C102 — WCA: whitened current-batch anchor (implementation card)

- **cid**: C102
- **variant_key**: B (`variant_worktrees[1]`)
- **base**: `4ec168c2c4ebd968e782191fa9a85cae0dc082bf` (C074 `3e2b5361` + harness sync)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## Core hypothesis

On LEBT-active tasks the only KD term whose gradient reaches the shared
backbone is the paired new->old anchor
`L_new2old = mean_b ||D_g(z_new_b) - z_old_b||^2` weighted by `lambda_bi =
2.95`, measured in the isotropic Euclidean metric.  The frozen teacher batch
`z_old = old_model(images)` has a strongly anisotropic covariance whose
scale grows along the chain (C100: teacher feature power 16.4 P0 vs 121.3
P3; parent anchor MSE 2.1 vs 38.4).  Coordinate MSE therefore puts the
largest anchor penalty on the broad current-task between-class directions
where CE needs to move and the least on the narrow directions the canonical
normalized readout resolves most sharply.  WCA measures the *same paired
residual* in the Mahalanobis metric of the teacher batch distribution,
built with the canonical readout covariance transform and trace-normalised
to mean eigenvalue 1.

## Mathematical mechanism

```
Sigma_o = (1/B) sum_b (z_old_b - mu_o)(z_old_b - mu_o)^T      (detached)
M   = Sigma_o + 3 * (tr Sigma_o / S) I + 1e-8 I
C   = diag(M)^{-1/2} M diag(M)^{-1/2}                          (correlation)
P   = S * C^{-1} / tr(C^{-1})                                  (tr P = S)
r_b = D_g(z_new_b) - z_old_b
L_WCA = (1/(B S)) sum_b r_b^T P r_b
```

- `P = P^T > 0`, `tr(P) = S` (mean eigenvalue 1): dose-calibrated; for
  isotropic teacher covariance `C = I`, `P = I`, `L_WCA == F.mse_loss`
  exactly.
- `Sigma_o -> k Sigma_o` leaves `P` unchanged and `L_WCA` stays degree-2
  homogeneous in feature scale exactly like the parent MSE (no scalar
  gauge/dose change).
- Broad teacher-variance directions get small `P` weight (release), narrow
  directions large weight (strengthen), condition bounded by the shrink-3
  ridge.
- Gradient `dL/dz_new = (2/(B S)) (D_g(z_new) - z_old) P`, teacher and `P`
  detached; constants 3 and 1e-8 are the canonical readout constants; no new
  tuned scalar, task index, class count or protocol literal.
- Fail-closed on shape/device/`B < 2`/non-finite/non-PD input.

## Code changes

- `src/approach/h6_c102_wca.py` (new): `flag_enabled` (`GLIA_H6_WCA=0`),
  `whitened_anchor`, `WCAStats`.
- `src/approach/bicyc_lebt.py`: import; in `_distill_routed` default
  `elif _w is None:` branch replace `L_new2old = F.mse_loss(z_old_hat,
  z_old)` by `whitened_anchor(z_old_hat, z_old)` when the flag is enabled
  and update `self._c102_acc`.
- `src/approach/h6_invariant_ops.py`: appended-last
  `use_whitened_batch_anchor: bool = False`.
- `src/approach/glia61/config.py`: `use_whitened_batch_anchor=True` on
  `H6-AR` only; `FROZEN_H6_EFF` hash unchanged.
- `src/approach/bicyc_lebt_apg.py`: `__init__` builds `self._c102_acc =
  WCAStats()` when active; `post_train_process` emits one `h6_c102_wca`
  record per LEBT-active task via `_apg_emit` and resets.
- `tests/test_h6_c102_wca.py`: 10 CPU tests (V1–V10 contract).

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "On LEBT-active tasks H6-AR's only backbone-reaching KD term is the paired new->old anchor L_new2old = mean_b ||D_g(z_new_b)-z_old_b||^2 measured in the isotropic Euclidean metric, weighted by lambda_bi=2.95. The frozen teacher batch distribution is strongly anisotropic (C100: feature power 16.4 P0 vs 121.3 P3; anchor MSE 2.1 vs 38.4), so coordinate MSE spends the largest penalty on the broad current-task directions needed for CE acquisition and the least on the narrow directions the normalized readout resolves sharply. Measuring the same paired residual in the Mahalanobis metric of the teacher batch distribution (canonical readout shrink-3 correlation precision, trace-normalised mean eigenvalue 1) releases broad directions and strengthens narrow ones at unchanged lambda_bi and unchanged pairing.", "falsifier": "c102_wca_frob_dev_mean == 0 and c102_wca_ratio_mean == 1 on all LEBT tasks (inert); or active metric (frob_dev > 0) yet any of six P0/P3 10ep/30ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3); or retention cells t8/t13 / d_F_last degrade while acquisition cells improve; or opposite-sign protocol/long-horizon reversal not explained by c102_wca_cond telemetry.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->

## Verification contract summary

- V1 flag only H6-AR + env kill switch + frozen hash; V2 isotropic teacher
  ⇒ `P = I` and exact parent MSE; V3 independent float64 reference; V4 shape
  invariance + degree-2 scaling; V5 anisotropy eigenweights (broad direction
  < 1 < complement average); V6 gradient only via `z_hat`, exact
  `(2/(BS)) r P`; V7 fail-closed; V8 differentiable companion map;
  V9 stats accumulator/record; V10 source wiring.
- Server CPU: fresh exact-named dir, base archive + changed-file overlay,
  SHA256 per file, remote AST, new tests + 15-module related regression;
  results in `research_evidence.md` §5 / bundle `verification_plan`.

## Falsifier summary

Inert (`frob_dev == 0`, ratio 1), active but non-binding (any signed delta
≤ 0 or coverage shortfall), opposite-direction retention/acquisition effect,
protocol/long-horizon reversal not explained by `c102_wca_cond` telemetry,
or production numeric failure. Formal 10ep seed0 screen, 30ep seed0
confirmation and 200ep seeds [0,1] are Controller-owned.
