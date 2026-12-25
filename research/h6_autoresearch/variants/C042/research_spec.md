# C042 Research Spec — Variance-Unbiased Transport Operator Fitting (Pure-Transport Adapter Loss)

## 1. Problem and Core Hypothesis

C040 failed the 10ep screening Gate with six positive signed deltas but terminal coverage
`P0 7/10`, `P3 15/20`. Its parent C015 passed 10ep (`8/10`, `16/20`) and collapsed at 30ep
(`P0` coverage `5/10`, `d_A_last +0.02`, `d_F_last -0.43`; `P3` coverage `13/20`). Verified
telemetry in C015's 30ep logs (recorded in C018's immutable archive) shows old-class
mean within-class covariance trace growing from `273.6` to `605.2` on P0 (2.2x) and from
`325.8` to `1984.6` on P3 (6.1x), while between-class scatter stays comparatively flat
(`143.7→160.3` on P0, `156.7→388.7` on P3) and old SNR halves (`0.525→0.265` on P0,
`0.481→0.196` on P3).

Canonical `acc_tag` is computed by `OfficialAppr.eval` (enforced by
`patch_eval_official()` in `fsccl74/run_h6_reset.py` whenever `lebt_active` is True), using
`inv(corr(shrink_cov(cov, 3)))` — a correlation-matrix precision applied to L2-normalized
features. Scalar covariance trace itself is normalized out by `norm_cov`, so pure scalar
gauges (C016) are readout-invisible; what remains readout-visible is **correlation shape**
(eigenvalue ratios and eigenvector orientation of `R_c`) and mean directions.

Core hypothesis C042: **the transport-map fitting objective mixes two incompatible goals:
pointwise feature-map regression `||A(z_old)-z_new||^2` (transport estimation) and a
representation anti-collapse Cholesky-diagonal regularizer `alpha * loss_ac` that pushes
small Cholesky scales above `beta = 1.0`. `loss_ac` belongs to representation learning,
not to transport estimation. Inside `adapt_distributions` it biases the SGD-fitted map
`A_g` to inject extra variance along low-Cholesky coordinate directions of the pushforward
cloud even where the true displacement `z_old→z_new` does not expand variance. Because
this variance injection happens on every boundary hop and compounds through the Gaussian
recursion `Σ_{h+1} = Cov(A_{h+1}(N(μ_h, Σ_h)))`, its cumulative effect grows with transport
hop count (P3 transports early classes through up to 19 hops with smaller per-boundary
sample support, vs P0's 9 hops, matching P3's larger 6.1x vs 2.2x trace growth). Removing
`loss_ac` strictly from adapter transport fitting — while keeping `loss_ac` in backbone
training, QMC-GC moment estimation and affine support anchoring unchanged — yields a more
variance-unbiased second-moment pushforward, stabilizes readout correlation shape `R_c`
and protects long-horizon retention and borderline task coverage on both protocols.**

## 2. Verified Source Path (base 8d02c33f)

`src/approach/bicyc_lebt.py::Appr` has two H6 QMC-GC adapter training loops (both used by
H6-AR because `_pgq` is initialized for `quadrature_state_mode="qmc_gaussian_closure"`):

1. `_adapt_unrouted_quadrature` (`bicyc_lebt.py:712-857`), used when
   `not (self.lebt_active and self.adaptation_strategy != "none")` (early pre-onset tasks,
   e.g. `t < 5` under policy `lebt_start_task = 5`).
2. `_adapt_routed` (`bicyc_lebt.py:1226-...`), used when `lebt_active` is True (`t >= 5`).

In both loops (verified verbatim in source):
- `adapter` is warm-started from `self.adapter_module`, optimizer is
  `get_adapter_optimizer` (`SGD(lr=self.lr_adapter, momentum=0.9, weight_decay=5e-4)` with
  outer-epoch MultiStepLR milestones `(30,60,90)` — which at 10ep (`5` outer epochs) and
  30ep (`15` outer epochs) never fire, so LR is constant `0.01`).
- Inner loss terms: `loss_cur` (pair MSE on `z_old_to_new` vs `z_new`), optional ASP/probe
  blend (off by default), optional affine support anchor (`_h6_affine_support_teacher`
  returns weight, bias and weight `n_old / n_pairs` for `H6-AR` — active and left intact),
  and `if self.alpha > 0: ac, _ = loss_ac(z_old_to_new, self.beta); loss = loss + self.alpha * ac`.
  Runner passes `--alpha 1.0 --beta 1.0`, so `alpha = 1.0` and `beta = 1.0` are active.
- `loss_ac` (`bicyc.py:31-37`) computes `cov = torch.cov(features.T)`, Cholesky diagonal
  `ch_diag`, and returns `-clamp(ch_diag, max=beta).mean()`. Its gradient w.r.t. feature
  covariance is a **negative semidefinite matrix concentrated on Cholesky diagonal entries
  whose current std is below `beta`** — i.e., a one-sided variance floor pushing under-
  dispersed Cholesky coordinates upward. It is coordinate-order-dependent and not a pure
  transport geometry term.
