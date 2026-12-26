# C059 PGST — Statement-Level Pseudocode

Engineering role converts this line-by-line into `src/approach/h6_c059_pgst.py` and the four
hook regions of `src/approach/bicyc_lebt.py`. No step is omitted.

## 1. Pure module `src/approach/h6_c059_pgst.py`

Constants:
```
SHAPE_WEIGHT_DEFAULT = 2.0
MIN_ENERGY = 1e-8
```

`pgst_enabled(cfg, variant=None) -> bool`:
```
if variant is None: variant = os.environ.get("GLIA_H6_VARIANT", "legacy")
variant = strip(str(variant))
if variant != "H6-AR" or cfg is None: return False
return bool(getattr(cfg, "use_prototype_gram_shape_transport", False))
```
Note: `_h6_cfg` already belongs to the candidate's variant; checking `GLIA_H6_VARIANT == "H6-AR"`
adds a fail-safe so a mismatched env/cfg pairing can never activate PGST on another arm.

`pgst_weight(cfg) -> float`:
```
raw = SHAPE_WEIGHT_DEFAULT if cfg is None else getattr(cfg, "prototype_gram_shape_weight", 2.0)
try w = float(raw) except (TypeError, ValueError): return 0.0
if not math.isfinite(w) or w <= 0.0: return 0.0
return w
```

`gram_normalize(X)` (2-D tensor `[n, S]`):
```
assert X.ndim == 2 else raise ValueError
Xf = X.float()
Xc = Xf - mean_over_dim0(Xf, keepdim=True)
G = Xc @ Xc.T
energy = clamp_min(sum(Xc * Xc), MIN_ENERGY)
return G / energy
```

`build_pgst_context(cfg, old_means, variant=None, weight=None)`:
```
if not pgst_enabled(cfg, variant): return None
if old_means is None: return None
w = float(weight) if weight is not None else pgst_weight(cfg)
if (not isfinite(w)) or w <= 0.0: return None
M = clone_float_detach(old_means)
if M.ndim != 2 or M.shape[0] < 2 or (not all finite(M)): return None
G_ref = detach(gram_normalize(M))
denom = float(sum(G_ref * G_ref))
if (not isfinite(denom)) or denom <= 1e-12: return None
return dict(
  M=M, gram_ref=G_ref, denom=denom, weight=w,
  calls=0, steps=0, warm_loss=0.0,
  loss_acc=zeros_scalar_on(M.device), loss_last=zeros_scalar_on(M.device),
  first_grad_norm=0.0, param_list=[], param_init=[]
)
```

`pgst_raw_loss(map_fn, ctx)` (differentiable w.r.t. `map_fn` parameters):
```
Y = map_fn(ctx.M)                  # forward of exact deployed map on stored old means
Yf = Y.float()
Yc = Yf - mean_over_dim0(Yf, keepdim=True)
E_Y = clamp_min(sum(Yc * Yc), MIN_ENERGY)
G = (Yc @ Yc.T) / E_Y
return sum((G - ctx.gram_ref) ** 2) / ctx.denom
```

`snapshot_params(params)`:
```
return [clone(p.detach()) for p in params]
```

`pgst_add_loss(loss, map_fn, ctx)`:
```
l = pgst_raw_loss(map_fn, ctx)
if ctx.calls == 0 and ctx.param_list is non-empty:
    try:
        grads = autograd.grad(l * ctx.weight, ctx.param_list, retain_graph=True, allow_unused=True)
        sq = sum(float(sum(g.detach().float() ** 2)) for g in grads if g is not None)
        ctx.first_grad_norm = sqrt(max(0.0, sq))
    except Exception:
        ctx.first_grad_norm = 0.0
ctx.calls = ctx.calls + 1
ctx.loss_acc = ctx.loss_acc + detach_float(l)
ctx.loss_last = detach_float(l)
return loss + (l * ctx.weight).to(dtype=loss.dtype)
```
`loss.backward()` is then executed once by the parent loop on the combined `loss`.

