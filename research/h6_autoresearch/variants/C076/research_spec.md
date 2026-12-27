# C076 — VMMP: View-Matched Mixture Prototypes

- **candidate_id**: `C076`
- **variant_key**: B (`variant_worktrees[1]`)
- **worktree_base_sha**: `3e2b536147e670a70c746673df5307fc30363518` (C074)
- **parent lineage**: C074 → C015 (H6-AR); base already carries C074 TTFC on the canonical readout.
- **status**: research design + implementation-ready; formal experiments are Controller-owned.

## 1. Research problem

H6-AR constructs each class prototype by pooling two deterministic views of
the clean training images: for an image `x`, `create_distributions` stores
both `F0 = f(x)` and `F1 = f(flip(x))` into one buffer and writes a single
pooled mean and pooled covariance per class:

```
mu_pool = 0.5 (mu_+ + mu_-),     d = mu_- - mu_+,
Sigma_pool = 0.5 (Sigma_+ + Sigma_-) + 0.25 d d^T
```

(up to finite-sample factors; C060 archive recorded the exact ANOVA form).
C074's TTFC readout scores a query by the mean of the pooled quadratic form
over its two views, `0.5 [d_c(u_+) + d_c(u_-)]`, using the same pooled
`mu_pool` and `P_pool = inv(norm_cov(shrink_cov(Sigma_pool, 3)))`. This
cancels the first-order query-prototype offset, but the stored object is
still a **single unimodal Gaussian**. For any class whose flip displacement
`d_c` is non-negligible, the two view-conditional feature distributions are
distinct; the pooled model mixes their means and adds `0.25 d_c d_c^T` to
the covariance, and boundary transport pushes only the pooled Gaussian
through the current A-map. At long horizon the two view modes can drift
differently, and the pooled covariance's flip-axis inflation can distort the
Mahalanobis margins that decide the thin cross-task cells.

C074 passed the 10ep screen on both protocols but failed the 30ep
confirmation: P0 `d_F_last=-0.23`, coverage P0 7/10 and P3 14/20, with P3
`A_last`/`A_inc` still strongly positive. This motivates a view-aware state
representation rather than another additive readout bias or centroid shift.

## 2. Core scientific hypothesis

**H2 (two-view mixture representation):** The clean-view class conditional is
better modeled as a **two-component view mixture** `{(mu_c^+, Sigma_c^+),
(mu_c^-, Sigma_c^-)}` than as a single pooled Gaussian. Tracking and
transporting both components independently through each boundary A-map, and
scoring a query by matching each of its two views to its own component with
the canonical normalized Mahalanobis quadratic form, removes the
single-Gaussian flip-dispersion bias and the pooled-covariance inflation while
preserving the exact view convention of the data. This is parameter-free,
task/protocol agnostic, and leaves the pooled H6-AR training state (used by
LEBT/APG/losses) and the backbone trajectory untouched; only the auxiliary
view prototype state and the canonical readout are changed.

Why this is a distinct scientific object:

- **C060 VMWB** changed only the *birth* moment estimator to one unflipped
  mean and averaged within-view covariance, while the readout remained a
  single-view pooled-classifier and the prototype was not represented as two
  view-conditioned components. C060 failed 10ep coverage (7/10, 14/20).
- **C074 TTFC** kept the pooled prototype/covariance and averaged the pooled
  quadratic over the query's two views; it did not represent or transport
  per-view modes and still pays the pooled flip-dispersion term
  `(d_c^T P_c d_c)/4` in its expected score.
- **C071/C072** were additive per-class bias or centroid-centring readout
  edits; neither introduced a view-conditioned mixture state.
- VMMP changes the **state representation** (two view-conditioned Gaussians
  per class), the **boundary transport** (both components pushed through
  A_g), and the **readout pairing** (unflipped query view to `+` component,
  flipped query view to `-` component) as one coupled probabilistic model.

## 3. Mathematical formulation

