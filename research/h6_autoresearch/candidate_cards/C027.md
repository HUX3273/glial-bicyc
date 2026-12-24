# Candidate C027

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients`  gate_policy: `v3_strict`
- parent: `C015` (C027)  parent_sha: `7dfec3241f23`
- branch: `ar/C027-10ep`  candidate_code_sha: `12ff07fbeb5f429dcd8e2d986dedffb52f3c36c8`
- hypothesis: The existing BiCyc cycle objectives are one-sided in autograd: each detached inner map prevents cycle stationarity with respect to that map, permitting inverse-inconsistent A/D transport to persist and compose across boundaries. Restoring both adapter gradients while keeping the backbone input and targets detached should reduce inverse-composition error and terminal task loss without buying stability through additional feature-learning constraints.
- created_utc: 2026-12-24T04:32:49Z  updated_utc: 2026-12-24T05:36:01Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `12ff07fbeb5f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `12ff07fbeb5f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.5826
- deltas: `{"P0": {"d_A_inc": 0.6652103174603212, "d_A_last": 1.3200000000000003, "d_F_last": 1.1600000000000001}, "P3": {"d_A_inc": 0.720532393045552, "d_A_last": 0.6999999999999993, "d_F_last": -1.0700000000000003}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 0.6652103174603212, "P0.d_A_last": 1.3200000000000003, "P0.d_F_last": 1.1600000000000001, "P3.d_A_inc": 0.720532393045552, "P3.d_A_last": 0.6999999999999993, "P3.d_F_last": -1.0700000000000003}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-1.0700); coverage P3 seed0 12/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `12ff07fbeb5f` | keep_or_complete | 0.5826 | ALGORITHM_GATE_FAILED | native Executor candidate |

