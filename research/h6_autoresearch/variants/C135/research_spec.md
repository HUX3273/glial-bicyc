# C135 LCT-A — linearized (affine-regression) covariance transport, active

Task: `evolve_C135_01_aa946dc4` (generation 1, variant A, candidate `C135`).
Base: `worktree_base_sha = 5bfe64f68421e8ba3c315359fc67912d7df783db`
(= C120 `98630fa47` + harness sync `dc70f647`). Failed reference: **C133**
(sha `b9e037fc78bfb655c2971eb7f00ecb0121d6a272`). Sibling failure: **C134**
(sha `43683b4154e3674137d4e8196b6feb0c11d4b7f1`).

## 1. Problem and hypothesis

### 1.1 What actually happened in the failed reference

C133 (LCT) and C134 (ARPR) were both rejected at the 10ep compliance guard —
not by a performance gate and not by a runtime crash:

* C133: `gate_verdict=GUARD_FAILED`, `gate_reasons=["mechanism_evidence"]`,
  detail `P0 s0 activation counter lct=0 ...; P0 s0 effect counter
  lct_boundaries_delta=0 < 1 (mechanism is an empty op)`. Its six 10ep
  signed deltas were P0 `+0.887/+2.640/+1.470` (coverage 10/10) and P3
  `+1.364/+2.470/+0.690` (coverage 16/20) — exactly the C122 AVP parent,
  because the LCT blend `g(D) = clamp((D - 10)/20, 0, 1)^2` is identically 0
  on a 10-epoch task.
* C134: `GUARD_FAILED`, detail `effect counter arpr_r_ema_delta=0.977 < 1 ...
  (mechanism is an empty op)`; the same dead zone `D <= 10` kept `s == 1`.

The diagnostic counters confirm it: `lct_boundaries_delta = 0`,
`lct_classes_delta = 0`, `lct_blend_last_delta = 0` in both C133 10ep cells
(`autoresearch-evidence` commit `b1aa526c15`), while the AVP parent counters
(`avp_active = 1`, `avp_applied = 1`, `avp_pair_mse_before 0.271 ->
avp_pair_mse_final 0.263`) were active. Neither mechanism ever ran; **neither
scientific hypothesis was tested**.

### 1.2 Hypothesis (unchanged from C133, now actually exercised)

At every task boundary the deployed transport map `A_g` (the boundary adapter
routed through `P_A`) pushes each stored old-class Gaussian `N(mu_c, Sigma_c)`
through the deterministic QMC cloud `X` and the parent re-estimates the
covariance from the mapped cloud `Y = A_g(X)`:

```
mu_c' = mean(Y),      Sigma_c' = Cov(Y)          (Monte-Carlo push-forward)
```

For a nonlinear map the push-forward covariance splits into

```
Cov(Y) = Cov(Y, X) Sigma_c^{-1} Cov(X, Y)  +  Cov(Y - T(X))
         \__________ linear part ________/     \_ curvature residual _/
```

with `T(x) = mu_Y + Cov(Y,X) Sigma_c^{-1} (x - mu_c)` the best affine fit on
the class's own support. The second term is PSD and independent of the class's
own geometry; adding it at every hop is an isotropising blur of the stored
correlation shape. The C074-level 200ep P3 telemetry that motivated C133
remains the only long-horizon evidence available:

* stored old-class covariance condition-number median 395 -> 80 across t5..t19,
* old-class within-class trace 123.1 -> 686.3 (x1.13/hop) vs between-class
  scatter 85.9 -> 131.5 (x1.03/hop), SNR 0.698 -> 0.192,
* newborn->old capture 13.4% (stage 1) -> 36.6% (10) -> 50.2% (17).

In the L2-normalised Mahalanobis readout (`P_c = inv(norm_cov(shrink_cov(cov_c,
3)))`, scale-invariant in `cov_c`, so only the correlation shape enters) a
flattened old-class correlation gives `tr(P_c)/S -> 1`, i.e. smaller quadratic
distances on generic queries than the sharp newborn Gaussian (condition
300-700 from memorised train features), so the newborn loses its own queries.

**Hypothesis C135.** Replacing the second-moment write by the linear
(affine-regression) part of the push-forward,

```
Sigma_lin = Cov(Y, X) Sigma_c^{-1} Cov(X, Y)
```

removes the per-hop curvature blur while keeping the local shape of the class
under the deployed map, and is the state-side channel of the 200ep late-hop
newborn deficit.

### 1.3 What C135 changes relative to C133

Only the activation schedule of the same estimator:

```
C133:  g(D) = clamp((D - 10) / 20, 0, 1)^2      (dead zone D <= 10 -> empty op at 10ep)
C135:  g(D) = min(1, (D / 20)^2)               (no dead zone; g > 0 for any D > 0)
```

`D` is the task's own mastery-integrated CE time (the C131/C129 observable),
`D = sum_b mu_b / B` with `mu_b = clamp(1 - CE_ema_b / CE_ref, 0, 1)`,
`B = len(trn_loader)` (batches per epoch). With `D_RAMP = 20`:

