# Candidate C019

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction`  gate_policy: `v3_strict`
- parent: `C015` (C019)  parent_sha: `7dfec3241f23`
- branch: `ar/C019-10ep`  candidate_code_sha: `77ecf575e83b3a62577eb897299c5866f43bf2cb`
- hypothesis: Repeated nonlinear QMC pushforward of old-class Gaussians through the current-task-fitted MLP adapter A_g distorts the within-class covariance shape; C015 30ep raw within-class trace grows 273.6->605.2 on P0 and 325.8->1984.6 on P3 while between-class scatter stays flat, halving old SNR. Because the per-class normalised Mahalanobis readout is invariant to scalar covariance scale, the harmful readout-visible degree of freedom is anisotropic covariance shape. Transporting each old-class covariance with the paired-data ridge-affine boundary map W fitted on the same current-task pairs, Sigma' = W Sigma W^T, while keeping the nonlinear QMC/A_g mean pushforward, bounds extrapolation distortion and preserves old-class covariance shape up to the global linear change of frame across boundaries, which should recover long-horizon terminal coverage and forgetting while preserving C015's 10ep pass.
- created_utc: 2026-12-23T15:21:30Z  updated_utc: 2026-12-23T16:34:16Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `77ecf575e83b` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `77ecf575e83b` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -5.8323
- deltas: `{"P0": {"d_A_inc": -0.6755555555555475, "d_A_last": -0.25, "d_F_last": -9.479999999999999}, "P3": {"d_A_inc": -1.3681842293413524, "d_A_last": -1.75, "d_F_last": -21.47}}`
- coverage: `{"P0": "4/10", "P3": "4/20"}`
- vector: `{"P0.d_A_inc": -0.6755555555555475, "P0.d_A_last": -0.25, "P0.d_F_last": -9.479999999999999, "P3.d_A_inc": -1.3681842293413524, "P3.d_A_last": -1.75, "P3.d_F_last": -21.47}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-0.6756); P0.d_A_last not > 0 (-0.2500); P0.d_F_last not > 0 (-9.4800); P3.d_A_inc not > 0 (-1.3682); P3.d_A_last not > 0 (-1.7500)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `77ecf575e83b` | keep_or_complete | -5.8323 | ALGORITHM_GATE_FAILED | native Executor candidate |

