# C038 Statement-Level Implementation Pseudocode

Authority: `C038_research_spec.md`, especially Sections 4–12. This pseudocode targets the audited C015 source at base `7ab2c900c93b4151a4bce88b1a72872fcc4271cf`. `RACE` is a post-training state-estimation correction, not an optimizer or a loss.

## 1. Configuration and dispatch

Append to `H6InvariantConfig`:

```python
use_amap_residual_closure: bool = False
```

In `candidate_h6_config("H6-AR")`, add `use_amap_residual_closure=True`; leave all C015 fields and all other variants unchanged. RACE is enabled only when:

```python
def _c038_race_enabled(appr) -> bool:
    if str(os.environ.get("GLIA_H6_VARIANT", "legacy")).strip() != "H6-AR":
        return False
    hooks = getattr(appr, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    return bool(cfg is not None and getattr(cfg, "use_amap_residual_closure", False))
```

No new command-line flag, environment knob, task/protocol branch or epoch schedule is needed.

## 2. Boundary residual collection

Collect once per adaptation boundary after adapter training and `adapter.eval()`, before the old-class loop. The raw `adapter` is the final MLP used in the training loop; `A_g` is only the deployed LEBT-wrapped map for QMC transport. `old_model` and `model` are the same frozen inference maps used to train that adapter.

```python
@torch.no_grad()
def collect_boundary_residual(appr, adapter, trn_loader):
    if appr.old_model is None:
        raise RuntimeError("RACE requires the boundary old_model")
    dataset = trn_loader.dataset
    loader = torch.utils.data.DataLoader(
        dataset,
        batch_size=trn_loader.batch_size,
        num_workers=trn_loader.num_workers,
        shuffle=False,
        drop_last=False,
    )
    residual_parts = []
    sum_squared = 0.0
    sum_abs = 0.0
    count = 0
    for images, _targets in loader:
        images = images.to(appr.device, non_blocking=True)
        z_old = appr.old_model(images).detach()
        z_new = appr.model(images).detach()
        mapped = adapter(z_old).detach()
        residual = mapped - z_new
        if residual.ndim != 2 or residual.shape[1] != appr.S:
            raise RuntimeError("RACE residual must be [B,S]")
        if not torch.isfinite(residual).all():
            raise FloatingPointError("non-finite RACE boundary residual")
        residual_parts.append(residual.float())
        sum_squared += float(residual.float().pow(2).sum())
        sum_abs += float(residual.float().abs().sum())
        count += int(residual.shape[0])
    if count != len(dataset) or count <= 1:
        raise RuntimeError("RACE requires every current training sample exactly once and M>1")
    R = torch.cat(residual_parts, dim=0)
    if R.shape != (count, appr.S):
        raise RuntimeError("RACE concatenated residual shape mismatch")
    stats = {
        "c038_race_boundary_samples": int(count),
        "c038_race_boundary_residual_rms": (sum_squared / float(count * appr.S)) ** 0.5,
        "c038_race_boundary_residual_norm": sum_squared ** 0.5,
        "c038_race_boundary_residual_absmean": sum_abs / float(count * appr.S),
    }
    return R, stats
```

The residual is `adapter(z_old)-z_new`; never use `A_g(z_old)-adapter(z_old)` and never use validation or future data. No gradient is constructed and no optimizer is called.

## 3. Residual covariance and trace-preserving augmentation

