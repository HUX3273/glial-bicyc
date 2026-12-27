# C070 — GACC: Gauge-Fixed Angular Cycle Closure at the Boundary A-Map Refit

- **candidate_id**: C070 (variant B, `variant_worktrees[1]`)
- **base**: `14e1fdc2d40255765476832fdd9e8fb461056d5a` (parent candidate C015 lineage)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **new module**: `src/approach/h6_c070_gacc.py`
- **flag**: `H6InvariantConfig.use_gacc_angular_cycle_closure` (True on the H6-AR entry only)

## 1. Problem and causal hypothesis

### 1.1 Which failure this addresses

The C015-lineage canonical 10ep seed0 matrices decompose into strongly POSITIVE
within-task accuracy change vs B0 (dtaw: P0 mean +2.35, P3 mean +3.98; P3 t8
+13.6, t19 +11.0) and NEGATIVE cross-task gap change (dgap: P0 −0.91, P3
−2.04; P3 t8 −14.4, t19 −13.6). The canonical readout
(`bicyc.Appr.eval` via `run_h6_reset.patch_eval_official`) compares
L2-normalised features against L2-normalised stored class means
(`diff = F.normalize(features) − F.normalize(self.means)`, precision
`inv(norm_cov(shrink_cov(covs,3)))` = inverse correlation). Because the metric
is correlation-normalised and both sides are unit vectors, the prototype
**direction** is the coordinate the readout consumes; a systematic per-hop
angular drift of transported prototypes is exactly the kind of mechanism that
leaves dtaw intact while degrading dgap.

### 1.2 The mechanism object

The boundary refit `bicyc_lebt._adapt_routed` optimises
`MSE(A_g(z_old), z_new) + alpha*loss_ac` on the CURRENT-TASK pairs only; on
the stored old-class support the map `A_g` is unconstrained extrapolation
regularised only by the ridge-affine support anchor whose weight is
`n_centres / n_pairs` (~0.01–0.04; C057/C060 archive facts). The joint
training objective (inside `_distill_routed` / backbone training) DOES carry a
cycle term `lambda_cycle * mean ||A_g(D_g(z_new)) - z_new||^2_spec` with
`lambda_cycle = 2.0`, but the boundary refit DROPS the cycle terms — the
objective that shapes the very map used to transport every stored prototype is
inconsistent with the joint objective that produced its warm start.

C058 (OSCC) targeted exactly this inconsistency with a raw-coordinate
cycle-closure penalty `(lambda_cycle/lambda_bi) * mean ||D_g(A_g(u)) − u||^2`
on Gaussian probes from the stored classes — and **crashed deterministically**
(`CANDIDATE_RUNTIME_ERROR`, `torch.linalg.cholesky` not positive-definite at
t7; `lebt_old_sig_trace` 330,923.8 vs C015 761.9). Per §5B a runtime crash is
not falsification: the hypothesis was never metrically tested. Root cause
(archived forensics + loss geometry below): the squared residual has a direct
**radial descent direction** because the routed distiller is contractive on
its routed subspace; scaling `A_g`'s output amplitude reduces the penalty
monotonically and compounds across boundaries until the stored covariance
loses positive definiteness.

### 1.3 Hypothesis (C070, GACC)

Replacing the norm by the **scale-free angular cycle residual** on the stored
old-class **means**

    L_GACC = mean_c [ 1 − cos( D_g(A_g(mu_c)), mu_c ) ]                    (1)

with `D_g` the frozen task-trained routed distiller (parameters frozen, input
Jacobian kept; `D_g(v) = v + (d(v) − v) P_D`) and dose `w = lambda_cycle /
lambda_bi` (= 2.0 / 2.95, the joint objective's cycle:MSE balance; no new
hyperparameter) removes the crash mechanism **identically** — the angular loss
is invariant to any positive rescaling of `D_g`'s output and its gradient is
orthogonal to that output — and pins the composition `D_g ∘ A_g` back onto each
stored prototype's own direction. This should reduce per-hop angular drift of
transported old-class prototypes and lift the thin retention/competition cells
(P3 t8/t13, P0 t5) without the coverage collapse of dose/anchor interventions,
and it acts on the means only (the covariance write is untouched).

