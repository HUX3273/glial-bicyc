# H6-EWK v1 — pinned-environment preflight

## Identity

| Item | Value |
|---|---|
| Branch | `h6-generalization-ear-v1` |
| HEAD | `3307130775ad7b0309cc569c667485cdb33874f3` |
| Local worktree | `D:\Desktop\TWIBO-Astro\glial-bicyc-h6ewk` |
| Server worktree | `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_generalization_ewk_v1` |
| Server worktree status | clean (`git status --short` empty) |
| Candidate method | `H6-EWK` |
| Candidate profile | `H6_GENERALIZATION/profiles/h6_ewk_v1.json` |
| Profile SHA256 | `713e6c36c79d7a2a8363767219d80c495001436db27e78e2ce5aae83b3bdd451` |
| Candidate env | `GLIA_H6_EARLY_KD_SCHEDULE=pre_lebt_b0_anchor_v1`, `GLIA_H6_EARLY_KD_TARGET=5.0` |
| Pinned Python | `/home/hxz/miniconda3/envs/jittor_env/bin/python` |

## Tests — 59/59

| Suite | Result |
|---|---:|
| `test_h6_early_kd_schedule.py` | 5/5 |
| `test_h6_retention_schedule.py` | 9/9 |
| `test_h6_projection_budget.py` | 6/6 |
| `test_h6_task_conditioned_projection.py` | 6/6 |
| `FSCCL76.test_stage2r_forgetting_audit` | 33/33 |
| **Total** | **59/59** |

`python -m py_compile src/approach/bicyc_lebt_apg.py src/approach/bicyc_h6_phase20.py FSCCL76/run_protocol.py` passed.

## Dry-runs — 8/8

All eight non-training dry-runs printed `[FSCCL76] dry-run preflight OK`:

| Protocol | H6 control hash | H6-EWK candidate hash |
|---|---|---|
| P0 | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` | `b0d71fbf206a463d8748af1cf576fdf650f70fb4d8ba5893617f468ee1344c08` |
| P1 | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` | `b0d71fbf206a463d8748af1cf576fdf650f70fb4d8ba5893617f468ee1344c08` |
| P2 | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` | `b0d71fbf206a463d8748af1cf576fdf650f70fb4d8ba5893617f468ee1344c08` |
| P3 | `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd` | `cbad9323e1360fd29b5dcc450182d5bf6cacfe3569178ecb6444a864a86955d8` |

All eight `run_identity.json` records show commit `3307130775ad...`, `repo.dirty=false`, and `candidate_env={}` for H6 controls / exactly the two approved EWK keys for candidates.

## Source and config checks

- 9 frozen shared-source git blobs match: official `src/approach/bicyc.py` = `b6b82e4308066d209fd40670d145b8052a4cec49`; `__init__`, `bicyc_apg`, `bicyc_lebt`, `models/resnet18`, `data_loader`, `dataset_config`, `main_incremental`, `utils` all match the audited FSCCL76/RPB values.
- All 8 dry-run `official_source.json` records have no `ok=false` entries.
- All 8 `source_manifest.json` SHA256 values are identical: `a0ca3be6c32b6a9701adf764e50a6cba5a2b259fc9b6d012395b77a554c6c1d9`.
- All 8 `official_source.json` structural digests are identical: `5675241aa39bc25e22af7f924eb1a01f4c6da0dfceafa93280839987016c0341`.
- H6 base config hash remains `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287`.
- H6 control run hashes match the frozen T10 and P3 identities above.
- Data identity: CIFAR-100 train MD5 `16019d7e3df5f24257cddd939b257f8d`; test MD5 `f0ef6b0ae62326f3e7ffdfab6717acfc`.
- No RAS/RPB/TCR environment keys are active in the EWK profile; the profile contains exactly the two approved keys.

## Preflight verdict

**PASS.** The 24-run matrix is authorized to start: 12 same-commit H6 controls first, then 12 H6-EWK candidates, P0–P3 × seeds 0/1/2, 30ep/task, GPUs 1/3/4/5.