For each class `c` and view `s in {+, -}` let `F_c^s` be the clean-view
features of training images in view `s` (unflipped `F0` or horizontally
flipped `F1`). At class birth define

```
mu_c^s = mean(F_c^s)
Sigma_raw,c^s = cov(F_c^s)                    (sample covariance over F_c^s)
Sigma_c^s = shrink_cov(Sigma_raw,c^s, shrink)  (same shrink value as parent;
                                                diag option honored if configured)
```

The stored pooled `self.means`, `self.covs`, `self.covs_raw` are computed
exactly as in the parent (unchanged bit-for-bit when the flag is off) and
remain the state consumed by LEBT basis, APG support, and training losses.
The auxiliary view state is kept separately as `vm_means` `(C,2,S)` and
`vm_covs` `(C,2,S,S)` with view order `[+, -]`.

At each boundary (`t > 0`), before the parent's old-class moment loop snapshot
`(old_vm, old_vc)` for the `n_old` stored classes. For each old class `c` and
each view `s`, generate the same deterministic QMC cloud used by QMC-GC

```
X_c^s = mu_c^s + Z L_c^s^T,      L_c^s L_c^s^T = safe_cholesky(Sigma_c^s)
Y_c^s = A_g(X_c^s)                (A_g = routed boundary adapter)
mu_c^{s,new} = mean(Y_c^s)
Sigma_raw,c^{s,new} = cov(Y_c^s)
Sigma_c^{s,new} = shrink_cov(Sigma_raw,c^{s,new}, shrink)
```

(no RNG is drawn: `Z` is the deterministic quadrature design already used by
`QuadratureState`). The two components are transported independently through
the same `A_g`; component correspondence is preserved. Newborn classes append
their two view components at `create_distributions`.

At task end build per-view readout precisions with the exact parent pipeline
(`shrink_cov(..., 3)`, symmetrize, `norm_cov` if `is_normalization`, invert):

```
P_c^s = inv( norm_cov( sym( shrink_cov(Sigma_c^s, 3) ) ) )
m_c^s = normalize(mu_c^s)
```

For a query image `x`, compute `u_+ = normalize(f(x))` and
`u_- = normalize(f(flip(x)))`. The VMMP score is the matched-view average

```
d_c^+(x) = (u_+ - m_c^+)^T P_c^+ (u_+ - m_c^+)
d_c^-(x) = (u_- - m_c^-)^T P_c^- (u_- - m_c^-)
s_c(x)   = 0.5 * [ d_c^+(x) + d_c^-(x) ]
```

and prediction is `argmin_c s_c(x)` (all seen classes for `tag`, current-task
classes for `taw`, exactly as the canonical readout). In the degenerate case
`mu_c^+ = mu_c^-`, `Sigma_c^+ = Sigma_c^-` and equal query views, the score
reduces to the parent single-view quadratic form; if only the views coincide
but the two components are equal, it reduces to TTFC with identical metrics.

### Why matching views removes a class-dependent bias

Let `u_+ = mu_c^+ + eps_+` with `eps_+` zero-mean under `N(0, Sigma_c^+)`.
With matched component and precision, `E[d_c^+(u_+)] = tr(P_c^+ Sigma_c^+)`
(plus the cross-class mean term); the query is centered on its own view
mean, so no `±d_c/2` offset and no other-view covariance enters. With the
pooled model and TTFC, `u_+ - mu_pool = eps_+ - d_c/2` and
`u_- - mu_pool = eps_- + d_c/2`; averaging their squares leaves the
class-dependent dispersion term `0.25 d_c^T P_c^pool d_c` and uses a precision
whose flip-axis eigenvalue is attenuated by `0.25 d_c d_c^T`. VMMP evaluates
each conditional under its own `(m_c^s, P_c^s)`, so the two views contribute
their own within-view geometry and the mixture can follow view-specific drift
over long horizons. The construction is symmetric under a global view swap
`(F0 <-> F1, query views swapped)` and uses no class identity, task index,
class count, protocol literal, replay or future data.

## 4. Mechanism path and code mapping

