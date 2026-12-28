# C096 — MRAA-CTRL statement-level pseudocode

## 1. Module helpers (`src/approach/h6_c096_mraa_control.py`)

```
ENV_FLAG = "GLIA_H6_C096"
ANCHOR_WEIGHT = 1.0

FUNCTION flag_enabled(cfg):
    IF os.environ.get(ENV_FLAG, "") == "0": RETURN False
    RETURN bool(getattr(cfg, "use_mraa_anchor", False))
           AND bool(getattr(cfg, "use_mraa_cardinality_control", False))

FUNCTION memory_referenced_anchor_control(z_new, z_old, old_means, normalize,
                                          weight=ANCHOR_WEIGHT,
                                          reference_classes=None):
    # shapes: z_new [B,S], z_old [B,S], old_means [C,S]
    IF any input not 2-D: RAISE ValueError
    IF z_new.shape != z_old.shape: RAISE ValueError
    IF old_means.shape[1] != z_new.shape[1]: RAISE ValueError
    IF old_means.shape[0] < 1 or z_new.shape[0] < 1: RAISE ValueError

    target_old = z_old.detach().to(device=z_new.device, dtype=z_new.dtype)
    means      = old_means.detach().to(device=z_new.device, dtype=z_new.dtype)

    IF normalize:
        u_new   = F.normalize(z_new, p=2, dim=-1, eps=1e-12)      # gradient path
        u_old   = F.normalize(target_old, p=2, dim=-1, eps=1e-12)
        u_means = F.normalize(means, p=2, dim=-1, eps=1e-12)
    ELSE:
        u_new, u_old, u_means = z_new, target_old, means

    s_new = u_new @ u_means.t()                  # [B, C], differentiable
    WITH no_grad:
        s_old = u_old @ u_means.t()              # [B, C], detached target
    diff = s_new - s_old
    loss_raw = diff.pow(2).mean()                # mean over B*C pairs
    n_old = int(old_means.shape[0])
    n_ref = n_old IF reference_classes is None ELSE int(reference_classes)
    IF n_ref < 1: RAISE ValueError

    fixed_scale           = 1.0                  # ablation: applied multiplier fixed
    counterfactual_scale  = sqrt(float(n_old) / float(n_ref))   # telemetry only
    effective_weight      = float(weight) * fixed_scale
    loss = effective_weight * loss_raw           # identical to C094 MRAA

    WITH no_grad:
        batch_size  = int(z_new.shape[0])
        class_count = n_old
        IF normalize:
            z_norm = ||z_new.detach()||_2 per row, clamp_min(1e-12)
            grad_u = (2 * effective_weight / (batch_size * class_count))
                     * (diff.detach() @ u_means
                        - sum_c(diff.detach() * s_new.detach()) per row
                          * u_new.detach())
            grad_z = grad_u / z_norm
        ELSE:
            grad_z = (2 * effective_weight / (batch_size * class_count))
                     * (diff.detach() @ u_means)
        per_sample_grad_norm = ||grad_z[i]||_2 per row
        feature_grad_norm = ||grad_z||_F
        stats = {
            mraa_samples: batch_size,
            mraa_classes: n_old,
            mraa_reference_classes: n_ref,
            mraa_cardinality_scale_fixed: fixed_scale,
            mraa_counterfactual_scale: counterfactual_scale,
            mraa_pairs: batch_size * n_old,
            mraa_loss: loss_raw.detach(),
            mraa_effective_loss: loss.detach(),
            mraa_feature_grad_norm: feature_grad_norm,
            mraa_feature_grad_norm_per_sample: mean(per_sample_grad_norm),
            mraa_feature_grad_norm_counterfactual:
                feature_grad_norm * counterfactual_scale,
            mraa_absdiff_mean: mean(|diff.detach()|),
            mraa_absdiff_max: max(|diff.detach()|),
        }
    RETURN loss, stats
```

## 2. Training hook (`bicyc_lebt.Appr._c096_mraa_control_term`)

