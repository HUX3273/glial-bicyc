# Candidate C069

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open direction): boundary transport-write centroid gauge`  gate_policy: `v3_strict`
- parent: `C015` (C069)  parent_sha: `7dfec3241f23`
- branch: `ar/C069-10ep`  candidate_code_sha: `891605f7965fcdbdd46ae5fb3617bf9a62e1fee2`
- hypothesis: A significant part of the persistent cross-task competition deficit of the C015 lineage (negative dgap change vs B0 on the thin cells P0 t5/t9, P3 t8/t13/t14/t19 while within-task dtaw is strongly positive, plus the 30ep early-task erosion) is caused by a systematic per-boundary translation discrepancy between the deployed boundary transport map A_g and its own ridge-affine drift teacher T_aff evaluated on the stored old-class centres; the discrepancy is applied to every transported prototype and compounds additively over hops. Subtracting the measured mean discrepancy delta from every transported class mean at the boundary state write (pure translation gauge fix; refit map, losses, masks, covariance write and readout untouched) removes the linear-in-hops component of the transport drift and should lift the thin cross-task cells without the coverage collapse of dose/anchor interventions.
- created_utc: 2026-12-26T23:16:58Z  updated_utc: 2026-12-27T00:47:06Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `891605f7965f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `891605f7965f` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -2.0568
- deltas: `{"P0": {"d_A_inc": 0.29574603174603453, "d_A_last": 0.9199999999999982, "d_F_last": -1.9800000000000004}, "P3": {"d_A_inc": -0.30663702607162335, "d_A_last": -0.20000000000000018, "d_F_last": -11.070000000000002}}`
- coverage: `{"P0": "5/10", "P3": "6/20"}`
- vector: `{"P0.d_A_inc": 0.29574603174603453, "P0.d_A_last": 0.9199999999999982, "P0.d_F_last": -1.9800000000000004, "P3.d_A_inc": -0.30663702607162335, "P3.d_A_last": -0.20000000000000018, "P3.d_F_last": -11.070000000000002}`

## Failure reason
10ep screening gate failed: P0.d_F_last not > 0 (-1.9800); P3.d_A_inc not > 0 (-0.3066); P3.d_A_last not > 0 (-0.2000); P3.d_F_last not > 0 (-11.0700); coverage P0 seed0 5/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `891605f7965f` | keep_or_complete | -2.0568 | ALGORITHM_GATE_FAILED | native Executor candidate |

