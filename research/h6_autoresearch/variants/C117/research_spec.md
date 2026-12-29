# C117 — AMOC: A-map optimizer-state continuity across the task/boundary split

- candidate_id: C117 (variant index 0, variant key A)
- base: `9d4ac14e` (C074 `3e2b5361` + Executor harness sync `33ac4806`, worktree_base_sha)
- parent: C074 `3e2b536147e670a70c746673df5307fc30363518`
- status: IMPLEMENTATION_READY (engineering only; formal experiments Controller-owned)

## 1. Problem and core hypothesis

H6-AR trains its companion adapter during the task phase (`bicyc_apg.Appr.train_backbone`):
the adapter (64 -> 2048 -> 64 GELU MLP, ~131k parameters) is one of `flat_params`
and receives SGD-with-momentum updates for `nepochs` epochs.  For every task
`t > 0` the task optimizer uses `lr = 0.1 * self.lr = 0.01`,
`weight_decay = 5e-4`, `momentum = 0.9` (gradients clipped at norm 1.0 across
`flat_params`).  At the end of the task the trained adapter is saved as
`self.adapter_module = deepcopy(adapter).eval()`.

Immediately afterwards, for `t > 0`, `bicyc_lebt.Appr._adapt_unrouted_quadrature`
(t < 5) or `_adapt_routed` (t >= 5) warm-starts a fresh adapter from those exact
weights (`adapter.load_state_dict(self.adapter_module.state_dict())`, strict=True)
and fits the boundary transport map `A_g` with
`get_adapter_optimizer(adapter.parameters())` — the *same* SGD law
(`lr = lr_adapter = 0.01`, `weight_decay = 5e-4`, `momentum = 0.9`; MultiStepLR
milestones `(30, 60, 90)` epochs).  The new optimizer starts with an **empty
state**: the momentum buffer accumulated on that exact parameter vector during
the task phase is discarded.  The first refit updates are therefore driven by
one minibatch gradient instead of the smoothed task-phase descent direction, a
cold-start transient that recurs at every boundary.

**Hypothesis (AMOC).**  Because the parameter vector and the SGD
hyperparameters are identical across the task-phase / boundary-refit split, the
adapter's momentum buffer is a valid first-order optimizer state that can be
continued *without any hyperparameter or objective change*.  Carrying
`b_0^{refit} = b_T^{task}` into the boundary-refit optimizer removes the cold
start, reduces the variance of the first refit updates, and yields a better
boundary transport map at the same refit step budget.  The effect should be
protocol-relevant because the refit step budget is protocol dependent (17
batches/epoch on P0 vs 8 on P3; 85 vs 40 steps at 10ep, 255 vs 120 at 30ep,
R358 forensics) and P3 performs twice as many boundaries (19 vs 9): a fixed
cold-start transient occupies a larger share of each P3 map, so removing it
should stabilise cumulative old-class transport and improve long-horizon
retention/coverage, especially P3.

## 2. Historical basis (checked after the hypothesis was formed)

- **C005 / C020 / C025 / C037 (do not repeat their *cross-boundary* form).**
  C005 carried SGD momentum buffers from one boundary refit optimizer to the
  *next* boundary refit optimizer; C020 gated the carried momentum by a
  first-batch cosine sign test; C025 projected it through the support
  complement projector; C037 tested a diagonal second-moment continuity.  All
  of them transferred optimizer state **across** boundaries even though each
  boundary refit re-creates the adapter from `adapter_module`, whose weights
  were just re-trained during the intervening task phase: the old momentum is
  expressed in the tangent coordinates of a different parameter point and of a
  different optimization problem.  C005 passed 10ep but failed 30ep P0 coverage
  4/10; C020/C025/C037 failed 10ep.  AMOC does not carry across boundaries; it
  continues the state of the *same* optimizer phase on the *same* parameter
  vector (`adapter_module`), where the coordinate mismatch is exactly zero.
- **C116 HIBR (raw canonical 10ep artifact).**  C116 changed only the boundary
  refit epoch bound from `nepochs // 2` to a fixed 6 and added a plateau rule.
  Its telemetry on the 10ep cells shows `c116_refit_stopped_early = 0` and
  `c116_refit_epochs_run = 6` on both P0 and P3, i.e. at 10ep the only active
  difference was 5 -> 6 refit epochs (+20 % boundary optimization), and the raw
  canonical artifact `autoresearch-lifecycle/verify/a2bf6297db95/result.json`
  reports all six signed deltas above the C074 parent (P0 +1.000/+2.040/+1.860,
  P3 +1.016/+1.870/+0.770; coverage 8/10 and 16/20).  This shows that the
  boundary refit optimization trajectory is a real lever at 10ep, while the
  Controller's `INFRA_RETRYING` classification prevented formal adjudication
  (harness identity-hash mismatch, see shared postmortem).
