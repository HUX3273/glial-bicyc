# C044 — Polyak-Ruppert Iterate Averaging of the Boundary Transport Adapter

## Research Problem and Core Hypothesis

**Problem.** At every H6 boundary, the old-to-new transport map `A_g` is estimated by
stochastic gradient descent on current-task pairs `(z_old, z_new)` starting from the
backbone-trained adapter warm start. The fit is short (at 10ep: `nepochs // 2 = 5` epochs;
with batch 256 this is about 95 optimizer steps on P0 and 45 on P3), uses constant
`lr_adapter = 0.01` with SGD momentum `0.9` and clip 1.0, and stops at the last iterate.
That last iterate contains mini-batch gradient noise. `A_g` is then applied not only on the
current-task support but to every stored old-class Gaussian cloud (and this composed map is
applied again at each subsequent boundary; up to 9 hops on P0 and 19 on P3). Small
boundary-map errors therefore accumulate as a random walk in old-class means, covariances
and readout decisions. C015's 10ep P0/P3 coverage sits exactly at the threshold (8/10,
16/20); C015's 30ep within-class trace grew 2.2x (P0) and 6.1x (P3) while between-class
scatter stayed nearly flat. C042 changed the adapter objective by deleting `loss_ac` and
traded P0 `A_last` (+1.44 -> +1.07) for lower forgetting while losing both coverage cells
(7/10, 15/20). C041 added cross-prototype angular repulsion and also fell to 7/10, 15/20.
Thus perturbing the feature objective or transport target is fragile; a lower-variance
*estimator of the same transport map objective* is an orthogonal, unpunished lever.

**Core hypothesis (C044).** The boundary transport map estimate should be the tail
Polyak-Ruppert average of its SGD iterates rather than the final noisy iterate. Maintaining
an exponential moving average (EMA) of adapter parameters with universal decay
`beta = 0.95` during both adapter-fitting loops, and installing that average after the last
step so the QMC-GC pushforward uses `A_g(mean theta)`, reduces the variance of the fitted
transport map without changing the loss, gradients, dataset, warm start, LR schedule,
backbone features, or newborn class prototypes. Lower-variance maps should reduce cumulative
old-class Gaussian drift and forgetting, improving terminal coverage on both protocols
while preserving all six positive canonical deltas.

## Historical Evidence Basis

- Parent C015 (`7dfec3241f23`) passed 10ep v3_strict: P0
  `d_A_last=+1.440, d_A_inc=+0.469, d_F_last=+1.730`, coverage 8/10; P3
  `+1.940/+0.909/+0.740`, coverage 16/20. It failed 30ep confirmation with P0 coverage
  5/10 and `d_F_last=-0.43`; P3 coverage 13/20. The weak margin on 10ep and retention
  failure at 30ep define the problem.
- C042 (`63e18f45e3e7`) removed `loss_ac` from both adapter loops. It lowered forgetting
  (P0 `d_F_last` +2.01, P3 +0.60) but reduced P0 `A_last` to +1.07 and fell to coverage
  7/10, 15/20. This suggests map changes can trade A_last for F_last; a variance-reduced
  estimator of the *same* objective is a different intervention that should preserve the
  fit's conditional-mean target rather than bias it toward higher variance.
- C041 (`505a1652de79`) added XPAS angular potential in backbone distillation and fell to
  7/10, 15/20 despite broad P3 peak gains, because forgetting rose on early tasks.
- C037 (`d7aef4ab181d`) persisted curvature second-moment across boundaries to initialize
  a fresh momentum; C020/C023/C025/C027/C028 attempted momentum carry, metric transport or
  inverse consistency; all failed 10ep coverage. None averaged iterates *within* the
  boundary adapter fit.
- No prior candidate in `mechanism_fingerprints.json` uses Polyak-Ruppert iterate averaging
  of adapter parameters. C042's pure-MSE test and C015's raw-trace/SNR record establish
  that transport map estimation and long-horizon state drift are linked.

