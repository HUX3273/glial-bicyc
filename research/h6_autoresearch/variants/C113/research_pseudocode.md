# C113 PVQ-FNIR — statement-level pseudocode

Task `evolve_C113_01_0077f7ca` (variant A), base `bcf04104` (= C074 `3e2b5361` +
harness `320acf09`). All statements run in the training device / float32 unless noted.
`cfg` is the active `H6InvariantConfig` (`self._h6_cfg`);
`flag = use_functional_innovation_reinvestment`.

## 1. Module `src/approach/h6_functional_innovation.py` (byte-identical to Brain `bf657daa`)

```
function old_readout_margin_fisher(means, precisions, normalize=True):
    mu = detach(float(means))                      # [C,D]
    P  = detach(float(precisions))                 # [C,D,D]
    if C < 2: return zeros(D,D), {classes:C, trace:0, rank:0}
    if not finite(mu,P): return zeros, {...}
    norms = ||mu||_2 per row; if normalize and any norm <= 1e-12: return zeros, {...}
    P = sym(P)
    u = normalize(mu) if normalize else mu
    scores[c,j] = (u_c - u_j)^T P_j (u_c - u_j); diag = +inf
    j(c) = argmin_j scores[c,j]
    for c in 0..C-1:
        delta = u_c - u_{j(c)}
        grad_u = 2 * P_{j(c)} @ delta
        grad_z = (grad_u - <grad_u, u_c> * u_c) / ||mu_c||   if normalize
                 grad_u                                      else
        J[c] = grad_z
    F_old = sym(J^T J / C)
    eig = clamp(eigvalsh(F_old), min=0)
    rank = count(eig > max(eig_max*1e-6, 1e-12))
    return F_old, {classes:C, trace:tr(F_old), rank, margin_grad_mean:mean||J_c||}

function empirical_ce_fisher(logits, targets, W):
    residual = softmax(logits) - one_hot(targets)      # [B,C]
    per_example = residual @ W                         # [B,D]
    F_new = sym(per_example^T per_example / B)
    return per_example, F_new

function functional_innovation_reinvestment(g_routed, logits, targets, W, P, F_old):
    routed = detach(float(g_routed)); B,D = shape(routed)
    stats = zeros(defaults); if B<1 or D<1: return zeros, stats
    per_example, F_new = empirical_ce_fisher(logits, targets, W)
    raw = per_example / B
    p = float(P); f_old = float(F_old)
    if shape(p) != (D,D) or shape(f_old) != (D,D): raise ValueError
    p_sym = sym(p); sym_err = ||p - p_sym|| / max(||p||, 1e-12)
    if sym_err > 1e-4 or not finite(p, f_old): return zeros, stats
    expected = raw @ p^T
    route_err = ||expected - routed|| / max(||expected||, 1e-12)
    if route_err > 2e-3: return zeros, stats
    eig_p, V_p = eigh(p_sym)
    att = clamp(1 - eig_p, min=0)
    if max(att) <= 1e-8: return zeros, stats            # identity APG -> no-op
    D_att = (V_p * att) @ V_p^T
    lost = raw @ D_att^T
    if ||lost|| <= 1e-12: return zeros, stats
    tr_old = tr(sym(f_old)); tr_new = tr(F_new)
    if tr_old <= 1e-12 or tr_new <= 1e-12: return zeros, stats
    Fb_old = sym(f_old)/tr_old; Fb_new = F_new/tr_new
    R = sym(Fb_old) + I/D
    eig_R, V_R = eigh(R); eig_R = clamp(eig_R, min=1/D)
    R_half = (V_R * sqrt(eig_R)) @ V_R^T
    R_mhalf = (V_R * 1/sqrt(eig_R)) @ V_R^T
    A = sym(R_mhalf @ Fb_new @ R_mhalf)
    lam, Q = eigh(A); lam = clamp(lam, min=0)
    gate = lam / (1 + lam)
    G = (Q * gate) @ Q^T
    corr = ((lost @ R_half) @ G) @ R_mhalf
    corr = corr @ D_att^T                                # stay in attenuated subspace
    corr = corr * min(1, ||lost|| / ||corr||)            # bounded budget
    corr[row] = 0 where <raw[row], corr[row]> < 0        # per-example CE safety mask
    if ||corr|| <= 1e-12: return zeros, stats
    stats = {active:1, old_trace, new_trace, max_gen_eig, mean_gate,
             lost_norm, corr_norm, corr_raw_cos, negative_sample_frac,
             route_match_rel, apg_sym_err}
    return corr, stats
```

## 2. `bicyc_apg.Appr` integration (identical to verified C111 port)

