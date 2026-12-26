# C051 SRWA — statement-level pseudocode

## P1. Weight helper (`support_relevance_weights`, src/approach/h6_c051_srwa.py)

```
FUNCTION support_relevance_weights(z_old, old_means, eps=0.1, max_weight=4.0):
    IF z_old IS None OR old_means IS None: RETURN (None, None)
    z <- z_old.detach()
    m0 <- old_means.detach()
    IF z.ndim != 2 OR m0.ndim != 2 OR z.shape[0] < 1 OR z.shape[1] < 1: RETURN (None, None)
    IF m0.shape[0] < 1 OR m0.shape[1] != z.shape[1]: RETURN (None, None)
    zf <- z.float(); mf <- m0.to(zf.device).float()
    IF NOT finite(zf).all() OR NOT finite(mf).all(): RETURN (None, None)
    u <- zf / max(||zf||_row, 1e-12)                 # row L2 normalise
    m <- mf / max(||mf||_row, 1e-12)
    s <- clamp_min(max over columns of (u @ m^T), 0)  # (B,)
    raw <- s + eps
    w <- raw / max(mean(raw), 1e-12)
    w <- clamp_max(w, max_weight)
    w <- w / max(mean(w), 1e-12)                     # exact unit mean
    stats <- {n, mean(w), min(w), max(w), std(w, unbiased=False),
              mean(s), min(s), max(s), degenerate = (std(w) < 1e-8)}
    RETURN (w.to(z.dtype), stats)
```

## P2. Weighted anchor loss

```
FUNCTION weighted_anchor_loss(z_old_hat, z_old, w):
    per_sample <- mean over S of (z_old_hat - z_old)^2      # (B,)
    RETURN mean over B of (per_sample * w)
```

## P3. `_distill_routed` default branch (src/approach/bicyc_lebt.py)

```
WITH no_grad: z_old <- old_model(images)
ctl._laa_batch(...); ctl.ecaf_batch(...); z_new <- features; ctl.glial_step(z_new)
D_g <- ctl.wrap(distiller, "D"); A_g <- ctl.wrap(adapter, "A")
z_old_hat <- D_g(z_new); z_new_hat <- A_g(z_old)
... (existing mode dispatch unchanged) ...
IF _w is None (and no metric/posterior/angular transport active):
    cfg <- self._h6_hooks.cfg IF hooks exist ELSE None
    on  <- cfg is not None AND cfg.use_support_relevance_anchor
    done <- False
    IF on:
        TRY:
            w, st <- support_relevance_weights(z_old, self.means)
            IF w is not None:
                L_new2old <- weighted_anchor_loss(z_old_hat, z_old, w)
                done <- True
                self._c051_accumulate(st)       # calls += 1, running sums
        EXCEPT e: print("[c051-srwa] skipped"); (fall back)
    IF NOT done:
        L_new2old <- F.mse_loss(z_old_hat, z_old)   # exact parent line
ELSE (other branches unchanged)
```

`_c051_accumulate(stats)`:
```
acc <- self._c051_acc (allocate {calls:0, w_mean_sum:0, w_min:+inf, w_max:0,
                                 w_std_sum:0, s_mean_sum:0, degenerate:0, batch_n_last:0})
acc.calls += 1; acc.w_mean_sum += stats.mean; acc.w_min = min(..); acc.w_max = max(..)
acc.w_std_sum += stats.std; acc.s_mean_sum += stats.s_mean
acc.degenerate += int(stats.degenerate); acc.batch_n_last = stats.n
```

## P4. Task hooks (src/approach/bicyc_lebt_apg.py)

```
pre_train_process(t, trn_loader):
    self._c051_acc <- None
    ... existing LEBT/APG build ...

post_train_process(t, trn_loader):
    ... existing parent post-processing ...
    IF cfg.use_support_relevance_anchor AND self._c051_acc exists AND calls > 0:
        emit JSONL event "c051_srwa_anchor" with
          task, anchored_batches=calls, weight_mean=w_mean_sum/calls,
          weight_min, weight_max, weight_std_mean=w_std_sum/calls,
          support_cos_mean=s_mean_sum/calls, degenerate_batches, batch_size_last
    self._c051_acc <- None
```

## P5. Invariants checked by tests

1. flag off → `L_new2old = F.mse_loss(z_old_hat, z_old)` (parent line, no `_c051_acc`).
2. uniform support (`s_i == 0` for all i) → `w == 1` → weighted loss equals MSE.
3. `mean(w) == 1` after clipping and renormalisation.
4. `w[i]` strictly increasing in `s_i` before clipping; batch with high-support
   rows receives larger weight than low-support rows.
5. all degenerate inputs return `(None, None)` and fall back to parent MSE.
6. config: default False; True only in `candidate_h6_config("H6-AR")`.
