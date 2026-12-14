# New protocol B50_T10 (warm-start) — pre-registration design and blocking gaps

Decision in R144: the temporary P1/P2/P3 labels are withdrawn; existing ledger IDs
`P0`=B0_T10 and `P3`=B0_T20 are authoritative and unchanged. The warm-start protocol
B50_T10 (50 base classes + 10 tasks x 5 classes = 100, 11 tasks) is NEW and must take
the next unused id, `P5` (`P4` is the withdrawn T5 protocol, 15 archived rows).

## Why it is not yet runnable (three required extensions, none silently made)

The current runner supports only UNIFORM class splits. Evidence from the actual code:

1. `run_h6_reset.py:PROTOCOLS` maps each id to `{num_tasks, nc_first_task}`; line 235
   builds `n_i = [nc_first] * k` and checks `sum(n_i) == 100`. A warm-start chain has
   `n_i = [50, 5, 5, ..., 5]` (11 entries), which this structure cannot express.
2. `main_incremental.py:200` calls `get_loaders(datasets, num_tasks, nc_first_task, ...)`;
   the dataset layer (`dataset_config.py`) has only `cifar100_icarl` uniform variants —
   no warm-start loader that puts 50 classes in task 0 and 5 in each later task.
3. `collect_matrix(acc_tag, k, n_i)` takes a single class count; the canonical evaluator
   needs the per-task vector `n_i = [50, 5*10]` for the weighted A_last/A_inc/F_last.

Implementing P5 therefore touches the runner protocol table, the dataset loader, and the
evaluator call — a protocol-scope expansion that §7.1 requires reporting to Research
Brain before execution. It is deliberately NOT implemented in this stage.

## Pre-registration (to be confirmed by Brain before any P5 run)

- id `P5`, definition: CIFAR-100 warm-start, task 0 = classes 0..49, tasks 1..10 = 5 new
  classes each, canonical (fixed, recorded) class order, seeds {0,1,2}.
- acceptance baseline: hyperparameter-matched official B0 on the same split
  (`B0-H6WEIGHT`, lambda_bi 2.95), paired seeds — same rule as P0/P3.
- budgets 10 -> 30 -> 200ep, no skipping; the three-metric criterion is per-protocol.
- purpose: test cold/warm-start switch and non-uniform n_i robustness of the class-count
  onset rule (C21: onset at 50 stored classes already fires at task 0 in this protocol).

## Status: BLOCKED on Brain authorization for the three extensions above.
