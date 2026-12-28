# C100 — MSKD: Moment-Sufficient Knowledge Distillation anchor (Bures–Wasserstein batch-Gaussian matching)

- **candidate_id**: `C100` (variant B, `variant_worktrees[1]`)
- **worktree_base_sha**: `d7f2b93ca2feb7b62e087da5393352b91561f9f3` (C074 TTFC + harness sync)
- **parent lineage**: C074 → C015 (H6-AR)
- **status**: research design + implementation-ready; formal experiments are Controller-owned.

## 1. Research problem

The failed round reference C098 (`GSG`) and sibling C097 (`SGNA`) both had
all six signed 10ep seed0 canonical deltas positive but missed terminal
coverage (C098 P0 8/10, P3 15/20; C097 P0 7/10, P3 15/20). The recurring P3
thin cells are `t5, t8, t13, t14, t19`. Decomposing the canonical `acc_tag`
matrix into `I` (own-task-end diagonal difference), `R` (later relative
change) and `D = I + R` gives two distinct failure shapes (C096 P3, manual
research): acquisition deficits on t10/t14/t19 (t14 I=−4.2, t19 I=−3.6) and
acquired-then-eroded tasks t8/t13 (I=+3.0/+2.6, R=−4.4/−4.8). A solution
must improve current-task acquisition **and** preserve the retention geometry
of already stored classes.

Source anatomy of H6-AR's stability channel (`bicyc_lebt._distill_routed`):
the only KD term whose gradient reaches the shared backbone is

```
L_new2old = mean_{b,s} ( D_g(z_new_b)_s - z_old_b,s )^2,
```

weighted by the frozen `lambda_bi = 2.95`; it trains both the distiller
`D_g` and (through `D_g(z_new)`) the backbone. All other routed terms detach
their feature target (`L_old2new` target `z_new.detach()`, cycles detach the
inner map, `L_pair` uses detached `z_new`, `L_engram` acts on `A_g`).
C089 P3 APG probes show this single KD feature gradient has norm ~0.08–0.12
versus ~0.01 for the routed CE term on LEBT-active tasks, and C093 showed the
global clip is dominated by private distiller/adapter norms (~200–350), so
the shared feature-gradient composition (the locus of variant A) matters.
C100 targets a different scientific question: **what statistical functional
of the teacher–student feature relation should the backbone anchor actually
preserve?**

H6's entire memory is moment-based: each class is one Gaussian
`(mu_c, Sigma_c)`, transported by QMC to match mean and covariance, and the
canonical readout scores queries by a quadratic form of L2-normalised
features and prototypes. The instance-wise MSE, however, is not a function
of the two batches' moment state alone: expanding it gives

```
E||D(z) - z_old||^2 = ||mu_new - mu_old||^2
                      + tr(Sigma_new) + tr(Sigma_old)
                      - 2 tr(Cov(D(z), z_old)) ,
```

where the last cross-covariance term depends on the arbitrary **sample
pairing** between the two batches (and on instance-level idiosyncrasies of
an out-of-domain teacher response on current-task images). Two batches with
identical means and covariances can have very different parent MSE if their
rows are permuted. The pairing term consumes backbone capacity without
being part of the object the Gaussian memory and quadratic readout preserve.

## 2. Core scientific hypothesis

**H_B (moment sufficiency of the backbone stability anchor):** The backbone
anchor should constrain the *distribution* of the D-mapped student features
to the frozen teacher's batch feature distribution at the level the memory
and readout actually use — first and second moments — rather than pinning
arbitrary instance correspondences. Replacing `L_new2old` by the squared
2-Wasserstein (Bures–Wasserstein) distance between the two batch empirical
Gaussians divides the anchor gradient into a mean-matching and a
covariance-matching component, removes the non-memory sample-pairing excess
(non-negative by the optimal-coupling inequality), and is permutation
invariant. Because the removed part is instance noise, the backbone has more
capacity for current-task CE acquisition (`I`); because mean and covariance
of the batch (including between-class spread and inter-class geometry) are
still matched, the stored Gaussian decision geometry is preserved (`R`).
The replacement uses no new coefficient, keeps the same MSE units and the
same degree-2 scale gauge, and is protocol-generic.

