# C033 Research Specification — Boundary-covariant LEBT slow-operator transport

Task: `evolve_C033_01_733993a2`; generation 1; worktree base `c7032156761d231220a568ef25ccfca748b83e0b` (algorithmically C015 `7dfec3241f237c271ae61f773497d01d52c36b6f` plus harness-only changes). C032 `bfb30903025057e1a1683ecf45e2d8ba07811b37` is a completed failed sibling, not inherited code. The mechanism below is named **BOST** (Boundary Operator Slow-state Transport). It acts only when `GLIA_H6_VARIANT=H6-AR`.

## 1. Research Question

Can the persistent LEBT slow covariance operator be kept in the same feature coordinates as the transported old-class sufficient statistics, so that each boundary composes protection in a common frame rather than mixing historical scatter from older frames with the current `Sig`? The target is not another basis replacement, covariance gauge, mask reallocation, or APG recalibration. The target is the state-transition law of `C_slow`, which is consumed by `v_old`, `v_new`, `ca_old`, `ca_new`, both spectral routers, and both cycle objectives at every LEBT boundary.

The observed C032 failure is terminal coverage, P0 7/10 and P3 15/20 despite six positive signed aggregates. The source-level question is whether a frame-mixing state update is a repairable cause of heterogeneous old-task loss, without suppressing new-task acquisition. The assigned direction-D clue is used in its temporal-composition aspect, not as a mandate to repeat C007/C012/C017/C022 basis changes.

## 2. Historical Evidence

**Verified identities and immutable observations.** Snapshot `ms_35782e30fdf98c24`: all 40 manifest files and four core hashes passed; `history_ref` resolves inside that snapshot. Charter SHA256 is `f7c4a68e0156c72ff2ce4cc391f8966e6c18fa2cd5061b57433af8cfaa72e916`; protocol SHA256 is `603da8a05f5a59fd04ed555f48d9a7f9d48be834eccde1ba19d88e13700de5c3`. Worktree HEAD was clean and equal to base `c7032156761d231220a568ef25ccfca748b83e0b`; its algorithm source diff from C015 is empty.

C032 evidence commit `7e725366c4bda290384acc2cfe0e8f87198a75b1` directly reports P0 deltas `(d_A_last,d_A_inc,d_F_last)=(+1.480,+0.554147,+1.630)`, coverage 7/10; P3 `(+1.610,+1.053877,+0.260)`, coverage 15/20. Against C015, P0 terminal changes are `[+0.8,+0.7,-0.4,0.0,0.0,-0.4,-0.5,-0.4,-0.2,+0.4]`; P3 changes are `[-2.4,-1.6,-1.4,-0.2,+1.2,+1.2,-1.2,-1.0,-0.2,-0.6,-1.0,+1.0,-1.4,+0.2,+1.2,+0.6,-1.2,+0.6,-0.2,+0.4]`. C032 P3 therefore lost net terminal accuracy on 12 tasks and gained on eight; this is not evidence that its closure improved the intended P3 coverage. The bundle has only generic `apg/lebt/pgq/pgq_eval` counters; its raw-write activation and downstream Fisher change cannot be graded from that retained evidence. C032 has no 30ep/200ep result.

C015 passed 10ep with coverage 8/10 and 16/20 but failed 30ep with P0 `d_F_last=-0.43`, coverage 5/10 and P3 coverage 13/20. Its raw covariance trace and old-SNR trajectory are observations, not proof that scalar covariance scale is causal; C016's gauge and C019's affine covariance replacement failed. C012 actually dispatched whitened Fisher with ordered QR and still produced negative P0/P3 `A_last` and `A_inc` at 10ep. C017 basis inertia reduced coverage and lacked serialized activation evidence; C022 SNR mask reweighting left P3 coverage 15/20. C018's approximate APG K transport and C023's exact K reset also failed to solve coverage; therefore this proposal does not transport or reset APG state. C027's cycle gradient connectivity and C028-C031's inverse/readout/A-objective variants are also excluded from this candidate.

**Source facts driving the new hypothesis.** In base `lebt_controller.py:793-905`, `Sig_n` is the normalized mean current `covs_raw`, while `C_slow <- tau*C_slow+(1-tau)*Sig_n` persists an ambient 64x64 covariance-like matrix without any adapter/Jacobian transform. `bicyc_lebt.py:1490-1552` transports means and `covs_raw` through `A_g` at every routed boundary. `pgq_state.py:341-427` maps an old Gaussian cloud by the adapter, including its nonlinear residual; state moments are detached. `lebt_controller.py:910-945` projects this mixed-frame `C_slow` into both current bases, and `:1002-1031` forms `P_A/P_D`; `:1170-1181` weights cycle residuals by its derived profiles. The routed adapter wrapper at `lebt_controller.py:383-390` is `A_g(x)=x+(A(x)-x)P_A` (row-vector convention). `LEBTController` itself is a `torch.nn.Module` and `C_slow` is not registered as a buffer.