```python
@torch.no_grad()
def compute_residual_closure(R, top_k=8, beta=0.5):
    if R.ndim != 2 or R.shape[0] <= 1 or R.shape[1] < 1:
        raise ValueError("R must be [M,D] with M>1,D>0")
    if not torch.isfinite(R).all():
        raise FloatingPointError("non-finite residual")
    if top_k < 1 or beta < 0:
        raise ValueError("top_k>=1 and beta>=0 required")
    R64 = R.detach().to(dtype=torch.float64)
    r_bar = R64.mean(dim=0)
    centered = R64 - r_bar.unsqueeze(0)
    Sigma_R = (centered.t() @ centered) / float(R.shape[0] - 1)
    Sigma_R = 0.5 * (Sigma_R + Sigma_R.t())
    if not torch.isfinite(Sigma_R).all():
        raise FloatingPointError("non-finite residual covariance")
    eigvals, U = torch.linalg.eigh(Sigma_R)
    if not (torch.isfinite(eigvals).all() and torch.isfinite(U).all()):
        raise FloatingPointError("non-finite residual eigendecomposition")
    eigvals = torch.flip(eigvals, dims=[0])
    U = torch.flip(U, dims=[1])
    lambda_max = float(eigvals[0])
    negative_min = float(eigvals[-1])
    if negative_min < -1e-10 * max(1.0, abs(lambda_max)):
        raise FloatingPointError("materially negative residual eigenvalue")
    r = min(int(top_k), int(R.shape[1]))
    v = eigvals[:r].clamp_min(0.0)
    U_r = U[:, :r]
    trace_R = float(v.sum())  # retained top-r trace
    trace_full = float(eigvals.clamp_min(0.0).sum())  # diagnostic only
    tail_trace = trace_full - trace_R  # diagnostic only
    bar_v = trace_R / float(r)
    zero_skip = int(bar_v <= 1e-12)
    if zero_skip:
        Sigma_aug = torch.zeros_like(Sigma_R)
        w = torch.ones_like(v)
        normalization = 0.0
    else:
        a = (1.0 + float(beta) * (v / bar_v - 1.0)).clamp_min(0.0)
        normalization = float((a * v).sum())
        if normalization <= 1e-20:
            raise FloatingPointError("invalid residual gain normalization")
        w = a * (bar_v * float(r) / normalization)
        Sigma_aug = (U_r * (w * v).unsqueeze(0)) @ U_r.t()
        Sigma_aug = 0.5 * (Sigma_aug + Sigma_aug.t())
    if not torch.isfinite(Sigma_aug).all():
        raise FloatingPointError("non-finite residual augmentation")
    trace_aug = float(torch.diagonal(Sigma_aug).sum())
    if abs(trace_aug - trace_R) > 1e-6 * max(1.0, trace_R):
        raise FloatingPointError("RACE residual trace was not conserved")
    return {
        "r_bar": r_bar,
        "Sigma_R": Sigma_R,
        "Sigma_aug": Sigma_aug,
        "weights": w,
        "stats": {
            "c038_race_zero_skip": int(zero_skip),
            "c038_race_residual_trace": trace_R,
            "c038_race_residual_trace_full": trace_full,
            "c038_race_residual_tail_trace": tail_trace,
            "c038_race_augmented_trace": trace_aug,
            "c038_race_svd_eig_min": float(v[-1]),
            "c038_race_svd_eig_max": float(v[0]),
            "c038_race_svd_rank": int(r),
            "c038_race_gain_normalization": normalization,
        },
    }
```

Note `trace_R=sum(v)` is the retained top-r trace, not full-D `tr(Sigma_R)`. `Sigma_aug` is zero for zero retained residual energy, not `U_r U_r^T` (which would create support from nothing). For nonzero retained energy, `Sigma_aug=U_r diag(w*v)U_r^T` (no `1/r`), so the `weights` satisfy `sum(weights*v)=sum(v)=trace_R=tr(Sigma_aug)`; uniform retained energy gives `w=1` and recovers the retained residual covariance. Full-D tail energy may be logged separately but is not used by this rank-r construction.

## 4. QMC state moment correction

