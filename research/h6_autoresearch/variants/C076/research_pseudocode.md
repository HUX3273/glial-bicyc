# C076 — VMMP: statement-level pseudocode

This file is the engineering implementation contract for Candidate B. It is
independent of C075's pseudocode and defines the exact two-view mixture
state, transport and readout operations.

## 1. Pure helpers (`src/approach/h6_c076_vmmp.py`)

```
ENV_FLAG = "GLIA_H6_VMMP"

function flag_enabled(cfg):
    if os.environ.get(ENV_FLAG, "").strip() == "0":
        return False
    return bool(getattr(cfg, "use_two_view_mixture_prototypes", False))

function compute_view_moments(F0, F1, shrink_fn, shrink=0.0, diag=False):
    # F0, F1: [n, S] clean-view features of unflipped / flipped training images
    require F0.ndim == 2 and F1.shape == F0.shape and F0.shape[0] >= 2
    mu0 = F0.mean(0); mu1 = F1.mean(0)
    c0_raw = torch.cov(F0.T); c1_raw = torch.cov(F1.T)
    c0 = shrink_fn(c0_raw, shrink); c1 = shrink_fn(c1_raw, shrink)
    if diag:
        c0 = torch.diag(torch.diag(c0)); c1 = torch.diag(torch.diag(c1))
    means = torch.stack([mu0, mu1], dim=0)        # [2, S]
    covs  = torch.stack([c0, c1], dim=0)          # [2, S, S]
    covs_raw = torch.stack([c0_raw, c1_raw], 0)   # [2, S, S]
    return means, covs, covs_raw

function append_view_state(existing_means, existing_covs, new_means, new_covs):
    # new_means [n_new, 2, S], new_covs [n_new, 2, S, S]
    if existing_means is None or existing_means.shape[0] == 0:
        return new_means.detach().clone(), new_covs.detach().clone()
    require existing_means.shape[1:] == new_means.shape[1:]
    require existing_covs.shape[1:] == new_covs.shape[1:]
    return (torch.cat([existing_means, new_means], dim=0),
            torch.cat([existing_covs, new_covs], dim=0))

function snapshot_old_views(old_means, old_covs, vm_means, vm_covs):
    # returns [n_old, 2, S] and [n_old, 2, S, S]; fallback duplicates pooled
    # state if the auxiliary view state is missing or misaligned.
    n = old_means.shape[0]
    if (vm_means is None or vm_covs is None
            or vm_means.shape[0] < n or vm_covs.shape[0] < n
            or vm_means.shape[1:] != (2, old_means.shape[1])
            or vm_covs.shape[1:] != (2, old_means.shape[1], old_means.shape[1])):
        return (old_means.unsqueeze(1).expand(-1, 2, -1).clone(),
                old_covs.unsqueeze(1).expand(-1, 2, -1, -1).clone())
    return vm_means[:n].detach().clone(), vm_covs[:n].detach().clone()

function build_view_precisions(view_covs, shrink_fn, sym_fn, norm_fn, normalize):
    # view_covs [C, 2, S, S] -> precisions [C, 2, S, S]
    C, V, S, _ = view_covs.shape
    flat = view_covs.reshape(C * V, S, S)
    processed = []
    for i in range(flat.shape[0]):
        c = sym_fn(shrink_fn(flat[i], 3))
        processed.append(c)
    proc = torch.stack(processed, 0)
    if normalize:
        proc = norm_fn(proc)                      # Appr.norm_cov on [N,S,S]
    prec = torch.linalg.inv(proc)
    require torch.isfinite(prec).all()
    return prec.reshape(C, V, S, S)

function parent_single_view_dist(z, means, precs, normalize):
    if normalize:
        diff = normalize(z).unsqueeze(1) - normalize(means).unsqueeze(0)
    else:
        diff = z.unsqueeze(1) - means.unsqueeze(0)
    res = diff.unsqueeze(2) @ precs.unsqueeze(0)
    res = res @ diff.unsqueeze(3)
    return res.squeeze(2).squeeze(2)

function two_view_mixture_dist(z_pos, z_neg, view_means, view_prec, normalize):
    # view_means [C, 2, S], view_prec [C, 2, S, S]
    m0 = view_means[:, 0, :]; m1 = view_means[:, 1, :]
    p0 = view_prec[:, 0, :, :]; p1 = view_prec[:, 1, :, :]
    d0 = parent_single_view_dist(z_pos, m0, p0, normalize)
    d1 = parent_single_view_dist(z_neg, m1, p1, normalize)
    return 0.5 * (d0 + d1), (d0, d1)

function view_shift_stats(view_means, normalize=True):
    if view_means is None or numel == 0: return zeros
    a = view_means[:, 0, :].float(); b = view_means[:, 1, :].float()
    if normalize: a = normalize(a); b = normalize(b)
    shift = (b - a).norm(dim=-1)
    return {"vmmp_classes": int(C),
            "vmmp_view_shift_mean": float(shift.mean()),
            "vmmp_view_shift_max": float(shift.max())}

function decision_change_stats(ref_dist, new_dist):
    changed = (argmin(ref_dist,1) != argmin(new_dist,1)).float().sum()
    return {"changed": float(changed), "changed_frac": float(changed / B)}

function transport_view_moments(old_vm, old_vc, A_g, cloud_fn, shrink_fn,
                                shrink=0.0, diag=False):
    # old_vm [C, 2, S], old_vc [C, 2, S, S]; cloud_fn(mu, cov) -> (X, meta)
    new_vm = empty_like(old_vm); new_vc = empty_like(old_vc)
    for c in range(C):
        for s in range(2):
            X, meta = cloud_fn(old_vm[c, s], old_vc[c, s])
            Y = A_g(X)
            Y = Y.detach().float()
            require torch.isfinite(Y).all()
            mu_new = Y.mean(0)
            cov_raw_new = torch.cov(Y.t())
            cov_new = shrink_fn(cov_raw_new, shrink)
            if diag:
                cov_new = torch.diag(torch.diag(cov_new))
            new_vm[c, s] = mu_new
            new_vc[c, s] = cov_new
    return new_vm, new_vc
```

