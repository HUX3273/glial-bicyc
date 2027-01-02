# C141 PRN — statement-level pseudocode

```
# ---------------------------------------------------------------------------
# module: src/approach/h6_c141_prn.py
# ---------------------------------------------------------------------------
ENV_FLAG = "GLIA_H6_PRN"
EPS = 1e-8

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "") == "0": return False
    return bool(getattr(cfg, "use_prototype_referenced_precision", False))

@no_grad
function prototype_referenced_precision(means, covs_inverted, normalize=True, n_old=0, eps=EPS):
    P = covs_inverted.detach().float()            # (C, S, S)
    m = means.detach().float()                    # (C, S)
    require m.shape[0] == P.shape[0]
    if normalize:
        m = m / max(||m||_2 per row, eps)         # F.normalize
    m64 = m.double(); P64 = P.double()
    s_c = einsum("ci,cij,cj->c", m64, P64, m64)   # (C,)  prototype Mahalanobis norm^2
    valid = isfinite(s_c) and s_c > eps
    scale = where(valid, s_c, 1.0)
    P_new = where(valid[:,None,None], P64 / scale[:,None,None], P64)
    P_new = P_new.to(device=covs_inverted.device, dtype=covs_inverted.dtype)

    # telemetry (all numeric)
    stats = {
      "prn_active": 1,
      "prn_classes": C,
      "prn_valid": count(valid),
      "prn_old_classes": n_old,
      "prn_new_classes": C - n_old,
      "prn_scale_min": min(s_c[valid]),
      "prn_scale_max": max(s_c[valid]),
      "prn_scale_mean": mean(s_c[valid]),
      "prn_scale_dev_max": max(|s_c[valid] - 1|),
      "prn_old_scale_mean": mean(s_c[:n_old][valid[:n_old]]),
      "prn_new_scale_mean": mean(s_c[n_old:][valid[n_old:]]),
      "prn_scale_gap": prn_new_scale_mean - prn_old_scale_mean,
      "prn_applied": 1 if any(valid) else 0,
    }
    return P_new, stats

function telemetry_record(stats, task, phase="task_end"):
    return {"event": "h6_c141_prn", "phase": phase, "task": task, **stats}

# ---------------------------------------------------------------------------
# wiring: src/approach/bicyc_lebt_apg.py::Appr.post_train_process
# (called once per task after train_loop wrote the state and covs_inverted,
#  and before the stage test loop calls Appr.eval for every seen task)
# ---------------------------------------------------------------------------
def post_train_process(self, t, trn_loader):
    ... parent body (TTFC telemetry, APG support telemetry, capsule, PGQ flag) ...
    cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
    if h6_c141_prn.flag_enabled(cfg):                     # False -> no-op
        try:
            P = self.covs_inverted; means = self.means
            if P is not None and means is not None and P.shape[0] > 0:
                n_old = int(self.task_offset[t]) if t < len(self.task_offset) else 0
                P_new, stats = h6_c141_prn.prototype_referenced_precision(
                    means, P, normalize=bool(self.is_normalization), n_old=n_old)
                self.covs_inverted = P_new                # readout metric only
                self._h6_c141_prn_stats = stats
                self._apg_emit(h6_c141_prn.telemetry_record(stats, task=int(t)))
        except Exception:
            print("[c141-prn] skipped")                   # fail-closed

# ---------------------------------------------------------------------------
# readout (unchanged parent arithmetic; bicyc.Appr.eval with --normalize)
# ---------------------------------------------------------------------------
u    = normalize(f(x))                    # or two-view mean of d_c over u_+, u_-
m_c  = normalize(means[c])
d_c  = (u - m_c)^T @ covs_inverted[c] @ (u - m_c)     # covs_inverted now = P_c / s_c
pred = argmin_c d_c
```
