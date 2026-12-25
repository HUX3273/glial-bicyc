# Candidate C045

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Training-path feature-gradient geometry: bypass-detached spectral new-to-old dis`  gate_policy: `v3_strict`
- parent: `C015` (C045)  parent_sha: `7dfec3241f23`
- branch: `ar/C045-10ep`  candidate_code_sha: `c5e63369d135c5cd19f61a1c208b30d7c2d741d3`
- hypothesis: In the routed new-to-old LEBT distillation target L_new2old = MSE(D_g(z_new), z_old), the non-parametric identity-bypass term (I - P_D) of the LEBTSpectralTransport Jacobian injects a direct Euclidean pull of current-task backbone features z_new toward the frozen old_model features z_old on the same current-task inputs, outside high-mask modes and independently of the learned distiller map. This hardwired cross-frame regression suppresses backbone feature deformation for new classes and produces the observed newest-task acquisition deficits (P0 t9 and P3 t19 with forgetting=0 but terminal deltas -2.0/-2.6) and thin-task tail losses that all children of C015 failed coverage on (P0 7/10, P3 15/20) despite six positive aggregate deltas. Detaching the residual bypass of D_g while keeping forward loss values, distiller-parameter gradients and all other losses bit-identical removes exactly this non-parametric feature-gradient component and leaves features free to deform wherever the learned map D does not constrain them, improving terminal per-task coverage on both protocols without touching state, transport or readout.
- created_utc: 2026-12-25T18:41:01Z  updated_utc: 2026-12-25T20:06:58Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `c5e63369d135` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `c5e63369d135` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8237
- deltas: `{"P0": {"d_A_inc": 0.5261865079365116, "d_A_last": 1.6999999999999993, "d_F_last": 1.1400000000000006}, "P3": {"d_A_inc": 0.9559718032225781, "d_A_last": 1.6199999999999992, "d_F_last": -1.0}}`
- coverage: `{"P0": "9/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.5261865079365116, "P0.d_A_last": 1.6999999999999993, "P0.d_F_last": 1.1400000000000006, "P3.d_A_inc": 0.9559718032225781, "P3.d_A_last": 1.6199999999999992, "P3.d_F_last": -1.0}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-1.0000); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `c5e63369d135` | keep_or_complete | 0.8237 | ALGORITHM_GATE_FAILED | native Executor candidate |

