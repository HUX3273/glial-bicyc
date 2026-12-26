# Candidate C063

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (stability-channel audit); assigned direction_id=E clue (APG long-hor`  gate_policy: `v3_strict`
- parent: `C015` (C063)  parent_sha: `7dfec3241f23`
- branch: `ar/C063-10ep`  candidate_code_sha: `25ec89a9a704e3b3f77e9a18cecd8b865737e5f3`
- hypothesis: H6-AR has no parameter-space stability channel: every stability mechanism (routed bidirectional distillation anchor, LEBT spectral gates P_A/P_D, APG old-class projector, QMC-GC Gaussian transport) lives in feature/state space, so the backbone's per-task weight displacement is unconstrained and grows with the number of optimizer steps per task (190 at 10ep vs 570 at 30ep). Because each boundary transport map A_g is fitted on current-task paired features and must extrapolate to the stored old-class Gaussian support, compounding backbone drift increases off-support transport error at every hop and is the driver of the 30ep coverage collapse. A self-calibrated quadratic anchor on backbone parameters whose reference radius is the observed relative drift of the immediately preceding task (L_DRA = rho/2 * ||theta - theta^(t)||^2 / d_t, d_t = r_t ||theta^(t)||, rho = 0.5) bounds the drift-growth ratio without any absolute radius, task index or protocol constant, reducing per-boundary frame change and transport extrapolation error while keeping sub-reference drift cheap.
- created_utc: 2026-12-26T13:33:11Z  updated_utc: 2026-12-26T14:57:44Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `25ec89a9a704` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `25ec89a9a704` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0814
- deltas: `{"P0": {"d_A_inc": 0.44653174603174506, "d_A_last": 1.3599999999999994, "d_F_last": 1.6899999999999995}, "P3": {"d_A_inc": 0.8918674006162384, "d_A_last": 1.6600000000000001, "d_F_last": 0.4399999999999995}}`
- coverage: `{"P0": "6/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.44653174603174506, "P0.d_A_last": 1.3599999999999994, "P0.d_F_last": 1.6899999999999995, "P3.d_A_inc": 0.8918674006162384, "P3.d_A_last": 1.6600000000000001, "P3.d_F_last": 0.4399999999999995}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `25ec89a9a704` | keep_or_complete | 1.0814 | ALGORITHM_GATE_FAILED | native Executor candidate |

