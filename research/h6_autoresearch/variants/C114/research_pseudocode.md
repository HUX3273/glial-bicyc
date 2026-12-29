# C114 PVT — statement-level pseudocode

Task `evolve_C113_01_0077f7ca` (variant B), base `bcf04104` (= C074 `3e2b5361` +
harness `320acf09`). `cfg` is the active `H6InvariantConfig` (`self._h6_cfg`);
`flag = use_pooled_view_consistent_training`; all tensors float32 on the training
device.

## 1. Module `src/approach/h6_c114_pvt.py`

```
ENV_FLAG = "GLIA_H6_PVT"

function flag_enabled(cfg):
    if env[ENV_FLAG].strip() == "0": return False
    return bool(getattr(cfg, "use_pooled_view_consistent_training", False))

function pooled_view_stats(z_pos, z_neg, z_pool):     # torch.no_grad
    a = float(z_pos); b = float(z_neg); p = float(z_pool)   # [N, D]
    ua = normalize(a); ub = normalize(b); up = normalize(p)
    chord = ||ua - ub||_2 per row
    shift = ||up - 0.5 (ua + ub)||_2 per row
    cos   = <ua, ub> per row
    ratio = ||p|| / max(0.5 (||a|| + ||b||), 1e-12)
    return {pvt_view_chord_mean: mean(chord),
            pvt_pool_shift_mean: mean(shift),
            pvt_pool_norm_ratio_mean: mean(ratio),
            pvt_view_cosine_mean: mean(cos),
            pvt_queries: N}

function pool_features(z_pos, z_neg):
    require z_pos.ndim >= 2 and z_pos.shape == z_neg.shape else raise ValueError
    require finite(z_pos) and finite(z_neg) else raise FloatingPointError
    z_pool = 0.5 * (z_pos + z_neg)                     # autograd flows 0.5 to each view
    require finite(z_pool) else raise FloatingPointError
    return z_pool, pooled_view_stats(z_pos, z_neg, z_pool)

function pooled_old_features(z_single, old_model, images):   # torch.no_grad
    require old_model is not None else raise ValueError
    z_flip = old_model(torch.flip(images, dims=(3,)))
    require z_flip.shape == z_single.shape else raise ValueError
    require finite(z_single) and finite(z_flip) else raise FloatingPointError
    z_pool = 0.5 * (z_single + z_flip)
    ua, ub, up = normalize(z_single), normalize(z_flip), normalize(z_pool)
    delta = ||z_pool - z_single|| / max(||z_single||, 1e-12)
    return z_pool, {pvt_old_view_chord_mean: mean(||ua - ub||),
                    pvt_old_pool_shift_mean: mean(||up - 0.5(ua+ub)||),
                    pvt_old_pool_delta_mean: mean(delta),
                    pvt_old_calls: 1.0}

function accumulate(owner, stats):
    acc = owner._pvt_acc or {task: None, batches: 0, active: 0, fail: 0, sums: {}}
    if "pvt_batch" in stats: acc.batches += 1
    if stats.pvt_active > 0.5: acc.active += 1
    if stats.pvt_fail_closed > 0.5: acc.fail += 1
    for key, val in numeric(stats) excluding {pvt_batch, pvt_epoch, pvt_batch_size,
                                              pvt_reason_code, pvt_active, pvt_fail_closed}:
        acc.sums[key] += val
    owner._pvt_acc = acc
```

## 2. `bicyc_apg.Appr` integration

