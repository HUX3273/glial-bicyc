<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "The shared eval-mode feature frame is defined by BatchNorm running statistics whose default exponential estimator (momentum 0.1, ~10-batch memory) has forgotten the previous task after 90 (P3) / 190 (P0) batches per task; every task boundary therefore resets a shared normalization state that prototype creation, boundary adapter pairs, LEBT basis collection and evaluation depend on. Switching the backbone BatchNorm layers to PyTorch's cumulative moving average (momentum=None) makes the running statistics the exact batch-balanced mean over all batches seen so far, removes the exponential task-reset drift and reduces the per-boundary frame change, improving old-class terminal accuracy and coverage on both protocols.", "activation_counts": ["lebt", "apg", "pgq"], "effect_counters": {}, "falsifier": "If every task emits an h6_c066_bn_cumulative record with cumulative_layers == eligible_layers > 0, num_batches_tracked_max > 0, batches_delta_max > 0 and finite bn_mean_rel_delta_mean / bn_var_rel_delta_mean, and diag_counts keep lebt/apg/pgq non-zero, yet 10ep seed0 v3_strict fails any of the six P0/P3 signed deltas or coverage (P0 < 8/10, P3 < 16/20), or 30ep seed0 fails any gate or does not improve coverage over the C015 parent (P0 5/10, P3 13/20), the hypothesis is falsified. Missing or zero activation telemetry means the mechanism did not execute (invalid test)."} -->

# C066 — Task-balanced cumulative BatchNorm running statistics (BNC)

- **Candidate:** `C066` (variant B, `variant_candidates[1]`), worktree
  `evolve_C065_01_1147eb8d_v2_g1`, base `7df2590834f9ed894ed06ebef75013c4375adb70`
  (C015 `7dfec324` + harness sync).
- **Kind:** evolve (failed parent C064; sibling failure C063).
- **Direction:** autonomous (open direction F); direction clue non-binding.

## 1. Failure context and the gap this candidate targets

C064 (KD epoch ramp, KDR) and C063 (drift-ratio parameter anchor, DRA) both
ended `ALGORITHM_GATE_FAILED` at 10ep seed0 with six strictly positive signed
deltas and the same coverage gate reasons (P0 6/10 < 8/10, P3 15/20 < 16/20):

- C064: P0 d_A_inc +0.4310, d_A_last +1.38, d_F_last +1.67; P3 +0.8626 /
  +1.70 / +0.59; P0 terminal deltas `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1,
  -0.1, -0.2, -2.0]`; P3 `[2.2, 1.2, 1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6,
  3.6, 0.0, 0.4, 9.0, -2.0, -2.8, 2.0, 2.8, 1.8, 4.4, -4.0]`.
- C063: P0 +0.4465 / +1.36 / +1.69; P3 +0.8919 / +1.66 / +0.44; P0 terminal
  `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3, -0.7, -0.2, -1.6]`; P3 `[2.6, 1.6,
  1.2, 2.0, 5.0, 0.4, 6.4, 1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6, 2.2,
  2.0, 1.0, 4.4, -3.4]`.

The C016-C062 lineage exhausted feature/basis/transport/readout edits; C063
bounded parameters; C064 rescaled the KD weight in time. One shared state
channel of the backbone has never been touched: the **BatchNorm normalization
frame**.

## 2. Hypothesis and mathematical derivation

ResNet18 has 20 BatchNorm2d layers with PyTorch's default momentum `m = 0.1`:

```
r_k = (1 - m) r_{k-1} + m b_k
```

Weight of a batch `n` steps old is `m (1-m)^{n-1}` (memory horizon 10
batches); after a 10ep task of N batches (P0 t>=1: 19/epoch x10 = 190; P3
t>=1: 9 x10 = 90; task 0 rotation loader: 3120 / 1560 batches) the residual
weight of every previous task's statistics is `0.9^N`: `0.9^190 = 2.1e-9`
(P0), `0.9^90 = 7.6e-5` (P3). Training uses batch statistics, but the
eval-mode frame — used by `create_distributions`, by `old_model`/`model`
pairs in `_adapt_routed`, by the LEBT `_collect` new-space basis, and by
evaluation — is therefore reset on every task.

