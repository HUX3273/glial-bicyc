# C052 — evidence and source map (live-frame protection basis)

## 1. Source locations (base commit 9d8505dcbf2c4518ace400b597f6bd79f1268f16)

| object | location | role |
| --- | --- | --- |
| composite plastic-channel operator | `src/approach/bicyc_lebt_apg.py::Appr._current_operator` | `P = 0.25*((1-b)I + b P_APG) + 0.75*(I - proj Q_eff Q_eff^T)` with `apg_blend=0.10`, `apg_old_proj=0.5`, `apg_old_mix=0.75` (FROZEN_H6_EFF, `glia61/config.py`) |
| old-class protection basis | `bicyc_lebt_apg.Appr._build_old_class_basis` (called in `pre_train_process`) | top-16 right singular vectors of the centered stored old-class means `self.means[:n_old]` |
| P_old weights | `_install_apg_support_prior` + `h6_invariant_ops.apg_pold_protection_weights` | per-direction confidence `c_j/max(c)` computed on the same old-frame statistics at task start |
| frame of stored means | `bicyc_lebt._adapt_routed` (QMC pushforward via `A_g`) and `bicyc.create_distributions` | at the end of task `t-1` the means are written in frame `t-1` = the frame of `old_model` at task `t` |
| live features | `bicyc_apg.Appr.train_backbone` (`features = self.model(images)`) and `bicyc_lebt._distill_routed` (`z_old = self.old_model(images)`, `z_new = features`) | paired `(z_old, z_new)` for the Procrustes estimate |
| gradient channel | `bicyc_apg.Appr._route_features` → `route_gradient(features, P)` (`GradientPrecondition.backward`: `grad @ P.T`) | CE + anti-collapse feature gradient is left-multiplied by `P` in the live frame |
| diagnostic channel | `_apg_emit` → `apg_s<seed>.jsonl` (`diag_counts["apg"]`) | `c052_live_frame_basis` records |

## 2. Quantitative motivation (canonical evidence, read-only)

C015 evidence bundle `autoresearch-evidence:research/h6_autoresearch/candidates/C015/`:
- 10ep seed0: vector +1.440/+0.469/+1.730 (P0), +1.940/+0.909/+0.740 (P3);
  coverage 8/10 and 16/20; newest-task terminal delta −2.0 (P0 t9) / −2.6
  (P3 t19).
- 30ep seed0: vector +0.020/+0.268/−0.430 (P0), +1.350/+0.346/+0.280 (P3);
  coverage 5/10 and 13/20; P3 birth deltas t4 −3.4, t10 −6.4, t12 −2.4.

Frontier snapshot `ms_18cf5923f401e343` (mechanism fingerprints):
- C040: the deployed dynamic APG term enters the composite with weight
  `0.25 * 0.10 = 0.025`, so APG-state changes (C018 near-identity K transport,
  C023 reset, C040 effective-rank decay) barely move the operator; the static
  old-class projector carries `0.75 * 0.5 = 0.375` of the CE gradient.
- C024 tried a static re-aiming of that projector into the current task's
  class span in the same old frame (failed 7/10, 14/20); C049/C050 changed its
  weights / branch polarity (failed).
- C015's own 30ep diagnosis (C018 archive): APG support rank saturates at 16
  and the old covariance grows; the LEBT-era tasks are the failing ones.

Rationale for C052: the protector `Q` is defined in the frame of the `t-1`
backbone while the gradient it filters is computed at the `t` backbone.  No
candidate has measured or corrected the frame of `Q` during the task.

## 3. Novelty / anti-duplication check (7-field fingerprints)

- failure_source: LEBT-era acquisition/retention deficits under a projector
  whose basis coordinates are stale while the backbone drifts.
- core_hypothesis: rotate the protection basis into the live frame via the
  observable paired-feature orthogonal Procrustes rotation.
- intervened_mechanism: `_current_operator` old-class projector basis only.
- key_math_change: `Q_live = R^T Q`, `R = U V^T` from `Z_old_c^T Z_new_c`.
- expected_path: aligned protection of old directions in the live frame.
- falsifying_prediction: active rotation (`rotation_events>0`,
  `basis_subspace_shift>0`) yet coverage/delta failure or P3 F_last degradation.
- verification_result: pending Controller.

None of C001–C051 uses Procrustes/frame tracking of `Q`; C018 transports the
APG activity covariance `K` (2.5% channel) with a local Jacobian, a different
object and channel.

## 4. What would support / refute

Support: `c052_live_frame_basis` shows non-trivial `frob_dev_mean` and
`basis_subspace_shift > 0` on routed tasks and 10ep clears all six deltas and
both coverage thresholds, with P0/P3 retention (F_last) at least as good as
C015.
Refute: non-trivial rotation yet no gate improvement; or near-identity
rotation everywhere (`frob_dev_max < 1e-3`) showing the frame does not rotate
in practice (hypothesis untestable in this regime).
