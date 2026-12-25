# C039 Statement-Level Pseudocode — TNSC

This is the authoritative algorithm specification. Python-like pseudocode is to be translated by the outer Research Engineer; no code in this file was executed by the Research Scientist. All new functions are in `src/approach/lebt_controller.py` unless explicitly stated. Existing function names/signatures are preserved.

## Constants and configuration

```python
C039_TRACE_EPS = 1e-12
C039_PSD_ATOL = 2e-5
C039_ASYM_ATOL = 1e-6
C039_TRACE_ATOL = 2e-5

# Append to H6InvariantConfig, preserving all existing fields:
use_qmc_slow_operator_transport: bool = False

# In candidate_h6_config("H6-AR") only:
use_qmc_slow_operator_transport = True
```

The enable predicate must require both the H6-AR variant and this flag. `legacy` and every other variant are disabled. `QuadratureState` is unchanged and remains the sole owner of the fixed Sobol/QMC design.

## Pure numeric helpers

```python
def c039_enabled(appr) -> bool:
    if os.environ.get("GLIA_H6_VARIANT", "legacy").strip() != "H6-AR":
        return False
    hooks = getattr(appr, "_h6_hooks", None)
    cfg = getattr(hooks, "cfg", None)
    return bool(cfg is not None and cfg.use_qmc_slow_operator_transport)


def c039_sym(M):
    return 0.5 * (M + M.transpose(-1, -2))


def c039_trace_normalize(M, eps=C039_TRACE_EPS):
    # M is detached float32 [S,S]. Return a new tensor; never mutate M.
    M = c039_sym(M.detach().float())
    trace = torch.diagonal(M, dim1=-2, dim2=-1).sum()
    if not bool(torch.isfinite(trace)):
        raise FloatingPointError("C039 non-finite operator trace")
    if float(trace) <= eps:
        raise RuntimeError("C039 cannot normalize a zero/near-zero operator")
    out = M / trace
    if not bool(torch.isfinite(out).all()):
        raise FloatingPointError("C039 non-finite normalized operator")
    return out, float(trace)


def c039_scalar_stats(C, T, Tn, after, stats):
    # Relative Frobenius changes use detached float32 tensors.
    Cn, _ = c039_trace_normalize(C)
    stats["c039_tnsc_shape_change_rel"] = float(
        torch.linalg.matrix_norm(Tn - Cn, ord="fro")
        / torch.linalg.matrix_norm(Cn, ord="fro").clamp_min(C039_TRACE_EPS))
    stats["c039_tnsc_frame_correction_rel"] = float(
        torch.linalg.matrix_norm(T - C, ord="fro")
        / torch.linalg.matrix_norm(C, ord="fro").clamp_min(C039_TRACE_EPS))
    stats["c039_tnsc_trace_before"] = float(torch.diagonal(C).sum())
    stats["c039_tnsc_trace_transport_raw"] = float(torch.diagonal(T).sum())
    stats["c039_tnsc_trace_transport_normalized"] = float(torch.diagonal(Tn).sum())
    stats["c039_tnsc_trace_after"] = float(torch.diagonal(after).sum())
    stats["c039_tnsc_psd_min_eig"] = float(torch.linalg.eigvalsh(c039_sym(after)).min())
    stats["c039_tnsc_asymmetry"] = float((after - after.t()).abs().max())
    return stats
```

## Full-support empirical QMC pushforward

