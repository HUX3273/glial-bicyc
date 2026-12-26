# C065 — evidence and source map (feature-level gradient-conflict projection, FGC)

## 1. Source positions (base `7df25908` = C015 `7dfec324` + harness sync)

| Object | Location | Fact |
|---|---|---|
| Backbone feature tensor | `src/approach/bicyc_apg.py:917` `features = self.model(images)` | `[B, 64]` shared by CE/AC and KD |
| APG feature routing | `src/approach/bicyc_apg.py:921-922` `_route_features`; `apg_geometry.py:412-422 route_gradient`; `apg_geometry.py:325-346 GradientPrecondition` | identity forward, backward `grad_output @ P.T`; `features_cls = route_gradient(features, P)`, `features_kd = features.view_as(features)` |
| Acquisition objective | `src/approach/bicyc_apg.py:925` `cls_loss, logits = criterion(features_cls, targets)`; `:950-952` `ac, _ = loss_ac(features_cls, self.beta); total_loss += self.alpha * ac` | alpha=1.0, beta=1.0 |
| Routed stability term | `src/approach/bicyc_lebt.py:1169-1224` `_distill_routed` | `kd = lam_bi*(L_new2old+L_old2new) + lambda_cycle*(L_cycle_new+L_cycle_old) + lambda_pair*L_pair`; only `L_new2old` via `D_g(z_new)` and `L_pair` via `z_old_hat = D_g(z_new)` depend on `z_new`; `L_old2new`, `L_cycle_new`, `L_cycle_old` use `z_new.detach()` / `z_old` |
| Backward / clip | `src/approach/bicyc_apg.py:970` `total_loss.backward()`; `:978` `clip_grad_norm_(flat_params, 1.0)` | one SGD step per batch, lr 0.01 for t>0 |
| H6-AR config | `src/approach/glia61/config.py:354-361` | entry active for all research runs; `FROZEN_H6_EFF` lines 20-48 hash `2d93f81d...b287` |
| Config dataclass | `src/approach/h6_invariant_ops.py:28-148` | last existing field `use_apg_support_refresh`; new flag appended after it |
| Pre/post hooks | `src/approach/bicyc_lebt_apg.py:212` `pre_train_process`, `:419` `post_train_process` | `_apg_emit` writes JSONL to `diag/apg_s0.jsonl` |

## 2. Historical evidence cited

