# C103 Research Spec — Decision-Margin Anchor (DMA) for the H6-AR new→old KD term

Candidate: **C103** (variant A, worktree `evolve_C103_01_a56365a2_g1`)
Parent: C074 (`3e2b5361`), worktree base `3a8ccf5b`
Task: `evolve_C103_01_a56365a2` (evolve of failed C101 / sibling C102)

## 1. Scientific problem

H6-AR's only backbone-reaching KD term is the paired coordinate anchor
`L_new2old = mean_b || D_g(z_new_b) - z_old_b ||^2` (weighted by `lambda_bi = 2.95`,
`bicyc_lebt._distill_routed`).  The official readout consumes neither the raw
coordinates nor the coordinate residual: it L2-normalises the query and the
stored prototypes and takes an argmin of per-class quadratic forms
(`bicyc.Appr.eval`, `covs_inverted = inv(norm_cov(shrink_cov(cov, 3)))`).  The
anchor therefore protects a strictly stronger, scale-sensitive invariant than
retention actually needs:

1. **Radial/coordinate alignment is invisible to the readout.**  The readout is
   scale-invariant in the feature norm; matching `D_g(z_new)` to `z_old`
   coordinate-by-coordinate spends KD budget on radial alignment the readout
   discards.
2. **The anchor's dose grows along the chain relative to CE.**  C097 telemetry
   shows teacher feature power grows 2.16x (P0) / 4.13x (P3) along the chain and
   the parent anchor MSE is 2.10 (P0) vs 38.36 (P3) — an 18x protocol asymmetry
   (C100 diag_counts).  Because the anchor is an unnormalised Euclidean MSE, its
   gradient contribution relative to the CE/anti-collapse channel grows with
   feature power, so the shared feature tensor is progressively pulled toward the
   frozen old model's coordinates, crowding out acquisition (the acquisition-shaped
   deficits P0 t9, P3 t14/t19, and the 200ep T11–T19 −16 pp immediate-acquisition
   collapse of the parent C074).
3. **The invariant retention actually needs is the old-class decision structure.**
   What must survive a task boundary is that the stored old-class readout still
   returns the same decisions on the same inputs — the argmin structure of the
   readout scores — not that the mapped features reproduce the old coordinates.

