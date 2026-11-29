# BT-APG R1 results

**Status: no formal 15-run matrix has been executed.** This directory currently contains only implementation-preflight evidence.

## Layout

```
BTAPG_R1/
  args/          # copied/resolved run args (formal runs)
  raw_logs/      # per-run stdout and logger output (formal runs)
  checkpoints/   # checkpoints, if produced
  metrics/       # aggregated metrics
  apg_diag/      # APG JSONL diagnostics
  tables/        # final tables + dry-run manifest
  code_hashes/   # preflight and equivalence JSON
```

## Current evidence

| File | What it is |
|---|---|
| `code_hashes/preflight_local.json` | official-file md5 audit + archived-config audit + unit-test summary |
| `code_hashes/b0_equivalence_toy.json` | official `bicyc` vs `bicyc_apg --apg-mode off`, 2 tasks × 2 epochs on a deterministic toy protocol |
| `code_hashes/apg_smoke_toy.json` | B2 toy state/diagnostic smoke |
| `code_hashes/apg_all_modes_toy.json` | B1/B2/B3/B4 toy execution + diagnostic smoke |
| `code_hashes/verification_all_toy.json` | combined preflight + unit + B0 + all-mode toy verification |
| `args/archived_baseline_args.json` | copy of the archived baseline args used by the launcher |
| `apg_diag/_smoke_*.jsonl` | raw diagnostic streams for the toy smoke runs |
| `tables/dry_run_manifest.txt` | the 15 formal commands, printed without launching |
| `tables/formal_matrix_plan.csv` | 15-row matrix plan; all statuses `not_started` |

## What is not here

- No CIFAR-100 200-epoch run.
- No A_inc / A_last / Forgetting table.
- No performance claim, no SOTA claim.
- No A-Jacobian transport.

The formal matrix must be run on a GPU server with the archived server crop+flip data-loader track. See `research/BTAPG_R1_PROTOCOL.md`.
