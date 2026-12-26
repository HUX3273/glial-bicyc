# C055 — USIA: Unit-Sphere Spectral Isotropy Anti-Collapse (Candidate A)

- **Candidate ID:** C055 (variant A, worktree index 0)
- **Parent lineage:** C015 / H6-AR (`7dfec3241f237c271ae61f773497d01d52c36b6f`), worktree base `d10a9abf20be8a63d05796aac8dc50b07b78c916`
- **Status:** research design (formal gates are Controller-owned)
- **Direction:** autonomous (no fixed direction assigned; ignores `binding:false` direction hint)

## 1. Problem and causal hypothesis

**Observed failure pattern (verified from canonical `acc_tag` matrices and prior postmortems).**
On the C015 lineage the binding failure is terminal per-task coverage at zero-margin tasks:
10ep seed0 C015 passes with P0 8/10 (+1.44/+0.469/+1.73), P3 16/20 (+1.94/+0.909/+0.74),
while its LEBT-era acquisition is systematically weak (P0 t5 diag -1.2, t9 -2.0; P3 t19 -2.6).
At 30ep seed0 C015 falls to P0 5/10 (+0.02/+0.268/-0.43) and P3 13/20 (+1.35/+0.346/+0.28);
C051 (SRWA) repeats the same 30ep collapse (P0 5/10, P3 13/20) with every P0 LEBT-era diag
delta negative (t5 -0.4, t6 -3.3, t7 -0.4, t8 -1.4, t9 -1.2). Meanwhile raw within-class
covariance trace grows P0 273.6 -> 605.2 (2.2x) and P3 325.8 -> 1984.6 (6.1x) at 30ep while
between-class scatter stays flat, and the raw-feature second moment (`s2_mean`) spans
4.41–15.42 across tasks (R10 ledger; C13 comments document 3.4x T10 / 6x T20 growth).

**Causal hypothesis (USIA).**
Backbone anti-collapse (`alpha * loss_ac(features_cls, beta)` in `train_backbone`) is the only
training-time variance regularizer of the live backbone. It is a canonical-coordinate Cholesky
hinge on *unnormalized* features:

    loss_ac(F) = -(1/D) * mean_k min(L_kk, beta),   L = chol(Cov(F) + 1e-6 I), beta = 1.0.

Three structural defects make it protocol- and budget-dependent:

1. **Hard gradient shut-off above beta.** `clamp(L_kk, max=beta)` has derivative 0 whenever
   `L_kk >= beta`. Once feature second moment grows along the chain (documented 3.4x–6x),
   every direction whose Cholesky scale exceeds 1 becomes *gradient-dead*: anti-collapse no
   longer opposes anisotropic collapse of the remaining small-eigenvalue directions, and in
   local tests on a 4x-scaled Gaussian cloud the parent feature gradient norm is exactly 0.0.
2. **Unbounded relative pressure below beta.** For `L_kk << 1` the Cholesky backprop contains
   `1/L_kk` factors, so the gradient concentrates on collapsed directions with exploding
   magnitude and, after global `clip_grad_norm_(flat_params, 1.0)`, can dominate the clipped
   update direction. On a rank-deficient covariance the parent `torch.linalg.cholesky` raises
   `LinAlgError` locally (no fallback in `bicyc.loss_ac`).
3. **Non-equivariant, scale-absolute target.** Cholesky diagonals depend on the arbitrary
   coordinate ordering of the 64-D feature basis and aim at an absolute variance `beta = 1.0`,
   mixing radial feature-norm variance (discarded by the unit-sphere readout) with tangent
   variance. A 5-class task (P3) has smaller batch covariance than a 10-class task (P0), so
   the same absolute floor applies stronger relative upward pressure on P3 — matching the
   observed 6.1x (P3) vs 2.2x (P0) trace inflation.

**Hypothesis statement.** Replacing backbone `loss_ac` on LEBT-routed tasks (`self.lebt_active`)
with a unit-sphere, trace-normalized, rotation-equivariant covariance-spectrum isotropy penalty

    L_USIA(F) = -gain / D * log det(I + M(F)),
    M(F) = D * S / (tr(S) + eps),  S = Cov(F / rms_detached(F)),

