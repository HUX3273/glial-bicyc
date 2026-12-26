# C066 — evidence and source map (cumulative BatchNorm statistics, BNC)

## 1. Source positions (base `7df25908` = C015 `7dfec324` + harness sync)

| Object | Location | Fact |
|---|---|---|
| Backbone BN modules | `src/approach/models/resnet18.py:16,19,48,70` | 20 `nn.BatchNorm2d` layers (1 stem + 4 × 2 blocks with downsample BN); default `momentum=0.1`, `track_running_stats=True` |
| Training loader sizes | `src/approach/bicyc_apg.py:821-827`; runner args `--batch-size 256`; rotation at `:837-852` (task 0, batch 256//4=64, 4× images) | P0 tasks t>=1: floor(5000/256)=19 batches/epoch; P3: floor(2500/256)=9; task 0: P0 312/epoch (3120 at 10ep), P3 156/epoch (1560 at 10ep) |
| BN update semantics | `torch.nn.modules.batchnorm._BatchNorm.forward` | train mode increments `num_batches_tracked`; `momentum=None` -> factor `1/num_batches_tracked` (cumulative average), else `momentum`; train forward normalises with batch statistics |
| Eval-mode frame users | `bicyc.py:548-593 create_distributions` (`model.eval()`); `bicyc_lebt.py:1235` `_adapt_routed` (`self.model.eval()`), `:1329-1330` `z_new`/`z_old` via eval mode; `lebt_controller.py:701-708 _collect` (`appr.model.eval()`); `bicyc.py:681 eval` (`model.eval()`) | every prototype, transport pair, LEBT basis sample and test feature is normalised by the running statistics |
| old_model copy | `bicyc.py:346` `self.old_model = copy.deepcopy(self.model).eval()` | copies the BN settings and running buffers of the previous task; never updates in eval mode |
| H6-AR config | `src/approach/glia61/config.py:354-361` | entry active for all research runs; `FROZEN_H6_EFF` lines 20-48 hash `2d93f81d...b287` |
| Config dataclass | `src/approach/h6_invariant_ops.py:28-148` | last existing field `use_apg_support_refresh`; new flag appended after it |
| Hooks | `src/approach/bicyc_lebt_apg.py:61 __init__` (model exists after `super().__init__`), `:212 pre_train_process`, `:419 post_train_process` | `_apg_emit` writes JSONL to `diag/apg_s0.jsonl` |

## 2. Historical evidence cited

- C015 parent 10ep seed0 (v3_strict passed): P0 d_A_inc +0.469, d_A_last
  +1.44, d_F_last +1.73, coverage 8/10; P3 +0.909 / +1.94 / +0.74, coverage
  16/20. Per-task terminal deltas: P0 `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8,
  0.2, 0.4, -2.0]`; P3 `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6,
  1.2, 0.4, 8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]`.
- C015 30ep seed0 (failed): P0 +0.02 / +0.268 / -0.43, coverage 5/10; P3
  +1.35 / +0.346 / +0.28, coverage 13/20.
- C063 (drift-ratio anchor DRA) and C064 (within-task KD epoch ramp KDR),
  the failed siblings of this task: both `ALGORITHM_GATE_FAILED`, coverage P0
  6/10, P3 15/20, gate reasons "coverage P0 seed0 6/10 < 8/10 (80%)",
  "coverage P3 seed0 15/20 < 16/20 (80%)":
  - C063: P0 +0.4465 / +1.36 / +1.69; P3 +0.8919 / +1.66 / +0.44; P0 terminal
    `[3.3, 0.6, 3.2, 1.5, 2.8, -0.6, 5.3, -0.7, -0.2, -1.6]`; P3 `[2.6, 1.6,
    1.2, 2.0, 5.0, 0.4, 6.4, 1.6, -0.4, 3.2, -0.4, 0.2, 8.8, -2.6, -2.6,
    2.2, 2.0, 1.0, 4.4, -3.4]`.
  - C064: P0 +0.4310 / +1.38 / +1.67; P3 +0.8626 / +1.70 / +0.59; P0 terminal
    `[3.4, 0.5, 3.0, 1.2, 2.5, -0.6, 6.1, -0.1, -0.2, -2.0]`; P3 `[2.2, 1.2,
    1.4, 2.0, 5.2, -0.6, 6.8, 1.2, -0.6, 3.6, 0.0, 0.4, 9.0, -2.0, -2.8,
    2.0, 2.8, 1.8, 4.4, -4.0]`.
- Protocol asymmetry: P0 has 9 boundaries (5 LEBT-active), P3 has 19
  boundaries (15 LEBT-active) and about half the steps per task; the
  exponential BN reset per task (`0.9^190 ≈ 2e-9` P0, `0.9^90 ≈ 7.6e-5` P3)
  therefore compounds over twice as many boundaries on P3.
- C061 design record source facts for the transport chain: boundary adapter
  `A_g` is fit on current-task pairs `(old_model(x), model(x))` in `eval()`
  mode (`bicyc_lebt.py:1323-1353`), then every stored old-class Gaussian is
  pushed through `A_g` via a 10k-point QMC cloud and re-fitted
  (`bicyc_lebt.py:1490-1552`, `pgq_state.py:388-427`); the normalisation
  frame at both ends of the pair is the BatchNorm running-statistics buffer.

## 3. Mechanism-level novelty check (7-field fingerprint comparison)

| Candidate | Causal explanation | Math object | Intervention site |
|---|---|---|---|
| C016 | QMC covariance trace drift under transport | scalar gauge on transported cov | QMC state write |
| C043 | cross-class covariance shape drift | pooled correlation shrinkage | readout covariance |
| C054 | readout precision built on raw covariance | tangent projection | readout precision |
| C057/C058/C059 | boundary adapter schedule / cycle / shape | optimizer / loss shape | adapter refit |
| C063 | unbounded backbone parameter drift | quadratic weight anchor | parameters |
| C064 | anchor dose mistimed within task | epoch-fraction ramp | KD scalar weight |
| **C066** | **shared eval-mode normalization frame reset by an exponential estimator** | **cumulative moving average running statistics (`momentum=None`)** | **BatchNorm running-statistic estimator** |

Keyword scan of `mechanism_fingerprints.json` for batch-norm / running
statistics / normalization-state returns zero hits: no candidate in C001-C064
modified any normalisation state. The hypothesis is protocol-generic (batch
sequence statistic, no task/protocol branch, no new parameter) and rests on a
quantified property of the source (`_BatchNorm.forward` update rule).

## 4. Evidence boundaries

- Postmortems expose canonical acc_tag matrices and deltas, not BN buffer
  trajectories; the candidate therefore carries its own per-task
  `h6_c066_bn_cumulative` telemetry (activation counts, `num_batches_tracked`
  deltas, relative mean/var changes between task boundaries) and relies on
  `diag_counts` (`lebt`, `apg`, `pgq`) only as module activation evidence.
- Training-mode forward arithmetic is unchanged (`bn_training=True` uses batch
  statistics); the effect operates on the eval-mode buffers used by prototype
  creation, adaptation pairs, LEBT basis collection and evaluation.
- The estimator is batch-balanced; task 0 (rotation loader) contributes more
  batches than later tasks by construction and is not re-normalised.
- Pre-LEBT tasks (t < 5), `t = 0`, other variants and `legacy` are untouched.

## 5. Falsifier linkage

The card's `H6_MECHANISM_EVIDENCE` block declares `activation_counts`
(`lebt`, `apg`, `pgq`) that must stay non-zero in `diag_counts`; the
candidate-specific evidence is the `h6_c066_bn_cumulative` records in
`diag/apg_s0.jsonl`. A run with missing records, `cumulative_layers == 0` or
`batches_delta_max <= 0` is an invalid test, not a falsification.
