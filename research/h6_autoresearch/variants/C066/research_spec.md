# C066 — Task-balanced cumulative BatchNorm running statistics (BNC)

Candidate B (`variant_candidates[1]` = C066, variant worktree
`evolve_C065_01_1147eb8d_v2_g1`, base `7df2590834f9ed894ed06ebef75013c4375adb70`
= C015 `7dfec324` + harness sync).
Direction: autonomous (open direction F); direction clue non-binding.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The shared eval-mode feature frame is defined by BatchNorm running statistics whose default exponential estimator (momentum 0.1, ~10-batch memory) has forgotten the previous task after 90 (P3) / 190 (P0) batches per task; every task boundary therefore resets a shared normalization state that prototypes and the boundary transport must absorb. Switching the backbone BatchNorm layers to PyTorch's cumulative moving average (momentum=None) makes the running statistics the exact batch-balanced mean over all batches seen so far, removes the exponential task-reset drift and reduces the per-boundary frame change, improving old-class terminal accuracy and coverage on both protocols.", "falsifier": "If every task emits an h6_c066_bn_cumulative record with cumulative_layers == eligible_layers > 0, num_batches_tracked_max > 0, batches_delta_max > 0 and finite bn_mean_rel_delta_mean / bn_var_rel_delta_mean, and diag_counts keep lebt/apg/pgq non-zero, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or does not improve coverage over the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero activation telemetry means the mechanism did not execute (invalid test).", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}} -->

## 1. Failure context, problem and hypothesis

**Failure context (parent C064 + sibling C063).** C063 (drift-ratio anchor,
DRA) and C064 (within-task KD epoch ramp, KDR) both ended
`ALGORITHM_GATE_FAILED` at 10ep seed0 with six strictly positive signed
deltas and the same coverage gate reasons (P0 6/10 < 8/10, P3 15/20 < 16/20):

- C064: P0 d_A_inc +0.4310, d_A_last +1.38, d_F_last +1.67; P3 +0.8626 /
  +1.70 / +0.59; P0 terminal deltas `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1,
  -0.1, -0.2, -2.0]`; P3 `[2.2, 1.2, 1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6,
  3.6, 0.0, 0.4, 9.0, -2.0, -2.8, 2.0, 2.8, 1.8, 4.4, -4.0]`.
- C063: P0 +0.4465 / +1.36 / +1.69; P3 +0.8919 / +1.66 / +0.44; P0 terminal
  `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3, -0.7, -0.2, -1.6]`; P3 `[2.6, 1.6,
  1.2, 2.0, 5.0, 0.4, 6.4, 1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6, 2.2,
  2.0, 1.0, 4.4, -3.4]`.

Both siblings acted on training-time losses (C064) or parameters (C063); the
failing cells remain the high-hop old tasks and the newest task (P0 t5, t7,
t8, t9; P3 t8, t13, t14, t19, with P0 t9 -2.0 and P3 t19 -2.6 pure
acquisition deficits at the parent). The C016-C062 feature/basis/transport/
readout families are exhausted. One state channel has never been touched in
64 candidates: the **normalization frame itself**.

**Source-level observation.** The ResNet18 backbone (`resnet18.py:16,19,48,
70`, 20 BatchNorm2d layers) maintains running statistics with PyTorch's
default momentum 0.1:

```
r_k = (1 - m) r_{k-1} + m b_k ,   m = 0.1
```

an exponential estimator with effective memory 1/m = 10 training batches.
A 10ep task sees 19 batches/epoch × 10 = 190 batches (P0, tasks t >= 1:
5000 images / 256) or 9 × 10 = 90 batches (P3, 2500 images / 256); task 0
uses the 4× rotation loader at batch 64 (3120 batches P0, 1560 P3). After
190 batches, the weight of any batch from the previous tasks is
0.9**190 ≈ 2.1e-9 (P0) or 0.9**90 ≈ 7.6e-5 (P3): **the shared eval-mode
normalization frame is effectively reset at every task boundary**. Training
forwards use batch statistics, but the frame used by `model.eval()` — hence
by prototype creation in `create_distributions`, by `old_model`/`model`
feature pairs in `_adapt_routed`, by the LEBT `_collect` new-space basis,
and by evaluation — is recency-biased toward the newest task. The boundary
transport `A_g` fitted on current-task pairs must absorb this frame reset on
top of weight drift, and every stored old-class Gaussian inherits it.

