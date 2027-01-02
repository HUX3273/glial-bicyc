# C142 TRI — statement-level pseudocode

```
# ---------------------------------------------------------------------------
# module: src/approach/h6_c142_tri.py
# ---------------------------------------------------------------------------
ENV_FLAG = "GLIA_H6_TRI"
EPS = 1e-8

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "") == "0": return False
    return bool(getattr(cfg, "use_tangent_radial_covariance_isotropy", False))

@no_grad
function tangent_radial_isotropy_one(mean, cov, eps=EPS):
    S = cov.shape[0]
    if cov not symmetric 2-D or S < 2: return cov, {changed: 0}
    c64 = sym(cov.double()); m64 = mean.double()
    if not finite(c64) or not finite(m64): return cov, {changed: 0}
    n = ||m64||_2
    if not finite(n) or n <= eps: return cov, {changed: 0}
    m  = m64 / n
    Sm = c64 @ m                       # Sigma m
    a  = m . Sm                        # m^T Sigma m   (radial variance)
    QS = c64 - outer(m, Sm)            # Q Sigma
    QSQ = QS - outer(Sm - a * m, m)    # Q Sigma Q
    QSQ = sym(QSQ)
    tau = tr(QSQ) / (S - 1)            # mean tangential variance
    if not finite(tau) or tau <= eps: return cov, {changed: 0}
    out = sym(QSQ + tau * outer(m, m)) # tangent block + radial variance = tau
    if not finite(out): return cov, {changed: 0}
    delta = ||out - c64||_F
    stats = {ratio: a / tau, cross: ||Sm - a m||, tau: tau, radial: a,
             delta_fro: delta, changed: (delta > 0), ratio_after: (m . out . m)/tau}
    return out.to(cov.dtype, cov.device), stats

@no_grad
function apply_rows(means, covs, covs_raw, lo, hi, eps=EPS):
    lo = max(0, lo); hi = min(len(covs), hi)
    acc = empty accumulator
    for c in range(lo, hi):
        covs[c], st = tangent_radial_isotropy_one(means[c], covs[c])
        if covs_raw is not None:
            covs_raw[c], _ = tangent_radial_isotropy_one(means[c], covs_raw[c])
        acc.add(st)
    return acc.summary()   # tri_active, tri_classes, tri_changed, tri_ratio_mean/min/max,
                           # tri_cross_mean, tri_delta_fro_mean, tri_ratio_after_max_dev, tri_applied

function telemetry_record(stats, task, phase="boundary"):
    return {"event": "h6_c142_tri", "phase": phase, "task": task, **stats}

# ---------------------------------------------------------------------------
# wiring 1: birth write  (src/approach/bicyc_lebt.py::Appr.create_distributions)
# ---------------------------------------------------------------------------
def create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
    out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
    # parent has appended this task's new means/covs/covs_raw rows
    cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
    if h6_c142_tri.flag_enabled(cfg):                     # False -> no-op
        n_seen = len(self.means); n_new = num_classes_in_t
        stats = h6_c142_tri.apply_rows(self.means, self.covs, self.covs_raw,
                                       max(0, n_seen - n_new), n_seen)
        self._apg_emit(h6_c142_tri.telemetry_record(stats, t, "birth"))
    # ... then the parent's PGQ birth block generates the cloud from self.covs

# ---------------------------------------------------------------------------
# wiring 2: routed transport write (src/approach/bicyc_lebt.py::Appr._adapt_routed)
# ---------------------------------------------------------------------------
def _adapt_routed(self, t, trn_loader, val_loader):
    ...
    tri_on = h6_c142_tri.flag_enabled(cfg)
    tri_acc = StatsAccumulator() if tri_on else None
    with no_grad:
        for c in range(self.means.size(0)):
            samples_new, _ = _pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
            mu_new = samples_new.mean(0)
            cov_raw_new = torch.cov(samples_new.t())
            cov_new = self.shrink_cov(cov_raw_new, self.shrink)
            ... (diag / C004 shrink_covs block, unchanged) ...
            if tri_acc is not None:
                cov_new, st = h6_c142_tri.tangent_radial_isotropy_one(mu_new, cov_new)
                cov_raw_new, _ = h6_c142_tri.tangent_radial_isotropy_one(mu_new, cov_raw_new)
                tri_acc.add(st)
            self.means[c] = mu_new
            self.covs[c] = cov_new
            self.covs_raw[c] = cov_raw_new
            ...
        if tri_acc is not None:
            self._apg_emit(h6_c142_tri.telemetry_record(tri_acc.summary(), t, "boundary_routed"))

# ---------------------------------------------------------------------------
# wiring 3: unrouted transport write (Appr._adapt_unrouted_quadrature)
#   same per-class call on cov_new (covs_raw is not refreshed on this path)
#   telemetry phase "boundary_unrouted"
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# readout (unchanged): P_c = inv(norm_cov(sym(shrink_cov(covs[c], 3))))
# d_c(u) = (u - m_c)^T P_c (u - m_c); stored covs now carry the tangent block
# of the parent covariance and radial variance == mean tangential variance.
# ---------------------------------------------------------------------------
```