**Interpretations, not facts.** C032's task changes beginning after the first four unchanged stages are compatible with altered downstream LEBT routing, but do not isolate whether means, raw covariance, `C_slow`, or the Fisher basis caused them. The new mixed-frame failure model is a testable hypothesis. No claim is made that C032 proved raw covariance coherence harmful generally, or that basis rotation is established as the primary bottleneck.

## 3. Scientific Hypothesis

**BOST hypothesis:** The persistent LEBT slow operator should obey the same first-order covariance pushforward law as the old Gaussian state across a boundary. Let `J_c` be the Jacobian of the trained routed adapter at old class centre `mu_c`. The operator carried into the next frame should be the unbiased covariance of `{J_c z}` for `z` sampled from the old slow Gaussian, not the old ambient matrix numerically reused in a new coordinate system. Replacing only this carried term by a deterministic, unbiased QMC second-moment estimate should reduce frame-composition error and heterogeneous old-task loss while preserving C015's transport estimator, current-task supervision, and acquisition.

This is materially different from C016 (scalar stored-covariance gauge), C019 (replace stored Gaussian covariance by a ridge affine surrogate), C018 (APG event covariance with eight-point local transport), and C017 (smoothing basis directions). BOST changes neither stored means/covariances nor basis construction; it transports the *LEBT persistent operator* through the actual nonlinear `A_g` Jacobian at the same old-class centres used for QMC transport. It does not inherit C032's pre-onset raw-covariance assignment: at base, pre-onset `covs_raw` remains unchanged exactly as C015.

Two design restrictions are deliberate. First, C_slow is updated once at the end of a boundary, after adapter training and QMC state write, so the next task sees a current-frame historical operator. Second, the Jacobian is evaluated at class centres, not at all N=10000 quadrature points; this is a documented local approximation, not falsely described as the exact nonlinear covariance pushforward. The falsification criteria explicitly test its approximation magnitude and long-horizon effects.

## 4. Mathematical Formulation

Let `C_t in R^{S x S}` be `C_slow` after boundary `t`, `S=64`, `tau=1/2`. At boundary `t`, after `A_g` is trained and old Gaussian moments are written, define current raw within-class scatter

`Sig_t = (1/n_t) sum_{c<n_t} covs_raw[c]`, `N_t = Sig_t / max(tr(Sig_t),1e-8)`.

For the first LEBT build (`C_t` absent), retain exactly `C_t=N_t`. For subsequent builds, the base uses `C_t <- tau C_{t-1}+(1-tau)N_t`. BOST instead constructs `C_t <- tau T_t(C_{t-1})+(1-tau)N_t`, where `T_t` is computed from the **current** boundary's just-trained adapter and old-class centres. The recurrence is initialized at the first successful adaptation and is not activated by task number. The current adapter maps the pre-adaptation C_slow frame to the post-adaptation frame; using a previous boundary's adapter would apply the wrong transformation and is forbidden.

For each old class centre `mu_c`, evaluate the Jacobian of the routed adapter on that boundary:

`J_c[i,j] = d A_g(mu_c)[i] / d mu_c[j]`, shape `[S,S]`, float32, detached.

Let `Z in R^{N x S}` be the already-existing PGQ design, with `N=10000`, empirical mean `zbar` and unbiased covariance `Cov(Z)`. Let `L=CholeskyPSD(C_{t-1})` using the exact existing `safe_cholesky_pgq` jitter/fallback ladder. Define deterministic particles `X_n=Z_n L^T`, `n=1..N`. The mean-free transported second-moment estimator is

`Y_{n,c}=X_n J_c^T`,

`T_t(C_{t-1}) = (1/n_t) sum_c [ (1/(N-1)) sum_n (Y_{n,c}-ybar_c)^T(Y_{n,c}-ybar_c) ]`.

Equivalently, using the row-vector convention,

`Q_c=(Z-zbar) J_c^T`, `T_t=1/n_t sum_c Q_c^T Q_c/(N-1)`.

This is exactly `mean_c J_c Cov(Z) J_c^T` up to floating-point reduction order, with no mean and no additional covariance floor in the estimator. Symmetrize only once as `T_t <- (T_t+T_t^T)/2`. For linear `A_g(x)=xW`, `J_c=W` for every class, hence `T_t=C_{t-1}` exactly (within `atol=2e-5,rtol=2e-5` after float32 operations). For zero covariance, the estimator is zero. For identity `J_c=I`, it equals `C_{t-1}`. These are strong unit-oracle properties, not accuracy claims.

At pre-onset boundaries use the official unwrapped adapter `A`; at routed boundaries use `A_g=LEBTController.wrap(adapter,"A")`, with `P_A` fixed for the boundary. This preserves actual `x + residual @ P_A` Jacobian semantics. For a diagonal adaptation strategy, use the same estimator; no separate covariance approximation is invented. If `n_old=0`, return `None` and do not initialize persistent BOST state.