**Hypothesis (BNC).** Replacing the exponential running-statistic estimator
by the exact cumulative moving average (batch weight 1/k, PyTorch
`momentum=None`, batch counter persistent across tasks) removes the
exponential task-reset component of the frame drift: every past batch keeps
weight 1/k forever, the per-boundary increment of the frame shrinks as
O(1/k) instead of wiping the past, the normalisation frame is shared across
all tasks seen so far rather than defined by the last task, and the transport
map has less non-stationarity to model. This should reduce accumulated
old-prototype misalignment at high hop counts (F_last, terminal coverage) on
both protocols with no new parameter, no task index, no protocol branch and
no training-forward change.

## 2. Mathematical derivation

Let `b_k` be the k-th training batch statistic (channel mean or unbiased
variance) for one BatchNorm layer, `r_0 = 0` (mean) / `1` (var) the init.

Parent (momentum m): `r_k = (1-m) r_{k-1} + m b_k`, so
`r_k = m sum_{j>=1} (1-m)^{j-1} b_{k-j+1}`; weight of a batch `n` steps old
is `m (1-m)^{n-1}`, memory horizon `1/m = 10`, and the residual weight of
everything before the current task of N batches is `(1-m)^N`:
`0.9^90 = 7.6e-5` (P3), `0.9^190 = 2.1e-9` (P0).

Mechanism (momentum = None, PyTorch `_BatchNorm.forward`): at the k-th
training forward `num_batches_tracked` becomes `k` and the update factor is
`1/k`:

```
r_k = (1 - 1/k) r_{k-1} + (1/k) b_k = (1/k) sum_{j=1..k} b_j .
```

Properties:
- `r_k` is the exact arithmetic mean of the first k batch statistics; no
  batch is ever forgotten (`(k-1)/k -> 1`).
- Per-boundary change: adding N batches from task t to k_prev old batches
  changes the frame by at most `N/(k_prev+N)` of the distance between the
  task-t statistics and the old mean (for P0, after task 1 the fraction is
  190/3310 ≈ 0.057, after task 5 it is 190/4070 ≈ 0.047, converging to
  `~N/k`); the exponential parent replaces the frame completely
  (`(1-m)^N ≈ 0`).
- Batch-balanced, not task-balanced in the strict sense: tasks t >= 1
  contribute equal batch counts; task 0 (rotation loader) contributes 16-17×
  more batches and therefore a larger fixed weight. The mechanism does not
  renormalise per task, which would require a task boundary index; the
  estimator is purely a function of the observed batch sequence.
- Training-mode arithmetic is unchanged: in `model.train()` BatchNorm
  normalises with the current batch statistics (`bn_training=True`); only
  the stored running buffers (used in `model.eval()`) differ.
- No parameter, no RNG, no task/protocol dependence; `track_running_stats`
  layers off or momentum custom are counted and fail closed if not switched.

## 3. Mechanism path and code mapping

- `src/approach/h6_c066_bn_cumulative.py` (new):
  `enable_cumulative_bn_stats(model)` (idempotent; returns eligible /
  momentum_none / changed layer counts and names),
  `snapshot_bn_stats(model)` (detached float32 mean/var/num_batches_tracked
  per layer), `bn_stat_change(prev, curr)` (per-layer relative L2 change
  `||r_curr - r_prev||/(||r_prev||+eps)` for mean and var, max
  `num_batches_tracked`, batches delta), and `BNCTracker`.
- `src/approach/h6_invariant_ops.py`: append
  `use_bn_cumulative_stats: bool = False` to `H6InvariantConfig`.
- `src/approach/glia61/config.py`: enable `use_bn_cumulative_stats=True` on
  the `H6-AR` entry only (`FROZEN_H6_EFF` untouched, hash
  `2d93f81d...b287` unchanged).
- `src/approach/bicyc_lebt_apg.py`: in `__init__` after `_h6_cfg` is built,
  when the flag is on call `enable_cumulative_bn_stats(self.model)` and raise
  if not every eligible layer has `momentum is None` (fail closed); build
  `BNCTracker`; in `pre_train_process` reset tracker and snapshot the current
  frame; in `post_train_process` snapshot the new frame, compute
  `bn_stat_change`, observe the tracker and emit an `h6_c066_bn_cumulative`
  task-end record (`cumulative_layers`, `eligible_layers`, `layers_compared`,
  `num_batches_tracked_max`, `batches_delta_max`, `bn_mean_rel_delta_mean/
  max`, `bn_var_rel_delta_mean/max`, `lebt_active`).

Invariants:
- flag off -> `_h6_bnc` None, no BatchNorm module touched, no snapshot, no
  telemetry -> parent path bit-identical;
- only the running-statistics estimator of the backbone's BatchNorm layers
  changes; weights, losses, masks, transport, APG operator, readout and
  evaluator are untouched;
- `old_model = copy.deepcopy(self.model)` inherits `momentum=None` and is in
  eval mode, so it never updates its buffers;