- C015 parent 10ep seed0 (v3_strict passed): P0 d_A_inc +0.469, d_A_last
  +1.44, d_F_last +1.73, coverage 8/10; P3 +0.909 / +1.94 / +0.74, coverage
  16/20 (`autoresearch-lifecycle/evidence/C015/10ep/result.json`). Per-task
  terminal deltas: P0 `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`;
  P3 `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4, 8.8, -2.0,
  -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
- C015 30ep seed0 (failed): P0 +0.02 / +0.268 / -0.43, coverage 5/10; P3
  +1.35 / +0.346 / +0.28, coverage 13/20.
- C051 (sample-conditional anchor dose, `L_new2old` per-sample cosine weights)
  passed 10ep seed0: P0 +0.469 / +1.44 / +1.79, 8/10; P3 +0.878 / +1.70 /
  +0.69, 16/20; P0 terminal `[3.5, 0.5, 3.3, 1.7, 2.8, -0.7, 4.9, 0.0, 0.0,
  -1.6]`, P3 `[1.4, 1.6, 1.2, 1.2, 7.4, 0.4, 5.2, 1.8, -1.8, 3.0, 0.6, 0.4,
  9.0, -1.4, -1.4, 2.0, 2.2, 0.6, 4.4, -3.8]`.
- C063 (drift-ratio anchor DRA) and C064 (within-task KD epoch ramp KDR), the
  failed siblings of this task: both `ALGORITHM_GATE_FAILED`, coverage P0
  6/10, P3 15/20, gate reasons "coverage P0 seed0 6/10 < 8/10 (80%)",
  "coverage P3 seed0 15/20 < 16/20 (80%)":
  - C063: P0 +0.4465 / +1.36 / +1.69; P3 +0.8919 / +1.66 / +0.44; P0 terminal
    `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3, -0.7, -0.2, -1.6]`; P3 `[2.6, 1.6,
    1.2, 2.0, 5.0, 0.4, 6.4, 1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6,
    2.2, 2.0, 1.0, 4.4, -3.4]`.
  - C064: P0 +0.4310 / +1.38 / +1.67; P3 +0.8626 / +1.70 / +0.59; P0 terminal
    `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1, -0.1, -0.2, -2.0]`; P3 `[2.2, 1.2,
    1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6, 3.6, 0.0, 0.4, 9.0, -2.0, -2.8,
    2.0, 2.8, 1.8, 4.4, -4.0]`.
- Canonical readouts in the lineage: newest tasks have no forgetting component
  (terminal delta = acquisition; P0 t9 -2.0, P3 t19 -2.6 at C015), so the
  negative newest-task cells are pure acquisition deficits.
- Historical readout note (C061 claim, verified from `bicyc.py:360-365,
  699-710`): the official readout is L2-normalised Mahalanobis with
  `covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))`; for LEBT-active stages
  the deployed H6-AR `_evaluate_raw_gate` uses raw features with the same
  precision matrices.

## 3. Mechanism-level novelty check (7-field fingerprint comparison)

| Candidate | Causal explanation | Math object | Intervention site |
|---|---|---|---|
| C051 | anchor dose not matched to old-support relevance | per-sample scalar weights `w_i` on `L_new2old` | loss weight |
| C064 | anchor too strong in early high-LR epochs | epoch-fraction scalar ramp `m(e)` on whole KD | loss weight |
| C063 | unbounded backbone parameter drift | quadratic parameter anchor with self-calibrated radius | parameter space |
| C053 | CE head radial geometry | cosine/radial-equalised CE input | CE criterion |
| **C065** | **gradient direction conflict at shared feature tensor** | **per-sample orthogonal projection `g_stab <- g_stab + c`, `<c, z>` linear term** | **feature-gradient geometry of the routed KD term** |

No candidate in C001-C064 modifies the direction of the stability gradient
relative to the acquisition gradient; keyword scan of
`mechanism_fingerprints.json` for gradient-conflict / PCGrad / gradient
surgery returns zero hits. The nearest objects (C051, C064) act on scalar
weights and cannot separate conflicting from agreeing samples.

## 4. Evidence boundaries

- Postmortems expose canonical acc_tag matrices and deltas, not per-batch
  gradient cosines. The candidate therefore carries its own per-task
  `h6_c065_fgc` telemetry (`calls`, `samples`, `conflict_samples`,
  `conflict_batches`, `conflict_*_fraction`, `cosine_*`,
  `removed_frac_*`, `stab_norm_mean`, `corr_norm_mean`, `skipped`) and relies
  on `diag_counts` (`lebt`, `apg`, `pgq`) only as module activation evidence.
- The feature-level projection is exact by construction on any batch where
  both gradients are available; when features are detached (e.g. the first
  epochs of a 200ep task where `bicyc_apg.py:918-919` detaches) the helper
  returns no correction and counts a skip.
- Pre-LEBT tasks (t < 5), `t = 0`, and the non-routed official BiCyC path are
  untouched; the hypothesis is restricted to the routed KD term.

## 5. Falsifier linkage

The card's `H6_MECHANISM_EVIDENCE` block declares `activation_counts`
(`lebt`, `apg`, `pgq`) that must stay non-zero in `diag_counts`; the
candidate-specific evidence is the `h6_c065_fgc` records in
`diag/apg_s0.jsonl`. A run with `calls == 0` or `conflict_batches == 0` on
routed tasks is an invalid test (no conflict object), not a falsification.
