# C041 Research Spec — Cross-Prototype Angular Separation (XPAS)

## 1. Problem and Core Hypothesis

The strict v3 gate at 10ep fails on **per-task terminal coverage**, not on mean accuracy:
C040 failed with all six signed deltas positive (`P0 +1.29/+0.451/+1.64`, `P3 +1.64/+0.893/+0.41`)
yet coverage `7/10` and `15/20`. Its parent C015 passed 10ep at `8/10` and `16/20` with
razor-thin passing margins (`P0` task1 `0.0`, task7 `+0.2`, task8 `+0.4`; `P3` task5 `+0.2`,
task11 `+0.4`) and a systematic negative newest task (`P0` task9 `-2.0`, `P3` task19 `-2.6`).

Decomposing C015's per-task terminal deltas into post-introduction peak delta and forgetting
shows two different phenomena:

* On the newest task (`P0` t9, `P3` t19) forgetting is exactly zero by construction
  (`max_{j>=i} a[j,i] - a[-1,i] = 0`), and the newest class Gaussian is created natively by
  `OfficialAppr.create_distributions` after backbone training (zero transport hops on its own
  covariance). Its deficit (`-2.0` / `-2.6` vs B0) is therefore **acquisition / cross-class
  confusion in the deployed readout**, not transport of that class's own Gaussian.
* Canonical `acc_tag` is computed by `OfficialAppr.eval` because
  `fsccl74/run_h6_reset.py::patch_eval_official` replaces `bicyc_lebt.Appr.eval` for
  `lebt_active` stages with `super(bicyc_lebt.Appr, self).eval` (`OfficialAppr.eval`). That
  readout is task-agnostic argmax over **all seen classes** of L2-normalized Mahalanobis
  distance `-||normalize(x) - normalize(mu_c)||^2_{R_c^{-1}}` where `R_c` is the correlation
  matrix from `shrink_cov(cov, 3)` + `norm_cov`.

Core hypothesis C041 (XPAS): **new-class features learned during backbone training drift
into angular regions close to transported old-class prototypes because task-local CE
(over only the current task's `local_C` classes with a fresh linear head on unnormalized
features) never penalizes similarity to old prototypes, while LEBT's `L_new2old` anchors
old features rather than separating new-class clusters from old class centres. Adding a
bounded, temperature-normalized cross-set log-mean-exp angular potential between current
batch features and old prototype means in the current feature frame reduces cross-task
prototype crowding and lifts coverage of weak/newest tasks without attenuating LEBT or APG.**

## 2. Source-Level Mechanism Path (verified at base 8d02c33f)

* `src/approach/bicyc_apg.py::Appr.train_backbone` (used via MRO: `bicyc_lebt` does not
  override `train_backbone`) computes `local_C = num_classes_in_t`, a fresh
  `criterion = self.criterion(local_C, self.S, ...)`, `features = self.model(images)`,
  `features_cls, features_kd, ... = self._route_features(features, t, P_np)` and calls
  `self.distill_bidirectional(t=t, base_loss=cls_loss, features=features_kd, distiller=distiller, adapter=adapter, images=images)`.
* In transport-aware mode `features_kd` is the unrouted identity view of `features`, so
  gradients added to the loss returned for `features_kd` flow **unmodified by `P`** into
  backbone parameters, alongside CE's `P g_ce` and KD's `g_kd`.
* `src/approach/bicyc_lebt.py::LEBTSpectralTransport.forward` computes
  `y = x + (net(x) - x) @ P` for `A_g` with `P = ctl.P_A` (symmetric), mapping old-space
  class means into the current new feature space. Its MLP is `Linear-GELU-Linear` with no
  BatchNorm or Dropout, so a `torch.no_grad()` evaluation on `old_means` is deterministic
  and side-effect-free.
* `_current_operator` in `bicyc_lebt_apg.py` is NOT changed by C041. Neither QMC-GC clouds,
  covariance state writes, `P_old`, APG `K`, nor `patch_eval_official` are modified.

## 3. Mathematical Variables, Objective and Gradient Derivation

At a training batch with feature matrix `Z = features_kd ∈ R^{B×S}` and `n_old` stored old
class means `M_old = means[:n_old]`:

1. Current-frame old prototype targets (detached):
   `m_c = normalize(A_g(mu_c))` for `c = 1..n_old`, where `A_g` is `ctl.wrap(adapter, "A")`
   when LEBT's `P_A` exists (otherwise `adapter`). Detach `m_c` so no gradient enters adapter
   weights or stored state.