- activation is idempotent and fail-closed (all eligible layers switched);
- no task index, protocol literal, future information, replay or held-out
  data.

## 4. Verification contract

1. **Activation helper.** `enable_cumulative_bn_stats` switches every
   running-stat BatchNorm layer to `momentum=None`, reports eligible ==
   momentum_none == changed, is idempotent (second call changed 0) and leaves
   non-BN layers untouched.
2. **Cumulative-mean exactness.** On a BatchNorm2d fed k batches, the running
   mean equals the arithmetic mean of the batch means (atol 1e-5), the
   running variance equals the mean of the per-batch unbiased variances
   (atol 1e-4), and `num_batches_tracked == k`; the momentum=0.1 control
   differs from the cumulative mean.
3. **Task carry-over.** After 40 batches with mean 10 and 40 batches with
   mean 0, cumulative running mean is 5.0 while the exponential control is
   below `10*0.9**40 + 1e-3`, quantifying the reset.
4. **Training-forward invariance.** Two identical BatchNorm modules (one
   switched, one default) in train mode produce bit-identical forward
   outputs on the same batch while their stored frames differ.
5. **Snapshot/change helpers and tracker.** Relative mean/var changes,
   `num_batches_tracked` delta, empty-snapshot guards, tracker reset/observe/
   summary.
6. **Config isolation.** `candidate_h6_config("H6-AR")` has the flag True;
   `H6InvariantConfig()` and C015/C014/QMC-GC-C003/C009 are False.
7. **Emit path and source wiring.** A stub `Appr` driven through the real
   `post_train_process` emits an `h6_c066_bn_cumulative` task-end record with
   `cumulative_layers == eligible_layers == 1`, `num_batches_tracked_max ==
   1`, `batches_delta_max == 1` and positive mean/var relative changes after
   one training batch; source inspection shows the activation, snapshot and
   emit hooks.
8. **Server CPU (Controller-style).** Fresh per-candidate remote directory
   from `git archive <base>`, payload SHA256 verified file-by-file, AST
   rc=0, new tests pass, 13 related regression modules pass, remote dir
   removed.

## 5. Falsification conditions

1. **Inert / invalid test.** On any task the `h6_c066_bn_cumulative` record is
   missing, or `cumulative_layers != eligible_layers`, or
   `cumulative_layers == 0`, or `batches_delta_max <= 0`; missing or zero
   activation telemetry invalidates the test rather than falsifying the
   hypothesis.
2. **10ep seed0 v3_strict fails**: any of the six P0/P3 signed deltas
   (d_A_last, d_A_inc, d_F_last) <= 0, or P0 terminal coverage < 8/10, or P3
   terminal coverage < 16/20.
3. **30ep seed0 fails** any of the six signed deltas or either coverage
   threshold, or terminal coverage does not improve over the C015 parent
   (P0 5/10, P3 13/20) while the cumulative estimator is active.
4. **200ep two-seed mean has** any of the six signed deltas <= 0, or either
   seed has terminal coverage < 80% on P0 or P3.
5. **Mechanism-level falsifier.** If the cumulative estimator is active
   (`cumulative_layers > 0`, `num_batches_tracked_max > 0`) and
   `bn_mean_rel_delta_mean` / `bn_var_rel_delta_mean` are finite on every
   task, yet high-hop old-task terminal deltas and coverage do not improve
   over C064 (P0 6/10, P3 15/20), the normalization-frame-drift explanation
   is falsified.

## 6. Experimental plan (Controller-scheduled; Worker never runs training)

- Stage 1: 10ep seed0 v3_strict on P0 and P3 vs matched official B0.
- Stage 2: 30ep seed0 confirmation.
- Stage 3: 200ep seeds [0, 1] final acceptance.
- Mechanism diagnostics first: `diag/apg_s0.jsonl` records with
  `event == "h6_c066_bn_cumulative"`; expect `cumulative_layers ==
  eligible_layers > 0` (20 for ResNet18), `num_batches_tracked_max`
  increasing by the task's batch count (3120 / 190 / 1560 / 90), finite
  positive `bn_mean_rel_delta_mean` and `bn_var_rel_delta_mean`;
  `diag_counts` must keep non-zero `lebt`, `apg`, `pgq`.
- Expected canonical pattern: high-hop old-task terminal deltas (P0 t0..t4,
  P3 t0..t12) and F_last improve; all six signed deltas stay positive;
  coverage reaches >= 8/10 (P0) and >= 16/20 (P3); the effect should be at
  least as strong on P3 (more boundaries, larger accumulated reset).
- Stop/fail rule: any falsification condition stops the candidate at that
  stage; no seed/budget/gate change is allowed.
