# C090 — SPTR pseudocode

```
# ---------------------------------------------------------------------------
# Module constants (h6_c090_snr_transport.py)
# ---------------------------------------------------------------------------
LAMBDA_SNR = 0.5
PROBE_PAIRS = 4
MAX_CLASSES_PER_BATCH = 8
PROBE_SEED = 1993
JITTER_REL = 1e-4

flag_enabled(cfg):
    if env GLIA_H6_C090_SNR_TRANSPORT == "0": return False
    return bool(getattr(cfg, "use_support_snr_transport_refit", False))

probe_eps_bank(n_classes, dim, device):
    gen = torch.Generator(); gen.manual_seed(PROBE_SEED)
    half = randn([n_classes, PROBE_PAIRS, dim], generator=gen, dtype=float32)
    bank = concat([half, -half], dim=1)       # [C, 2P, S], antithetic pairs
    return bank.to(device=device, dtype=float32)

select_classes(n_classes, step, device):
    k = max(1, min(MAX_CLASSES_PER_BATCH, n_classes))
    offset = (step * MAX_CLASSES_PER_BATCH) % n_classes
    return ((arange(k, device=device) + offset) % n_classes).long()

# ---------------------------------------------------------------------------
# Penalty (differentiable; fail-open to None on invalid input)
# ---------------------------------------------------------------------------
snr_penalty(map_fn, old_means, old_covs, feature_var, class_indices, eps_bank,
            lambda_snr=LAMBDA_SNR):
    stats = {valid: 0, ...}
    means = old_means.detach().float(); covs = old_covs.detach().float()
    if means.ndim != 2 or covs.shape != [C,S,S] or C < 2: return None, stats
    if nonfinite(means) or nonfinite(covs): return None, stats
    idx = class_indices.long(); validate range

    mapped_means = map_fn(means)                        # [C,S], graph kept
    Mc = means - mean(means, dim=0, keepdim=True)
    Yc = mapped_means - mean(mapped_means, dim=0, keepdim=True)
    s_b = ||Yc||_F^2 / max(||Mc||_F^2, 1e-12)
    if not finite(s_b): return None, stats

    mu = means[idx]; cov = sym(covs[idx])
    diag = diagonal(cov); jitter = 1e-4 * mean(diag) + 1e-8
    try: chol = cholesky(cov + jitter * I)
    except: return None, stats

    eps = eps_bank[idx]                                 # [k,2P,S]
    src = einsum("kps,kts->kpt", eps, chol)             # L eps per probe
    probes = (mu[:,None,:] + src).reshape(-1, S)
    mapped_probes = map_fn(probes).reshape(k, 2P, S)
    y0 = mapped_means[idx]
    delta = mapped_probes - y0[:,None,:]
    src_sq = max(||src||^2, 1e-8)                       # per probe
    delta_sq = ||delta||^2                              # per probe
    s_w = mean_k(delta_sq / src_sq)                     # per class, null-exact 1
    s_b_ref = max(s_b.detach(), 1e-12)                  # detached reference
    ratio = s_w / s_b_ref
    if not finite(ratio): return None, stats
    pen = mean_c( relu(log(clamp_min(ratio,1e-12)))^2 )
    if not finite(pen): return None, stats
    loss = lambda_snr * feature_var.detach().float() * pen
    stats = {valid:1, n_classes:k, s_b, s_w_mean, ratio_mean, ratio_max, pen}
    return loss, stats

# ---------------------------------------------------------------------------
# Boundary adapter refit wiring (both loops in bicyc_lebt.py)
# ---------------------------------------------------------------------------
# Before epochs loop:
_snr_on = flag_enabled(getattr(getattr(self, "_h6_hooks", None), "cfg", None))
_snr_bank = None
_snr_stats = {steps:0, events:0, skips:0, pen:0, ratio:0, ratio_max:0,
              sb:0, sw:0, classes:0}

for epoch in range(nepochs // 2):
    for batch_idx, (images, targets) in enumerate(trn_loader):
        z_new = model(images)                 # detached under no_grad
        z_old = old_model(images)
        z_old_to_new = A_map(z_old)           # adapter (unrouted) or A_g (routed)
        loss = MSE(z_old_to_new, z_new)
        [parent support anchor / alpha*loss_ac / margin terms as parent]

        if _snr_on:
            _snr_stats["steps"] += 1
            try:
                C = old_means.shape[0]
                if _snr_bank is None or _snr_bank.shape[0] != C:
                    _snr_bank = probe_eps_bank(C, S, old_means.device)
                idx = select_classes(C, _snr_stats["steps"], old_means.device)
                pen_loss, st = snr_penalty(A_map, old_means, old_covs,
                                           z_new.detach().pow(2).mean(),
                                           idx, _snr_bank)
                if pen_loss is not None and st["valid"] > 0:
                    loss = loss + pen_loss
                    _snr_stats.events += 1
                    accumulate pen, ratio_mean, ratio_max, s_b, s_w, classes
                else:
                    _snr_stats.skips += 1
            except Exception:
                _snr_stats.skips += 1

        loss.backward()
        clip_grad_norm_(adapter.parameters(), 1.0)
        optimizer.step()
    lr_scheduler.step()

# After epochs loop (if _snr_on and self has _apg_emit):
emit h6_c090_snr_transport(phase="adapter_refit_end", task=t,
    c090_snr_steps, c090_snr_events, c090_snr_skips,
    c090_snr_pen_mean = pen_sum / events,
    c090_snr_ratio_mean = ratio_sum / events,
    c090_snr_ratio_max,
    c090_snr_between_scale_mean = sb_sum / events,
    c090_snr_within_scale_mean = sw_sum / events,
    c090_snr_classes_sampled)
```
