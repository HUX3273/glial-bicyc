# C046 — Research Spec: Eval-Only Readout Precision-Trace Equalization (EPTE)

## 0. Problem, bottleneck and candidate placement

The C015 lineage (and its five children C041–C044) passes six positive
aggregate signed deltas yet fails the 10ep coverage gate by exactly one covered
task per protocol (P0 7/10, P3 15/20; C015 itself passes with exactly 8/10 and
16/20 and collapses at 30ep with 5/10 and 13/20). Recomputing the immutable
`acc_tag_matrix.json` vectors against matched B0 localizes the failures to a
small set of tasks whose `argmin` decisions flip, not to aggregate means.
Nothing in C016–C044 changed how the *decision rule itself* weights per-class
quadratic distances — every attempt modified training dynamics (APG state,
adapter fitting, basis statistics) or stored covariances, and all of them
regressed the thin coverage set (C043 moved `self.covs` and destroyed P0
coverage entirely: 4/10).

This candidate targets a different, eval-only axis that has never been
intervened on: **the relative sharpness (basin volume) of the per-class
precision matrices that the canonical Bayes argmin consumes**.

## 1. Source-level reading of the canonical readout (exact code)

`patch_eval_official` (`fsccl74/run_h6_reset.py`) replaces
`bicyc_lebt.Appr.eval` with `official_eval`, which calls
`super(lebt_mod.Appr, self).eval(...)`. Since `bicyc_apg.Appr` defines no
`eval`, that resolves to **`bicyc.Appr.eval`** (`src/approach/bicyc.py:681`):

```
u = F.normalize(features)                 # [B,S], unit-norm
m_c = F.normalize(self.means[c])         # [C,S], unit-norm
d_c = u - m_c
dist_c = d_c^T @ self.covs_inverted[c] @ d_c
tag_preds = argmin_c dist_c               # over ALL seen classes
```

`self.covs_inverted` is built in `bicyc.Appr.train_loop` (`bicyc.py:360-365`):

```
covs[i] = symmetrize(shrink_cov(self.covs[i], 3))   # + 3*mean(diag)*I isotropic floor
covs   = norm_cov(covs)                             # correlation matrix R_c: diag(R_c)=1
self.covs_inverted = inv(covs)                      # P_c = R_c^{-1}
```

Note `run_h6_reset.py` passes `--normalize`, so `is_normalization=True`: the
readout runs entirely on the **unit sphere** of L2-normalized features and
normalized prototypes.

## 2. Core scientific hypothesis (falsifiable)

**H-B1 (precision-trace basin-volume hypothesis).** In the unit-sphere
Mahalanobis argmin, for a query at fixed angular distance from a class
prototype (`||u − m_c||² = δ_c² = 2(1 − u·m_c)`), the orientation-averaged
quadratic penalty is

```
E[dist_c | δ_c] = (δ_c² / D) · tr(P_c),   P_c = R_c^{-1}
```

so each class's effective acceptance basin in Euclidean/angular space scales
inversely with `tr(P_c)`: classes whose precision matrices have inflated trace
(sharp correlation structure — small eigenvalues of `R_c` inflate `tr(R_c^{-1})`
superlinearly) reject points along directions their inverse metric is stiff in,
while classes with deflated trace absorb neighbors. Because H6 re-estimates
each old class's `R_c` through independent nonlinear per-boundary transport
compositions (9 hops on P0 vs 19 on P3 within one label space; adapter fits of
≈95 vs ≈45 SGD steps per boundary at 10ep), per-class precision traces drift
heterogeneously across classes, protocols and task positions. This differential
**basin-volume/score-scale bias** contributes to the interspersed terminal
`argmin` flips that break coverage (P0 t5/t9, P3 t8/t10/t13/t14/t19) even though
prototype directions and aggregate metrics are otherwise favorable. Equalizing
`tr(P_c)` across all seen classes with a single positive scalar per class —
applied **only** to `self.covs_inverted` at `post_train_process`, so training,
transport, state and prototypes are 100% untouched — removes the differential
basin-scale bias and improves terminal per-task coverage on both protocols.