`pgst_finalize(map_fn, adapter, ctx)`:
```
under torch.no_grad():
    Y = detach_float(map_fn(ctx.M))
    M = ctx.M
    Yc = Y - mean_over_dim0(Y, keepdim=True)
    G = (Yc @ Yc.T) / clamp_min(sum(Yc * Yc), MIN_ENERGY)
    final_loss = float(sum((G - ctx.gram_ref) ** 2) / ctx.denom)
    centroid_shift = float(norm(mean0(Y) - mean0(M)))
    rel_rms_shift = float(sqrt(mean((Y - M)**2)) / max(sqrt(mean(M**2)), 1e-8))
    p_norm2 = sum(sum(a.float()**2) for a in ctx.param_init)
    d_norm2 = sum(sum((b.detach().float().cpu() - a.float().cpu())**2) for a,b in zip(ctx.param_init, current_params(adapter)))
    param_rel = sqrt(max(0.0, d_norm2)) / max(sqrt(max(0.0, p_norm2)), 1e-12)
return dict of floats:
    shape_loss_warm, shape_loss_mean = loss_acc.item()/max(1, calls),
    shape_loss_last_batch, shape_loss_final_eval = final_loss,
    first_shape_grad_norm, centroid_shift_norm, proto_rel_rms_shift, adapter_rel_param_delta
```

## 2. Hooks in `bicyc_lebt.Appr`

`_c059_start_boundary(self, old_means, map_fn, params_owner)`:
```
ctx = build_pgst_context(getattr(self, "_h6_cfg", None), old_means)  # uses GLIA_H6_VARIANT internally
if ctx is None: return None
was_training = params_owner.training
params_owner.eval()
try:
    with torch.no_grad(): ctx["warm_loss"] = float(pgst_raw_loss(map_fn, ctx).item())
finally:
    params_owner.train(was_training)
plist = [p for p in params_owner.parameters() if p.requires_grad]
ctx["param_list"] = plist
ctx["param_init"] = snapshot_params(plist)
return ctx
```

`_c059_emit_boundary(self, t, ctx, map_fn, params_owner)`:
```
try:
    rec = pgst_finalize(map_fn, params_owner, ctx)
    rec.update(event="c059_pgst", task=int(t), enabled=1, n_old=ctx["M"].shape[0],
               weight=ctx["weight"], calls=int(ctx["calls"]), steps=int(ctx["steps"]),
               pgst_applied=int(ctx["calls"] > 0 and ctx["steps"] > 0))
    self._c059_last_record = rec
    if callable(getattr(self, "_apg_emit", None)): self._apg_emit(rec)
    elif GLIA_DIAG_PATH non-empty: append json line to GLIA_DIAG_PATH
except Exception as exc:
    print("[c059] telemetry skipped:", repr(exc))
```

In `_adapt_unrouted_quadrature(self, t, trn_loader, val_loader)` (parent loop unchanged except additions):
```
after _affine_support = self._h6_affine_support_teacher(trn_loader, old_means):
    _c059_ctx = self._c059_start_boundary(old_means, adapter, adapter)   # map_fn = adapter (unwrapped)

inside batch loop, after affine/loss_ac/margin terms and immediately before loss.backward():
    if _c059_ctx is not None:
        loss = pgst_add_loss(loss, adapter, _c059_ctx)
parent then runs:
    loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    if _c059_ctx is not None: _c059_ctx["steps"] += 1

after lr_scheduler loop ends and adapter.eval():
    if _c059_ctx is not None: self._c059_emit_boundary(t, _c059_ctx, adapter, adapter)
parent then runs its exact QMC map_class loop using `adapter` -> mu_new, cov_new -> self.means, self.covs.
```

In `_adapt_routed(self, t, trn_loader, val_loader)`:
```
immediately after A_g = ctl.wrap(adapter, "A"):
    _c059_ctx = self._c059_start_boundary(old_means, A_g, adapter)        # map_fn = A_g (deployed routed map)

inside batch loop, after MSE/affine/loss_ac/engram/ecafr/margin terms and before loss.backward():
    if _c059_ctx is not None:
        loss = pgst_add_loss(loss, A_g, _c059_ctx)
parent runs loss.backward(), clip_grad_norm_(adapter.parameters(), 1.0), optimizer.step(), and
    if _c059_ctx is not None: _c059_ctx["steps"] += 1

after adapter.eval():
    if _c059_ctx is not None: self._c059_emit_boundary(t, _c059_ctx, A_g, adapter)
parent QMC loop runs `_pgq.map_class(c, old_means[c], old_covs[c], A_g, self.device)` unchanged.
```

## 3. Configuration

- `H6InvariantConfig` in `h6_invariant_ops.py`: add keyword-default fields
  `use_prototype_gram_shape_transport: bool = False` and `prototype_gram_shape_weight: float = 2.0`.
- `candidate_h6_config` in `glia61/config.py`: add `use_prototype_gram_shape_transport=True` only to
  table entry `"H6-AR"`. Do not touch `FROZEN_H6_EFF`, `base` or any other variant entry.
