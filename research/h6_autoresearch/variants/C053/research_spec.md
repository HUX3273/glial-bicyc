# C053 — RAH: Readout-Aligned Radial-Equalized Acquisition Head

- **Candidate ID:** C053 (variant A)
- **Parent:** C015 (H6-AR lineage), base commit `260a091d6aa1f1492e16eefa0aeb4b1cc9184f03`
- **Scope:** `src/approach/criterions/ce.py`, `src/approach/bicyc_apg.py`, `src/approach/bicyc_lebt_apg.py`, `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`, new `src/approach/h6_c053_rah.py`, new `tests/test_h6_c053_rah.py`
- **Direction:** autonomous (open_direction), training-objective geometry

## 1. Problem and hypothesis

**Failure source.** The canonical BiCyC readout (patched into the official eval
for LEBT-active tasks) classifies by

```
diff = normalize(x) - normalize(mu_c),     score_c = diff^T covs_inverted[c] diff
```

i.e. it consumes only feature *directions* on the unit sphere. The acquisition
objective, however, is cross-entropy through an affine head `W f + b` on the
raw 64-D feature `f`. Cross-entropy on raw features has two unused degrees of
freedom relative to that readout:

1. **Per-sample radial separation.** Two classes can be separated by scaling
   `||f||` even when their directions overlap; that separation is discarded by
   `normalize(x)` at eval time.
2. **Unbounded norm growth.** For a fixed direction the affine logit grows
   linearly with `||f||`, so SGD can keep lowering CE by inflating norms. The
   feature second moment then grows monotonically along the chain, and the
   quadratic new->old anchor `lambda_bi * ||D_g(z_new) - z_old||^2` (lambda_bi =
   2.95, frozen) sees a scale that grows 3.4x over T10 and 6x over T20 (C13
   measurement in `research/RESEARCH_STATE.md`), i.e. the same lambda_bi is not
   the same *relative* constraint at every task position or protocol.

**Observed deficit this targets.** On the C015 lineage the terminal failures
sit on LEBT-era tasks and the newest task fails with zero forgetting
(C015 10ep seed0: P0 t9 diag 14.8 vs B0 16.8, terminal delta -2.0; P3 t19 diag
9.8 vs B0 12.4, delta -2.6). At 30ep the acquisition deficit on P0 becomes
systematic on every LEBT-era task (C051 30ep diag deltas t5 -0.4, t6 -3.3,
t7 -0.4, t8 -1.4, t9 -1.2) while the aggregate P0 delta collapses to +0.02
A_last / -0.43 F_last (C015 30ep). Releasing the raw-coordinate anchor raises
newest-task diag (C045 P0 9/10, t9 +1.2; C047 P3 t16-t19 +8..+13) but costs P3
retention; the frontier is tight, so a mechanism that improves the *acquisition
objective geometry itself* (without touching the retention anchor) is a
frontier-shifting candidate.

**Hypothesis (C053).** If the acquisition head is fed features whose per-sample
L2 norm has been equalised to the batch mean norm, `f~_i = f_i * r_bar / ||f_i||`
with `r_bar = mean_j ||f_j||`, the head becomes a cosine classifier with the
data-determined temperature `r_bar`. Then (a) CE can only shape the angular
(class-direction) geometry that the canonical readout consumes, (b) the
per-sample radial gradient of CE disappears (only one batch-shared scale mode
remains), so feature-norm drift is no longer driven by cross-entropy
confidence, and (c) the quadratic anchor's relative dose stays closer to
constant across task position and protocol. Predicted net effect: newest-task
diag accuracy on LEBT-era tasks rises toward B0 and terminal coverage improves
without any change to the retention terms, masks, transport or readout state.

## 2. Mathematical derivation

For a batch of `B` features `f_i in R^S` (S=64), `r_i = ||f_i||_2 > 0`,
`r_bar = (1/B) sum_j r_j`, define

```
f~_i = (r_bar / r_i) f_i = r_bar * f^_i ,      f^_i = f_i / r_i
logits_i = W f~_i + b = r_bar (W f^_i) + b
L_CE = (1/B) sum_i CE(logits_i, y_i)
```

Properties:

