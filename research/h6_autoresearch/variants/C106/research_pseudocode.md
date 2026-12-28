# C106 — 2VBR pseudocode (statement level)

Functions named `h6_c106_2vbr.X` live in `src/approach/h6_c106_2vbr.py`.
All forwards run under `torch.no_grad()` on the models' current mode
(`self.model` is in `eval()` inside the boundary refit; `old_model` is frozen
eval).  `images` is already on `self.device`.

```
function two_view_pooled(model, images):          # @torch.no_grad()
    z_pos = model(images)                         # f(x)
    z_neg = model(torch.flip(images, dims=(3,)))  # f(flip x)
    z     = 0.5 * (z_pos + z_neg)                 # pooled two-view feature
    gap   = mean_b ||z_pos_b - z_neg_b|| / (mean_b ||z_pos_b|| + 1e-8)
    return z, gap

function refit_pair_features(model, old_model, images, enabled, stats=None):
    if not enabled:
        # parent single-view pair; no flip forward, no RNG
        return model(images), old_model(images), None
    z_new, gap_new = two_view_pooled(model, images)
    z_old, gap_old = two_view_pooled(old_model, images)
    if stats is not None:
        stats.update(int(images.shape[0]), gap_old, gap_new)
    return z_new, z_old, (gap_new, gap_old)

class RefitPairStats:
    batches = 0; samples = 0; gap_old_sum = 0.0; gap_new_sum = 0.0
    function update(n, gap_old, gap_new):
        batches += 1; samples += int(n)
        gap_old_sum += float(gap_old); gap_new_sum += float(gap_new)
    function record(task, epochs):
        b = max(1, batches)
        return {"event": "h6_c106_2vbr", "phase": "boundary_refit", "task": task,
                "c106_refit_epochs": epochs,
                "c106_pooled_batches": batches, "c106_pooled_samples": samples,
                "c106_view_gap_old": gap_old_sum / b, "c106_view_gap_new": gap_new_sum / b}

# ---------------------------------------------------------------------------
# Hook A: bicyc_lebt.Appr._adapt_routed (routed boundary refit, t >= 1)
# ---------------------------------------------------------------------------
_c106_on = flag_enabled(self._h6_hooks.cfg)       # H6-AR flag + GLIA_H6_C106!=0
_c106_stats = RefitPairStats() if _c106_on else None
for epoch in range(nepochs // 2):
    adapter.train()
    for images, targets in trn_loader:
        images = images.to(self.device, non_blocking=True)
        optimizer.zero_grad()
        with torch.no_grad():
            z_new, z_old, _ = refit_pair_features(
                self.model, self.old_model, images, _c106_on, _c106_stats)
        # ---- unchanged parent refit objective ----
        z_old_to_new = A_g(z_old)
        loss = mse(z_old_to_new, z_new)
        if affine_support: loss += support_weight * support_anchor_loss(A_g, old_means, W, b)
        if alpha > 0:      loss += alpha * loss_ac(z_old_to_new, beta)
        loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    lr_scheduler.step()
if _c106_on:
    self._apg_emit(_c106_stats.record(t, nepochs // 2))    # event h6_c106_2vbr

# ---------------------------------------------------------------------------
# Hook B: bicyc_lebt.Appr._adapt_unrouted_quadrature (pre-onset boundary, t = 1..4)
#   identical pair construction inside its epoch loop; same record emission.
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Hook C: bicyc_lebt.Appr._h6_affine_support_teacher
#   paired rows of the ridge-affine teacher use the same pooled functional.
# ---------------------------------------------------------------------------
source, target = [], []
for images, _ in pair_loader:
    images = images.to(self.device, non_blocking=True)
    if _c106_teacher:
        src, _ = two_view_pooled(self.old_model, images)
        tgt, _ = two_view_pooled(self.model, images)
        source.append(src.detach().float().cpu()); target.append(tgt.detach().float().cpu())
    else:
        source.append(self.old_model(images).detach().float().cpu())
        target.append(self.model(images).detach().float().cpu())
W, b = fit_ridge_affine(cat(source), cat(target))      # unchanged
support_weight = support_observation_weight(n_old, n_pairs)  # unchanged
```

Flag off: `enabled=False` returns the parent single-view pair (one forward per
model, no flip, no extra RNG, no record) — bit-for-bit parent.
Flag on: the pair is `(Φ_new(x), Φ_old(x))` with `Φ = 0.5(f(x)+f(flip x))`,
the same linear pooling operator that built every stored prototype.
