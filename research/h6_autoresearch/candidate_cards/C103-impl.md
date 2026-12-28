# C103 Candidate Card — Decision-Margin Anchor (DMA)

- **Candidate ID:** C103 (variant A of `evolve_C103_01_a56365a2`)
- **Parent:** C074 (`3e2b5361`), worktree base `3a8ccf5b`
- **Status:** IMPLEMENTATION_READY (engineering verified; formal experiments are Controller-scheduled)
- **Direction key:** open_direction (worker-chosen; not the Controller's direction-B hint)

## Core hypothesis

H6-AR's only backbone-reaching KD term, the paired coordinate anchor
`L_new2old = mean_b ||D_g(z_new_b) − z_old_b||²` (`lambda_bi = 2.95`), protects
raw feature coordinates that the scale-invariant canonical readout never
consumes, and its unnormalised Euclidean dose grows along the chain (teacher
feature power 2.16x P0 / 4.13x P3; anchor MSE 2.10 vs 38.36), crowding out
acquisition.  Replacing the coordinate target by a per-instance
**decision-margin anchor** — `D_g(z_new)` must keep the same old-class argmin
decision as the frozen teacher response `z_old` under the stored readout
statistics, with a fixed margin — preserves exactly the decision invariant
retention needs, is scale-invariant by construction, keeps the load-bearing
per-instance pairing, and frees the radial/coordinate KD budget for acquisition
and long-horizon coverage.

## Mathematical mechanism

Readout score `s_c(z) = (n(z) − n(mu_c))^T P_c (n(z) − n(mu_c))` (L2-normalised
features/prototypes, stored precision `P_c = covs_inverted[c]`).  Per instance
`c*_b = argmin_{c<n_old} s_c(z_old[b])`; anchor
`L_DMA = (1/B) Σ_b (1/(n_old−1)) Σ_{c≠c*_b} relu(s_{c*}(D_g(z_new[b])) − s_c(D_g(z_new[b])) + m)`,
`m = 0.05`.  Decision-preserving (strictly weaker than coordinate matching),
scale-invariant (`L(kz_old, kz_old_hat) = L(z_old, z_old_hat)`), per-instance
paired, differentiable a.e. with gradients reaching `D_g` and the backbone
through `z_new` exactly as the parent anchor's did.

## Distinction from the closest researched mechanisms

- **C100 (MSKD):** DMA keeps the per-instance pairing C100 showed is
  load-bearing on P3; it changes the target structure (coordinates →
  decisions), not the pairing/aggregation.
- **C102 (WCA):** C102 reshaped the metric of the coordinate residual and
  failed 10ep; DMA no longer minimises the coordinate residual at all.
- **C020/C021 (posterior transport):** DMA preserves only the argmin decision
  with a margin (not the full posterior KL), in readout score units (not
  nats), and is scale-invariant by construction (not dose-matched by a
  running ratio).
- **C018/C022/C023:** those changed the metric/geometry of the coordinate
  anchor; DMA changes the object (decisions instead of coordinates).
- **C099 (Pareto):** DMA does not touch the CE/KD gradient-merge path.
- **C097 (SGNA):** SGNA's per-batch scale gauge was near-inert; DMA is
  scale-invariant by construction via normalised scores.

## Why cross-protocol generalization is expected

The anchor's invariant is the readout's own decision structure, computed with
the readout's own arithmetic on normalised features; its dose does not depend
on feature power, so the 7.4x P0/P3 anchor-scale asymmetry that drove
C100's P3 collapse cannot reappear.  The margin is a fixed structural
constant, identical on both protocols; no protocol literal, task index or
future information enters.

## Side-effect analysis

- **New-knowledge acquisition:** the freed radial/coordinate budget and the
  scale-invariant dose reduce the KD pull on late-task features (acquisition
  cells P0 t9, P3 t14/t19).
- **Forgetting:** the decision invariant is exactly what retention needs;
  F_last is protected by construction (the anchor only constrains decisions,
  not coordinates).
- **Optimization stability:** the hinge is bounded per instance; no new
  coefficient, no loss-scale change, one global clip unchanged.

## Source changes (relative to worktree base `3a8ccf5b`)

- `src/approach/h6_c103_dma.py` (new): `flag_enabled`, `old_class_scores`,
  `decision_margin_anchor`, `DMAStats`.
- `src/approach/bicyc_lebt.py`: import; `_distill_routed` default-anchor branch
  gates on `h6_c103_dma.flag_enabled` and calls `decision_margin_anchor`.
- `src/approach/bicyc_lebt_apg.py`: import; `_c103_acc` accumulator in
  `__init__`; `h6_c103_dma` telemetry record in `post_train_process`.
- `src/approach/h6_invariant_ops.py`: `use_decision_margin_anchor` config
  field (appended last).
- `src/approach/glia61/config.py`: `use_decision_margin_anchor=True` on the
  H6-AR entry; `FROZEN_H6_EFF` hash unchanged.
- `tests/test_h6_c103_dma.py` (new): 9 contract tests.

## Verification (CPU, this round)

- Local AST parse: all payload files rc=0.
- Local unit tests: `tests/test_h6_c103_dma.py` 9/9 OK.
- Server CPU (fresh precisely-named remote dir, payload SHA256 verified,
  remote AST rc=0): new tests + related regression modules — see the round's
  server-test evidence JSON.
- No GPU training was run by the Worker; formal 10ep/30ep/200ep experiments are
  Controller-scheduled.

## Formal experiment plan (Controller-scheduled)

- 10ep seed0 P0/P3 `v3_strict` screening: six signed deltas strictly > 0 and
  coverage P0 ≥ 8/10, P3 ≥ 16/20 vs matched B0.  Read `dma_margin_viol_mean` /
  `dma_flip_frac` first, then per-task terminal matrices (P0 t5/t9; P3
  t8/t13/t14/t19).
- 30ep seed0 only if 10ep passes; 200ep seeds [0,1] only if 30ep passes.
- Stop conditions: any 10ep gate failure stops the candidate (no margin
  tuning); a 30ep/200ep failure is long-horizon evidence, not a retune
  trigger.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The paired coordinate anchor L_new2old protects raw feature coordinates that the scale-invariant canonical readout never consumes, and its unnormalised Euclidean dose grows with feature power along the chain (2.16x P0 / 4.13x P3; anchor MSE 2.10 vs 38.36), crowding out acquisition. A per-instance decision-margin anchor that requires D_g(z_new) to keep the same old-class argmin decision as the frozen teacher response z_old under the stored readout statistics, with a fixed margin, preserves exactly the decision invariant retention needs, is scale-invariant by construction, keeps the load-bearing per-instance pairing, and frees the radial/coordinate KD budget for acquisition and long-horizon coverage.", "falsifier": "dma_flip_frac ~ 0 under the parent anchor (inert premise), retention/coverage damage vs parent C074 10ep (P0 8/10, P3 16/20), or an identically-zero hinge on real batches (dma_margin_viol_mean == 0).", "activation_counts": ["apg", "lebt"], "effect_counters": {"c103_dma_batches": 1, "c103_dma_margin_viol_mean": 1.0}} -->