- After SGD, mapped clouds `samples_new` come from `_pgq.map_class(c, old_means[c], old_covs[c], A_g, device)`
  (or `A_g` QMC clouds in `_adapt_routed`), and stored covariances are `self.covs[c] = self.shrink_cov(cov_raw_new, self.shrink)`.
  These QMC pushforward and moment-write steps are **left completely untouched** by C042.

## 3. Mathematical Formulation and Derivation

Let the transport map family be `A_{θ}` (with `A_g = x + (A_θ(x) - x) P_A` on LEBT-active
boundaries). Official/LEBT adapter SGD minimizes empirical risk over current-task paired
features `D_t = {(z^-_{old}, z^+_{new})}`:

`R_transport(θ) = (1/N_t) Σ_{i∈D_t} || A_g(z^-_{old,i}; θ) - z^+_{new,i} ||_2^2` (plus tiny support anchor `w_aff`).

The parent adds `R_ac(θ) = alpha * mean_k min( max(σ_k^Chol(Cov(A_g(Z^-))), 0), beta )`
(more precisely `-mean_k clamp(σ_k^Chol, max=beta)`). Differentiating `R_ac` w.r.t. batch
covariance `Σ_hat = Cov(Y)` gives a negative-definite push on small Cholesky scales, which
under SGD (fixed step `0.01` at 10ep/30ep and grad clip `1.0`) shifts the equilibrium map
away from pure regression toward maps with inflated Cholesky scales on weak modes.

For a linear (affine) local approximation `A_g(x) ≈ J x + b`, pushforward covariance of a
stored Gaussian `(μ_c, Σ_c)` is `J Σ_c J^T`. A pure MSE-trained `J` approximates the
cross-covariance regression `Σ_{z^- z^+} (Σ_{z^- z^-})^{-1}` restricted to the routing
mask. Adding `R_ac` perturbs `J` along directions of smallest Cholesky diagonal — and for
old Gaussian clouds whose within-class principal directions differ from current-task
coordinate directions, the perturbation to `J` projects onto off-principal correlation
entries, changing `R_c = corr(Σ_c)` in a hop-direction-dependent way.

Under `h` repeated boundary compositions, perturbations `ΔJ_h` compound multiplicatively
(`J_{1:h} = J_h ⋯ J_1`) with **first-order additive accumulation in log-covariance** and
second-order cross terms that inflate anisotropy variance as `O(h^2)` in expectation for
random-signed perturbations relative to independent per-boundary directions. Because P3
has 19 boundaries vs P0's 9, the number of compositions and the per-map sample size differ
structurally; removing the map-level `R_ac` term removes the systematic variance-floor
bias at its source rather than applying a post-hoc scalar correction to `Σ_c` after
corruption (which is both readout-invisible due to `norm_cov` and falsified by C016).

## 4. Why This Is Not a Closed Family Repeat

* Not C016 (scalar birth-trace gauge): C042 never rescales stored `self.covs` after write;
  it changes the SGD loss used to fit `A_g` and leaves `torch.cov(Y)` empirical pushforward
  untouched.
* Not C019 (affine surrogate covariance substitution `W Σ W^T`) or C021 (local Jacobian
  substitution `J Σ J^T`): C042 keeps the exact nonlinear QMC cloud pushforward
  `_pgq.map_class(...)` and empirical moment estimator bit-identical.
* Not C001–C004 (affine support anchor reparameterization): `_h6_affine_support_teacher`
  and `support_anchor_loss` are kept untouched and remain active in H6-AR.
* Not C037 / C005 / C025 (adapter momentum carry or gradient second-moment optimizer
  change): SGD optimizer, warm-start and LR schedule are untouched.
* Only one mathematical term (`alpha * loss_ac`) is removed from the two transport adapter
  fitting loops when enabled, gated by a dedicated H6 config flag.

## 5. Cross-Protocol Generalization and Expected Path

* Flag condition depends only on config and `self.alpha`, never on task index, task count,
  protocol label or class-count parity.
* Effect operates at each boundary's map-fitting objective identically on P0 and P3;
  differences in outcome arise naturally from each protocol's own boundary frequency and
  dataset size, not from protocol-conditioned parameters.
* Expected short horizon (10ep): cleaner transport maps slightly alter old Gaussian
  correlation ellipsoids; borderline tasks that suffered transport-induced covariance
  shape noise (P3 t8 which forgets 17.4pp vs B0 13.4pp despite +3.2 peak gain; P0 t5/t7/t8
  thin margins) gain retention stability. All six parent C015 deltas have headroom and
  training losses (`train_backbone` CE/KD) are completely unchanged, protecting backbone
  plasticity and `A_inc`.
* Expected long horizon (30ep/200ep): reduced compounding Cholesky variance-floor bias
  slows anisotropic shape drift of `corr(cov)` relative to pure pushforward, preserving
  `F_last` margin (C015 P0 30ep `d_F_last = -0.43` failure mode) and early-task terminal coverage.

## 6. Side Effects and Risks