- **C057 fractional LR milestones.**  Changing the refit LR schedule to
  `(0.3, 0.6, 0.9) * (nepochs // 2)` cut the effective 10ep refit dose and
  failed catastrophically (P0 cov 5/10, P3 cov 8/20, P3 d_F_last -11.02);
  C044 Polyak-Ruppert parameter EMA inside the boundary refit failed 10ep
  (P3 cov 12/20).  AMOC leaves the LR schedule, loss, epochs and parameters
  unchanged and only restores the momentum state.
- No entry of `mechanism_fingerprints.json` (C001..C116) implements optimizer
  state transfer between the task-phase adapter training and the immediately
  following boundary refit on identical parameters/hyperparameters.

## 3. Mathematical formulation

Let `θ ∈ R^d` be the adapter parameter vector, `μ = 0.9`, `η = 0.01`,
`λ = 5e-4`.  PyTorch SGD (dampening 0, nesterov False) with gradient
`g_k = ∇L_k(θ_{k-1}) + λ θ_{k-1}`:

```
state on first step:  b_1 = g_1
state afterwards:     b_k = μ b_{k-1} + g_k
update:               θ_k = θ_{k-1} - η b_k
```

During the task phase the optimizer runs to `θ_T`, leaving buffer
`b_T = μ b_{T-1} + g_T`.  The boundary refit starts at `θ_0 = θ_T` (exact
`adapter_module` warm start).  Cold start:

```
b_1^{cold} = g_1,        b_k^{cold} = μ b_{k-1}^{cold} + g_k
```

AMOC warm start installs `b_0 = b_T` in the fresh optimizer state before the
first refit step:

```
b_1^{warm} = μ b_T + g_1, b_k^{warm} = μ b_{k-1}^{warm} + g_k
```

For identical refit gradients `g_k` (frozen-gradient linearization), the buffer
difference is `δb_k = b_k^{warm} - b_k^{cold} = μ^k b_T` and the iterate
difference is

```
θ_K^{warm} - θ_K^{cold} = -η Σ_{k=1}^{K} μ^k b_T
                         = -η · μ (1 - μ^K)/(1 - μ) · b_T
                         → -η · μ/(1 - μ) · b_T = -0.09 b_T   (μ=0.9, η=0.01).
```

The offset is bounded, expressed in the same parameter coordinates as the
warm start, and decays geometrically (`μ^k`: 0.35 after 10 steps, 0.12 after 20
steps, 0.015 after 40 steps).  With gradient feedback the recursion is the
standard SGD momentum sensitivity `δθ_{k+1} = (I - η H_k) δθ_k + ...`, so the
perturbation remains a vanishing early-step contribution rather than a
sustained drift.  It is a zero-new-hyperparameter continuation of the same
first-order optimizer state, not a change of objective or schedule.

## 4. Mechanism path and code mapping

- New module `src/approach/h6_c117_amoc.py`:
  - `flag_enabled(cfg)` (env `GLIA_H6_C117=0` kill switch);
  - `capture_module_momentum(optimizer, module)` snapshots every parameter's
    `momentum_buffer` from the task optimizer to CPU float32, validates shape
    and finiteness, fails closed (`None`) on any missing/mismatched buffer;
  - `restore_module_momentum(optimizer, module, saved)` installs the buffers
    into the fresh boundary-refit optimizer state before the first step,
    returns telemetry `{restored_buffers, param_count, momentum_norm,
    param_norm, predicted_offset_norm}`; fails closed leaving cold start;
  - `snapshot_module_params`, `module_update_norm`, `telemetry_record`.
- `src/approach/bicyc_apg.py` (`Appr.train_backbone`): after the task loop and
  before saving `adapter_module`, when the flag is on, capture the adapter
  momentum into `self._h6_c117_adapter_momentum`; `__init__` initialises the
  attribute to `None`.