If Cholesky fallback is needed, the transformed operator is the covariance of the *returned SPD factor* rather than the original PSD matrix; record `fallback=True` and `jitter` as in the existing QMC state. Non-finite `C`, `J`, `L`, or `T` raises an error only in H6-AR; there is no silent replacement by identity. Rank deficiency is allowed and is not artificially repaired beyond the existing safe-Cholesky policy. The expected operator is PSD up to floating-point error; diagnostics report the minimum eigenvalue and asymmetry but no extra positive-eigenvalue clipping changes its mathematical value.

## 5. Algorithm Specification

1. Construct `Appr` normally. Add `self._c033_slow_state={"updates":0,"last_transport":None}` to `LEBTController`. The current boundary's Jacobian bank is a temporary local `[n_old,S,S]` tensor consumed immediately; it is not carried to the next boundary. Do not add trainable parameters or optimizer state.
2. Keep pre-task `LEBTController.build` exactly as base. It consumes `C_slow`, which after every completed adaptation has already been aligned to the post-adaptation feature frame by the current adapter.
3. In `_adapt_unrouted_quadrature`, train the official adapter exactly as base. After the existing per-class QMC state-write block has fully exited (at method indentation), compute `J_c` of `adapter` at `old_means[c]` with autograd enabled, then apply the common BOST commit using `A=adapter`. The Jacobian calculation is detached only on return and does not optimize the adapter.
4. In `_adapt_routed`, train `A_g` exactly as base and retain its `P_A` wrapper. After the existing per-class QMC state-write block has fully exited (at method indentation), compute `J_c` of `A_g` at `old_means[c]` with autograd enabled, then commit using that same wrapper.
5. At commit, read the current `self._lebt.C_slow`. If it is `None`, `n_old=0`, or the feature dimension is not 64, do not create a pending update. Otherwise compute `T(C_slow)` from the saved design and the just-computed Jacobians, form `Sig_n` from the already-written current `covs_raw`, and blend with `tau=self._lebt.tau`.
6. At an early eligible adaptation with `C_slow=None` (normally task 1), record initialization and leave it None. At the first LEBT build, `build` initializes `C_slow=Sig_n` exactly as base. At every adaptation where C_slow exists, transport it immediately with the **current** just-trained adapter bank, blend with current `Sig_n` using `tau`, and discard the bank after the commit. Do not transport during `build`, reuse an earlier boundary's bank, or apply two transports.
7. A non-None C_slow always has a current just-computed bank at commit; no cold-start historical-bank state exists. If that current bank is missing, malformed, or nonfinite, fail closed for H6-AR. `c033_bank_age=0` on every normal commit, documenting that only the current boundary's bank is used.
8. Emit the current boundary's complete BOST record through the existing `LEBTController.glial_diag(t)` path, which `create_distributions` serializes into `lebt_s0.jsonl`. Include the current transport counters in that record.
9. Keep the state for the lifetime of `Appr`; it is not reset at task start or evaluation. No change to IUSM/checkpoint behavior is allowed: QMC already rejects unsupported checkpoint resume. If a future checkpoint path is enabled it must fail closed unless BOST state is serialized.

## 6. H6 Integration

**Files to change:** `src/approach/lebt_controller.py`, `src/approach/bicyc_lebt.py`, `src/approach/glia61/config.py`. Tests are written by the Research Engineer, suggested as `tests/test_h6_c033_slow_operator_transport.py`; the pre-existing `tests/test_h6_ar_foundation.py` is already inconsistent with the evolved C015 configuration and must not be rewritten to conceal it. `fsccl74/run_h6_reset.py` requires no change because it already serializes `GLIA_DIAG_PATH` through `create_distributions`.

- `H6InvariantConfig`: append `use_boundary_slow_operator_transport: bool=False`; H6-AR config sets it true, every other configuration false. No variant key changes.
- `LEBTController.__init__`: initialize `self._c033_slow_state={"updates":0,"last_transport":None}`.
- Add module-level pure implementation helpers:
  - `c033_jacobian_bank(A_map, centres)` returns `[n,S,S]`.
  - `c033_transport_slow_cov(operator, jacobians, design, epsilon=1e-12)` returns transported operator and diagnostic dictionary.
  - `LEBTController.c033_commit(old_means, jacobians)` performs the recurrence with the current bank and then discards it.
- `bicyc_lebt.Appr._adapt_unrouted_quadrature` and `_adapt_routed`: after the existing QMC moment-write `with torch.no_grad():` block has fully exited, compute the Jacobian bank with autograd enabled, then call `self._lebt.c033_commit(old_means, bank)` inside the helper's new no-grad scope. The helper must be gated on the config and `self._pgq is not None`; legacy calls have zero new computation.
- `LEBTController.build`: no formula changes. `glial_diag` copies all `c033_*` keys from the current task's build record, or the pending commit diagnostics if no build occurred. `create_distributions` continues writing this record after official distribution creation, with no new runner interface.
- Call chain: `fsccl74/run_h6_reset.py -> main_incremental -> bicyc_lebt_apg.Appr -> bicyc_lebt.Appr.pre_train_process -> LEBTController.build`; backbone `distill_bidirectional -> _distill_routed -> ctl.wrap`; boundary `adapt_distributions -> _adapt_{unrouted,routed} -> c033_commit`; evaluation remains `patch_eval_official -> official Appr.eval -> official_metrics.compute_official_metrics`.
- Counters: `c033_centre_jacobians` (number computed), `c033_transport_applied` (0/1), `c033_commit_count`, `c033_qmc_points`, `c033_cholesky_fallback`, `c033_cholesky_jitter`, `c033_fro_before`, `c033_fro_after`, `c033_relative_change`, `c033_mean_jac_norm`, `c033_max_jac_norm`, `c033_psd_min_eig`, `c033_asymmetry`, `c033_slow_trace`, `c033_current_trace`, and `c033_bank_age`. All are diagnostic only and never read by a loss or a routing decision.