2. Normalized current features: `u_i = z_i / (||z_i||_2 + eps)` with `z_i` from `Z` (`eps` via
   `torch.nn.functional.normalize` default `1e-12`).
3. Cosine similarities `s_{ic} = u_i^T m_c ∈ [-1, 1]`.
4. Temperature-normalized cross-set log-mean-exp potential at fixed temperature `tau = 0.1`:

   `L_xpas(Z) = (1/B) Σ_{i=1}^B tau * [ log( Σ_{c=1}^{n_old} exp(s_{ic}/tau) ) - log(n_old) ]`.

5. Total objective returned by `distill_bidirectional`:
   `total_out = total_parent + lambda_x * L_xpas`, with `lambda_x = 0.5`, and `kd_loss`
   returned unchanged for logging/probe compatibility.

Gradient properties (key cross-protocol invariants):

* With `p_{ic} = softmax(s_{i,:}/tau)_c = exp(s_{ic}/tau) / Σ_{c'} exp(s_{ic'}/tau)`, we have
  `∂L_xpas/∂s_{ic} = p_{ic} / (B tau)` and therefore **`Σ_{c=1}^{n_old} ∂(B L_xpas)/∂s_{ic} = 1`
  for every sample and every `n_old`**. Unlike mean-cosine repulsion `(1/n_old) Σ_c s_{ic}`
  (whose per-pair weight decays as `1/n_old` and whose direction is fixed to the mean of all
  old means), the softmax weighting concentrates budget on the most confusable old
  prototypes and keeps a constant total per-sample budget regardless of whether a protocol
  stores 25 or 90 old classes.
* On the unit sphere, `∂s_{ic}/∂u_i = m_c - s_{ic} u_i` (tangent projection). The exact
  unit-sphere gradient norm of `B L_xpas` per sample is
  `g_unit,i = || Σ_c p_{ic} m_c - (Σ_c p_{ic} s_{ic}) u_i ||_2`, which is in `[0, 2/tau]`
  after chain rule through `u_i` and bounded uniformly by `lambda_x / tau` on `u_i`. It is
  nonzero whenever probability mass spreads over non-collinear old directions (strictly
  positive in non-degenerate feature geometry).
* Boundedness: `L_xpas` lies in `[min_{i,c} s_{ic} - 0, max_{i,c} s_{ic}]` shifted by Jensen:
  `mean_c s_{ic} <= L_xpas_i/tau <= max_c s_{ic} + ...` precisely
  `mean_c s_{ic} <= tau log(mean_c exp(s_{ic}/tau)) <= max_c s_{ic}`. Hence `L_xpas ∈ [-1, 1]`
  is bounded and smooth (`C^∞`), with no hard threshold discontinuities.

## 4. Cross-Protocol Generalization Argument

* No task index threshold, task count, protocol literal, class-count ratio or future data
  enters. The mechanism activates whenever `n_old >= 1` (from `means.shape[0]` alone) and
  the config flag is enabled.
* The potential operates on unit vectors and cosine similarities, so global feature-norm
  drift (documented 3.4x–6x in `bicyc_lebt.py` C13 notes) is removed before similarity
  evaluation.
* Per-sample softmax budget normalization makes total similarity-gradient budget
  independent of `n_old`, which directly addresses the P0 (10 classes/task, `n_old=10..90`)
  vs P3 (5 classes/task, `n_old=5..95`) granularity difference.

## 5. Side Effects and Risk Analysis

* Repulsion from all old prototypes without an own-class positive term could push features
  toward inter-class boundaries if `lambda_x` is too large. We mitigate by (a) small fixed
  weight `0.5` relative to CE and `lambda_bi = 2.95` KD, (b) bounded potential in `[-1, 1]`,
  (c) softmax weights distributed over nearest prototypes rather than pushing toward any
  single arbitrary direction. Expected effect on `A_inc`: mild or positive (new classes
  clearer of old prototypes); worst case over-repulsion could reduce peak compactness —
  monitored by `A_inc` and `F_last` margins.
* Extra compute per training batch is one matrix multiply `[B,S] @ [S,n_old]` and one
  `n_old × S` matmul-free `A_g(mu_old)` under `no_grad` (two tiny 64→256→64 MLP layers on
  `n_old` rows): negligible compared to backbone ResNet forward/backward.