### Why this is a distinct scientific hypothesis (A/B independence)

| dimension | Candidate A (C099 Pareto merge) | Candidate B (C100 MSKD) |
|---|---|---|
| core causal explanation | The two objectives **conflict in direction** at the shared tensor; the vector sum cancels descent for CE and/or KD | The anchor's **statistical functional is over-parameterised**: instance-wise coordinate pairing penalises directions the Gaussian memory/readout does not use and allocates backbone plasticity away from CE; the problem is excess sample-level constraint, not vector cancellation |
| math mechanism | Post-hoc nonlinear operator on the already-computed CE and KD gradients: minimum-norm convex combination rescaled to the sum norm, implemented as a feature-tensor backward hook `g_in − g_c − g_k + g_new` | Replacement of the anchor loss itself by a permutation-invariant two-moment divergence `W2²/S = ||Δμ||²/S + Tr(Σ₁+Σ₂−2(Σ₁^{1/2}Σ₂Σ₁^{1/2})^{1/2})/S` between batch Gaussians; changes the KD gradient field at its source (D_g output and backbone through D_g) |
| falsifying prediction | Low conflict incidence (`pareto_active≈0`), or valid active merges (norm ratio 1, dots≥0) that fail to improve weak cells / worsen retention | Small or zero pairing excess (`parent_mse − W2²/S ≈ 0`, `w2_ratio≈1`) making it inert/identity, or active moment matching that fails to improve acquisition even though pairing excess is large, or loses old-class retention (`F_last`, t8/t13 `R`) because second moments under-determine class-conditional memory |
| action path | Feature-tensor backward hook after CE and KD are both computed; classifier/private gradients untouched | Inside `bicyc_lebt.Appr._distill_routed`'s `L_new2old` branch before `kd` is assembled: modifies both the distiller `D_g` gradient and the backbone gradient through `D_g(z_new)`; CE path untouched |

They can act simultaneously and are separately testable: A activates only on
negative-cosine batches with valid convex combination; B changes the anchor
on every LEBT-active batch where the student/teacher batch Gaussians differ
(and its target does not depend on cosine signs).

Closest prior candidates checked (none is a duplicate):
C094/C095/C096 MRAA additive angular anchor (sample-wise cosine residual),
C097 SGNA anchor scale-gauge rescaling (still instance-wise MSE),
C081 P_D-metric anchor (changes metric inside the same sample-wise MSE),
C020/C021 posterior transport (replaces D-gradient target by per-sample KL
posterior), C042/C069/C070/C073/C084/C090 boundary adapter refit/transport
(function of A-map state, not the backbone anchor functional), C051 SRWA
per-sample weights on `L_new2old` (still sample-wise squared error),
C065 FGC per-sample gradient conflict projection, C093 DABC clip reallocation.
No candidate replaced the instance-wise anchor by a permutation-invariant
batch moment divergence.

## 3. Mathematical formulation

For a current-task training batch `z_old = old_model(images)` (frozen,
detached) and `z_hat = D_g(z_new)` (`z_new = features` of the new model,
differentiable), define empirical batch moments (`B ≥ 2`, `S = 64`):

```
mu_old = mean_b z_old_b,          Sigma_old = (1/B) sum_b (z_old_b - mu_old)(·)^T
mu_new = mean_b z_hat_b,          Sigma_new = (1/B) sum_b (z_hat_b - mu_new)(·)^T
```

C100 anchor (matching the parent per-entry MSE units by division by `S`):

```
L_MSKD = W2^2( N(mu_new,Sigma_new), N(mu_old,Sigma_old) ) / S
       = (1/S) [ ||mu_new - mu_old||^2
                 + tr(Sigma_new) + tr(Sigma_old)
                 - 2 tr( (Sigma_old^{1/2} Sigma_new Sigma_old^{1/2})^{1/2} ) ]
```

Properties and derivation:

1. **Non-negativity and identity**: each term is the squared 2-Wasserstein
   distance between two Gaussians; `L_MSKD ≥ 0` with equality iff
   `mu_new = mu_old` and `Sigma_new = Sigma_old`. If `z_hat == z_old` then
   `L_MSKD = 0` while the parent MSE is also 0.
