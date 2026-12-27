# C069 — TRD: Affine-Centroid-Consistent Transport Write (Transport Residual Debiasing)

- **candidate_id**: C069 (variant A, `variant_worktrees[0]`)
- **base**: `14e1fdc2d40255765476832fdd9e8fb461056d5a` (parent candidate C015 lineage)
- **status**: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)
- **new module**: `src/approach/h6_c069_trd.py`
- **flag**: `H6InvariantConfig.use_trd_transport_debias` (True on the H6-AR entry only)

## 1. Problem and causal hypothesis

### 1.1 The persistent failure signature

Across the whole C016–C068 lineage the same phenomenon is recorded on the
C015-lineage 10ep seed0 canonical matrices (immutable acc_tag/acc_taw
decompositions archived in C058/C059/C064/C066/C067):

- **within-task** accuracy change vs B0 is strongly POSITIVE: 10ep P0 mean
  dtaw +2.35 (all ten tasks positive), 10ep P3 mean dtaw +3.98 (P3 t8
  dtaw +13.6, P3 t19 dtaw +11.0);
- **cross-task gap** change vs B0 is NEGATIVE: 10ep P0 mean dgap −0.91, P3
  mean dgap −2.04 (P3 t8 dgap −14.4, t19 dgap −13.6).

So H6-AR learns each task *better* than B0 inside the task, yet loses the
*cross-task* decision competition. The canonical readout
(`bicyc.Appr.eval`, routed through `run_h6_reset.patch_eval_official`) is an
L2-normalised nearest-prototype rule over the stored Gaussians
(`diff = F.normalize(features) − F.normalize(self.means)`,
`covs_inverted = inv(norm_cov(shrink_cov(covs, 3)))`). Because `norm_cov`
divides by `sqrt(diag_i diag_j)` (correlation) and both features and means are
L2-normalised, the readout depends on (a) the *directions* of the stored class
centres and (b) the correlation shape of the stored covariances. A rigid
translation of the transported prototype constellation therefore leaves
within-task ordering nearly intact (dtaw > 0) while systematically biasing the
cross-task competition (dgap < 0).

### 1.2 The mechanism object (never previously intervened on)

At every LEBT-active boundary `bicyc_lebt._adapt_routed` pushes each stored
old-class Gaussian through the refit adapter `A_g` and rewrites the state

    mu_c^{new} = mean(A_g(X_c)),   X_c = mu_c + Z L_c^T   (QMC-GC cloud)
    Sigma_c^{new} = cov(A_g(X_c)) (+ existing shrink path)

The refit objective is composite: current-task pair MSE
`MSE(A_g(z_old), z_new)` + `alpha * loss_ac(A_g(z_old))` + the ridge-affine
support anchor `h6_affine_support.support_anchor_loss`, whose weight is
`n_centres / n_pairs` (~0.01–0.04; C057/C060 archive facts). The ridge affine
teacher `T_aff(x) = x W + b` (fitted on the task's `old_model -> model` pairs
by `fit_ridge_affine`) is the parent's ONLY old-support extrapolation
reference and it enters the loss with a tiny per-class squared weight, not as
a centroid constraint. Consequently the deployed map `A_g` can disagree with
`T_aff` on the stored class centres by a systematic translation

    delta = (1/C) sum_c [ A_g(mu_c) − (mu_c W + b) ]                 (1)

which is copied into EVERY transported prototype and compounds additively
along hops (each boundary adds a fresh delta_t). Nothing in C016–C068 ever
measured or removed this per-boundary centroid discrepancy: the exhausted
families were basis/mask edits, APG projector edits, transport *moment
closures / covariance* edits, readout precision edits, optimizer/momentum
carry, anchor *dose/geometry* edits, BN frames, companion init, and the
gradient-direction family.

### 1.3 Hypothesis (C069, TRD)

A significant part of the persistent cross-task competition deficit of the
C015 lineage (negative dgap on the thin cells P0 t5/t9 and P3 t8/t13/t14/t19,
and the 30ep early-task erosion) is caused by a systematic per-boundary
translation discrepancy between the deployed boundary transport map `A_g` and
its own ridge-affine drift estimate `T_aff` on the old-class support, which
accumulates additively over hops. Post-hoc debiasing the state write —
subtracting the measured discrepancy `delta` from every transported class mean
— is a pure translation gauge fix: it does not alter the refit objective, the
map, the optimizer, the covariance write, the masks, the losses or the readout,
is zero-cost, protocol-generic (defined on every LEBT-active boundary, no task
index / class-count / protocol literal), and is the identity when `A_g` is
already centroid-consistent.

## 2. Mathematical derivation