1. **Unit-sphere geometry, shared temperature.** `||f~_i|| = r_bar` for all i;
   the only radial quantity left is the batch-mean temperature `r_bar`, which
   multiplies all logits of the batch equally. Direction-only class separation
   is preserved exactly: `f~_i · f~_j = r_bar^2 (f^_i · f^_j)`.
2. **Exact feature gradient.** With `g_i = dL/df~_i = (1/B) W^T (p_i - e_{y_i})`
   and `f^_i = f_i / r_i`,

```
dL/df_i = (r_bar / r_i) ( g_i - (g_i . f^_i) f^_i )  +  (1/B) ( sum_j g_j . f^_j ) f^_i
```

   (derivation: `f~_i = s_i f_i`, `s_i = r_bar/r_i`; `d s_i / d f_i =
   (1/(B r_i)) f^_i - (r_bar/r_i^2) f^_i`; collecting `f_i` terms gives the
   rank-one shared mode). The tangential part is the ordinary angular gradient
   scaled by `r_bar/r_i`; the *per-sample* radial derivative `(g_i . f^_i)` is
   replaced by the batch mean `(1/B) sum_j (g_j . f^_j)` along `f^_i`, i.e. one
   shared scale degree of freedom per batch instead of `B` independent radial
   degrees of freedom. A single sample (`B=1`) is a fixed point: `f~ = f`.
3. **Relation to the readout.** The canonical readout compares `x^ = x/||x||`
   with `mu^_c = mu_c/||mu_c||`; RAH makes the *training* head operate on the
   same normalised representation (up to the shared temperature `r_bar`), so
   the CE gradient no longer spends capacity on directions/scales that
   `normalize(.)` discards.
4. **Anchor-dose stationarity.** With `f` bounded in norm by the shared
   temperature, the quadratic anchor `||D_g(z_new) - z_old||^2` is no longer
   inflated by per-sample CE-driven norm growth; the ratio between the
   quadratic anchor and the linear-logit CE stays closer to constant over the
   chain, which is the cross-protocol requirement (P0 and P3 differ in the
   number of LEBT-era tasks and in step count per task).
5. **Bounds / degeneracy.** `f_i = 0` rows are scaled by `r_bar/eps` and stay
   zero; non-finite input raises (fail-closed) so an inert dispatch is visible;
   no labels, task index, protocol label or future information enters.

## 3. Mechanism path and code mapping

- `src/approach/h6_c053_rah.py` (new): `rah_enabled(cfg, lebt_active)`,
  `radial_equalize_features(features, eps=1e-6) -> (equalized, stats)`,
  activation-stat accumulator (`empty_rah_stats`, `accumulate_rah_stats`,
  `summarize_rah_stats`).
- `src/approach/criterions/ce.py`: `CE(..., radial_equalize=False)`; when True
  the forward passes `features` through `radial_equalize_features` before
  `self.head`, accumulates `calls/batches/mean_norm/norm_cv/scale_min/scale_max/
  nonunit_fraction/zero_rows`, and exposes `rah_stats()`. Default False is
  bit-identical to the parent CE (same `self.head(features)` call).
- `src/approach/bicyc_apg.py` (`train_backbone`): constructs the criterion with
  `radial_equalize=bool(getattr(self, "_c053_rah_active", False))` and keeps
  the instance on `self._c053_criterion` when active. Other arms keep
  `_c053_rah_active` unset -> False -> parent arithmetic.
- `src/approach/bicyc_lebt_apg.py`: `pre_train_process` sets
  `self._c053_rah_active = rah_enabled(self._h6_cfg, self.lebt_active)` after
  the LEBT state is built (state gate only: no task index is read; the flag is
  the existing LEBT activation state); `post_train_process` emits one
  `c053_rah` JSONL record into `apg_s*.jsonl` per active task.
- `src/approach/h6_invariant_ops.py`: appended field
  `use_readout_aligned_ce: bool = False` (dataclass layout preserved).
- `src/approach/glia61/config.py`: `H6-AR` sets `use_readout_aligned_ce=True`;
  every other registered variant keeps the default False.

## 4. Invariants

- Pre-LEBT tasks (t < LEBT onset) are bit-identical to the parent: the
  criterion is constructed with `radial_equalize=False`, so rows 0..4 of the
  accuracy matrix (and the P0 t1 tie that currently counts as covered) are
  untouched by construction.
