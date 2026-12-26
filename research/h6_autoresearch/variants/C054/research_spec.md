# C054 — TPRC: Tangent-Projected Readout Covariance

- **Candidate ID:** C054 (variant B)
- **Parent:** C015 (H6-AR lineage), base commit `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`
- **Scope:** new `src/approach/h6_c054_tprc.py`, `src/approach/bicyc_lebt_apg.py`, `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`, new `tests/test_h6_c054_tprc.py`
- **Direction:** autonomous (open_direction), readout-state geometry

## 1. Problem and hypothesis

**Failure source.** The canonical BiCyC readout compares L2-normalised features with L2-normalised
prototypes:

```
diff = normalize(x) - normalize(mu_c),    score_c = diff^T covs_inverted[c] diff
covs_inverted[c] = inv( norm_cov( shrink_cov(covs[c], 3) ) )
```

`diff` is tangent to the unit sphere at `mu^_c` (to first order orthogonal to
`u_c = mu_c/||mu_c||`), yet `covs[c]` is the covariance of the **raw**
64-D features. Its component along `u_c` (feature-norm variance and
radial-tangent covariance) is never compared by the normalised readout, but it
enters the tangent block of the inverse as a Schur-complement term (raw
metric):

```
[(Sigma + 3 mu I)^{-1}]_tt = ( Sigma_tt + 3 mu I_tt - sigma_rt sigma_rt^T / (sigma_rr + 3 mu) )^{-1}
```

so the deployed metric on the tangent space is the precision *conditioned on
the discarded radial coordinate* and depends on the radial variance
`sigma_rr` and radial-tangent covariance `sigma_rt`. The correlation
normalisation `norm_cov` rescales by the per-coordinate diagonal and does not
remove this dependence.

**Why it matters along a chain.** Boundary transport multiplies the stored
covariance by the adapter Jacobian at every hop; the radial component (feature
norm drift) grows along the task chain (C015 30ep: mean within-class trace P0
273.6 -> 605.2, P3 325.8 -> 1984.6 while between-class scatter stayed flat;
old-class SNR fell 0.525 -> 0.265 on P0 and 0.481 -> 0.196 on P3). A readout
metric that depends on that radial component keeps deforming even though the
readout never reads it, and the deformation grows with hop count — i.e. it
hits the old tasks whose terminal coverage is the binding gate quantity.

**Hypothesis (C054).** Replacing the stored covariance by its tangent
projection at the class mean direction, `Sigma~_c = Pi_c Sigma_c Pi_c` with
`Pi_c = I - u_c u_c^T`, before the unchanged parent pipeline
`shrink_cov(., 3) -> norm_cov -> inv`, gives the **marginal tangent precision**
of the normalised geometry. The resulting metric (a) preserves the exact
tangent second moment `d^T Sigma~ d = d^T Sigma d` for `d ⟂ u_c`, (b) is exactly
invariant to any radial modification `Sigma_c + lambda u u^T + u v^T + v u^T`,
so transport-induced radial inflation can no longer deform the old-class
metric, and (c) removes the conditional (Schur) distortion of the tangent
precision. Predicted net effect: better-calibrated old-class metrics whose
terminal accuracy is no longer eroded by radial drift, lifting old-task
terminal coverage (and aggregate `A_last`/`F_last`) without touching training,
transport, masks or the APG operator.

## 2. Mathematical derivation

For class `c` with stored mean `mu_c`, `m_c = ||mu_c||`, `u_c = mu_c/m_c`,
covariance `Sigma_c` (symmetric), and the normalisation Jacobian of
`x -> x^ = x/||x||` at `mu_c`:

```
J_c = (I - u_c u_c^T) / m_c = Pi_c / m_c
Sigma^_c = J_c Sigma_c J_c^T = Pi_c Sigma_c Pi_c / m_c^2
```

The scalar `1/m_c^2` cancels exactly in the parent pipeline, because for any
`lambda > 0`

