# FSCCL-73 Gate 0 Report — PDFEM Historical Functional Event Information

## Verdict

**Gate 0 FAIL. Gate 1 is not authorized.**

The event labels are real and the offline replay found 19 genuinely
Pareto-dominated intervals, but PDFEM retrieves no dominated test event in the
three held-out-seed folds. It is numerically identical to its base-rate fallback
there, and it does not beat state-only, action-only, or any shuffled-event
control. The failure is not an inconclusive data shortage: 103/135 intervals
produced valid signed labels, including 19 dominated events.

## What was measured

- 3 seeds, tasks 1..9, intervals `5->10, 10->20, 20->50, 50->100, 100->200`.
- 135 interval events constructed; 103 valid, 32 uncertain, 0 action-invalid.
- Valid old-function signs: 83 negative, 20 positive.
- Valid new-function signs: 19 negative, 84 positive.
- Dominated events (`old=-1 and new=-1`): 19.
  - seed 0: 6; seed 1: 6; seed 2: 7.
  - task 4: 7; task 6: 1; task 7: 2; task 8: 1; task 9: 8.
  - tasks 1, 2, 3, 5: 0 dominated events.
- Final `100->200` interval: 13 valid, 8 dominated, 14 uncertain.

The labels are derived from paired before/after models on the same official
validation split, with a 1000-sample bootstrap, 95% percentile CI. Uncertain
intervals were retained in the audit table and excluded from memory. No damage
magnitude is stored in the event memory.

## Primary held-out-seed results

| seed | method | old bal | new bal | dominated bal | dominated precision | coverage_dom | predicted dominated |
|---|---|---:|---:|---:|---:|---:|---:|
| 0 | base_rate | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 0 | state_only | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 0 | action_only | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 0 | **PDFEM** | **0.500** | **0.500** | **0.500** | **NaN** | **0.000** | **0** |
| 0 | state_shuffled | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 0 | action_shuffled | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 0 | random_event | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 1 | base_rate | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 1 | state_only | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 1 | action_only | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 1 | **PDFEM** | **0.500** | **0.500** | **0.500** | **NaN** | **0.000** | **0** |
| 1 | state_shuffled | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 1 | action_shuffled | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 1 | random_event | 0.500 | 0.500 | 0.500 | NaN | 0.833 | 0 |
| 2 | base_rate | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 2 | state_only | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 2 | action_only | 0.483 | 0.500 | 0.500 | NaN | 1.000 | 0 |
| 2 | **PDFEM** | **0.500** | **0.500** | **0.500** | **NaN** | **0.000** | **0** |
| 2 | state_shuffled | 0.500 | 0.500 | 0.500 | NaN | 0.000 | 0 |
| 2 | action_shuffled | 0.500 | 0.500 | 0.518 | 0.000 | 1.000 | 1 |
| 2 | random_event | 0.500 | 0.500 | 0.500 | NaN | 1.000 | 0 |

`NaN` precision means the method predicted no dominated event; precision is
undefined, not a missing observation. Test dominated base rates were 0.171,
0.188, and 0.194 for seeds 0, 1, 2.

## The decisive diagnostic: state keys do not cross seeds

In every held-out-seed fold, the query state vector is not within the PDFEM
admission region of any training event:

- maximum cross-seed state cosine: `0.0547`, `0.2917` (test 0 against seeds 1/2);
  `0.0076`, `0.0418` (test 1); `0.1840`, `0.1228` (test 2);
- all are below the pre-registered `min_state_similarity = 0.5`;
- `state_only` coverage is `0.000` in all three seed folds;
- the actual `ParetoFunctionalEventMemory.operator` returns the exact identity
  for every seed-fold query: `identity_fraction = 1.0`, `n_eligible = 0`,
  `trace = 64.0`, eigenvalues `1.0`.

Therefore PDFEM never leaves its base-rate fallback in the primary Gate. Action
keys do admit events (`action_only` coverage is 1.0), but the action-only vote
still never predicts a dominated event: its weighted new-function score is
dominated by the 84 positive new signs.

This is a cross-seed representation failure, not a failure of the event-label
construction. The state key is seed-specific; held-out-seed memory cannot
recognize it.

## Why the task is not merely a failed threshold sweep

- The result was produced under a single pre-registered retrieval rule:
  `state_temperature=0.15`, `action_power=2.0`, `min_state_similarity=0.5`,
  softmax over eligible events, no top-k cutoff.
- No temperature, threshold, power, bootstrap count, or event label was tuned
  after looking at results.
- No Gate 1 controller, H6 training, PR merge, BN sweep, or new mechanism was
  started.