`transport_view_moments` performs no RNG draws; `cloud_fn` is
`_pgq.cloud_from_gaussian` in H6-AR (QMC-GC deterministic design). All view
transport is executed inside `torch.no_grad()`.

## 2. Config and wiring

```
# h6_invariant_ops.py, appended after the C074 field:
class H6InvariantConfig:
    ...
    use_two_view_flip_consistent_readout: bool = False       # existing C074
    use_two_view_mixture_prototypes: bool = False            # C076 (append-last)

# glia61/config.py, only inside the "H6-AR" table entry:
"H6-AR": dict(..., use_two_view_flip_consistent_readout=True,
              use_two_view_mixture_prototypes=True)
```

Candidate B keeps the inherited TTFC flag in the H6-AR table (it remains the
fallback path if auxiliary view state is absent) but the VMMP branch comes
first in `bicyc.Appr.eval`, so the effective canonical readout for every
H6-AR evaluation is the view-matched mixture readout.

## 3. `bicyc.Appr.create_distributions` hook

```
def create_distributions(self, t, trn_loader, val_loader, num_classes_in_t):
    _hooks = getattr(self, "_h6_hooks", None)
    _cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
    _vmmp_on = h6_c076_vmmp.flag_enabled(_cfg)
    _old_n = int(self.means.shape[0]) if getattr(self, "means", None) is not None else 0
    if _vmmp_on:
        _vm_new_means = []; _vm_new_covs = []

    for c in range(num_classes_in_t):
        # ... parent feature loop unchanged; while filling class_features,
        #     also append batch feats and feats_flip to per-class lists:
        #     F0_parts.append(feats); F1_parts.append(feats_flip)
        # ... parent mu/cov/cov_raw computation unchanged ...
        if _vmmp_on:
            _vm, _vc, _vcr = h6_c076_vmmp.compute_view_moments(
                torch.cat(F0_parts, 0), torch.cat(F1_parts, 0),
                self.shrink_cov, self.shrink,
                diag=(self.adaptation_strategy == "diag"))
            _vm_new_means.append(_vm); _vm_new_covs.append(_vc)
        # parent writes new_means[c], new_covs[c], new_covs_raw[c] unchanged

    # parent appends self.means/covs/covs_raw unchanged
    if _vmmp_on:
        _nm = torch.stack(_vm_new_means, 0)   # [n_new, 2, S]
        _nc = torch.stack(_vm_new_covs, 0)    # [n_new, 2, S, S]
        _em = getattr(self, "_vmmp_means", None)
        _ec = getattr(self, "_vmmp_covs", None)
        if (_em is None or _ec is None or _em.shape[0] != _old_n
                or _ec.shape[0] != _old_n):
            if _old_n > 0:
                _em = self.means[:_old_n].unsqueeze(1).expand(-1, 2, -1).clone()
                _ec = self.covs[:_old_n].unsqueeze(1).expand(-1, 2, -1, -1).clone()
            else:
                _em, _ec = None, None
        self._vmmp_means, self._vmmp_covs = h6_c076_vmmp.append_view_state(
            _em, _ec, _nm, _nc)
```