```python
@torch.no_grad()
def c039_qmc_covariance_pushforward(A_g, old_covs, quadrature_state, device):
    """Return T=mean_c Cov(A_g(mu_c+Z L_c^T)) and compact diagnostics.

    A_g is the actual deployed routed LEBTSpectralTransport, already eval().
    old_covs is [C,S,S], pre-adaptation stored Gaussian covariances.
    quadrature_state is appr._pgq, qmc_gaussian_closure, owning fixed Z.
    The mean term is intentionally absent: C_slow is an energy/covariance
    operator, not a distribution mean. T is mathematically identical to the
    average per-class empirical covariance of the mapped full QMC cloud.
    """
    if A_g is None or old_covs is None or quadrature_state is None:
        raise RuntimeError("C039 requires A_g, old_covs and quadrature_state")
    if old_covs.ndim != 3 or old_covs.shape[-1] != old_covs.shape[-2]:
        raise ValueError("C039 old_covs must be [C,S,S]")
    n_classes, dim = int(old_covs.shape[0]), int(old_covs.shape[-1])
    if n_classes < 1 or dim < 1:
        raise ValueError("C039 requires at least one class and positive feature dimension")
    if not bool(torch.isfinite(old_covs).all()):
        raise FloatingPointError("C039 non-finite old covariance")
    if hasattr(A_g, "training") and bool(A_g.training):
        A_g.eval()
    Z = quadrature_state._Z_on(device).detach().float()
    if Z.ndim != 2 or int(Z.shape[0]) <= 1 or int(Z.shape[1]) != dim:
        raise ValueError("C039 QMC design must be [N>1,S]")
    if not bool(torch.isfinite(Z).all()):
        raise FloatingPointError("C039 non-finite QMC design")
    # Use the exact full-cloud route below rather than a centre Jacobian.
    # We do not need class means: adding a constant cannot change covariance.
    # A zero input still passes through the actual wrapper, preserving its
    # residual/nonlinear semantics up to a class-independent translation.
    centered_Z = Z - Z.mean(dim=0, keepdim=True)
    total = torch.zeros((dim, dim), dtype=torch.float32, device=device)
    jitter_count = 0
    fallback_count = 0
    jitter_max = 0.0
    for c in range(n_classes):
        Sigma_c = c039_sym(old_covs[c].detach().to(device=device, dtype=torch.float32))
        L_c, jitter, fallback = safe_cholesky_pgq(Sigma_c)
        jitter_count += int(float(jitter) > 0.0)
        fallback_count += int(bool(fallback))
        jitter_max = max(jitter_max, float(jitter))
        # Cov(A_g(Z L^T + constant)) is Cov(A_g(X_c)). For a completely
        # general nonlinear A_g, evaluate the actual cloud with its class mean
        # when available; see integration signature below for preferred form.
        R_c = A_g(centered_Z @ L_c.t())
        if R_c.ndim != 2 or tuple(R_c.shape) != (int(Z.shape[0]), dim):
            raise RuntimeError("C039 mapped QMC cloud has wrong shape")
        if not bool(torch.isfinite(R_c).all()):
            raise FloatingPointError("C039 non-finite mapped QMC cloud")
        R_c = R_c - R_c.mean(dim=0, keepdim=True)
        T_c = (R_c.t() @ R_c) / float(int(Z.shape[0]) - 1)
        total += c039_sym(T_c)
    T = c039_sym(total / float(n_classes))
    if not bool(torch.isfinite(T).all()):
        raise FloatingPointError("C039 non-finite transported operator")
    stats = {
        "c039_tnsc_n_classes": n_classes,
        "c039_tnsc_qmc_points": int(Z.shape[0]),
        "c039_tnsc_jitter_count": int(jitter_count),
        "c039_tnsc_fallback_count": int(fallback_count),
        "c039_tnsc_jitter_max": float(jitter_max),
    }
    return T.detach(), stats
```

### Required general-nonlinear clarification (normative, not optional)

The helper above shows the covariance-only translation fact. In production, use the following signature and full-cloud statements so there is no ambiguity for nonlinear maps:

```python
@torch.no_grad()
def c039_qmc_covariance_pushforward(A_g, old_means, old_covs, quadrature_state, device):
    # Validate old_means [C,S], old_covs [C,S,S], C>0, N>1 and finite inputs.
    # Use exactly the same A_g as the parent's state mapping.
    n_classes = int(old_covs.shape[0])
    dim = int(old_covs.shape[-1])
    Z = quadrature_state._Z_on(device).detach().float()
    total = torch.zeros((dim, dim), dtype=torch.float32, device=device)
    jitter_count, fallback_count, jitter_max = 0, 0, 0.0
    for c in range(n_classes):
        mu_c = old_means[c].detach().to(device=device, dtype=torch.float32)
        Sigma_c = c039_sym(old_covs[c].detach().to(device=device, dtype=torch.float32))
        L_c, jitter, fallback = safe_cholesky_pgq(Sigma_c)
        jitter_count += int(float(jitter) > 0.0)
        fallback_count += int(bool(fallback))
        jitter_max = max(jitter_max, float(jitter))
        X_c = mu_c.unsqueeze(0) + Z @ L_c.t()       # [N,S]
        Y_c = A_g(X_c)                               # actual routed map, no Jacobian
        if tuple(Y_c.shape) != (int(Z.shape[0]), dim):
            raise RuntimeError("C039 mapped cloud shape mismatch")
        if not bool(torch.isfinite(Y_c).all()):
            raise FloatingPointError("C039 non-finite mapped cloud")
        centered_Y = Y_c - Y_c.mean(dim=0, keepdim=True)
        T_c = (centered_Y.t() @ centered_Y) / float(int(Z.shape[0]) - 1)
        total += c039_sym(T_c)
    T = c039_sym(total / float(n_classes))
    stats = {
        "c039_tnsc_n_classes": n_classes,
        "c039_tnsc_qmc_points": int(Z.shape[0]),
        "c039_tnsc_jitter_count": jitter_count,
        "c039_tnsc_fallback_count": fallback_count,
        "c039_tnsc_jitter_max": jitter_max,
    }
    return T.detach(), stats
```

