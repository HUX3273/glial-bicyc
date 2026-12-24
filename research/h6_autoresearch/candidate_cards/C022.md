# Candidate C022

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `lebt_basis_geometry`  gate_policy: `v3_strict`
- parent: `C015` (C022)  parent_sha: `7dfec3241f23`
- branch: `ar/C022-10ep`  candidate_code_sha: `e2e023c48c10bc861f9f9b3aec6d05e53f31793a`
- hypothesis: C015's inherited whitened-Fisher helper applies eigenvalue-derived energy to SVD-transformed columns, whose order/orientation need not match the Fisher spectrum. Keeping those exact returned directions and rank but replacing the mask statistic with raw-feature discriminative SNR s_j=b_j/(b_j+w_j) will allocate the same trace-one protection budget to genuinely class-separating directions and reduce terminal coverage loss without a C008-style plasticity trade.
- created_utc: 2026-12-23T23:02:21Z  updated_utc: 2026-12-24T00:16:28Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e2e023c48c10` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e2e023c48c10` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8074
- deltas: `{"P0": {"d_A_inc": 0.3691269841269822, "d_A_last": 1.2300000000000004, "d_F_last": 1.5}, "P3": {"d_A_inc": 0.5250667892049492, "d_A_last": 0.9600000000000009, "d_F_last": 0.2599999999999998}}`
- coverage: `{"P0": "9/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.3691269841269822, "P0.d_A_last": 1.2300000000000004, "P0.d_F_last": 1.5, "P3.d_A_inc": 0.5250667892049492, "P3.d_A_last": 0.9600000000000009, "P3.d_F_last": 0.2599999999999998}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `e2e023c48c10` | keep_or_complete | 0.8074 | ALGORITHM_GATE_FAILED | native Executor candidate |

