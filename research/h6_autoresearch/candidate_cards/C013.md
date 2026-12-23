# Candidate C013

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `apg_long_horizon`  gate_policy: `v3_strict`
- parent: `C009` (C013)  parent_sha: `5fac8b01e595`
- branch: `ar/C013-10ep`  candidate_code_sha: `d94fb34ceb36907c9a9bdad12ae3f2c1cd8aeda7`
- hypothesis: Native APG refresh applies a uniform free-gain plasticity channel and a uniform old-class projector after transport, which can over-protect uncertain old-class directions and under-protect well-determined ones as routed batches accumulate. Weighting both the APG refresh free-gain term and P_old by a per-direction historical-support Fisher confidence c_j = b_j/(b_j+w_j) computed from stored old-class sufficient statistics should protect well-determined historical readout directions while releasing plasticity in low-confidence directions, improving long-horizon P0/P3 terminal coverage without disabling native APG.
- created_utc: 2026-12-23T07:35:18Z  updated_utc: 2026-12-23T08:48:59Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d94fb34ceb36` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d94fb34ceb36` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1114
- deltas: `{"P0": {"d_A_inc": 0.43369841269841913, "d_A_last": 1.3399999999999999, "d_F_last": 1.660000000000002}, "P3": {"d_A_inc": 0.8845648558098205, "d_A_last": 1.8499999999999996, "d_F_last": 0.5}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.43369841269841913, "P0.d_A_last": 1.3399999999999999, "P0.d_F_last": 1.660000000000002, "P3.d_A_inc": 0.8845648558098205, "P3.d_A_last": 1.8499999999999996, "P3.d_F_last": 0.5}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 2 | `d94fb34ceb36` | keep_or_complete | 1.1114 | ALGORITHM_GATE_FAILED | native Executor candidate |