## 7. Tensor Contract

- `old_means`: `[n_old,S]`, stored device, detached float32. `centres` must be a clone to avoid mutation during adaptation.
- `A_map`: callable `[B,S]->[B,S]`; `adapter` or `A_g`. `P_A` is `[S,S]` detached float32 on the same device, not a differentiable variable.
- `J`: `[n_old,S,S]`, float32, same device, no gradient retained. Row-vector map has `Y=J @ X` column semantics, equivalently `Y_row=X_row @ J.T`.
- `operator`: `[S,S]`, float32, detached; symmetric PSD up to numerical tolerance.
- `Z`: existing PGQ `[N,S]` float32 design, transferred to the Jacobian device through `self._pgq._Z_on(device)`; no new random draw and no global RNG consumption.
- `L`: `[S,S]` float32 lower Cholesky factor from `safe_cholesky_pgq(operator)`.
- `X`: `[N,S]` float32 `Z @ L.T`. `Q_c`: `[N,S]` `X @ J[c].T`.
- `T`: `[S,S]` float32 mean of unbiased second moments, `Q_c.T @ Q_c/(N-1)`. Computation may be chunked over classes, never silently subsampled.
- `current_covs_raw`: `[n_current,S,S]`; `Sig_n`: `[S,S]` normalized by trace. All commit writes are under `torch.no_grad()`.
- Return values are detached. No autograd edge from any stored state into `C_slow`, `P_A`, `P_D`, adapter training, model training, or evaluation. Diagnostics convert scalars to Python `float/int/bool` after `.item()`.

## 8. Pseudocode

The following is statement-level pseudocode; names intentionally match the real implementation surface.

