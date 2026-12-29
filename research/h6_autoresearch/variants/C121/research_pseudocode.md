# C121 STVP — statement-level pseudocode

Constants: `RIDGE_REL = 1e-3`, `TRUST_REL = 0.25`, `PROBE_PER_CLASS = 8`,
`PROBE_SEED = 1993`, `EPS = 1e-12`, env kill switch `GLIA_H6_STVP`.

```
function flag_enabled(cfg):
    if env("GLIA_H6_STVP") == "0": return False
    return bool(getattr(cfg, "use_support_trust_varpro", False))

function trust_rel(cfg):
    v = float(getattr(cfg, "varpro_trust_rel", 0.25))
    return 0.25 if (not finite(v) or v <= 0) else v

function last_linear(adapter):
    if not isinstance(adapter, Sequential) or len(adapter) < 2: return None, None
    last = adapter[-1]
    if not isinstance(last, Linear): return None, None
    return adapter[:-1], last                      # trunk shares adapter parameters

@no_grad
function accumulate_objective_equations(trunk, pair_iter, centre_terms, Pinv, device):
    HHp = HYp = HHc = HYc = None; n_pairs = n_centres = 0
    for (z_old, z_new) in pair_iter:
        x = z_old.float() on device ; y = z_new.float() on device
        h = trunk(x).float() ; ha = concat([h, ones(B,1)], 1).double()
        u = x.double() if Pinv is None else x.double() + (y.double() - x.double()) @ Pinv
        if HHp is None: HHp = zeros(d,d,float64); HYp = zeros(d,S,float64)
        HHp += ha^T @ ha ; HYp += ha^T @ u ; n_pairs += B
    if centre_terms is not None:
        (centres, targets, w) = centre_terms
        h = trunk(centres).float() ; ha = augment(h).double()
        u = centres.double() + (targets.double() - centres.double()) @ Pinv   (if Pinv)
        HHc = ha^T @ ha ; HYc = ha^T @ u ; n_centres = C
    return {HHp, HYp, HHc, HYc, n_pairs, n_centres, dim, hidden, out}

function combine_equations(acc, centre_weight):
    HH = HHp / max(n_pairs,1) ; HY = HYp / max(n_pairs,1)
    if HHc is not None and centre_weight > 0 and n_centres > 0:
        HH += (centre_weight / n_centres) * HHc
        HY += (centre_weight / n_centres) * HYc
    return HH, HY

function solve_ridge(HH, HY, ridge_rel):
    lam = ridge_rel * max(trace(HH) / d, EPS)
    return solve(HH + lam I, HY) (lstsq fallback), lam

@no_grad
function routed_objective(trunk, W, pair_iter, centre_terms, P, w_supp):
    pair_mse = mean over pairs of || A_W(x) - y ||^2   with A_W(x)=x+(W^T h~(x)-x)P (P=None: W^T h~)
    anchor_mse = mean over centres of || A_W(mu_c) - t_c ||^2   (0 if no centres)
    return pair_mse, anchor_mse, pair_mse + w_supp * anchor_mse

@no_grad
function build_support_probes(old_means, old_covs, K=8, seed=1993):
    g = private CPU generator seeded seed
    U = randn(K, S, generator=g); U = U - mean(U, 0)           # zero-mean design
    for c in 1..C:
        L_c = cholesky(cov_c + (1e-4 mean_diag + 1e-8) I)      # jitter ladder
        X[c] = mu_c + U @ L_c^T
    return X (M = C K, S)  or None if unavailable / non-finite

@no_grad
function support_geometry(trunk, W0, X, P, device):
    h = trunk(X).float() ; Hp = augment(h).double()
    A0 = X if P is None else X + (Hp @ W0 - X) @ P
    etr = mean_m || A0_m - X_m ||^2
    return Hp, etr

@no_grad
function trust_region_solve(HH, HY, W0, lam0, Hp, P, etr, tau):
    W_ls = solve(HH + lam0 I, HY)
    info = {nu: 0, filter_rank: d, filter_dof: d, disp_rel: 0, ...}
    if Hp is None or etr <= EPS: return W_ls, info
    bound = tau^2 * etr
    D(W) = mean_m || ((Hp @ (W - W0)) @ P)_m ||^2
    disp0 = D(W_ls); info.disp_rel_unconstrained = sqrt(disp0 / etr)
    if disp0 <= bound: info.disp_rel = info.disp_rel_unconstrained; return W_ls, info
    e, V = eigh(HH); e = max(e, 0)
    G = V^T (W_ls - W0) ; Q = Hp @ V ; GP = G @ P
    f(nu) = (e + lam0) / (e + lam0 + nu)
    D_nu(nu) = mean_m || (Q @ (f(nu)[:,None] * GP))_m ||^2
    hi = max(e); while D_nu(hi) > bound: hi *= 4
    lo = 0; repeat 60: mid = (lo+hi)/2; if D_nu(mid) > bound: lo = mid else: hi = mid
    nu = hi; f = f(nu)
    W = W0 + V @ (f[:,None] * G)
    info = {nu, filter_rank: count(f >= 0.5), filter_dof: sum(f),
            disp_rel: sqrt(D_nu(nu)/etr), ...}
    return W, info

function apply_last_layer(last, W):
    last.weight.data = W[:-1].T ; last.bias.data = W[-1]

@no_grad
function support_trust_close_last_layer(adapter, old_model, model, trn_loader,
                                        old_means, old_covs, P, device,
                                        affine_teacher, tau_rel, ridge_rel, K):
    st = defaults(applied=0, fallback=1, reason="")
    try:
        trunk, last = last_linear(adapter)
        if trunk is None: st.reason = "unsupported_arch"; return st
        loader = DataLoader(trn_loader.dataset, batch=trn_loader.batch_size,
                            shuffle=False, drop_last=False, num_workers=0)
        pair_iter = ((old_model(images).float(), model(images).float()) for images,_ in loader)
        centre_terms = None
        if affine_teacher is not None and old_means non-empty:
            (w_aff, b_aff, w_supp) = affine_teacher
            targets = old_means @ w_aff + b_aff
            centre_terms = (old_means, targets, w_supp)
        P_t = symmetrize(P) if P is not None else None
        Pinv = inv(P_t.double()) if P_t is not None else None
        acc = accumulate_objective_equations(trunk, pair_iter, centre_terms, Pinv, device)
        if acc.n_pairs < 2 or not finite(HHp, HYp, HHc, HYc): fail-closed
        HH, HY = combine_equations(acc, w_supp)
        lam0 = ridge_rel * max(trace(HH) / d, EPS)
        W0 = augment_weight(last)
        pair_b, anchor_b, obj_b = routed_objective(trunk, W0, pairs, centre_terms, P_t, w_supp)
        X, C, K = build_support_probes(old_means, old_covs, K)
        Hp, etr = support_geometry(trunk, W0, X, P_t, device) if X is not None else (None, 0)
        W_new, info = trust_region_solve(HH, HY, W0, lam0, Hp, P_t, etr, tau_rel)
        if not finite(W_new): fail-closed
        pair_a, anchor_a, obj_a = routed_objective(trunk, W_new, pairs, centre_terms, P_t, w_supp)
        if not (obj_a <= obj_b + 1e-12 * max(1, obj_b)):
            st.reason = "non_monotone_rejected"; return st
        apply_last_layer(last, W_new)
        st.update(applied=1, fallback=0, reason="ok", nu, filter_rank, filter_dof,
                  support_disp_rel, support_disp_rel_unconstrained, etr,
                  pair_mse_before=pair_b, pair_mse_after=pair_a,
                  anchor_mse_before=anchor_b, anchor_mse_after=anchor_a,
                  delta_w_norm, w_norm_before, w_norm_after, ...)
        return st
    except Exception:
        st.reason = "exception:<type>"; return st

# call sites (bicyc_lebt.py)
# _adapt_unrouted_quadrature (pre-onset, P = None) and _adapt_routed (P = ctl.P_A):
if flag_enabled(cfg):
    st = support_trust_close_last_layer(adapter, old_model, model, trn_loader,
                                        old_means, old_covs, P, device,
                                        affine_teacher=_affine_support,
                                        tau_rel=trust_rel(cfg))
    emit(telemetry_record(st, task=t))
elif vpl_flag_enabled(cfg):
    <parent C120 path>
```
