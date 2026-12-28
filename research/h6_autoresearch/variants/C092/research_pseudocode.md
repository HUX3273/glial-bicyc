# C092 — CMG: statement-level pseudocode

Training-loss-side addition on the raw feature tensor; masks, transport,
anchor formula, APG operator and readout are untouched.

## 0. Parent context (unchanged, for reference)

```
# bicyc_apg.Appr.train_backbone(t, trn_loader, val_loader, num_classes_in_t), parent:
for (images, targets) in trn_loader:
    targets = targets - self.task_offset[t]            # local 0..n_new-1
    features = self.model(images)
    features_cls, features_kd, ... = self._route_features(features, t, P_np)
    cls_loss, logits = criterion(features_cls, targets)
    total_loss, kd_loss = self.distill_bidirectional(t, cls_loss, features_kd, ...)
    # C092 CMG hook inserted here (see 1.)
    if self.alpha > 0: total_loss += alpha * loss_ac(features_cls, beta)
    total_loss.backward(); clip; optimizer.step()
```

## 1. Hook (bicyc_apg.train_backbone)

```
_cmg_hook = getattr(self, "_c092_competition_margin", None)
if _cmg_hook is not None:
    _cmg_loss, _cmg_st = _cmg_hook(t, features, targets)
    if _cmg_loss is not None:
        total_loss = total_loss + _cmg_loss
        kd_loss = kd_loss + _cmg_loss
```

## 2. Hook body (bicyc_lebt_apg.Appr._c092_competition_margin)

```
_hooks = getattr(self, "_h6_hooks", None)
_cfg   = getattr(_hooks, "cfg", None) if _hooks is not None else None
if not h6_c092_cmg.flag_enabled(_cfg): return None, None
if not self.lebt_active: return None, None
old_means, old_prec = self.means, self.covs_inverted
if old_means is None or old_prec is None or old_means.shape[0] < 1: return None, None
n_new = self.classes_in_tasks[-1]
if self._c092_task != t:
    self._c092_task = t
    self._c092_sum = zeros(n_new, S); self._c092_cnt = zeros(n_new)
    self._c092_stats = {batches, samples, violations, hinge_sum, d_own_sum, d_old_min_sum, active=1}
update_running(self._c092_sum, self._c092_cnt, features.detach(), targets.detach(), n_new)
loss, st = competition_margin_loss(features, targets, old_means, old_prec,
                                   self._c092_sum, self._c092_cnt)
if loss is None: return None, None
accumulate st into self._c092_stats
return MARGIN_WEIGHT * loss, st          # MARGIN_WEIGHT = 1.0
```

## 3. Loss (h6_c092_cmg.competition_margin_loss)

```
with no_grad:
    m_old = normalize(old_means)                 # (C,S)
    P_old = old_precision                        # (C,S,S)
    P_bar = mean_c P_old[c]                      # (S,S)
    m_run = normalize(run_sum / max(run_cnt,1))  # (n_new,S)
    valid_cls = run_cnt > 0
u = normalize(features)                          # (B,S), requires grad
diff    = u[:,None,:] - m_old[None,:,:]          # (B,C,S)
d_old   = einsum('bcs,csd->bcd', diff, P_old) * diff -> sum(-1)   # (B,C)
d_min   = min_c d_old                            # (B,)
own     = m_run[targets]                         # (B,S), detached
diff_own= u - own
d_own   = ((diff_own @ P_bar) * diff_own).sum(-1)                 # (B,)
hinge   = relu(d_own - d_min)                    # margin = 0
sel     = valid_cls[targets]
loss    = sum(hinge * sel) / max(sum(sel), 1)
```

Stats: samples = Σ sel, violations = Σ sel·1[hinge>0], hinge/d_own/d_old_min
sums over valid samples.

## 4. Telemetry (bicyc_lebt_apg.post_train_process)

```
_st = getattr(self, "_c092_stats", None)
if _st and _st["c092_cmg_samples"] > 0:
    rec = {event:"h6_c092_cmg", phase:"task_end", task:t, **_st,
           violation_frac, hinge_mean, d_own_mean, d_old_min_mean}
    self._apg_emit(rec); self._c092_stats = None
```
