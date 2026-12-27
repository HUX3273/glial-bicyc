# C074 — TTFC: statement-level pseudocode

Pure eval-side readout helpers; no training path, prototype, transport,
covariance or metric matrix is touched.

## 0. Parent context (unchanged, for reference)

```
# bicyc.Appr.create_distributions(t, trn_loader, val_loader), parent:
transforms = val_loader.dataset.transform                       # CLEAN view
for class c:
    class_features = zeros(2*n_c, S)
    for (images) in loader:
        feats      = model(images)
        feats_flip = model(torch.flip(images, dims=(3,)))       # second view POOLED in
        class_features[...] = [feats; feats_flip]
    mu_c  = mean(class_features, 0)                              # = (mu0_c + mu1_c)/2 = mu0_c - d_c/2
    cov_c = cov(class_features)                                  # pooled covariance

# bicyc.Appr.eval(t, val_loader), parent (canonical via patch_eval_official):
for (images, target) in val_loader:
    features = model(images)                                     # SINGLE unflipped view
    diff = normalize(features)[:, None, :] - normalize(self.means)[None, :, :]
    dist = diff^T @ covs_inverted @ diff                         # (B, C)
    tag_preds = argmin(dist, 1); taw_preds = argmin(dist[:, offset:offset+C_t], 1)+offset
```

## 1. Flag gate (h6_c074_ttfc.flag_enabled)

```
function flag_enabled(cfg):
    if env("GLIA_H6_TTFC") == "0": return False
    return bool(getattr(cfg, "use_two_view_flip_consistent_readout", False))
```

`cfg` is `self._h6_hooks.cfg`; True only on `candidate_h6_config("H6-AR")`.

## 2. Two-view quadratic form (two_view_dist)

```
function two_view_dist(z_pos, z_neg, means, covs_inverted, normalize):
    if normalize:
        diff_pos = normalize(z_pos)[:,None,:] - normalize(means)[None,:,:]
        diff_neg = normalize(z_neg)[:,None,:] - normalize(means)[None,:,:]
    else:
        diff_pos = z_pos[:,None,:] - means[None,:,:]
        diff_neg = z_neg[:,None,:] - means[None,:,:]
    d_pos = quad(diff_pos, covs_inverted)     # exact parent arithmetic per view
    d_neg = quad(diff_neg, covs_inverted)
    return 0.5 * (d_pos + d_neg), (d_pos, d_neg)
```

## 3. Eval wiring (bicyc.Appr.eval, bayes branch)

```
function eval(t, val_loader):
    for (images, target) in val_loader:
        images.to(device)
        features = self.model(images)                       # parent z_+ (shared)
        if classifier == "linear": ... parent branch unchanged ...
        else:
            cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
            if h6_c074_ttfc.flag_enabled(cfg):
                z_pos = features
                z_neg = self.model(torch.flip(images, dims=(3,)))   # same flip as create_distributions
                dist, (d_pos, _) = h6_c074_ttfc.two_view_dist(
                    z_pos, z_neg, self.means, self.covs_inverted, self.is_normalization)
                # telemetry: accumulate per-batch query count, changed-argmin count,
                # mean ||normalize(z_-) - normalize(z_+)|| (all cheap, no extra pass)
                st = flip_displacement_stats(z_pos, z_neg)
                _ttfc_eval_queries += B; _ttfc_eval_pair_sum += st.ttfc_flip_dist_mean * B
                _ttfc_eval_changed += sum(argmin(d_pos,1) != argmin(dist,1))
            else:
                ... parent diff / dist arithmetic bit-for-bit ...
            tag_preds = argmin(dist, 1)
            taw_preds = argmin(dist[:, offset:offset+C_t], 1) + offset
        update(tag_acc, taw_acc)
```

## 4. Stage-end telemetry (bicyc_lebt_apg.post_train_process)

```
function post_train_process(t, trn_loader):
    super().post_train_process(...)
    if h6_c074_ttfc.flag_enabled(cfg):
        dq = queries_total - queries_reported;  dch = changed_total - changed_reported
        emit via _apg_emit:
            {event: "h6_c074_ttfc", phase: "task_end", task: t, ttfc_active: 1,
             ttfc_queries_delta: dq, ttfc_changed_delta: dch,
             ttfc_changed_frac_delta: dch / dq, ttfc_flip_dist_mean_delta: dpair / dq}
        update reported counters
```

## 5. Invariants (checked by tests)

```
flag off            -> no flip forward, parent arithmetic bit-for-bit, counters untouched
z_- == z_+          -> two_view_dist == parent dist (same argmin, values to fp tol)
flag on             -> only query scoring changes; means/covs_inverted/classes/task_offset unchanged
no RNG draws        -> torch.flip is deterministic
no new parameter    -> nothing estimated or stored
env GLIA_H6_TTFC=0  -> parent path even with the H6-AR config
```
