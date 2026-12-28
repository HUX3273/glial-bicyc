# C103 Research Pseudocode — Decision-Margin Anchor (DMA)

Statement-level pseudocode for the engineering phase.  Every state update and
gradient path that the mechanism touches is written out; everything else is
the parent path verbatim.

```
# ---------------------------------------------------------------- module API
# src/approach/h6_c103_dma.py

ENV_FLAG = "GLIA_H6_DMA"
DMA_MARGIN = 0.05            # fixed structural margin, normalised-score units

function flag_enabled(cfg) -> bool:
    if env[ENV_FLAG] == "0":            # kill switch
        return False
    return bool(getattr(cfg, "use_decision_margin_anchor", False))

function old_class_scores(z, means, covs_inverted, n_old, normalize) -> Tensor[B, n_old]:
    # exact canonical-readout quadratic form restricted to the old classes
    mu_old = means[:n_old]                          # [n_old, S]
    P_old  = covs_inverted[:n_old]                  # [n_old, S, S]
    if normalize:
        u = F.normalize(z, p=2, dim=-1)             # [B, S]
        m = F.normalize(mu_old, p=2, dim=-1)        # [n_old, S]
    else:
        u = z
        m = mu_old
    diff = u.unsqueeze(1) - m.unsqueeze(0)          # [B, n_old, S]
    res  = diff.unsqueeze(2) @ P_old.unsqueeze(0)   # [B, n_old, S, S]
    res  = res @ diff.unsqueeze(3)                  # [B, n_old, S, S]
    return res.squeeze(2).squeeze(2)                # [B, n_old]  (lower = better)

function decision_margin_anchor(z_old, z_old_hat, means, covs_inverted,
                                n_old, normalize, margin=DMA_MARGIN):
    # z_old     : [B, S]  frozen teacher response (detached)
    # z_old_hat : [B, S]  D_g(z_new), grad-carrying
    if z_old.shape != z_old_hat.shape:
        raise ValueError("DMA anchor: shape mismatch between z_old and z_old_hat")
    if n_old < 2:
        raise ValueError("DMA anchor needs at least two old classes")
    if not (torch.isfinite(z_old).all() and torch.isfinite(z_old_hat).all()):
        raise ValueError("DMA anchor: non-finite input")
    s_old = old_class_scores(z_old, means, covs_inverted, n_old, normalize)   # detached target
    s_hat = old_class_scores(z_old_hat, means, covs_inverted, n_old, normalize)
    target = torch.argmin(s_old, dim=1)                 # [B]  c*_b, detached
    # per-instance, per-wrong-class hinge:
    #   h_b,c = relu( s_hat[b, c*] - s_hat[b, c] + margin ),  c != c*
    s_target = torch.gather(s_hat, 1, target.unsqueeze(1))          # [B, 1]
    margin_mat = torch.full_like(s_hat, margin)
    margin_mat.scatter_(1, target.unsqueeze(1), 0.0)                # zero at c*
    viol = s_target + margin_mat - s_hat                             # [B, n_old]
    viol = viol.scatter_(1, target.unsqueeze(1), 0.0)               # exclude c* itself
    loss = viol.clamp_min(0.0).sum(dim=1).mean() / float(n_old - 1)
    with torch.no_grad():
        flip = (torch.argmin(s_hat, dim=1) != target).float().mean()
        gap  = (s_old.sort(dim=1).values[:, 1]
                - s_old.sort(dim=1).values[:, 0]).mean()             # best-vs-second gap
    stats = {
        "dma_margin_viol_mean": float(viol.clamp_min(0.0).mean()),
        "dma_flip_frac": float(flip),
        "dma_mean_gap": float(gap),
        "dma_old_classes": int(n_old),
    }
    return loss, stats

class DMAStats:
    # per-task accumulator for telemetry (no training effect)
    fields: batches, viol_sum, flip_sum, gap_sum, n_old_last
    function update(stats): batches += 1; viol_sum += stats["dma_margin_viol_mean"]
                           flip_sum += stats["dma_flip_frac"]; gap_sum += stats["dma_mean_gap"]
                           n_old_last = stats["dma_old_classes"]
    function reset(): zero all accumulators
    function task_record(t) -> dict:
        return {"event": "h6_c103_dma", "phase": "task_end", "task": t,
                "dma_active": 1, "dma_batches": batches,
                "dma_margin_viol_mean": viol_sum / max(batches,1),
                "dma_flip_frac": flip_sum / max(batches,1),
                "dma_mean_gap": gap_sum / max(batches,1),
                "dma_old_classes": n_old_last}

# ---------------------------------------------------------------- wiring
# src/approach/bicyc_lebt.py :: Appr._distill_routed  (default-anchor branch)

    elif _w is None:
        _dma_cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
        if h6_c103_dma.flag_enabled(_dma_cfg):
            # C103 DMA: decision-margin anchor on the paired new->old residual.
            _n_old = int(self.task_offset[int(t)]) if getattr(self, "task_offset", None) else 0
            L_new2old, _dma_stats = h6_c103_dma.decision_margin_anchor(
                z_old, z_old_hat, self.means, self.covs_inverted,
                _n_old, self.is_normalization)
            _dma_acc = getattr(self, "_c103_acc", None)
            if _dma_acc is not None:
                _dma_acc.update(_dma_stats)
        else:
            L_new2old = F.mse_loss(z_old_hat, z_old)

# src/approach/bicyc_lebt_apg.py :: Appr.__init__

    self._c103_acc = None
    if self._h6_cfg is not None and h6_c103_dma.flag_enabled(self._h6_cfg):
        self._c103_acc = h6_c103_dma.DMAStats()

# src/approach/bicyc_lebt_apg.py :: Appr.post_train_process  (telemetry only)

    _c103_acc = getattr(self, "_c103_acc", None)
    if _c103_acc is not None and _c103_acc.batches > 0:
        try:
            self._apg_emit(_c103_acc.task_record(int(t)))
            _c103_acc.reset()
        except Exception as _c103_e:      # telemetry must never break a run
            print(f"[c103-dma] telemetry skipped: {_c103_e!r}", flush=True)

# src/approach/h6_invariant_ops.py :: H6InvariantConfig  (appended last)

    use_decision_margin_anchor: bool = False

# src/approach/glia61/config.py :: candidate_h6_config("H6-AR")

    "H6-AR": dict(..., use_two_view_flip_consistent_readout=True,
                  use_decision_margin_anchor=True),
```

Notes for the engineering phase:

- `self.means` / `self.covs_inverted` are the stored readout statistics; at the
  time `_distill_routed` runs for task `t > 0` they contain all classes seen so
  far, and `task_offset[t]` is the number of old classes.  Only the old-class
  slice is used; new-class statistics never enter the anchor.
- The anchor replaces exactly the `F.mse_loss(z_old_hat, z_old)` value; the
  downstream composition (`lam_bi * (L_new2old + L_old2new) + cycle + pair`) is
  unchanged, so the KD budget and the gradient channel are the parent's.
- All linalg is executed in fp32 with the same autocast discipline as the
  readout; no new state, no new parameters, no task-index or protocol literal.