The second signature is authoritative. The first body is explanatory only and must not replace full-cloud evaluation in the production helper.

## Controller state and commit

```python
# In LEBTController.__init__, add only detached diagnostic state:
self._c039_tnsc_last_record = None
self._c039_tnsc_commit_count = 0


@torch.no_grad()
def c039_commit_slow_operator(controller, old_means, old_covs, A_g):
    """Transport an existing C_slow exactly once at an active boundary."""
    appr = controller.appr
    if not c039_enabled(appr):
        return None
    if old_means is None or old_covs is None or A_g is None:
        raise RuntimeError("C039 active boundary lacks old state or routed map")
    if int(old_means.shape[0]) != int(old_covs.shape[0]):
        raise ValueError("C039 old mean/covariance class count mismatch")
    n_old = int(old_covs.shape[0])
    pgq = getattr(appr, "_pgq", None)
    if pgq is None or pgq.mode != "qmc_gaussian_closure":
        raise RuntimeError("C039 requires the registered QMC-GC state")
    if controller.C_slow is None:
        # Pre-onset is intentionally parent-identical. This is a skip, not init.
        return {
            "c039_tnsc_applied": 0,
            "c039_tnsc_skip_reason": "missing_previous_slow_operator",
            "c039_tnsc_commit_count": int(controller._c039_tnsc_commit_count),
            "c039_tnsc_n_classes": n_old,
            "c039_tnsc_qmc_points": int(pgq.N),
            "c039_tnsc_diag_complete": True,
        }
    if appr.covs_raw is None or int(appr.covs_raw.shape[0]) < n_old:
        raise RuntimeError("C039 post-adapt raw covariance state is missing")

    C = c039_sym(controller.C_slow.detach().float())
    T, stats = c039_qmc_covariance_pushforward(
        A_g, old_means, old_covs, pgq, C.device)
    Tn, raw_trace_T = c039_trace_normalize(T)

    # Post-adapt unshrunk raw covariance in the new feature frame.
    Sig = appr.covs_raw[:n_old].detach().to(device=C.device, dtype=torch.float32).mean(dim=0)
    Sig = c039_sym(Sig)
    Sn, raw_trace_Sig = c039_trace_normalize(Sig)
    after = c039_sym(float(controller.tau) * Tn + (1.0 - float(controller.tau)) * Sn)

    stats = c039_scalar_stats(C, T, Tn, after, stats)
    stats["c039_tnsc_trace_current_raw"] = float(raw_trace_Sig)
    stats["c039_tnsc_trace_after_error"] = abs(stats["c039_tnsc_trace_after"] - 1.0)
    if not bool(torch.isfinite(after).all()):
        raise FloatingPointError("C039 non-finite updated C_slow")
    if stats["c039_tnsc_psd_min_eig"] < -C039_PSD_ATOL:
        raise RuntimeError("C039 final C_slow violates PSD tolerance")
    if stats["c039_tnsc_asymmetry"] > C039_ASYM_ATOL:
        raise RuntimeError("C039 final C_slow is not symmetric")
    if stats["c039_tnsc_trace_after_error"] > C039_TRACE_ATOL:
        raise RuntimeError("C039 final C_slow is not trace normalized")

    # Only this persistent state is modified. Do not touch means/covs/covs_raw,
    # model/adapter parameters, P_A/P_D, optimizers or class-hop counters.
    controller.C_slow = after.detach()
    controller._c039_tnsc_commit_count += 1
    stats.update({
        "c039_tnsc_applied": 1,
        "c039_tnsc_skip_reason": None,
        "c039_tnsc_commit_count": int(controller._c039_tnsc_commit_count),
        "c039_tnsc_diag_complete": True,
    })
    controller._c039_tnsc_last_record = dict(stats)

    # The build record for this task is already present. Merge for glial_diag;
    # do not append a duplicate basis record.
    for rec in reversed(controller.records):
        if int(rec.get("task", -1)) == int(getattr(controller, "_r1_task", -1)):
            rec.update(stats)
            break
    return dict(stats)
```

`old_means` is the same pre-adapt snapshot used in `_adapt_routed`; `old_covs` is the same pre-adapt covariance snapshot. `controller._r1_task` is set by the current build. If implementation uses an explicit `t` parameter instead, it must be the current adaptation task and the record lookup must match that value exactly.

## Appr integration (routed path)

```python
# In approach.bicyc_lebt.Appr, add:
@torch.no_grad()
def _c039_finish_slow_transport(self, old_means, old_covs, A_g):
    if not c039_enabled(self):
        return None
    # This helper is called only after normal _adapt_routed state writes.
    return self._lebt.c039_commit_slow_operator(old_means, old_covs, A_g)

# In _adapt_routed(t,trn_loader,val_loader), preserve every existing statement
# through the QMC state write and _pgq.record_task(...,"adapt",...). Then:
if c039_enabled(self):
    self._c039_finish_slow_transport(old_means, old_covs, A_g)

# Continue with existing shadow/ecafr/r358 diagnostics unchanged.
```