**Why this is a genuinely different causal explanation (vs all 46 history).**
- vs C043 (pooled correlation shapes in `self.covs`): C043 linearly blended
  off-diagonal correlation matrices toward a cross-class pool and rewrote
  `self.covs`, simultaneously changing transport clouds, readout metric *and*
  LEBT/APG statistics (hence its catastrophic P0 4/10). C046 changes no
  correlation structure: it applies one positive scalar per class to the already
  computed precision matrices, leaving every eigenvector and every relative
  eigenvalue ratio of `P_c` intact.
- vs C036 (self-distance gauge `g_c = tr(P_c Σ_c)/D`): C036's formula measured a
  quantity that does not exist in the unit-sphere readout (`u`, `m_c` are unit
  vectors, so no fixed within-class covariance `Σ_c` enters the argmin) and,
  worse, wrote it to `covs_inverted_readout`, which `official_eval` never reads —
  bit-identical matrices. C046 targets the exact isotropic scale of the readout's
  quadratic form (`tr(P_c)/D`, which is its orientation expectation on the
  unit sphere) and applies it to the **active** `self.covs_inverted` object.
- vs C035/C026/C031/C039 (covariance-state / QMC-closure interventions): C046
  touches no stored covariance, no cloud, no C_slow, no basis; it changes only
  the decision-metric scaling consumed by `bicyc.Appr.eval`.
- vs all adapter/APG/feature-gradient interventions (C034, C040–C042, C044):
  C046 leaves every training step identical — the backbone weights, prototypes
  and `self.covs` at every stage are hash-identical to C015; only the final
  `argmin` weighting differs.

## 3. Mathematical derivation

**3.1 Orientation-averaged penalty identity.** Let `v = (u − m_c)/||u − m_c||`
be the (random-orientation) unit direction of the displacement. For a vector
direction uniform on the unit sphere, `E[v vᵀ] = I_D / D`. Hence

```
E[dist_c | ||u − m_c|| = δ] = E[vᵀ P_c v] · δ² = (tr(P_c)/D) · δ²
```

exactly for any SPD `P_c`. `tr(P_c)` therefore fixes the per-class penalty
scale per unit of squared prototype distance.

**3.2 Precision trace heterogeneity under H6 transport.** `R_c` is a
correlation matrix (`tr(R_c) = D`, eigenvalues in (0, D)). By Cauchy-Schwarz,
`tr(R_c^{-1}) = Σ 1/λ_j ≥ D²/tr(R_c) = D`, with equality iff `R_c = I`;
the more anisotropic (collinear) `R_c` is, the larger `tr(P_c)`, dominated by
the smallest eigenvalues of `R_c`. Under repeated independent nonlinear
per-class transport compositions the correlation shape of each class drifts
differently, so `tr(P_c)` disperses across classes and along the chain.

**3.3 Equalization rule.** Given `P_c` with `τ_c = tr(P_c) > 0`, set

```
P'_c = (τ* / τ_c) · P_c,   τ* = mean_{c < C_seen} τ_c
```

Properties (exact):
- `tr(P'_c) = τ*` for every class: uniform basin scale, mean precision trace
  preserved (only *relative* trace dispersion is removed —
  `cov(τ'_c) = 0`, `cv(τ') = 0`).
- Eigenvectors unchanged; relative eigenvalue spectrum of each class unchanged:
  `P'_c = s_c P_c` is a positive scalar congruence in the same basis.
- `P'_c` remains symmetric positive definite.
- The rule is stateless, memoryless (applied after `post_train_process`, before
  the next `train_loop` rebuilds `covs_inverted` from untouched `self.covs`),
  protocol-generic, and free of any task-index/seed/budget branching.
- If all `τ_c` are already equal, `P'_c = P_c` (no-op); the mechanism is exactly
  identity in the uniform-trace regime.