**Notation.** Let `M = {mu_c}_{c=1..C}` be the stored old-class centres before
the boundary adaptation (`old_means = self.means.clone()` in `_adapt_routed`),
`Sigma_c` their stored covariances, `X_c = mu_c + Z L_c^T` the QMC-GC cloud
(`Z` the shared whitened scrambled-Sobol design, `L_c` the Cholesky factor of
`Sigma_c`). Let `T_aff(x) = x W + b` be the ridge affine teacher fitted on the
current-task pairs `{(z_old,i, z_new,i)}` (`fit_ridge_affine`, ridge =
`sqrt(eps) * mean diag Gram`). Let `A_g` be the deployed routed adapter
`A_g(x) = x + (adapter(x) − x) P_A` after the `nepochs//2`-epoch refit.

**Definition (debiasing shift).** With everything detached under `no_grad`:

    e_c   = A_g(mu_c) − (mu_c W + b)                                  (2)
    delta = (1/C) sum_c e_c                                           (3)
    mu_c^{new} = mean(A_g(X_c)) − delta                               (4)

Covariances, `covs_raw`, the map `A_g`, masks and losses are untouched.

**Proposition 1 (centroid gauge).** After (4),

    mean_c mu_c^{new} = mean_c mean(A_g(X_c)) − delta ,

so the transported centroid equals the centroid of the deployed map's cloud
means shifted by exactly the measured map–teacher discrepancy. Under the
linearisation `mean(A_g(X_c)) ~ A_g(mu_c) + (1/2) tr(H_c Sigma_c)`, the shift
aligns the transported centroid with `mean_c T_aff(mu_c)`.

**Proposition 2 (pure translation drift is left alone).** If the frame change
is a pure translation `z_new = z_old + t`, then for the ridge affine fit
`W = I + O(ridge)`, `b = t + O(ridge)` and `A_g(x) = x + t` on the support, so
`e_c = O(ridge)` and `delta = O(ridge) ~ 0`: TRD does not fire when the map is
already affine-consistent.

**Proposition 3 (constant offset error removed exactly).** If the deployed map
satisfies `A_g(x) = T_aff(x) + e` on the old support with constant `e`, then
`e_c = e` for all c, `delta = e`, and (4) removes `e` exactly:
`(mean(A_g(X_c)) − delta) = mean(T_aff(X_c))` up to curvature.

**Proposition 4 (additivity across hops).** Write `A_g^{(t)} = T_aff^{(t)} + E_t`
with `E_t` the map's deviation from its affine drift estimate at boundary t.
Using the calibrated write (4), the transported state after H boundaries
satisfies `mu_c^{(H)} = (T_aff^{(H)} o ... o T_aff^{(1)})(mu_c) + sum_t
(accumulated zero-mean-in-class component of E_t)`: subtracting the per-boundary
class-mean of `E_t` removes the linear-in-hops component of the transport drift
(the component that compounds like `H * delta`), while the class-relative part
of the constellation is left to `A_g`.

**Invariants.**
- Flag off (or legacy / non-H6-AR variants): `delta` is never computed,
  `_trd_shift is None`, the write is bit-identical to the parent.
- `delta` is produced under `torch.no_grad()` and detached; it contains no
  learnable parameters and adds no state to the model (`TRDTracker` is a
  diagnostic-only python object on the Appr instance).
- No task index, protocol literal, class count, class age, or future
  information enters (1)–(4): `delta` is a function of the current boundary's
  map, teacher and stored centres only.
- The covariance write, the refit objective, the optimizer, the masks and the
  canonical readout are untouched.

## 3. Mechanism path and code mapping

1. `src/approach/h6_c069_trd.py` (new):
   - `flag_enabled(cfg)` — H6-AR-only flag with `GLIA_H6_TRD=0` override;
   - `centroid_shift(adapter_fn, old_means, weight, bias)` — equations (2)–(3);
   - `apply_debias(means_new, delta, enabled)` — equation (4);
   - `TRDTracker`, `make_record` — telemetry contract.
2. `src/approach/bicyc_lebt.py::_adapt_routed` (after `adapter.eval()`, before
   the `with torch.no_grad():` state write): compute `_trd_shift` under
   `no_grad`, emit the `h6_c069_trd` record through `self._apg_emit` (same
   channel as C067/C068 candidate records). In the state write:
   `mu_new = samples_new.mean(0)` → `mu_new = h6_c069_trd.apply_debias(mu_new,
   _trd_shift, enabled=True)`; the `adaptation_strategy == "mean"` branch is
   debiased the same way. Everything is guarded by `_trd_shift is not None`.
3. `src/approach/h6_invariant_ops.py`: dataclass field
   `use_trd_transport_debias: bool = False` appended last (positional layout
   preserved).
4. `src/approach/glia61/config.py`: `use_trd_transport_debias=True` added to
   the `H6-AR` entry only (the evolving candidate arm; every other variant
   keeps the field at its default False).

## 4. Verification Contract

- **V1 (config isolation)**: `candidate_h6_config("H6-AR").use_trd_transport_debias`
  is True; `H6InvariantConfig()` default is False; `C015` entry False;
  `legacy` returns None. Env `GLIA_H6_TRD=0` disables.
- **V2 (definition)**: `centroid_shift` equals `mean_c(adapter(mu_c) −
  (mu_c W + b))` exactly on synthetic tensors; shape checks raise on
  mismatched teacher dimensions.
