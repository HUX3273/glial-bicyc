# C065 — statement-level pseudocode (feature-level gradient-conflict projection, FGC)

```text
# ---------------------------------------------------------------------------
# src/approach/h6_c065_fgc.py
# ---------------------------------------------------------------------------

def feature_conflict_projection(g_stab, g_acq, eps=1e-12):
    # both tensors [B, S], same shape
    if g_stab.ndim != 2 or g_acq.ndim != 2 or g_stab.shape != g_acq.shape:
        raise ValueError(...)
    gs = detach(g_stab).float()                 # [B, S]
    ga = detach(g_acq).float()                  # [B, S]
    dot = (gs * ga).sum(dim=1)                  # [B]
    ga_sq = (ga * ga).sum(dim=1)                # [B]
    conflict = (dot < 0.0) & (ga_sq > eps)      # [B] bool
    safe = clamp_min(ga_sq, eps)
    coeff = where(conflict, -dot / safe, 0)     # [B]
    corr = coeff.unsqueeze(1) * ga              # [B, S] detached
    stab_norm = norm(gs, dim=1); acq_norm = norm(ga, dim=1)
    corr_norm = norm(corr, dim=1)
    cos = dot / (stab_norm * acq_norm + eps)
    removed_frac = corr_norm / (stab_norm + eps)
    stats = {samples: B, conflict_samples: sum(conflict),
             conflict_fraction: mean(conflict),
             cosine_mean: mean(cos),
             cosine_conflict_mean: mean(cos[conflict]) or 0,
             removed_frac_mean: mean(removed_frac),
             removed_frac_conflict_mean: mean(removed_frac[conflict]) or 0,
             stab_norm_mean: mean(stab_norm),
             corr_norm_mean: mean(corr_norm)}
    return corr.to(dtype=g_stab.dtype), stats


def apply_feature_conflict_projection(base_loss, kd, z_new,
                                      raw_features, features_cls,
                                      alpha=0.0, beta=1.0, loss_ac_fn=None):
    if not (isinstance(kd, Tensor) and kd.requires_grad):
        return None, None
    if raw_features is None or not raw_features.requires_grad:
        return None, None
    if features_cls is None:
        features_cls = raw_features
    with enable_grad():
        acq = base_loss
        if loss_ac_fn is not None and alpha > 0:
            try:
                ac, _ = loss_ac_fn(features_cls, beta)       # L_ac on routed view
                if isfinite(ac).all():
                    acq = base_loss + alpha * ac
            except Exception:
                acq = base_loss
        g_acq  = autograd.grad(acq, raw_features, retain_graph=True,
                               allow_unused=True)[0]
        g_stab = autograd.grad(kd,  z_new,        retain_graph=True,
                               allow_unused=True)[0]
    if g_acq is None or g_stab is None:
        return None, None
    if not (isfinite(g_acq).all() and isfinite(g_stab).all()):
        return None, None
    corr, stats = feature_conflict_projection(g_stab, g_acq)
    # linear term: d/dz <stopgrad(corr), z> = corr
    correction = (corr.detach() * z_new).sum()
    return correction, stats


class FGCTracker:
    reset(): calls = samples = conflict_samples = conflict_batches = 0;
             cosine_sum = cos_conf_sum = removed_sum = removed_conf_sum = 0;
             stab_norm_sum = corr_norm_sum = 0; skipped = 0
    observe(stats):
        n = stats.samples; cs = stats.conflict_samples
        calls += 1; samples += n; conflict_samples += cs
        if cs > 0: conflict_batches += 1
        cosine_sum      += stats.cosine_mean * n
        removed_sum     += stats.removed_frac_mean * n
        stab_norm_sum   += stats.stab_norm_mean * n
        corr_norm_sum   += stats.corr_norm_mean * n
        if cs > 0:
            cos_conf_sum     += stats.cosine_conflict_mean * cs
            removed_conf_sum += stats.removed_frac_conflict_mean * cs
    note_skip(): skipped += 1
    summary():
        calls, samples, conflict_samples, conflict_batches,
        conflict_sample_fraction = conflict_samples / samples (0 if samples == 0),
        conflict_batch_fraction  = conflict_batches / calls   (0 if calls == 0),
        cosine_mean, cosine_conflict_mean, removed_frac_mean,
        removed_frac_conflict_mean, stab_norm_mean, corr_norm_mean,
        skipped
```

## Hook 1 — configuration (`src/approach/h6_invariant_ops.py`, `glia61/config.py`)