**Core hypothesis (DMA):** Replacing the coordinate target of `L_new2old` by a
*decision-margin anchor* — require, per instance and with a fixed margin, that
`D_g(z_new)` preserves the same old-class argmin decision as `z_old` under the
stored readout statistics — preserves exactly the invariant retention needs, is
scale-invariant by construction (scores are computed on L2-normalised features,
the readout's own convention), keeps the per-instance pairing that C100 showed is
load-bearing on P3, and frees the radial/coordinate KD budget for acquisition.
Expected effect: retention (F_last, P3 t8/t13) maintained while acquisition
(P0 t9, P3 t14/t19) and long-horizon coverage improve.

## 2. Historical basis and distinction from close predecessors

- **C100 (MSKD)** replaced the paired MSE by the permutation-invariant
  Bures–Wasserstein batch-moment distance and collapsed P3
  (−1.450/−0.661/−2.250, coverage 8/20): per-instance pairing is load-bearing on
  P3.  DMA **keeps the per-instance pairing** and changes only the *target
  structure* (coordinates → decisions), so it does not repeat C100.
- **C102 (WCA)** measured the same paired residual in the teacher-batch
  Mahalanobis metric and failed 10ep (P3 d_F_last −0.13, coverage 13/20).  DMA
  is not a metric reweighting of the coordinate residual: the coordinate
  residual itself is no longer the object being minimised; the object is the
  decision margin.  C102's failure shows that reshaping the *coordinate*
  residual's geometry is not the lever; DMA removes the coordinate target.
- **C020/C021 (posterior transport)** replaced the coordinate target by the KL
  between the old-class readout posteriors of `z_old` and `D(z_new)`.  DMA is
  strictly weaker and structurally different: it preserves only the *argmin
  decision* (with a margin) and leaves the posterior's softness, temperature
  and radial scale free.  C020's KL is ~50x smaller than the MSE it replaced
  (dose mismatch, C021), and the KL pins probabilities the readout's argmin does
  not use.  DMA's hinge is in the readout's own score units and preserves the
  decision only.
- **C018 / C022 / C023** changed the *metric/geometry* of the coordinate anchor
  (predictive-Fisher metric, angular chord).  DMA changes the *object*:
  coordinates are replaced by decisions.
- **C099 (Pareto merge)** acted on the CE/KD feature-gradient direction; its own
  telemetry showed the conflict premise was false (positive mean cosine).  DMA
  does not touch the gradient-merge path at all.
- **C097 (SGNA)** tried scale-gauge normalisation of the anchor and was
  near-inert (factor_mean 0.976) because the reference is captured per task,
  while the growth is across tasks.  DMA is scale-invariant by construction
  (normalised scores), not by a per-batch ratio.

## 3. Mathematical derivation

Notation: features `z ∈ R^S` (S = 64); stored old-class means `mu_c`, precision
matrices `P_c = covs_inverted[c]` (symmetric PSD); query/prototype L2
normalisation `n(v) = v / ||v||_2`; readout score for class `c`:

    s_c(z) = ( n(z) − n(mu_c) )^T P_c ( n(z) − n(mu_c) ),   lower is better.

The canonical readout returns `argmin_c s_c(z)`.  For a batch `B` of the current
task, the frozen teacher response is `z_old = old_model(images)` (detached) and
the distiller output is `z_old_hat = D_g(z_new)` with `z_new = features`
(backbone output, grad-carrying).  The parent anchor is

    L_new2old^parent = (1/B) sum_b || z_old_hat[b] − z_old[b] ||^2.

**DMA definition.**  For each instance `b`, let

    c*_b = argmin_{c < n_old} s_c( z_old[b] )        (detached target decision)

and define the per-instance, per-wrong-class hinge

    h_b,c = relu( s_{c*}( z_old_hat[b] ) − s_c( z_old_hat[b] ) + m ),  c ≠ c*_b,

with margin `m > 0`.  The anchor is

    L_new2old^DMA = (1/B) sum_b (1/(n_old − 1)) sum_{c ≠ c*_b} h_b,c.

Properties:

1. **Decision preservation.**  `h_b,c = 0` for all `c ≠ c*_b` iff
   `s_{c*}(z_old_hat[b]) ≤ s_c(z_old_hat[b]) − m` for every wrong class, i.e.
   the argmin over old classes of `z_old_hat` equals `c*_b` with margin `m`.
   The parent coordinate anchor implies decision preservation but is strictly
   stronger; DMA is the minimal sufficient invariant for the readout's output.
2. **Scale invariance.**  `s_c` is computed on L2-normalised features, so
   `L^DMA(k z_old, k z_old_hat) = L^DMA(z_old, z_old_hat)` for `k > 0`; the
   anchor's dose no longer grows with feature power along the chain.
3. **Pairing preserved.**  The target decision `c*_b` is computed per instance
   from the paired teacher response `z_old[b]`; no batch-moment aggregation is
   introduced (C100's load-bearing pairing is kept).
4. **Degenerate reduction.**  If the stored precision matrices are isotropic
   (`P_c = I`) and `n_old = 1`, the anchor is vacuous (no wrong classes); with
   `n_old ≥ 2` and margin `m = 0` it is the exact 0–1 decision-preservation
   surrogate.
5. **Differentiability.**  `relu` is differentiable a.e.; gradients flow to
   `D_g` and, through `z_new`, to the backbone exactly as the parent anchor's
   did (the parent MSE's backbone gradient is the only KD backbone channel).

Choice of margin: `m = 0.05` (in normalised-score units; the readout's
between-class score gaps on real H6-AR features are O(0.1–1), so the margin is
a small robustness floor, not a dose knob).  The margin is a fixed structural
constant of the mechanism, not a protocol-specific parameter; it is the same on
P0 and P3.

## 4. Mechanism path and code mapping

- `src/approach/h6_c103_dma.py` (new): `flag_enabled(cfg)` (config flag
  `use_decision_margin_anchor` + `GLIA_H6_DMA=0` kill switch);
  `old_class_scores(z, means, covs_inverted, n_old, normalize)` — the exact
  readout quadratic form restricted to the old classes;
  `decision_margin_anchor(z_old, z_old_hat, means, covs_inverted, n_old,
  normalize, margin)` → `(loss, stats)`; `DMAStats` accumulator +
  `task_record(t)`.
- `src/approach/bicyc_lebt.py` — `_distill_routed`, default-anchor branch
  (`elif _w is None:`): when the flag is on, `L_new2old` is the DMA loss
  instead of `F.mse_loss(z_old_hat, z_old)`; all other branches (WCA, angular,
  posterior, weighted) and the rest of the KD composition are untouched.
- `src/approach/bicyc_lebt_apg.py` — `__init__` creates the `DMAStats`
  accumulator when the flag is on; `post_train_process` emits the per-task
  `h6_c103_dma` telemetry record through `_apg_emit` (telemetry only; the
  training path and the return value of `_distill_routed`'s caller are
  untouched apart from the anchor's own loss value).
- `src/approach/h6_invariant_ops.py` — new config field
  `use_decision_margin_anchor: bool = False` (appended last).
- `src/approach/glia61/config.py` — the `H6-AR` entry gains
  `use_decision_margin_anchor=True`; `FROZEN_H6_EFF` and its hash are untouched.

Invariants preserved: no task index / task-position / future information; no
replay; no change to B0, the evaluator, the readout, the stored state, the
transport, the adapters, `lambda_bi`, or the CE/anti-collapse channels; the
anchor remains the same single backbone-reaching KD term, only its target
structure changes.  Flag off (or legacy variant) → parent arithmetic
bit-for-bit.

## 5. Verification contract

Local/server CPU unit tests (`tests/test_h6_c103_dma.py`) must show:

- V1 flag exists only on the H6-AR config entry, honours the kill switch, and
  `FROZEN_H6_EFF` hash is intact (`2d93f81d…b287`);
- V2 exact identity case: `z_old_hat == z_old` → loss 0 and flip fraction 0;
- V3 a single flipped decision (one wrong class scoring below the target
  class) produces a strictly positive hinge proportional to the margin
  violation (independent float64 reference);
- V4 scale invariance: `L(k z_old, k z_old_hat) == L(z_old, z_old_hat)` for
  `k ∈ {0.5, 2}` while the parent MSE scales by `k²`;
- V5 pairing: two instances with different target decisions are anchored
  independently (per-instance target decisions, no batch aggregation);
- V6 gradient flows to `z_old_hat` and (through a companion linear map) to the
  backbone, matching the reference hinge gradient;
- V7 fail-closed on shape mismatch, `n_old < 2`, non-finite inputs;
- V8 `DMAStats` accumulator and `task_record` fields;
- V9 source wiring: `bicyc_lebt._distill_routed` gates the default anchor branch
  on `h6_c103_dma.flag_enabled` and calls `decision_margin_anchor`;
  `bicyc_lebt_apg` initialises and emits the `h6_c103_dma` record;
  `glia61/config.py` enables the flag on H6-AR only.

Server CPU regression: the related modules listed in the round's test plan
(LEBT/APG/QMC/readout/identity suites) must stay green (the single
pre-existing `test_h6_ar_foundation` failure on the pristine base is
acknowledged and not caused by this change).

## 6. Falsification conditions

The hypothesis is falsified if any of the following holds at 10ep seed0
(P0/P3, v3_strict screening):

- **Inert premise:** telemetry shows `dma_flip_frac` ≈ 0 already under the
  parent coordinate anchor (the coordinate anchor already preserves decisions
  perfectly), so the decision-margin anchor changes nothing;
- **Retention damage:** P3 t8/t13 (relative-retention cells) or F_last degrade
  vs the parent C074 10ep baseline (P0 8/10, P3 16/20; uncovered P0 t5/t9,
  P3 t8/t13/t14/t19);
- **Acquisition damage without retention gain:** coverage falls below the
  parent's on either protocol (P0 < 8/10 or P3 < 16/20) with no corresponding
  F_last improvement;
- **Dose collapse:** the hinge is identically zero on real batches (margin
  already satisfied everywhere), i.e. the anchor provides no protection.

Distinguishing observations: `dma_active` (batches), `dma_margin_viol_mean`
(mean hinge value — must be > 0 on real batches), `dma_flip_frac` (fraction of
instances whose old-class argmin would flip without the anchor), `dma_mean_gap`
(mean best-vs-second-best score gap of the teacher decisions), `dma_old_classes`.

## 7. Experiment plan (Controller-scheduled; Worker does not run GPU training)

- **10ep seed0 P0/P3** (`v3_strict` screening): six signed deltas strictly > 0
  and coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0.  Read
  `dma_margin_viol_mean`/`dma_flip_frac` first, then per-task terminal matrices
  (P0 t5/t9; P3 t8/t13/t14/t19).
- **30ep seed0** only if 10ep passes; **200ep seeds [0,1]** only if 30ep passes.
- Promotion/stop conditions: any 10ep gate failure stops the candidate (no
  coefficient tuning); a 30ep/200ep failure is recorded as long-horizon
  evidence, not as a reason to retune the margin.
- Mechanism diagnostics to observe: per-task `dma_margin_viol_mean` trajectory
  (should stay bounded, not collapse), `dma_flip_frac` vs the parent's
  decision-flip rate, and the acquisition cells P0 t9 / P3 t14/t19.

## 8. Candidate card marker

Candidate card: `research/h6_autoresearch/candidate_cards/C103-impl.md`
(contains the `<!-- H6_MECHANISM_EVIDENCE ... -->` block with hypothesis,
falsifier and activation counts `["dma"]`).
