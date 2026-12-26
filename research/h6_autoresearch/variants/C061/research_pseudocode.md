# C061 — statement-level pseudocode (Reciprocal LEBT routing basis)

All statements below execute inside the existing `LEBTController.build(t, appr, trn_loader)`
under `@torch.no_grad()`-style detached statistics, exactly where the parent builds the
old/new routing bases. Nothing else in the training loop changes.

```
# ---- 0. parent prefix (unchanged) -----------------------------------------
n_old = appr.means.shape[0]
Sig   = mean_c appr.covs_raw[:n_old][c];  Sig = sym(Sig)
Sig_n = Sig / trace(Sig)
C_slow = Sig_n                     if C_slow is None
         else tau*C_slow + (1-tau)*Sig_n
centres = appr.means[:n_old].detach().float()
U_old, e_old = discriminative_old_basis(centres, covs=appr.covs_raw[:n_old])
        # H6-AR: eigenbasis of S_b = (1/n_old) sum_c (mu_c - mu_bar)(mu_c - mu_bar)^T
        # (the inherited router returns the full 64x64 basis + soft-mask energy)

# ---- 1. new-space structure (parent) --------------------------------------
Z = collect(appr.model, trn_loader, n_collect=512)        # current-task train features
U_hyper, _ = hypergraph_basis(Z, k_act=8)                 # unsupervised co-activation basis

# ---- 2. C061 switch --------------------------------------------------------
cfg = getattr(hooks, "cfg", None)
rrb_on = bool(cfg is not None and cfg.use_reciprocal_routing_basis)

if rrb_on:
    # diagnostic: how far the parent basis is from the consolidated old-space basis
    parent_overlap = mean_i max_j | (U_old^T U_hyper)[i, j] |      # in [0, 1]
    U_new = U_old                       # <-- the single mechanistic change
else:
    parent_overlap = None
    U_new = U_hyper                     # parent arithmetic, bit-identical

# ---- 3. parent suffix (unchanged formulas, now evaluated on U_new) --------
Zc = Z - mean(Z)
v_old = clamp_min(diag(U_old^T C_slow U_old), 0)
v_new = clamp_min(diag(U_new^T C_slow U_new), 0)     # == v_old when rrb_on
e_cur_old = var(Zc @ U_old); e_cur_old /= sum(e_cur_old)
e_cur_new = var(Zc @ U_new); e_cur_new /= sum(e_cur_new)
ca_old, K_old = consolidation(v_old / sum(v_old), cover=0.9, width=0.7)
ca_new, K_new = consolidation(v_new / sum(v_new), cover=0.9, width=0.7)  # == ca_old
ov_old = sigmoid((log(e_cur_old) - log(e_old)) / ov_width)
ov_new = sigmoid((log(e_cur_new) - log(v_new / sum(v_new))) / ov_width)
core = ca_old * (1 - ov_old);  bridge = ca_old * ov_old
M_A = floor_A + (1 - floor_A) * ca_new              # == floor_A + (1-floor_A) ca_old
M_D = floor_D + (1 - floor_D) * core + bridge_D * bridge
P_A = (U_new * M_A) @ U_new^T                       # == U_old diag(M_A) U_old^T
P_D = (U_old * M_D) @ U_old^T                       # unchanged
W_cyc     = ca_old / mean(ca_old)                   # unchanged
W_cyc_new = ca_new / mean(ca_new)                   # == W_cyc when rrb_on

# ---- 4. C061 telemetry (diagnostic only) ----------------------------------
if rrb_on:
    ca_new_minus_ca_old_max = max |ca_new - ca_old|
    pa_expected = floor_A * I + (1 - floor_A) * (U_new * ca_new) @ U_new^T
    pa_minus_reciprocal_max = max |P_A - pa_expected|
else:
    ca_new_minus_ca_old_max = None
    pa_minus_reciprocal_max = None

record = {
    task, n_old, K90_old, K90_new, ca_old_mean, ca_new_mean,
    "c061_reciprocal_basis": rrb_on,
    "c061_reciprocal_applied": rrb_on and parent_overlap is not None,
    "c061_parent_basis_overlap": parent_overlap,
    "c061_ca_new_minus_ca_old_max": ca_new_minus_ca_old_max,
    "c061_pa_minus_reciprocal_max": pa_minus_reciprocal_max,
    ... all parent fields unchanged ...
}
append record to controller.records
copy the five c061_* fields into glial_diag(t) JSONL record
```

Invariants maintained by construction:
* `rrb_on == False` -> every statement equals the parent's (same tensors, same order).
* `rrb_on == True` -> `U_new is U_old`; `ca_new == ca_old` (same operator on identical
  inputs); `M_A >= M_D` entrywise in `U_old` because `M_A - M_D = 0.30 ca_old ov_old >= 0`.
* `P_A` remains symmetric with spectrum in `[floor_A, 1]`.
* No loss, optimizer, readout, APG, transport-state or data-loader statement is touched.
