# C129 MGBR — statement-level pseudocode

## 1. Module state (on the Appr owner; reset at every task start)

    owner._mgbr_B          := max(1, len(dataset) // batch_size)   # batches per epoch
    owner._mgbr_ema        := None
    owner._mgbr_ref_sum    := 0.0
    owner._mgbr_ref_n      := 0
    owner._mgbr_ref        := None
    owner._mgbr_D          := 0.0
    owner._mgbr_batches    := 0
    owner._mgbr_dose_sum   := 0.0
    owner._mgbr_dose_min   := 1.0
    owner._mgbr_dose_last  := 1.0
    owner._mgbr_release_n  := 0
    owner._mgbr_bypass_dim := 0.0
    owner._mgbr_reported   := {}

## 2. dose_from_mastery(D)

    excess := max(0.0, D - 8.0)
    if excess <= 0.0:
        return 1.0
    m := 1.0 / (1.0 + (excess / 20.0)^2)
    return min(1.0, max(0.2, m))

## 3. update(owner, base_loss, bypass_dim)   # once per routed batch

    l := float(base_loss.detach())            # 0 if non-finite / negative
    if owner._mgbr_ema is None:
        owner._mgbr_ema := l
    else:
        owner._mgbr_ema := 0.95 * owner._mgbr_ema + 0.05 * l
    owner._mgbr_batches += 1
    if owner._mgbr_ref is None:               # first epoch: capture reference
        owner._mgbr_ref_sum += l
        owner._mgbr_ref_n   += 1
        if owner._mgbr_ref_n >= owner._mgbr_B:
            owner._mgbr_ref := max(owner._mgbr_ref_sum / owner._mgbr_ref_n, 1e-8)
        m := 1.0
    else:
        mu := clamp(1.0 - owner._mgbr_ema / max(owner._mgbr_ref, 1e-8), 0.0, 1.0)
        owner._mgbr_D += mu / float(owner._mgbr_B)
        m := dose_from_mastery(owner._mgbr_D)
    owner._mgbr_dose_sum  += m
    owner._mgbr_dose_min   := min(owner._mgbr_dose_min, m)
    owner._mgbr_dose_last  := m
    if m < 1.0 - 1e-9:
        owner._mgbr_release_n += 1
    if bypass_dim > 0:
        owner._mgbr_bypass_dim := bypass_dim
    return m

## 4. GatedBypassMap(base, P_D, m)

    init:
        self.base := base                      # parent LEBTSpectralTransport: y = x + (net(x)-x) P
        self.m    := m
        self.P    := detach(float(P_D))
        self.ImP  := I - self.P                # (S, S) PSD, eigenvalues 1 - M_D

    forward(x):
        y := self.base(x)                      # parent forward, unchanged
        if self.m >= 1 - 1e-12 or ImP is empty:
            return y
        d := x - x.detach()                    # exactly 0 in forward; gradient wrt x is I
        return y + (self.m - 1.0) * (d @ self.ImP)

    # value:      y (bit-identical to parent)
    # gradient:   d y / d x = (I - P_D) + J_D P_D + (m - 1)(I - P_D)
    #                        = m (I - P_D) + J_D P_D
    # parameter:  d y / d theta_D = J_D P_D   (identical to parent)

## 5. gate_map(base, P_D, m)

    if m >= 1 - 1e-12 or P_D is None:
        return base                            # exact parent object, no extra op
    return GatedBypassMap(base, P_D, m)

## 6. Hook A — bicyc_lebt.Appr.pre_train_process (after LEBT build)

    if flag_enabled(self._h6_hooks.cfg):
        B := 1
        ds := getattr(trn_loader, "dataset", None)
        bs := int(getattr(trn_loader, "batch_size", 0) or 0)
        if ds is not None and bs > 0:
            B := max(1, len(ds) // bs)
        elif hasattr(trn_loader, "__len__"):
            B := max(1, len(trn_loader))
        reset_task(self, B)

## 7. Hook B — bicyc_lebt.Appr._distill_routed

    ... (parent: t == 0 or ctl.P_A is None early return) ...
    z_old := old_model(images)  (no_grad)
    z_new := features
    if flag_enabled(cfg):
        m := update(self, base_loss, S - trace(ctl.P_D))     # try/except -> m = 1
    else:
        m := 1.0
    D_g := ctl.wrap(distiller, "D")
    if flag_enabled(cfg) and m < 1 - 1e-12:
        D_g := gate_map(D_g, ctl.P_D, m)
    A_g := ctl.wrap(adapter, "A")
    ... parent loss exactly as before with this D_g ...
    L_new2old = mean ||D_g(z_new) - z_old||^2
    kd = lam_bi * (L_new2old + L_old2new)
       + lambda_cycle * (L_cycle_new + L_cycle_old)
       + lambda_pair * L_pair
       + tctc + engram terms (unchanged)
    return base_loss + kd, kd

## 8. Hook C — bicyc_lebt.Appr.create_distributions (task end)

    ... parent body unchanged ...
    if flag_enabled(cfg):
        rec := {
            "event": "h6_c129_mgbr", "phase": "task_end", "task": t,
            "mgbr_active": 1,
            "mgbr_batches": batches,
            "mgbr_mastery_epochs": D,
            "mgbr_bypass_dim": bypass_dim,
            "mgbr_batches_delta": calls - prev_calls,
            "mgbr_dose_mean_delta": dose_sum_delta / calls_delta,
            "mgbr_dose_min_delta": min dose since last emission,
            "mgbr_dose_last_delta": last dose,
            "mgbr_release_frac_delta": release_n_delta / calls_delta,
            "mgbr_mastery_epochs_delta": D,
            "mgbr_ref_delta": l_ref,
        }
        self._apg_emit(rec)                  # try/except, never raises

## 9. Flag / config

    H6InvariantConfig.use_mastery_gated_bypass_release: bool = False   # appended last
    candidate_h6_config("H6-AR")["use_mastery_gated_bypass_release"] = True
    flag_enabled(cfg) := GLIA_H6_MGBR != "0" and bool(cfg.use_mastery_gated_bypass_release)