- Eval, readout state (`means`, `covs`, `covs_inverted`), QMC transport, LEBT
  masks `P_A/P_D`, APG operator, anchor and cycle losses are unchanged.
- `loss_ac` still sees the un-equalised `features_cls` forward tensor (identity
  forward of `route_gradient`), so the anti-collapse regulariser is untouched.
- `radial_equalize_features` is a pure function of the batch; `B=1` reproduces
  the parent logits exactly.

## 5. Verification contract

CPU contract tests `tests/test_h6_c053_rah.py` (8 tests): equalisation makes
all row norms equal to the batch mean norm; zero-row handling and fail-closed
non-finite/shape errors; exact autograd agreement with the derived gradient
formula (including the shared radial mode `(1/B) sum_j g_j.f^_j`); CE default
bit-identical to the affine parent head; CE with `radial_equalize=True` equals
`head(equalize(f))` and increments activation counters; `B=1` equals parent;
H6-AR-only enablement (`H6-AR` True, `C015/C016/C019/QMC-GC/REF_PROBE` False,
`legacy` None); inert empty accumulator.

Formal evidence (Controller): 10ep seed0 v3_strict screening on P0/P3, then
30ep seed0, then 200ep seeds [0,1] only if gates pass. Mechanism audit in
`diag/apg_s0.jsonl`: one `c053_rah` record per routed task (t=5..9 on P0,
t=5..19 on P3) with `rah_enabled=1`, `criterion_present=1`, `calls > 0`,
`batches > 0`, `nonunit_fraction_mean > 0` (non-trivial radial heterogeneity),
finite `scale_min <= 1 <= scale_max`, `zero_rows == 0`.

## 6. Falsification conditions and experimental plan

1. **Dispatch invalid:** any LEBT-active task lacks a `c053_rah` record with
   `calls > 0`, or `nonunit_fraction_mean == 0` on every measured cell (the
   mechanism is an empty op); or pre-LEBT rows differ from the parent.
2. **10ep seed0 fails:** any of the six signed deltas <= 0, P0 coverage < 8/10
   or P3 coverage < 16/20. In particular the hypothesis predicts the newest
   LEBT-era tasks (P0 t9, P3 t19) improve toward non-negative diag deltas; if
   coverage drops while telemetry is active, the readout-alignment claim is
   falsified.
3. **30ep seed0 fails** any signed delta or coverage threshold (parent 30ep:
   P0 5/10, P3 13/20). The long-horizon claim predicts the LEBT-era diag
   deficits shrink relative to the parent's 30ep matrix and that mean feature
   norm growth per task is reduced.
4. **200ep seeds [0,1]** mean deltas all > 0 and per-seed coverage >= 80%.
5. Experimental plan: standard Controller-owned v3_strict ladder
   (10ep seed0 -> 30ep seed0 -> 200ep seeds 0,1); no Worker-run training, no
   extra seeds/budgets, no config/B0/Gate edits.

## 7. Relation to prior candidates (novelty)

No prior candidate (C001-C052, mechanism fingerprints) changed the acquisition
criterion's input geometry, the classifier head, or feature normalisation
during training. Closest neighbours and their differences:

- C041 (cross-set angular separation) added a *repulsion loss* from detached
  old prototype means during training; it did not change the CE head or the
  feature representation fed to it.
- C022/C023 (angular D anchor), C029 (spherical A-map regression) changed the
  *distillation target geometry* (adapter / D-direction), not the CE head.
- C045/C047/C051 changed the *anchor* (bypass Jacobian, affine frame,
  per-sample dose); none touched the acquisition head.
- C046/C035/C036 changed *readout state*; C054 (sibling) changes the readout
  covariance state; C053 changes the training objective only.

## 8. Predicted effects

- **P0 (10ep):** keep coverage >= 8/10 and all six deltas > 0; expected
  direction of change: P0 t9 (newest, diag -2.0) improves, t5/t7/t8 thin tasks
  unchanged or slightly positive.
- **P3 (10ep):** keep coverage >= 16/20; newest task t19 (diag -2.6) improves;
  pre-LEBT rows 0..4 are bit-identical.
- **Long horizon (30ep/200ep):** slower per-task feature-norm growth, smaller
  CE/KD balance drift across task position, LEBT-era diag deficits shrink;
  target is to lift the parent's 30ep P0 5/10 and P3 13/20 without losing the
  positive aggregate deltas.