```python
# h6_invariant_ops.py (dataclass, appended field)
use_boundary_slow_operator_transport: bool = False

# glia61/config.py: H6-AR only
cfg.use_boundary_slow_operator_transport = True


# lebt_controller.py
def c033_jacobian_bank(A_map, centres):
    centres = centres.detach().float().clone()
    if centres.ndim != 2 or centres.shape[0] == 0:
        return None
    n, S = centres.shape
    if S != 64:
        raise RuntimeError("C033 requires the registered 64-D feature state")
    bank = torch.empty((n, S, S), dtype=torch.float32, device=centres.device)
    for c in range(n):
        x = centres[c:c + 1].detach().requires_grad_(True)
        y = A_map(x)
        if y.shape != x.shape:
            raise RuntimeError("C033 adapter input/output shape mismatch")
        for i in range(S):
            grad = torch.autograd.grad(
                outputs=y[0, i], inputs=x, grad_outputs=torch.ones_like(y[0, i]),
                retain_graph=True, create_graph=False, only_inputs=True)[0]
            bank[c, i, :] = grad[0].detach().float()
        # Explicitly release all per-centre graph references before next centre.
        del x, y, grad
    if not torch.isfinite(bank).all():
        raise RuntimeError("C033 non-finite centre Jacobian")
    return bank.detach()


@torch.no_grad()
def c033_transport_slow_cov(operator, jacobians, design, epsilon=1e-12):
    # Import safe_cholesky_pgq locally in implementation to avoid module cycles.
    from approach.pgq_state import safe_cholesky_pgq
    if operator is None or jacobians is None:
        return None, {"c033_transport_applied": 0}
    C = operator.detach().float()
    J = jacobians.detach().float()
    Z = design.detach().float().to(device=J.device)
    n, S, S2 = J.shape
    if C.shape != (S, S) or S != S2 or Z.ndim != 2 or Z.shape[1] != S:
        raise RuntimeError("C033 invalid slow-operator/Jacobian/design shape")
    if Z.shape[0] < 2 or not torch.isfinite(C).all() or not torch.isfinite(J).all():
        raise RuntimeError("C033 non-finite or undersized transport input")
    C = 0.5 * (C + C.t())
    L, jitter, fallback = safe_cholesky_pgq(C)
    X = Z @ L.t()
    T = torch.zeros((S, S), dtype=torch.float32, device=J.device)
    jac_norm_sum = 0.0
    jac_norm_max = 0.0
    for c in range(n):
        Q = X @ J[c].t()
        T += Q.t() @ Q / float(Z.shape[0] - 1)
        norm = float(torch.linalg.matrix_norm(J[c], ord="fro").item())
        jac_norm_sum += norm
        jac_norm_max = max(jac_norm_max, norm)
    T /= float(n)
    T = 0.5 * (T + T.t())
    if not torch.isfinite(T).all():
        raise RuntimeError("C033 non-finite transported slow covariance")
    diag = {
        "c033_transport_applied": 1,
        "c033_centre_jacobians": int(n),
        "c033_qmc_points": int(Z.shape[0]),
        "c033_cholesky_fallback": bool(fallback),
        "c033_cholesky_jitter": float(jitter),
        "c033_fro_before": float(torch.linalg.matrix_norm(C, ord="fro").item()),
        "c033_fro_after": float(torch.linalg.matrix_norm(T, ord="fro").item()),
        "c033_relative_change": float(torch.linalg.matrix_norm(T-C, ord="fro").item()
            / max(float(torch.linalg.matrix_norm(C, ord="fro").item()), epsilon)),
        "c033_mean_jac_norm": jac_norm_sum / float(n),
        "c033_max_jac_norm": jac_norm_max,
        "c033_psd_min_eig": float(torch.linalg.eigvalsh(T).min().item()),
        "c033_asymmetry": float((T-T.t()).abs().max().item()),
    }
    return T.detach(), diag


# LEBTController.__init__
self._c033_slow_state = {"updates": 0, "last_transport": None}


@torch.no_grad()
def LEBTController.c033_commit(self, old_means, jacobians):
    appr = self.appr
    cfg = getattr(getattr(appr, "_h6_hooks", None), "cfg", None)
    if not bool(getattr(cfg, "use_boundary_slow_operator_transport", False)):
        return None
    if jacobians is None or old_means is None or old_means.shape[0] == 0:
        return None
    state = self._c033_slow_state
    if self.C_slow is None:
        # First eligible adaptation: no historical slow operator exists yet.
        state["last_transport"] = {
            "c033_transport_applied": 0,
            "c033_centre_jacobians": int(jacobians.shape[0]),
            "c033_qmc_points": int(appr._pgq.N),
            "c033_commit_count": int(state["updates"]),
            "c033_bank_age": 0,
        }
        return dict(state["last_transport"])
    # Current adapter maps the pre-adaptation C_slow frame to the post-adaptation frame.
    design = appr._pgq._Z_on(jacobians.device)
    transported, diag = c033_transport_slow_cov(
        self.C_slow, jacobians, design)
    # This executes after the normal old-state writes, so covs_raw is current.
    Sig = appr.covs_raw[:int(old_means.shape[0])].detach().float().mean(0)
    Sig = 0.5 * (Sig + Sig.t())
    Sig_n = Sig / torch.diagonal(Sig).sum().clamp_min(1e-8)
    updated = self.tau * transported + (1.0-self.tau) * Sig_n
    updated = 0.5 * (updated + updated.t())
    if not torch.isfinite(updated).all():
        raise RuntimeError("C033 non-finite C_slow commit")
    self.C_slow = updated.detach()
    diag.update({
        "c033_commit_count": int(state["updates"] + 1),
        "c033_bank_age": 0,
        "c033_slow_trace": float(torch.diagonal(updated).sum().item()),
        "c033_current_trace": float(torch.diagonal(Sig_n).sum().item()),
    })
    state["updates"] += 1
    state["last_transport"] = diag
    # Put into the build record for glial_diag serialization; no in-memory-only evidence.
    if self.records:
        self.records[-1].update(diag)
    return diag


# bicyc_lebt.py, shared helper used at both adaptation sites.
# No no_grad decorator: c033_jacobian_bank needs autograd for its local Jacobians.
# c033_commit internally detaches every state write under torch.no_grad().
def _c033_finish_slow_transport(self, old_means, adapter_or_A_g):
    cfg = getattr(getattr(self, "_h6_hooks", None), "cfg", None)
    if not bool(getattr(cfg, "use_boundary_slow_operator_transport", False)):
        return None
    bank = c033_jacobian_bank(adapter_or_A_g, old_means)
    with torch.no_grad():
        return self._lebt.c033_commit(old_means, bank)

# In _adapt_unrouted_quadrature: place this call AFTER the entire existing
# `with torch.no_grad():` moment-write block has exited, at method indentation.
self._c033_finish_slow_transport(old_means, adapter)
# In _adapt_routed: same placement AFTER that block has exited, at method indentation.
# The helper computes the bank with autograd enabled, then commits under no_grad.
self._c033_finish_slow_transport(old_means, A_g)
```

`_c033_finish_slow_transport` has **no** `no_grad` decorator: `c033_jacobian_bank` must run with autograd enabled for its local Jacobians. Only `c033_commit` is called inside `torch.no_grad()`; the bank and every state update are detached. This distinction is mandatory. `glial_diag` merges `self._c033_slow_state["last_transport"]` into its returned record when present, including `c033_diag_complete=True`; missing required fields for an eligible H6-AR boundary raises a telemetry error rather than silently claiming activation.

## 9. State Lifecycle