```text
# H6InvariantConfig (append last, default off)
use_feature_grad_conflict_projection: bool = False

# candidate_h6_config table, H6-AR entry only
"H6-AR": dict(..., use_apg_support_refresh=True,
              use_feature_grad_conflict_projection=True)
# FROZEN_H6_EFF unchanged (hash 2d93f81d...b287); all other variants False
```

## Hook 2 — construction and batch tensor capture (`bicyc_lebt_apg.Appr`)

```text
# __init__, after _h6_cfg / _h6_hooks are built
if self._h6_cfg is not None and self._h6_cfg.use_feature_grad_conflict_projection:
    self._h6_fgc_tracker = FGCTracker()
else:
    self._h6_fgc_tracker = None
self._h6_fgc_raw_features = None
self._h6_fgc_features_cls = None

# _route_features override (parent result untouched)
def _route_features(self, features, t, P_np):
    out = super()._route_features(features, t, P_np)   # (features_cls, features_kd, ...)
    self._h6_fgc_raw_features = features
    self._h6_fgc_features_cls = out[0] if out else features
    return out

# pre_train_process, before super()
if self._h6_fgc_tracker is not None:
    self._h6_fgc_tracker.reset()
```

## Hook 3 — routed loss (`bicyc_lebt.Appr._distill_routed`, after kd and log_cycle)

```text
ctl.log_cycle(r_new, r_old)
_fgc_total = base_loss + kd
_fgc_hooks = getattr(self, "_h6_hooks", None)
_fgc_cfg = getattr(_fgc_hooks, "cfg", None) if _fgc_hooks is not None else None
if _fgc_cfg is not None and _fgc_cfg.use_feature_grad_conflict_projection:
    _fgc_trk = getattr(self, "_h6_fgc_tracker", None)
    _fgc_corr, _fgc_stats = apply_feature_conflict_projection(
        base_loss=base_loss, kd=kd, z_new=z_new,
        raw_features=getattr(self, "_h6_fgc_raw_features", None),
        features_cls=getattr(self, "_h6_fgc_features_cls", None),
        alpha=float(getattr(self, "alpha", 0.0)),
        beta=float(getattr(self, "beta", 1.0)),
        loss_ac_fn=loss_ac)
    if _fgc_corr is not None:
        _fgc_total = _fgc_total + _fgc_corr          # adds <stopgrad(corr), z_new>
        if _fgc_trk is not None:
            _fgc_trk.observe(_fgc_stats)
    elif _fgc_trk is not None:
        _fgc_trk.note_skip()
    self._h6_fgc_raw_features = None
    self._h6_fgc_features_cls = None
return _fgc_total, kd
```

Notes on state and gradient flow:
- `z_new` is `features_kd` (a `view_as` of the raw feature tensor), so the
  correction flows into the backbone parameters only; `D_g`/`A_g` parameter
  gradients are untouched.
- `torch.autograd.grad(..., retain_graph=True)` never writes `.grad`; the
  subsequent `total_loss.backward()` in `bicyc_apg.train_backbone` sees the
  retained graph and the added linear term.
- The `kd` returned as the second value is the parent scalar (logging only).
- At `t == 0`, `ctl.P_A is None`, or when features were detached, the helper
  returns `(None, None)` and `skipped` is incremented; the parent loss is
  returned unchanged.

## Hook 4 — task-end telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```text
_fgc_tracker = getattr(self, "_h6_fgc_tracker", None)
if _fgc_tracker is not None:
    s = _fgc_tracker.summary()
    self._apg_emit({
        "event": "h6_c065_fgc", "phase": "task_end", "task": int(t),
        "lebt_active": bool(getattr(self, "lebt_active", False)),
        "calls": s["calls"], "samples": s["samples"],
        "conflict_samples": s["conflict_samples"],
        "conflict_batches": s["conflict_batches"],
        "conflict_sample_fraction": s["conflict_sample_fraction"],
        "conflict_batch_fraction": s["conflict_batch_fraction"],
        "cosine_mean": s["cosine_mean"],
        "cosine_conflict_mean": s["cosine_conflict_mean"],
        "removed_frac_mean": s["removed_frac_mean"],
        "removed_frac_conflict_mean": s["removed_frac_conflict_mean"],
        "stab_norm_mean": s["stab_norm_mean"],
        "corr_norm_mean": s["corr_norm_mean"],
        "skipped": s["skipped"]})
```