2. **Optimal-coupling excess**: the parent MSE is the transport cost of the
   *paired* coupling, so `W2^2/S ≤ MSE_parent`; the difference
   `pairing_excess = MSE_parent − W2^2/S ≥ 0` is precisely the price of the
   arbitrary instance pairing that C100 removes (logged as telemetry).
3. **Permutation invariance**: `L_MSKD` and its gradient field depend only on
   batch moments; permuting rows of either input leaves the loss and the
   gradient assigned to each row unchanged as a function of the batch. (The
   parent MSE is not permutation invariant.)
4. **Gauge homogeneity**: under `z -> alpha z` both `L_parent` and
   `L_MSKD` scale as `alpha^2` (mean term `alpha^2`, covariance term
   `alpha^2` from trace and `alpha` squared in the matrix square root);
   unlike naive unscaled covariance matching, no extra dose drift with the
   feature-scale gauge is introduced. `L_MSKD` is dimensionless in the same
   way as the parent per-entry MSE.
5. **Gradient path**: `L_MSKD` depends on `z_hat` only through `mu_new` and
   `Sigma_new`; autograd flows through the covariance and matrix square root
   into `D_g`'s output and back to the backbone through `D_g(z_new)`. The
   teacher moments are detached constants. Numerical stability: both
   covariances receive the same scale-adaptive jitter
   `eps * 0.5(trΣ_new+trΣ_old)/S` (`eps=1e-6`) so both square roots are
   differentiable and the identity case stays exactly zero; `eigh` is used
   (fp32/float64; fp16 is promoted to fp32); non-finite input raises.
6. **Dose continuity**: `lambda_bi = 2.95` and every other term
   (`L_old2new`, `L_cycle_new`, `L_cycle_old`, `L_pair`, TCTC, engram, AC)
   stay unchanged; `L_MSKD` replaces only the `L_new2old` statistic in the
   default MSE branch of `_distill_routed`. No new weight, no task index, no
   class count, no protocol literal, no replay or future information enters.

## 4. Mechanism path and code mapping (worktree B, base `d7f2b93c`)

- `src/approach/h6_c100_mskd.py` (new): `flag_enabled(cfg)` (`GLIA_H6_MSKD=0`
  kill switch + `use_moment_sufficient_anchor`), `bures_wasserstein_anchor`
  as defined above returning `(loss, stats)`, and `MomentAnchorStats`
  accumulator (mean total/mean/cov/parent MSE/pairing excess/feature power/
  ratio per task).
- `src/approach/bicyc_lebt.py`: imports module; in
  `_distill_routed`'s default branch (`_dmode == "mse"` / no sample weights)
  the parent `L_new2old = F.mse_loss(z_old_hat, z_old)` is replaced, when
  the H6 flag is enabled, by `bures_wasserstein_anchor(z_old_hat, z_old)`
  and passed to `_c100_acc.update(stats)`. All other loss terms and the
  entire `kd = lam_bi*(L_new2old+L_old2new)+...` composition are unchanged.
- `src/approach/h6_invariant_ops.py`: appended-last dataclass field
  `use_moment_sufficient_anchor: bool = False`.
- `src/approach/glia61/config.py`: sets the flag `True` on the stable
  `H6-AR` entry only; `FROZEN_H6_EFF` hash untouched (`2d93f81d...b287`).
