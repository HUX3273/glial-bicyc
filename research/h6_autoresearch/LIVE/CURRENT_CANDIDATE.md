# Candidate C040

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `E/apg_long_horizon: discriminative-subspace-aware transport decay`  gate_policy: `v3_strict`
- parent: `C015` (C040)  parent_sha: `7dfec3241f23`
- branch: `ar/C040-10ep`  candidate_code_sha: `aec7be4a4e4f2d59ff76f2e94641ee3ddd8b8a00`
- hypothesis: Transport decay based on effective discriminative rank of between-class scatter eigenvalues, rather than raw class count, recovers late-chain plasticity without sacrificing early retention. The effective rank measures actual discriminative subspace occupancy, providing a protocol-generic, scale-free signal for transport strength modulation.
- created_utc: 2026-12-25T05:57:02Z  updated_utc: 2026-12-25T07:21:33Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `aec7be4a4e4f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `aec7be4a4e4f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0539
- deltas: `{"P0": {"d_A_inc": 0.45090079365079916, "d_A_last": 1.2899999999999991, "d_F_last": 1.6400000000000006}, "P3": {"d_A_inc": 0.8926454274140063, "d_A_last": 1.6400000000000006, "d_F_last": 0.41000000000000014}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.45090079365079916, "P0.d_A_last": 1.2899999999999991, "P0.d_F_last": 1.6400000000000006, "P3.d_A_inc": 0.8926454274140063, "P3.d_A_last": 1.6400000000000006, "P3.d_F_last": 0.41000000000000014}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `aec7be4a4e4f` | keep_or_complete | 1.0539 | ALGORITHM_GATE_FAILED | native Executor candidate |