```
shrink_cov(lambda Sigma, 3) = lambda Sigma + 3 lambda mean_diag(Sigma) I
norm_cov(lambda A) = norm_cov(A)          (diagonal rescaling)
inv(lambda A) = lambda^{-1} inv(A)         (positive scalar cancels in argmin)
```

so TPRC uses `Sigma~_c = Pi_c Sigma_c Pi_c`.

Properties (all unit-tested):

1. **Tangent second moment preserved.** `Sigma~_c u_c = 0`, and for every
   `d ⟂ u_c`: `d^T Sigma~_c d = d^T Sigma_c d`.
2. **Radial invariance.** For any `lambda, v`:
   `Pi (Sigma + lambda u u^T + u v^T + v u^T) Pi = Pi Sigma Pi`, hence
   `P~_c` is exactly invariant to radial variance and radial-tangent
   covariance, whereas the parent `P_c` changes (verified numerically).
3. **Marginal vs conditional precision.** In the un-normalised metric
   (`shrink_cov` + `inv`, no `norm_cov`), `Sigma~_c + 3 mu~ I` is block
   diagonal in the `(u_c, tangent)` split (`mu~ = mean diag Sigma~_c`), so
   `P~_c[tt] = (Sigma_tt + 3 mu~ I)^{-1}` (marginal). The parent's tangent
   block is the Schur complement
   `(Sigma_tt + 3 mu I - sigma_rt sigma_rt^T/(sigma_rr + 3 mu))^{-1}`
   (conditional on the discarded radial coordinate). With `norm_cov` the
   diagonal rescaling modifies both, but the structural difference (parent
   depends on `sigma_rr, sigma_rt`; TPRC does not) remains.
4. **Bounds / degeneracy.** `||mu_c|| <= eps` falls back to the symmetrised raw
   covariance (fail-open, `meta['fallback']=True`); non-finite input raises;
   shape mismatch raises.
5. **No task index / protocol / future information.** The projection uses only
   the current stored mean of the same class.

## 3. Mechanism path and code mapping

- `src/approach/h6_c054_tprc.py` (new): `tprc_enabled(cfg, lebt_active)`,
  `tangent_project_covariance(mean, cov, eps=1e-8) -> (cov_tangent, meta)` with
  `meta = {fallback, reason, radial_fraction = u^T Sigma u / tr(Sigma),
  trace_ratio = tr(Sigma~)/tr(Sigma)}`.
- `src/approach/bicyc_lebt_apg.py`:
  - `__init__`: `self._c054_tprc_active = False`.
  - `pre_train_process`: after the LEBT state is built,
    `self._c054_tprc_active = tprc_enabled(self._h6_cfg, self.lebt_active)`
    (state gate only, no task index).
  - new `@torch.no_grad() _c054_recompute_readout_precision()`: mirrors the
    parent `train_loop` construction exactly
    (`symmetrize(shrink_cov(cov, 3))` -> `norm_cov` if `is_normalization` ->
    `inv`) with `covs[i]` replaced by `Pi Sigma Pi`; computes
    `n_classes`, `fallbacks`, `radial_fraction_mean/max`, `trace_ratio_mean`,
    `precision_rel_change = ||P_new - P_old||_F / ||P_old||_F`; rewrites ONLY
    `self.covs_inverted`.
  - `post_train_process`: right after `super().post_train_process(...)` (and
    therefore before any eval in `main_incremental`), when active, call the
    recompute and emit one `c054_tprc` record into `apg_s*.jsonl`.
- `src/approach/h6_invariant_ops.py`: appended field
  `use_tangent_readout_covariance: bool = False` (dataclass layout preserved).
- `src/approach/glia61/config.py`: `H6-AR` sets `use_tangent_readout_covariance=True`;
  all other variants keep False.

## 4. Invariants

- `self.covs`, `self.covs_raw` and `self.means` are **not** modified: QMC
  transport clouds, LEBT basis/masks (`C_slow`, `P_A`, `P_D`, `W_cyc`), APG
  support confidence (`apg_support_confidence` reads `self.covs`) and the
  separability gate (`amap_separability_loss` reads `self.covs`) stay
  parent-identical. Only `self.covs_inverted` (the readout precision) changes.
