# C140 VGR — statement-level pseudocode

All arithmetic in float32; held-out passes under `torch.no_grad()`.
Flag: `H6InvariantConfig.use_val_gated_refit_early_stop` on `H6-AR` only;
`GLIA_H6_VGR=0` disables at runtime. Flag off -> the parent refit loop runs
unchanged (no gate, no held-out pass).

Constants: `MIN_EPOCHS = 3`, `PATIENCE = 2`, `GAP_TOL = 0.05`, `REL_TOL = 1e-3`.

## 0. Deterministic, RNG-free held-out batches

```
function make_static_batches(dataset, batch_size=256, max_items=None):
    n = len(dataset)
    idx = list(range(n))
    if max_items is not None and n > max_items:
        stride = max(1, n // max_items)
        idx = list(range(0, n, stride))[:max_items]
    batches = []
    for i in range(0, len(idx), batch_size):
        chunk = idx[i : i + batch_size]
        items = [ dataset[j][0] if dataset[j] is (image,label) else dataset[j]
                  for j in chunk ]
        batches.append(stack(items, dim=0))
    return batches
    # direct indexing only: no DataLoader iterator (which draws a worker base
    # seed from the global RNG even with num_workers=0), deterministic val
    # transform (CenterCrop + ToTensor + Normalize).
```

## 1. Pair MSE of the deployed map on fixed batches

```
function pair_mse(map_fn, old_model, model, batches, device):
    total = 0.0 ; n = 0
    for batch in batches:
        images = batch[0] if tuple else batch
        images = images.to(device)
        z_old  = old_model(images).detach().float()
        z_new  = model(images).detach().float()
        pred   = map_fn(z_old).detach().float()
        total += ((pred - z_new)^2).sum()
        n     += z_new.numel()
    return total / max(n, 1)
```

`map_fn` is the *deployed* boundary map: `adapter` in
`_adapt_unrouted_quadrature`, `A_g = ctl.wrap(adapter, "A")` in
`_adapt_routed`, so the measured error is the error of the object that will
push the stored old Gaussians.

## 2. Gate state and per-epoch observation

```
class RefitGate:
    init(adapter, map_fn, old_model, model, val_batches, device, total_epochs, task):
        best_val = +inf ; best_epoch = -1 ; best_state = None
        bad = 0 ; stopped = False ; epochs_run = 0 ; history = []

    snapshot():
        return {k: v.detach().clone() for k, v in adapter.state_dict().items()}

    observe(epoch, train_mse):
        epochs_run = epoch + 1
        V = pair_mse(map_fn, old_model, model, val_batches, device)
        L = train_mse                      # epoch mean of loss_cur (pre-update)
        gap = (V - L) / max(V, eps) if finite else 0
        if V < best_val * (1 - REL_TOL) or best_epoch < 0:
            best_val = V ; best_epoch = epoch
            best_state = snapshot() ; bad = 0
        else:
            bad += 1
        stop = False
        if (not stopped
            and (epoch + 1) < total_epochs
            and (epoch + 1) >= MIN_EPOCHS
            and bad >= PATIENCE
            and gap > GAP_TOL
            and best_state is not None):
            stopped = True ; stop = True
            try: adapter.load_state_dict(best_state, strict=True)
            except: stopped = False ; stop = False
        history.append({epoch, V, L, gap, best_val, best_epoch, bad, stop})
        return {stop: stop, ...}

    stats():
        { vgr_active: 1, vgr_total_epochs, vgr_epochs_run, vgr_stopped_early,
          vgr_best_epoch, vgr_best_val_mse, vgr_final_val_mse,
          vgr_final_train_mse, vgr_gap_last, vgr_gap_max,
          vgr_val_evals, vgr_val_batches, vgr_applied }
```

## 3. Wiring in both refit loops (`bicyc_lebt.Appr`)

`_adapt_unrouted_quadrature` (map = `adapter`) and `_adapt_routed`
(map = `A_g`):

```
    # after: optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
    # (routed path: after A_g = ctl.wrap(adapter, "A"))
    if VGR_ENABLED(self._h6_hooks.cfg):
        try:
            gate = RefitGate(adapter, map_fn, self.old_model, self.model,
                             make_static_batches(val_loader.dataset),
                             self.device, self.nepochs // 2, task=int(t))
        except Exception:
            gate = None

    for epoch in range(self.nepochs // 2):
        adapter.train()
        tr_sum = 0.0 ; tr_n = 0
        for (images, targets) in trn_loader:
            ... existing refit batch: z_new, z_old, map(z_old), loss_cur, loss ...
            if gate is not None:
                tr_sum += float(loss_cur.detach()) * images.size(0)
                tr_n   += images.size(0)
            ... existing backward / clip / optimizer.step() ...
        lr_scheduler.step()
        if gate is not None:
            try:
                rec = gate.observe(epoch, tr_sum / max(tr_n, 1))
            except Exception:
                rec = {"stop": False}
            if rec["stop"]:
                break                      # best held-out state already restored
        ... existing per-epoch bookkeeping / print ...
    if gate is not None:
        emit(h6_c140_vgr record from gate.stats(), task=int(t), phase=...)
```

## 4. Telemetry record

```
{"event": "h6_c140_vgr", "phase": "refit_routed" | "refit_unrouted",
 "task": int(t), "vgr_active", "vgr_total_epochs", "vgr_epochs_run",
 "vgr_stopped_early", "vgr_best_epoch", "vgr_best_val_mse",
 "vgr_final_val_mse", "vgr_final_train_mse", "vgr_gap_last",
 "vgr_gap_max", "vgr_val_evals", "vgr_val_batches", "vgr_applied"}
```

`diag_counts` keeps the maximum of every numeric field of `h6_*` records per
cell. At 10ep `vgr_total_epochs = 5`, the stop condition
`epoch + 1 < total_epochs` can never hold together with `bad >= 2`
(earliest possible stop is the last epoch), so `vgr_stopped_early = 0` and
the deployed adapter equals the parent by construction; at 200ep
`vgr_total_epochs = 100` and the gate can fire once the held-out pair MSE
stops improving while a positive generalisation gap exists.
