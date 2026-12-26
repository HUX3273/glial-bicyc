# C053 — RAH pseudocode (statement level)

## A. `radial_equalize_features(features, eps=1e-6)`

```
INPUT:  features  [B, D] tensor (float32, any device)
        eps       positive float
1. if features.ndim != 2: raise ValueError
2. if not all(isfinite(features)): raise FloatingPointError
3. norms      = linalg_vector_norm(features, ord=2, dim=1)          # [B]
4. mean_norm  = norms.mean()                                        # scalar, differentiable
5. safe       = clamp_min(norms, eps)                               # [B]
6. scale      = mean_norm / safe                                    # [B], differentiable
7. equalized  = features * scale.unsqueeze(1)                       # [B, D], every row norm = mean_norm
8. if not all(isfinite(equalized)): raise FloatingPointError
9. with no_grad:
       n = norms.detach().float()
       stats = {
         batch             : B,
         mean_norm         : float(mean_norm.detach()),
         norm_cv           : std(n, unbiased=False) / max(mean_norm, 1e-12),
         scale_min         : float(scale.detach().min()),
         scale_max         : float(scale.detach().max()),
         nonunit_fraction  : mean(|scale.detach() - 1| > 1e-3),
         zero_rows         : count(n <= eps),
       }
OUTPUT: (equalized, stats)
```

## B. `CE.forward(features, T)` with the RAH switch

```
INPUT:  features [B, D], T [B] integer labels
1. if self.radial_equalize:
       (f_in, stats) = radial_equalize_features(features)
       with no_grad: accumulate_rah_stats(self._rah_acc, stats)
   else:
       f_in = features                      # parent path, bit-identical
2. logits = self.head(f_in)                 # Linear(D -> local_C), unchanged
3. loss   = cross_entropy(logits, T, label_smoothing=self.smoothing)
4. return (loss, logits)
```

`CE.rah_stats()` returns `summarize_rah_stats(self._rah_acc)` (averages of the
accumulated sums; an empty accumulator returns zeros with `calls = 0`).

## C. Wiring on the H6-AR LEBT-routed path

```
# bicyc_lebt_apg.Appr.__init__
self._c053_rah_active = False
self._c053_criterion   = None

# bicyc_lebt_apg.Appr.pre_train_process(t, trn_loader)
super().pre_train_process(t, trn_loader)          # sets self.lebt_active, builds LEBT/APG
...
self._c053_rah_active = rah_enabled(self._h6_cfg, self.lebt_active)
     where rah_enabled(cfg, lebt_active) =
         (cfg is not None) and bool(lebt_active) and bool(cfg.use_readout_aligned_ce)
self._c053_criterion = None

# bicyc_apg.Appr.train_backbone(t, ...)
_rah = bool(getattr(self, "_c053_rah_active", False))
criterion = self.criterion(local_C, self.S, self.device,
                           smoothing=0.0, radial_equalize=_rah)
if _rah:
    self._c053_criterion = criterion
...
for each batch:
    features = self.model(images)
    features_cls, features_kd, ... = self._route_features(features, t, P_np)
    cls_loss, logits = criterion(features_cls, targets)     # RAH inside CE when _rah
    total_loss, kd_loss = self.distill_bidirectional(t, cls_loss, features_kd, ...)
    total_loss += alpha * loss_ac(features_cls, beta)        # unchanged, un-equalised forward
    total_loss.backward(); clip_grad_norm_(flat_params, 1.0); optimizer.step()

# bicyc_lebt_apg.Appr.post_train_process(t, trn_loader)
super().post_train_process(t, trn_loader)
if self._c053_rah_active:
    stats = self._c053_criterion.rah_stats() if criterion is not None else zeros
    emit JSONL to apg_s*.jsonl:
        {"event": "c053_rah", "phase": "task_end", "task": t, "rah_enabled": 1,
         "criterion_present": 0|1, "calls": ..., "batches": ..., "mean_norm_mean": ...,
         "norm_cv_mean": ..., "scale_min": ..., "scale_max": ...,
         "nonunit_fraction_mean": ..., "zero_rows": ...}
    self._c053_criterion = None
```

## D. Feature-gradient identity (used by the gradient test)

```
for i in 1..B:
    r_i   = ||f_i||,  r_bar = mean_j r_j,  fhat_i = f_i / r_i
    g_i   = dL / df~_i
    dL/df_i = (r_bar / r_i) * (g_i - (g_i . fhat_i) fhat_i)
              + (1/B) * (sum_j (g_j . fhat_j)) * fhat_i
```

## E. Unchanged paths (invariants)

```
pre-LEBT tasks (lebt_active == False): _c053_rah_active == False
    -> criterion(radial_equalize=False) -> CE identical to parent
other H6 variants / legacy: cfg flag False or cfg None -> rah_enabled False
eval, covs_inverted, means, QMC transport, LEBT masks, APG operator,
L_new2old / L_old2new / cycles / SCC / loss_ac: untouched
```