- Pre-LEBT tasks: `lebt_active=False` -> `_c054_tprc_active=False` ->
  `post_train_process` does nothing -> rows 0..4 and the P0 t1 tie unchanged.
- Training losses, adapter fit, anchor, cycles, SCC, APG operator: untouched.

## 5. Verification contract

CPU contract tests `tests/test_h6_c054_tprc.py` (7 tests): projection kills the
radial row/column and preserves the tangent quadratic form and trace
decomposition; un-normalised Schur-complement identity vs marginal tangent
precision; exact invariance of the normalised tangent precision to
`Sigma + lambda uu^T + uv^T + vu^T` while the parent metric changes; degenerate
mean falls back, non-finite/shape errors raise; covariance already orthogonal
to the mean is a fixed point; H6-AR-only enablement; readout rebuild rewrites
only `covs_inverted` and matches the explicit tangent construction.

Formal evidence (Controller): 10ep seed0 v3_strict, then 30ep seed0, then
200ep seeds [0,1]. Mechanism audit in `diag/apg_s0.jsonl`: one `c054_tprc`
record per routed task with `tprc_enabled=1`, `n_classes == task_offset[t+1]`,
`fallbacks == 0`, `radial_fraction_mean > 0`, `precision_rel_change > 0`.

## 6. Falsification conditions and experimental plan

1. **Dispatch invalid:** any LEBT-active task lacks a `c054_tprc` record, or
   `precision_rel_change == 0` on every cell (inert op), or `fallbacks > 0`.
2. **10ep seed0 fails** any of the six signed deltas or coverage (P0 < 8/10,
   P3 < 16/20).
3. **Retention prediction fails:** terminal deltas of high-hop old tasks
   (t0-t4) do not improve relative to the parent at 10ep/30ep while the
   precision telemetry is active.
4. **30ep seed0 fails** any signed delta or coverage threshold (parent 30ep
   P0 5/10, P3 13/20); **200ep seeds [0,1]** mean deltas not all > 0 or
   per-seed coverage < 80%.
5. Plan: Controller-owned v3_strict ladder only; no Worker-run training, no
   extra seeds/budgets, no config/B0/Gate edits.

## 7. Relation to prior candidates (novelty)

- C016 (covariance gauge closure) rescaled the *stored* covariance's trace to
  its birth value (affecting both the readout and the next QMC cloud);
  C054 leaves `covs`/`covs_raw` untouched and changes only the *coordinate
  semantics* of the readout precision (tangent projection of the same
  covariance). C016 failed 10ep (P0 7/10, P3 12/20).
- C043 pooled old-class correlation shapes; C019/C021/C032/C033/C039/C042/C044/
  C048 changed transport maps, covariance transport or prototype writes;
  C054 changes none of them.
- C046 rescaled each class's precision trace at eval (a per-class scalar);
  C036 proposed a self-distance gauge but was inert (read-only field);
  C054 changes the matrix itself (removes the radial row/column before the
  parent pipeline) and writes the consumed `covs_inverted`.
- C053 (sibling) changes the training objective's head geometry; C054 changes
  only the readout state. They are independent in causal story, math, code path
  and falsifier.

## 8. Predicted effects

- **P0 (10ep):** keep coverage >= 8/10 and six deltas > 0; old-task terminal
  deltas (t0-t4, high hop count) should improve or hold; t9 acquisition
  unchanged by construction (the mechanism is readout-side).
- **P3 (10ep):** keep coverage >= 16/20; mid/late transported tasks (t8, t13,
  t14) whose prototypes accumulated several hops should benefit most.
- **Long horizon (30ep/200ep):** the old-class metric becomes invariant to
  transport-induced radial inflation (trace growth 2.2x P0 / 6.1x P3), so
  `F_last`/`A_last` on old tasks should degrade less than the parent; target is
  to lift 30ep P0 5/10 and P3 13/20 coverage.
