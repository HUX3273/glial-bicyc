# C101 PVQ — statement-level pseudocode

All new statements are eval-time only.  `B` = query batch size, `S` = 64,
`C` = number of seen classes.  `normalize(x) = x / max(||x||_2, 1e-12)`.

## 1. Module `h6_c101_pvq.py`

```
ENV_FLAG = "GLIA_H6_PVQ"

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "").strip() == "0": return False
    if cfg is None: return False
    return bool(getattr(cfg, "use_pooled_view_query_readout", False))


function parent_single_view_dist(z [B,S], means [C,S], covs_inverted [C,S,S], normalize_flag):
    with no_grad:
        if normalize_flag:
            q = normalize(z)                          # [B,S]
            m = normalize(means)                      # [C,S]
            diff = q[:, None, :] - m[None, :, :]      # [B,C,S]
        else:
            diff = z[:, None, :] - means[None, :, :]
        tmp = diff.unsqueeze(2) @ covs_inverted[None] # [B,C,1,S]
        d   = (tmp @ diff.unsqueeze(3)).squeeze(2).squeeze(2)   # [B,C]
        return d


function pooled_view_stats(z_pos [B,S], z_neg [B,S], z_pool [B,S]):
    if any is None: return zeros (pvq_queries=0, ...)
    with no_grad:
        ua = normalize(z_pos); ub = normalize(z_neg); up = normalize(z_pool)
        shift = ||up - 0.5*(ua + ub)||_2 per row
        chord = ||ua - ub||_2 per row
        return {
          pvq_queries          = B,
          pvq_pool_shift_mean  = mean(shift),
          pvq_pool_shift_rel   = mean(shift) / max(mean(||up||), 1e-12),
          pvq_flip_dist_mean   = mean(chord),
        }


function pooled_two_view_dist(z_pos [B,S], z_neg [B,S], means [C,S], covs_inverted [C,S,S], normalize_flag):
    validate z_pos.shape == z_neg.shape and ndim == 2 else raise ValueError
    with no_grad:
        z_pool  = 0.5 * (z_pos.float() + z_neg.float())        # raw feature pooling
        d_pvq   = parent_single_view_dist(z_pool, means, covs_inverted, normalize_flag)
        d_pos   = parent_single_view_dist(z_pos,  means, covs_inverted, normalize_flag)
        d_neg   = parent_single_view_dist(z_neg,  means, covs_inverted, normalize_flag)
        d_ttfc  = 0.5 * (d_pos + d_neg)                        # telemetry reference only
        stats   = pooled_view_stats(z_pos, z_neg, z_pool)
        changed = (argmin(d_pvq, axis=1) != argmin(d_ttfc, axis=1))
        stats["pvq_changed_count"] = sum(changed)
        stats["pvq_changed_frac"]  = mean(changed)
        return d_pvq, d_ttfc, stats
```

## 2. `bicyc.Appr.eval` — bayes branch (replaces the single if/else)

```
_ttfc_hooks = getattr(self, "_h6_hooks", None)
_ttfc_cfg   = getattr(_ttfc_hooks, "cfg", None) if _ttfc_hooks is not None else None

if h6_c101_pvq.flag_enabled(_ttfc_cfg):                 # PVQ mode (H6-AR default)
    z_pos = features
    z_neg = self.model(torch.flip(images, dims=(3,)))
    dist, d_ttfc, pst = h6_c101_pvq.pooled_two_view_dist(
        z_pos, z_neg, self.means, self.covs_inverted, self.is_normalization)
    d_pos = h6_c101_pvq.parent_single_view_dist(
        z_pos, self.means, self.covs_inverted, self.is_normalization)
    try:                                                 # telemetry only
        st = h6_c074_ttfc.flip_displacement_stats(z_pos, z_neg)
        self._ttfc_eval_queries   += B
        self._ttfc_eval_pair_sum  += st.ttfc_flip_dist_mean * B
        self._ttfc_eval_changed   += sum(argmin(d_pos) != argmin(dist))
        self._pvq_eval_queries    += B
        self._pvq_eval_changed    += pst["pvq_changed_count"]
        self._pvq_eval_shift_sum  += pst["pvq_pool_shift_mean"] * B
        self._pvq_eval_flip_sum   += pst["pvq_flip_dist_mean"] * B
    except Exception: pass
elif h6_c074_ttfc.flag_enabled(_ttfc_cfg):               # C074 TTFC (unchanged)
    ... existing two_view_dist branch ...
else:                                                    # parent single-view
    ... existing parent branch ...

tag_preds = argmin(dist, axis=1)                         # dist is PVQ in PVQ mode
taw_preds = argmin(dist[:, offset:offset+classes_in_tasks[t]], axis=1) + offset
```

Invariants:
- If `z_pos == z_neg` then `z_pool == z_pos`, `d_pvq == d_ttfc == d_parent`
  bit-for-bit.
- No state, prototype, covariance, `covs_inverted`, transport, loss or
  training path is written by any of the new statements.

## 3. `bicyc_lebt_apg.Appr.post_train_process` — telemetry block

```
if h6_c101_pvq.flag_enabled(_ttfc_cfg):
    try:
        dq   = max(0, pvq_eval_queries  - pvq_reported_queries)
        dch  = max(0, pvq_eval_changed  - pvq_reported_changed)
        dsh  = max(0, pvq_eval_shift_sum - pvq_reported_shift_sum)
        dfl  = max(0, pvq_eval_flip_sum  - pvq_reported_flip_sum)
        update *_reported_* to totals
        record = {
          "event": "h6_c101_pvq", "phase": "task_end", "task": t,
          "pvq_active": 1,
          "pvq_queries_delta": dq,
          "pvq_changed_delta": dch,
          "pvq_changed_frac_delta": dch/dq if dq>0 else 0,
          "pvq_pool_shift_mean_delta": dsh/dq if dq>0 else 0,
          "pvq_flip_dist_mean_delta": dfl/dq if dq>0 else 0,
        }
        self._apg_emit(record)
        print("[c101-pvq] ...")
    except Exception: print("[c101-pvq] telemetry skipped")
```

## 4. Config

```
H6InvariantConfig:  use_pooled_view_query_readout: bool = False   # appended last
glia61/config.py  :  H6-AR dict(..., use_pooled_view_query_readout=True)
FROZEN_H6_EFF unchanged (hash 2d93f81d...b287)
```
