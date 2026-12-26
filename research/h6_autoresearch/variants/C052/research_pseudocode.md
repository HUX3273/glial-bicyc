# C052 — statement-level pseudocode (live-frame protection basis)

## P1. Orthogonal Procrustes rotation (`procrustes_rotation`, h6_c052_frame_basis.py)

```
FUNCTION procrustes_rotation(old_feats, new_feats):
    IF old_feats IS None OR new_feats IS None: RETURN (None, None)
    IF old_feats.ndim != 2 OR new_feats.ndim != 2: RETURN (None, None)
    IF old_feats.shape != new_feats.shape: RETURN (None, None)
    IF B = old_feats.shape[0] < 2 OR S = old_feats.shape[1] < 1: RETURN (None, None)
    a <- old_feats.detach().float()
    b <- new_feats.detach().float().to(a.device)
    IF NOT (finite(a).all AND finite(b).all): RETURN (None, None)
    ac <- a - mean(a, dim=0)         # centered old-frame minibatch features
    bc <- b - mean(b, dim=0)         # centered live-frame minibatch features
    na <- ||ac||_F ; nb <- ||bc||_F
    IF na <= 1e-8 OR nb <= 1e-8: RETURN (None, None)
    C <- ac^T @ bc                   # (S,S)
    IF NOT finite(C).all: RETURN (None, None)
    (U, Svals, Vh) <- linalg.svd(C)
    R <- U @ Vh                      # argmax_{R^T R = I} tr(R^T C)
    IF NOT finite(R).all: RETURN (None, None)
    stats <- {batch: B, dim: S,
              frob_dev: ||R - I||_F,
              orth_err: ||R^T R - I||_F,
              resid: ||ac @ R - bc||_F / nb}
    RETURN (R.detach(), stats)
```

## P2. Basis rotation (`rotate_basis`, `basis_subspace_distance`)

```
FUNCTION rotate_basis(Q, R):
    q <- np.asarray(Q, float64)               # (S,k) orthonormal columns, old frame
    r <- R.detach().double().cpu().numpy()
    RETURN r.T @ q                            # (S,k) same columns expressed in live frame

FUNCTION basis_subspace_distance(Q, Q_live):
    RETURN || Q_live Q_live^T - Q Q^T ||_F
```

## P3. Update inside `_distill_routed` (bicyc_lebt.py, right after z_old)

```
WITH no_grad: z_old <- old_model(images)
cfg <- self._h6_hooks.cfg IF hooks exist ELSE None
IF cfg is not None AND cfg.use_live_frame_protection_basis:
    TRY: self._c052_update_frame_rotation(z_old, features)
    EXCEPT e: print "[c052-frame] skipped"        # never crash training
... existing routed loss unchanged ...
```

`_c052_update_frame_rotation(z_old, z_new)`:
```
R, st <- procrustes_rotation(z_old, z_new)
IF R IS None: RETURN False
acc <- self._c052_acc (allocate {events:0, frob_sum:0, frob_max:0,
                                 resid_sum:0, orth_max:0, batch_last:0})
acc.events += 1; acc.frob_sum += st.frob_dev; acc.frob_max = max(acc.frob_max, st.frob_dev)
acc.resid_sum += st.resid; acc.orth_max = max(acc.orth_max, st.orth_err)
acc.batch_last = st.batch
self._c052_rot <- R
RETURN True
```

## P4. Operator (`bicyc_lebt_apg.Appr._current_operator`)

```
P <- super()._current_operator()              # APG operator (parent)
IF fusion_arm == "lebt_apg_transport_aware":
    ... blend to P_APG (0.9 I + 0.1 P_APG) ... (parent)
    IF apg_old_proj > 0 AND self._apg_old_q is not None:
        Q <- self._apg_old_q
        cfg <- self._h6_hooks.cfg IF hooks exist ELSE None
        rot <- self._c052_rot
        IF rot is not None AND cfg.use_live_frame_protection_basis:
            q_live <- rotate_basis(Q, rot)              # R^T Q
            IF q_live.shape == Q.shape AND finite(q_live).all: Q <- q_live
        _proj <- apg_old_proj (times exposure_gain if C009 flag)
        pold_w <- self._h6_apg_pold_weights
        q_eff <- Q * sqrt(clip(pold_w, 0, 1))[None, :]
        P_old <- I - _proj * q_eff q_eff^T
        P <- 0.75 * P + 0.25 * P_old
RETURN P
```

## P5. Task hooks (bicyc_lebt_apg.Appr)

```
__init__: self._c052_rot <- None ; self._c052_acc <- None
pre_train_process(t, trn_loader):
    ... after self._apg_old_q <- self._build_old_class_basis():
    self._c052_rot <- None ; self._c052_acc <- None
post_train_process(t, trn_loader):
    ... parent ...
    IF cfg.use_live_frame_protection_basis:
        shift <- basis_subspace_distance(Q, rotate_basis(Q, rot)) IF rot present ELSE None
        IF acc.events > 0:
            emit JSONL "c052_live_frame_basis": task, rotation_events,
                 frob_dev_mean, frob_dev_max, resid_mean, orth_err_max,
                 basis_subspace_shift, batch_size_last
        self._c052_acc <- None
```

## P6. Invariants checked by tests

1. `R` orthogonal; exact recovery `Z_new = Z_old R0 => R = R0` (1e-4).
2. `Z_new = Z_old` (or constant shift) ⇒ `R = I`, `frob_dev < 1e-4`.
3. Functional invariance: `(a R) (R^T q) = a q` for random `a`, `q`.
4. Degenerate inputs (`B<2`, zero variance, NaN, shape mismatch) ⇒ `(None,None)`.
5. Flag off ⇒ operator equals parent exactly even if a rotation is stored.
6. Flag on, no rotation yet ⇒ operator equals parent (task starts un-rotated).
7. Flag on with R90 rotation ⇒ operator uses `R^T Q`, symmetric, min eig > 0.2.
8. Config: default False; True only in `candidate_h6_config("H6-AR")`.
