# Candidate C018

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `apg_long_horizon`  gate_policy: `v3_strict`
- parent: `C015` (C018)  parent_sha: `7dfec3241f23`
- branch: `ar/C018-10ep`  candidate_code_sha: `e98efa7382d425c3d121eb1e4cea17ce88f2997a`
- hypothesis: APG's event covariance K is a persistent sufficient statistic in feature coordinates: during a task it follows K_now = rho^n K_start + K_new, where K_start was formed in the previous task's feature frame and K_new is already in the current frame. At task boundaries the existing H6 code transports stored old-class Gaussians through the A-map but never transports K, so the decayed old component rho^n K_start remains in stale frame coordinates. On long chains this mixes frames inside APG's spectral suppression and free-gain complement, causing the operator to suppress/free directions misaligned with the current readout geometry. Transporting only the decayed old component through the local Jacobian of the actual A-map used at the boundary, K_aligned = K_new + J (rho^n K_start) J^T, and refreshing APG's operator once before the next task should restore coordinate consistency of APG exposure and recover C015's 30ep terminal coverage while preserving its 10ep v3_strict pass.
- created_utc: 2026-12-23T14:08:44Z  updated_utc: 2026-12-23T15:20:55Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e98efa7382d4` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e98efa7382d4` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1361
- deltas: `{"P0": {"d_A_inc": 0.4640952380952399, "d_A_last": 1.3900000000000006, "d_F_last": 1.6799999999999997}, "P3": {"d_A_inc": 0.8923788333269762, "d_A_last": 1.7100000000000009, "d_F_last": 0.6799999999999997}}`
- coverage: `{"P0": "7/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.4640952380952399, "P0.d_A_last": 1.3900000000000006, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 0.8923788333269762, "P3.d_A_last": 1.7100000000000009, "P3.d_F_last": 0.6799999999999997}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `e98efa7382d4` | keep_or_complete | 1.1361 | ALGORITHM_GATE_FAILED | native Executor candidate |

