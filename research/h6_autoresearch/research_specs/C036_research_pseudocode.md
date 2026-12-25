# C036 Research Pseudocode — Mahalanobis self-distance gauge (readout covariance)

Statement-level, directly translatable to Python/Jittor-style PyTorch. All math
is `no_grad`; nothing here touches the training loss, A-map, LEBT basis, APG
weights, or PGQ cloud. The only write target is a NEW buffer
`self.covs_inverted_readout`, consumed solely by the LEBT raw readout.

Conventions:
- `C` = number of currently-seen classes = `self.covs.shape[0]`.
- `D` = feature dimension = `self.covs.shape[-1]`.
- `self.covs` : `[C, D, D]` raw stored class covariances (no grad).
- `self.covs_inverted` : `[C, D, D]` produced by the PROTECTED bicyc.py block
  (`inv(norm_cov(sym(shrink_cov(covs,3))))`). C036 reads it but never writes it.
- Clamp bounds: `G_MIN = 0.25`, `G_MAX = 4.0`.

---

## 1. Config gate

```
def _c036_selfdist_gauge_enabled(self) -> bool:
    hooks = getattr(self, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    if cfg is None:
        return False
    return bool(getattr(cfg, "use_readout_selfdist_gauge", False))
```

Config additions (outer Worker implements):
- `H6InvariantConfig.use_readout_selfdist_gauge: bool = False`
  (src/approach/h6_invariant_ops.py).
- H6-AR entry in `candidate_h6_config` (src/approach/glia61/config.py):
  add `use_readout_selfdist_gauge=True` to the same dict that enables
  `use_apg_support_refresh`. All other variants omit it (default False).

---

## 2. Initialization (in `Appr.__init__`, near `self.class_ca_states`)

```
# C036: eval-only calibrated readout inverse covariance. None => inactive.
self.covs_inverted_readout = None
# per-boundary diagnostics (reset each boundary)
self._c036_diag = {
    "enabled": False, "classes": 0, "g_mean": 0.0, "g_min": 0.0,
    "g_max": 0.0, "g_std": 0.0, "clipped": 0, "fallback": 0,
    "logit_shift_absmean": 0.0,
}
```

---

## 3. Gauge construction (called once per task boundary)

```
def _c036_build_readout_cov(self) -> None:
    if not self._c036_selfdist_gauge_enabled():
        self.covs_inverted_readout = None
        return

    # Preconditions: the protected block has produced covs_inverted.
    if self.covs is None or self.covs_inverted is None:
        self.covs_inverted_readout = None
        return
    if self.covs.shape[0] == 0:
        self.covs_inverted_readout = None
        return

    with torch.no_grad():
        C = int(self.covs.shape[0])
        D = int(self.covs.shape[-1])
        dtype = self.covs_inverted.dtype
        device = self.covs_inverted.device

        # Per-class gauge g_c = tr( S_c^{-1} @ Sigma_c^{raw} ) / D
        #   S_c^{-1} = self.covs_inverted[c]   (post shrink+norm, protected)
        #   Sigma_c^{raw} = self.covs[c]        (stored raw covariance)
        # tr(A@B) = sum_{ij} A_{ij} B_{ji} = einsum('cij,cji->c', A, B)
        prod = torch.matmul(self.covs_inverted, self.covs)         # [C,D,D]
        tr = torch.diagonal(prod, dim1=1, dim2=2).sum(dim=1)       # [C]
        g = tr.to(torch.float64) / float(D)                        # [C] f64

        # Fallback for degenerate / non-finite gauge -> identity (no change).
        finite_pos = torch.isfinite(g) & (g > 0)
        n_fallback = int((~finite_pos).sum().item())
        g = torch.where(finite_pos, g, torch.ones_like(g))

        # Clamp for stability.
        g_clamped = g.clamp(min=0.25, max=4.0)
        n_clipped = int((g_clamped != g).sum().item())

        # Calibrated readout inverse covariance: S_c^{-1} / g_c  ==  (g_c S_c)^{-1}
        g_out = g_clamped.to(dtype=dtype, device=device)           # [C]
        inv_cal = self.covs_inverted / g_out.view(C, 1, 1)         # [C,D,D]

        # Safety: any non-finite entry -> fall back to uncalibrated matrix.
        if not bool(torch.isfinite(inv_cal).all()):
            inv_cal = self.covs_inverted.clone()
            g_out = torch.ones_like(g_out)

        self.covs_inverted_readout = inv_cal

        # Diagnostics (log2|g| is the direct readout-movement measure).
        g_cpu = g_clamped
        logit_shift = (g_cpu.log2().abs()).mean().item() if C > 0 else 0.0
        self._c036_diag = {
            "enabled": True,
            "classes": C,
            "g_mean": float(g_cpu.mean().item()),
            "g_min": float(g_cpu.min().item()),
            "g_max": float(g_cpu.max().item()),
            "g_std": float(g_cpu.std(unbiased=False).item()),
            "clipped": n_clipped,
            "fallback": n_fallback,
            "logit_shift_absmean": float(logit_shift),
        }

    self._c036_emit_diagnostics()
```

---

## 4. Diagnostics emit (mirrors C035 JSONL pattern, guarded by GLIA_DIAG_PATH)

