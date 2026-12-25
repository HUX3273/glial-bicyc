# C045 — Research Pseudocode (statement-level, directly translatable to code)

Notation: `x` is the batch feature tensor `z_new` of shape `[B, S]` with
`x.requires_grad == True` in the training path; `net` is the `distiller` MLP;
`P` is `LEBTController.P_D` (symmetric PSD buffer, eigenvalues in [0.15, 1.0]).

```text
# ---------------------------------------------------------------- operator
function BYPASS_DETACHED_RESIDUAL_MAP(net_out: [B,S], x: [B,S], P: [S,S]) -> [B,S]:
    assert net_out.shape == x.shape
    assert P.shape == [S,S]
    assert is_finite(net_out) and is_finite(x) and is_finite(P)
    x_det := x.detach()                       # stop-gradient on the bypass term
    return x_det + (net_out - x_det) @ P
    # forward: identical to x + (net_out - x) @ P
    # grad wrt x: J_net(x) @ P          (no (I - P) term)
    # grad wrt net parameters: grad_net(net(x)) @ P  (identical to parent)

# ---------------------------------------------------------------- config
function C045_BD_ENABLED(self, ctl):
    cfg := self._h6_cfg
    if cfg is None:
        cfg := getattr(self._h6_hooks, "cfg", None)
    flag := bool(getattr(cfg, "use_bypass_detached_d_transport", False))
    return flag AND (ctl.P_D is not None) AND torch.is_grad_enabled()

function C045_D_TRANSPORT_MAP(self, ctl, D_g, distiller, z_new) -> (tensor, bool):
    if NOT (C045_BD_ENABLED(self, ctl) AND z_new.requires_grad):
        return D_g(z_new), False              # exact parent path, zero overhead
    P := ctl.P_D.detach().to(device=z_new.device, dtype=z_new.dtype)
    d_out := distiller(z_new)                 # one forward pass of the same MLP
    z_old_hat := BYPASS_DETACHED_RESIDUAL_MAP(d_out, z_new, P)
    return z_old_hat, True

# ---------------------------------------------------------------- telemetry
function C045_RECORD_BD_BATCH(self, z_old_hat, z_old, P_D):
    e := (z_old_hat.detach() - z_old.detach())            # [B,S] residual
    eye := torch.eye(P_D.shape[0], device=P_D.device, dtype=P_D.dtype)
    i_minus_p := eye - P_D                               # [S,S]
    scale := 2.0 / e.numel()
    g_removed := (e @ i_minus_p.t()) * scale             # exact removed term
    st := self._c045_bds_task_acc                         # created if None
    st.batches   += 1
    st.mse_sum   += mean(e^2)
    st.removed_gnorm_sum += norm(g_removed)               # sum of batch norms
    st.removed_gnorm_max  = max(st.removed_gnorm_max, norm(g_removed))
    st.resid_rms_sum     += rms(e)

function C045_FLUSH_BD_TELEMETRY(self, t):
    st := self._c045_bds_task_acc
    if st is None OR st.batches <= 0: return
    n := float(st.batches)
    record := {
        "event": "c045_bds_new2old_bypass_detach",
        "task": int(t), "active": 1,
        "batches": int(st.batches),
        "mse_mean": st.mse_sum / n,
        "removed_bypass_grad_norm_mean": st.removed_gnorm_sum / n,
        "removed_bypass_grad_norm_max":  st.removed_gnorm_max,
        "residual_rms_mean": st.resid_rms_sum / n,
    }
    self._apg_emit(record)                                 # -> apg_s<seed>.jsonl
    print("[c045-bds] task", int(t), record_summary)
    self._c045_bds_task_acc := None                        # reset per task

function POST_TRAIN_PROCESS(self, t, trn_loader):
    super().post_train_process(t, trn_loader)             # parent hooks first
    C045_FLUSH_BD_TELEMETRY(self, int(t))

# ---------------------------------------------------------------- integration
in function _DISTILL_ROUTED(t, base_loss, features, distiller, adapter, images):
    D_g := ctl.wrap(distiller, "D")
    A_g := ctl.wrap(adapter,  "A")
    z_old_hat, bds_active := C045_D_TRANSPORT_MAP(ctl, D_g, distiller, z_new)
    if bds_active:
        C045_RECORD_BD_BATCH(self, z_old_hat, z_old, ctl.P_D)
    z_new_hat := A_g(z_old)
    ... (all downstream uses of z_old_hat are unchanged;
         forward values of z_old_hat are identical to the parent)
    L_new2old := MSE(z_old_hat, z_old)      # gradient wrt z_new now J_D@P_D only
    ...
```

Execution order per task:
1. `pre_train_process` / `train_backbone` / `adapt_distributions`: unchanged.
2. Every training batch of the routed tasks (`t >= GLIA_LEBT_START_TASK`):
   `z_old_hat` computed by `_c045_d_transport_map`; bypass-detach graph when
   the flag is on; per-batch telemetry accumulated.
3. `post_train_process`: parent hooks run on the untouched graph; then one
   summary record emitted per task.

State lifetime: `self._c045_bds_task_acc` is per-task scratch, cleared after
flush. No new persistent state, no parameters, no buffers, no distributed
state; the flag only routes which forward graph is used.
