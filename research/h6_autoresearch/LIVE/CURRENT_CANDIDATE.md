# Candidate C023

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `apg_long_horizon`  gate_policy: `v3_strict`
- parent: `C015` (C023)  parent_sha: `7dfec3241f23`
- branch: `ar/C023-10ep`  candidate_code_sha: `aaf23f6dde2a2361e1e280255affb47380debaf5`
- hypothesis: APG's persistent activity covariance K is measured in the feature coordinates of the preceding encoder but consumed after the backbone changes. Resetting K and cached P at each nonempty old-class boundary, while preserving the transported Gaussian support prior and C015 old-class projector, removes stale-coordinate spectral exposure without weakening support protection or current-task fitting. Unlike C018, no approximate A-map Jacobian transports K; unlike C022, LEBT geometry is untouched.
- created_utc: 2026-12-24T00:16:31Z  updated_utc: 2026-12-24T01:13:07Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `aaf23f6dde2a` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `aaf23f6dde2a` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1113
- deltas: `{"P0": {"d_A_inc": 0.4668888888888887, "d_A_last": 1.4100000000000001, "d_F_last": 1.7300000000000004}, "P3": {"d_A_inc": 0.8806513929397042, "d_A_last": 1.6099999999999994, "d_F_last": 0.5699999999999985}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4668888888888887, "P0.d_A_last": 1.4100000000000001, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.8806513929397042, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.5699999999999985}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `aaf23f6dde2a` | keep_or_complete | 1.1113 | ALGORITHM_GATE_FAILED | native Executor candidate |