keeps a strictly non-zero, Lipschitz-bounded (`dL/dM = -(1/D)(I+M)^{-1}`, eigenvalues in
`[-1/D, 0]`) isotropic-spreading force at every feature scale, never crashes on singular
covariance, and improves LEBT-era acquisition (`diag`) and terminal coverage on both
protocols without touching retention losses, transport state, or the readout.

## 2. Mathematical derivation

Let `F in R^{B x D}` (`D = 64`) be `features_cls` entering the backbone loss. Define the
detached batch RMS scale `r = sqrt(mean(F^2)).detach()` and normalized features `Z = F / r`
(centered `Z_c = Z - mean_b Z`). Let `S = Z_c^T Z_c / (B - 1)` (PSD, `tr(S) >= 0`), and

    M = (D / (tr(S) + eps)) * S,   eps = 1e-6.

`M` is symmetric PSD with `tr(M) = D * tr(S)/(tr(S)+eps) <= D`; its eigenvalues `lambda_k >= 0`
satisfy `sum_k lambda_k = tr(M) ~ D`.

**Objective.** `L_USIA(F) = -(gain / D) * log det(I_D + M)`.

- **Properties of `phi(lambda) = -log(1 + lambda)`.**
  `phi` is strictly convex and decreasing; under the fixed trace constraint `sum_k lambda_k = D`,
  `sum_k -log(1 + lambda_k)` is minimized iff `lambda_1 = ... = lambda_D = 1` (Jensen:
  `(1/D) sum_k log(1 + lambda_k) <= log(1 + (1/D) sum_k lambda_k)` with equality iff all
  `lambda_k` equal). Thus minimizing `L_USIA` drives the normalized feature covariance
  spectrum toward isotropy while **never** increasing total trace beyond the unit-RMS budget.
- **Exact rotation equivariance.** For any orthogonal `Q`, `S(ZQ) = Q^T S(Z) Q` and
  `det(I + Q^T M Q) = det(I + M)`, so `L_USIA(FQ) = L_USIA(F)`. (Parent `loss_ac` changes by
  `7.7e-2` under a random orthogonal rotation on a local test cloud.)
- **Exact scale invariance of the value and homogeneity of the gradient.** For `c > 0`,
  `r(cF) = c r(F)`, `Z(cF) = Z(F)`, hence `L_USIA(cF) = L_USIA(F)` and by Euler homogeneity
  `grad L_USIA(cF) = (1/c) grad L_USIA(F)`. The parent `loss_ac` changes by `1.21e-1` under
  `c = 10` scaling and its gradient vanishes once `L_kk >= 1`.
- **Bounded, non-singular gradient.** `dL_USIA/dM = -(gain / D) (I + M)^{-1}`. Since
  `lambda_k(M) >= 0`, eigenvalues of `I + M` lie in `[1, 1 + tr(M)] <= [1, 1 + D]`, so
  `||dL/dM||_2 <= gain / D` and the objective is smooth and finite for every PSD `S`, including
  `S = 0` (constant or zero features: `M = 0`, `L = 0`, gradient = 0, finite) and rank-1
  covariances (no Cholesky factorisation is ever formed).
- **Gradient path through APG routing is preserved.** In `bicyc_apg.train_backbone`, CE and
  anti-collapse share `features_cls = route_gradient(features, P)` (forward identity, backward
  `P^T`). Replacing only the scalar `ac` keeps `features_cls` and therefore keeps the APG
  preconditioner applied to the anti-collapse gradient exactly as in parent.
- **Gain calibration (dimensionless constant).** On reference clouds (`D = 64`, `B = 256`,
  mixtures with within-class std 0.35–1.0 and anisotropic spectrum), the ratio
  `||grad_F loss_ac|| / ||grad_F L_USIA(gain=1)||` is 1.3–4.3. Setting the fixed universal
  constant `unit_sphere_ac_gain = 3.0` puts the USIA gradient norm at parity with the active
  parent `loss_ac` gradient across these reference clouds, while remaining non-zero (and
  decaying as `1/r`) where parent `loss_ac` is completely inactive. No protocol, task, class
  count, or budget enters this constant.

