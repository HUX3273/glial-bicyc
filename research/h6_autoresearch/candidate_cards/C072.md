# Candidate C072

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open direction): readout coordinate centring (prototype-centroid cos`  gate_policy: `v3_strict`
- parent: `C015` (C072)  parent_sha: `7dfec3241f23`
- branch: `ar/C072-10ep`  candidate_code_sha: `d7d403bd03bb68b5027f1f502379e749b00e293b`
- hypothesis: The canonical H6-AR readout (bicyc.Appr.eval) compares L2-normalised query features u = z/||z|| with L2-normalised stored prototypes m_c = mu_c/||mu_c|| through the near-identity correlation metric P_c = C_c^{-1}. L2 normalisation removes radial scale but is NOT translation invariant: if the stored prototypes share a common mean direction (a feature cone), all pairwise prototype cosines are high, the angular contrast between classes is compressed and the cross-task decision margins that decide the thin cells (P0 t5/t9, P3 t8/t13/t14/t19; dgap < 0 with dtaw > 0) shrink. Centring the readout coordinates on the stored-prototype centroid c_t = mean_c mu_c -- subtracting c_t from both the query feature and the stored means before L2 normalisation, with the same P_c -- makes the readout invariant to an arbitrary additive origin (indeed affine-equivariant: x -> a x + delta with a > 0 leaves centred directions unchanged), is parameter-free and task/protocol agnostic, leaves training, prototypes, transport, covariances and the metric P_c untouched, and strictly generalises the parent (zero centroid -> identical decisions).
- created_utc: None  updated_utc: 2026-12-27T02:42:27Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `d7d403bd03bb` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `d7d403bd03bb` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.5367
- deltas: `{"P0": {"d_A_inc": 0.4676349206349286, "d_A_last": 1.0199999999999996, "d_F_last": -0.1999999999999993}, "P3": {"d_A_inc": 1.162292355735083, "d_A_last": 1.6799999999999997, "d_F_last": -0.9100000000000001}}`
- coverage: `{"P0": "7/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.4676349206349286, "P0.d_A_last": 1.0199999999999996, "P0.d_F_last": -0.1999999999999993, "P3.d_A_inc": 1.162292355735083, "P3.d_A_last": 1.6799999999999997, "P3.d_F_last": -0.9100000000000001}`

## Failure reason
10ep screening gate failed: P0.d_F_last not > 0 (-0.2000); P3.d_F_last not > 0 (-0.9100); coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `d7d403bd03bb` | keep_or_complete | 0.5367 | ALGORITHM_GATE_FAILED | native Executor candidate |

