# C132 VSP — research pseudocode

Notation: `self` is the `bicyc_lebt.Appr` instance running the H6-AR variant;
`t` is the current task index; `n_new = num_classes_in_t`; `task_offset[t]`
is the global label offset of the current task (labels in the train/val/test
datasets are global after `data_loader.get_datasets`).

## 1. Feature extraction (deterministic, no grad, no RNG)

```
function class_two_view_features(appr, dataset, idx):
    if idx is empty or len(idx) < 2: return None
    was_training = appr.model.training
    appr.model.eval()
    try:
        f_pos, f_neg = [], []
        for start in range(0, len(idx), 64):
            chunk = idx[start : start+64]
            batch = stack([ dataset.transform(Image.fromarray(dataset.images[i]))
                            for i in chunk ])                 # (b, 3, 32, 32)
            batch  = batch.to(appr.device)
            f_pos.append(appr.model(batch).detach().float())
            f_neg.append(appr.model(flip(batch, dims=(3,))).detach().float())
        return cat(f_pos + f_neg, dim=0)                      # (2m, S) float32
    finally:
        appr.model.train(was_training)
```

No DataLoader is constructed, the val transform is deterministic, so neither
worker seeding nor augmentation consumes RNG.

## 2. One-class statistics

```
function estimate_class_stats(appr, dataset, idx):
    feats = class_two_view_features(appr, dataset, idx)
    if feats is None or not all finite(feats): return None
    m = len(idx)
    mu = feats.mean(dim=0)
    cov_raw = torch.cov(feats.t())
    cov = appr.shrink_cov(cov_raw, appr.shrink)
    if appr.adaptation_strategy == "diag":
        cov = diag(diag(cov))
    # noise floor: paired split-half val means (even vs odd val image index)
    even = cat([feats[:m][0::2], feats[m:][0::2]]).mean(dim=0)
    odd  = cat([feats[:m][1::2], feats[m:][1::2]]).mean(dim=0)
    noise_cos = cosine(even, odd)
    return mu, cov, cov_raw, noise_cos
```

## 3. Replacement of the newborn rows

Called from `bicyc_lebt.Appr.create_distributions` immediately after
`super().create_distributions(...)` (which appended the `n_new` training-split
rows) and before the PGQ `on_birth` loop:

```
function replace_newborn_prototypes(appr, t, val_loader, n_new):
    rec = {event: "h6_c132_vsp", phase: "task_end", task: t, vsp_active: 1,
           vsp_classes: 0, vsp_fallback: 0, vsp_samples: 0,
           vsp_gap_cos_mean: 0, vsp_gap_cos_min: 1, vsp_gap_rel_mean: 0,
           vsp_noise_cos_mean: 1}
    if n_new <= 0: return rec
    ds = val_loader.dataset
    if ds is None or missing images/labels/transform: 
        rec.vsp_fallback = n_new; return rec
    n_seen = appr.means.shape[0]
    labels = asarray(ds.labels)
    offset = appr.task_offset[t]
    for c in range(n_new):
        g   = c + offset
        idx = where(labels == g)[0]
        stats = estimate_class_stats(appr, ds, idx)
        if stats is None:
            fallback += 1; continue                     # keep parent train row
        mu_val, cov_val, cov_raw_val, noise_cos = stats
        row   = n_seen - n_new + c
        mu_tr = appr.means[row].detach().float()
        gap_cos.append(cosine(mu_tr, mu_val))
        gap_rel.append(||mu_val - mu_tr|| / ||mu_tr||)
        noise.append(noise_cos)
        appr.means[row]    = mu_val.to(appr.means.dtype)
        appr.covs[row]     = cov_val.to(appr.covs.dtype)
        appr.covs_raw[row] = cov_raw_val.to(appr.covs_raw.dtype)
        replaced += 1; samples += len(idx)
    rec.vsp_classes   = replaced
    rec.vsp_fallback  = fallback
    rec.vsp_samples   = samples
    rec.vsp_gap_cos_mean  = mean(gap_cos)   if gap_cos else 0
    rec.vsp_gap_cos_min   = min(gap_cos)    if gap_cos else 1
    rec.vsp_gap_rel_mean  = mean(gap_rel)   if gap_rel else 0
    rec.vsp_noise_cos_mean = mean(noise)    if noise else 1
    return rec
```

## 4. Wiring in `bicyc_lebt.Appr.create_distributions`

```
... (existing code) ...
out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
cfg = hooks.cfg if hooks is not None else None
if flag_enabled(cfg):
    try:
        rec = replace_newborn_prototypes(self, int(t), val_loader, int(num_classes_in_t))
        emit = getattr(self, "_apg_emit", None)
        if emit is not None and rec:
            emit(rec)
    except Exception: print("[c132-vsp] replacement skipped: ...")
# ---- R341 PGQ/QMC-GC birth block runs here on the (possibly replaced) state
_pgq = getattr(self, "_pgq", None)
if _pgq is not None:
    for c in range(n_seen - n_new, n_seen):
        _pgq.on_birth(c, self.means[c], self.covs[c], int(t))
...
```

## 5. Expected telemetry

* 10ep: ~50 val images/class x 2 views = 100 samples/class;
  `vsp_classes == n_new`, `vsp_fallback == 0`, `vsp_gap_cos_mean ~ 0.99+`,
  `vsp_noise_cos_mean ~ 0.99+`; `1 - gap_cos` comparable to `1 - noise_cos`.
* 200ep: `1 - vsp_gap_cos_mean` expected larger than `1 - vsp_noise_cos_mean`
  (memorisation displacement above the estimator's noise floor);
  `vsp_gap_rel_mean > 0` grows with the task index.