Parent pooled state and pooled arithmetic are unchanged; `F0_parts`/`F1_parts`
are only collected when `_vmmp_on`.

## 4. `bicyc.Appr.train_loop` precision build

```
    covs = self.covs.clone()
    for i in range(covs.shape[0]):
        covs[i] = self._symmetrize(self.shrink_cov(covs[i], 3))
    if self.is_normalization:
        covs = self.norm_cov(covs)
    self.covs_inverted = torch.linalg.inv(covs)

    _hooks = getattr(self, "_h6_hooks", None)
    _cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
    if (h6_c076_vmmp.flag_enabled(_cfg)
            and getattr(self, "_vmmp_covs", None) is not None
            and self._vmmp_covs.shape[0] == self.means.shape[0]):
        self._vmmp_prec = h6_c076_vmmp.build_view_precisions(
            self._vmmp_covs, self.shrink_cov, self._symmetrize,
            self.norm_cov, self.is_normalization)
    else:
        self._vmmp_prec = None
```

## 5. `bicyc.Appr.eval` bayes branch

```
else:
    _hooks = getattr(self, "_h6_hooks", None)
    _cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
    if (h6_c076_vmmp.flag_enabled(_cfg)
            and getattr(self, "_vmmp_means", None) is not None
            and getattr(self, "_vmmp_prec", None) is not None
            and self._vmmp_means.shape[0] == self.means.shape[0]):
        _z_pos = features
        _z_neg = self.model(torch.flip(images, dims=(3,)))
        dist, (_d_plus, _d_minus) = h6_c076_vmmp.two_view_mixture_dist(
            _z_pos, _z_neg, self._vmmp_means, self._vmmp_prec,
            self.is_normalization)
        try:
            _ref = h6_c076_vmmp.parent_single_view_dist(
                _z_pos, self.means, self.covs_inverted, self.is_normalization)
            _nb = int(_z_pos.shape[0])
            self._vmmp_eval_queries = float(getattr(self, "_vmmp_eval_queries", 0.0)) + _nb
            self._vmmp_eval_changed = float(getattr(self, "_vmmp_eval_changed", 0.0)) + float(
                (torch.argmin(_ref, 1) != torch.argmin(dist, 1)).float().sum())
            self._vmmp_eval_view_disagree = float(getattr(self, "_vmmp_eval_view_disagree", 0.0)) + float(
                (torch.argmin(_d_plus, 1) != torch.argmin(_d_minus, 1)).float().sum())
        except Exception:
            pass
    elif h6_c074_ttfc.flag_enabled(_cfg):
        # existing C074 TTFC branch unchanged
        ...
    else:
        # existing parent single-view branch unchanged
        ...
    tag_preds = torch.argmin(dist, dim=1)
    taw_preds = torch.argmin(dist[:, offset: offset + self.classes_in_tasks[t]], dim=1) + offset
```

If VMMP state is absent (e.g., a non-H6-AR or pre-birth call), the branch
falls through to the existing TTFC/parent path; H6-AR with the flag on always
builds view state at task 0 before evaluation.

## 6. `bicyc_lebt` boundary view transport

In both `_adapt_unrouted_quadrature` (pre-onset, adapter is plain MLP) and
`_adapt_routed` (LEBT-active, `A_g = ctl.wrap(adapter, "A")`):