**3.4 Effect on decisions.** For class `c`, `dist'_c = (τ*/τ_c) dist_c`.
Classes with inflated `τ_c` get their distances *down-scaled* (larger
acceptance basins, fewer stolen points by stiff inverse directions), classes
with deflated `τ_c` get distances *up-scaled* (smaller basins, less absorption of
neighbors). Decision boundaries between classes `c, j` move only through the
relative trace ratio `τ_c/τ_j`, never through prototype directions, feature
values, or within-class correlation structure.

**3.5 Cross-protocol/long-horizon stability.** The intervention is identical on
P0 and P3 and at every budget; its magnitude is exactly the observed
`τ_c/τ*` dispersion, which is a property of the stored precisions alone. Since
P3 performs 19 transport hops over one label space vs P0's 9, any
hop-induced precision-trace dispersion is larger on P3 — the same asymmetry that
produced C015's P3 6.1× vs P0 2.2× covariance-trace growth at 30ep. Equalizing
basin scale therefore directly targets the larger P3 dispersion without any
protocol-specific tuning.

## 4. Mechanism design (implementation)

- `src/approach/h6_invariant_ops.py`: pure operator
  `equalize_precision_traces(precisions, target_trace=None)`:
  validates `[C,D,D]` finiteness/symmetry (1e-4 relative tolerance), PD via
  `torch.linalg.cholesky_ex`, positive traces; computes `τ_c` in float64,
  `scale = (τ* / τ_c)`, returns `P'_c = (τ* / τ_c) P_c` cast back to the input
  dtype/device (symmetrized), plus exact telemetry statistics
  (`trace_cv_before/after`, `scale_min/max`, `mean_rel_fro_change`,
  `target_trace`). New inert-by-default field
  `use_readout_precision_trace_equalization: bool = False`.
- `src/approach/glia61/config.py`: enabled `True` **only** in the `H6-AR` entry
  of `candidate_h6_config` (other variants bit-identical; `FROZEN_H6_EFF` hash
  and `run_config_hash` untouched).
- `src/approach/bicyc_lebt_apg.py`:
  - `_c046_apply_readout_precision_trace_equalization(t)`: if the flag is
    unset or `self.covs_inverted` is not a `[C,S,S]` tensor, return `None`
    immediately (zero overhead for other variants). Otherwise, under
    `torch.no_grad()`, run the operator and `self.covs_inverted.copy_(out)` in
    place, increment `_c046_apply_events`, and emit one
    `c046_readout_precision_trace_equalization` record via `self._apg_emit`
    (→ `diag/apg_s<seed>.jsonl`, one of the four official `diag_counts`
    channels). Invalid precision matrices fail safe with `active=0`, an error
    string, and **no** mutation of `self.covs_inverted`.
  - Called at the very end of `post_train_process` — after
    `super().post_train_process(t, trn_loader)` and all parent hooks, so
    training, adapter fitting, QMC transport, LEBT/APG operators, `r346`
    capsules and telemetry all observe untouched precisions; only
    `main_incremental`'s subsequent stage readout (`official_eval` →
    `bicyc.Appr.eval` → `self.covs_inverted`) consumes the equalized matrices.
    The next task's `train_loop` rebuilds `covs_inverted` fresh from
    untouched `self.covs`, so the transform is memoryless per stage.

**Change surface:** 3 files (`h6_invariant_ops.py`, `glia61/config.py`,
`bicyc_lebt_apg.py`) + 1 test file. No change to backbone, adapter, distiller,
loss terms, `self.means`, `self.covs`, `self.covs_raw`, QMC/PGQ state, LEBT/APG
operators, or any protected file.

## 5. Verification contract

Engineering tests (`tests/test_h6_c046_readout_trace_equalization.py`):
1. Config gating: flag true iff H6-AR.
2. Exact trace equalization: `max |tr(P'_c) − τ*| ≤ 1e-4`, `trace_cv_after <
   1e-4`, `target_trace == mean τ_c`.
3. Eigenvectors and relative eigenvalue spectrum preserved per class.
4. Symmetry/PD preserved; input tensor bit-identical (not mutated in place).
5. Uniform-trace input is an exact no-op (`scale == 1`); single-class input and
   explicit `target_trace` supported.
6. Validation rejects non-3D / non-square / non-PD / asymmetric / NaN /
   non-positive target inputs.