## 3. Mechanism path and code mapping

Active only when `self.lebt_active` is True and `H6InvariantConfig.use_unit_sphere_spectral_ac`
is True (enabled for `H6-AR` only; pre-LEBT tasks 0–4 remain bit-identical to C015 because
`self.lebt_active` is False there, and the anti-collapse gradient continues through the same
APG-routed `features_cls` tensor).

- **New module `src/approach/h6_c055_usia.py`**
  - `usia_enabled(cfg, lebt_active)` — pure gate.
  - `unit_sphere_spectral_ac(features, gain=3.0, eps=1e-6)` — computes `L_USIA` using
    `torch.linalg.slogdet(eye + M)[1]`; cast to float32; fails closed on non-finite input.
  - `unit_sphere_spectral_stats(features, eps=1e-6)` — detached diagnostics (`rms_scale`,
    `trace_s`, `trace_s_over_d`, `eig_min`, `eig_max`, `eig_cv`).
  - `backbone_ac_term(features, beta, cfg, lebt_active)` — returns `(ac, used_usia)`;
    when `usia_enabled` is False it returns `loss_ac(features, beta)[0]` unchanged (same tensor
    and graph as parent), otherwise `unit_sphere_spectral_ac(features, cfg.unit_sphere_ac_gain)`.
- **`src/approach/h6_invariant_ops.py`**: append `use_unit_sphere_spectral_ac: bool = False`
  and `unit_sphere_ac_gain: float = 3.0` at the end of `H6InvariantConfig` fields (preserves
  positional layout of existing fields).
- **`src/approach/glia61/config.py`**: `"H6-AR"` adds `use_unit_sphere_spectral_ac=True`
  (`unit_sphere_ac_gain` stays 3.0). No other config key changes; `FROZEN_H6_EFF` untouched.
- **`src/approach/bicyc_apg.py` (`train_backbone`)**: replace the 2-line `loss_ac` call with
  `backbone_ac_term(...)`; when active, accumulate detached per-batch diagnostics and, on
  `batch_idx == 0` of each epoch, measure the exact feature-gradient norm of `ac` (with
  `torch.autograd.grad(..., retain_graph=True)`) and of parent `loss_ac` on a detached clone;
  emit one `c055_usia` summary record per LEBT-active task via `self._apg_emit(...)`.
- **Untouched**: `L_new2old` / `L_old2new` / cycles / `L_pair`, `D_g` / `A_g` maps, LEBT masks
  and `C_slow`, QMC-GC transport and moment writes, APG operator `P`, adapter fit, readout
  state (`means`, `covs`, `covs_inverted`) and evaluator.

## 4. Invariants

1. Flag-off / legacy / `lebt_active=False` path: `backbone_ac_term` returns the parent
   `loss_ac(...)[0]` tensor and `train_backbone` arithmetic is bit-identical to C015.
2. USIA loss is finite for zero, constant, rank-1, and highly anisotropic feature matrices;
   gradient is finite; no Cholesky is called.
3. Exact orthogonal-rotation invariance and exact positive-scale value invariance (to fp32
   tolerance `<= 1e-5`), with gradient homogeneity `grad(cF) = grad(F)/c`.
4. At an exact whitened cloud (`S = (1/D) I`, `M = I`), the gradient of `L_USIA` w.r.t. `F` is
   zero (stationary isotropic point) and `L_USIA = -(gain/D) * D * log 2`.
5. `L_USIA` is strictly decreasing along any trace-preserving transfer of covariance mass from
   a larger eigenvalue to a smaller one.
6. Feature gradient norm of USIA is non-zero when all parent Cholesky diagonals exceed `beta`.
7. No task-index or protocol-literal branch; no protected file or evaluator edit; no extra RNG
   draws; no change to training state shapes.

## 5. Verification Contract (CPU unit tests `tests/test_h6_c055_usia.py`)

1. Rotation equivariance of `L_USIA` vs non-invariance of parent `loss_ac`.
2. Global scale invariance of value and `1/c` homogeneity of gradient; parent value changes.
3. Zero/constant/rank-1/anisotropic inputs: finite loss and gradient; zero loss/grad on
   constant/zero features; no exception on rank-1.
