# C089 — RGC-APG version-bound pseudocode

```
# ---------------------------------------------------------------------------
# State (created in bicyc_lebt_apg.Appr.__init__ when H6-AR flag or alias)
# ---------------------------------------------------------------------------
RGCTracker:
    dim = S (64)
    window = 10
    version = 0                      # monotonic run-wide, increments on install
    steps = 0                        # current-task observed steps
    a, b, pool = per-class count/sum/second-moment stats for global ids 0..99
    snapshot = None                  # immutable RGCSnapshot or None

RGCSnapshot (frozen):
    version, parent, composed, D, R, M, H, gamma, rank_a, rank_b,
    cosines, telemetry (read-only mapping)
    all ndarray fields writeable=False

Appr fields:
    _rgc_tracker, _rgc_active_snapshot, _rgc_batch_counter,
    _rgc_task, _rgc_bound_batches, _rgc_parent_only_batches,
    _rgc_version_mismatches

# ---------------------------------------------------------------------------
# Task boundary
# ---------------------------------------------------------------------------
pre_train_process(t, trn_loader):
    super().pre_train_process(t, trn_loader)      # APG state initialized/kept
    if _rgc_tracker is not None:
        _rgc_tracker.reset_task()                 # clear stats + snapshot; keep version
        _rgc_active_snapshot = None
        _rgc_task = t
        _rgc_bound_batches = 0
        _rgc_parent_only_batches = 0
        _rgc_version_mismatches = 0
        emit h6_rgc_task_reset(task=t, tracker_version=version)

# ---------------------------------------------------------------------------
# Build immutable window snapshot (called only after a full window)
# ---------------------------------------------------------------------------
build_snapshot(parent, stats_a, stats_b, stats_pool, version):
    validate parent is finite square symmetric (rel err <= 1e-8) and SPD
    for h in (a, b):
        present = classes with count >= 2
        if len(present) < 2: raise unavailable
        S_w,h = sum_c (Q_c - s_c s_c^T / n_c)
        means_h, weights_h = per-class means, counts
        center = weighted mean of means_h
        S_b,h = sum_c n_c (mu_c - center)(mu_c - center)^T
        ridge = 0.1 * tr(S_w,h) / S
        A_h = S_w,h + ridge I
        M_h = A_h^{-1/2} S_b,h A_h^{-1/2}
        eigendecompose M_h; keep positive eigenvalues
        raw_h = A_h^{-1/2} V_h ; QR -> orthonormal U_h (drop zero-rank cols)
        if rank == 0: raise unavailable
    cross = U_a^T U_b = L diag(sigma) R^T  (SVD, sigma in [0,1])
    for each singular value sigma_i:
        v_i = (U_a L_i + U_b R_i) / sqrt(2 (1 + sigma_i))
    V = columns v_i ; verify V^T V = I (err <= 1e-6)
    D = V diag(sigma^2) V^T ; R = I - D
    validate 0 <= eig(D) <= 1 (tol 1e-8)
    gamma = clip(tr(D) / max(1, min(C_a - 1, C_b - 1, S)), 0, 1)
    compute S_w,pool from pool stats
    A = S_w,pool + 0.1 * tr(S_w,pool)/S I
    M = S * A^{-1/2} / tr(A^{-1/2})      # SPD, tr(M)=S
    H = I + gamma * R (M - I) R
    validate H SPD (eig > 0)
    Hs = H^{1/2}
    composed_raw = Hs @ parent @ Hs
    validate symmetry (<=1e-8) and SPD of composed
    freeze parent, composed, D, R, M, H (writeable=False)
    return frozen RGCSnapshot(version, ..., telemetry)

# ---------------------------------------------------------------------------
# Tracker window update: ONLY after optimizer.step() and APG state update
# ---------------------------------------------------------------------------
RGCTracker.observe_after_step(features, targets, parent):
    last_install_error = ""
    validate shapes [B,S], global targets in [0,99]
    if not finite(features):
        last_install_error = "nonfinite_features"; snapshot=None; steps=0; reset stats
        return None
    add features[::2], targets[::2] to stats_a
    add features[1::2], targets[1::2] to stats_b
    add features, targets to stats_pool
    steps += 1
    if steps % window != 0:
        return None
    next_version = version + 1
    try:
        snap = build_snapshot(parent, stats_a, stats_b, stats_pool, next_version)
    except Exception as exc:
        last_install_error = type(exc).__name__ + ":" + str(exc)
        snapshot = None                      # fail closed to live parent
        reset stats
        return None
    snapshot = snap
    version = next_version
    reset stats
    return snap

# ---------------------------------------------------------------------------
# Per-batch parent operator and batch snapshot binding
# ---------------------------------------------------------------------------
Appr._current_parent_operator():
    P = super()._current_operator()          # APG operator (and base transforms)
    if fusion_arm != "lebt_apg_transport_aware": return P
    [apply task_proj if enabled; apply blend = apg_blend * frac_gain;
     apply old-class projector P_old = I - proj * Q_eff Q_eff^T and mix]
    return P                                 # exact H6 parent P_t

Appr._current_operator():
    P = _current_parent_operator()           # live P_t for THIS batch
    tracker = _rgc_tracker
    if tracker is None or tracker.snapshot is None:
        _rgc_active_snapshot = None
        return P
    _rgc_batch_counter += 1
    try:
        snap = bind_parent(tracker.snapshot, P, _rgc_batch_counter)
    except Exception as exc:
        _rgc_active_snapshot = None
        emit h6_rgc_fail_closed(reason, tracker_version, batch_id)
        return P                             # fail closed to live parent
    _rgc_active_snapshot = snap
    return copy(snap.composed)

bind_parent(snapshot, parent, batch_id):
    validate parent shape, finite, symmetric, SPD
    Hs = snapshot.H^{1/2}
    composed = sym(Hs @ parent @ Hs)
    validate symmetric and SPD
    telemetry = copy(snapshot.telemetry); add batch_id and spectra
    freeze parent, composed
    return RGCSnapshot(same version, D/R/M/H/gamma, new parent/composed, telemetry)

# ---------------------------------------------------------------------------
# Routing and exact backward
# ---------------------------------------------------------------------------
train_backbone loop (bicyc_apg.py), per batch:
    P_np = self._current_operator()          # binds live parent to window snapshot
    features = self.model(images)
    features_cls, features_kd, probes = self._route_features(features, t, P_np)
        -> if gate open and features.requires_grad:
             P = tensor(P_np, device, dtype)
             features_cls = self._route_gradient(features, P, probe_cls)
             features_kd  = features.view_as(features)   # identity KD path
    compute cls_loss, total_loss, kd_loss ...
    total_loss.backward()
    ...
    optimizer.step()
    self._apg_event.update(h_np); self._apg.form(h_np, q)   # APG state update
    if _rgc_tracker is not None:
        _rgc_after_optimizer_step(features.detach(), targets.detach(),
                                  t, epoch, batch_idx, len(trn_loader))

Appr._route_gradient(features, P, probe):
    snap = _rgc_active_snapshot; tracker = _rgc_tracker
    if snap is None or tracker is None:
        if tracker is not None: _rgc_parent_only_batches += 1
        return super()._route_gradient(features, P, probe)
    _rgc_bound_batches += 1
    if snap.version != tracker.version:
        _rgc_version_mismatches += 1
        raise RuntimeError("RGC snapshot/tracker version mismatch before backward")
    if not allclose(P.cpu().float().numpy(), snap.composed, rtol=0, atol=2e-6):
        raise RuntimeError("RGC routed tensor does not match captured batch snapshot")
    probe.update(snap.telemetry)
    probe["rgc_snapshot_version"] = snap.version
    probe["rgc_tracker_version_at_bind"] = tracker.version
    probe["rgc_version_match"] = 1
    probe["rgc_snapshot_batch_id"] = snap.telemetry["rgc_batch_id"]
    probe["rgc_route_used"] = 1
    return route_gradient_snapshot(features, snap, probe, operator=P)

route_gradient_snapshot(features, snapshot, probe, operator):
    if operator is None: operator = tensor(snapshot.composed, device, dtype)
    operator = operator.detach()
    D = tensor(snapshot.D, device, dtype).detach()
    if probe is not None:
        probe.setdefault(rgc_snapshot_version, snapshot.version)
        probe.setdefault(rgc_snapshot_batch_id, snapshot.telemetry["rgc_batch_id"])
        probe.setdefault(rgc_version_match, 1)
        probe.setdefault(rgc_route_used, 1)
    return _RGCGradient.apply(features, operator, D, probe)

_RGCGradient:
    forward(ctx, x, operator, D, probe):
        ctx.save_for_backward(operator, D)   # exact immutable batch tensors
        ctx.probe = probe
        return x.view_as(x)
    backward(ctx, grad_output):
        operator, D = ctx.saved_tensors
        g_in = grad_output.detach().float()
        g_out = grad_output @ operator.T     # exact routed gradient
        if ctx.probe is not None:
            compute and store rgc_ce_energy_d_in/out, r_in/out,
            rgc_ce_cosine, rgc_ce_norm_ratio using saved D and R=I-D
        return g_out, None, None, None

_rgc_after_optimizer_step(features, targets, task, epoch, batch_idx, num_batches):
    global_targets = targets.cpu().numpy() + task_offset[task]
    parent = _current_parent_operator()      # post-step/APG parent
    installed = tracker.observe_after_step(features.cpu().numpy(), global_targets, parent)
    if installed is not None:
        emit h6_rgc_window_install(version, ranks, classes, cosines, tr_D, gamma,
                                   M/H spectra, symmetry/SPD checks)
    elif tracker.last_install_error:
        emit h6_rgc_window_rejected(reason)
    if epoch == nepochs - 1 and batch_idx == num_batches - 1:
        emit h6_rgc_task_binding_summary(tracker_version, rgc_bound_batches,
             rgc_parent_only_batches, rgc_version_mismatches, rgc_observation_steps)

# ---------------------------------------------------------------------------
# APG batch record integration
# ---------------------------------------------------------------------------
_apg_batch_record(...):
    ... base fields ...
    rec.update({k: v for k, v in probe_cls.items() if k.startswith("rgc_")})
    return rec
# train_backbone emits batch record on every batch while _rgc_tracker is not None
```