`self._c033_slow_state` is created at `LEBTController` initialization with zero updates and no last-transport record. On an early eligible adaptation with no `C_slow`, no operator is transported. At every later eligible adaptation, exactly one transport and blend occurs using the current boundary's Jacobian bank. `C_slow` retains its original lifetime and is never reset at evaluation or by `build`. The temporary bank is discarded after commit; `c033_bank_age` remains zero and `updates` is cumulative.

The state is not an optimizer buffer, is not trainable, and has no task-ID or task-count parameter. No state is read from or written to disk by BOST. Existing QMC `IUSM=1` rejection remains unchanged; a checkpoint/resume attempt outside that supported path must raise rather than silently lose the Jacobian bank. `bank_age` is a lifecycle diagnostic, not a task-position input: normal commits always use a fresh current-boundary bank with age zero, and a missing current bank with non-None C_slow fails closed. Unit fixtures should construct the state explicitly and test reset-to-initial behavior only when constructing a fresh `Appr`.

## 10. Invariants

- `H6-AR` retains `GLIA_H6_VARIANT`, QMC-GC mode, `whitened_centers_fisher`, `fisher_reg_rel=0.05`, `fisher_cover=0.90`, C015 APG support refresh, C009 separability gate, all `lambda_bi`, cycle and APG parameters, budgets, seeds, protocol and B0 identity.
- Every non-H6-AR variant has the flag false and takes no new Jacobian, design, or state-write path. In particular `QMC-GC`, `QMC-GC-C003`, legacy, and clean-foundation behavior must remain numerically unchanged.
- C032's `use_synchronous_raw_moment_closure` is **not** introduced into the H6-AR configuration. Pre-onset `covs_raw` stays at base C015 semantics. This candidate does not claim to isolate C032's failed repair.
- Stored `means`, `covs`, `covs_raw`, class hops, QMC cloud hashes, adapter warm start, optimizer/scheduler, gradients, and `P_A/P_D` wrapper arithmetic are unchanged apart from the downstream effect of the modified `C_slow`.
- Official `patch_eval_official`, BiCyc Bayes readout, canonical `acc_tag`, and `src/official_metrics.py` remain untouched. No telemetry enters training or evaluation decisions.
- No task-ID/task-position/future-information branch, old-image replay, external controller, new loss, new trainable parameter, or protocol-specific coefficient is introduced. The fixed 64-D check is a registered architecture tensor invariant, not task conditioning.
- Existing tests expecting historical clean-foundation equality must not be weakened. Add a new C033 isolation assertion that disabling only `use_boundary_slow_operator_transport` recovers the inherited C015 config.

## 11. Numerical Constraints

Use float32 for Jacobian and operator math, with autocast disabled for `safe_cholesky_pgq`. The existing design has `N=10000>S=64`; assert `N>=2` and finite values. Use unbiased denominator `N-1`, never `N`. `Sig_n` denominator uses the existing `1e-8` clamp. Transport comparison denominator uses `max(fro(C),1e-12)`. Do not add a covariance gauge, ridge, rank cutoff, arbitrary eigenvalue clipping, identity fallback, or extra noise. `safe_cholesky_pgq` may return its documented SPD fallback; record its jitter and fallback exactly. Symmetrize `C` before factorization and `T` after estimation. Report minimum eigenvalue, accepting small negative roundoff but failing any NaN/Inf. A severely negative eigenvalue (`<-1e-5 * max(1,fro(T))`) is an implementation/factorization anomaly, not a reason to silently clip.

Jacobian autograd must run with gradients enabled even though the bank is detached on return. The current adapter or `A_g` is used once per class centre and no training gradient is accumulated. BOST consumes the already-fixed design `Z`, preserving run seed and avoiding all random operations. Complexity is `O(n_old*N*S^2 + n_old*S^3)` per boundary (for the current 64-D network) and memory is `O(N*S + n_old*S^2)`; chunk class loop rather than constructing `[n_old,N,S]`.

## 12. Verification Contract

The Research Engineer must implement these tests, with independent hand-derived or linear-algebra oracles, and run them on the isolated base-plus-payload server environment. Do not run formal training for verification.

