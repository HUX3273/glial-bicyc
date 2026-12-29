# C109 (H6-AR-SCC) — Statement-level pseudocode

All code below is the exact manual-branch implementation
(`candidate/H6-AR-SymmetricConflict` @ `57dd9d829f077b90cc83b89af66510c5b863b66c`,
helper blob `8ffcdeea25b053296a604a36c21beb97cd3676ee`, APG blob
`f94bf74588e805d15cd6617971e6953b62d01db7`).

## 1. Operator `symmetric_conflict_merge(grad_ce, grad_kd, eps=1e-12)`

```text
INPUT grad_ce, grad_kd: tensors of identical shape/device, finite
IF shape mismatch: raise ValueError
IF device mismatch: raise ValueError
IF not (isfinite(grad_ce).all() and isfinite(grad_kd).all()): raise FloatingPointError

WITH no_grad:
    ce, kd   = detach(grad_ce), detach(grad_kd)
    cf, kf   = ce.reshape(-1), kd.reshape(-1)
    ce_sq    = dot(cf, cf);  kd_sq = dot(kf, kf)
    dot      = dot(cf, kf)
    ce_norm  = sqrt(ce_sq);  kd_norm = sqrt(kd_sq)
    original = ce + kd;      original_norm = norm(original)
    cosine   = dot / clamp_min(ce_norm * kd_norm, eps)

    merged = original; active = False; degenerate = False
    ce_removed_ratio = 0.0; kd_removed_ratio = 0.0
    projected_norm = original_norm

    IF dot < 0 and ce_sq > eps and kd_sq > eps:
        ce_removed = (dot / kd_sq) * kd
        kd_removed = (dot / ce_sq) * ce
        ce_perp    = ce - ce_removed
        kd_perp    = kd - kd_removed
        projected  = ce_perp + kd_perp
        projected_norm = norm(projected)
        ce_removed_ratio = norm(ce_removed) / clamp_min(ce_norm, eps)
        kd_removed_ratio = norm(kd_removed) / clamp_min(kd_norm, eps)

        IF cosine > -1 + 1e-6
           AND projected_norm > eps
           AND original_norm > eps
           AND projected_norm > 1e-6 * original_norm:
            candidate = projected * (original_norm / projected_norm)
            dot_ce = dot(candidate.reshape(-1), cf)
            dot_kd = dot(candidate.reshape(-1), kf)
            tol_ce = -1e-6 * original_norm * ce_norm
            tol_kd = -1e-6 * original_norm * kd_norm
            IF dot_ce >= tol_ce AND dot_kd >= tol_kd:
                merged = candidate; active = True
            ELSE:
                degenerate = True
        ELSE:
            degenerate = True

    merged_norm = norm(merged)
    stats = {
        scc_active: float(active),
        scc_degenerate: float(degenerate),
        scc_cos: float(cosine),
        scc_ce_norm: float(ce_norm),
        scc_kd_norm: float(kd_norm),
        scc_original_norm: float(original_norm),
        scc_projected_norm: float(projected_norm),
        scc_merged_norm: float(merged_norm),
        scc_norm_ratio: float(merged_norm / clamp_min(original_norm, eps)),
        scc_ce_removed_ratio: float(ce_removed_ratio),
        scc_kd_removed_ratio: float(kd_removed_ratio),
        scc_dot_ce_after: float(dot(merged.reshape(-1), cf)),
        scc_dot_kd_after: float(dot(merged.reshape(-1), kf)),
    }
    RETURN merged, stats
```

## 2. Production wiring in `bicyc_apg.Appr.train_backbone`

Inside the per-batch `try:` block, after `cls_loss`, `total_loss/kd_loss =
distill_bidirectional(...)`, optional FP terms and `alpha * loss_ac(features_cls)`:

```text
_h6_cfg = getattr(self, "_h6_cfg", None)
_scc_stats = None
IF t > 0 AND features.requires_grad AND getattr(_h6_cfg, "use_symmetric_conflict_merge", False):
    IF NOT cls_loss.requires_grad OR NOT kd_loss.requires_grad:
        raise RuntimeError("H6-AR-SCC requires differentiable CE and KD losses")
    g_ce = autograd.grad(cls_loss, features, retain_graph=True,
                         create_graph=False, allow_unused=True)[0]
    g_kd = autograd.grad(kd_loss, features, retain_graph=True,
                         create_graph=False, allow_unused=True)[0]
    IF g_ce is None OR g_kd is None:
        raise RuntimeError("H6-AR-SCC could not observe both CE and KD gradients ...")
    g_merged, _scc_stats = symmetric_conflict_merge(g_ce, g_kd)
    probe_cls.update(_scc_stats)
    IF _scc_stats["scc_active"] > 0.5:
        g_ce_fixed = g_ce.detach(); g_kd_fixed = g_kd.detach()
        g_merged_fixed = g_merged.detach()
        def _scc_feature_hook(grad):
            return grad - g_ce_fixed - g_kd_fixed + g_merged_fixed
        handles.append(features.register_hook(_scc_feature_hook))

... existing stage-A probe / _glia40.prepare_gradients ...
total_loss.backward()
... existing gradient capture ...
finally:
    for handle in handles: handle.remove()
```

After the existing batch-record emission:

```text
IF _scc_stats is not None:
    self._apg_emit({
        "event": "h6_symmetric_conflict",
        "task": int(t), "epoch": int(epoch), "batch": int(batch_idx),
        **_scc_stats,
    })
```

## 3. Configuration resolution

```text
candidate_h6_config("H6-AR"):
    ... parent C074 fields unchanged ...
    use_two_view_flip_consistent_readout = True
    use_symmetric_conflict_merge = True          # enabled on the registered entry
candidate_h6_config("H6-AR-SCC") = dict(candidate_h6_config("H6-AR"))  # exact alias
VARIANT_TO_MODE["H6-AR-SCC"] = "qmc_gaussian_closure"
run_h6_reset.py allowlists include "H6-AR-SCC" for GLIA_H6_RUN_SEED / PGQ diag paths
```

`H6InvariantConfig.use_symmetric_conflict_merge` defaults to `False`, so every
other variant/legacy path is unchanged.
