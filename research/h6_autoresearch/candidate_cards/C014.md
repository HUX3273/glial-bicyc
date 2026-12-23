# Candidate C014

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction`  gate_policy: `v3_strict`
- parent: `C009` (C014)  parent_sha: `5fac8b01e595`
- branch: `ar/C014-10ep`  candidate_code_sha: `39ccebad4ef8eb6af202d18602d157245ca5801f`
- hypothesis: Once genuinely dispatched on the training device, a per-direction historical-support Fisher confidence computed from stored old-class means and covariances should make native APG refresh state-aware: it should contract free-gain plasticity and weight the old-class projector strongly on well-determined old directions while releasing uncertain directions, thereby recovering at least one P0 and one P3 terminal task from C009's coverage shortfall without reducing any of the six positive signed deltas. C013 did not test this hypothesis because both a CUDA/CPU device mismatch and an einsum axis collision made the prior installation fail silently; C014 performs the valid causal test.
- created_utc: 2026-12-23T08:49:53Z  updated_utc: 2026-12-23T10:26:23Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `39ccebad4ef8` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `39ccebad4ef8` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1174
- deltas: `{"P0": {"d_A_inc": 0.4587619047619107, "d_A_last": 1.4199999999999982, "d_F_last": 1.7599999999999998}, "P3": {"d_A_inc": 0.8955190472582117, "d_A_last": 1.6799999999999997, "d_F_last": 0.4900000000000002}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.4587619047619107, "P0.d_A_last": 1.4199999999999982, "P0.d_F_last": 1.7599999999999998, "P3.d_A_inc": 0.8955190472582117, "P3.d_A_last": 1.6799999999999997, "P3.d_F_last": 0.4900000000000002}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 4 | `39ccebad4ef8` | keep_or_complete | 1.1174 | ALGORITHM_GATE_FAILED | native Executor candidate |

