# AGENTS.md — H6 continuous autoresearch checkout

This working tree belongs to an **Executor-native autoresearch** run (ENM-1)
managed by the H6 Candidate Lifecycle Controller. Do not use it for unrelated
edits. Codex CLI / `codex exec` is no longer used or required.

Before any action read:

1. `tools/autoresearch/WORKER_GUIDE.md` — the full worker contract.
   `research/h6_autoresearch/RESEARCH_DIRECTIONS.md` — the multi-mechanism
   portfolio and your candidate's assigned primary direction.
2. `autoresearch-lifecycle/LEDGER.md` and `autoresearch-lifecycle/reports/` —
   candidate history, failure analyses and previous trial results (git-ignored,
   always present on disk).

Short rules:

* One coherent hypothesis per iteration; edit only
  `src/approach/**`, `fsccl74/run_h6_reset.py`, `tests/**`,
  `research/h6_autoresearch/**`; then run the control script's `finish` once
  and exit.
* Measured arm: `--h6-variant H6-AR` (starts as QMC-GC + C003 + native APG ON).
* Protocols: P0 (T10) and P3 (T20) only. Metrics via `src/official_metrics.py`.
* Do not commit/revert/edit `autoresearch-results/`; do not run GPU training
  yourself (Verify does it); do not touch `tools/`, the evaluator, datasets,
  B0, or `autoresearch-lifecycle/`.
* No replay / task IDs / task positions / protocol-specific settings.