1. `test_c033_identity_jacobian_preserves_covariance`: `A(x)=x`, non-diagonal SPD `C`, at least 3 centres, existing small fixture design or deterministic `[N,S]` whitened design. Assert `T` equals `C` within `atol=2e-5,rtol=2e-5`; fallback false; applied=1; `Q` uses `N-1`.
2. `test_c033_linear_row_vector_convention`: `A(x)=xW` with a non-symmetric `W`, plus optional bias. Assert `J=W` (up to `1e-5`) and `T=W C W^T`, not `W^T C W`, within `2e-5`. Check no mean term is included.
3. `test_c033_routed_wrapper_jacobian`: use a known nonlinear residual `R(x)=x+0.1*tanh(x)@B` and fixed non-identity `P_A`; independently differentiate `x+(R(x)-x)@P_A`, assert the helper's bank equals the analytic Jacobian and transport equals the direct `Q.T@Q/(N-1)` result.
4. `test_c033_first_commit_then_one_step_recurrence`: start `C_slow=None`, first commit records initialization and does not change C_slow; set current `C_slow` and next raw covariance, second commit asserts `C_new=0.5*T(C_old)+0.5*Sig_n` using the new boundary's current Jacobian bank, no bank persistence or double transport.
5. `test_c033_current_sig_uses_written_raw_state`: set `covs_raw` to a known non-isotropic matrix and assert `Sig_n=Sig/tr(Sig)` with current shape `[n,S,S]`; no stale `old_covs` is read.
6. `test_c033_zero_rank_and_cholesky_fallback`: zero `C` yields zero `T`; singular PSD `C` does not NaN and reports any actual fallback/jitter. Nonfinite C/J raises; no identity fallback.
7. `test_c033_no_grad_state_and_no_training_gradient`: fixture adapter parameters have no BOST gradient, state has `requires_grad=False`; the adapter's normal MSE training path is unchanged by invoking commit.
8. `test_c033_config_isolation_and_legacy_noop`: H6-AR flag true; C015 and QMC-GC-C003 false; disabling only the new flag restores inherited C015 config; other variants allocate no bank and call no transport.
9. `test_c033_serialized_diag`: after an eligible commit and `glial_diag`, require all listed `c033_*` keys, finite numeric values, `c033_centre_jacobians=n_old`, `c033_qmc_points=N`, `c033_transport_applied=1` on the second and later commits, `c033_commit_count>0`, and no missing `last_transport` evidence.
10. `test_c033_no_future_or_task_conditioning`: changing the numeric task label while keeping tensors fixed produces identical transport, no new RNG state consumption, and no access to test/future loaders.

Local CPU pure-tensor tests can cover formulas and state lifecycle; server `/home/hxz/miniconda3/envs/jittor_env/bin/python` must additionally verify Jittor/PyTorch compatibility, actual `LEBTSpectralTransport` wrapper Jacobian, dispatch/config import, and `lebt_s0.jsonl` serialization. No GPU training is authorized. The immutable evidence requirement for formal experiments is complete candidate-specific JSONL at every post-initial adaptation, not generic diag counts.

## 13. Failure Conditions

**Engineering errors (A class):** wrong Jacobian orientation, use of `A` instead of `A_g` after onset, missing `create_graph`/`retain_graph` handling, autograd accidentally disabled, shape/device/dtype mismatch, `N` denominator error, omitted bias/wrapper term, reading old `covs_raw` before the existing write, double transport, in-memory-only diagnostics, or a flag accidentally enabled outside H6-AR. These must be fixed against Sections 4/7/8/12 without scientific revision. A singular factor returning the existing documented SPD fallback is not itself a bug.

**Scientific/design issues (B class):** the centre-Jacobian estimator produces a materially different covariance from the direct nonlinear QMC second moment in the relevant regime and the approximation cannot be defended; first-order transport makes the state inconsistent in a way that contradicts the objective; the required bank lifecycle changes algorithm behavior across checkpoint/resume; or the mechanism conflicts with the existing `C_slow` semantics in a way not expressible without changing basis/loss rules. If measurements show the estimator is mostly zero, nonfinite, or so distorted that the mathematical hypothesis is untestable, stop and escalate rather than tuning a strength parameter. Any formal gate failure is Controller-owned evidence and does not authorize the engineer to alter the hypothesis.

## 14. Falsification Criteria

- Eligible second-and-later boundary records are absent, or `c033_transport_applied=0`, or `c033_centre_jacobians` differs from `n_old`: activation claim fails; this is first an observability/dispatch defect, not scientific falsification.
- The centre-Jacobian transport is nonzero but `c033_relative_change` is approximately zero at every boundary and direct nonlinear covariance change is also negligible: the proposed mechanism is inert and cannot explain coverage changes.
- At 10ep seed0, any of the six signed deltas is `<=0`, P0 coverage `<8/10`, or P3 coverage `<16/20`: the candidate fails the strict objective, even if aggregates improve.
- Relative to C015, a broad old-task loss or newest-task-only gain, without improvement in age-indexed terminal retention, weakens the claim that frame alignment repairs composition error.
- At 30ep, P0/P3 coverage remains below 8/10 and 16/20, P0 `d_F_last<=0`, or terminal loss grows across successive boundaries: reject durability of this exact state-transition mechanism; no 10ep success is sufficient evidence.
- At 200ep, either seed has coverage below threshold or any two-seed mean signed delta is non-positive: reject long-horizon robustness. In particular, a lack of reduction in `c033_relative_change`/state drift together with terminal coverage loss would directly contradict the hypothesized mechanism chain.
- If direct comparison shows centre-Jacobian transport fails to approximate actual mapped-cloud covariance materially while terminal metrics worsen, falsify the local-Jacobian formulation, not merely its implementation.

## 15. Expected Mechanism

BOST intervenes at `C_slow` rather than at readout covariance or a new objective. The intended chain is:

