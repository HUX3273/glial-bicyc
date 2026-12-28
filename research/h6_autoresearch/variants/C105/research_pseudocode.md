# C105 — BRAS pseudocode (statement level)

All tensors are float32; `Z` is collected in `torch.no_grad()` on the model's
device.  Functions named `h6_c105_bras.X` exist in
`src/approach/h6_c105_bras.py`.

```
# ---------------------------------------------------------------------------
# Pure operators (identical formulas to LEBTController.build)
# ---------------------------------------------------------------------------
function hypergraph_basis(Z, k):
    Zc = Z - mean_rows(Z)                       # (B, S)
    a  = abs(Zc)
    idx = topk(a, k, dim=1).indices             # per-sample k most active units
    H  = zeros_like(a); scatter(H, dim=1, idx, gather(a, 1, idx))
    A  = H^T H / B
    d  = sum(A, dim=1).clamp_min(1e-8)
    L  = I - diag(d^-1/2) A diag(d^-1/2)
    evals, U = eigh(L)
    e  = var(Zc U, dim=0)
    order = argsort(e, descending=True)
    return U[:, order], (e[order] / sum(e))

function consolidation(v, cover=0.9, width=0.7):
    s = sort(v, descending=True)
    K = first index with cumsum(s)[K] >= cover, clamped to [1, len(v)-1]
    thr = max(s[K], 1e-10)
    return sigmoid((log(clamp_min(v, 1e-12)) - log(thr)) / width), K

function overlap(e_cur, e_ref, width=1.0):
    return sigmoid((log(clamp_min(e_cur,1e-12)) - log(clamp_min(e_ref,1e-12))) / width)

function new_space_router_terms(U_new, Z, C_slow, floor_A, ca_width, ov_width):
    Zc = Z - mean_rows(Z)
    v_new = clamp_min(diag(U_new^T C_slow U_new), 0)
    v_p   = v_new / max(sum(v_new), 1e-8)
    ca_new, K90 = consolidation(v_p, width=ca_width)
    e_cur = var(Zc U_new, dim=0); e_cur = e_cur / max(sum(e_cur), 1e-8)
    ov_new = overlap(e_cur, v_p, width=ov_width)
    M_A = floor_A + (1 - floor_A) * ca_new
    P_A = (U_new * M_A) @ U_new^T
    W_cyc_new = ca_new / mean(ca_new)  if mean(ca_new) > 1e-6 else ones
    return {v_new, ca_new, K90, e_cur, ov_new, M_A, P_A, W_cyc_new}

function basis_overlap_stats(U_prev, U_new):
    C = U_prev^T U_new
    ov = clamp(mean_over_cols_j(max_over_rows_i C[i,j]^2), 0, 1)
    return {c105_basis_overlap: ov, c105_basis_change: 1 - ov}

function prototype_displacement(adapter, old_means, P_prev, P_new):
    m = old_means[:256].float()
    y = adapter(m)                                   # no_grad, eval MLP
    disp = (y - m) @ (P_new - P_prev)                # A_g^new(x)-A_g^old(x)
    return mean_rows(norm(disp)) / (mean_rows(norm(m)) + 1e-8)

# ---------------------------------------------------------------------------
# Refresh + commit (controller state mutation is the LAST step)
# ---------------------------------------------------------------------------
function refresh_new_space_basis(ctl, Z, adapter, old_means):
    U_prev = ctl.U_new; P_prev = ctl.P_A; C_slow = ctl.C_slow
    if any is None: return None
    if Z is None or Z.ndim != 2 or rows(Z) < 2: return None
    if not isfinite(Z): return None
    if cols(Z) != S or cols(U_prev) != S: return None
    if not (isfinite(C_slow) and isfinite(P_prev)): return None
    U_new, _ = hypergraph_basis(Z, ctl.k_act)
    if not isfinite(U_new): return None
    terms = new_space_router_terms(U_new, Z, C_slow, ctl.floor_A, ctl.ca_width, ctl.ov_width)
    P_new = terms.P_A
    if not isfinite(P_new): return None

    stats = basis_overlap_stats(U_prev, U_new)
    stats.c105_pa_delta_rel = ||P_new - P_prev||_F / (||P_prev||_F + 1e-12)
    stats.c105_trace_ratio  = mean(terms.M_A) / (mean(ctl.M_A) + 1e-12)
    stats.c105_proto_shift  = prototype_displacement(adapter, old_means, P_prev, P_new)
    stats.c105_n_old        = rows(old_means)
    stats.c105_refresh_events = 1

    # ---- commit (after every check) ----
    ctl.U_new = U_new; ctl.ca_new = terms.ca_new; ctl.ov_new = terms.ov_new
    ctl.M_A = terms.M_A; ctl.P_A = P_new; ctl.W_cyc_new = terms.W_cyc_new
    ctl.version += 1
    ctl._wrap_cache = {}
    return stats

# ---------------------------------------------------------------------------
# Hook inside bicyc_lebt.Appr._adapt_routed(t, trn_loader, val_loader)
# (placed after adapter warm-start + affine teacher and BEFORE A_g wrap)
# ---------------------------------------------------------------------------
if flag_enabled(self._h6_hooks.cfg) and ctl is not None and ctl.P_A is not None:
    Z_t = ctl._collect(self, trn_loader)             # model is in eval() mode
    stats = refresh_new_space_basis(ctl, Z_t, adapter=adapter, old_means=old_means)
    if stats is not None:
        self._apg_emit(telemetry_record(stats, t))   # event h6_c105_bras
        print("[c105-bras] task t basis_change=... pa_delta_rel=... proto_shift=...")

A_g = ctl.wrap(adapter, "A")                         # now uses refreshed P_A

# ---- unchanged parent boundary refit and QMC transport ----
optimizer, lr_scheduler = self.get_adapter_optimizer(adapter.parameters())
for epoch in range(nepochs // 2):
    for images, targets in trn_loader:               # parent loop, unchanged
        with no_grad: z_new = model(images); z_old = old_model(images)
        loss = mse(A_g(z_old), z_new) + support_weight * anchor(A_g, old_means)
               + alpha * loss_ac(A_g(z_old), beta)
        loss.backward(); clip_grad_norm_(adapter.parameters(), 1.0); optimizer.step()
    lr_scheduler.step()
for c in range(means.size(0)):                       # parent QMC-GC transport
    samples_new = pgq.map_class(c, old_means[c], old_covs[c], A_g, device)
    means[c] = mean(samples_new, 0); covs_raw[c] = cov(samples_new.T)
    covs[c] = shrink_cov(covs_raw[c], shrink)
```

Flag off: the `if` block is skipped — no `_collect`, no stats, no emission, no
state/version change, so `ctl.wrap(adapter, "A")` and the refit/transport are
the parent arithmetic bit-for-bit.