- **V3 (pure translation)**: with `y = x + t` pairs and `A_g(x) = x + t`,
  `||delta|| < 1e-2` (the affine teacher explains the drift; no spurious fire).
- **V4 (constant offset)**: with `A_g = x + t + e`, `delta == e` (atol 1e-3)
  and the debiased centroid equals the teacher centroid (atol 2e-3).
- **V5 (centroid alignment)**: for a nonlinear adapter, after `apply_debias`
  the mapped centroid equals the teacher centroid at 1e-5.
- **V6 (no-grad / identity when disabled)**: `delta.requires_grad` False and
  `grad_fn is None`; `apply_debias(..., enabled=False)` returns the input
  object unchanged.
- **V7 (telemetry contract)**: `make_record` yields event `h6_c069_trd`,
  `trd_calls == 1`, `trd_classes == C`, finite `trd_shift_norm`,
  `trd_shift_rel`, `trd_shift_cos_disp`, `trd_resid_rms`, `trd_resid_rms_rel`;
  `TRDTracker.on_boundary` accumulates boundaries/calls/classes.
- **V8 (wiring)**: `bicyc_lebt.py` imports the module, computes
  `centroid_shift` with `flag_enabled` gating, and applies `apply_debias` in
  the mean write.
- **Server CPU execution** (independent, precisely named remote directory,
  base git archive + per-file SHA256, AST rc=0, new tests + 13-module related
  regression) is the engineering evidence gate; the canonical Gate verdicts
  belong to the Controller.

## 5. Falsification conditions

- **Inert mechanism**: measured `trd_shift_rel` is ~0 on every LEBT-active
  boundary (`delta` vanishes) AND metrics are unchanged -> the map is already
  centroid-consistent on old support; the hypothesis is unsupported in this
  regime (honest cheap falsification visible in the first boundary telemetry).
- **Active but non-binding**: `trd_calls > 0`, `trd_shift_rel` non-negligible
  (e.g. > 1e-3) and `trd_shift_cos_disp` not orthogonal, yet the six signed
  P0/P3 10ep seed0 deltas fail to stay strictly > 0 or terminal coverage stays
  < 8/10 (P0) / < 16/20 (P3) -> the centroid-translation channel is not the
  binding cross-task competition mechanism.
- **Active and harmful**: consistent regression vs the C015 parent on the thin
  cells or coverage drop -> the affine teacher is itself a biased reference
  (ridge extrapolation), falsifying the claim that `T_aff` is a valid
  translation gauge.
- **Success condition** (for Controller adjudication only): 10ep seed0
  v3_strict pass — six P0/P3 signed deltas strictly > 0 and coverage >= 8/10
  and 16/20 — with genuinely lifted thin cells (P0 t5/t9, P3 t8/t13/t14/t19),
  then 30ep confirmation.

## 6. Experiment plan (Controller-owned, Worker does not run)

- Controller runs the formal 10ep seed0 screen (v3_strict: P0/P3 six signed
  deltas > 0, terminal coverage >= 8/10 and >= 16/20, single_seed evidence
  scope), then 30ep seed0 confirmation and 200ep seeds [0,1] acceptance if the
  screen passes, against the matched official B0, on the candidate branch
  `ar/C069-10ep`.
- Diagnostics to read first in the evidence bundle's public diag records
  (`h6_c069_trd` records, `apg_s0.jsonl`): `trd_calls`, `trd_classes`,
  `trd_shift_norm`, `trd_shift_rel`, `trd_shift_cos_disp`, `trd_resid_rms_rel`
  per task, plus the inherited `lebt`/`apg`/`pgq` counts; then decompose acc_tag
  into acc_taw (dtaw) and cross-task gap (dgap) per task and compare the thin
  cells with the C015 parent vector
  (P0 +1.44/+0.469/+1.73, 8/10; P3 +1.94/+0.909/+0.74, 16/20).
- Do not merge with C070; both candidates have independent identities and are
  scheduled independently.

## 7. Candidate card body marker

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The persistent cross-task competition deficit (dgap < 0 with dtaw > 0) of the C015 lineage is partly caused by a systematic per-boundary translation discrepancy between the deployed boundary transport map A_g and its own ridge-affine drift teacher T_aff on the stored old-class support, which compounds additively over hops; subtracting the measured mean discrepancy delta from every transported class mean at the boundary state write is a pure translation gauge fix that lifts the thin cross-task cells.", "falsifier": "trd_shift_rel ~ 0 on every LEBT-active boundary with unchanged metrics (inert), or verified non-zero trd_calls/trd_shift_rel yet any of the six P0/P3 10ep signed deltas <= 0 or terminal coverage below 8/10 (P0) / 16/20 (P3), or a consistent thin-cell regression vs the C015 parent.", "activation_counts": ["trd_calls", "trd_classes"], "effect_counters": ["trd_shift_norm", "trd_shift_rel", "trd_shift_cos_disp", "trd_resid_rms_rel"]} -->`