Mechanism: set `module.momentum = None` on all running-stat BatchNorm layers.
PyTorch then updates with factor `1/num_batches_tracked`:
`r_k = (1-1/k) r_{k-1} + (1/k) b_k = (1/k) sum_{j<=k} b_j`. Every past batch
keeps weight `1/k`; the frame becomes the batch-balanced mean over the whole
history; the per-boundary increment is at most `N/(k_prev+N)` of the
new-task-vs-old boundary distance (P0 ~0.05, shrinking as `1/k`), whereas the
parent erases the past (`(1-m)^N ~ 0`). Training-mode forward is unchanged;
only the stored eval buffers differ; no parameter, task index, protocol
branch or RNG.

## 3. Mechanism design and code mapping

- `src/approach/h6_c066_bn_cumulative.py` (new): `enable_cumulative_bn_stats`
  (idempotent, fail-closed counts), `snapshot_bn_stats`, `bn_stat_change`,
  `BNCTracker`.
- `src/approach/h6_invariant_ops.py`: appended
  `use_bn_cumulative_stats: bool = False`.
- `src/approach/glia61/config.py`: enabled on `H6-AR` only.
- `src/approach/bicyc_lebt_apg.py`: activate + fail closed in `__init__`,
  snapshot/reset in `pre_train_process`, change + `h6_c066_bn_cumulative`
  task-end record in `post_train_process`.
- `tests/test_h6_c066_bn_cumulative.py`: 10 CPU tests (activation helper,
  cumulative mean/variance exactness, task carry-over vs exponential reset,
  train-forward invariance, snapshot/change/tracker, config isolation, emit
  path, source wiring).

## 4. Verification contract

Local + server CPU tests: cumulative running mean equals the arithmetic mean
of batch means (atol 1e-5); running variance equals the mean of per-batch
unbiased variances (atol 1e-4); after 40 batches at 10 and 40 at 0 the
cumulative mean is 5.0 while the exponential control is < 0.5; train-mode
forward outputs are bit-identical between the two estimators on the same
batch; telemetry record carries cumulative_layers == eligible_layers == 20
(real ResNet18), num_batches_tracked_max and positive relative changes.
Server CPU: fresh per-candidate directory, SHA256 payload check, AST, new
tests, 13 related regression modules.

## 5. Falsification conditions

Telemetry missing or `cumulative_layers != eligible_layers` or
`batches_delta_max <= 0` (invalid test); 10ep seed0 fails any signed delta or
coverage (P0 < 8/10, P3 < 16/20); 30ep fails any gate or does not improve
coverage over C015 (P0 5/10, P3 13/20); 200ep two-seed mean has any signed
delta <= 0 or per-seed coverage < 80%; or the estimator is active yet
high-hop old-task deltas and coverage do not improve over C064 (P0 6/10, P3
15/20).

## 6. Predicted effects and experimental plan (Controller-scheduled)

- P0: 5 boundaries; old-task thin cells (t1 ~0, t5 -0.3, t7 +0.2, t8 +0.4)
  improve, retention cells preserved, F_last decreases, coverage >= 8/10.
- P3: 15 LEBT boundaries with 90 batches/task (stronger reset); old tasks
  t0..t12 and the failing cells (t8 -0.8, t13 -2.0, t14 -2.4, t19 -2.6)
  improve, F_last decreases, coverage >= 16/20.
- Long horizon: batch-sequence statistic, invariant to 10/30/200ep and
  P0/P3; frame stabilises further as k grows; expect 30ep coverage above the
  C015 parent (5/10, 13/20). Formal stages owned by the Controller; read
  `h6_c066_bn_cumulative` records before accuracy.
