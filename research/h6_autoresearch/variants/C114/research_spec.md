# C114 — PVT: Pooled-View Training (training-side statistic parity with PVQ)

Variant B (`variant_worktrees[1]`), candidate **C114**, task `evolve_C113_01_0077f7ca`
(generation 1), base `bcf041045a3cf692d1c5156a11b00e29fe0a0cf4`
(= C074 TTFC `3e2b5361` + harness sync `320acf09`).

Lineage: C015 → C074 TTFC → C101 PVQ (`08d06ee8`, **fixed base of this candidate**,
ported verbatim into this worktree) → **C114 PVT** (this candidate, independent
sibling of the C113 FNIR manual target).

## 1. Scientific problem and core hypothesis

The C101 PVQ readout (frozen parent, per the binding manual request) scores a query by
the **pooled two-view feature** `z_pool = 0.5 (f(x) + f(flip x))`, L2-normalised and
compared to stored prototypes whose means were built by the **same pooled estimator**
(`create_distributions` concatenates both views, so `mu_c = E[z_pool]`).

The training pipeline does not use that statistic. On every task:

- `bicyc_apg.Appr.train_backbone` computes a single-view feature
  `features = self.model(images)`; CE, anti-collapse, APG state and the new->old
  anchor all consume `f(x)` only;
- `_distill_routed` / `bicyc.Appr.distill_bidirectional` evaluate the frozen old
  teacher on the unflipped view only, `z_old = old_model(images)`;
- the second view enters training only stochastically across batches (the loader's
  random flip), never as the paired pooled statistic.

**Core hypothesis (PVT).** The loss of new-task effective information entering the
shared representation on late tasks is an **estimator-coordinate mismatch**: the
optimiser shapes `f(x)` while the memory and the readout consume and store
`z_pool = 0.5 (f(x) + f(flip x))`. The view-antisymmetric ("chord") component
`delta = f(x) - f(flip x)` is never optimised to be consistent, so per-sample
gradients carry view-chord noise, the learned representation has avoidable
view-induced variance, and the anchor's fixed point is a single-view coordinate that
does not coincide with the stored pooled prototypes. Aligning the training statistic
with the deployed statistic — CE, anti-collapse, new->old anchor and cycles on
`z_pool`, and the anchor teacher on `z_old_pool = 0.5 (f_old(x) + f_old(flip x))` —
removes this mismatch without touching any loss weight, metric, mask, state write,
optimiser or readout.

Why this targets the PVQ acquisition deficit: PVQ lowers query-noise variance and
improves relative retention `R_t` (200ep: P0 +1.22pp, P3 +7.55pp) but leaves the
late-task immediate acquisition `I_t` negative (P3 mean -7.34pp, t19 -13.8/-15.4pp).
PVT is the training-side counterpart of the same estimator: it optimises exactly the
statistic the readout averages over, halves the view-noise variance entering CE and
the anchor (the sample mean is the sufficient statistic of two equal-noise
observations), makes the anchor fixed point equal in estimator convention to the
stored prototypes, and makes both views receive consistent gradient (0.5 each) so the
representation becomes flip-consistent by training rather than only by query pooling.

This is independent of C113 FNIR: FNIR is a post-hoc **gradient gate** on the
APG-attenuated CE component using stored old-class margin Fisher vs batch CE Fisher;
PVT changes **which feature statistic the losses and the frozen teacher consume**, and
never touches gradients, Fisher matrices, APG operators, anchor metrics or transport.

## 2. Manual research requirements and compliance