```
def _c036_emit_diagnostics(self) -> None:
    if not self._c036_diag.get("enabled", False):
        return
    path = str(os.environ.get("GLIA_DIAG_PATH", "") or "").strip()
    if not path:
        return
    import json, math
    record = {"event": "c036_selfdist_gauge"}
    for k, v in self._c036_diag.items():
        if k == "enabled":
            continue
        record["c036_selfdist_gauge_" + k] = (
            int(v) if k in ("classes", "clipped", "fallback") else float(v)
        )
    record["c036_selfdist_gauge_enabled"] = True
    for k, v in record.items():
        if isinstance(v, float) and not math.isfinite(v):
            raise FloatingPointError("non-finite C036 diagnostic: " + k)
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
```

---

## 5. Hook into `create_distributions` (bicyc_lebt override)

The override already calls `super().create_distributions(...)`, which (in the
protected bicyc.py) builds `self.covs_inverted`. Insert the gauge build at the
END of the override, after all existing C015/PGQ/R341 logic and AFTER the
official `covs_inverted` block has run.

```
def create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
    # ... existing C015 body unchanged (R1 settle, super() call, PGQ init,
    #     model save, etc.) ...
    out = super().create_distributions(t, trn_loader, val_loader, num_classes_in_t)
    # ... existing post-super PGQ/R341 state init unchanged ...

    # C036: build calibrated readout inverse covariance (eval-only).
    self._c036_build_readout_cov()

    return out
```

NOTE for Worker: the official `covs_inverted` is computed inside bicyc.py's
`create_distributions` caller at the end of the task step (bicyc.py:359-365).
If `super().create_distributions` returns BEFORE that block runs, the gauge
must instead be computed lazily on first use in `_evaluate_raw_gate` (see §6
lazy guard). Confirm the exact ordering from source; prefer computing at the
boundary, but the lazy guard guarantees correctness either way.

---

## 6. Readout modification (`_evaluate_raw_gate`)

Replace only the covariance used for the RAW Mahalanobis `dist`. The official
secondary readout and the hybrid early-task branch keep `self.covs_inverted`.

```
def _evaluate_raw_gate(self, t, val_loader):
    from torchmetrics import Accuracy as _AccND
    self.model.eval()
    tag_acc = _AccND("multiclass", num_classes=self.means.shape[0])
    taw_acc = _AccND("multiclass", num_classes=self.classes_in_tasks[t])
    offset = self.task_offset[t]
    n = self.means.shape[0]

    # C036: choose calibrated inverse covariance when enabled (lazy fallback).
    inv_for_readout = self.covs_inverted
    if self._c036_selfdist_gauge_enabled():
        if self.covs_inverted_readout is None:
            self._c036_build_readout_cov()          # lazy guard
        if self.covs_inverted_readout is not None:
            inv_for_readout = self.covs_inverted_readout

    for images, target in val_loader:
        images = images.to(self.device, non_blocking=True)
        features = self.model(images)
        diff = features.unsqueeze(1) - self.means.unsqueeze(0)     # [B,C,D]
        res = diff.unsqueeze(2) @ inv_for_readout.unsqueeze(0)     # [B,C,1,D]
        res = res @ diff.unsqueeze(3)                              # [B,C,1,1]
        dist = res.squeeze(2).squeeze(2).clamp_min(0)              # [B,C]
        beta = float(os.environ.get("GLIA_ASG_PROT", 0.08))
        gate = ca_protect_gate(dist, self.class_ca_states[:n], beta)
        logits = -(dist * gate)
        # ... hybrid early-task branch unchanged (uses self.covs_inverted) ...
        tag_preds = torch.argmax(logits, dim=1)
        taw_preds = torch.argmax(logits[:, offset:offset + self.classes_in_tasks[t]], dim=1) + offset
        tag_acc.update(tag_preds.cpu(), target)
        taw_acc.update(taw_preds.cpu(), target)
    return 0, float(taw_acc.compute()), float(tag_acc.compute())
```

The official readout `super().eval` (appended to `_official_history`) is NOT
modified — it uses `self.covs_inverted`, serving as a within-run control.

---

## 7. Side-effect summary

- Writes: `self.covs_inverted_readout` (new), `self._c036_diag` (new), and one
  JSONL line per boundary to `GLIA_DIAG_PATH`.
- Reads: `self.covs`, `self.covs_inverted`, `self.means`,
  `self.class_ca_states`, config flag, `GLIA_ASG_PROT`, `GLIA_DIAG_PATH`.
- Never writes: `self.covs`, `self.covs_inverted`, `self.means`, `covs_raw`,
  any LEBT/APG/PGQ tensor, any optimizer state, any loss term.
- Gradient: every gauge/readout operation is `no_grad`; no autograd edge is
  created between the gauge and any trainable parameter.

---

## 8. Reference identities for tests (Worker oracle)

```
# Identity case: S_c = Sigma_c  =>  covs_inverted[c] = inv(Sigma_c)
#   g_c = tr(inv(Sigma_c) @ Sigma_c)/D = D/D = 1  => inv_cal = covs_inverted.

# Scale-distortion case: S_c = k Sigma_c => covs_inverted[c] = inv(k Sigma_c)
#   g_c = tr(inv(k Sigma_c) @ Sigma_c)/D = (1/k) D / D = 1/k
#   inv_cal = inv(k Sigma_c) / (1/k) = k inv(k Sigma_c) = inv(Sigma_c)
#   re-pinned self-distance = tr(inv_cal @ Sigma_c) = tr(inv(Sigma_c) @ Sigma_c) = D.

# Clamp: g_c < 0.25 -> 0.25 ; g_c > 4.0 -> 4.0 ; counter 'clipped' += hits.
# Fallback: g_c <= 0 or non-finite -> 1.0 ; counter 'fallback' += 1.
```
