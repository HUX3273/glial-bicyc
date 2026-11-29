# R1-S3 Artifact Map

The protocol/report documents are in this directory. The canonical run data
root is `results/LEBT_APG_INTEGRATION/` because that is where the server
launcher writes `raw_logs/`, `apg_diag/`, `lebt_diag/` and per-run args.

To make the task-book layout self-contained, the small metric/table/plot/log
files are mirrored here:

- `metrics/` — aggregated JSON, smoke equivalence, per-seed partials.
- `tables/` — formal mean/std, per-run CSV, gate summary, final gate.
- `plots/` — 6 figures used in RESULTS.md.
- `logs/` — smoke/formal launcher logs.
- `configs/` — every run's command line and archived args.

The full raw official logs are in
`results/LEBT_APG_INTEGRATION/raw_logs/` (3.2 MB). The 15 MB APG per-batch
diagnostics remain on the server at
`/data/hxz/official_repro/BiCyc_btapg_r1s/results/LEBT_APG_INTEGRATION/apg_diag/`
to avoid bloating the repository; the aggregated `P/K/grad` statistics are in
`metrics/lebt_apg_r1s3_metrics.json`.
