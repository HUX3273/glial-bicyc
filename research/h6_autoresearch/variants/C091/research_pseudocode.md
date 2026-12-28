# C091 — FSOR: statement-level pseudocode

State-side change inside `LEBTController.build()`; the training losses, APG
operator, transport write and readout are untouched.

## 0. Parent context (unchanged, for reference)

```
# lebt_controller.LEBTController.build(t, appr, trn_loader), parent (H6-AR active path)
Sig    = appr.covs_raw[:n_old].mean(0); Sig_n = Sig / sum(diag(Sig))
U_old  = build_full_discriminative_basis(centres, grad_z=None)   # S x S orthonormal
#   energy = zeros(S); energy[:k_eff] = soft_mask_weights; energy /= energy.sum()
#   k_eff  = clip(round(PR), min_rank=2, max_rank=12)   -> e_old == 0 outside top-k_eff
Z      = collect current-task features (n_collect=512)
U_new  = _hypergraph_basis(Z, k_act=8)                            # S x S orthonormal
v_old  = diag(U_old^T C_slow U_old).clamp_min(0)                  # slow-Ca energy (all S modes)
v_new  = diag(U_new^T C_slow U_new).clamp_min(0)
e_cur_old = var(Zc @ U_old, 0); e_cur_old /= e_cur_old.sum()
e_cur_new = var(Zc @ U_new, 0); e_cur_new /= e_cur_new.sum()
ca_old = _consolidation(v_old / v_old.sum(), width=ca_width)
ca_new = _consolidation(v_new / v_new.sum(), width=ca_width)

ov_old = _overlap(e_cur_old, e_old, width=ov_width)               # <-- saturated to 1 on >=52 modes
ov_new = _overlap(e_cur_new, v_new / v_new.sum(), width=ov_width) # A-side already full-support
core   = ca_old * (1 - ov_old);  bridge = ca_old * ov_old
M_D    = floor_D + (1 - floor_D) * core + bridge_D * bridge
P_D    = (U_old * M_D) @ U_old.T
```

## 1. FSOR branch (flag on)

```
# _fsor_cfg = getattr(getattr(appr, "_h6_hooks", None), "cfg", None)
_fsor_on = bool(getattr(_fsor_cfg, "use_full_support_overlap_ref", False))

_ov_ref_old = e_old                       # parent reference (default)
self._c091_fsor_stats = None
if _fsor_on:
    v_ref    = v_old / v_old.sum().clamp_min(1e-8)      # full-support slow-Ca share
    ov_before = _overlap(e_cur_old, e_old,  width=ov_width)
    ov_after  = _overlap(e_cur_old, v_ref, width=ov_width)
    core_b   = ca_old * (1 - ov_before); bridge_b = ca_old * ov_before
    core_a   = ca_old * (1 - ov_after);  bridge_a = ca_old * ov_after
    md_b = floor_D + (1 - floor_D) * core_b + bridge_D * bridge_b
    md_a = floor_D + (1 - floor_D) * core_a + bridge_D * bridge_a
    self._c091_fsor_stats = {
        "c091_fsor_active": 1.0,
        "c091_ov_ref_saturated_frac": mean(e_old <= 1e-12),
        "c091_ov_before_mean": mean(ov_before),
        "c091_ov_after_mean":  mean(ov_after),
        "c091_ov_changed_frac": mean(|ov_after - ov_before| > 1e-6),
        "c091_core_mass_before":  sum(core_b),
        "c091_core_mass_after":   sum(core_a),
        "c091_bridge_mass_before": sum(bridge_b),
        "c091_bridge_mass_after":  sum(bridge_a),
        "c091_md_mean_before": mean(md_b),
        "c091_md_mean_after":  mean(md_a),
        "c091_md_delta_mean":  mean(md_a - md_b),
        "c091_md_delta_max":   max(md_a - md_b),
    }
    _ov_ref_old = v_ref

ov_old = _overlap(e_cur_old, _ov_ref_old, width=ov_width)   # downstream identical to parent
```

## 2. Telemetry emission (bicyc_lebt_apg.Appr.pre_train_process)

```
super().pre_train_process(t, trn_loader)      # -> LEBTController.build() fills _c091_fsor_stats
_ctl = getattr(self, "_lebt", None)
_st  = getattr(_ctl, "_c091_fsor_stats", None) if _ctl is not None else None
if _st:
    self._apg_emit({"event": "h6_c091_fsor", "phase": "boundary", "task": int(t), **_st})
```

## 3. Invariant checks (unit tests)

```
sigmoid(x) > 1 - 1e-6  for x >= 20      # => ov_old == 1 on e_old == 0 modes
md_a - md_b == (1 - floor_D - bridge_D) * ca_old * (ov_before - ov_after)   # exact
```