```
FUNCTION _c096_mraa_control_term(self, t, z_new, z_old):
    hooks = getattr(self, "_h6_hooks", None)
    cfg   = getattr(hooks, "cfg", None) if hooks is not None else None
    IF NOT h6_c096_mraa_control.flag_enabled(cfg): RETURN None
    means = getattr(self, "means", None)
    IF means is None or means.shape[0] < 1: RETURN None

    IF getattr(self, "_c096_task", None) != int(t):
        self._c096_task = int(t)
        self._c096_stats = {c096_mraa_batches: 0, c096_mraa_samples: 0,
                            c096_mraa_pairs: 0, c096_mraa_loss_sum: 0,
                            c096_mraa_absdiff_sum: 0, c096_mraa_absdiff_max: 0,
                            c096_mraa_active: 1}

    ref = getattr(self, "_c096_mraa_reference_classes", None)
    IF ref is None or int(ref) < 1:
        ref = int(means.shape[0])                 # C0 at first active call
        self._c096_mraa_reference_classes = ref

    TRY:
        loss, st = h6_c096_mraa_control.memory_referenced_anchor_control(
            z_new, z_old, means, bool(self.is_normalization),
            weight=h6_c096_mraa_control.ANCHOR_WEIGHT,
            reference_classes=ref)
    EXCEPT Exception: print skip; RETURN None
    IF loss is None OR NOT torch.isfinite(loss): RETURN None

    acc = self._c096_stats
    acc[c096_mraa_batches] += 1
    acc[c096_mraa_counterfactual_scale_sum] += st.mraa_counterfactual_scale
    acc[c096_mraa_reference_classes] = st.mraa_reference_classes
    acc[c096_mraa_samples] += st.mraa_samples
    acc[c096_mraa_pairs] += st.mraa_pairs
    acc[c096_mraa_loss_sum] += st.mraa_loss
    acc[c096_mraa_effective_loss_sum] += st.mraa_effective_loss
    acc[c096_mraa_feature_grad_norm_sum] += st.mraa_feature_grad_norm
    acc[c096_mraa_feature_grad_norm_per_sample_sum]
        += st.mraa_feature_grad_norm_per_sample
    acc[c096_mraa_feature_grad_norm_counterfactual_sum]
        += st.mraa_feature_grad_norm_counterfactual
    acc[c096_mraa_absdiff_sum] += st.mraa_absdiff_mean
    acc[c096_mraa_absdiff_max] = max(acc[c096_mraa_absdiff_max],
                                     st.mraa_absdiff_max)
    RETURN loss
```

## 3. Loss integration inside `bicyc_lebt.Appr._distill_routed`

```
# LEBT-active path (t > 0, ctl.P_A is not None)
WITH no_grad:
    z_old = self.old_model(images)
...
z_new = features                      # identity-view backbone feature tensor
...
L_new2old = ...                       # parent coordinate anchor through D_g (unchanged)
L_old2new = ...                       # parent adapter objective (unchanged)
... L_cycle_new, L_cycle_old, L_pair, L_engram (unchanged) ...
L_engram = ctl.ecaf_engram_loss(A_g)
_mraa_ctrl_term = None
_mraa_ctrl_fn = getattr(self, "_c096_mraa_control_term", None)
IF _mraa_ctrl_fn is not None:
    _mraa_ctrl_term = _mraa_ctrl_fn(t, z_new, z_old)
lam_bi = float(self.lambda_bi) * (task/budget/frac scales, unchanged)
kd = lam_bi * (L_new2old + L_old2new)
   + lambda_cycle * (L_cycle_new + L_cycle_old)
   + lambda_pair * L_pair
IF L_tctc_geom is not None: kd += tctc_geom * L_tctc_geom
IF L_engram   is not None: kd += ecaf_leng * L_engram
IF _mraa_ctrl_term is not None: kd = kd + _mraa_ctrl_term   # fixed scale 1.0
RETURN base_loss + kd, kd
```

Pre-LEBT tasks take `_distill_bidirectional_raw -> super().distill_bidirectional`
and never reach `_distill_routed`; MRAA-CTRL is active only on LEBT-active tasks.

## 4. Task-end telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```
_mraa_ctrl_st = getattr(self, "_c096_stats", None)
IF _mraa_ctrl_st and _mraa_ctrl_st.c096_mraa_batches > 0:
    TRY:
        rec = {event: "h6_c096_mraa_control", phase: "task_end", task: int(t)}
        rec.update(_mraa_ctrl_st)
        nb = max(_mraa_ctrl_st.c096_mraa_batches, 1)
        rec.c096_mraa_loss_mean = _mraa_ctrl_st.c096_mraa_loss_sum / nb
        rec.c096_mraa_absdiff_mean = _mraa_ctrl_st.c096_mraa_absdiff_sum / nb
        rec.c096_mraa_effective_loss_mean =
            _mraa_ctrl_st.c096_mraa_effective_loss_sum / nb
        rec.c096_mraa_counterfactual_scale_mean =
            _mraa_ctrl_st.c096_mraa_counterfactual_scale_sum / nb
        rec.c096_mraa_reference_classes =
            int(_mraa_ctrl_st.c096_mraa_reference_classes)
        rec.c096_mraa_feature_grad_norm_mean =
            _mraa_ctrl_st.c096_mraa_feature_grad_norm_sum / nb
        rec.c096_mraa_feature_grad_norm_per_sample_mean =
            _mraa_ctrl_st.c096_mraa_feature_grad_norm_per_sample_sum / nb
        rec.c096_mraa_feature_grad_norm_counterfactual_mean =
            _mraa_ctrl_st.c096_mraa_feature_grad_norm_counterfactual_sum / nb
        self._apg_emit(rec)                  # written to apg diag JSONL
        print("[c096-mraa] task ...")
    EXCEPT: print skip
    self._c096_stats = None
```

## 5. Config registration

```
table["H6-AR"] = dict(..., use_mraa_anchor=True,
                      use_mraa_cardinality_control=True)   # Controller variant
table["H6-AR-MRAA-CTRL"] = dict(table["H6-AR"])            # identical alias
VARIANT_TO_MODE["H6-AR-MRAA-CTRL"] = "qmc_gaussian_closure"
candidate_h6_config_ids() includes "H6-AR-MRAA-CTRL"
H6InvariantConfig.use_mraa_anchor: bool = False            # appended last
H6InvariantConfig.use_mraa_cardinality_control: bool = False
```