```
function _pvt_enabled(self):
    if env GLIA_H6_PVT == "0": return False
    return bool(getattr(self._h6_cfg, "use_pooled_view_consistent_training", False))

function _pvt_pool_features(self, images, features, t, epoch, batch_idx, num_batches):
    self._pvt_batch_active = False
    stats = {pvt_active: 0, pvt_fail_closed: 0, pvt_reason_code: 0,
             pvt_batch: batch_idx, pvt_epoch: epoch, pvt_batch_size: B,
             pvt_view_chord_mean: 0, pvt_pool_shift_mean: 0,
             pvt_pool_norm_ratio_mean: 0, pvt_view_cosine_mean: 0, pvt_queries: 0}
    try:
        z_flip = self.model(torch.flip(images, dims=(3,)))
        z_pool, hstats = pool_features(features, z_flip)
        stats.update(hstats)
        stats.pvt_active = 1.0
        self._pvt_batch_active = True
        accumulate(self, stats)
        if batch_idx % 100 == 0 or batch_idx == num_batches - 1:
            emit {"event":"h6_c114_pvt","phase":"batch","task":t,"epoch":epoch,
                  "batch":batch_idx, **numeric(stats)}
        return z_pool
    except Exception as exc:
        stats.pvt_active = 0; stats.pvt_fail_closed = 1; stats.pvt_reason_code = 1
        accumulate(self, stats)
        log "[c114-pvt] batch ... failed closed: ..."
        return features                                # parent single-view fallback

function train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
    ... existing setup (optimizer, schedulers) ...
    if self._pvt_enabled():
        self._pvt_acc = {task: t, batches: 0, active: 0, fail: 0, sums: {}}
    else:
        self._pvt_acc = None
    self._pvt_batch_active = False
    for epoch in range(nepochs):
        for batch_idx, (images, targets) in enumerate(trn_loader):
            ... rotation offset etc. ...
            features = self.model(images)
            self._pvt_batch_active = False
            if self._pvt_enabled():
                features = self._pvt_pool_features(
                    images, features, t, epoch, batch_idx, len(trn_loader))
            if epoch < int(nepochs * 0.01):
                features = features.detach()
            features_cls, features_kd, probe_cls, probe_kd, handles =
                self._route_features(features, t, P_np)
            try:
                cls_loss, logits = criterion(features_cls, targets)
                total_loss, kd_loss = self.distill_bidirectional(
                    t=t, base_loss=cls_loss, features=features_kd,
                    distiller=distiller, adapter=adapter, images=images)
                ... AC / FP unchanged ...
                total_loss.backward()
            finally:
                for handle in handles: handle.remove()
            ... clip / optimizer.step / APG update on pooled features h_np ...
    ... deepcopy distiller/adapter ...
    if self._pvt_enabled() and self._pvt_acc.batches > 0:
        n = self._pvt_acc.batches
        emit {"event":"h6_c114_pvt","phase":"task_end","task":t,
              "pvt_batches": n, "pvt_activation_frac": active/n,
              "pvt_fail_closed_frac": fail/n, <key>_mean: sum/n ...}
        self._pvt_acc = None
    ... existing task_end APG emit ...
```

Note: pooling happens before `_route_features` and before the early-epoch detach, so
CE, AC, KD, APG state `h_np` and the feature-gradient path all consume the pooled
statistic; when the flag is off the code path is exactly the parent.

## 3. Frozen old teacher under PVT

`bicyc.Appr.distill_bidirectional` (used for 1 <= t <= 4 and any non-LEBT path):

```
with torch.no_grad():
    z_old = self.old_model(images)
    if flag_enabled(cfg) and self._pvt_batch_active:
        try:
            z_old, ostats = pooled_old_features(z_old, self.old_model, images)
            accumulate(self, ostats)
        except Exception:
            keep single-view z_old (fallback)
z_new = features                       # pooled tensor from train_backbone
... L_new2old / L_old2new / cycles / pair unchanged on z_new, z_old ...
```

`bicyc_lebt.Appr._distill_routed` (used for t >= 5 with LEBT active):

```
with torch.no_grad():
    z_old = self.old_model(images)
    if flag_enabled(cfg) and self._pvt_batch_active:
        try:
            z_old, ostats = pooled_old_features(z_old, self.old_model, images)
            accumulate(self, ostats)
        except Exception:
            keep single-view z_old (fallback)
... existing _laa_batch / ecaf_batch / D_g / A_g / L_new2old / ... on z_new=features,
    z_old unchanged ...
```

## 4. Config / registry

```
H6-AR config: use_two_view_flip_consistent_readout=True
              use_pooled_view_query_readout=True           # C101 PVQ frozen base
              use_pooled_view_consistent_training=True     # C114 PVT (single new flag)
H6-AR-PVT = dict(H6-AR)                                     # exact identical alias
pgq_state.VARIANT_TO_MODE["H6-AR-PVT"] = "qmc_gaussian_closure"
run_h6_reset allowlists include "H6-AR-PVT" (GLIA_H6_RUN_SEED, PGQ diag paths)
```

## 5. Gradients (exact)

For every downstream loss `L(z_p)` depending on the pooled feature:

```
z_p = 0.5 (z_+ + z_-)
dL/dz_+ = 0.5 dL/dz_p,     dL/dz_- = 0.5 dL/dz_p
L_new2old = (1/B) Σ_i || D_g(z_{p,i}) - z_{old,i}^p ||^2   (z_{old}^p detached)
```

Both views therefore receive exactly half of the pooled gradient; with
`z_+ = z_-` (flip-invariant model) the pooled feature equals the single-view feature
and PVT reduces to the parent arithmetic.