- `src/approach/bicyc_lebt.py`:
  - `_adapt_unrouted_quadrature` and `_adapt_routed`: after
    `get_adapter_optimizer(adapter.parameters())` restore the momentum state;
    count refit steps; after the loop emit one `h6_c117_amoc` record through
    `_apg_emit` (guarded) with the snapshot/update norms.
- `src/approach/h6_invariant_ops.py`: appended-last config field
  `use_amap_momentum_continuity: bool = False`.
- `src/approach/glia61/config.py`: `use_amap_momentum_continuity=True` on the
  `H6-AR` entry only.
- `tests/test_h6_c117_amoc.py`: Verification Contract V1–V6.

## 5. Invariants

- Flag off: no capture, no restore, no telemetry; the parent arithmetic is
  bit-identical.
- No protected files, no task-index/protocol/class-count branch, no change to
  losses, prototypes, transport, QMC design, routing masks or readout.
- Only the adapter's optimizer momentum state is touched; no RNG is consumed;
  no persistent parameter change beyond the boundary refit's own parameter
  updates; no extra memory allocation outside the four small adapter buffers
  (~0.5 MB CPU).
- Restore is all-or-nothing and finite-checked; a malformed state reproduces
  the parent cold start.

## 6. Verification Contract

- V1 flag exists only on H6-AR config, default False, honours `GLIA_H6_C117=0`.
- V2 capture snapshots all parameter buffers exactly with finite norm.
- V3 restore into a fresh SGD optimizer is **exactly equivalent to never
  interrupting SGD** (one-step parameter parity against a continuously running
  optimizer around the split) while the cold-start control differs.
- V4 missing/mismatched/non-finite buffers fail closed (`restored_buffers=0`,
  optimizer state untouched).
- V5 snapshot/update norm and telemetry record fields (numeric, event prefix
  `h6_c117` so `diag_counts` aggregates them).
- V6 source wiring in `bicyc_apg`, both `bicyc_lebt` loops, `H6-AR` config and
  default-off dataclass field.

## 7. Predicted effects and falsification

- **P0 10ep**: all six signed deltas remain positive and near the verified
  C074 reference (P0 8/10, +0.767/+1.990/+1.740), with a small positive shift
  expected from the improved refit start (e.g. d_A_inc/F_last up by a few
  tenths); coverage >= 8/10; telemetry `c117_restored_buffers=4`,
  `c117_momentum_norm>0`, `c117_predicted_offset_norm ≈ 0.09 * momentum_norm`.
- **P3 10ep**: larger relative effect than P0 because the refit budget is
  shorter (40 vs 85 steps); all six deltas > 0, coverage >= 16/20, predicted
  lift of thin cells t8/t11/t13/t14/t19.
- **Long horizon**: the same continuity acts at every boundary; effect grows
  with chain length, predicted improvement of F_last and terminal coverage at
  30ep (C074: P0 d_F_last -0.23, coverage 7/10; P3 14/20) and 200ep (P0 cov
  6/10, P3 9-10/20) relative to C074.

Falsification conditions:
1. Inert/miswired: `c117_active == 0`, `c117_restored_buffers == 0`, or
   `c117_momentum_norm == 0` on all cells/boundaries.
2. No measurable effect: 10ep P0/P3 canonical vector and coverage identical to
   C074 within rounding while telemetry is active, or early-refit trajectories
   indistinguishable from cold start.
3. Harmful: any of the six 10ep signed deltas <= 0, or coverage P0 < 8/10 /
   P3 < 16/20, or P3 d_F_last/d_A_inc degrades materially vs parent.
4. Hyperparameter change disguised: if the effective refit lr/wd/momentum or
   epoch count differs from parent (they must remain 0.01/5e-4/0.9 and
   `nepochs // 2`).

## 8. Experiment plan (Controller-owned)

Formal 10ep seed0 P0/P3 screening under the live `task.gates` (v4 dual-channel
contract; strict six deltas > 0 and coverage P0 >= 8/10, P3 >= 16/20), matched
B0-H6WEIGHT; only on 10ep pass -> 30ep seed0 confirmation -> 200ep seeds [0,1].
Canonical metrics: P0/P3 d_A_last, d_A_inc, d_F_last, terminal coverage vector,
per-task terminal deltas.  Mechanism diagnostics: per-boundary `h6_c117_amoc`
records (restored buffers, momentum norm, predicted offset, refit update norm,
steps).  Worker starts no GPU training.
