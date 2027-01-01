# C139 EBPC — statement-level pseudocode

All arithmetic in float32/float64 as noted; inside `torch.no_grad()`.
Flag: `H6InvariantConfig.use_ebpc_newborn_prototype_correction` on `H6-AR`
only; `GLIA_H6_EBPC=0` disables at runtime. Flag off -> the parent returns
before any of the steps below runs (bit-identical state).

## 0. Wiring point (`bicyc_lebt.Appr.create_distributions`, task t)

```
out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
# rows 0 .. n_seen-1 now exist in self.means / self.covs / self.covs_raw
n_seen  = self.means.shape[0]
n_new   = int(num_classes_in_t)
n_old   = max(0, n_seen - n_new)
offset  = int(self.task_offset[t])

if EBPC_ENABLED(self._h6_hooks.cfg):
    sums, counts = collect_val_two_view_means(self.model, val_loader, self.device,
                                               n_new, offset, self.S)
    # n_tr: two-view training samples per new class (2 * #train images of the class)
    labels = trn_loader.dataset.labels            # global labels
    n_tr   = 2 * min_k  #{y in labels : y == offset + k}      (default 1000 if unavailable)
    stats  = apply_ebpc(self.means, self.covs, n_old, n_new, sums, counts, n_tr, task=t)
    self._h6_c139_ebpc_stats = stats
    emit(h6_c139_ebpc record from stats, task=t)   # via _apg_emit, guarded
# then: PGQ/QMC-GC on_birth uses the corrected newborn rows (self.means[c], self.covs[c])
```

Any exception inside the EBPC block is caught, printed and skipped; the
parent state is kept.

## 1. Collect held-out two-view sums

```
function collect_val_two_view_means(model, val_loader, device, n_new, offset, S):
    sums   = zeros(n_new, S, float64)
    counts = zeros(n_new, float64)
    was_training = model.training
    model.eval()
    for (images, targets) in val_loader:
        images = images.to(device)
        local  = targets.long().cpu() - offset          # (B,)
        z_pos  = model(images).detach().float().cpu()   # (B, S)
        z_neg  = model(flip(images, dims=(3,))).detach().float().cpu()
        for z in (z_pos, z_neg):
            for k in 0 .. n_new-1:
                sel = (local == k)
                if sel.any():
                    sums[k]   += z[sel].double().sum(dim=0)
                    counts[k] += float(sel.sum())
    model.train(was_training)                           # restore eval mode
    return sums, counts
```

`val_loader` is the task's own held-out validation split (10% of the training
images per class, deterministic evaluation transform, unseen by the CE). The
two-view convention (x and horizontal flip) matches `create_distributions`.

## 2. Empirical-Bayes correction

```
function apply_ebpc(means, covs, n_old, n_new, sums, counts, n_tr, task):
    stats = {all counters zero; ebpc_active = 1; ebpc_classes = n_new; ...}
    if n_new <= 0 or means.shape[0] < n_old + n_new:
        stats.ebpc_active = 0; return stats

    rows = [None]*n_new ; gaps = [0]*n_new ; noises = [+inf]*n_new
    for k in 0 .. n_new-1:
        j      = n_old + k
        mu_tr  = means[j].detach().float()
        n2     = ||mu_tr||^2
        cnt    = counts[k]
        if not (isfinite(n2) and n2 > eps and cnt > 0 and isfinite(mu_tr).all()):
            stats.ebpc_fallback_classes += 1 ; continue
        m_tr   = mu_tr / ||mu_tr||
        mu_val = sums[k].float() / cnt
        if not isfinite(mu_val).all() or ||mu_val|| <= eps:
            stats.ebpc_fallback_classes += 1 ; continue
        m_val  = mu_val / ||mu_val||
        Delta  = m_val - m_tr
        gap    = ||Delta||^2
        Sigma  = 0.5 * (covs[j] + covs[j]^T)
        perp   = max(trace(Sigma) - m_tr^T Sigma m_tr, 0)
        noise  = perp / (cnt  * n2) + perp / (max(n_tr,1) * n2)
        if not (isfinite(noise) and noise >= 0):
            stats.ebpc_fallback_classes += 1 ; continue
        rows[k] = {j, m_tr, m_val, mu_tr, n2, gap, noise}
        gaps[k] = gap ; noises[k] = noise
        stats.ebpc_val_classes += 1
        stats.ebpc_gap_sq_sum  += gap
        stats.ebpc_gap_sq_max   = max(ebpc_gap_sq_max, gap)
        stats.ebpc_noise_sum   += noise
        stats.ebpc_noise_max    = max(ebpc_noise_max, noise)

    if stats.ebpc_val_classes == 0: return stats

    # positive-part method-of-moments prior variance, pooled over the task's new classes
    tau_sq = (1 / max(n_new, 1)) * sum_k max(0, gaps[k] - noises[k])
    stats.ebpc_tau_sq = tau_sq

    for k in 0 .. n_new-1:
        if rows[k] is None: continue
        w = (tau_sq / (tau_sq + rows[k].noise)) if tau_sq > 0 else 0
        w = clamp(w, 0, 1)
        stats.ebpc_w_sum += w
        stats.ebpc_w_max  = max(ebpc_w_max, w)
        if w <= 0: continue
        mixed = (1 - w) * rows[k].m_tr + w * rows[k].m_val
        if ||mixed|| <= eps: continue
        m_star = mixed / ||mixed||
        ang    = acos(clamp(m_star . m_tr, -1, 1))
        gain   = clamp(m_star . m_val,-1,1) - clamp(m_tr . m_val,-1,1)
        means[rows[k].j] = m_star * sqrt(rows[k].n2)      # norm preserved
        stats.ebpc_angle_move_sum += ang
        stats.ebpc_cos_gain_sum   += gain
        stats.ebpc_updated_classes += 1

    stats.ebpc_applied       = 1 if updated_classes > 0 else 0
    stats.ebpc_w_mean        = ebpc_w_sum / ebpc_val_classes
    stats.ebpc_angle_move_max  = max over updated classes
    stats.ebpc_angle_move_mean = mean over updated classes
    return stats
```

## 3. Telemetry record

```
record = {"event": "h6_c139_ebpc", "phase": "birth", "task": int(t),
          "ebpc_active", "ebpc_classes", "ebpc_old_classes", "ebpc_val_samples",
          "ebpc_val_classes", "ebpc_gap_sq_sum", "ebpc_gap_sq_max",
          "ebpc_noise_sum", "ebpc_noise_max", "ebpc_tau_sq", "ebpc_w_sum",
          "ebpc_w_mean", "ebpc_w_max", "ebpc_angle_move_max",
          "ebpc_angle_move_mean", "ebpc_cos_gain_sum", "ebpc_applied",
          "ebpc_updated_classes", "ebpc_fallback_classes"}
```

`diag_counts` (remote_runner) keeps the maximum of every numeric field of
`h6_*` records per cell, so the declared counters are directly readable on
the P0/P3 seed cells.
