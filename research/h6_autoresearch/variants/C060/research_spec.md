# C060 — VMWB: View-Matched Within-View Birth Moments

- Candidate ID: C060 (Candidate B of task `evolve_C059_01_0ad8ebff`, variant_index 1)
- Parent lineage: C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`); worktree base `2e38e36b2b41ec43a246f3e96da3530edc20f2a2` (`src/`, `tests/`, `fsccl74/` identical to C015).
- Status: IMPLEMENTATION_READY (formal experiments and Gate decisions belong exclusively to Controller).

## 1. Problem and source-level bottleneck

### 1.1 Shared empirical bottleneck (task-level cross-task interference)

C015's 10ep/30ep formal `acc_tag` gains over B0 are constrained by cross-task prototype competition, not by
within-task feature separation. Using canonical `acc_tag` (`OfficialAppr.eval` reached via
`patch_eval_official`, `run_h6_reset.py:86-98`) together with `acc_taw` (argmin restricted to the evaluated
task's classes, `bicyc.py:709`) from immutable server runs:

- 10ep seed0 P0: `dtag = +1.44 = dtaw (+2.35) + dgap (-0.91)`, where
  `dgap = (tag_cand - taw_cand) - (tag_B0 - taw_B0)`. `dtaw > 0` on 10/10 tasks, yet cross-task competition
  gets relatively worse, leaving t1 at exact tie `0.0`, t7 `+0.2`, t8 `+0.4`, and t5/t9 negative (`-0.3`, `-2.0`).
- 10ep seed0 P3: `dtag = +1.94 = dtaw (+3.98) + dgap (-2.04)`. Failing tasks t8 (`dtaw=+13.6, dgap=-14.4 -> dtag=-0.8`)
  and t19 (`+11.0, -13.6 -> -2.6`) lose entirely through cross-task competition despite large within-task gains.
- 30ep seed0 P3 early tasks t1..t5: `dtaw = [-0.2, 0.0, +2.2, -0.6, -0.6]` (non-degraded) vs
  `dgap = [-3.2, -4.0, -2.4, -1.4, -1.0]` -> terminal `-3.4, -4.0, -0.2, -2.0, -1.6` (coverage 13/20).
- 30ep seed0 P0: t6 `dtaw=+2.0, dgap=-4.2 -> -2.2`; t5 `dtaw=+0.9, dgap=-2.1 -> -1.2` (P0 coverage 5/10).

### 1.2 C060's causal explanation: birth sufficient statistics are not matched to the readout's view distribution

**Source facts (read-only verified):**
1. `src/approach/bicyc.py:549-594` (`create_distributions`, **never modified by any of C001–C058**, verified by
   AST touch mapping over all 58 candidate commit SHAs):
   - Line 551: `transforms = val_loader.dataset.transform`.
   - `src/datasets/data_loader.py:351-352`: both `val_dset` and `tst_dset` are constructed with `tst_transform`
     (deterministic test transform without `RandomHorizontalFlip`; train-only flip lives in `trn_transform`).
   - Lines 569–578: for each class the code runs `feats = self.model(images)` and
     `feats_flip = self.model(torch.flip(images, dims=(3,)))` and writes them into `class_features` as `2*len(ds)`
     stacked rows (`[F0; F1]`), then computes `mu = class_features.mean(0)` and `cov_raw = torch.cov(class_features.T)`.
2. Canonical evaluation (`src/main_incremental.py:303` `appr.eval(u, tst_loader[u])`, `bicyc.py:688-708`):
   computes **one** forward pass `features = self.model(images)` on unflipped `tst_loader` images (loaded with
   `tst_transform`) — **never** on `torch.flip` features. So the readout scores a **single-view (unflipped)**
   feature distribution, whereas newborn prototypes are initialized with a **50/50 two-view pooled** Gaussian!

**Statistical consequence (exact finite-sample identity, no approximation):**
Let `F0` be `n` view-0 features and `F1` be `n` view-1 features of the same images with sample means
`mu0 = mean(F0)`, `mu1 = mean(F1)`, view difference `d = mu0 - mu1`, per-view unbiased covariances
`c0 = Cov(F0)` (`torch.cov`, denominator `n-1`), `c1 = Cov(F1)`, and `cov_within = (c0 + c1)/2`.
For the stacked matrix `M_pool = [F0; F1]` (`2n` rows), standard two-group sum-of-squares decomposition with
common Bessel denominator `2n - 1` gives exactly:
```
mu_pool  = (mu0 + mu1)/2
cov_pool = [2(n-1)/(2n-1)] * cov_within + [n / (2(2n-1))] * d d^T
```
(Hence `cov_within = ((2n-1)/(2(n-1))) * (cov_pool - [n/(2(2n-1))] d d^T)`.) Two systematic errors follow:
1. **Prototype center bias**: `mu_pool` is shifted from the unflipped population target `mu0` by `-d/2`.
   After L2 normalization in `eval`, prototype direction `v_pool = normalize(mu_pool)` differs from the
   unflipped direction `v_0 = normalize(mu0)` by angle
   `θ_mu = arccos( (mu0 · mu_pool) / (||mu0|| ||mu_pool||) )`. For small shift relative to mean norm,
   `sin θ_mu ≈ ||d_tan|| / (2 ||mu0||)` where `d_tan` is the component of `d` orthogonal to `mu0`. Since
   normalized chord distance `||u_hat - v||^2 = 2(1 - cos θ)` is purely angular, this prototype direction error
   directly shifts decision boundaries against all other classes' prototypes.
2. **Phantom rank-1 variance direction in readout precision**: `cov_pool` contains an additive rank-1 term
   `α_n d d^T` with `α_n = n/(2(2n-1)) ≈ 1/4` whose trace is `α_n ||d||^2`. Unflipped test features `F0` have
   **no** such variance component. By Sherman–Morrison on the unnormalized covariance `S + α d d^T`,
   `(S + α d d^T)^{-1} = S^{-1} - (α S^{-1} d d^T S^{-1}) / (1 + α d^T S^{-1} d)`, so extra variance along `d`
   **lowers precision along `d` and directions correlated with `d`**. After `shrink_cov(.,3)`, `norm_cov` and
   `inv` (lines 360-365 of `bicyc.py`), this shifts `R_c` correlations and eigenvectors of `P_c = R_c^{-1}`.
   A class with larger flip asymmetry `d` gets a **wider Mahalanobis acceptance lobe along its `d` direction**
   and distorted cross-direction off-diagonals — and because `d_c` differs across classes and birth cohorts
   (backbone flip equivariance evolves unevenly under task-local CE, LEBT `P_D` routing and APG `P_old`), the
   readout precision geometry carries a **cohort-varying non-discriminative perturbation** that increases
   cross-task interference (`dgap < 0`) without contributing to single-view class separation (`taw`).

**Why this matters specifically for protocol generalization (P0 vs P3, short vs long horizon):**
- A class's flip asymmetry vector `d_c` at birth depends on how much backbone features at task `u` equivariantize
  horizontal flip, which is modulated by LEBT/APG gradients and by `nepochs` (10 vs 30 vs 200). Pooling views
  injects `0.5 d_c` and `α_n d_c d_c^T` into the permanent prototype state. Different cohorts enter with
  different amounts of phantom variance; on P3 each task has only 5 classes and there are 19 boundaries
  (vs 9 on P0), so relative cross-cohort heterogeneity of `P_c` is reshuffled differently over twice as many
  hops and per-task angular scales differ. Removing the systematic view-mean contamination aligns birth moments
  with the actual single-view readout distribution by construction, with no protocol-dependent parameter.

## 2. Core hypothesis (falsifiable)

**Replacing the flip-pooled newborn mean and pooled-sample covariance with the view-matched unflipped mean
`mu* = mean(F0)` and the average within-view covariance `cov* = 0.5 (Cov(F0) + Cov(F1))` at class birth in
H6-AR (leaving `shrink_cov`, `covs_raw` append, QMC transport, training losses, APG/LEBT operators and readout
code unchanged) removes the view-shift bias and rank-1 phantom variance from newborn Gaussian prototypes,
making each class's prototype direction and correlation precision consistent with the single-view features
actually classified by `eval`. This reduces cross-task interference (`dgap`) while preserving within-task
separability, improving 10ep and 30ep terminal coverage on both P0 and P3 under one shared algorithm.**

Why `cov_within = 0.5(Cov(F0)+Cov(F1))` rather than `Cov(F0)` alone:
- Under view covariance symmetry (`E[c0] = E[c1] = Sigma_within`), `cov_within` is an unbiased estimator of the
  same single-view covariance with lower Monte Carlo variance (averages two conditionally correlated but
  distinct view-dispersion estimates), whereas `cov_pool` has guaranteed non-zero expectation bias
  `α_n E[d d^T]` plus Bessel-weight distortion. The between-group mean difference `d` is exactly removed from
  second moments while its first-moment contamination is removed by using `mu0` directly.

## 3. Mathematical derivation and properties

Variables: `F0, F1 ∈ R^{n×S}` (`n` samples per class for current task, `S=64`), `mu0 = F0.mean(0)`,
`c0 = torch.cov(F0.t())`, `mu1 = F1.mean(0)`, `c1 = torch.cov(F1.t())`.
VMWB birth moments:
```
mu_star    = mu0
cov_raw*   = 0.5 * (c0 + c1)
cov*       = self.shrink_cov(cov_raw*, self.shrink)
if adaptation_strategy == "diag": cov* = diag(diag(cov*))   # same branch condition as parent
```
1. **Exact bias removal under unflipped readout**: `E[mu_star] = E[f0] = mu0_pop` (unbiased for unflipped test
   feature mean under i.i.d. training samples); `E[mu_pool] = mu0_pop + d_pop/2` (biased by half view shift).
   For second moments under symmetric within-view covariance `E[c0] = E[c1] = Sigma0_pop`,
   `E[cov_raw*] = Sigma0_pop`, whereas `E[cov_pool] = (2(n-1)/(2n-1)) Sigma0_pop + (n/(2(2n-1))) E[d d^T]`.
2. **Distance in readout space**: for unit-normalized query `u_hat` and class prototype, canonical cost is
   `d_c = (u_hat - v_c)^T P_c (u_hat - v_c)`. Expanding around `u_hat = v_0`:
   `d_c(u_hat) ≈ (u_hat - v_c)^T P_c (u_hat - v_c)`; removing `θ_mu` direction error and `α_n d d^T` radial
   perturbation removes a systematic additive bias from both `v_c` and `P_c` before they enter cross-task argmin.
3. **Symmetry and PSD**: `c0`, `c1` symmetric PSD -> convex combination `cov_raw*` symmetric PSD. Unlike
   projection tricks that zero blocks, `cov_raw*` does not create exact zero eigenvalues (`cov_within` retains
   all within-view variances). No matrix square root, Cholesky or inversion is added by VMWB (`train_loop`
   computes `inv` on `shrink_cov(cov,3)` exactly as parent).
4. **Propagation through transport**: after birth, `self.means`, `self.covs`, `self.covs_raw` are written with
   exact parent shapes and dtypes; QMC `on_birth` initializes quadrature metadata from `self.means[c]`/`self.covs[c]`
   via parent's unchanged post-hook; subsequent boundaries use parent `A_g` QMC pushforward unchanged. Thus
   cleaner initial moments propagate cleanly through the standard transport recursion without modifying it.

## 4. Mechanism design and code map

- `src/approach/h6_c060_vmwb.py` (new pure module):
  - `vmwb_enabled(cfg, variant=None)` — double gate `GLIA_H6_VARIANT == "H6-AR"` and config flag.
  - `compute_view_matched_moments(f0, f1)` — validates equal 2-D shapes, `n >= 2`, finiteness; returns
    `(mu0, cov_within, stats)` where `stats` includes exact ANOVA reconstruction check `anova_recon_rel_err`,
    `rank1_between_trace` (`α_n ||d||^2`), `between_var_frac` (`rank1_between_trace / trace(cov_pool)`),
    `view_diff_norm`, `mu_shift_norm`, `mu_ang_shift_deg`, `cov_rel_change`. Pure tensor ops under no-grad/detach.
  - `summarize_birth_records(rows)` — per-task mean/min/max summary.
- `src/approach/bicyc_lebt.py`:
  - `_c060_birth_override_active(self, trn_loader, num_classes_in_t)` — config+variant gate plus dataset metadata
    (`labels`, `images`, non-empty) check.
  - `_c060_create_birth_moments(self, t, trn_loader, val_loader, num_classes_in_t)` (`@torch.no_grad()`) —
    replicates parent `create_distributions` lines 550-585 per-class dataset construction verbatim
    (`train_indices = torch.tensor(trn_loader.dataset.labels) == c + self.task_offset[t]`,
    `ClassMemoryDataset` / `ClassDirectoryDataset` with `val_loader.dataset.transform`, `DataLoader(batch_size=128,
    num_workers=trn_loader.num_workers, shuffle=False)`), collects `F0` and `F1` via list `torch.cat` (avoids
    partial-batch zero-fill risk while identical for all batches), computes VMWB moments, appends to
    `self.means`, `self.covs`, `self.covs_raw` exactly like parent, emits one `c060_view_matched_birth` record
    through `self._apg_emit` (fallback `GLIA_DIAG_PATH`), returns `None`. Clean fallback to
    `super().create_distributions(...)` (before any append) if a class has `< 2` samples.
  - In `create_distributions`: only `out = super().create_distributions(...)` is replaced by
    `if self._c060_birth_override_active(...): out = self._c060_create_birth_moments(...) else: out = super()...`.
    All subsequent lines (including `_pgq.on_birth` on `self.means[c]`/`self.covs[c]` and `record_task("birth")`,
    `_ln_acc` reset, `GLIA_DIAG_PATH` glial_diag) execute unchanged. Return value `out = None` identical.
- `src/approach/h6_invariant_ops.py`: `H6InvariantConfig` appends `use_view_matched_birth_moments: bool = False`.
- `src/approach/glia61/config.py`: only `"H6-AR"` enables `use_view_matched_birth_moments=True`.
- `tests/test_h6_c060_vmwb.py`: 10 CPU tests.
- Card: `research/h6_autoresearch/candidate_cards/C060-impl.md`.

## 5. Invariants

- `bicyc.py` is **not modified**: official B0 (`bicyc.Appr`) runs the exact original `create_distributions`.
  All non-H6-AR variants and flag-off H6-AR runs take `else: super().create_distributions(...)` with zero extra
  forwards and bit-identical outputs (unit-tested `torch.equal` on `means/covs/covs_raw`).
- No changes to transport (`_adapt_unrouted_quadrature`, `_adapt_routed`, QMC `map_class`), `covs_raw` sync rules,
  backbone training (`train_backbone`, `_distill_routed`, `loss_ac`, cycles, anchors), LEBT/APG masks or state,
  optimizer or LR schedule, `train_loop` `covs_inverted` computation, `eval`, `official_metrics.py`, `dataset_config.py`,
  `run_b0_official.py`, `identity_pins.json`, `FROZEN_H6_EFF` (`2d93f81d...b287`).
- No task-index branching (`t` is passed to telemetry `task` field only, and used in `self.task_offset[t]`
  exactly as parent does), no protocol string literals (`P0`/`P3`), no `num_tasks` branch, no old exemplars,
  no future information, no extra RNG consumption (model eval forward under `no_grad` only; note DataLoader
  `shuffle=False` deterministic order -> identical sample order to parent).

## 6. Verification Contract

Unit tests (`tests/test_h6_c060_vmwb.py`, 10 tests):
1. Exact finite-sample ANOVA/Bessel identity for `n=2, 17, 137` (`anova_recon_rel_err < 1e-6`).
2. Pure view shift `f1 = f0 + s`: `cov_within == Cov(f0)` and `cov_pool - [2(n-1)/(2n-1)] cov_within` has exactly
   one non-zero eigenvalue `α_n ||d||^2` (others `< 1e-3` relative).
3. Identical views `f1 = f0`: `rank1_between_trace == 0`, `mu == mu0` exactly.
4. Population simulation (20 Monte Carlo replications): `mu_star` MSE to `mu0_pop` < pooled `mu` MSE, and
   `cov_within` MSE to `Sigma0_pop` < `cov_pool` MSE.
5. Input validation (`n<2`, shape mismatch, NaN) and H6-AR-only config gating + `FROZEN_H6_EFF` hash exact.
6. Flag-off `bicyc_lebt.create_distributions` `torch.equal` to `bicyc.Appr.create_distributions` on identical inputs.
7. Flag-on full `bicyc_lebt.create_distributions` output (`means`, `covs`, `covs_raw`) matches independent manual
   computation from `ClassMemoryDataset` (`atol=1e-5`), emits one `c060_view_matched_birth` record with
   `between_var_frac_mean > 0`, `mu_shift_norm_mean > 0`, `calls == n_classes`, and initializes `_pgq` birth.
8. Second-task birth appends without touching earlier classes, uses `task_offset[t]` class labels exactly, updates
   `_pgq.birth_task` for new classes with birth task `t`, emits `task=t` telemetry.
9. Clean parent fallback when class sample count `< 2` (no partial state mutation, bit-equal parent result, no
   VMWB telemetry), and non-H6-AR env gate False even if cfg flag True.
10. Summary helper correctness and `train_loop`-style `shrink_cov(3)->norm_cov->inv` finite/invertible on VMWB covs.

Server independent-copy CPU verification: fresh named remote dir per candidate/round, base `git archive` +
candidate payload overlay, per-file SHA256 match, local and remote AST parse, new tests + 13 related regression
modules (`test_h6_c015_support_pold_calibration`, `test_h6_invariant_ops`, `test_r341_pgq`, `test_scope_inert`,
`test_h6_affine_support`, `test_h6_c009_separability_apg_exposure`, `test_r346_capsules`,
`test_r342_1_readout_parity`, `test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`,
`test_apg_refresh_cadence`, `test_r343_stage1_wiring`), remote cleanup. CPU only, no formal training.

## 7. Falsification conditions

1. Dispatch/inert failure: missing `c060_view_matched_birth` record on any task (including task 0), `calls != num_classes_in_t`,
   `vmwb_applied != 1`, `between_var_frac_mean <= 0` on all tasks (would mean view means identical -> mechanism has
   no effect on variance), or `mu_shift_norm_mean` and `cov_rel_change_mean` both zero everywhere. Non-H6-AR or
   flag-off runs emitting VMWB records or differing from parent also falsify invariance.
2. Math/source parity failure: flag-on `means/covs/covs_raw` deviate from exact `mu0` and `0.5(Cov0+Cov1)` formula,
   or `_pgq` birth hashes disagree with final newborn state, or parent B0 `create_distributions` changes.
3. Mechanism-pathway failure: VMWB active with non-zero moment changes, yet `dgap` (cross-task `tag - taw` gap vs B0)
   does not improve on P0/P3 (e.g. any apparent gain comes from higher `taw` alone or random reshuffle), or
   `F_last` / `d_F_last` degrades on both protocols.
4. Formal 10ep seed0 v3_strict Gate failure (Controller-owned): any of six signed deltas `<= 0`, P0 coverage `< 8/10`,
   or P3 coverage `< 16/20`. Margin-specific watch items: P0 t1 (`0.0` tie), t7 (`+0.2`), t8 (`+0.4`) must not drop
   below `B0`; P3 t5 (`+0.2`), t11 (`+0.4`) must not drop below `B0` while t8/t13/t14 improve or hold.
5. Long-horizon failure: 30ep seed0 fails six positive deltas or coverage (`>=8/10` P0, `>=16/20` P3) or fails to
   beat parent coverage (P0 > 5/10, P3 > 13/20); 200ep seeds `[0,1]` fail mean delta or per-seed coverage gates.

## 8. Formal experiment plan (Controller-owned)

- Separate Controller commit on base `2e38e36b...` from `variant_worktrees[1]`; `GLIA_H6_VARIANT=H6-AR`,
  `frozen_base_hash=2d93f81d...b287`, official B0 matched by protocol/budget/seed; Worker runs nothing on GPU.
- Live `task.gates` and `stage_config.json` checked read-only and consistent with prompt summary (`v3_strict`):
  - 10ep seeds `[0]` on P0 and P3: six signed deltas > 0 and coverage P0 >= 8/10, P3 >= 16/20 (`coverage` counts `>=`).
  - 30ep seeds `[0]` on P0 and P3: same.
  - 200ep seeds `[0, 1]`: six 2-seed mean signed deltas > 0 and each seed coverage P0 >= 8/10, P3 >= 16/20.
- Diagnostics to audit in formal Evidence:
  - `diag/apg_s0.jsonl` records `event="c060_view_matched_birth"`: count == number of tasks (`10` P0, `20` P3),
    `task` values `0..T-1`, `between_var_frac_mean` and `mu_ang_shift_deg_mean` distributions across cohorts
    (tests whether birth flip asymmetry varies systematically by cohort/budget), `anova_recon_rel_err_max < 1e-5`.
  - Canonical `acc_tag` and `acc_taw` decomposition (`dtag`, `dtaw`, `dgap`) vs C015 and B0 per task to test the
    cross-task interference hypothesis directly, plus `A_last`, `A_inc`, `F_last` and per-task terminal coverage.

## 9. Candidate card marker

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "H6 newborn prototypes pool unflipped and horizontally flipped features (equal weight) although canonical eval classifies only unflipped single-view features; by exact two-group ANOVA this injects a d/2 prototype direction bias and a rank-1 phantom covariance variance alpha_n*d*d^T along view-discrepancy direction, distorting correlation precision P_c differently across cohorts and increasing cross-task interference. Initializing H6-AR newborn prototypes with unflipped mean mu0 and within-view covariance mean 0.5(Cov0+Cov1) removes that bias and improves P0/P3 terminal coverage with unchanged transport, losses and readout code.", "falsifier": "If diag/apg_s0.jsonl lacks one c060_view_matched_birth record per task with vmwb_applied=1 and calls==n_classes, or if 10ep seed0 fails any of the six signed deltas or coverage (P0<8/10, P3<16/20), or dgap (cross-task tag-taw gap change vs B0) does not improve on P0/P3, or 30ep coverage/deltas fail, the hypothesis is falsified.", "activation_counts": ["apg", "lebt"], "effect_counters": {}} -->
