# Candidate C053

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous: readout-aligned radial-equalized acquisition head (RAH, cosine class`  gate_policy: `v3_strict`
- parent: `C015` (C053)  parent_sha: `7dfec3241f23`
- branch: `ar/C053-10ep`  candidate_code_sha: `3d290c178ebc139c8bd33679a624d6ac17dafdfc`
- hypothesis: The canonical BiCyC readout compares L2-normalised features with L2-normalised prototypes under a normalised Mahalanobis metric, while the acquisition criterion feeds raw features into an affine head W f + b. Cross-entropy on raw features can separate classes through per-sample radial scale (feature norm) that the readout discards, and it rewards unbounded norm growth that inflates the quadratic new->old anchor (lambda_bi=2.95) as feature second moment grows 3.4x over T10 and 6x over T20. Equalising every training feature to the batch mean norm, f~_i = f_i * r_bar / ||f_i||, turns the head into a cosine classifier with the data-determined temperature r_bar: CE shapes only the angular geometry the readout consumes, the per-sample radial CE gradient is replaced by one batch-shared scale mode, and the anchor's relative dose stays closer to constant across task position and protocol, lifting the LEBT-era newest-task acquisition deficit without touching any retention term.
- created_utc: 2026-12-26T02:45:35Z  updated_utc: 2026-12-26T03:51:49Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `3d290c178ebc` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `3d290c178ebc` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1013
- deltas: `{"P0": {"d_A_inc": 0.45313492063492333, "d_A_last": 1.379999999999999, "d_F_last": 1.75}, "P3": {"d_A_inc": 0.9348908977159773, "d_A_last": 1.6099999999999994, "d_F_last": 0.47999999999999865}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.45313492063492333, "P0.d_A_last": 1.379999999999999, "P0.d_F_last": 1.75, "P3.d_A_inc": 0.9348908977159773, "P3.d_A_last": 1.6099999999999994, "P3.d_F_last": 0.47999999999999865}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `3d290c178ebc` | keep_or_complete | 1.1013 | ALGORITHM_GATE_FAILED | native Executor candidate |

