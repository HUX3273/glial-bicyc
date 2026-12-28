# C104 Research Pseudocode — Unrouted Anti-Collapse (UAC)

Statement-level pseudocode for the engineering phase.  Every state update and
gradient path that the mechanism touches is written out; everything else is
the parent path verbatim.

```
# ---------------------------------------------------------------- module API
# src/approach/h6_c104_uac.py

ENV_FLAG = "GLIA_H6_UAC"

function flag_enabled(cfg) -> bool:
    if env[ENV_FLAG] == "0":            # kill switch
        return False
    return bool(getattr(cfg, "use_unrouted_anti_collapse", False))

function unrouted_anti_collapse(features_cls, features, beta):
    # returns (loss, stats); loss is the frozen loss_ac functional computed
    # on the unrouted tensor when the flag is on, on the routed tensor when off
    if not (torch.isfinite(features).all() and torch.isfinite(features_cls).all()):
        raise ValueError("UAC: non-finite feature input")
    if features.shape != features_cls.shape:
        raise ValueError("UAC: routed/unrouted feature shape mismatch")
    if flag_enabled(getattr(self_or_cfg, ...)):   # see wiring note below
        view = features                          # unrouted: the KD-pulled, readout-consumed tensor
        tag  = "unrouted"
    else:
        view = features_cls                      # parent: the APG-routed proxy view
        tag  = "routed"
    loss, det = loss_ac(view, beta)              # frozen functional (bicyc.py:32-38)
    with torch.no_grad():
        cov = torch.cov(view.detach().float().T)
        L   = torch.linalg.cholesky(cov + 1e-6 * torch.eye(cov.shape[0], device=cov.device))
        ch  = torch.diag(L)
        stats = {
            "uac_active": 1 if tag == "unrouted" else 0,
            "uac_view": tag,
            "uac_ch_diag_mean": float(ch.mean()),
            "uac_viol_frac": float((ch > beta).float().mean()),
        }
    return loss, stats

class UACStats:
    # per-task accumulator for telemetry (no training effect)
    fields: batches, routed_diag_sum, unrouted_diag_sum,
            routed_viol_sum, unrouted_viol_sum
    function update(stats):
        batches += 1
        if stats["uac_view"] == "unrouted":
            unrouted_diag_sum += stats["uac_ch_diag_mean"]
            unrouted_viol_sum += stats["uac_viol_frac"]
        else:
            routed_diag_sum += stats["uac_ch_diag_mean"]
            routed_viol_sum += stats["uac_viol_frac"]
    function reset(): zero all accumulators
    function task_record(t) -> dict:
        n = max(batches, 1)
        return {"event": "h6_c104_uac", "phase": "task_end", "task": t,
                "uac_active": 1, "uac_batches": batches,
                "uac_routed_ch_diag_mean": routed_diag_sum / n,
                "uac_unrouted_ch_diag_mean": unrouted_diag_sum / n,
                "uac_routed_viol_frac": routed_viol_sum / n,
                "uac_unrouted_viol_frac": unrouted_viol_sum / n,
                "uac_gap": (unrouted_viol_sum - routed_viol_sum) / n}

# ---------------------------------------------------------------- wiring
# src/approach/bicyc_apg.py :: Appr.train_backbone  (anti-collapse call)

                    if self.alpha > 0:
                        _uac_cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
                        if h6_c104_uac.flag_enabled(_uac_cfg):
                            # C104 UAC: anti-collapse on the unrouted feature
                            # tensor (the KD-pulled, readout-consumed view).
                            ac, _uac_stats = h6_c104_uac.unrouted_anti_collapse(
                                features_cls, features, self.beta)
                            _uac_acc = getattr(self, "_c104_acc", None)
                            if _uac_acc is not None:
                                _uac_acc.update(_uac_stats)
                        else:
                            ac, _ = loss_ac(features_cls, self.beta)
                        total_loss = total_loss + self.alpha * ac

# src/approach/bicyc_lebt_apg.py :: Appr.__init__

    self._c104_acc = None
    if self._h6_cfg is not None and h6_c104_uac.flag_enabled(self._h6_cfg):
        self._c104_acc = h6_c104_uac.UACStats()

# src/approach/bicyc_lebt_apg.py :: Appr.post_train_process  (telemetry only)

    _c104_acc = getattr(self, "_c104_acc", None)
    if _c104_acc is not None and _c104_acc.batches > 0:
        try:
            self._apg_emit(_c104_acc.task_record(int(t)))
            _c104_acc.reset()
        except Exception as _c104_e:      # telemetry must never break a run
            print(f"[c104-uac] telemetry skipped: {_c104_e!r}", flush=True)

# src/approach/h6_invariant_ops.py :: H6InvariantConfig  (appended last)

    use_unrouted_anti_collapse: bool = False

# src/approach/glia61/config.py :: candidate_h6_config("H6-AR")

    "H6-AR": dict(..., use_two_view_flip_consistent_readout=True,
                  use_unrouted_anti_collapse=True),
```

Notes for the engineering phase:

- `flag_enabled` is evaluated once per call from the Appr's `_h6_hooks.cfg`
  (the H6-AR config object), the same gating pattern as C074/C101/C102; the
  helper itself stays a pure function of its tensor arguments plus the flag.
- The returned `ac` replaces the parent's `loss_ac(features_cls, beta)` value
  in exactly the same position of `total_loss`; `alpha` and `beta` are the
  frozen constants, so the regularizer's dose and position in the loss are
  unchanged — only the view it is computed on moves.
- `loss_ac` itself (cholesky of the feature covariance, clamped diagonal) is
  the frozen functional from `bicyc.py`; UAC imports and reuses it, it does
  not reimplement it.
- No new state, no new parameters, no task index, no protocol literal; flag
  off (or legacy variant) reproduces the parent arithmetic bit-for-bit.