```python
@torch.no_grad()
def apply_race_moments(mu_Q, Sigma_Q, r_bar, Sigma_aug,
                       mean_gain=0.25, gamma=0.05):
    if mu_Q.ndim != 1 or Sigma_Q.shape != (mu_Q.shape[0], mu_Q.shape[0]):
        raise ValueError("invalid QMC moment shapes")
    if r_bar.shape != mu_Q.shape or Sigma_aug.shape != Sigma_Q.shape:
        raise ValueError("RACE residual/QMC shape mismatch")
    if not (torch.isfinite(mu_Q).all() and torch.isfinite(Sigma_Q).all()
            and torch.isfinite(r_bar).all() and torch.isfinite(Sigma_aug).all()):
        raise FloatingPointError("non-finite RACE moments")
    mu_star = mu_Q + float(mean_gain) * r_bar.to(device=mu_Q.device, dtype=mu_Q.dtype)
    Sigma_race = Sigma_Q + float(gamma) * Sigma_aug.to(device=Sigma_Q.device, dtype=Sigma_Q.dtype)
    Sigma_race = 0.5 * (Sigma_race + Sigma_race.t())
    if not (torch.isfinite(mu_star).all() and torch.isfinite(Sigma_race).all()):
        raise FloatingPointError("non-finite corrected RACE moments")
    mean_shift = float((mu_star - mu_Q).norm())
    cov_shift = float((Sigma_race - Sigma_Q).abs().max())
    trace_q = float(torch.diagonal(Sigma_Q).sum())
    trace_aug = float(torch.diagonal(Sigma_aug).sum())
    return mu_star, Sigma_race, {
        "c038_race_mean_shift": mean_shift,
        "c038_race_cov_absmax": cov_shift,
        "c038_race_mean_changed": int(mean_shift > 0.0),
        "c038_race_cov_changed": int(cov_shift > 0.0),
        # trace_aug == trace_R by construction, so this equals the retained residual ratio.
        "c038_race_residual_trace_to_qmc": trace_aug / max(trace_q, 1e-12),
        "c038_race_augmented_trace_to_qmc": (float(gamma) * trace_aug) / max(trace_q, 1e-12),
    }
```

`Sigma_Q` is the unshrunk mapped raw covariance. Keep it for `covs_raw` on routed paths. Apply the existing `shrink_cov` and optional diagonalization only to `Sigma_race`, not `Sigma_Q`.

## 5. Existing map_class and caller integration

Do not change the inherited `QuadratureState.map_class` behavior. It still computes `X` from the stored Gaussian, `Y=A_g(X)` under no-grad, returns original `Y` and existing `meta`, and updates the original `mapped_hash/cloud_hash`. If convenient, add an optional `return_input=False` that returns `X` as well only for RACE, but this is not necessary: RACE residual comes from current training features, not `X`.

For both `_adapt_unrouted_quadrature(t,trn_loader,val_loader)` and `_adapt_routed(t,trn_loader,val_loader)`:

```python
# Preserve every existing line through adapter.eval().
adapter.eval()
race_enabled = _c038_race_enabled(self)
race_R = None
race_boundary_stats = {}
if race_enabled:
    race_R, race_boundary_stats = collect_boundary_residual(self, adapter, trn_loader)
    race_residual, race_shape_stats = compute_residual_closure(
        race_R, top_k=8, beta=0.5)
else:
    race_residual = None
    race_shape_stats = {}

with torch.no_grad():
    if self.adaptation_strategy == "mean":
        self.means = A_g(self.means)       # routed path; preserve unrouted raw adapter
    if self.adaptation_strategy in ("full", "diag"):
        race_records = []
        for c in range(self.means.size(0)):
            # Existing map_class call, unchanged:
            samples_new, pmeta = _pgq.map_class(
                c, old_means[c], old_covs[c], A_g, self.device)
            mu_Q = samples_new.mean(0)
            Sigma_Q = torch.cov(samples_new.t())
            if race_enabled:
                mu_star, Sigma_race, race_stats = apply_race_moments(
                    mu_Q, Sigma_Q,
                    race_residual["r_bar"], race_residual["Sigma_aug"],
                    mean_gain=0.25, gamma=0.05)
            else:
                mu_star = mu_Q
                Sigma_race = Sigma_Q
                race_stats = {}

            cov_new = self.shrink_cov(Sigma_race, self.shrink)
            if self.adaptation_strategy == "diag":
                cov_new = torch.diag(torch.diag(cov_new))
            self.means[c] = mu_star
            self.covs[c] = cov_new

            # Only the existing routed branch writes covs_raw:
            if race_enabled and race_shape_stats.get("c038_race_zero_skip", 0):
                # Numerical no-op must preserve exact parent state; no hidden residual addition.
                self.means[c] = mu_Q
                self.covs[c] = self.shrink_cov(Sigma_Q, self.shrink)
                if self.adaptation_strategy == "diag":
                    self.covs[c] = torch.diag(torch.diag(self.covs[c]))
            if routed_path:
                self.covs_raw[c] = Sigma_Q
            # Preserve the existing pre-onset no-write to covs_raw.

            record = dict(race_stats)
            record.update(race_shape_stats)
            record.update(race_boundary_stats)
            record["c038_race_class"] = int(c)
            record["c038_race_applied"] = int(race_enabled)
            record["c038_race_finite_after"] = int(
                race_enabled and bool(torch.isfinite(self.means[c]).all())
                and bool(torch.isfinite(self.covs[c]).all()))
            race_records.append(record)
```

