# C094 — MRAA statement-level pseudocode

## 1. Module helpers (`src/approach/h6_c094_mraa.py`)

```
ENV_FLAG = "GLIA_H6_C094"
ANCHOR_WEIGHT = 1.0

FUNCTION flag_enabled(cfg):
    IF os.environ.get(ENV_FLAG, "") == "0": RETURN False
    RETURN bool(getattr(cfg, "use_mraa_anchor", False))

FUNCTION memory_referenced_anchor(z_new, z_old, old_means, normalize, weight=ANCHOR_WEIGHT):
    # shapes: z_new [B,S], z_old [B,S], old_means [C,S]
    IF any input not 2-D: RAISE ValueError
    IF z_new.shape != z_old.shape: RAISE ValueError
    IF old_means.shape[1] != z_new.shape[1]: RAISE ValueError
    IF old_means.shape[0] < 1 or z_new.shape[0] < 1: RAISE ValueError

    target_old = z_old.detach().to(device=z_new.device, dtype=z_new.dtype)
    means      = old_means.detach().to(device=z_new.device, dtype=z_new.dtype)

    IF normalize:
        u_new   = F.normalize(z_new, p=2, dim=-1, eps=1e-12)      # gradient path
        u_old   = F.normalize(target_old, p=2, dim=-1, eps=1e-12)
        u_means = F.normalize(means, p=2, dim=-1, eps=1e-12)
    ELSE:
        u_new, u_old, u_means = z_new, target_old, means

    s_new = u_new @ u_means.t()                  # [B, C], differentiable
    WITH no_grad:
        s_old = u_old @ u_means.t()              # [B, C], detached target
    diff = s_new - s_old
    loss_raw = diff.pow(2).mean()                # mean over B*C pairs
    loss = weight * loss_raw
    WITH no_grad:
        stats = {mraa_samples: B, mraa_classes: C, mraa_pairs: B*C,
                 mraa_loss: loss_raw, mraa_absdiff_mean: mean(|diff|),
                 mraa_absdiff_max: max(|diff|)}
    RETURN loss, stats
```

## 2. Training hook (`bicyc_lebt.Appr._c094_mraa_term`)

```
FUNCTION _c094_mraa_term(self, t, z_new, z_old):
    hooks = getattr(self, "_h6_hooks", None)
    cfg   = getattr(hooks, "cfg", None) if hooks is not None else None
    IF NOT h6_c094_mraa.flag_enabled(cfg): RETURN None
    means = getattr(self, "means", None)
    IF means is None or means.shape[0] < 1: RETURN None

    IF getattr(self, "_c094_task", None) != int(t):
        self._c094_task = int(t)
        self._c094_stats = {c094_mraa_batches: 0.0, c094_mraa_samples: 0.0,
                            c094_mraa_pairs: 0.0, c094_mraa_loss_sum: 0.0,
                            c094_mraa_absdiff_sum: 0.0, c094_mraa_absdiff_max: 0.0,
                            c094_mraa_active: 1.0}

    TRY:
        loss, st = h6_c094_mraa.memory_referenced_anchor(
            z_new, z_old, means, bool(self.is_normalization),
            weight=h6_c094_mraa.ANCHOR_WEIGHT)
    EXCEPT Exception: print skip; RETURN None
    IF loss is None OR NOT torch.isfinite(loss): RETURN None

    acc = self._c094_stats
    acc[c094_mraa_batches]     += 1
    acc[c094_mraa_samples]     += st.mraa_samples
    acc[c094_mraa_pairs]       += st.mraa_pairs
    acc[c094_mraa_loss_sum]    += st.mraa_loss
    acc[c094_mraa_absdiff_sum] += st.mraa_absdiff_mean
    acc[c094_mraa_absdiff_max]  = max(acc[c094_mraa_absdiff_max], st.mraa_absdiff_max)
    RETURN loss
```

## 3. Loss integration inside `bicyc_lebt.Appr._distill_routed`

```
# at top of _distill_routed (LEBT-active, t > 0, ctl.P_A is not None):
WITH no_grad:
    z_old = self.old_model(images)
...
z_new = features                      # identity-view backbone feature tensor
...
L_new2old = ...                       # parent coordinate anchor through D_g (unchanged)
L_old2new = ...                       # parent adapter objective (unchanged)
... L_cycle_new, L_cycle_old, L_pair, L_engram (unchanged) ...
_mraa_term = None
_mraa_fn = getattr(self, "_c094_mraa_term", None)
IF _mraa_fn is not None:
    _mraa_term = _mraa_fn(t, z_new, z_old)
lam_bi = float(self.lambda_bi) * (task/bh/frac scale)        # unchanged
kd = lam_bi * (L_new2old + L_old2new)
   + lambda_cycle * (L_cycle_new + L_cycle_old)
   + lambda_pair * L_pair
IF L_tctc_geom is not None: kd += tctc_geom * L_tctc_geom
IF L_engram   is not None: kd += ecaf_leng * L_engram
IF _mraa_term is not None: kd = kd + _mraa_term              # NEW (fixed weight 1.0)
RETURN base_loss + kd, kd
```

Pre-LEBT tasks take `_distill_bidirectional_raw -> super().distill_bidirectional`
(official BiCyc) and never reach `_distill_routed`; MRAA is therefore active only on
LEBT-active tasks (t >= LEBT onset), which is where the P3 thin cells live.

## 4. Task-end telemetry (`bicyc_lebt_apg.Appr.post_train_process`)

```
_mraa_st = getattr(self, "_c094_stats", None)
IF _mraa_st and _mraa_st.c094_mraa_batches > 0:
    TRY:
        rec = {event: "h6_c094_mraa", phase: "task_end", task: int(t)}
        rec.update(_mraa_st)
        nb = max(_mraa_st.c094_mraa_batches, 1)
        rec.c094_mraa_loss_mean    = _mraa_st.c094_mraa_loss_sum    / nb
        rec.c094_mraa_absdiff_mean = _mraa_st.c094_mraa_absdiff_sum / nb
        self._apg_emit(rec)                  # written to apg diag JSONL
        print("[c094-mraa] task ...")
    EXCEPT: print skip
    self._c094_stats = None
```

## 5. Config registration

```
table["H6-AR"] = dict(..., use_mraa_anchor=True)        # Controller variant
table["H6-AR-MRAA"] = dict(table["H6-AR"])              # identical alias
VARIANT_TO_MODE["H6-AR-MRAA"] = "qmc_gaussian_closure"
candidate_h6_config_ids() includes "H6-AR-MRAA"
H6InvariantConfig.use_mraa_anchor: bool = False         # appended last
```
