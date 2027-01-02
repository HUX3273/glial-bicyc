# C143 CRB — statement-level pseudocode

Input: at class birth in `bicyc_lebt.Appr.create_distributions` after the official
`super().create_distributions(...)` has appended the newborn rows:
  means: (n_seen, S), covs: (n_seen, S, S), covs_raw: (n_seen, S, S), num_classes_in_t: int
  flag = H6InvariantConfig.use_c143_cohort_radial_parity and env GLIA_H6_C143_CRB != "0"

```
function flag_enabled(cfg):
    return env(GLIA_H6_C143_CRB) != "0" and bool(getattr(cfg, "use_c143_cohort_radial_parity", False))

function unit_direction(v):
    v <- detach(v).float()
    n <- ||v||_2
    if n <= 1e-12 or not finite(n): return None
    return v / n

function radial_stats(mean_vec, cov):
    m <- unit_direction(mean_vec)
    C <- 0.5 * (detach(cov).float() + detach(cov).float().T)   # symmetrise
    S <- C.shape[0]
    if m is None or S < 2: return (None, 0, 1e-12, 0)
    rad <- m^T C m
    tau <- (trace(C) - rad) / (S - 1)         # mean tangential variance; floor 1e-12
    if tau <= 1e-12: tau <- 1e-12
    return (m, rad, tau, rad / tau)

function readout_precision(cov):
    C <- sym(detach(cov).float())
    dmean <- mean(diag(C))
    scaled <- C + (3.0 * dmean + 1e-8) * I     # shrink_cov(C, 3)
    std <- sqrt(diag(scaled) + 1e-12)
    R <- scaled / (std[:,None] * std[None,:] + 1e-12)   # norm_cov
    return inv(R)

function class_constant(mean_vec, cov):
    m <- unit_direction(mean_vec); if None return 0
    P <- readout_precision(cov)
    return m^T P m

function apply_rank_one(C, m, delta):
    C <- sym(detach(C).float()); M <- outer(m, m)
    if delta >= 0: return (C + delta * M, delta)
    alpha <- 1.0
    repeat 12 times:
        cand <- sym(C + (delta * alpha) * M)
        if cholesky(cand) succeeds: return (cand, delta * alpha)
        alpha <- alpha / 2
    return (C, 0.0)

@no_grad
function apply_cohort_radial_parity(means, covs, covs_raw, num_classes_in_t):
    rec <- zeros for all telemetry keys; rec.crb_active <- 1
    n_seen <- means.shape[0]; n_new <- int(num_classes_in_t); n_old <- n_seen - n_new
    if n_new <= 0 or n_old < 2: return rec
    aged_rhos, aged_scs <- [], []
    for c in 0 .. n_old-1:
        (m, rad, tau, rho) <- radial_stats(means[c], covs[c])
        if m is not None and finite(rho):
            aged_rhos.append(rho); aged_scs.append(class_constant(means[c], covs[c]))
    if len(aged_rhos) < 1: return rec
    rho_ref <- median(aged_rhos); sc_old_median <- median(aged_scs)
    for c in n_old .. n_seen-1:
        (m, rad, tau, rho_before) <- radial_stats(means[c], covs[c])
        if m is None or not finite(rho_before): continue
        sc_b <- class_constant(means[c], covs[c])
        delta <- rho_ref * tau - rad
        (new_cov, used) <- apply_rank_one(covs[c], m, delta)
        if used == 0 and delta != 0: continue
        covs[c] <- new_cov                              # write newborn row only
        if covs_raw has row c:
            covs_raw[c] <- sym(covs_raw[c].float()) + used * outer(m, m)
        (_, _, _, rho_after) <- radial_stats(means[c], covs[c])
        sc_a <- class_constant(means[c], covs[c])
        append rho_before/rho_after/sc_b/sc_a; applied += 1; max_delta <- max(max_delta, |used|)
    rec.crb_applied <- applied; rec.crb_rho_ref <- rho_ref; rec.crb_sc_old_median <- sc_old_median
    if applied > 0:
        rec.crb_ratio_before_mean <- mean(rho_before list)
        rec.crb_ratio_after_mean  <- mean(rho_after list)
        rec.crb_sc_new_before_mean <- mean(sc_b list)
        rec.crb_sc_new_after_mean  <- mean(sc_a list)
        rec.crb_delta_rad_abs_max <- max_delta
    return rec

function telemetry_record(stats, task):
    return {"event": "h6_c143_crb", "phase": "birth", "task": float(task),
            each telemetry key: float(stats[key] or 0)}
```

Wiring in `bicyc_lebt.py::create_distributions` (exact order):

```
out <- super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)   # appends rows
cfg <- getattr(getattr(self, "_h6_hooks", None), "cfg", None)
if h6_c143_crb.flag_enabled(cfg):
    try:
        self._h6_c143_crb_stats <- h6_c143_crb.apply_cohort_radial_parity(
            self.means, self.covs, getattr(self, "covs_raw", None), int(num_classes_in_t))
        emit <- getattr(self, "_apg_emit", None)
        if emit is not None:
            emit(h6_c143_crb.telemetry_record(self._h6_c143_crb_stats, task=int(t)))
    except Exception as e:
        print("[c143-crb] skipped:", repr(e))
# then: R341 PGQ/QMC-GC block builds the cloud from self.means / self.covs (_pgq.on_birth ...)
```