7. `post_train_process` integration: mutates **only** `self.covs_inverted`
   (`means`, `covs`, `model` weights bit-identical), emits exactly one
   `c046_readout_precision_trace_equalization` record with `active=1`, and
   flag-off leaves everything untouched.
8. **Canonical-path proof**: the real `OfficialAppr.eval` (the exact
   `super(lebt_mod.Appr, self).eval` target of `official_eval`) consumes
   `self.covs_inverted`; on a deterministic synthetic case where the equalized
   precisions change argmin winners, the equalized readout recovers the chosen
   labels while the parent readout fails (accuracy strictly improves, reaches
   1.0 on the constructed batch).
9. Static MRO proof that `super(bicyc_lebt.Appr, self).eval` resolves to
   `bicyc.Appr.eval` (i.e., the equalized `covs_inverted` is really consumed).
10. Idempotence: applying equalization to equalized precisions is the identity.

Controller formal experiments (not run by Worker):
- 10ep seed0 v3_strict matched official B0 (real `task.gates`): six signed
  deltas `> 0`, P0 ≥ 8/10, P3 ≥ 16/20; then 30ep seed0 and 200ep seeds [0,1].
- Observed canonical targets: coverage recovery on C015's weak tail (P0 t5/t9,
  P3 t8/t10/t13/t14/t19); no aggregate delta should become non-positive.
- Mechanism telemetry: `c046_readout_precision_trace_equalization` present
  on every stage with `active=1`, `n_classes` correct, `trace_cv_before > 0`
  (non-degenerate input) and `trace_cv_after ≈ 0`.

## 6. Failure / falsification conditions

1. **Activation falsifier:** H6-AR does not enable the flag, or no
   `c046_readout_precision_trace_equalization` record appears per stage, or
   `trace_cv_before ≈ 0` on all stages (mechanism inert or input already
   homogeneous → no attribution).
2. **Mechanism falsifier (primary):** with verified equalization
   (`trace_cv_after < 1e-4`, nonzero scale spread, forward training state
   hash-identical to C015), the 10ep gate fails (any signed delta ≤ 0 or P0
   coverage < 8/10 or P3 < 16/20), or the weak-tail tasks do not recover at
   least one covered task per protocol.
3. **Over-reach falsifier:** if A_last/A_inc drop materially relative to C015
   while coverage improves, the trace dispersion was carrying discriminative
   information and uniform basin scale is not the right normalization.
4. **Long-horizon falsifier (if promoted):** 30ep P0 `d_F_last ≤ 0` or
   coverage below threshold, or 200ep two-seed per-seed coverage failure.
5. **Implementation invariant failure:** any test in §5 failing (trace
   preservation broken, input mutated in place, canonical readout unchanged)
   means the mechanism is not a pure eval-side precision-scale edit.

## 7. Experiment plan (Controller-owned)

Exactly the registered 10ep seed0 screening gate (P0/P3, matched official B0,
real `task.gates`), then 30ep seed0 confirmation, then 200ep seeds [0,1]
two-seed acceptance if previous stages pass. Worker runs no formal training or
GPU work. Observed diagnostics: six signed deltas, per-protocol terminal
coverage, per-task final/peak/forgetting delta vectors, and
`c046_readout_precision_trace_equalization` JSONL records. Stop conditions: any
falsifier above, or repetition of a do-not-repeat mechanism.

## 8. Invariants and protected-boundary statement

No protected file changed (`src/official_metrics.py`, `src/datasets/
dataset_config.py`, `fsccl74/run_b0_official.py`, `tools/autoresearch/*`,
identity pins) — Controller verifies identity pins from the committed tree.
`FROZEN_H6_EFF` hash unchanged; `GLIA_H6_VARIANT` stays `"H6-AR"`; no
protocol/seed/task-index branching; no Worker-side push or queue mutation.
Canonical metrics are computed by the unchanged `official_metrics.py` on raw
`acc_tag` matrices produced by the unchanged official eval loop — the only
quantity this candidate changes is the per-class precision scale that
`bicyc.Appr.eval` consumes.