* 10ep: `D` reaches ~5-8 at a task boundary -> `g ~ 0.06-0.16` (mild but
  strictly non-zero: the mechanism is exercised by the screen),
* 30ep: `D` reaches ~19-22 -> `g ~ 0.9-1.0`,
* 200ep: `g = 1` from ~epoch 21 of each task.

No other element changes: the mean stays `mean(Y)`, `shrink_cov`, the `diag`
strategy, `covs_raw`, the LEBT basis, the losses, the masks, the adapter
refit, the readout and the newborn path are untouched.

## 2. Mathematical derivation

Notation: cloud `X in R^{N x S}` (N = 10000, S = 64) with sample covariance
`S_xx = Cov(X)` (equals the stored `Sigma_c` to QMC precision 1e-3);
`Y = A_g(X)`, `S_xy = Cov(X, Y)`, `S_yy = Cov(Y)`.

1. Ridge affine fit: `W = (S_xx + lambda I)^{-1} S_xy`,
   `lambda = 1e-8 * tr(S_xx)/S`.
2. Linearized covariance: `Sigma_lin = W^T (S_xx + lambda I) W`
   `= S_xy^T (S_xx + lambda I)^{-1} S_xy` (float64, symmetrised, eigenvalues
   clipped at 0 only for numerical noise).
3. Identities and bounds:
   * affine map `Y = X A^T + b`: `Sigma_lin = S_yy` (verified rel. error
     < 2e-3);
   * nonlinear map: `S_yy - Sigma_lin = Cov(Y - T(X)) >= 0` (Loewner), hence
     `0 <= Sigma_lin <= S_yy` and `tr(Sigma_lin) <= tr(S_yy)`;
   * shape preservation: with `corr(M)` the correlation matrix and
     `cond(corr(.) )` its condition number, an isotropic blur increases the
     condition number distance to the source shape relative to `Sigma_lin`.
4. Blend: `Sigma_out = (1 - g(D)) S_yy + g(D) Sigma_lin`, `g in [0, 1]`,
   PSD by convexity; `g = 1` is the pure estimator, `g = 0` is the parent.
5. Readout relevance: `P_c = inv(norm_cov(shrink_cov(cov_c, 3)))` is exactly
   invariant to a scalar multiple of `cov_c` (both `shrink_cov(.,3)` and
   `norm_cov` are scale-equivariant), so the readout only sees the
   correlation shape of `Sigma_out`; `Sigma_out` differs from `S_yy` only in
   shape/scale (both are covariances of the same cloud mean).

## 3. Mechanism path and code mapping

New module `src/approach/h6_c135_lct.py`:
`flag_enabled(cfg)` (reads `H6InvariantConfig.use_linearized_cov_transport`,
`GLIA_H6_C135_LCT=0` kill switch), `reset_task(owner, B)`,
`observe_mastery(owner, base_loss)`, `mastery_blend(owner)`,
`linear_covariance(X, Y)`, `transported_covariance(pgq, mu, cov_old,
samples_new, blend)`, `corr_cond`, `corr_shape_fro`, `record_boundary(owner,
stats_list, blend)`, `telemetry_record(owner, task)`.

Wiring (all flag-gated, parent path bit-identical when the flag is off):

* `src/approach/bicyc_lebt.py`
  * import `h6_c122_avp`, `h6_c135_lct`;
  * `pre_train_process`: after `self._lebt.build(...)`, `reset_task(self, B)`
    with `B = len(trn_loader)` (fallback `len(dataset)//batch_size`);
  * `_adapt_unrouted_quadrature` (tasks < LEBT onset) and `_adapt_routed`
    (LEBT-active tasks): after `samples_new, _ = _pgq.map_class(...)`,
    replace `cov_raw_new = torch.cov(samples_new.t())` by
    `transported_covariance(...)` when `g(D) > 0`, and `record_boundary(...)`
    once per boundary; `cov_new = shrink_cov(cov_raw_new, self.shrink)` and
    the `covs` / `covs_raw` writes are unchanged and now consume the blended
    covariance;
  * `create_distributions`: emit one `h6_c135_lct` telemetry record per task
    via `self._apg_emit`.
* `src/approach/bicyc_apg.py`: `train_backbone` calls
  `observe_mastery(self, cls_loss)` after `total_loss.backward()`
  (flag-gated).
* `src/approach/h6_invariant_ops.py`: appended fields
  `use_alternating_varpro=False`, `varpro_alt_rounds=2`,
  `use_linearized_cov_transport=False`.
* `src/approach/glia61/config.py`: H6-AR entry sets
  `use_alternating_varpro=True, varpro_alt_rounds=2,
  use_linearized_cov_transport=True`.
* Development parent ported verbatim (as in C129-C134, because the base
  C120 VPL alone collapses at 200ep: P0 `-1.920/-11.465/-16.315`, P3
  `-9.216/-11.300/-15.645`): `src/approach/h6_c122_avp.py`,
  `tests/test_h6_c122_avp.py`, and the two AVP call sites in `bicyc_lebt.py`.