## 2. Mathematical derivation

**Setup.** Routed maps (LEBTSpectralTransport, `bicyc_lebt.py:440-446`):

    A_g(x) = x + (a(x) − x) P_A ,     D_g(z) = z + (d(z) − z) P_D ,

with `P_A, P_D` symmetric PSD spectral masks (`P_A = (U_new * M_A) U_new^T`,
`P_D = (U_old * M_D) U_old^T`, `floor_A = floor_D = 0.15`). The joint training
objective at task t uses both maps in `L_new2old + L_old2new + cycle` with
`lambda_cycle = 2.0`, `lambda_bi = 2.95`.

**C058 crash geometry.** Let `u` be a probe and `v = A_g(u)`. C058 penalised
`||D_g(v) − u||^2`. For the affine part of `D_g` on the routed subspace,
`D_g(v) ≈ c v + (I − P_D) v` with routed gain `c < 1`; along the ray `v -> s v`
the residual is `s c v_out + v_free − u`, which is minimised by increasing the
out-of-target component of `s` without bound (for `u` fixed, `d/ds ||D_g(s v)
− u||^2 = 2 <D_g(sv) − u, D_g(v)>` is negative whenever the projection of
`D_g(sv)` on `D_g(v)` is smaller than that of `u`). The optimum of the penalty
therefore drives `||A_g(u)|| -> ∞`; the Gaussian cloud pushforward inherits the
amplification and the stored covariance loses PD (telemetry: trace 435x).

**GACC loss and its exact gauge property.** Define

    L_GACC = (1/C) sum_c [ 1 − cos( D_g(A_g(mu_c)), mu_c ) ] ,   mu_c stored old centres.

(i) *Exact positive-scale invariance*: for any `s > 0`,
`cos(s w, u) = (s w · u)/(s ||w|| ||u||) = cos(w, u)`, hence
`L_GACC(s w) = L_GACC(w)`. The penalty cannot reward radial expansion of the
composition output — identical, not damped.

(ii) *Gradient orthogonality*: with `w = D_g(v)`,

    ∂[1 − cos(w,u)]/∂w = −(1/||w||) [ û − cos(w,u) ŵ ] ,     <∂L/∂w, ŵ> = 0

identically: the loss gradient lies in the tangent space of the sphere and has
zero component along the radial direction. Combined with (i) the C058 radial
descent path is closed to first order; no clamp, no fallback, no precision
change is used.

(iii) *Directional closure target*: `D_g ∘ A_g` maps each stored prototype back
onto its own direction; equivalently `A_g(mu_c)` is pinned to the
`D_g`-preimage ray of `mu_c` — the already-trained task distiller supplies an
old-support consistency reference the boundary refit otherwise lacks.

(iv) *Loss range*: `L_GACC ∈ [0, 2]` per class (`0` when aligned, `2` when
anti-aligned), dimensionless; weight `w = lambda_cycle/lambda_bi` is the
dimensionless cycle:MSE ratio the joint objective uses.

**Invariants.**
- Flag off (legacy / non-H6-AR): `_gacc_net is None`; no frozen distiller
  pass, no penalty; refit loss is bit-identical to the parent.
- `D_g` parameters are frozen (`requires_grad_(False)`, flags saved and
  restored after the refit in a `finally`); the input Jacobian is kept so the
  gradient reaches `A_g` only.
- Probes are the stored old-class means (`old_means`, detached); the Gaussian
  cloud/covariance write is untouched; no task index, protocol literal, class
  count or age enters; `w` depends only on the frozen runner flags.
