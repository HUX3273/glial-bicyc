# H6-EAPG v1 — pinned preflight record

- Date: 2026-12-11 (CST)
- Branch: `h6-generalization-eapg-v1`
- HEAD: `f20bdb34ef834051bf74d0a482c91803f1c705f9`
- Local worktree: `D:\Desktop\TWIBO-Astro\glial-bicyc-h6eapg`
- Server worktree: `/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/h6_generalization_eapg_v1`
- Worktree status: clean (`git status --short` empty)
- Candidate profile: `H6_GENERALIZATION/profiles/h6_eapg_v1.json`
- Profile SHA256: `9a0a3e597046c539b7daab992a08abc75d5683e02a7158182483c86f95b4e5f4`

## Tests

`pinned jittor_env`; `py_compile` passed for:

- `src/approach/bicyc_lebt_apg.py`
- `src/approach/bicyc_h6_phase20.py`
- `src/approach/bicyc_apg.py`
- `FSCCL76/run_protocol.py`

Unit/integration tests: **63/63 passed**.

| Group | Tests |
|---|---:|
| EAPG early-start resolver | 4/4 |
| EWK early-KD schedule regression | 5/5 |
| RAS retention schedule regression | 9/9 |
| RPB projection-budget regression | 6/6 |
| TCR task-conditioned projection regression | 6/6 |
| Stage2R forgetting audit | 33/33 |

## Non-training dry-runs

P0–P3 × {H6 control, H6-EAPG candidate}, 30ep/task configuration, seed 0: **8/8 passed**, each printed `[FSCCL76] dry-run preflight OK`.

| Item | Value |
|---|---|
| Dry-run root | `/data/hxz/official_repro/BiCyc_official30_v1/runs_h6_eapg_v1_preflight` |
| H6 control run hash, T10 | `c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6` |
| H6 control run hash, P3 T20 | `db0016e23f461012e7fc254fb6bea3757a7a3b6afa27c01d2df7c0ca3fc095cd` |
| EAPG candidate run hash, T10 | `91d715f5b15aff959ecc414ff633606e013c9f0e0cc9d2500ba9daabf7459b3a` |
| EAPG candidate run hash, P3 T20 | `ffa8ed63ec7f1e009b9d294859b0ccbc3662a657eef77960b8a86c56b77b8594` |
| H6 base config hash | `2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287` |
| PHASE20 base config hash | `a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4` |
| Source manifest SHA256 (all 8) | `fde685a4c02bd9aa08213e2a8aef2bb874d9bcbfef47764924b627a12c282226` |
| Official-source structural digest (all 8) | `595acb287dbad59828d363fdd0c7b40aab2b90e6f39c75dd13cbe4a51dc4cab4` |
| Frozen official/shared git blobs | 9/9 matched |

Each dry-run `run_identity.json` recorded:

- exact commit `f20bdb34ef834051bf74d0a482c91803f1c705f9`;
- `repo.dirty=false`;
- H6 controls `candidate_env={}`;
- H6-EAPG candidates exactly `{"GLIA_H6_EARLY_APG_START_TASK": "1"}`;
- candidate profile SHA exactly the frozen value above;
- base config hash unchanged (`2d93…` for T10, `a6b4…` for P3).

## Identity checks

- Official `src/approach/bicyc.py` and the shared official loader/model/main sources match the frozen git blobs.
- T10 H6 base and T20 PHASE20 profile hashes remain the frozen values.
- `run_protocol.py --method H6-EAPG` is accepted.
- EAPG resolver tests confirm base boundaries 6/12 are preserved when the override is absent, and the only accepted override is `1`.
- No EWK/RAS/RPB/TCR candidate environment is present; `early_apg_runtime` will be checked fail-closed during the formal matrix.

## Gate

All preflight gates passed. Formal 30ep matrix was allowed to start: 12 same-commit H6 controls first, then 12 H6-EAPG candidates.
