# C005 Historical Evidence Recovery (original two-seed policy)

Status: **RECOVERED and REMOTE-VERIFIED** on GitHub branch `autoresearch-evidence`
(2026-12-22). No C005 experiment was rerun; no measurement was reconstructed
from a summary; original archived `result.json` files and raw server artifacts
were exported unchanged with `historical_seed_policy: two_seed_v2`.

## Source artifacts (original, untouched)

* 10ep: `autoresearch-lifecycle/verify/b5fbe4b52064/result.json` + `report.md`
  (schema 3, seeds `[0, 1]`, 4 cells completed 06:39:02–07:14:49Z on server).
* 30ep: `autoresearch-lifecycle/validation/C005/30ep/result.json` + `report.md`
  (seeds `[0, 1]`, 4 cells completed 2026-12-22T08:17:21Z).
* Raw server outputs fetched read-only:
  `/data/hxz/fsccl74_h6_autoresearch/ar_runs/b5fbe4b52064/{verify_10ep_summary.json,validate_30ep_summary.json}`,
  the 8 `run_record.json` files (4 per stage) and the 8 `diag/lebt_s<seed>.jsonl`
  C005 momentum-carry telemetry files. No file was missing.

## Published bundles

Remote branch `autoresearch-evidence`:

* `research/h6_autoresearch/candidates/C005/10ep/` — 38 files,
  commit `4548e75405e5f8c6ca9a5758c2866744e6a16fcb`
* `research/h6_autoresearch/candidates/C005/30ep/` — 38 files,
  commit `7ba6945644a35bd7d19537e0af843588134b5137`

Each bundle contains `result.json`, `report.md`, `manifest.json`,
`per_seed/<P0|P3>/seed<k>/{metrics.json,acc_tag_matrix.json,b0_metrics.json,b0_acc_tag_matrix.json,run_manifest.json}`,
`mechanism_diagnostics/{diag_counts.json,c005_*_lebt.jsonl}` and `raw/{verify_10ep_summary.json,validate_30ep_summary.json,run_records/*}`.
Remote read-back verified commit equality and byte-identical content for every
uploaded file (`remote_verified=true` on both records; see
`C005_recovery_sync_records.json` and local
`autoresearch-lifecycle/evidence/C005/<stage>/sync_record.json`).

## Recovered C005 numerical results (exact archived values)

### 10ep (seed0/seed1, historical two-seed policy)

| Protocol | Seed | A_last | A_inc | F_last | ΔA_last | ΔA_inc | ΔF_last (B0−cand) | coverage |
|---|---|---|---|---|---|---|---|---|
| P0 | 0 | 18.80 | 30.52 | 8.55 | +1.27 | +0.426 | +1.69 | 7/10 |
| P0 | 1 | 18.64 | 30.419 | 9.62 | +0.81 | +0.166 | +0.42 | 5/10 |
| **P0 mean** | | | | | **+1.040** | **+0.296** | **+1.055** | mean coverage count 7/10 |
| P3 | 0 | 9.05 | 21.841 | 12.29 | +1.63 | +0.893 | +0.49 | 14/20 |
| P3 | 1 | 7.81 | 21.289 | 11.88 | +0.56 | +0.085 | +1.19 | 12/20 |
| **P3 mean** | | | | | **+1.095** | **+0.489** | **+0.840** | mean coverage count 15/20 |

`search_score = 0.802525`; v2 screening `STAGE_PASSED`; verified candidate code
SHA `b5fbe4b52064a20b081bfd24b495bf7666c7d00d`.

### 30ep (seed0/seed1, historical two-seed policy)

| Protocol | Seed | A_last | A_inc | F_last | ΔA_last | ΔA_inc | ΔF_last (B0−cand) | coverage |
|---|---|---|---|---|---|---|---|---|
| P0 | 0 | 33.89 | 46.970 | 9.50 | −0.210 | +0.222 | −0.370 | 4/10 |
| P0 | 1 | 34.35 | 47.477 | 10.56 | −0.370 | −0.178 | −0.810 | 4/10 |
| **P0 mean** | | | | | **−0.290** | **+0.022** | **−0.590** | **4/10 (mean terminal)** |
| P3 | 0 | 21.50 | 35.228 | 10.69 | +1.360 | +0.273 | +0.510 | 14/20 |
| P3 | 1 | 20.61 | 34.734 | 11.59 | +0.560 | +0.443 | −0.440 | 11/20 |
| **P3 mean** | | | | | **+0.960** | **+0.358** | **+0.035** | **13/20 (mean terminal)** |

Original verdict (kept unchanged): `ALGORITHM_GATE_FAILED` under v2 30ep
confirmation because P0 mean terminal coverage 0.40 < 0.50 (also reported as
catastrophic coverage); 4/6 mean deltas were positive, no metric delta crossed
the catastrophic metric margins. Candidate SHA `b5fbe4b52064...`.

## Mechanism telemetry present vs not recorded

* Present: full C005 momentum-carry records for 4 cells (lebt_s jsonl):
  10ep counts P0 s0=8, P0 s1=8, P3 s0=18, P3 s1=18; 30ep counts P0 s0=8,
  P0 s1=8, P3 s0=18, P3 s1=18. Fields: restored_buffers, momentum_buffer_norm,
  optimizer_steps_after_restore, a_parameter_update_norm, last_current_pair_loss, route.
* Never recorded by this historical run (not reconstructed): cosine similarity
  between consecutive boundary update directions, old-class Gaussian
  mean/covariance cumulative displacement. These require future instrumentation.