- All shapes are (C, S); no new parameters; no extra GPU memory beyond one
  (C, S) forward per refit batch (C ≤ 95, S = 64).

## 3. Mechanism path and code mapping

1. `src/approach/h6_c070_gacc.py` (new):
   - `flag_enabled(cfg)` — H6-AR-only flag with `GLIA_H6_GACC=0` override;
   - `route_cycle(v, distiller_net, P)` — `D_g` forward `v + (d(v) − v) P`;
   - `angular_cycle_loss(a_out, distiller_net, P, targets)` — eq. (1) + per-class cos;
   - `angular_cycle_metrics(...)` — eval-only before/after metrics
     (`ang_mean`, `cos_mean`, `cos_min`, `norm_ratio_mean`);
   - `freeze_parameters(net)` — freeze + restore callable;
   - `GACCTracker` — telemetry record builder.
2. `src/approach/bicyc_lebt.py::_adapt_routed`:
   - right after `A_g = ctl.wrap(adapter, "A")`: if flag on and
     `self.distiller_module` and `ctl.P_D` exist, set
     `_gacc_w = lambda_cycle / lambda_bi`, freeze the distiller params, record
     `_gacc_before` on `A_g(old_means)` under `no_grad`;
   - inside the refit loop after the affine-anchor term:
     `loss = loss + _gacc_w * angular_cycle_loss(A_g(old_means), D_frozen, P_D, old_means)`,
     `_gacc_calls += 1`;
   - after the loop and `adapter.eval()`: record `_gacc_after` under `no_grad`
     and restore the distiller's requires_grad flags in `finally`;
   - after the `with torch.no_grad():` state write: compute the covariance
     trace ratio `mean_c tr(cov_new_c)/tr(old_cov_c)` (the C058 crash-signature
     monitor) and emit one `h6_c070_gacc` record via `self._apg_emit`.
3. `src/approach/h6_invariant_ops.py`: dataclass field
   `use_gacc_angular_cycle_closure: bool = False` appended last.
4. `src/approach/glia61/config.py`: `use_gacc_angular_cycle_closure=True` on
   the `H6-AR` entry only.

## 4. Verification Contract

- **V1 (config isolation)**: flag True only on H6-AR; `H6InvariantConfig()`
  default False; `C015` entry False; `legacy` None; `GLIA_H6_GACC=0` disables.
- **V2 (exact scale invariance)**: `L_GACC(s·v)` equals `L_GACC(v)` for
  s ∈ {0.05, 3, 25, 500} to 1e-6.
- **V3 (gradient orthogonality)**: `<∂L/∂v, v> / (||∂L/∂v|| ||v||) < 1e-5`
  per row.
- **V4 (canonical values)**: `1 − cos` = 0 / 2 / 1 at ∥, −∥, ⊥ angles.
- **V5 (contractive distiller has zero radial incentive)**: for an affine
  contractive `D_g` (0.3·I), `L_GACC(s·v)` is exactly constant in s (spread
  < 1e-6 over s ∈ [0.01, 100]) — the C058 crash path is closed.
- **V6 (routed-cycle formula parity)**: `route_cycle(v, D, P) == v + (D(v) −
  v) @ P`.
- **V7 (frozen distiller)**: after `freeze_parameters` all D params have
  `requires_grad` False; backward on the GACC loss leaves D grads empty/zero
  while A gets gradient; restore returns the original flags.
- **V8 (telemetry contract)**: `GACCTracker.on_boundary` emits event
  `h6_c070_gacc` with `gacc_calls`, `gacc_classes`, `gacc_weight`,
  `gacc_ang_before/_after`, `gacc_cos_before/_after`, `gacc_ang_improved_frac`,
  `gacc_probe_norm_ratio_before/_after`, `gacc_old_trace_ratio_mean`,
  `gacc_boundaries`; cumulative counters accumulate.