4. Stationary isotropic fixed point: whitened `S = I/D` gives zero gradient and value
   `-(gain/D) log 2` (to tolerance).
5. Gain calibration: on fixed reference clouds `gain=3.0` gradient norm within `[0.5, 2.0]` of
   parent active gradient norm; at 4x feature scale parent gradient norm is 0 while USIA
   gradient norm is > 0.
6. `backbone_ac_term` returns bit-identical tensor to `loss_ac(features, beta)[0]` when flag
   is off, when `cfg is None`, or when `lebt_active=False`; returns USIA value when all true.
7. Config gating: `candidate_h6_config("H6-AR").use_unit_sphere_spectral_ac is True`,
   `QMC-GC-C003` False, `legacy` None; `usia_enabled` truth table.

Server CPU verification: independent fresh temp directory per candidate, payload SHA256
verification (0 mismatches), AST check of every changed/added Python file, new unit test module
plus targeted regression modules (`test_h6_c015_support_pold_calibration`, `test_h6_invariant_ops`,
`test_h6_affine_support`, `test_h6_c009_separability_apg_exposure`, `test_apg_onset`,
`test_apg_refresh_cadence`, `test_apg_subspace`, `test_r341_pgq`, `test_r342_1_readout_parity`,
`test_r343_stage1_wiring`, `test_r346_capsules`, `test_scope_inert`, `test_official_metrics`),
remote temp dir removed. No GPU/formal training in Worker stage.

## 6. Falsification conditions and experimental plan (Controller-owned)

- **Dispatch/activation invalid:** `c055_usia` records missing on LEBT-active tasks, or
  `grad_norm_mean == 0` on all tasks, or `probes == 0` (inert/empty op).
- **Mechanism-level falsifier:** active telemetry with `grad_norm_mean > 0` and measurable
  `trace_s` / `rms_mean` change, yet LEBT-era `diag` (`matrix[t][t]` relative to B0) does not
  improve and terminal coverage does not exceed parent C015.
- **Formal gate falsifier:** 10ep seed0 fails any of the six signed deltas (`A_last`, `A_inc`,
  `F_last` strictly > 0 on P0 and P3) or coverage (P0 < 8/10 or P3 < 16/20); 30ep seed0 fails
  any delta/coverage threshold; 200ep seeds [0,1] mean deltas not all > 0 or per-seed coverage
  < 80% on either protocol.
- **Formal plan (Controller executes, Worker does not run GPU):** 10ep seed0 v3_strict P0+P3
  → 30ep seed0 v3_strict → 200ep seeds [0,1]. Audit `diag/apg_s0.jsonl` for one `c055_usia`
  record per LEBT-active task with `usia_enabled=1`, `batches>0`, `probes>0`,
  `grad_norm_mean>0`, `rms_mean>0`, `trace_s_mean` in `(0, D]` (`trace_s_over_d` in `(0,1]`); compare `diag` deltas on LEBT-era
  tasks (P0 t5–t9, P3 t5–t19) and terminal coverage counts against C015. Stop on first failed
  stage; do not tune gain or protocol-specific settings.

## 7. Relation to prior mechanisms (novelty)

- C042 removed `loss_ac` only inside the boundary adapter loops (`_adapt_unrouted_quadrature`,
  `_adapt_routed`), not in backbone training, and removed it rather than replacing its geometry.
- C053 equalised radial norms at the CE head input; `loss_ac` still consumed raw
  `features_cls` and kept its Cholesky variance floor.
- C054 modified only eval-time `covs_inverted` via tangent-projected stored covariances.
- Source-snapshot audit across all C001–C054 evidence bundles shows no candidate ever modified
  the `loss_ac` call or functional in `bicyc.py` / `bicyc_apg.py` / `bicyc_lebt.py`.
- C007/C039/C043/C046/C054 concern LEBT basis or readout/covariance state, not the backbone
  anti-collapse spectrum. No fingerprint mentions `logdet`, `uniformity`, or spectral isotropy.