The outer engineer may place the RACE branch before the existing covariance processing rather than duplicate the no-op branch; in either case zero residual must produce exactly the parent `mu_Q,Sigma_Q` and `covs_raw` behavior. Do not apply RACE to `adaptation_strategy="mean"` without a separate scientific rule: this candidate's registered H6-AR strategy is `full`, and the correction is specified for full/diag moment writes.

Aggregate one adapt record per boundary:

```python
def aggregate_race(records):
    if not records:
        return {}
    def total(key):
        return int(sum(int(r.get(key, 0)) for r in records))
    def mean(key):
        return float(sum(float(r.get(key, 0.0)) for r in records) / len(records))
    return {
        "c038_race_applied_count": total("c038_race_applied"),
        "c038_race_nonzero_count": int(len(records) - total("c038_race_zero_skip")),
        "c038_race_mean_changed_count": total("c038_race_mean_changed"),
        "c038_race_cov_changed_count": total("c038_race_cov_changed"),
        "c038_race_finite_after_count": total("c038_race_finite_after"),
        "c038_race_zero_skip_count": total("c038_race_zero_skip"),
        "c038_race_residual_trace_to_qmc_mean": mean("c038_race_residual_trace_to_qmc"),
        "c038_race_augmented_trace_to_qmc_mean": mean("c038_race_augmented_trace_to_qmc"),
        "c038_race_mean_shift_absmax": max(float(r.get("c038_race_mean_shift", 0.0)) for r in records),
        "c038_race_svd_eig_min": min(float(r.get("c038_race_svd_eig_min", 0.0)) for r in records),
        "c038_race_svd_eig_max": max(float(r.get("c038_race_svd_eig_max", 0.0)) for r in records),
        "c038_race_boundary_residual_norm": float(records[0].get("c038_race_boundary_residual_norm", 0.0)),
        "c038_race_boundary_samples": int(records[0].get("c038_race_boundary_samples", 0)),
        "c038_race_per_class": records,
    }

_pgq.record_task(int(t), "adapt", aggregate_race(race_records))
```

All numeric telemetry must be finite. Keep the per-class records compact; do not write raw residual/target matrices. The existing generic `pgq` count remains a line count and is not used as proof of RACE activation.

## 6. Lifecycle and regression assertions for the outer engineer

- Run RACE only after the final adapter has finished training and entered eval mode; no optimizer step, loss or backward call occurs in residual collection or moment correction.
- The same raw `adapter` is used for target residuals throughout the boundary; `A_g` is used only for mapped QMC `Y`. Raw adapter is not replaced by `A_g` in residual collection.
- Preserve all existing birth, LEBT, APG, `covs_inverted`, official eval and source identity behavior.
- Zero residual returns exact parent `means/covs` and routed `covs_raw=Sigma_Q`; pre-onset `covs_raw` is not written.
- Off paths do not call `collect_boundary_residual`, `compute_residual_closure`, `apply_race_moments`, or allocate residual tensors. `map_class` is unchanged for every caller.
- Current training dataset is read once per boundary with deterministic non-shuffled loader; no held-out/future samples, no extra random calls, no persistent residual state and no checkpoint additions.
