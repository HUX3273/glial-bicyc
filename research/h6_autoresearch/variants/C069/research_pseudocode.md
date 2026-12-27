# C069 TRD — statement-level pseudocode

## Module `src/approach/h6_c069_trd.py`

```
CONST EVENT = "h6_c069_trd"

FUNCTION flag_enabled(cfg):
    IF cfg IS None: RETURN False
    IF env("GLIA_H6_TRD") == "0": RETURN False
    RETURN bool(getattr(cfg, "use_trd_transport_debias", False))

FUNCTION centroid_shift(adapter_fn, old_means, weight, bias):
    # equations (2)-(3); always detached, no_grad
    centres = detach(float32(old_means))                      # (C, S)
    ASSERT centres.ndim == 2 AND C >= 1
    w = to(centres.device, centres.dtype, weight)             # (S, S)
    b = to(centres.device, centres.dtype, bias)               # (S,)
    ASSERT w.shape == (S, S) AND b.shape == (S,)
    WITH no_grad:
        mapped = detach(float32(adapter_fn(centres)))         # (C, S)
        ASSERT isfinite(mapped).all()
        teacher = centres @ w + b                             # (C, S)
        per_class = mapped - teacher                          # (C, S)
        delta = mean(per_class, dim=0)                        # (S,)
    RETURN detach(delta), detach(per_class)

FUNCTION apply_debias(means_new, delta, enabled=True):
    IF (NOT enabled) OR (delta IS None): RETURN means_new      # identity object
    RETURN means_new - to(means_new.device, means_new.dtype, delta)

FUNCTION make_record(task, delta, per_class, old_means, mapped_old_means):
    d = detach(float32(delta)); c = detach(float32(old_means))
    m = detach(float32(mapped_old_means))
    shift_norm = ||d||_2
    mean_norm  = mean_c ||c_c||_2
    mapped_scale = mean_c ||m_c||_2
    disp = mean_c (m_c - c_c)                                  # (S,)
    cos_disp = <d, disp> / (||d|| * ||disp||)  if both > 1e-12 else 0
    resid_rms = sqrt(mean_c ||per_class_c||^2)
    RETURN {
      "event": EVENT, "task": task,
      "trd_calls": 1, "trd_classes": C,
      "trd_shift_norm": shift_norm,
      "trd_shift_rel": shift_norm / mapped_scale,
      "trd_shift_rel_mean_norm": shift_norm / mean_norm,
      "trd_shift_cos_disp": cos_disp,
      "trd_resid_rms": resid_rms,
      "trd_resid_rms_rel": resid_rms / mean_norm,
    }

CLASS TRDTracker:
    boundaries = calls = classes_total = 0
    shift_norm_sum = shift_rel_sum = shift_cos_disp_sum = resid_rms_rel_sum = 0.0
    last = {}
    FUNCTION on_boundary(record):
        boundaries += 1; calls += 1; classes_total += record.trd_classes
        accumulate the four sums; last = copy(record); RETURN record
```

## Wiring in `src/approach/bicyc_lebt.py::Appr._adapt_routed`

```
# --- before refit loop (existing parent code, unchanged) ---
adapter = build_mlp(); warm_start(adapter from self.adapter_module)
optimizer, lr_scheduler = get_adapter_optimizer(adapter.parameters())
old_means = self.means.clone(); old_covs = self.covs.clone()
_affine_support = self._h6_affine_support_teacher(trn_loader, old_means)  # (w, b, weight) or None
A_g = ctl.wrap(adapter, "A")
... refit loop: MSE + alpha*loss_ac + support_anchor_loss ...             # UNCHANGED

adapter.eval()

# --- C069 TRD (H6-AR only) ---
_trd_shift = None
_trd_on = h6_c069_trd.flag_enabled(self._h6_hooks.cfg)     # False when flag off
IF _trd_on AND _affine_support is not None AND old_means.shape[0] > 0:
    TRY:
        (_w, _b, _) = _affine_support
        WITH no_grad: _mapped = A_g(old_means)
        (_trd_shift, _per_class) = h6_c069_trd.centroid_shift(
            lambda x: A_g(x), old_means, _w, _b)
        rec = h6_c069_trd.make_record(t, _trd_shift, _per_class, old_means, _mapped)
        tracker.on_boundary(rec)                            # create once on self
        self._apg_emit(rec)                                 # h6_c069_trd record
        print("[c069-trd] ...", flush=True)
    EXCEPT Exception:
        _trd_shift = None                                  # never break training
        print("[c069-trd] skipped", ...)

# --- state write (existing parent code; only the mean line changes) ---
WITH no_grad:
    IF adaptation_strategy == "mean":
        self.means = apply_debias(A_g(self.means), _trd_shift,
                                  enabled=(_trd_shift is not None))
    IF adaptation_strategy in ("full", "diag"):
        FOR c IN range(self.means.size(0)):
            cloud/new samples via QMC-GC or _safe_mvn
            mu_new = mean(samples_new, dim=0)
            IF _trd_shift is not None:
                mu_new = h6_c069_trd.apply_debias(mu_new, _trd_shift, enabled=True)  # eq (4)
            cov_raw_new = cov(samples_new.T)               # UNCHANGED
            cov_new = shrink_cov(cov_raw_new, self.shrink) # UNCHANGED
            self.means[c] = mu_new
            self.covs[c] = cov_new                        # UNCHANGED
            self.covs_raw[c] = cov_raw_new                # UNCHANGED
    ... diagnostics unchanged ...
```

## Config activation

```
# src/approach/h6_invariant_ops.py (dataclass H6InvariantConfig, appended last)
use_trd_transport_debias: bool = False

# src/approach/glia61/config.py (H6-AR entry only)
"H6-AR": dict(..., use_apg_support_refresh=True, use_trd_transport_debias=True)
```
