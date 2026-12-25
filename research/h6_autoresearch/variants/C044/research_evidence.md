# C044 — Research Evidence and Provenance

## Source Locations (base commit `3ebf9d1e48d84b5bdb6fd056388e040c52b86e0c`)

- `src/approach/bicyc_lebt.py:712-856` (`_adapt_unrouted_quadrature`): adapter creation,
  warm start, optimizer, pair-MSE + affine-support + `loss_ac` loop, then QMC cloud
  transport. At 10ep the adapter loop runs `self.nepochs // 2 = 5` epochs.
- `src/approach/bicyc_lebt.py:1226-1629` (`_adapt_routed`): same structure with the routed
  `A_g = ctl.wrap(adapter, "A")`; adapter loop ends before the `adapter.eval()` QMC moment
  write.
- `src/approach/bicyc.py:673-676` (`get_adapter_optimizer`): SGD lr=0.01, momentum=0.9,
  weight_decay=5e-4, MultiStepLR milestones (30, 60, 90). At 10ep the scheduler does not
  decay inside the 5-epoch adapter fit, so the last iterate carries full constant-LR
  gradient noise.
- `src/approach/bicyc_lebt.py:828-841` and `1501-1552`: QMC pushforward and moment writes
  that consume the fitted adapter.
- `src/approach/h6_invariant_ops.py:155-252` — existing invariant helpers and config
  fields; C044 appends its fields/helpers there.
- `src/approach/glia61/config.py:349-363` — `H6-AR` registered config where C044 is enabled;
  all other configs remain default-off.
- `src/approach/bicyc_lebt_apg.py:621-625` — `_apg_emit` JSONL channel for C044 telemetry.

## Step-count arithmetic (10ep)

Data per task: P0 has 10 classes x 500 images = 5000; P3 has 5 classes x 500 = 2500.
With `batch_size=256`, `drop_last=True`, shuffled loader:
`batches_per_epoch = floor(5000/256) = 19` on P0, `floor(2500/256) = 9` on P3.
Adapter epochs `floor(10/2) = 5`, so `K ~ 95` steps on P0 and `K ~ 45` on P3 per boundary.
EMA decay `beta=0.95` has effective window `1/(1-beta)=20` steps, i.e., the last ~21% of
P0 steps and ~44% of P3 steps at 10ep; at 30ep (15 adapter epochs, 135 steps on P3) the
window covers the last ~11%. This makes the averaging strength scale with the observed
trajectory length without protocol-specific constants.

## Historical Candidate and Gate Evidence

| Candidate | Parent | Code SHA | 10ep P0 deltas (A_last/A_inc/F_last) | P0 cov | 10ep P3 deltas | P3 cov | Verdict |
|---|---|---|---|---|---|---|---|
| C015 | C009 | `7dfec3241f23` | +1.440 / +0.469 / +1.730 | 8/10 | +1.940 / +0.909 / +0.740 | 16/20 | 10ep PASS; 30ep FAIL |
| C037 (curvature carry) | C015 | `d7aef4ab181d` | n/a (P0 cov 7/10) | 7/10 | n/a | n/a | 10ep FAIL |
| C040 (APG decay) | C015 | `aec7be4a4e4f` | +1.290 / +0.451 / +1.640 | 7/10 | +1.640 / +0.893 / +0.410 | 15/20 | 10ep FAIL |
| C041 (XPAS) | C015 | `505a1652de79` | +1.210 / +0.569 / +1.270 | 7/10 | +1.730 / +0.924 / +0.420 | 15/20 | 10ep FAIL |
| C042 (pure adapter) | C015 | `63e18f45e3e7` | +1.070 / +0.260 / +2.010 | 7/10 | +1.790 / +0.879 / +0.600 | 15/20 | 10ep FAIL |

Evidence sources: `autoresearch-evidence` branch under
`research/h6_autoresearch/candidates/C042/10ep/result.json` and corresponding C041/C015
bundles; memory snapshot `ms_18c7f8781c4580e7/CANDIDATE_HISTORY.md`,
`mechanism_fingerprints.json`; `autoresearch-lifecycle/memory/knowledge_archive/C015.md`
recording C015 30ep within-class trace growth (P0 273.6->605.2, P3 325.8->1984.6) and SNR
drop (0.525->0.265, 0.481->0.196).

### Parent C015 10ep terminal weak tasks

- P0 terminal deltas: `[3.4, 0.0, 3.2, 1.0, 2.7, -0.3, 5.8, 0.2, 0.4, -2.0]`
  (coverage 8/10; negative t5, t9; tie t1).
- P3 terminal deltas: `[2.6, 2.4, 1.4, 2.0, 5.2, 0.2, 6.6, 1.6, -0.8, 3.6, 1.2, 0.4,
  8.8, -2.0, -2.4, 1.4, 3.0, 1.2, 5.0, -2.6]` (coverage 16/20; negative t8, t13, t14, t19).
- C044 changes only the boundary adapter estimate, so peaks of newly created classes are
  bit-identical to C015; expected gains/losses appear only for classes that are transported
  at one or more later boundaries (i.e., terminal rows of earlier tasks). This is a
  deliberately narrower intervention than C041/C042 and directly targets retention drift.

### Why C044 is not a repeat of prior optimizer/transport attempts

- C042 removed `loss_ac` from the adapter objective, changing the fixed point toward
  variance-unbiased but different transport maps; C044 keeps the exact objective and
  changes only the estimator by averaging within-trajectory iterates.
- C037/C020/C023/C025 used momentum or curvature state across task boundaries; C044 resets
  its momentum from the parent optimizer for each boundary and only averages the iterates
  produced inside that boundary before applying the map. No cross-boundary optimizer state
  is carried.
- C019/C021/C026/C032/C033/C038/C039 intervened on post-hoc covariance/moment closure or
  `C_slow`; C044 never edits a moment, cloud or covariance formula, and its effect is
  mediated by the fitted map `A_g(theta_bar)`.
- C016/C036 were scalar/readout gauges; C044 has no readout gauge and no evaluator change.

## Verification Evidence Recorded by This Worker

- New unit tests: `tests/test_h6_c044_ema_adapter.py` (9 tests): config gate, exact EMA
  recursion, invalid decay, snapshot/update/install and distance, noisy-quadratic iterate
  error reduction, telemetry/installation and zero-step fail-safe, flag resolution,
  integration in both adaptation paths, and no forbidden tokens.
- Local CPU dry-run (torch 2.15) with only a `torchmetrics` import stub: 9/9 OK.
- Server CPU test evidence (fresh candidate-specific remote directory, SHA256-verified
  payload, `jittor_env`, `CUDA_VISIBLE_DEVICES=''`) is recorded in the candidate card and
  `_evidence_evolve_C043_01_bbe3977b/server_test_C044_*.json`.
- No formal training or GPU occupation launched by Worker; formal experiments are
  Controller-scheduled.
