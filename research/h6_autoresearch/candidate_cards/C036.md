# Candidate C036

- status: `stage30_running`  stage_status: `30ep_confirmation`
- direction: `pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar`  gate_policy: `v3_strict`
- parent: `C015` (C036)  parent_sha: `7dfec3241f23`
- branch: `ar/C036-10ep`  candidate_code_sha: `aec5e32e504e472c80e3c633ff8b5dc28303d068`
- hypothesis: Old-class terminal-coverage loss is partly driven by per-class Mahalanobis self-distance mis-calibration: after A-map transport the readout covariance S_c drifts so E[(x-mu_c)^T S_c^-1 (x-mu_c)] departs from D, asymmetrically shifting the argmin boundary. Re-pinning it to D via a per-class scalar gauge on the eval-time readout inverse covariance (training untouched) should restore calibrated decision boundaries and lift terminal coverage without harming plasticity.
- created_utc: 2026-12-24T16:36:14Z  updated_utc: 2026-12-25T01:02:53Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `aec5e32e504e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `aec5e32e504e` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.2047
- deltas: `{"P0": {"d_A_inc": 0.46909523809523535, "d_A_last": 1.4399999999999977, "d_F_last": 1.7300000000000004}, "P3": {"d_A_inc": 0.9093623930678909, "d_A_last": 1.9399999999999995, "d_F_last": 0.7400000000000002}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.46909523809523535, "P0.d_A_last": 1.4399999999999977, "P0.d_F_last": 1.7300000000000004, "P3.d_A_inc": 0.9093623930678909, "P3.d_A_last": 1.9399999999999995, "P3.d_F_last": 0.7400000000000002}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `aec5e32e504e` | keep | 1.2047 | STAGE_PASSED | native Executor candidate implemented by structured agent |