| Concern | File | Planned change |
|---|---|---|
| pure view-mixture math | `src/approach/h6_c076_vmmp.py` (new) | `flag_enabled`, `compute_view_moments`, `append_view_state`, `build_view_precisions`, `two_view_mixture_dist`, `transport_view_moments`, `view_shift_stats`, `decision_change_stats` |
| config flag | `src/approach/h6_invariant_ops.py` | append-last `use_two_view_mixture_prototypes: bool = False` |
| H6-AR enable | `src/approach/glia61/config.py` | keep inherited `use_two_view_flip_consistent_readout=True` and add `use_two_view_mixture_prototypes=True` on H6-AR only; the VMMP eval branch precedes TTFC whenever view state exists, so TTFC is only an inherited fallback |
| newborn view state | `src/approach/bicyc.py` | `Appr.create_distributions` flag-gated collection of `F0`/`F1` and append of view means/covs; parent pooled arithmetic untouched |
| per-view precision | `src/approach/bicyc.py` | `Appr.train_loop` after `covs_inverted` builds `self._vmmp_prec` from `self._vmmp_covs` |
| canonical readout | `src/approach/bicyc.py` | `Appr.eval` bayes branch: VMMP branch before TTFC/parent; computes `z_neg = model(flip(images))`, matched-view score, telemetry counters; flag-off parent path unchanged |
| boundary transport | `src/approach/bicyc_lebt.py` | `_adapt_unrouted_quadrature` and `_adapt_routed`: snapshot old view state, transport both view components through the same `A_g` / QMC cloud after parent old-class loop |
| telemetry | `src/approach/bicyc_lebt_apg.py` | `post_train_process` emits `h6_c076_vmmp` record via `_apg_emit` with per-stage deltas and view-shift mean |
| tests | `tests/test_h6_c076_vmmp.py` (new) | V1–V8 Verification Contract |

## 5. Invariants and safety properties

1. **Pooled H6 state unchanged**: `self.means`, `self.covs`, `self.covs_raw`,
   `covs_inverted`, LEBT/APG bases, losses, optimizer and training trajectory
   are unchanged (view transport runs under `torch.no_grad()` and draws no
   RNG; view precision build is linalg only).
2. **Flag off bit-identical**: no extra forward/state; parent eval and
   training arithmetic execute exactly as in base.
3. **No task/protocol dependence**: view order is fixed by the deterministic
   flip transform, not class/task/protocol identity; no class count or task
   index enters.
4. **No replay/exemplars**: view moments are sufficient statistics computed
   from the current task's training images at birth and transported from
   stored Gaussians; no images are retained.
5. **Deterministic**: same `torch.flip(images, dims=(3,))` used by
   `create_distributions`; QMC cloud uses the existing deterministic design;
   no global RNG consumption in view transport.
6. **Numerical fail-closed**: covariance inputs symmetrized and shrunk by the
   same `shrink_cov` pipeline; precision build validates finite/shape and
   falls back to the parent readout only if the auxiliary state is absent;
   helper raises on malformed state instead of silently mismatching.

## 6. Verification Contract (engineering, CPU)

- **V1 flag**: `H6InvariantConfig().use_two_view_mixture_prototypes` is False;
  candidate B `candidate_h6_config("H6-AR")` has VMMP True (inherited TTFC
  stays True as fallback, but VMMP takes precedence when view state exists);
  `GLIA_H6_VMMP=0` disables.
- **V2 view moments**: synthetic `F0, F1` give exact per-view means/covs,
  with pooled parent formulas unchanged; diag/shrink options honored.
- **V3 precision build**: per-view `P_c^s` equals the manual
  `inv(norm_cov(sym(shrink_cov(Sigma_c^s,3))))` for normalized and
  unnormalized paths; finite and SPD.
- **V4 matched-view score**: `two_view_mixture_dist` equals manual
  `0.5*(d_+(u_+, m_+, P_+) + d_-(u_-, m_-, P_-))` normalized/unnormalized;
  reduces to parent when components are equal and views coincide; view-swap
  symmetry holds.