## 6. Code Mapping and Changed Files Plan

* `src/approach/h6_invariant_ops.py`: append `use_xproto_angular_separation: bool = False`,
  `xproto_sep_lambda: float = 0.5`, `xproto_sep_tau: float = 0.1` to `H6InvariantConfig`.
* `src/approach/glia61/config.py`: in `candidate_h6_config` `H6-AR` entry set
  `use_xproto_angular_separation=True` (defaults for lambda/tau inherited or explicit).
* `src/approach/bicyc_lebt_apg.py`: add `distill_bidirectional` override in `Appr` calling
  `super().distill_bidirectional(...)` and adding `lambda_x * L_xpas` when enabled, plus
  pure helper `_xpas_loss_and_stats(u_features, m_old, tau)` (testable standalone), counters
  `self._xpas_calls`, `self._xpas_active_calls`, accumulators, and one summary JSONL record
  per task end via `_apg_emit` (`event: "c041_xpas_summary"` in `apg_s<seed>.jsonl`).
* `tests/test_h6_c041_xpas.py`: unit tests for verification contract below.

## 7. Invariants and Verification Contract

1. Legacy/off parity: when `use_xproto_angular_separation=False` (default, `legacy`,
   `QMC-GC-C003`), `distill_bidirectional` returns the exact `(total, kd)` tensors from
   `super()` without arithmetic modification and no new records emitted.
2. `L_xpas ∈ [-1, 1]`, finite, symmetric-invariant to permutation of old prototype columns,
   and invariant to positive rescaling of `features` and `mu_old` rows (cosine property).
3. Softmax budget identity: for pure helper similarity gradient weights, `sum_c p_ic = 1`
   for all `n_old ∈ {5, 25, 50, 95}` (invariance to class count) and lower `tau` concentrates
   weights on highest-cosine prototypes.
4. Gradient flow: `L_xpas` backpropagates to `features` (nonzero `features.grad` on leaf
   tensor with `requires_grad=True`) and zero gradient to `means` or `m_old` (detached).
5. Frame transport use: when `ctl.P_A` is present, prototype targets use `A_g` pushforward;
   adapter parameters receive no gradient from XPAS.
6. No forbidden patterns (`task_id`, protocol literals, fixed task-count branches) in added
   `src/approach` lines.

## 8. Failure / Falsification Conditions and Formal Experiment Plan (Controller-scheduled)

* Mechanism-inert falsifier: `_xpas_active_calls == 0` or per-task summary
  `mean_max_cos <= 0` or `unit_grad_norm_mean < 1e-5` in non-degenerate feature space.
* Scientific falsifier at 10ep (seed 0, P0/P3, matched B0, live `task.gates` `v3_strict`):
  coverage `< 8/10` on P0 or `< 16/20` on P3, or any of the six signed deltas `<= 0`.
  Note 10ep seeds `[0]` are `single_seed` screening evidence only.
* Specific XPAS causal falsifier: `mean_max_cos` decreases relative to C015 trajectory
  (prototypes become angularly separated) yet newest-task terminal deltas do not improve
  and `F_last` margin narrows or turns negative — indicating repulsion disperses features
  rather than resolving cross-task confusion.
* 30ep confirmation (only on Controller promotion; seeds `[0]`): `v3_strict_confirmation_v3seed0`
  six positive deltas + coverage ≥ 8/10 and ≥ 16/20; check that 10ep pass translates into
  P0 `d_F_last > 0` retention (parent C015 failed 30ep with `d_F_last = -0.43`, coverage 5/10).
* 200ep final (only on Controller promotion; seeds `[0, 1]`):
  `v3_strict_final_acceptance_v3twoseed` two-seed mean six deltas > 0 and per-seed coverage
  ≥ 80% on both protocols. Stop/promote strictly by Controller; Worker runs no formal GPU training.

## 9. Candidate Card Block

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Task-local CE leaves new-task features unpenalized for angular crowding with old prototypes in the task-agnostic normalized-Mahalanobis readout; a temperature-normalized cross-set log-mean-exp angular repulsion against current-frame old prototype means reduces cross-task confusion and improves per-task terminal coverage.", "falsifier": "XPAS activations and nonzero feature gradients occur while 10ep P0 coverage <8/10 or P3 coverage <16/20, or mean max cosine to old prototypes decreases but newest-task terminal deltas do not improve and F_last margin worsens.", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->
