# C060 VMWB — Statement-Level Pseudocode

Maps directly to `src/approach/h6_c060_vmwb.py` and `bicyc_lebt.Appr` birth hooks. No state update is omitted.

## 1. Pure module `src/approach/h6_c060_vmwb.py`

`vmwb_enabled(cfg, variant=None)`:
```
v = strip(str(variant if variant is not None else os.environ.get("GLIA_H6_VARIANT", "legacy")))
if v != "H6-AR" or cfg is None: return False
return bool(getattr(cfg, "use_view_matched_birth_moments", False))
```

`compute_view_matched_moments(f0, f1)`:
```
if f0 or f1 not torch.Tensor: raise ValueError
if f0.ndim != 2 or f1.shape != f0.shape: raise ValueError
n = int(f0.shape[0])
if n < 2: raise ValueError
a = f0.detach().float(); b = f1.detach().float()
if not all finite(a) or not all finite(b): raise ValueError

mu0 = mean(a, dim=0); mu1 = mean(b, dim=0)
c0 = torch.cov(a.T)                # Bessel denominator n - 1 (torch default)
c1 = torch.cov(b.T)
cov_within = 0.5 * (c0 + c1)

both = cat([a, b], dim=0)          # [2n, S] — exact parent stacking order
mu_pool = mean(both, dim=0)
cov_pool = torch.cov(both.T)

d = mu0 - mu1
rank1_trace = (n / (2.0 * (2*n - 1))) * sum(d * d)      # exact trace of rank-1 term in cov_pool
tr_pool = sum(diag(cov_pool)); tr_within = sum(diag(cov_within))
between_frac = max(0.0, rank1_trace) / max(tr_pool, 1e-12)
mu_shift_norm = norm(mu0 - mu_pool)
ang_shift_deg = degrees(acos(clamp(dot(mu0, mu_pool) / (max(norm(mu0),1e-12)*max(norm(mu_pool),1e-12)), -1, 1)))
cov_rel_change = norm(cov_within - cov_pool) / max(norm(cov_pool), 1e-12)

# exact finite-sample identity check (computed detached for telemetry audit)
recon = ((2.0*(n - 1) / (2*n - 1)) * cov_within
         + (n / (2.0 * (2*n - 1))) * outer(d, d))
recon_rel_err = norm(cov_pool - recon) / max(norm(cov_pool), 1e-12)

return (clone(mu0), clone(cov_within), stats dict with above floats + n_samples_view=n)
```

`summarize_birth_records(rows)`:
```
if not rows: return None
for k in ("view_diff_norm", "mu_shift_norm", "mu_ang_shift_deg", "between_var_frac", "cov_rel_change"):
    out[k + "_mean"] = mean of r[k] over rows
out["between_var_frac_min"] = min between_var_frac
out["between_var_frac_max"] = max between_var_frac
out["n_classes"] = len(rows)
out["anova_recon_rel_err_max"] = max anova_recon_rel_err over rows
return out
```

## 2. Hooks in `bicyc_lebt.Appr`

`_c060_birth_override_active(self, trn_loader, num_classes_in_t)`:
```
if not vmwb_enabled(getattr(self, "_h6_cfg", None)): return False
if int(num_classes_in_t or 0) <= 0 or trn_loader is None: return False
ds = trn_loader.dataset
if ds is None or not hasattr(ds, "labels") or not hasattr(ds, "images"): return False
if len(ds) <= 0: return False
return True
```

`_c060_create_birth_moments(self, t, trn_loader, val_loader, num_classes_in_t)` (`@torch.no_grad()`):
```
self.model.eval()
transforms = val_loader.dataset.transform          # exact parent line 551
n_new = int(num_classes_in_t)
new_means = zeros((n_new, self.S), device=self.device)
new_covs = zeros((n_new, self.S, self.S), device=self.device)
new_covs_raw = zeros((n_new, self.S, self.S), device=self.device)
rows = []
for c in range(n_new):
    train_indices = torch.tensor(trn_loader.dataset.labels) == c + self.task_offset[t]
    if isinstance(trn_loader.dataset.images, list):
        train_images = list(compress(trn_loader.dataset.images, train_indices))
        ds = ClassDirectoryDataset(train_images, transforms)
    else:
        ds = ClassMemoryDataset(trn_loader.dataset.images[train_indices], transforms)
    loader = DataLoader(ds, batch_size=128, num_workers=trn_loader.num_workers, shuffle=False)
    f0_chunks, f1_chunks = [], []
    for images in loader:
        images = images.to(self.device, non_blocking=True)
        f0_chunks.append(self.model(images))
        f1_chunks.append(self.model(torch.flip(images, dims=(3,))))
    f0 = torch.cat(f0_chunks, dim=0)
    f1 = torch.cat(f1_chunks, dim=0)
    if f0.shape[0] < 2:
        # nothing appended to self.* yet -> clean atomic fallback
        return super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
    mu, cov_raw, st = compute_view_matched_moments(f0, f1)
    cov = self.shrink_cov(cov_raw, self.shrink)
    if self.adaptation_strategy == "diag":
        cov = torch.diag(torch.diag(cov))
    new_means[c] = mu.to(new_means.dtype)
    new_covs[c] = cov.to(new_covs.dtype)
    new_covs_raw[c] = cov_raw.to(new_covs_raw.dtype)
    rows.append(st)

# atomic append — exact same tensors and order as parent lines 591-593
self.means = torch.cat([self.means, new_means], dim=0)
self.covs = torch.cat([self.covs, new_covs], dim=0)
self.covs_raw = torch.cat([self.covs_raw, new_covs_raw], dim=0)

self._c060_last_birth_stats = rows
try:
    rec = summarize_birth_records(rows)
    rec.update(event="c060_view_matched_birth", task=int(t), enabled=1,
               calls=n_new, vmwb_applied=int(n_new > 0), covs_raw_appended=1)
    self._c060_last_birth_record = rec
    if callable(getattr(self, "_apg_emit", None)): self._apg_emit(rec)
    elif GLIA_DIAG_PATH non-empty: append rec as JSON line to GLIA_DIAG_PATH
except Exception as exc:
    print("[c060] birth telemetry skipped:", repr(exc))
return None
```

In `bicyc_lebt.Appr.create_distributions` (decorated `@torch.no_grad()` in parent, decorator unchanged):
```
# lines before `out = ...` unchanged (r1_settle block):
if self._c060_birth_override_active(trn_loader, num_classes_in_t):
    out = self._c060_create_birth_moments(t, trn_loader, val_loader, num_classes_in_t)
else:
    out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)

# ALL following lines 897-1019 execute verbatim without modification:
# _pgq.on_birth(c, self.means[c], self.covs[c], int(t)) for c in [n_seen-n_new, n_seen)
# _pgq.record_task(t, "birth", ...), _ln_acc reset, ecafr3 if enabled, glial_diag dump, state dump env
return out    # None in both branches
```

Downstream in `bicyc.Appr.train_loop` (untouched): after `create_distributions` returns,
`train_loop` computes `covs[i] = symmetrize(shrink_cov(self.covs[i], 3))`, `norm_cov` if `is_normalization`,
`self.covs_inverted = torch.linalg.inv(covs)` on the updated `self.covs` exactly as for any candidate.

## 3. Configuration

- `H6InvariantConfig`: append `use_view_matched_birth_moments: bool = False`.
- `candidate_h6_config("H6-AR")`: add `use_view_matched_birth_moments=True`. All other variant dicts unchanged.
