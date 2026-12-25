# Candidate C037

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `A/a_map_continuity: curvature-only second-moment continuity with fresh momentum`  gate_policy: `v3_strict`
- parent: `C015` (C037)  parent_sha: `7dfec3241f23`
- branch: `ar/C037-10ep`  candidate_code_sha: `d7aef4ab181d619e3519b168532bf6148a91dcdd`
- hypothesis: A persistent, bias-corrected diagonal second moment of clipped A-map adaptation gradients provides direction-free optimizer continuity across task boundaries. Applying a per-tensor-relative gain bounded in (0,2] to freshly initialized heavy-ball momentum should reduce anisotropic boundary-composition damage and improve old-task coverage without the stale-momentum and global-dose failures of prior candidates.
- created_utc: 2026-12-25T01:55:24Z  updated_utc: 2026-12-25T03:34:05Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d7aef4ab181d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d7aef4ab181d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0443
- deltas: `{"P0": {"d_A_inc": 0.39659920634921164, "d_A_last": 1.1999999999999993, "d_F_last": 1.5999999999999996}, "P3": {"d_A_inc": 0.8394300317845236, "d_A_last": 1.6500000000000004, "d_F_last": 0.5800000000000001}}`
- coverage: `{"P0": "7/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.39659920634921164, "P0.d_A_last": 1.1999999999999993, "P0.d_F_last": 1.5999999999999996, "P3.d_A_inc": 0.8394300317845236, "P3.d_A_last": 1.6500000000000004, "P3.d_F_last": 0.5800000000000001}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `d7aef4ab181d` | keep_or_complete | 1.0443 | ALGORITHM_GATE_FAILED | native Executor candidate |