```
    # after old_means / old_covs snapshot:
    _hooks = getattr(self, "_h6_hooks", None)
    _cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
    _vmmp_on = h6_c076_vmmp.flag_enabled(_cfg)
    _old_vm = _old_vc = None
    if _vmmp_on:
        _old_vm, _old_vc = h6_c076_vmmp.snapshot_old_views(
            old_means, old_covs,
            getattr(self, "_vmmp_means", None),
            getattr(self, "_vmmp_covs", None))

    # ... parent adapter training loop and parent old-class QMC moment loop
    #     (which writes self.means[:old_n], self.covs[:old_n]) unchanged ...

    if _vmmp_on and _old_vm is not None and _pgq is not None:
        with torch.no_grad():
            _new_vm, _new_vc = h6_c076_vmmp.transport_view_moments(
                _old_vm, _old_vc, A_g, _pgq.cloud_from_gaussian,
                self.shrink_cov, self.shrink,
                diag=(self.adaptation_strategy == "diag"))
        self._vmmp_means[:old_n] = _new_vm
        self._vmmp_covs[:old_n] = _new_vc
```

`old_n` is the number of old classes (`old_means.shape[0]`); newborn classes
are appended later by `create_distributions`. In `_adapt_routed`, insert the
snapshot before the adapter training loop and the view write at the end of
the existing `with torch.no_grad():` block after the parent class loop. In
`_adapt_unrouted_quadrature`, insert analogously around its class loop.

## 7. Telemetry (`bicyc_lebt_apg.post_train_process`)

```
    _hooks = getattr(self, "_h6_hooks", None)
    _cfg = getattr(_hooks, "cfg", None) if _hooks is not None else None
    if h6_c076_vmmp.flag_enabled(_cfg):
        _q = float(getattr(self, "_vmmp_eval_queries", 0.0))
        _ch = float(getattr(self, "_vmmp_eval_changed", 0.0))
        _dis = float(getattr(self, "_vmmp_eval_view_disagree", 0.0))
        _dq = max(0.0, _q - float(getattr(self, "_vmmp_reported_queries", 0.0)))
        _dch = max(0.0, _ch - float(getattr(self, "_vmmp_reported_changed", 0.0)))
        _ddis = max(0.0, _dis - float(getattr(self, "_vmmp_reported_disagree", 0.0)))
        self._vmmp_reported_queries = _q
        self._vmmp_reported_changed = _ch
        self._vmmp_reported_disagree = _dis
        _st = h6_c076_vmmp.view_shift_stats(
            getattr(self, "_vmmp_means", None), self.is_normalization)
        _rec = {
            "event": "h6_c076_vmmp", "phase": "task_end", "task": int(t),
            "vmmp_active": 1,
            "vmmp_queries_delta": _dq,
            "vmmp_changed_delta": _dch,
            "vmmp_changed_frac_delta": (_dch / _dq) if _dq > 0 else 0.0,
            "vmmp_view_disagree_delta": _ddis,
            "vmmp_view_disagree_frac_delta": (_ddis / _dq) if _dq > 0 else 0.0,
            "vmmp_view_shift_mean": _st["vmmp_view_shift_mean"],
            "vmmp_view_shift_max": _st["vmmp_view_shift_max"],
            "vmmp_classes": _st["vmmp_classes"],
        }
        self._apg_emit(_rec)
        print(f"[c076-vmmp] task {int(t)} changed_frac={_rec['vmmp_changed_frac_delta']:.4g} "
              f"view_shift={_st['vmmp_view_shift_mean']:.4g}", flush=True)
```

## 8. Failure handling

- If the view state is missing at `eval`, fall back to the existing
  TTFC/parent branch (never crash evaluation).
- If `_pgq` is missing in a non-H6-AR path, view transport is skipped and the
  flag path is inert; H6-AR always constructs `_pgq` (`QuadratureState`).
- Helper functions raise on malformed shapes, non-finite values or missing
  precision entries; no silent partial update.
- `create_distributions` only appends after the parent pooled write; if view
  state is misaligned with `_old_n`, it is re-initialized from the pooled
  state so the ordering invariant `view_state[c] <-> self.means[c]` holds.
