# C055 USIA — Statement-Level Pseudocode

```
# ---------- src/approach/h6_c055_usia.py ----------

function usia_enabled(cfg, lebt_active):
    if cfg is None or not bool(lebt_active):
        return False
    return bool(getattr(cfg, "use_unit_sphere_spectral_ac", False))

function unit_sphere_spectral_ac(features, gain=3.0, eps=1e-6):
    # features: [B, D] float tensor on training device
    if features.ndim != 2 or features.shape[1] < 1:
        raise ValueError("expected 2-D feature batch")
    x = features.float()
    if not all(finite(x)):
        raise FloatingPointError("non-finite features in USIA")
    rms = sqrt(mean(x.detach() ** 2)).clamp_min(1e-8)     # detached scalar scale
    z = x / rms                                            # gradient passes as 1/rms
    zc = z - mean(z, dim=0, keepdim=True)
    B, D = zc.shape
    S = (zc.T @ zc) / max(B - 1, 1)                        # [D, D] PSD
    tr = sum(diag(S))
    M = S * (D / (tr + eps))                               # trace ~ D, scale-free
    M = 0.5 * (M + M.T)
    I = eye(D, device=M.device, dtype=M.dtype)
    sign, logdet = linalg.slogdet(I + M)                   # I+M SPD, eigvals >= 1
    if sign <= 0 or not finite(logdet):
        raise FloatingPointError("USIA logdet invalid")
    return gain * (-logdet / float(D))

function unit_sphere_spectral_stats(features, eps=1e-6):   # detached telemetry only
    x = features.detach().float()
    rms = sqrt(mean(x ** 2)).clamp_min(1e-8)
    z = x / rms
    zc = z - mean(z, dim=0, keepdim=True)
    D = z.shape[1]
    S = (zc.T @ zc) / max(z.shape[0] - 1, 1)
    tr = sum(diag(S))
    M = 0.5 * (S * (D / (tr + eps)) + (S * (D / (tr + eps))).T)
    ev = linalg.eigvalsh(M)
    mean_ev = ev.mean().clamp_min(1e-12)
    return {
        "rms_scale": float(rms),
        "trace_s": float(tr),
        "trace_s_over_d": float(tr) / D,
        "eig_min": float(ev.min()),
        "eig_max": float(ev.max()),
        "eig_cv": float(ev.std() / mean_ev),
    }

function backbone_ac_term(features, beta, cfg, lebt_active):
    if usia_enabled(cfg, lebt_active):
        gain = float(getattr(cfg, "unit_sphere_ac_gain", 3.0))
        return unit_sphere_spectral_ac(features, gain=gain), True
    loss, _det = parent_loss_ac(features, beta)            # parent loss_ac(...) unchanged
    return loss, False

# ---------- src/approach/bicyc_apg.py :: train_backbone (LEBT-active branch) ----------

after optimizer/scheduler construction:
    _usia_on = usia_enabled(getattr(self, "_h6_cfg", None),
                            getattr(self, "lebt_active", False))
    if _usia_on:
        _usia = {"batches": 0, "loss_sum": 0.0, "rms_sum": 0.0,
                 "trace_s_sum": 0.0, "eig_cv_sum": 0.0,
                 "probes": 0, "grad_norm_sum": 0.0, "parent_grad_norm_sum": 0.0}

inside batch loop, replacing the parent two-line alpha * loss_ac block:
    if self.alpha > 0:
        ac_val, used_usia = backbone_ac_term(
            features_cls, self.beta,
            getattr(self, "_h6_cfg", None), getattr(self, "lebt_active", False))
        total_loss = total_loss + self.alpha * ac_val
        if used_usia and features_cls.requires_grad:
            _usia["batches"] += 1
            _usia["loss_sum"] += float(ac_val.detach())
            st = unit_sphere_spectral_stats(features_cls)
            _usia["rms_sum"] += st["rms_scale"]
            _usia["trace_s_sum"] += st["trace_s"]
            _usia["eig_cv_sum"] += st["eig_cv"]
            if batch_idx == 0:                            # once per epoch exact probe
                g_new = autograd.grad(self.alpha * ac_val, features_cls,
                                      retain_graph=True, allow_unused=True)[0]
                probe_det = features_cls.detach().clone().requires_grad_(True)
                lp, _ = parent_loss_ac(probe_det, self.beta)
                g_old = autograd.grad(lp, probe_det, allow_unused=True)[0]
                _usia["probes"] += 1
                _usia["grad_norm_sum"] += float(g_new.norm()) if g_new is not None else 0.0
                _usia["parent_grad_norm_sum"] += float(g_old.norm()) if g_old is not None else 0.0
        # NOTE: existing total_loss.backward() later consumes the same graph;
        # probe uses retain_graph=True and never mutates parameters or RNG.

after the epoch loop (before saving distiller/adapter modules):
    if _usia_on and _usia["batches"] > 0:
        self._apg_emit({
            "event": "c055_usia", "phase": "task_end", "task": int(t),
            "usia_enabled": 1, "gain": float(getattr(self._h6_cfg, "unit_sphere_ac_gain", 3.0)),
            "batches": int(_usia["batches"]),
            "loss_mean": _usia["loss_sum"] / max(_usia["batches"], 1),
            "rms_mean": _usia["rms_sum"] / max(_usia["batches"], 1),
            "trace_s_mean": _usia["trace_s_sum"] / max(_usia["batches"], 1),
            "eig_cv_mean": _usia["eig_cv_sum"] / max(_usia["batches"], 1),
            "probes": int(_usia["probes"]),
            "grad_norm_mean": _usia["grad_norm_sum"] / max(_usia["probes"], 1),
            "parent_grad_norm_mean": _usia["parent_grad_norm_sum"] / max(_usia["probes"], 1),
        })

# ---------- untouched paths ----------
# L_new2old, L_old2new, L_cycle_new, L_cycle_old, L_pair, D_g/A_g masks, QMC-GC transport,
# self.means/self.covs/self.covs_inverted, eval: no changes.
```