`A_g` boundary change -> centre-Jacobian pushforward of historical slow scatter -> historical and current within-class scatter share coordinates -> `v_old/v_new` and `ca` consolidation represent consistent old/new energy -> `P_A/P_D` and cycle weights stop accumulating a coordinate-mixing component -> old Gaussian readout retention improves across tasks -> terminal coverage and `A_last/F_last` improve without a direct plasticity penalty, preserving `A_inc`.

For long horizons, the prediction is that `C_slow` remains a trace-one PSD current-frame operator and the operator's boundary-accumulated frame mismatch does not compound as raw ambient matrices. Expected observable outcomes are nonzero centre-Jacobian updates at each boundary, finite bounded operator traces, and improved early/old-task terminal coverage at 30ep/200ep relative to the C015 trajectory. Risks are that local Jacobians underrepresent nonlinear curvature, that the first-order operator remains only an approximation, and that the true bottleneck is elsewhere (Fisher basis, APG support, or mean support extrapolation). These risks are not hidden by a new regularizer; they are explicitly measured and falsifiable.

<!-- WORKER_CARD_BODY_BEGIN -->
# C033: Boundary-covariant LEBT slow-operator transport

## Scientific hypothesis

The persistent LEBT slow covariance operator is mixed with current transported scatter without being transformed across feature boundaries. C033 transports its historical term with the Jacobian of the actual routed adapter at each stored old-class centre, using the existing deterministic QMC design, then blends it with current `Sig_n` as before. The intended result is lower coordinate-composition error without changing acquisition, Gaussian state moments, basis selection, APG, or evaluator.

## Failure model and historical evidence

C032 had six positive 10ep aggregates but P0/P3 coverage only 7/10 and 15/20; relative to C015 it lost P3 terminal accuracy on 12 of 20 tasks. Its retained generic counters cannot measure raw-write activation or downstream effects. C015 itself passed 10ep but failed 30ep with P0 `d_F_last=-0.43`, coverage 5/10 and P3 13/20. These observations support heterogeneous terminal retention as the target, not a causal claim that raw covariance coherence is the sole defect.

Base `lebt_controller.py` updates `C_slow <- tau*C_slow+(1-tau)*Sig_n` while `bicyc_lebt.py` transports old-class means/covariances through `A_g`; no transform is applied to `C_slow`. This source-level coordinate mismatch motivates BOST. C012's ordered-QR Fisher basis, C017's basis inertia, C022's mask reweighting, C016/C019 covariance interventions, and C018's APG K transport are not repeated. C032's raw-moment assignment is not inherited; pre-onset semantics remain C015's.

## Mechanism and mathematical design

At each completed adaptation, compute `J_c=dA_g(mu_c)/dmu_c` at every old centre. With the existing whitened QMC design `Z`, factor `C_slow=L L^T` via the existing safe Cholesky policy and form `X=Z L^T`, `Q_c=X J_c^T`. Set

`T(C)=mean_c Q_c^T Q_c/(N-1)`,

then `C_slow <- tau*T(C_slow)+(1-tau)*Sig_n` with `tau=0.5`, where `Sig_n` is trace-normalized current `covs_raw`. The first eligible boundary with no C_slow only records initialization; every boundary with an existing C_slow transports once using the current adapter bank and then discards that bank. Linear maps give the exact law `T(C)=W C W^T`; the actual routed wrapper is used after onset. All state updates are detached and use no new random draws.

## Causal path and non-redundancy

Current-frame historical scatter is projected into the existing old/new bases, so consolidation, `P_A/P_D`, and cycle weights can preserve old geometry without mixing it with older coordinates. Unlike basis substitutions, this leaves `U_old` and its Fisher formula untouched; unlike covariance gauges, it changes no stored Gaussian covariance; unlike APG K transport, it changes no APG state; unlike QMC centre or readout projection closures, it changes no mapped cloud or official decision path. It is a single state-transition intervention with no stacked loss.

## Falsifiable predictions

Every eligible later boundary must serialize nonzero centre-Jacobian transport, complete QMC-point and fallback diagnostics, and finite PSD statistics. P0/P3 10ep must retain all six strictly positive deltas and reach at least 8/10 and 16/20 terminal coverage. Long-horizon success requires improved old/task-age retention at 30ep and 200ep, not merely newest-task gains or positive aggregates. Any non-positive required delta, insufficient per-seed coverage, or broad terminal loss despite verified transport rejects this exact mechanism. Material failure of centre-Jacobian covariance to approximate direct mapped-cloud covariance specifically rejects the local approximation.

## Verification plan

Unit oracles must cover identity and non-symmetric linear maps, routed nonlinear Jacobian orientation, unbiased QMC second moments, first/second commit recurrence, current raw-state normalization, zero/singular covariance, detached state, H6-AR-only isolation, and complete serialized diagnostics. Server CPU checks must additionally verify the real routed wrapper, configuration dispatch, and JSONL evidence. Formal experiments and Gate decisions remain exclusively Controller-owned.
<!-- WORKER_CARD_BODY_END -->
