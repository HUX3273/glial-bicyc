# Experiment registry

**Purpose:** make it impossible to spend GPU time on an experiment that already exists.

Everything is generated from the run directories themselves (`research/tools/build_registry.py`),
so no agent has to remember to record anything. Metrics are recomputed from each run's raw
accuracy matrix with the single canonical evaluator, never copied from a report.

## Files

| file | content |
|---|---|
| `EXPERIMENT_REGISTRY.csv` | one row per run directory, all arms |
| `CANDIDATE_REGISTRY.csv` | the H6/candidate arms only |
| `BASELINE_REGISTRY.csv` | official BiCyc and the hyperparameter-aligned control |

Columns: `experiment_id, arm_class, arm, candidate_knobs, protocol, budget_ep, seed, commit,
run_config_hash, source_manifest_sha256, status, A_last, A_inc, F_last, P_w, n_tasks,
classes_first_task, created_utc, completed_utc, notes, run_dir`.

`status` is one of `COMPLETED` (summary exists), `RUNNING` (record started, no summary yet),
`STARTED` (started but never finished: crashed or preempted), or an `ARCHIVED_*` variant for
runs moved into an `_aborted*` / `_abandoned*` directory.

## Before launching anything

On the server:

```bash
cd /data/hxz/fsccl74_h6_autoresearch/gate0_canonical_20261213
LD_LIBRARY_PATH=/home/hxz/miniconda3/envs/jittor_env/lib \
  /home/hxz/miniconda3/envs/jittor_env/bin/python build_registry.py --out /tmp/r.csv --matrix
```

The matrix prints one line per `(protocol, budget, arm_class)` with the status of every seed:

```
P3   200    official_baseline  s0:COMPLETED | s1:COMPLETED | s2:COMPLETED
P3   200    aligned_control    s0:RUNNING     | s1:RUNNING     | s2:RUNNING
```

Rules that follow from it:

1. an existing `COMPLETED` cell is **reused**, never re-run (constitution 4.3);
2. a `STARTED` cell means the attempt failed - re-running it is legitimate, and the old
   directory stays where it is, append-only;
3. a `RUNNING` cell blocks a second launch of the same cell;
4. a cell whose `candidate_knobs` differ is a **different candidate**, not a duplicate.

## Keeping it current

`registry_watch.sh` on the server rebuilds `registry.csv` every 5 minutes and appends each
newly `COMPLETED` run to `analysis/newly_completed.log` once:

```
tail -20 /data/hxz/fsccl74_h6_autoresearch/analysis/newly_completed.log
```

That log is the append-only feed used to fold results into the round documents, so a run
that finishes while no agent is watching is still captured.

## Known gaps in this registry

* the old 200ep official baseline lives in a separate tree
  (`/data/hxz/official_repro/full_budget_repro_v1`); it is included in the default roots but
  its summaries lack a `protocol` field, so the protocol is inferred from
  `num_tasks`/`nc_first_task` in `args-*.txt`;
* that tree writes **no per-run `summary.json`** - only a batch-level `phase_summary.json`
  holding the accuracy matrix. Since R121 those rows are reconstructed from the phase file and
  recomputed with the canonical evaluator, otherwise the acceptance baseline looks absent at
  P0/200ep while it is in fact the very run every margin is measured against;
* `run_config_hash` is advisory: the runner itself records
  `run_config_hash_matches_recomputation: false` (audit r85b-1). The identity of record is
  `commit` + `source_manifest_sha256` + the candidate knobs;
* P4 rows are retained with a `WITHDRAWN` note; P4 is not an acceptance protocol (R109).

## Ladder guard

`research/tools/check_ladder.py registry.csv [--strict]` answers two different questions and
keeps them apart, because conflating them produced 45 bogus "violations" in the first version:

* **candidates** must climb 10 -> 30 -> 200 with no skipped stage (constitution 4.1);
* **baselines and controls** are not candidates - for them the requirement is *stage matching*:
  every `(protocol, budget)` at which a candidate exists must have a baseline at the same
  `(protocol, budget)`, otherwise that cell is undecidable.

Withdrawn protocols (P4) are excluded by default.