- **V5 transport**: synthetic identity and linear `A_g` with deterministic
  cloud give exact transformed view means/covs; components stay independent;
  no global RNG state change; old pooled state not modified by helper.
- **V6 eval integration**: dummy readout + flip-sensitive model; VMMP flag on
  equals manual matched-view argmin, flag off equals parent single-view
  argmin; eval counters accumulate; env kill switch returns parent.
- **V7 state lifecycle**: append/ensure view state keeps shape/order across
  birth; view state snapshot/transport/append preserves alignment with
  `self.means` ordering; missing state fallback initializes from pooled state
  (both components equal) without changing pooled tensors.
- **V8 source wiring**: `bicyc.py` create_distributions/train_loop/eval,
  `bicyc_lebt.py` both adaptation routes, and `bicyc_lebt_apg.py` telemetry
  reference the VMMP helpers; config enables VMMP on H6-AR only.

## 7. Predicted effects and falsification

### Predictions

- **P0 (10ep / 30ep / 200ep)**: matched-view per-component scoring should
  remove the pooled flip-dispersion bias and improve thin-cell margins
  (P0 t5/t9 at 10ep; P0 t3/t5/t6 at 30ep), lifting coverage toward/above
  8/10 and keeping all three P0 signed deltas positive at 30ep.
- **P3**: 20 tasks × 5 classes gives 19 boundaries; tracking both view
  components separately should reduce accumulated cross-task competition on
  P3 t8/t13/t14/t19 and lift coverage toward/above 16/20 with positive
  `d_F_last`.
- **long_horizon**: because view state is transported at every boundary and
  the readout has no epoch/budget/task-index dependence, the per-view
  geometry does not collapse to a single pooled covariance as hops grow;
  the long-horizon prediction is improvement over the C074 base at 30ep and
  preservation at 200ep, with `vmmp_view_shift_mean`/`vmmp_changed_frac`
  telemetry showing active nonzero component separation and decision changes.

### Falsifiers / failure conditions

- **Inert**: `vmmp_active` never increments, or per-view components are
  numerically identical to each other/pooled on all tasks and decisions do
  not change (`vmmp_changed_frac == 0`), so the mixture is untested.
- **Active but non-binding**: verified nonzero view shift and decision changes
  yet the six P0/P3 10ep signed deltas are not all > 0 or coverage is below
  8/10 / 16/20; or no improvement over the C074 base at 30ep.
- **Harmful**: systematic thin-cell or acquisition regression vs the C074
  base, or worse P0 `d_F_last`/coverage; if per-view covariance estimates
  add variance that outweighs the matched-view bias removal, the hypothesis
  is falsified.
- **Protocol-specific failure**: one-protocol-only gain with the other
  protocol degrading; the mechanism claims protocol-generic view geometry.

## 8. Formal experiment plan (Controller-owned)

Controller runs registered 10ep seed0 P0/P3 screening (`v3_strict`: all six
signed deltas > 0, coverage >= 8/10 P0 and >= 16/20 P3), 30ep seed0
confirmation if passed, and 200ep seeds `[0,1]` final acceptance if passed,
against matched official B0. Worker does not run training or declare Gate
success. First diagnostics: `h6_c076_vmmp` per-stage record
(`vmmp_active`, `vmmp_queries_delta`, `vmmp_changed_frac_delta`,
`vmmp_view_disagree_frac_delta`, `vmmp_view_shift_mean_delta`), per-task
terminal delta vector, and `dtaw`/`dgap` decomposition. Single-seed 10ep/30ep
evidence is reported as single-seed only.

## 9. Relation to the sibling candidate

C075 (BTWA) changes the backbone boundary state transition (training-side
weight tail averaging) and leaves the view representation/readout untouched.
C076 (VMMP) changes the prototype representation, transport and readout to a
matched two-view mixture and leaves the backbone training trajectory and
pooled H6 state untouched. The two mechanisms are independent and must not
be merged before separate formal evaluation.
