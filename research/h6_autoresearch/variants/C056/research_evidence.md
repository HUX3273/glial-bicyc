# C056 CCFG — Source, Historical and Numerical Evidence

## 1. Source-level facts (worktree base `d10a9abf`, C015 algorithm tree `7dfec324`)

- `src/approach/bicyc_lebt.py` `_distill_routed`:
  - line 1052: `z_old_hat = D_g(z_new)` where `D_g = ctl.wrap(distiller, "D")`;
  - line 1053: `z_new_hat = A_g(z_old)` where `A_g = ctl.wrap(adapter, "A")`;
  - line 1139: default `L_new2old = F.mse_loss(z_old_hat, z_old)`;
  - line 1142: `L_old2new = F.mse_loss(z_new_hat, z_new.detach())`;
  - lines 1169–1171:
    `r_new = A_g(z_old_hat.detach()) - z_new.detach()`;
    `r_old = D_g(z_new_hat.detach()) - z_old.detach()`;
    `L_cycle_new = (((r_new @ ctl.U_new) ** 2) * ctl.W_cyc_new).mean()`;
  - lines 1216–1218: `kd = lam_bi*(L_new2old+L_old2new) + lambda_cycle*(L_cycle_new+L_cycle_old) + lambda_pair*L_pair`, with `lambda_cycle=2.0`, `lambda_pair=0.05`, `lam_bi=2.95`.
  - `ctl.log_cycle` is decorated `@torch.no_grad()` (`lebt_controller.py:2524`), so passing an
    attached `r_new` to it adds no gradient path.
- `LEBTController.build` normalizes `W_old`/`W_new` to mean 1 (`lebt_controller.py:1020-1022`).
- `LEBTSpectralTransport.forward(x) = x + (net(x) - x) @ P` with `P` fixed during a task
  (`lebt_controller.py:445-446`); `J_{D_g} = (I-P_D) + J_D P_D`, `J_{A_g} = (I-P_A) + J_A P_A`.
- `A_g, D_g` forward values are bit-identical whether inner `z_old_hat` is detached or not, so
  replacing `z_old_hat.detach()` by `z_old_hat` inside `A_g(...)` leaves the forward loss value
  unchanged and changes only the backward graph.

## 2. Local gradient verification (CPU, torch 2.15)

Small differentiable check with linear `D_g, A_g`, `U_new = I`, `W_cyc_new = 1`:

- Parent expression `((A(z + D(z)).detach() - z.detach()) U)^2`: gradients w.r.t.
  `[z, D.weight, A.weight]` are `[None, None, non-None]` -> **exact zero backbone and inner-D
  cycle gradient**.
- Closed expression `((A(z + D(z)) - z.detach()) U)^2`: forward value `torch.equal` to parent
  (bit-identical); gradients `[non-None, non-None, non-None]` all non-zero; `A.weight` gradient
  identical to parent (`torch.equal == True`).
- Analytic closed `g_z` vs per-element central finite differences (float64, eps=1e-6): max abs
  error `1.3e-10`.
- At an exact fixed point (invertible linear `D_g = L`, `A_g = L^{-1}`, `z = A_g(u)`): closed
  residual is 0 and gradients vanish; parent `L_new2old` gradient at the same `z` is non-zero
  when `L^{-1}(u) != u`.

## 3. Canonical failure evidence (verified matrices / historical reports)

- C015 10ep: P0 `+1.44/+0.469/+1.73` cov 8/10 (t5 -0.3, t9 -2.0); P3 `+1.94/+0.909/+0.74`
  cov 16/20 (t8 -0.8, t13 -2.0, t14 -2.4, t19 -2.6). 30ep: P0 `+0.02/+0.268/-0.43` cov 5/10;
  P3 `+1.35/+0.346/+0.28` cov 13/20.
- C051 10ep passed (P0 8/10, P3 16/20) then 30ep failed P0 5/10 (-0.15/+0.229/-0.35) and P3
  13/20 (+1.53/+0.363/+0.67); LEBT-era P0 diag deltas all negative (t5 -0.4, t6 -3.3, t7 -0.4,
  t8 -1.4, t9 -1.2).
- R361 fixed-column forensics (3 seeds, B0-H6WEIGHT): P0 first-LEBT task (t5) shows
  post-acquisition retention drift with negative increments at the task-8 boundary in 3/3 seeds
  (-3.8/-0.8/-1.8); P0 task t8 loses immediately at acquisition in 3/3 seeds (-2.5/-1.0/-1.7);
  APG-first acquisition dip is negative in 6/6 protocol-seed cells.
- R93 identity: `F_last = P_w - A_last`; hence signed `d_F_last = d_A_last - d_Pw`. C047's
  affine-quotient anchor raised mean peak by `d_Pw = +5.72` while raising `A_last` by `+1.89`,
  mechanically giving `d_F_last = -3.83`; peak gains without equal durability fail F_last.
- C027 (two-sided adapter cycle) modified `bicyc.py` `distill_bidirectional` but explicitly
  kept `z_new.detach()` so backbone boundary remained unchanged; failed 10ep (P0 8/10, P3 12/20).
- C045 (bypass-detached `D_g`) 10ep: P0 9/10 (+1.70/+0.526/+1.14), P3 14/20, `d_F_last=-1.00`.
- C042 (adapter `loss_ac` removal) 10ep: P0 7/10, P3 15/20.
- Fingerprint keyword scan: `smooth`, `lipschitz`, `gradient penalty`, `jvp`, `function-space`
  absent; `jacobian` hits (C018, C021, C028, C031, C033, C045, C050) are covariance congruence,
  QMC closure, or bypass-detach mechanisms, never closing `L_cycle_new` on backbone features.

## 4. Historical dedup summary

C056 differs from every nearby mechanism:
- C027: adapter-weight-only two-sided cycle in `bicyc.py`, backbone detached -> C056 closes
  backbone + inner-D gradients of `L_cycle_new` in `_distill_routed` and leaves forward loss
  value unchanged.
- C045/C047/C051/C029: change `L_new2old` / `L_old2new` targets or weights; C056 leaves those
  losses untouched and changes only the autograd connectivity of `L_cycle_new`.
- C034: projection/surgery on gradients; C056 is not a projection and adds no new loss term or
  coefficient (reuses `lambda_cycle = 2.0` and identical forward value).
- C021/C019/C038/C048: post-hoc covariance/prototype closures; C056 touches no stored moments.