`task.manual_research` is binding (`MR-20261229T064436Z-849563`, title "C111 PVQ-FNIR
— exact Brain branch bf657daa"). The strict target rule requires the exact manual
target as one candidate (delivered as C113, variant A); C114 is the independent
sibling that addresses the same user goal with a different training-side mechanism.

| Requirement (user text) | How C114 addresses it |
| --- | --- |
| Keep PVQ's long-horizon relative-retention gain while improving late-task immediate acquisition, without sacrificing early tasks, increasing forgetting, or only optimizing P3. | PVT leaves PVQ readout, all retention weights (lambda_bi 2.95, lambda_cycle 2.0, pair 0.05) and the transport state untouched; it changes the feature statistic to the pooled one, expected to reduce view noise in the learned representation (acquisition) while the anchor target becomes pooled-consistent (retention). P0 and P3 both evaluated. |
| Use C101-PVQ as the fixed base; do not re-prove PVQ as an independent candidate. | Worktree B ports C101 PVQ verbatim (`h6_c101_pvq.py`, `bicyc.py` eval branch, `bicyc_lebt_apg.py` PVQ telemetry, tests); `H6-AR` carries `use_pooled_view_query_readout=True` plus the single new flag `use_pooled_view_consistent_training=True`. |
| Find where new-task effective information entering the shared representation is lost; design a training-side change complementary to PVQ. | PVT is entirely on the training side: pooled feature used by CE / AC / anchor / cycles, pooled old teacher; the readout code is unchanged. |
| Must distinguish acquisition repair, retention change, or only trade-off shift. | Telemetry `h6_c114_pvt` (activation, view chord, pool shift, norm ratio, old-teacher chord/delta, per-task means) + Controller per-task `I_t/R_t/D_t`, diagonal/terminal matrices. |
| Avoid merging gradient conflict, basis drift and Gaussian transport into an unattributable module. | One local change (feature statistic of the training path); no CE/KD conflict surgery, no basis rebuild, no transport-state edit. |
| Do not simply raise CE weight, lower KD weight or turn APG off. | All loss weights, APG operator/schedule and optimizer unchanged; PVT only replaces the feature input `z` by `0.5(z+ + z-)` and the teacher by `0.5(z_old+ + z_old-)`. |
| Pre-registered failure signatures. | Listed in §8 (inert chord/shift, active but no acquisition shift, retention degradation, gate failures). |
| Strict manual anchor rule. | Anchors (`H6-AR-FNIR`, `h6_functional_innovation.py`, `test_h6_functional_innovation.py`, `h6_functional_innovation`, `brain/C111-PVQ-FNIR` @ `bf657daa`) are satisfied by variant A (C113); C114 adds its own independent anchor (`H6-AR-PVT`, `h6_c114_pvt`). |
| Controller-owned formal gates. | §9 plan; Worker runs no GPU training. |

## 3. Historical basis and mechanism-level deduplication

Verified history (snapshot `ms_e9b80dd64f7900d3` + evidence branches):

- **C074 TTFC** (eval two-view averaged readout): 10ep PASS (P0 8/10, P3 16/20), 30ep
  FAIL (P0 d_F_last -0.23 cov 7/10; P3 cov 14/20), 200ep FAIL (P0 cov 6/10, P3
  9-10/20 with late-task immediate collapse).
- **C101 PVQ** (eval pooled two-view query readout, frozen parent): 10ep PASS; 30ep
  FAIL; 200ep six 2-seed means positive vs B0-H6WEIGHT but coverage P0 6/10, P3 9-10/20;
  `I = -1.00/-7.34pp`, `R = +1.22/+7.55pp` (P0/P3). PVQ telemetry at 200ep measured
  the convention gap it removes: `pvq_pool_shift_mean_delta 0.048/0.086`,
  `pvq_flip_dist_mean_delta 0.566/0.760`.
- **C111 FNIR** (sibling manual target, training-side CE-gradient gating): 10ep all six
  deltas positive but P3 coverage 15/20; telemetry `fnir_corr_norm` only 0.24%/0.56%
  of raw CE norm; thin cells t5/t8/t13/t14/t19 unchanged or worse vs C101 parent.
- **C074/C101/C076** are readout-side only; **C106 2VBR** pooled two-view pairs only
  for the *boundary adapter refit* (`adapt_distributions`); **C060 VMWB** changed
  *newborn prototype moments* to single-view; **C076 VMMP** kept two view-conditioned
  Gaussian components at readout; **C073 CVT** changed the boundary refit view
  distribution to clean views. All are state/readout/transport edits; none pools the
  two views inside the training losses or the frozen old teacher.
- **Training-side families ruled out or near-missed**: C110 RGF additive full-rank
  angular loss (destroyed all six deltas, coverage 3/10 & 4/20); C109/C099/C065/C034
  CE/KD conflict surgery; C087-C089 APG operator edits; C093 DABC clip reallocation;
  C094-C098/C100-C103 anchor metric/dose/decision edits; C104 UAC anti-collapse
  relocation; C105/C112 transport/basis edits; C053 cosine classifier; C051/C064
  anchor dose weighting/schedules; C063 weight-space anchor. PVT is none of these: it
  introduces no new loss, weight, schedule, projection, metric or state rule; it
  replaces the feature statistic fed to the existing losses and teacher by its pooled
  two-view version.

7-field fingerprint (C114):
1. failure_source: training-path statistic mismatch with the deployed PVQ readout and
   stored prototypes — CE/AC/anchor optimise single-view `f(x)` and the old teacher is
   single-view, while the readout and the memory consume `0.5(f(x)+f(flip x))`.
2. core_hypothesis: optimising the pooled two-view statistic (and using the pooled
   frozen teacher) removes view-chord gradient noise and aligns the anchor fixed point
   with the stored pooled prototypes, improving late-task immediate acquisition while
   preserving retention.
3. intervened_mechanism: `bicyc_apg.Appr.train_backbone` computes
   `0.5(f(x)+f(flip x))` via one extra paired view forward; `bicyc.py`
   `distill_bidirectional` and `bicyc_lebt._distill_routed` compute the frozen old
   teacher as `0.5(f_old(x)+f_old(flip x))`; everything else (losses, weights, masks,
   APG operator, transport, readout) unchanged.
4. key_math_change: `z_new = f(x)` -> `0.5(f(x)+f(flip x))`;
   `z_old = f_old(x)` -> `0.5(f_old(x)+f_old(flip x))`;
   gradients split 0.5 to each view; equal views reduce to the parent bit-for-bit
   mathematically.
5. expected_path: lower view-noise variance in CE and anchor gradients + anchor fixed
   point in the stored pooled coordinate -> cleaner new-class pooled features ->
   higher diagonal `I_t` on late tasks (P3 t14/t19, P0 t9) and no loss of PVQ relative
   retention `R_t`.
6. falsifying_prediction: `pvt_active`/chord/shift ~ 0 (inert) or active telemetry
   with any 10ep signed delta <= 0, P0 coverage < 8/10, P3 coverage < 16/20, or F_last
   /coverage worse than the exact C101 PVQ parent.
7. verification_result: Worker Stage 0 CPU only; formal Controller experiments pending.

Dedup conclusion: no prior candidate (C001-C112) applies pooled two-view statistics to
the training losses and frozen old teacher. Nearest neighbours are eval-side PVQ/TTFC
(C101/C074) and boundary-refit pooling (C106); the causal object (training statistic
mismatch), intervention site (`train_backbone` feature + old teacher) and falsifier are
different, so C114 passes the 7-field dedup and §3 A/B independence.

## 4. Mathematical derivation

Let `z_+ = f_θ(x)`, `z_- = f_θ(flip x) ∈ R^S` (S=64) for a training image `x`.
Define the pooled training feature

```
z_p   = 0.5 (z_+ + z_-),      delta = z_+ - z_-,      z_± = z_p ± delta/2.
```

For any downstream loss `L(z_p)` the view gradients are
`∂L/∂z_+ = ∂L/∂z_- = 0.5 ∂L/∂z_p`, so each view receives exactly half of the pooled
gradient and the pair moves jointly (no preference for the unflipped view).

CE feature gradient under PVT, with linear head `W`, `p_i = softmax(W z_{p,i})`:

```
g_CE,i = W^T (p_i - e_{y_i}),   mean CE feature grad wrt z_p = (1/B) Σ_i g_CE,i,
dL/dz_{+,i} = dL/dz_{-,i} = (1/2B) W^T (p_i - e_{y_i}).
```

Single-view (parent) versus pooled view noise: write the view-conditional feature as
`z_+ = z_bar + delta/2`, `z_- = z_bar - delta/2` with `z_bar = E[z_p | x]`. The pooled
feature is `z_bar`; the single-view feature retains the chord `±delta/2` (measured on
H6-AR eval queries at C101/C111: `mean ||u_+ - u_-|| = 0.50-0.76`, pooling convention
shift `||normalize(z_p) - 0.5(u_+ + u_-)|| = 0.044-0.086`). If the views have
per-view covariance `Σ_v` and cross-covariance `Σ_c`, then
`Cov(z_p | x) = 0.5 (Σ_v + Σ_c) = 0.5 Σ_v (1 + ρ)`, while `Cov(z_+ | x) = Σ_v`; the
pooled statistic removes the factor `(1+ρ)/2 < 1` of view noise from the CE gradient
and from the anchor residual, and the view-chord term cancels exactly.

Old teacher under PVT:

```
z_old^+ = f_{θ_prev}(x),  z_old^- = f_{θ_prev}(flip x),
z_old^p = 0.5 (z_old^+ + z_old^-),
L_new2old = (1/B) Σ_i || D_g(z_{p,i}) - z_old,i^p ||^2,   (unchanged formula)
```

Stored prototypes were built as `mu_c = (1/(2N)) Σ_i (f(x_i) + f(flip x_i))
= (1/N) Σ_i 0.5 (f(x_i)+f(flip x_i)) = mean_i z_p`, i.e. `mu_c` is the mean of the
pooled statistic. With PVT the anchor fixed point `D_g(z_p) = z_old^p` lives in the
same estimator coordinate as the stored means/covariances (`E[z_p]`, not `E[z_+]`),
removing the estimator bias between the object the anchor nails down and the object
the readout stores/compares. All other terms (`L_old2new`, cycles, pair, AC, APG
operator, support refresh, transport, readout) keep their exact parent formulas on
`z_p` / `z_old^p`.

## 5. Mechanism path and code map

- **New module** `src/approach/h6_c114_pvt.py`: `flag_enabled(cfg)` (`GLIA_H6_PVT`
  kill switch), `pool_features(z_pos, z_neg) -> (z_pool, stats)`,
  `pooled_old_features(z_single, old_model, images) -> (z_old_pool, stats)`,
  `pooled_view_stats`, `accumulate(owner, stats)`. No trainable parameters.
- **`src/approach/bicyc_apg.py`**: `_pvt_enabled()`; `_pvt_pool_features(images,
  features, t, epoch, batch_idx, num_batches)` computes
  `z_flip = self.model(torch.flip(images, dims=(3,)))`, pools, emits batch telemetry
  (every 100 batches or last) and fails closed to the parent single-view feature;
  in `train_backbone`, immediately after `features = self.model(images)` (before
  routing, before the early-epoch detach), when enabled, `features` becomes the pooled
  tensor; APG state `h_np`, `_route_features`, CE, AC, KD all see the pooled tensor;
  per-task aggregate `h6_c114_pvt` emitted at task end.
- **`src/approach/bicyc.py`**: in `distill_bidirectional`, when the flag is enabled
  and the batch's pooled feature is active (`_pvt_batch_active`), the frozen teacher
  `z_old` is replaced by `pooled_old_features(z_old, self.old_model, images)`
  (no_grad); PVQ eval branch untouched.
- **`src/approach/bicyc_lebt.py`**: same pooled old teacher in `_distill_routed`
  (the LEBT-active path for t>=5); all other terms unchanged.
- **`src/approach/h6_invariant_ops.py`**: appended flags
  `use_pooled_view_query_readout=False` (C101 PVQ) and
  `use_pooled_view_consistent_training=False` (C114 PVT).
- **`src/approach/glia61/config.py`**: `H6-AR` carries
  `use_pooled_view_query_readout=True, use_pooled_view_consistent_training=True`;
  alias `H6-AR-PVT = dict(H6-AR)`; registry list includes `H6-AR-PVT`.
- **`src/approach/pgq_state.py`**, **`fsccl74/run_h6_reset.py`**: `H6-AR-PVT`
  registered in the QMC-GC map and seed/PGQ-diagnostic allowlists (same pattern as
  C101/C111).
- **`tests/test_h6_c114_pvt.py`** (9 tests V1–V9) and ported PVQ/TTFC tests.

## 6. Invariants and safety properties

1. Flag off or other variant: bit-identical parent path (helpers never called).
2. No new parameters, losses, weights, masks, optimizer settings, schedule, state
   writes or readout changes; no task index, protocol branch or future information.
3. `pool_features` returns the exact arithmetic mean; gradients are exactly 0.5 to
   each view; identical views reduce to the parent value exactly; finite checks and
   shape checks; fail-closed to the single-view parent feature with numeric reason.
4. Frozen old teacher computed under `torch.no_grad`, same flip pairing as the stored
   prototype estimator; failure falls back to single-view old teacher.
5. Cost side effect (documented): one extra backbone forward (+ its backward graph) per
   training batch and one extra no-grad teacher forward; BatchNorm running statistics
   update twice per optimizer step (EMA momentum effectively doubled per step). No
   change to data order, RNG streams or optimizer schedule.

## 7. Verification contract (Worker Stage 0, CPU)

- AST parse of all modified/new files.
- `tests/test_h6_c114_pvt.py` (9 tests): flag/alias/kill-switch and registry; exact
  mean and 0.5/0.5 gradient split; analytic stats (chord, pool shift, norm ratio,
  cosine); pooled old teacher exactness/detachment/flip-invariant reduction; bad-input
  and model-failure fail-closed; `Appr._pvt_pool_features` integration (pooled tensor,
  gradient split, counters, telemetry record); fail-closed integration (returns input
  unchanged, `pvt_fail_closed`, old-teacher pooling deactivated); `accumulate`
  exactness; source wiring (pooling before routing, both distillation paths pool the
  old teacher, config/PGQ/runner registration).
- Server CPU independent-directory tests with per-file SHA256 verification + related
  regression (16 modules, 112 tests) + PVQ/TTFC tests.

## 8. Falsification conditions

- Inert mechanism: `pvt_active = 0` on batches, or `pvt_view_chord_mean ~ 0` and
  `pvt_pool_shift_mean ~ 0` (views effectively identical, PVT reduces to parent).
- Active mechanism (`pvt_active=1`, chord/shift > 0, `pvt_old_pool_delta_mean > 0`)
  but any 10ep P0/P3 signed delta <= 0, or P0 coverage < 8/10, or P3 coverage < 16/20.
- Retention degradation: F_last worse or terminal coverage lower than the exact C101
  PVQ parent cells (identity-matched), or long-horizon reversal at 30ep/200ep.
- No improvement of late-task immediate acquisition `I_t` on the recurring thin cells
  (P3 t14/t19, P0 t9) despite active pooled training.
- Any unintended change beyond the training feature statistic / frozen teacher
  coordinate (readout, transport state, losses, weights, masks, optimizer, schedule),
  or any task-index / protocol-dependent behaviour.

## 9. Experiment plan (Controller-scheduled only)

- Stage 1: 10ep seed0 P0/P3 `H6-AR` (= `H6-AR-PVT`) vs matched Official B0,
  `v3_strict_screening_v3seed0`; paired diagnostic vs exact C101 PVQ parent cells.
- Stage 2 (only if stage 1 passes): 30ep seed0 P0/P3 confirmation.
- Stage 3 (only if stage 2 passes): 200ep seeds [0,1] P0/P3 final acceptance.
- Read first: `h6_c114_pvt` (`pvt_view_chord_mean`, `pvt_pool_shift_mean`,
  `pvt_pool_norm_ratio_mean`, `pvt_old_view_chord_mean`, `pvt_old_pool_delta_mean`,
  activation/fail-closed fractions), PVQ telemetry, per-task `I_t/R_t/D_t`, canonical
  six deltas and coverage. Stop at first failed gate; no tuning. Worker runs no GPU
  training.