- The current task readout was reconstructed from the current task train split
  because Stage A-2 checkpoints do not contain the current task's classes; this
  is explicitly an offline diagnostic readout, not checkpoint-native. Old-task
  margins use the checkpoint-native readout.

## Leave-one-task-out diagnostic

Only tasks 4, 6, 7, 8, and 9 contain dominated events; tasks 1, 2, 3, and 5 do
not. In the five evaluable task folds, PDFEM's dominated balanced accuracy was
`0.500`, exactly equal to the strongest shuffle, with zero positive task folds
(`0/5`). It did produce some non-trivial old-sign balanced accuracy in task folds
(e.g. 0.70 on task 4, 0.92 on task 9), but no dominated-event precision and no
superiority over shuffles. This diagnostic does not rescue the primary Gate.

## Pre-registered Gate conditions

| Condition | Result |
|---|---|
| c1 PDFEM > every shuffled control in all 3 held-out seeds | **FAIL** (0.500 = 0.500) |
| c2 gain over strongest shuffle >= 10 pp in all seeds | **FAIL** (0.0 pp) |
| c3 paired bootstrap 95% CI lower bound > 0 in all seeds | **FAIL** (0.0, 0.0, 0.0) |
| c4 dominated precision > test dominated base rate | **FAIL** (precision undefined; no dominated prediction) |
| c5 dominated coverage >= 20% in all seeds | **FAIL** (0.000) |
| c6 PDFEM > state-only and action-only in all seeds | **FAIL** (equal, 0.500) |
| c7 >= 6/9 task folds positive | **FAIL** (5 evaluable, 0 positive) |
| Effective event count >= 30 valid and >= 10 dominated | PASS (103/19) |
| **Overall** | **FAIL; Gate 1 not authorized** |

## Engineering identity and tests

- Worktree HEAD: `1aa49989b5936f7d07f7fe199a303dc19ef9903c`; branch
  `fsccl73-functional-consequence-memory`; detached worktree, clean.
- Requested base `c239e686...` is an ancestor. The server's actual `main` is
  `53690863...`; branch diff against either `c239...` or actual `main` is the
  same three new files / 281 lines. This is recorded rather than silently
  rewriting the requested base.
- H6 source identity is 4/5: `bicyc.py`, `resnet18.py`, `data_loader.py`,
  `dataset_config.py` match FSCCL-71/72; `bicyc_apg.py` differs
  (`4682c5d1...` vs `4819ec59...`). The 131-line difference is the Stage A probe
  patch present in `bc34` but absent from this `c239`-based branch; it is not
  PDFEM code and is not used by the offline feature evaluator. This is an
  explicit identity exception, not a five-file match.
- 162 used checkpoints: SHA256 and bytes match the FSCCL-72 manifest for all 162;
  mtime differs only in serialization precision. No checkpoint was written.
- Added PDFEM tests: **7/7 PASS** under a pytest-free harness, because
  `jittor_env` has no pytest (`No module named pytest`).
- Existing APG geometry tests: **8/9 PASS**; `test_plugin_route_method` fails
  with `AttributeError: 'Appr' object has no attribute 'apg_start_task'`, a
  pre-existing API mismatch, not introduced by PDFEM.
- Existing glial-mask tests: **5/5 PASS**. Existing controller-routing test
  fails at `LEBTController.glial_step` because a synthetic `SimpleNamespace`
  lacks `ecaf`; unrelated to PDFEM and not fixed here.
- Memory footprint in the held-out seed folds: capacity 256, size 67–71 events,
  131,584 bytes per fold (the float32 64-D keys plus int8 signs). No images,
  samples, gradients, or checkpoints are in memory.

## Interpretation and stop

This does **not** show that functional memory cannot constrain parameter drift.
It shows that the proposed PDFEM state key + response key, on real cross-seed
H6 checkpoints, does not retrieve Pareto-dominated events. The strongest
specific failure is cross-seed state non-alignment: state-only coverage is zero
before any action term is applied, so PDFEM is identity-fallback in every
primary fold. The second failure is that even within-seed task folds with usable
state keys do not turn retrieved events into dominated predictions.

Per the pre-registered STOP: PDFEM Gate 1 is NO-GO. Do not implement a
task-free router, do not add a low-rank adapter, do not tune BN statistics, and
do not launch FSCCL-74. Keep all raw evidence and return the hypothesis to Brain.
The next scientific question is not another controller; it is whether a
functional state key can be made seed-portable at all, or whether this Gate's
cross-seed requirement must be reconsidered before any new mechanism is built.

