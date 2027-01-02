# C146 CFA — statement-level pseudocode

Constants (module `h6_c146_cfa`): `ENV_FLAG = "GLIA_H6_CFA"`,
`D_SCALE = 20.0`.

## 1. Flag and dose

```
def flag_enabled(cfg):
    if env(ENV_FLAG) == "0": return False
    return bool(getattr(cfg, "use_c146_centroid_free_anchor", False))

def mastery_dose(D):
    if D is None or not finite(D) or D <= 0: return 0.0
    return min(1.0, (float(D) / 20.0) ** 2)
```

## 2. Exact class-conditional decomposition

```
def class_decomposition(res, targets):          # res: (B, S), targets: (B,)
    if res is None or res.ndim != 2 or targets is None: return None
    B, S = res.shape
    if B < 2 or S < 1: return None
    t = targets.detach().reshape(-1).long(); t = t - t.min()
    if t.numel() != B or t.max() + 1 > B: return None
    cnt  = zeros(t.max() + 1).index_add(0, t, ones(B))
    sums = zeros(t.max() + 1, S).index_add(0, t, res)
    means = sums / clamp_min(cnt, 1).unsqueeze(1)
    r_cc    = means[t]
    r_with = res - r_cc
    return (r_cc ** 2).sum(1).mean(), (r_with ** 2).sum(1).mean()
```

`L_cc + L_within == (1/B) sum_i ||res_i||²` exactly.

## 3. Anchor with centroid release

```
def anchor_loss(z_new, z_old, z_old_hat, D_g, targets, dose):
    S = z_old_hat.shape[-1]
    l_inst = F.mse_loss(z_old_hat, z_old)
    if dose <= 1e-12 or targets is None:
        return l_inst, {ok: 0, ...}                      # exact parent
    res = z_old_hat - z_old
    l_cc, l_with = class_decomposition(res, targets)
    l_cc /= S ; l_with /= S
    # distiller-side copy: z_new detached, D_g parameters still in graph
    res_det = D_g(z_new.detach()) - z_old.detach()
    l_cc_det = class_decomposition(res_det, targets)[0] / S
    g = clamp(dose, 0, 1)
    l_eff = l_with + (1 - g) * l_cc + g * l_cc_det
    return l_eff, {ok: 1, dose: g, l_inst, l_cc, l_within,
                   centroid_share: l_cc / (l_cc + l_within),
                   removed_share: g * centroid_share}
```

Gradients (chain rule, `r_i = D_g(z_new_i) - z_old_i`,
`J_i = dD_g(z_new_i)/dz_new_i`, `P_cc` per-class mean operator):

```
dL_eff/dz_new_i = (2 / (B S)) J_i^T [ (r_i - P_cc(r)_i) + (1 - g) P_cc(r)_i ]
dL_eff/dtheta_D = parent anchor gradient (full L_inst) for every g
```

## 4. Training wiring

```
# bicyc_apg.train_backbone (inside the batch loop, after criterion(...))
if flag_enabled(h6_cfg):
    self._h6_cur_targets = targets                 # local CE labels

# bicyc_lebt._distill_routed (LEBT-active path, default anchor branch)
z_old_hat = D_g(z_new)                             # D_g = MGO-opened when m > 0
if flag_enabled(h6_cfg):
    dose = mastery_dose(getattr(self, "_mgo_D", 0.0))
    L_new2old, st = h6_c146_cfa.anchor_loss(
        z_new, z_old, z_old_hat, D_g, self._h6_cur_targets, dose)
    h6_c146_cfa.accumulate(self, st)
else:
    L_new2old = F.mse_loss(z_old_hat, z_old)

# bicyc_lebt_apg.pre_train_process
if flag_enabled(h6_cfg):
    h6_c146_cfa.reset_task(self); self._h6_cur_targets = None

# bicyc_lebt_apg.post_train_process
if flag_enabled(h6_cfg):
    emit(h6_c146_cfa.telemetry_record(self, t, getattr(self, "_mgo_D", 0.0)))
```

## 5. Telemetry record

```
{ event: "h6_c146_cfa", phase: "task_end", task: t,
  cfa_active: 1,
  cfa_batches_delta: n_batches, cfa_decomposed_batches_delta: n_ok,
  cfa_centroid_share_delta: mean_share, cfa_removed_share_delta: mean_removed,
  cfa_dose_delta: mean_dose,
  cfa_l_inst_delta: mean_l_inst, cfa_l_cc_delta: mean_l_cc,
  cfa_l_within_delta: mean_l_within,
  cfa_mastery_epochs_delta: D }
# accumulator reset after emission
```

## 6. Invariant checks (tests T1–T6)

* `L_cc + L_within == mean_i ||r_i||²` (per-class orthogonality).
* `g = 0` -> `l_eff == F.mse_loss(D_g(z_new), z_old)`, identical gradient.
* `g = 1` -> backbone gradient equals the within-class-only gradient;
  distiller parameter gradient equals the full-anchor gradient.
* `0 < g < 1` -> `removed_share == g * centroid_share`.
* Missing / malformed targets -> parent MSE.
