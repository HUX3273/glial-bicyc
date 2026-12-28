# C099 — Norm-Preserving Pareto Feature Merge (statement-level pseudocode)

## 1. Pure merge operator (`src/approach/h6_pareto_feature.py`)

```python
def pareto_feature_merge(grad_ce, grad_kd, *, eps=1e-12):
    # fail closed on malformed input (never silently skip)
    if grad_ce.shape != grad_kd.shape: raise ValueError(...)
    if grad_ce.device != grad_kd.device: raise ValueError(...)
    if not (isfinite(grad_ce).all() and isfinite(grad_kd).all()):
        raise FloatingPointError(...)

    with no_grad():
        ce, kd = grad_ce.detach(), grad_kd.detach()
        ce_sq   = dot(ce, ce)
        kd_sq   = dot(kd, kd)
        dot     = dot(ce, kd)
        ce_norm = sqrt(ce_sq)
        kd_norm = sqrt(kd_sq)
        original = ce + kd
        original_norm = norm(original)
        denom = sum((ce - kd)^2)
        cosine = dot / max(ce_norm * kd_norm, eps)

        active = (dot < 0) and (ce_sq > eps) and (kd_sq > eps)
        alpha = 0.5
        merged = original
        degenerate = False

        if active and denom > eps:
            alpha = clamp((kd_sq - dot) / denom, 0, 1)
            pareto = alpha * ce + (1 - alpha) * kd
            pareto_norm = norm(pareto)
            if pareto_norm > eps
               and original_norm > eps
               and pareto_norm > 1e-6 * original_norm:
                merged = pareto * (original_norm / pareto_norm)
                if dot(merged, ce) < -1e-6 * original_norm * ce_norm
                   or dot(merged, kd) < -1e-6 * original_norm * kd_norm:
                    merged = original
                    degenerate = True
            else:
                degenerate = True
        else:
            active = False

        stats = {
          pareto_active:        float(active and not degenerate),
          pareto_degenerate:    float(degenerate),
          pareto_cos:           cosine,
          pareto_alpha_ce:      alpha,
          pareto_ce_norm:       ce_norm,
          pareto_kd_norm:       kd_norm,
          pareto_original_norm: original_norm,
          pareto_merged_norm:   norm(merged),
          pareto_norm_ratio:    norm(merged) / max(original_norm, eps),
          pareto_dot_ce_after:  dot(merged, ce),
          pareto_dot_kd_after:  dot(merged, kd),
        }
        return merged, stats
```

## 2. Training-path wiring (`bicyc_apg.Appr.train_backbone`)

```python
features = model(images)
if epoch < int(nepochs * 0.01):
    features = features.detach()

features_cls, features_kd, probe_cls, probe_kd, handles = \
    self._route_features(features, t, P_np)
# features_cls = route_gradient(features, P)           (APG plastic channel)
# features_kd  = features.view_as(features)            (identity backward)

try:
    cls_loss, logits = criterion(features_cls, targets)
    total_loss, kd_loss = distill_bidirectional(
        t=t, base_loss=cls_loss, features=features_kd,
        distiller=distiller, adapter=adapter, images=images)

    # ... optional t==0 FP-CE terms (unchanged) ...

    if alpha > 0:
        ac, _ = loss_ac(features_cls, beta)
        total_loss = total_loss + alpha * ac

    # ---- C099 Pareto arbitration (only when configured and t > 0) ----
    cfg = getattr(self, "_h6_cfg", None)
    pareto_stats = None
    if t > 0 and features.requires_grad and flag(cfg.use_pareto_feature_merge):
        if not cls_loss.requires_grad or not kd_loss.requires_grad:
            raise RuntimeError("H6-AR-PARETO requires differentiable CE and KD losses")
        g_ce = autograd.grad(cls_loss, features, retain_graph=True,
                             create_graph=False, allow_unused=True)[0]
        g_kd = autograd.grad(kd_loss, features, retain_graph=True,
                             create_graph=False, allow_unused=True)[0]
        if g_ce is None or g_kd is None:
            raise RuntimeError("H6-AR-PARETO could not observe both CE and KD "
                               "gradients at the shared feature tensor")
        g_merged, pareto_stats = pareto_feature_merge(g_ce, g_kd)
        probe_cls.update(pareto_stats)
        if pareto_stats["pareto_active"] > 0.5:
            g_ce_fixed, g_kd_fixed, g_merged_fixed = (
                g_ce.detach(), g_kd.detach(), g_merged.detach())

            def _pareto_feature_hook(grad):
                return grad - g_ce_fixed - g_kd_fixed + g_merged_fixed

            handles.append(features.register_hook(_pareto_feature_hook))

    # ... Stage A diagnostics (unchanged) ...
    total_loss.backward()
    self._apg_capture_gradients(...)
finally:
    for handle in handles:
        handle.remove()          # per-batch removal, no accumulation

# optimizer/global clip path unchanged:
torch.nn.utils.clip_grad_norm_(flat_params, 1.0)
optimizer.step()

# telemetry
if batch_idx % 100 == 0 or batch_idx == len(trn_loader) - 1:
    emit(self._apg_batch_record(..., probe_cls, probe_kd, ...))
if pareto_stats is not None:
    emit({"event": "h6_pareto_feature",
          "task": int(t), "epoch": int(epoch), "batch": int(batch_idx),
          **pareto_stats})
```

Backward-effect identity: for any other objective `L_aux` touching `z`,

```
d(L_CE + L_KD + L_aux)/dz after hook
  = (g_ce + g_kd + g_aux) - g_ce - g_kd + g_merged
  = g_merged + g_aux
```

(bit-identical `g_ce + g_kd + g_aux` when not active; classifier head
parameters receive gradients through `features_cls` outputs only; distiller
and adapter parameters receive gradients from their own module paths only;
`flat_params` clipping remains a single global `clip_grad_norm_(..., 1.0)`).

## 3. Config wiring

```python
# h6_invariant_ops.H6InvariantConfig (appended last, default False)
use_pareto_feature_merge: bool = False

# glia61.config.candidate_h6_config
"H6-AR": dict(existing H6-AR fields ...,
              use_pareto_feature_merge=True)
"H6-AR-PARETO": dict(identical arm fields, use_pareto_feature_merge=True)
candidate_h6_config_ids() includes "H6-AR-PARETO"
VARIANT_TO_MODE["H6-AR-PARETO"] = "qmc_gaussian_closure"
# FROZEN_H6_EFF and config_hash unchanged (2d93f81d...b287)
```

## 4. Verification pseudocode (CPU tests)

```
identity:        g_kd = 0.5 g_ce                -> merged == g_ce + g_kd exactly; active=0
conflict:        ce=[1,0], kd=[-0.5,1]          -> active=1, cos<0, ||merged||==||ce+kd||,
                                                   dot(merged,ce)>0, dot(merged,kd)>0
symmetry:        merge(ce,kd) == merge(kd,ce)
antiparallel:    ce=[1,0], kd=[-1,0]            -> merged == sum; degenerate=1
zero:            ce=0                            -> merged == sum; active=0
validation:      shape mismatch -> ValueError; NaN -> FloatingPointError
hook:            x[requires_grad]; ce=x·w_c; kd=x·w_p + c*private;
                 aux=0.25||x||^2; hook = x.grad - g_ce - g_kd + merged;
                 backward(ce+kd+aux) -> x.grad == merged + g_aux,
                 classifier/private grads unchanged; fresh graph after
                 handle.remove() uses raw path
wiring:          source assertions; H6-AR flag True; alias resolves;
                 frozen hash unchanged
```