## Mathematical Derivation

At boundary `t`, let the boundary adapter be parameterized by `theta in R^p` and let
`L_t(theta) = E_{(z^-,z^+) ~ D_t}[ ||A_theta(z^-) - z^+||^2 ] + alpha * L_ac + lambda_s *
L_support`, exactly the parent objective. Starting from warm start `theta_0`, SGD with
constant step size `eta` produces

`theta_k = theta_{k-1} - eta * g_k(theta_{k-1})`, `g_k = grad L_t^{(k)}(theta_{k-1})`,
`k = 1..K`,

where `L_t^{(k)}` is a mini-batch estimate with `E[g_k(theta)] = grad L_t(theta)`.
Under standard stochastic approximation near a local optimum, write
`theta_k - theta* = (1 - eta H)(theta_{k-1} - theta*) + eta * xi_k`, with Hessian `H` and
zero-mean gradient noise `xi_k`. The last iterate has stationary excess variance
`O(eta * Cov(xi))`, i.e., it fluctuates in a noise ball of radius proportional to the step
size. The tail exponential average

`theta_bar_k = beta * theta_bar_{k-1} + (1 - beta) * theta_k`, `theta_bar_0 = theta_0`,
`beta = 0.95` (`1/(1-beta) = 20` effective steps),

is a weighted average of the last iterates with geometric weights. For an approximately
stationary linear recursion, averaging `W = (1+beta)/(1-beta) = 39` correlated iterates
reduces variance by roughly a factor `(1-beta)/(1+beta) ~ 0.026` relative to the single last
iterate (exact factor depends on autocorrelation), while adding a small bias of order
`(1-beta) * |theta_k - theta_{k-1}|` toward the recent trajectory mean. Thus the averaged
map `A_bar(theta_bar_K)` is a lower-variance estimator of the same conditional transport
map; importantly, because the EMA is taken over the *last* constant-LR iterates after the
objective has been fit, it does not reset or carry inter-task momentum (unlike C020/C037).

Under `h` boundary compositions, a per-boundary map error `delta_t` contributes
`sum_t J_{t:h} delta_t` to an old Gaussian's position/covariance. Independent,
variance-reduced errors reduce expected squared drift `E||sum_t J delta_t||^2` linearly in
per-map covariance, especially on P3 where up to 19 compositions occur. Backbone
parameters, feature outputs, loss terms, data order, random seed state and newborn
prototypes are bit-identical to C015; only the final boundary map's parameters (and hence
old-class transported moments) change.

## Mechanism Path and Code Mapping

- `src/approach/h6_invariant_ops.py`:
  - add inert-by-default `H6InvariantConfig.use_ema_transport_adapter = False` and
    `transport_adapter_ema_decay = 0.95`;
  - add `snapshot_ema_state(module)` (detached floating-point state copy),
    `update_ema_state(ema_state, module, decay)` (`avg <- beta*avg + (1-beta)*current`),
    `install_ema_state(module, ema_state)`, and `ema_relative_distance(module, ema_state)`
    with shape/decay validation.
- `src/approach/glia61/config.py`: enable `use_ema_transport_adapter=True` with
  `transport_adapter_ema_decay=0.95` only in the `H6-AR` config; all other configs keep
  the dataclass defaults.
- `src/approach/bicyc_lebt.py`:
  - on `Appr`, add `_c044_cfg`, `_c044_ema_enabled`, `_c044_ema_decay`, and
    `_c044_install_ema_adapter` (installs averaged tensors and emits
    `c044_ema_transport_adapter` via `_apg_emit`);
  - in both `_adapt_unrouted_quadrature` and `_adapt_routed`, right after adapter
    creation/warm start, snapshot the EMA state; after every `optimizer.step()` call
    `update_ema_state` and increment the step counter; after the epoch loop and before
    `adapter.eval()`/QMC transport, install the EMA weights. The pair-MSE loss, affine
    support anchor, `loss_ac`, clipping, optimizer, scheduler, data loader, and all QMC
    moment writes remain unchanged.