* If `loss_ac` inside adapter fitting also prevented collapse of pushforward variance on
  narrow modes, removing it could make transported `cov_c` slightly narrower, increasing
  Mahalanobis self-penalty sensitivity. However, the readout already applies
  `shrink_cov(cov, 3)` (adding `3 * mean_diag` to the diagonal) before `norm_cov`, providing
  a strong isotropic regularization floor. We monitor `cov_trace_ratio` and `between_trace`
  in diagnostics to quantify actual scale/shape shifts.
* Removing `loss_ac` changes adapter weights slightly on each boundary — unlike an inert
  readout tweak, it WILL change canonical `acc_tag` (verified live path through
  `self.covs` → `covs_inverted` and `self.means`).

## 7. Code Mapping and Invariants / Verification Contract

* `src/approach/h6_invariant_ops.py`: append `use_pure_transport_adapter_fit: bool = False`.
* `src/approach/glia61/config.py`: `H6-AR` entry sets `use_pure_transport_adapter_fit=True`.
* `src/approach/bicyc_lebt.py`:
  - Add `_pure_transport_adapter_fit_enabled(self)` method (reads `_h6_cfg` or
    `_h6_hooks.cfg`, defaults False).
  - In `_adapt_unrouted_quadrature` and `_adapt_routed`: guard the `if self.alpha > 0:`
    `loss_ac` block with `and not _c042_pure_fit`; count skipped anti-collapse applications
    and collect mean mapped Cholesky diagonal when pure mode is active; emit one
    `c042_pure_transport_adapter_fit` JSONL record per boundary via `_apg_emit` when
    pure mode is active, and store `self._c042_last_transport_stats`.
* `tests/test_h6_c042_pure_transport.py`:
  1. Default flag False in `H6InvariantConfig()`, `QMC-GC`, `QMC-GC-C003`; True only in `H6-AR`.
  2. Method `_pure_transport_adapter_fit_enabled` defaults False on objects without hooks/cfg
     and reflects cfg toggle.
  3. Structural AST/source contract: both adapter loops gate `loss_ac` on the helper, and
     `train_backbone` backbone `loss_ac` is NOT touched by C042 (`bicyc_apg.py` unchanged).
  4. Numerical contract on a small CPU MLP fitting task: running the exact adapter loss
     composition with pure-transport mode produces mapped cloud covariance trace closer to
     pure MSE equilibrium and differs measurably from parent `alpha*loss_ac` fitting;
     and pure mode adapter weights still move (`||W_after - W_init|| > 0`) and map fit MSE
     decreases (pure transport fitting still learns the paired map — not an empty op).
  5. State lifecycle / moment parity: QMC pushforward moment write (`cov(Y)`, `means[c]`)
     and readout `norm_cov` invariance to scalar multiples preserved (sanity check that
     our mechanism changes shape through map fitting, not post-hoc scaling).

## 8. Falsification and Formal Experiment Plan (Controller-scheduled)

* Activation falsifier: boundary record `c042_pure_transport_adapter_fit` missing or
  `skipped_ac_steps == 0` on LEBT-active boundaries (where `alpha = 1.0 > 0`), or pure
  adapter fails to reduce training pair MSE on unit test.
* 10ep screening (Controller: protocols P0, P3, budget 10 epochs, seed `[0]`, matched B0):
  `task.gates["10ep"]` (`v3_strict_screening_v3seed0`) requires integrity OK, all six
  signed deltas > 0 and terminal coverage >= 8/10 on P0 and >= 16/20 on P3. Any failure
  falsifies sufficiency for strict 10ep. Single-seed scope only (`single_seed`).
* 30ep confirmation (only if Controller advances; seed `[0]`):
  `v3_strict_confirmation_v3seed0`. Additional mechanism-specific check: per-boundary
  `cov_trace_ratio` in `c042_pure_transport_adapter_fit` records stays closer to 1 than
  C015's observed growth, and P0 `d_F_last > 0` with coverage >= 8/10. Failure on coverage
  or `d_F_last` at 30ep after a 10ep pass falsifies the long-horizon retention hypothesis
  (and would align with C015's 10ep-pass → 30ep-collapse pattern).
* 200ep final acceptance (only if Controller advances; seeds `[0, 1]`):
  `v3_strict_final_acceptance_v3twoseed` — two-seed mean six deltas strictly > 0 and
  per-seed coverage >= 80% on both protocols. Worker never launches formal GPU training.

## 9. Candidate Card Block

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Applying the representation anti-collapse Cholesky-diagonal loss loss_ac inside boundary transport-adapter fitting injects variance-floor bias into pushforward maps that compounds across transport hops and distorts old-class readout correlation shape; removing loss_ac strictly from adapter fitting while preserving pure pair MSE, support anchors and QMC-GC pushforward yields variance-unbiased transport maps and improves long-horizon and per-task terminal coverage.", "falsifier": "Pure-transport adapter fitting is active with skipped_ac_steps > 0 and reduced training pair MSE, yet per-hop covariance trace ratios do not move toward 1 or 10ep coverage stays below P0 8/10 or P3 16/20 (and 30ep d_F_last does not stay positive).", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->