```
function _fnir_enabled(self):
    if env GLIA_H6_FNIR == "0": return False
    return bool(getattr(self._h6_cfg, "use_functional_innovation_reinvestment", False))

function _fnir_old_fisher(self, t):
    n_old = rows(self.means)
    if cache.task == t and cache.n_old == n_old: return cache.fisher, cache.stats
    if n_old < 2 or covs_inverted is None or rows(covs_inverted) < n_old:
        fisher = zeros(S,S); stats = zeros
    else:
        fisher, stats = old_readout_margin_fisher(
            self.means[:n_old], self.covs_inverted[:n_old], self.is_normalization)
        fisher = fisher.to(self.device, float32)
    cache = {task:t, n_old, fisher, stats}
    return fisher, stats

function pre_train_process(self, t, trn_loader):
    super().pre_train_process(t, trn_loader)
    self._fnir_old_cache = None
    self._fnir_acc = None
    ... existing APG init unchanged ...

function train_backbone(self, t, trn_loader, val_loader, num_classes_in_t):
    ... existing CE/KD/AC/FP block ...
    if self._fnir_enabled() and t > 0 and features.requires_grad
       and features_cls is not features and features_kd is not features:
        self._fnir_apply_correction(t, epoch, batch_idx, cls_loss, logits,
                                    targets, features, P_np, handles,
                                    len(trn_loader), criterion)
    ... existing stage_a / backward / finally remove(handles) ...

function _fnir_apply_correction(...):
    stats = zeros(default keys)
    try:
        head = criterion.head; smoothing = criterion.smoothing
        if not isinstance(head, nn.Linear) or smoothing != 0.0:
            stats.fail_closed = 1; stats.reason_code = 1; return stats
        routed = autograd.grad(cls_loss, features, retain_graph=True,
                               create_graph=False, allow_unused=True)[0]
        if routed is None or not finite(routed):
            stats.fail_closed = 1; stats.reason_code = 2; return stats
        F_old, old_stats = self._fnir_old_fisher(t)
        stats.update(old_stats)
        corr, hstats = functional_innovation_reinvestment(
            routed.detach(), logits.detach(), targets.detach(),
            head.weight.detach(), P_np, F_old)
        stats.update(hstats)
        if stats.fnir_active > 0.5:
            compute telemetry-only quadratic energies:
                raw = empirical_ce_fisher(logits, targets, head.weight)[0] / B
                D_att from eigh(sym(P_np)); lost = raw @ D_att^T
                energies E^T F E for E in {lost, corr}, F in {F_old, F_new}
                ratio_lost = E_old(lost)/E_new(lost); ratio_corr = E_old(corr)/E_new(corr)
            hook = features.register_hook(lambda grad: grad + corr.detach())
            handles.append(hook)
    except Exception as exc:
        stats.active = 0; stats.fail_closed = 1; stats.reason_code = 3
        stats.fnir_error = str(exc)[:160]
    self._fnir_accumulate(t, stats)
    if batch_idx % 100 == 0 or batch_idx == num_batches - 1:
        self._apg_emit({"event":"h6_functional_innovation","phase":"batch",
                        "task":t,"epoch":epoch,"batch":batch_idx, **numeric(stats)})
    return stats

function train_backbone task end (after deepcopy of distiller/adapter):
    if self._fnir_enabled() and self._fnir_acc.task == t and n > 0:
        emit {"event":"h6_functional_innovation","phase":"task_end","task":t,
              "fnir_batches":n,"fnir_activation_frac":active/n,
              "fnir_fail_closed_frac":fail/n, <key>_mean: sum/n ...}
        self._fnir_acc = None
```

## 3. Config / registry

```
H6-AR config: use_two_view_flip_consistent_readout=True
              use_pooled_view_query_readout=True           # C101 PVQ frozen parent
              use_functional_innovation_reinvestment=True  # FNIR (single new flag)
H6-AR-FNIR = dict(H6-AR)          # exact identical alias
pgq_state.VARIANT_TO_MODE["H6-AR-FNIR"] = "qmc_gaussian_closure"
run_h6_reset allowlists include "H6-AR-FNIR" for GLIA_H6_RUN_SEED and PGQ diag paths
```

## 4. PVQ readout parent (frozen, verbatim from C101 `08d06ee8`)

```
function pooled_two_view_dist(z_pos, z_neg, means, covs_inverted, normalize):
    z_pool = 0.5 * (float(z_pos) + float(z_neg))
    dist_pvq  = parent_single_view_dist(z_pool, means, covs_inverted, normalize)
    d_pos     = parent_single_view_dist(z_pos,  means, covs_inverted, normalize)
    d_neg     = parent_single_view_dist(z_neg,  means, covs_inverted, normalize)
    dist_ttfc = 0.5 * (d_pos + d_neg)
    stats = pooled_view_stats(z_pos, z_neg, z_pool)
    return dist_pvq, dist_ttfc, stats
```
