# C053 — RAH research evidence

## Source-level facts (base commit `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`)

- `src/approach/bicyc.py` `Appr.train_backbone` (lines ~371-497): `features =
  self.model(images)`; `cls_loss, logits = criterion(features, targets)` where
  `criterion = self.criterion(local_C, self.S, self.device, smoothing=0.0)`
  and `self.criterion = CE` (`src/approach/criterions/ce.py`: `head =
  torch.nn.Linear(sz_embedding, nb_classes)` on raw features).
- `src/approach/bicyc_apg.py` `Appr.train_backbone` (lines ~815-1040):
  `features_cls, features_kd, ... = self._route_features(features, t, P_np)`;
  `cls_loss, logits = criterion(features_cls, targets)`; `loss_ac(features_cls,
  self.beta)` with `alpha=1.0, beta=1.0`; `flat_params` gradient clipped to 1.0.
  `route_gradient` is identity in forward (APG routes only the backward
  gradient of the feature tensor), so `features_cls` forward equals `features`.
- `src/approach/bicyc.py` `Appr.eval` (lines ~681-714): for the official
  `classifier == "bayes"` path with `is_normalization=True`,
  `diff = F.normalize(features, p=2, dim=-1) - F.normalize(self.means, p=2,
  dim=-1)`, `res = diff @ self.covs_inverted @ diff`, `argmin`. The readout is
  a unit-sphere nearest-prototype rule; feature norms are discarded.
- `fsccl74/run_h6_reset.py` `patch_eval_official` (lines ~81-101): LEBT-active
  eval is `super(bicyc_lebt.Appr, self).eval` = the official `bicyc.Appr.eval`.
- `src/approach/bicyc_lebt.py` `_distill_routed` (lines ~1024-1224):
  `L_new2old = F.mse_loss(D_g(z_new), z_old)` (lambda_bi = 2.95 frozen),
  `L_old2new = F.mse_loss(A_g(z_old), z_new.detach())`, cycle weight 2.0,
  `L_pair = angular_scc(...)` weight 0.05. `z_new = features` is the raw
  feature tensor.
- `src/approach/glia61/config.py` `FROZEN_H6_EFF`: `GLIA_LAMBDA_BI=2.95`,
  `GLIA_LEBT_START_TASK=5`, `GLIA_APG_START_TASK=6`; `H6-AR` entry enables
  `whitened_centers_fisher`, `qmc_gaussian_closure`,
  `use_amap_separability_apg`, `use_apg_support_refresh`.
- `research/RESEARCH_STATE.md` line 228: C13 `--lossnorm c13` 10ep P0
  −0.11/−0.01/+0.07 (noise) — the raw-feature MSE scale drift itself was
  measured but a global scalar KD normalisation was not adopted.

## Historical experimental facts (read-only evidence, no re-run)

- C015 10ep seed0 (STAGE_PASSED): P0 d_A_last +1.44, d_A_inc +0.469, d_F_last
  +1.73, coverage 8/10; terminal deltas `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8,
  0.2, 0.4, -2.0]`; diag deltas t5 -1.2, t6 +1.9, t7 +0.4, t8 -2.0, t9 -2.0.
  P3 d_A_last +1.94, d_A_inc +0.909, d_F_last +0.74, coverage 16/20; terminal
  deltas `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8,
  -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
  (evidence `autoresearch-lifecycle/evidence/C015/10ep/result.json`)
- C015 30ep seed0 (ALGORITHM_GATE_FAILED): P0 +0.02 / +0.268 / -0.43, coverage
  5/10; P3 +1.35 / +0.346 / +0.28, coverage 13/20.
- C051 30ep seed0 (ALGORITHM_GATE_FAILED): P0 +0.229 / +0.229 / -0.350,
  coverage 5/10; P3 +1.530 / +0.363 / +0.670, coverage 13/20. Per-task 30ep
  P0 diag deltas: t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2 (every LEBT-era
  task below B0); terminal deltas `[2.4, -0.8, 1.3, -1.8, 0.3, -1.8, -2.1,
  2.1, 0.1, -1.2]`.
  (evidence `autoresearch-lifecycle/evidence/C051/30ep/per_seed/*/seed0/`)
- C045 (bypass-detached D_g transport, 10ep): P0 coverage 9/10, deltas
  +0.53/+1.70/+1.14, terminal deltas `[3.1, 0.7, 3.0, 0.2, -0.2, 1.0, 4.9,
  1.6, 1.5, 1.2]` (t9 +1.2 vs parent -2.0); P3 coverage 14/20, d_F_last -1.00.
- C047 (affine-frame anchor, 10ep): P0 coverage 8/10, +1.65/+0.50/+0.45; P3
  coverage 12/20, d_F_last -3.83, late tasks t16-t19 +8.0/+9.4/+12.8/+9.2.
- C046 (eval-only precision trace equalisation): P0 6/10, P3 16/20 (all deltas
  positive) — readout-state edits move P3 coverage but not P0.
- C043/C044/C048/C049/C050/C052: 10ep coverage 4-7/10 (P0) and 10-14/20 (P3)
  with verified activation; all six aggregate deltas positive in several.
- C015 30ep raw old-class covariance trace: P0 273.6 (t5) -> 605.2 (t9), P3
  325.8 -> 1984.6 while between-class scatter stayed ~143.7-160.3 (P0) and
  0.481 -> 0.196 SNR (P3). (knowledge archive C015)

## Why this mechanism and not the falsified families

- Mask/profile re-parameterisations of LEBT routing / D_g (C049, C050 and
  earlier) are on the do-not-repeat list; RAH does not touch any mask.
- Anchor geometry (C045 bypass Jacobian, C047 affine frame, C051 per-sample
  dose) is a crowded, falsified-at-30ep family; RAH leaves the anchor intact.
- Transport closures (C011, C016, C026, C028, C032, C033, C039, C042, C043,
  C044, C048) are falsified at 10ep coverage; RAH leaves transport untouched.
- Readout-state edits (C035/C036 inert, C046) act at eval; RAH acts only in
  the acquisition criterion.

## Files changed by C053

1. `src/approach/h6_c053_rah.py` (new)
2. `src/approach/criterions/ce.py`
3. `src/approach/bicyc_apg.py`
4. `src/approach/bicyc_lebt_apg.py`
5. `src/approach/h6_invariant_ops.py`
6. `src/approach/glia61/config.py`
7. `tests/test_h6_c053_rah.py` (new)
