# Final audit — candidate `lebt_onset=count;lebt_onset_classes=20`

Generated from `research/EXPERIMENT_REGISTRY.csv`. Every line names the artefact that settles it.

## 1. Formal budget: 200ep x seeds 0/1/2, both sides

Acceptance baseline is the hyperparameter-matched official BiCyc (B0-H6WEIGHT, lambda_bi 2.95); the paper-default run is listed beside it only as a reference.

| protocol | candidate seeds | matched-baseline seeds | paper-default seeds | verdict |
|---|---|---|---|---|
| P0 | 0,1,2 | 0,1,2 | 0,1,2,3,4 | PASS |
| P3 | 0,1,2 | 0,1,2 | 0,1,2 | PASS |

## 2. Budget ladder 10 -> 30 -> 200 with three seeds each

| protocol | stages present (candidate) | seeds per stage | verdict |
|---|---|---|---|
| P0 | 10ep 30ep 200ep | 10:[0,1,2] 30:[0,1,2] 200:[0,1,2] | PASS |
| P3 | 10ep 30ep 200ep | 10:[0,1,2] 30:[0,1,2] 200:[0,1,2] | PASS |

## 3. Paired seeds and attempt hygiene

* P0: candidate seeds ['0', '1', '2'] | paired with matched baseline: PASS | with paper-default: PASS
* P3: candidate seeds ['0', '1', '2'] | paired with matched baseline: PASS | with paper-default: PASS

## 4. Identity fields recorded per run

* runs with a commit and a config hash recorded: PASS

## 5. Evidence and failures

* archived attempts kept (not deleted): 23
* attempts that started and never produced metrics (kept, marked STARTED): 11
* aggregation is recomputable: every metric in this audit comes from the registry, whose numbers come from the canonical evaluator applied to each run's raw matrix.

## 6. Explicitly not established here

* per-task superiority: the acceptance rule is on protocol means. Per-task tables exist (R122, R129) and show 6/10 and 13/20 tasks better, so 'every task better' is **not** claimed.
* statistical strength above the three-seed threshold for every cell: the verdict table reports the MDE ratio per cell and two P3 cells are below 1.
* anything about protocols outside {P0, P3}; P4 was withdrawn (R109) and is excluded.