- `src/approach/bicyc_lebt_apg.py`: imports module; `__init__` constructs
  `self._c100_acc = MomentAnchorStats()` when the H6 flag is active and the
  kill switch allows; `post_train_process` emits one `h6_c100_mskd` JSONL
  record per LEBT-active task via `_apg_emit` (aggregated means over that
  task's batches) and resets the accumulator.
- `tests/test_h6_c100_mskd.py`: 10 CPU tests covering the Verification
  Contract (identity, translation/covariance decomposition, gauge
  homogeneity, permutation invariance vs parent MSE, finite-difference
  gradient check, fail-closed validation, autograd through a companion MLP,
  config/kill-switch/frozen hash/stats, source wiring).

## 5. Why the mechanism should transfer across protocols

- The anchor is defined from batch moments only; it has no task index,
  protocol literal, boundary count, class count or schedule. P0 (5 LEBT
  tasks) and P3 (15 LEBT tasks) instantiate the same estimator on every
  routed batch.
- `L_MSKD` is scale-homogeneous degree 2 exactly like the parent anchor, so
  the per-hop feature-scale dilation does not change the effective dose of
  the anchor relative to CE beyond what the parent already had (unlike
  C097's explicit gauge normalisation, no gauge factor is introduced).
- Because `L_MSKD` removes only the pairing excess (which grows with the
  number of samples and the teacher/student instance noise), the predicted
  effect is generic across budgets; at longer horizons / larger feature
  power the excess share may change and the telemetry (`w2_ratio_mean`,
  `pairing_excess_mean`) measures it directly.

## 6. Expected effects and side effects

- **P0 (10ep seed0)**: parent C098 profile +1.950/+0.760/+1.760, coverage
  8/10 (uncovered t5, t9). Expect all six signed deltas positive and
  coverage >= 8/10; t5/t9 diagonals are acquisition-shaped and should
  benefit from freeing instance-level anchor capacity. Telemetry should show
  `w2_ratio_mean < 1` (moment loss smaller than paired MSE) and positive
  `pairing_excess_mean` on LEBT tasks.
- **P3 (10ep seed0)**: parent C098 profile +1.630/+0.911/+0.520, coverage
  15/20 (uncovered t5, t8, t13, t14, t19). Expect improved diagonals on
  t14/t19 (acquisition) and preserved or improved relative retention on
  t8/t13 (mean+cov preservation of the batch feature geometry). Risk: the
  Gaussian memory stores *class-conditional* moments, whereas the batch
  moments mix current classes; if class-conditional structure or higher
  moments carry retention value that instance-wise MSE implicitly preserved,
  `d_F_last` or t8/t13 `R` can degrade. A second risk: removing the pairing
  term reduces the effective anchor gradient (by the excess), which could
  weaken old-class stability if the pairing term was load-bearing rather
  than noise.
- **Long horizon**: no dose schedule or task-indexed parameter; the
  representation-level gauge is preserved; at 30ep/200ep the pairing excess
  and `w2_ratio_mean` trend indicate whether the effect persists or vanishes.

## 7. Verification contract

| ID | Check | Test |
|---|---|---|
| V1 | identity: `z_hat == z_old` gives exact zero loss/covariance term | `test_identity_is_exact_zero` |
| V2 | translation equivariance: constant shift changes only mean term by `||delta||²/S` | `test_translation_only_changes_mean_term` |
| V3 | Bures covariance formula: scaling `z_old` covariance by `alpha` gives `(alpha-1)² tr(Σ)/S` | `test_covariance_scaling_has_bures_formula` |
| V4 | gauge homogeneity degree 2: scaling both inputs by `s` scales loss by `s²` | `test_gauge_homogeneity_degree_two` |
| V5 | permutation invariance of loss and gradient field, while parent MSE changes | `test_permutation_invariance_discards_pairing` |
| V6 | gradient finite/nonzero and matches finite differences in float64 | `test_gradient_finite_and_matches_finite_difference` |
| V7 | fail-closed validation (shape, B<2, non-finite) | `test_fail_closed_validation` |
| V8 | autograd integration through companion map: finite nonzero grads for features and map weights | `test_autograd_through_companion_map` |
| V9 | flag on H6-AR, default false elsewhere, kill switch `GLIA_H6_MSKD=0`, frozen hash unchanged, stats accumulator semantics | `test_config_flag_kill_switch_and_stats` |
| V10 | production wiring source assertions (`bicyc_lebt`, `bicyc_lebt_apg`, `h6_invariant_ops`) | `test_production_wiring_source` |
| V11 | server CPU related-regression subset green | server run (see `research_evidence.md`) |

Telemetry keys emitted per LEBT task (diag_counts aggregates per task):
`c100_mskd_active`, `c100_mskd_batches`, `c100_w2_total_mean`,
`c100_w2_mean_term_mean`, `c100_w2_cov_term_mean`, `c100_parent_mse_mean`,
`c100_pairing_excess_mean`, `c100_feature_power_mean`, `c100_w2_ratio_mean`.

## 8. Falsification conditions and decisive observables

1. **Inert**: `c100_w2_ratio_mean` ≈ 1 and `c100_pairing_excess_mean` ≈ 0
   on LEBT tasks (the paired MSE and the moment divergence coincide), so the
   functional change is a no-op; untested, no coefficient may be added.
2. **Active but non-binding**: `w2_ratio_mean` materially < 1 and positive
   pairing excess, yet any of the six 10ep seed0 signed deltas ≤ 0 or
   terminal coverage < 8/10 (P0) / 16/20 (P3).
3. **Retention collapse**: acquisition diagonals improve but `d_F_last`
   drops or P3 t8/t13 relative retention `R` worsens vs the parent profile,
   showing second-moment batch matching under-protects class-conditional
   memory.
4. **Acquisition does not improve**: pairing excess is large but P3 t14/t19
   and P0 t9 diagonals do not move, showing the removed pairing term was not
   the binding constraint on backbone plasticity.
5. **Protocol-specific / long-horizon reversal**: gain on one protocol only,
   or 10ep gain reversing at 30ep/200ep; non-finite/eigh failure in
   production (must raise, never silently skip).

Decisive observables: `c100_w2_ratio_mean`, `c100_pairing_excess_mean`,
`c100_w2_mean_term_mean` vs `c100_w2_cov_term_mean`, `c100_feature_power_mean`;
per-task canonical terminal deltas and I/R/D decomposition (P0 t5/t9; P3
t5/t8/t13/t14/t19); `epoch_end.train_acc` trajectory for t10/t14/t19 and
post-boundary relative change for t8/t13.

## 9. Experimental plan (Controller schedules; Worker does not run it)

- Stage 0 CPU: worktree B's `tests/test_h6_c100_mskd.py` plus 16-module
  related regression on CPU; no GPU training in Worker.
- Stage 1 10ep seed0 P0/P3 under live `task.gates` (`v3_strict`: six signed
  deltas strictly > 0, coverage >= 80% P0 8/10, P3 16/20). Stop on any
  failure; no coefficient tuning, no 30ep/200ep.
- If both protocols pass: 30ep seed0 confirmation and 200ep seeds [0,1] per
  Controller policy.
- Baseline caveat preserved: B0-H6WEIGHT vs Official-B0 identity is unresolved
  in inspected harness; 10ep results are diagnostic screening under the live
  Controller gate, no Official-B0 promotion claim.

## 10. Manual research requirements — item-by-item response

| Requirement (MR-20261228T151336Z-aabfdb) | How C100 responds |
|---|---|
| Distinguish I/R/D; solve both under-acquisition and relative-erosion; do not only add loss multiplier or only boost plasticity | C100 implements an independent hypothesis on the same two failure families: remove non-memory instance-pairing excess to free acquisition (`I`) while preserving batch mean/covariance geometry that the Gaussian memory/readout uses (`R`); no coefficient added, `lambda_bi` unchanged |
| User's C098 H6-AR-PARETO rule and its hardening | Delivered as Candidate A (C099) on its own worktree; C100 is the required second independent hypothesis, not a variant/parameter direction of Pareto (see §2 independence table) |
| Stage 0 CPU checks (autograd, gradients, invariants, kill switch) | V1–V11 in §7; tests include float64 finite-difference gradient check, permutation invariance, config/kill switch/frozen hash |
| Stage 1 taskwise trajectory analysis (t10/t14/t19 acquisition; t8/t13 retention) | Encoded in §8 observables and predicted effects; Controller executes; no tuning on failure |
| B0-H6WEIGHT vs Official-B0 caveat | Preserved verbatim in §9 and bundle notes |

## 11. Novelty summary

No prior candidate in C001–C098 replaced the backbone's instance-wise new→old
MSE anchor with a permutation-invariant batch-Gaussian Bures–Wasserstein
moment divergence. Closest families modify the anchor's weight/dose
(C051/C097), its metric (C081), its per-sample geometry (C094–C096), or the
boundary transport/adapter state (C042/C069/C070/C073/C084/C090); none
removes the sample-pairing excess implied by the exact decomposition of the
parent MSE.