* `tests/test_h6_c135_lct.py`: 17 contract tests.

## 4. Invariants

1. Flag off -> parent bit-identical (no extra RNG, no extra state).
2. `g(D) = 0` (D = 0) -> `transported_covariance` returns `None` and the
   parent `torch.cov` value is used unchanged.
3. Cloud determinism: `X` is regenerated by `pgq.cloud_from_gaussian` with the
   fixed QMC design, so `X` is the same cloud that produced `samples_new`.
4. Shape/dtype: `Sigma_out` is float32, `(S, S)` symmetric PSD; failures
   return `None` and increment `self._lct_fallback`.
5. No task id, task count, protocol literal or future information enters: the
   dose is a function of the task's own CE trajectory only.
6. Telemetry is write-only and can never raise into training.
7. `D` is bounded by the number of training epochs of the task (B = batches per
   epoch), so the dose is protocol-generic (same meaning in P0 and P3).

## 5. Verification Contract

Unit tests (`tests/test_h6_c135_lct.py`):

* flag gating (env kill switch, None config);
* ramp: `g=0` at D=0, strictly positive for any D>0, `g=(D/20)^2` in
  between, `g=1` at D>=20, NaN-safe;
* 10-epoch task (`B=17`, 10 epochs, CE 4.0 -> 0.4): `0 < D < 10` and
  `g > 0` (the guard contract);
* 30-epoch task: `D >= 20`, `g = 1`;
* `linear_covariance`: exact on an affine map, PSD + Loewner bound + positive
  residual fraction on a nonlinear map, shape preservation under isotropic
  blur, fail-closed on degenerate/NaN input;
* `transported_covariance`: blend 0 -> None; blend 1 -> `Sigma_lin`; blend 0.5
  -> exact convex combination and deterministic; wrong PGQ mode / None PGQ ->
  None; small blend moves the covariance toward `Sigma_lin`;
* telemetry: delta semantics (second emission = 0), activation/effect
  counters non-zero on a simulated 10-epoch sequence, NaN stats skipped.

Server CPU verification (fresh precisely named remote dir per candidate, base
`git archive 5bfe64f6`, payload SHA256 verified, remote AST, new tests +
18-module regression, remote dir deleted): recorded in
`_evidence_evolve_C135_01_aa946dc4/server_test_C135_r1.json`.

## 6. Failure / falsification conditions

1. Inert / miswired: `lct_active == 0` or `lct_boundaries_delta == 0` or
   `lct_classes_delta == 0` on any cell, or the `g == 0` path differs from the
   parent arithmetic.
2. Untestable: at 200ep `lct_resid_frac_mean_delta ~ 0` with
   `lct_blend_last_delta == 0` on every boundary (curvature residual
   negligible -> mechanism is a no-op).
3. Premise false: residual active (`lct_resid_frac_mean_delta > 0.02`,
   `lct_blend_last_delta > 0.5`) while the stored condition number does not
   stay closer to its pre-transport value, or the late-hop newborn diagonal
   delta does not improve relative to C122/C131 200ep, or newborn->old capture
   does not fall.
4. Harmful: any of the six 10ep signed deltas <= 0, or 10ep coverage
   P0 < 8/10 or P3 < 16/20; or `d_F_last <= 0` at 30ep/200ep without a
   coverage gain.

## 7. Experimental plan (Controller-scheduled; Worker runs no GPU training)

* 10ep seed 0 (P0, P3) — screen: guard requires
  `lct_active >= 1`, `lct_boundaries_delta >= 1`, `lct_classes_delta >= 1`,
  `lct_blend_last_delta >= 0.001`; gate requires six signed deltas > 0 and
  coverage P0 >= 8/10, P3 >= 16/20.
* 30ep seed 0 — confirmation: dose reaches `g ~ 1` on late tasks.
* 200ep seeds [0,1] — final: all six 2-seed mean deltas > 0 and per-seed
  terminal coverage P0 >= 8/10, P3 >= 16/20; read `lct_resid_frac_mean_delta`,
  `lct_cond_{mc,lin,old}_mean_delta`, `lct_shape_fro_mean_delta`, and the
  pgq_eval newborn->old capture / per-task diagonal profile (P3 t14..t19).
* Stop conditions: guard failure, any 10ep delta <= 0, coverage shortfall.

## 8. Independence from C136 (delivered in the sibling worktree)

C135 intervenes on the **state side** (the boundary second-moment write; no
gradient change), C136 on the **acquisition-channel gradient routing** (the
APG old-class projector coefficient; no state write change). Different causal
explanations, different mathematical objects (`Sigma_lin` blend vs
`P_eff(s)`), different activation paths (boundary moment write vs per-batch
feature-gradient operator), different falsifiers (`lct_*` geometry vs `arpr_*`
force ratio). The two candidates do not depend on each other and are not
combined before independent formal experiments.
