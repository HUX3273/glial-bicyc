# C110 (H6-AR-RGF) — Statement-level pseudocode

## 1. Loss function `readout_geometry_fisher(features, targets, eps=1e-8)`

```text
INPUT features: (B, S) raw shared features (the memory/readout view)
INPUT targets:  (B,) integer current-task labels
IF features.ndim != 2: raise ValueError
IF targets.ndim != 1 OR len(targets) != B: raise ValueError
IF not isfinite(features).all(): raise FloatingPointError

z = features                          # preserve dtype / device
u = normalize(z, p=2, dim=-1, eps)    # unit-sphere readout view
feat_norm = mean(||z_i||_2).detach()

WITH no_grad:
    valid_classes = []
    counts = {}
    FOR c IN unique(targets):
        n_c = count(targets == c)
        IF n_c >= 2:
            valid_classes.append(c); counts[c] = n_c

stats = {rgf_active: 0, rgf_loss: 0, rgf_within: 0, rgf_between: 0,
         rgf_classes: 0, rgf_samples: 0, rgf_feat_norm: feat_norm}
IF len(valid_classes) < 2:
    RETURN (u * 0.0).sum(), stats     # zero, connected to graph

means = []; within_terms = []; valid_samples = 0
FOR c IN valid_classes:
    idx = (targets == c); n_c = count(idx); valid_samples += n_c
    mu_c = mean(u[idx], dim=0)
    m_c  = normalize(mu_c, p=2, dim=-1, eps)
    means.append(m_c)
    within_terms.append(mean(1 - sum(u[idx] * m_c, dim=-1)))

M = stack(means)                      # (K, S), each row unit norm
within  = mean(stack(within_terms))
gram    = M @ M.T
iu      = triu_indices(K, K, offset=1)
between = mean(1 - gram[iu[0], iu[1]])
loss    = within + between

stats.update({rgf_active: 1.0, rgf_loss: loss.detach(), rgf_within: within.detach(),
              rgf_between: between.detach(), rgf_classes: K,
              rgf_samples: valid_samples})
RETURN loss, stats
```

## 2. Production wiring in `bicyc_apg.Appr.train_backbone`

After the existing loss construction:

```text
cls_loss, logits = criterion(features_cls, targets)
total_loss, kd_loss = distill_bidirectional(..., base_loss=cls_loss,
                                            features=features_kd, ...)
[optional t==0 FP-CE terms unchanged]
IF alpha > 0:
    ac, _ = loss_ac(features_cls, beta)
    total_loss = total_loss + alpha * ac

# C110 RGF
_h6_cfg_rgf = getattr(self, "_h6_cfg", None)
IF getattr(_h6_cfg_rgf, "use_readout_geometry_fisher", False) AND features_kd.requires_grad:
    rgf_loss, rgf_stats = readout_geometry_fisher(features_kd, targets)
    rgf_w = getattr(_h6_cfg_rgf, "rgf_weight", 1.0)
    total_loss = total_loss + rgf_w * rgf_loss
    self._rgf_calls      += 1
    self._rgf_loss_sum   += rgf_loss.detach()
    self._rgf_within_sum += rgf_stats["rgf_within"]
    self._rgf_between_sum+= rgf_stats["rgf_between"]
    self._rgf_active_sum += rgf_stats["rgf_active"]
    IF batch_idx % 100 == 0 OR batch_idx == len(trn_loader) - 1:
        rec = {event: "h6_c110_rgf", task: t, epoch: epoch, batch: batch_idx,
               rgf_weight: rgf_w, rgf_calls: self._rgf_calls,
               rgf_loss_cummean: _rgf_loss_sum / calls,
               rgf_within_cummean: _rgf_within_sum / calls,
               rgf_between_cummean: _rgf_between_sum / calls,
               rgf_active_cummean: _rgf_active_sum / calls,
               **rgf_stats}
        self._apg_emit(rec)

total_loss.backward()
```

`features_kd` is the identity view of the raw shared tensor `z` returned by
`_route_features` (for `t == 0` it equals `features`), i.e. exactly the feature view
from which the class prototypes and the canonical readout are built. During the
existing early detached epochs (`features.requires_grad == False`) the term is skipped.

## 3. Configuration

```text
H6InvariantConfig: use_readout_geometry_fisher=False, rgf_weight=1.0   (appended last)
candidate_h6_config("H6-AR"): ... parent C074 fields ...,
                              use_two_view_flip_consistent_readout=True,
                              use_readout_geometry_fisher=True, rgf_weight=1.0
candidate_h6_config("H6-AR-RGF") = dict(candidate_h6_config("H6-AR"))  # exact alias
VARIANT_TO_MODE["H6-AR-RGF"] = "qmc_gaussian_closure"
run_h6_reset.py allowlists include "H6-AR-RGF"
```
