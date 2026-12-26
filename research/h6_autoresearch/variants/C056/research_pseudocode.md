# C056 CCFG — Statement-Level Pseudocode

```
# ---------- src/approach/h6_c056_ccfg.py ----------

function ccfg_enabled(cfg):
    return cfg is not None and bool(getattr(cfg, "use_cycle_closed_feature_grad", False))

function cycle_residual(z_new, z_old_hat, A_g, close_inner):
    if close_inner:
        r = A_g(z_old_hat) - z_new.detach()        # inner D_g(z_new) stays attached
    else:
        r = A_g(z_old_hat.detach()) - z_new.detach()  # parent graph
    return r

function new_space_cycle_loss(z_new, z_old_hat, A_g, U_new, W_cyc_new, close_inner=True):
    r = cycle_residual(z_new, z_old_hat, A_g, close_inner)
    return (((r @ U_new) ** 2) * W_cyc_new).mean()

function cycle_relative_residual(r, z_new, eps=1e-12):
    return float(r.detach().norm()) / (float(z_new.detach().norm()) + eps)

# ---------- src/approach/bicyc_lebt.py :: _distill_routed ----------

# existing forward maps:
D_g = ctl.wrap(distiller, "D")
A_g = ctl.wrap(adapter, "A")
z_old_hat = D_g(z_new)                 # line 1052 (unchanged)
z_new_hat = A_g(z_old)                 # line 1053 (unchanged)

# ... existing L_new2old / L_old2new / TCTC logic unchanged ...

# --- C056: new-space cycle residual / loss ---
_ccfg_on = ccfg_enabled(getattr(self, "_h6_cfg", None))
if _ccfg_on:
    r_new = A_g(z_old_hat) - z_new.detach()          # closed inner map
else:
    r_new = A_g(z_old_hat.detach()) - z_new.detach() # parent path
r_old = D_g(z_new_hat.detach()) - z_old.detach()     # unchanged
L_cycle_new = (((r_new @ ctl.U_new) ** 2) * ctl.W_cyc_new).mean()

if _ccfg_on:
    # per-task stats lifecycle
    _task_now = int(t)
    _prev_task = getattr(self, "_c056_last_task", None)
    if _prev_task is not None and _prev_task != _task_now:
        _st_prev = getattr(self, "_c056_stats", None)
        if _st_prev is not None and _st_prev["calls"] > 0:
            self._apg_emit({
                "event": "c056_ccfg", "phase": "task_end", "task": int(_prev_task),
                "closed": 1, "calls": int(_st_prev["calls"]),
                "cycle_loss_mean": _st_prev["cycle_loss_sum"] / _st_prev["calls"],
                "probes": int(_st_prev["probes"]),
                "round_trip_rel_err_mean": _st_prev["rel_res_sum"] / max(_st_prev["probes"], 1),
                "cycle_feat_grad_norm_mean": _st_prev["feat_grad_sum"] / max(_st_prev["probes"], 1),
            })
        self._c056_stats = None
    if _prev_task != _task_now:
        self._c056_last_task = _task_now
    _st = getattr(self, "_c056_stats", None)
    if _st is None:
        _st = {"calls": 0, "cycle_loss_sum": 0.0, "probes": 0,
               "rel_res_sum": 0.0, "feat_grad_sum": 0.0}
        self._c056_stats = _st
    _st["calls"] += 1
    _st["cycle_loss_sum"] += float(L_cycle_new.detach())

    # once per epoch, exact closed backbone cycle-gradient probe
    if z_new.requires_grad:
        _ep = int(getattr(self, "_apg_epoch", 0))
        if getattr(self, "_c056_probe_epoch", -1) != _ep:
            self._c056_probe_epoch = _ep
            try:
                _gz = torch.autograd.grad(L_cycle_new, z_new,
                                          retain_graph=True, allow_unused=True)[0]
                _gn = float(_gz.norm()) if _gz is not None else 0.0
                _rel = cycle_relative_residual(r_new, z_new)
                _st["probes"] += 1
                _st["rel_res_sum"] += _rel
                _st["feat_grad_sum"] += _gn
                self._apg_emit({
                    "event": "c056_ccfg_probe", "phase": "train", "task": _task_now,
                    "epoch": _ep, "closed": 1,
                    "cycle_loss": float(L_cycle_new.detach()),
                    "round_trip_rel_err": _rel,
                    "cycle_feat_grad_norm": _gn,
                })
            except Exception:
                pass

# ... existing kd assembly unchanged:
# kd = lam_bi * (L_new2old + L_old2new)
#      + self.lambda_cycle * (L_cycle_new + L_cycle_old)
#      + self.lambda_pair * L_pair
# ctl.log_cycle(r_new, r_old)  # @torch.no_grad(), unchanged

# ---------- untouched paths ----------
# bicyc.py distill_bidirectional (pre-LEBT), L_new2old, L_old2new, L_cycle_old, L_pair,
# LEBT masks/P_A/P_D, QMC-GC transport/moment writes, adapter fit, loss_ac, readout state,
# eval: no changes.
```