The call is after the loop writing `self.means`, `self.covs`, and `self.covs_raw`, and after `_pgq.record_task` so the parent's transport evidence is complete. `A_g` is still the actual routed map constructed before training and used for mapping. Do not use `adapter` (unwrapped), a newly created wrapper, or `self.adapter_module`. No second optimizer step or data pass is introduced.

## Pre-onset and disabled behavior

```python
# At pre-onset, C_slow is None. Do not call the commit and do not alter
# _adapt_unrouted_quadrature. If an explicit audit record is desired:
if c039_enabled(self) and self._lebt.C_slow is None:
    record = {
        "c039_tnsc_applied": 0,
        "c039_tnsc_skip_reason": "missing_previous_slow_operator",
        "c039_tnsc_commit_count": int(self._lebt._c039_tnsc_commit_count),
        "c039_tnsc_diag_complete": True,
    }
    self._lebt._c039_tnsc_last_record = record
# Do not write this skip to every pre-onset JSONL unless the evidence schema
# requires it; the active-boundary records are mandatory.
```

The simplest compliant implementation is routed-only and no pre-onset helper call. Disabled builds retain `self.C_slow = self.C_slow if None else tau*self.C_slow+(1-tau)*Sig_n` exactly.

## JSONL serialization

```python
# In LEBTController.glial_diag(t), after selecting the current task's
# basis_record from controller.records, add:
if c039_enabled(self.appr):
    matching = None
    for rec in reversed(self.records):
        if int(rec.get("task", -1)) == int(t) and "c039_tnsc_applied" in rec:
            matching = rec
            break
    if matching is None:
        # If this is an eligible LEBT-active boundary, fail closed.
        if basis_record is not None and int(basis_record.get("n_old", 0)) > 0:
            raise RuntimeError("C039 active boundary has no serialized transport record")
    else:
        required = (
            "c039_tnsc_applied", "c039_tnsc_commit_count",
            "c039_tnsc_n_classes", "c039_tnsc_qmc_points",
            "c039_tnsc_trace_before", "c039_tnsc_trace_transport_raw",
            "c039_tnsc_trace_transport_normalized", "c039_tnsc_trace_after",
            "c039_tnsc_shape_change_rel", "c039_tnsc_frame_correction_rel",
            "c039_tnsc_psd_min_eig", "c039_tnsc_asymmetry",
            "c039_tnsc_jitter_count", "c039_tnsc_fallback_count",
            "c039_tnsc_diag_complete",
        )
        for key in required:
            if key not in matching or matching[key] is None:
                raise RuntimeError("C039 incomplete diagnostic: " + key)
            if key not in ("c039_tnsc_diag_complete",) and not math.isfinite(float(matching[key])):
                raise RuntimeError("C039 non-finite diagnostic: " + key)
        for key in required + ("c039_tnsc_skip_reason", "c039_tnsc_jitter_max",
                               "c039_tnsc_trace_current_raw", "c039_tnsc_trace_after_error"):
            if key in matching:
                rec[key] = matching[key]
```

`rec` is the dict returned by `glial_diag(t)`; use the actual local variable name in source. Do not infer activation from a config flag alone. `create_distributions` already appends this record to `GLIA_DIAG_PATH` (`lebt_s<seed>.jsonl`) at `src/approach/bicyc_lebt.py:953-962`.

## Validation pseudo-oracles

1. For `A_g(x)=x`, whitened Z and two SPD matrices, helper T equals the average input covariance within 2e-5; identity and same pre/post covariances yield after equal to Sn.
2. For `A_g(x)=x W^T+b`, exact-whitened Z yields `T=mean W Sigma W^T`; b does not alter T.
3. For nonlinear `net` plus nonzero P_A, compare helper T against an independent direct loop over `Cov(A_g(mu_c+Z L_c^T))` within 2e-5.
4. Start C_slow with trace 3.0; verify after trace=1 and exact tau EMA, not 0.5*C+0.5*Sig_n.
5. Run two commits; verify counts 1 and 2 and separate same-task records. Skip before C_slow creation leaves state/count unchanged.
6. Disable flag and verify parent recurrence and zero additional A_g calls.
7. Verify NaN/Inf, wrong shapes, zero trace, N<=1 and missing QMC fail closed; safe-Cholesky fallback increments counters.
8. Verify all tensors are detached, no cloud is persisted, and same-task glial_diag serializes every required field.

Expected formal activation counts are one per LEBT-active boundary, 5 P0 and 15 P3 with the registered onset 5. These counts are diagnostic expectations, not task-ID-dependent algorithm branches.
