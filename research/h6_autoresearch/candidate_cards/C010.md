# Candidate C010

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C009` (C010)  parent_sha: `5fac8b01e595`
- branch: `ar/C010-10ep`  candidate_code_sha: `084581335a00096d968b776959831c47b4408406`
- hypothesis: Attenuating the boundary-local A-map transport mask on spectral modes where the incoming task energy overlaps consolidated old memory prevents old-class support from being dragged into the new task discriminative subspace, fixing the recurring P0 30ep coverage collapse while preserving P3 performance without protocol-specific tuning.
- created_utc: 2026-12-23T04:13:03Z  updated_utc: 2026-12-23T05:58:20Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 2 | `084581335a00` |
| P3_s0 | P3 | 0 | ARCHIVED | 2 | `084581335a00` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0868
- deltas: `{"P0": {"d_A_inc": 0.6613531746031782, "d_A_last": 1.759999999999998, "d_F_last": 1.3000000000000007}, "P3": {"d_A_inc": 0.9994029684625687, "d_A_last": 1.75, "d_F_last": 0.049999999999998934}}`
- coverage: `{"P0": "7/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.6613531746031782, "P0.d_A_last": 1.759999999999998, "P0.d_F_last": 1.3000000000000007, "P3.d_A_inc": 0.9994029684625687, "P3.d_A_last": 1.75, "P3.d_F_last": 0.049999999999998934}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 2 | `084581335a00` | keep_or_complete | 1.0868 | ALGORITHM_GATE_FAILED | native Executor candidate |

