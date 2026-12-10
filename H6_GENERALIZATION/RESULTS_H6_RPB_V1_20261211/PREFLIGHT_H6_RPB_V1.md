# H6-RPB v1 — pinned environment preflight

Date: 2026-12-11  
Repository: `HUX3273/glial-bicyc`  
Branch: `h6-generalization-rpb-v1`  
HEAD: `03ec442496e31d315d1c0a63b3f239254c3bbb16`  
Server worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_generalization_rpb_v1`

## Result

Preflight passed. Training was authorized by the taskbook and started only after all checks below succeeded.

| Check | Result |
|---|---|
| Clean server worktree at `03ec442` | pass |
| Candidate profile SHA256 | `a6ce5d84cb55835769c79aba0b9bd17d08de504d41df2a6cea0215f479565788` |
| `py_compile` for H6-RPB implementation and runner | pass |
| `test_h6_projection_budget.py` | 6/6 |
| `test_h6_retention_schedule.py` | 9/9 |
| `test_h6_task_conditioned_projection.py` | 6/6 |
| `FSCCL76.test_stage2r_forgetting_audit` | 33/33 |
| Total unit tests | 54/54 |
| H6 and H6-RPB dry-runs, P0–P3 | 8/8 |
| Official source blob checks | all `ok=true` |
| Official `src/approach/bicyc.py` | unchanged vs parent (`b6b82e43…`) |
| H6 default hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| H6 default `apg_old_k` / `apg_old_proj` | 16 / 0.5 |
| H6 default task scales | 10 × 1.0 |
| H6 default projection schedule | `off` |
| TCR / RAS defaults | disabled / absent |
| Runner accepts `--method H6-RPB` | pass |
| Candidate env keys | exactly the two approved keys |

## Dry-run identities

All dry-runs are under `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_rpb_v1_preflight`.

| Protocol | H6 run_config_hash | H6-RPB run_config_hash |
|---|---|---|
| P0 | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` | `21425abb3b128bfc4dd24fca7933576f3c42f2b96d5f04c3d0174acc30b85efa` |
| P1 | same | same |
| P2 | same | same |
| P3 | `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd` | `2c73bdb2e1f7d0eb2006c4c505c3e866072801f84b6dfac89cd18333294edb57` |

All eight dry-runs print `[FSCCL76] dry-run preflight OK`. Their `source_manifest.json` SHA256 is identical (`10bdf1f3e8ff3da3…` prefix), and their `official_source.json` digest is identical (`495e53260e3c14d3…` prefix). The candidate runs record profile `H6-RPB-v1` and the exact profile SHA above.

## Official source identities

`official_source.json` reports `ok=true` for all expected blobs, including `src/approach/__init__.py`, `src/approach/models/resnet18.py`, `src/datasets/data_loader.py`, `src/datasets/dataset_config.py`, `src/main_incremental.py`, and `src/utils.py`. The H6 implementation files (`bicyc_lebt_apg.py`, `bicyc_lebt.py`, `bicyc_apg.py`, `glia61/config.py`) are recorded by blob but are intentionally not pinned to the official baseline.

Official `src/approach/bicyc.py` is byte-identical to the parent: `b6b82e4308066d209fd40670d145b8052a4cec49` before and after the RPB commit.

## Frozen RPB formula verified by unit tests

- `k_req = max(16, floor(16 * r_t / 6 + 0.5))`
- `k_t = min(64, N_old - 1, k_req)`
- `lambda_t = min(1, 8 / k_t)`
- T10 APG-active ranks: `16, 19, 21, 24`
- T20 APG-active ranks: `32, 35, 37, 40, 43, 45, 48, 51`
- Base/pre-APG values remain `k=16`, `lambda=0.5`.

No code was edited after these checks. The formal training root is separate from the dry-run root.