- **V9 (wiring)**: `bicyc_lebt.py` imports the module, uses
  `angular_cycle_loss`, `freeze_parameters`, `flag_enabled` and the
  `lambda_cycle / lambda_bi` weight expression.
- **Server CPU execution** (independent, precisely named remote dir, base
  archive + per-file SHA256, AST rc=0, new tests + 13-module related
  regression) is the engineering evidence gate.

## 5. Falsification conditions

- **Inert**: `gacc_calls == 0` on LEBT-active tasks (wiring/flag failure), or
  `gacc_ang_before` already ~0 (the composition already direction-consistent).
- **Active but non-binding**: `gacc_calls > 0`, `gacc_classes == n_old` on
  every routed boundary and `gacc_ang_after < gacc_ang_before`, yet the six
  signed P0/P3 10ep seed0 deltas are not all strictly > 0 or terminal coverage
  stays < 8/10 (P0) / < 16/20 (P3).
- **Failure of the gauge fix**: `gacc_probe_norm_ratio_after` or
  `gacc_old_trace_ratio_mean` explodes (e.g. > 2 per boundary or growing
  monotonically across boundaries) — the angular repair did not block the C058
  scale instability and must be reported as such (C070 would then inherit a
  runtime-risk verdict, not a Gate verdict).
- **Harmful**: consistent thin-cell regression vs the C015 parent 10ep profile
  (P0 8/10, P3 16/20) with active telemetry.
- **Success condition** (Controller-owned): 10ep seed0 v3_strict pass (six
  deltas > 0, coverage >= 8/10 and 16/20) with improved P3 t8/t13 and P0 t5
  margins, then 30ep confirmation.

## 6. Experiment plan (Controller-owned, Worker does not run)

- Formal 10ep seed0 screen on branch `ar/C070-10ep` (v3_strict, single_seed
  evidence scope), then 30ep seed0 confirmation and 200ep seeds [0,1] if
  passed, against the matched official B0.
- Read first: `h6_c070_gacc` records in the apg diag (gacc_calls, gacc_classes,
  gacc_weight, gacc_ang_before/after, gacc_ang_improved_frac,
  gacc_probe_norm_ratio_before/after, gacc_old_trace_ratio_mean) on every task
  >= 5; compare the thin cells (P0 t5/t9; P3 t8/t13/t14/t19) and the dtaw/dgap
  decomposition with the C015 parent vector.
- C070 is independent of C069: different object (refit objective vs state
  write), different math (scale-free angular penalty vs additive translation
  debiasing), different falsifier; do not merge before independent evidence.

## 7. Candidate card body marker

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The boundary A-map refit drops the cycle terms of the joint objective and leaves A_g unconstrained on the old-class support (anchor weight n_centres/n_pairs ~ 0.01-0.04), so transported old-prototype directions drift per hop and degrade the cross-task decision competition (dgap < 0 with dtaw > 0). Replacing C058's crashed raw-coordinate cycle penalty by the exact scale-free angular closure w*mean_c[1 - cos(D_g(A_g(mu_c)), mu_c)] with the frozen routed distiller and w = lambda_cycle/lambda_bi closes the radial descent path identically (gradient orthogonal to output) and pins the transported prototype directions to the distiller-consistent ray.", "falsifier": "gacc_calls == 0 on routed boundaries (inert), or gacc_ang_before ~ 0, or active telemetry (gacc_calls > 0, gacc_classes == n_old, gacc_ang_after < gacc_ang_before) yet any of the six P0/P3 10ep signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3); or gacc_old_trace_ratio_mean / gacc_probe_norm_ratio_after explode (gauge fix failed).", "activation_counts": ["gacc_calls", "gacc_classes"], "effect_counters": ["gacc_ang_before", "gacc_ang_after", "gacc_ang_improved_frac", "gacc_probe_norm_ratio_before", "gacc_probe_norm_ratio_after", "gacc_old_trace_ratio_mean"]} -->`
