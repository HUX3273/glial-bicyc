# C122 AVP — statement-level pseudocode

Constants: `RIDGE_REL = 1e-3`, `ROUNDS = 2`, `TRUNK_EPOCHS = 1`,
`TRUNK_SEED = 1993`, `EPS = 1e-12`, env kill switch `GLIA_H6_AVP`.

```
function flag_enabled(cfg):
    if env("GLIA_H6_AVP") == "0": return False
    return bool(getattr(cfg, "use_alternating_varpro", False))

function rounds_of(cfg):
    r = int(getattr(cfg, "varpro_alt_rounds", 2)); return clamp(r, 1, 4)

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
    pair_mse = mean over pairs of || A_W(x) - y ||^2
    anchor_mse = mean over centres of || A_W(mu_c) - t_c ||^2
    return pair_mse, anchor_mse, pair_mse + w_supp * anchor_mse

function apply_last_layer(last, W):
    last.weight.data = W[:-1].T ; last.bias.data = W[-1]

function trunk_epoch(adapter, trunk, last, old_model, model, loader, centre_terms,
                     P_t, w_supp, alpha, beta, device, lr, momentum, wd, clip, optim):
    freeze last.parameters() (requires_grad=False)
    try:
        for (images, _) in loader:
            x = old_model(images).float() (no grad) ; y = model(images).float() (no grad)
            optim.zero_grad()
            A = adapter(x) (routed: x + (out - x) @ P_t if P_t else out)
            loss = mse(A, y)
            if centre_terms: loss += w_supp * mse(routed(adapter(centres)), targets)
            if alpha > 0: loss += alpha * loss_ac(A, beta)
            loss.backward()
            clip_grad_norm_(trunk.parameters(), clip)
            optim.step() ; steps += 1
    finally:
        unfreeze last.parameters()
    return steps

function alternating_varpro_close(adapter, old_model, model, trn_loader,
                                  old_means, old_covs, P, device,
                                  affine_teacher, rounds, trunk_epochs,
                                  ridge_rel, lr, momentum, weight_decay, clip,
                                  alpha, beta):
    st = defaults(applied=0, fallback=1, reason="")
    snapshot = None
    try:
        trunk, last = last_linear(adapter)
        if trunk is None: st.reason = "unsupported_arch"; return st
        snapshot = clone(adapter.state_dict())
        eval_loader = DataLoader(dataset, batch, shuffle=False, drop_last=False, num_workers=0)
        g = private generator seeded TRUNK_SEED
        trunk_loader = DataLoader(dataset, batch, shuffle=True, drop_last=False, generator=g)
        pair_iter = ((old_model(images).float(), model(images).float()) for images,_ in eval_loader)
        centre_terms = (old_means, old_means @ w_aff + b_aff, w_supp) if affine_teacher else None
        P_t = symmetrize(P) if P is not None else None ; Pinv = inv(P_t.double()) if P_t else None
        W0 = augment_weight(last)
        pair_b, anchor_b, obj_b = routed_objective(trunk, W0, pairs, centre_terms, P_t, w_supp)
        if not finite(pair_b, anchor_b): fail-closed
        W_cur = W0 ; obj_cur = obj_b
        optim = SGD(trunk.parameters(), lr=lr, momentum=momentum, weight_decay=weight_decay)
        for r in 0..rounds:
            acc = accumulate_objective_equations(trunk, pairs, centre_terms, Pinv, device)
            if n_pairs < 2 or not finite(HH, HY): restore snapshot; fail-closed
            HH, HY = combine_equations(acc, w_supp)
            W_new, lam = solve_ridge(HH, HY, ridge_rel)
            if not finite(W_new): restore snapshot; fail-closed
            p_new, a_new, o_new = routed_objective(trunk, W_new, pairs, centre_terms, P_t, w_supp)
            if finite(o_new) and o_new <= obj_cur + 1e-12 * max(1, obj_cur):
                W_cur = W_new ; obj_cur = o_new
            apply_last_layer(last, W_cur)
            record mse_s[r], w_norm_s[r]
            if r < rounds:
                for ep in 0..trunk_epochs-1:
                    trunk_steps += trunk_epoch(adapter, trunk, last, old_model, model,
                                               trunk_loader, centre_terms, P_t, w_supp,
                                               alpha, beta, device, lr, momentum,
                                               weight_decay, clip, optim)
                p_t, a_t, o_t = routed_objective(trunk, W_cur, pairs, centre_terms, P_t, w_supp)
                if finite(o_t): obj_cur = o_t ; record mse_t[r]
        pair_f, anchor_f, obj_f = routed_objective(trunk, W_cur, pairs, centre_terms, P_t, w_supp)
        if not finite(pair_f, anchor_f): restore snapshot; fail-closed
        if not (obj_f <= obj_b + 1e-12 * max(1, obj_b)):
            restore snapshot ; st.reason = "non_monotone_rejected" ; return st
        st.update(applied=1, fallback=0, reason="ok", trunk_steps, pair_mse_before=pair_b,
                  pair_mse_final=pair_f, pair_rel_improve, w_norm_before, w_norm_final,
                  w_norm_max, delta_w_norm, mse_s0..s2, mse_t0..t1, w_norm_s0..s2, ...)
        return st
    except Exception:
        restore snapshot if present
        st.reason = "exception:<type>"; return st

# call sites (bicyc_lebt.py)
# _adapt_unrouted_quadrature (pre-onset, P = None) and _adapt_routed (P = ctl.P_A):
if flag_enabled(cfg):
    st = alternating_varpro_close(adapter, old_model, model, trn_loader,
                                  old_means, old_covs, P, device,
                                  affine_teacher=_affine_support,
                                  rounds=rounds_of(cfg),
                                  lr=self.lr_adapter, alpha=self.alpha, beta=self.beta)
    emit(telemetry_record(st, task=t))
elif vpl_flag_enabled(cfg):
    <parent C120 path>
```