- `self.adapter_module` (the backbone-trained warm-start snapshot) is not overwritten;
  only the boundary-local `adapter` used for transport is averaged. No feature or
  prototype creation path is touched.

## Invariants and Scope

- No task index / protocol label / future information / held-out data / sample replay;
  `beta=0.95` is one universal scalar applied in every boundary fit.
- Default-off flag: on all non-`H6-AR` configs `_c044_ema_enabled()` is `False`, no EMA
  state is allocated or updated, and all tensors/operations are bit-identical to the
  parent path.
- No modification to B0, `official_metrics.py`, `dataset_config.py`, gates, pins,
  evaluator or any protected file.
- EMA state is floating-point only; integer buffers are skipped. If no optimizer step ran
  or installation fails, the method emits `active=0` and leaves adapter state unchanged.
- Both adaptation paths share one implementation and one universal decay; no per-protocol
  tuning is introduced.

## Verification Contract

- Unit-level: config gate (only H6-AR true, decay 0.95), exact closed-form EMA recursion,
  invalid decay rejection, snapshot/update/install round trip and relative-distance
  measurement, deterministic noisy-quadratic reduction of averaged iterate loss vs last
  iterate, telemetry emission (`active=1`, `ema_steps`, `ema_decay`, counters,
  `param_rel_distance > 0`), zero-step fail-safe (`active=0`, no weight change), flag
  resolution, and source integration in both adaptation paths.
- Path-level: AST parse; targeted regression tests on adapter/transport and config modules
  plus invariant-ops and scope fidelity.
- Remote CPU test in a fresh, candidate-specific directory with SHA256-verified payload;
  no training/GPU launched by Worker. Formal training is Controller-only.

## Failure and Falsification Conditions

- EMA not active (`active=0`) on any boundary with optimizer steps, or averaged weights
  not installed, or closed-form recursion fails: implementation invalid.
- Controller 10ep seed0 v3_strict fails: any signed canonical delta `<= 0`, P0 coverage
  `< 8/10`, or P3 coverage `< 16/20`: C044 hypothesis falsified at screening.
- Mechanism-channel falsifier: EMA records show active boundaries and non-zero iterate
  distance, but canonical per-task deltas/forgetting and old-class moments are unchanged
  relative to C015; then last-iterate SGD noise is not a material transport-drift source.
- If iterate averaging reduces training-set fit but worsens held-out transport or
  coverage (bias-dominated failure), the variance-bias tradeoff is unfavorable; record as
  falsified for `beta=0.95` and do not claim variance reduction alone suffices.
- Long-horizon falsifier if promoted: 30ep P0 `d_F_last <= 0` or coverage below
  8/10 / 16/20, or 200ep two-seed acceptance fails.

## Experimental Plan (Controller-scheduled)

| Stage | Protocol | Budget | Seed(s) | Gate / matched B0 |
|---|---|---|---|---|
| Screen | P0 (T10), P3 (T20) | 10ep | 0 | v3_strict: all six signed deltas > 0; coverage >=8/10, >=16/20; matched official B0 |
| Confirm | P0, P3 | 30ep | 0 | v3_strict confirmation, same canonical metrics/coverage >=80% |
| Final | P0, P3 | 200ep | [0, 1] | v3_strict two-seed mean six deltas > 0 and per-seed coverage >=80% |

Observe canonical `A_last`, `A_inc`, `F_last` signed deltas, terminal per-task delta
matrix, coverage, and C044 telemetry (`active`, `ema_steps`, `param_rel_distance`,
`max_tensor_rel_distance`, cumulative counters). Success requires formal Gate passage;
failure stops at the first failing stage and returns to research. Real-time
`task.gates` / `stage_config.json` override this summary if they differ.

<!-- C044_RESEARCH_SPEC_END -->
