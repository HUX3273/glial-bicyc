# Candidate C104

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `affine_support_anchor`  gate_policy: `v3_strict`
- parent: `C074` (C104)  parent_sha: `3e2b536147e6`
- branch: `ar/C104-10ep`  candidate_code_sha: `71740bf94f3d3158ff7cf6966faf8355efded790`
- hypothesis: In H6-AR the retention objective (the KD anchor L_new2old, which pulls the unrouted feature tensor toward the frozen old model's coordinates) and the plasticity regularizer (the frozen anti-collapse loss_ac) act on different views of the shared tensor: the regularizer is computed on the APG-routed proxy view features_cls = P z, while the KD anchor moves the unrouted tensor z that the readout consumes. Because the APG operator suppresses the old-class directions in which the KD pull acts, the routed regularizer is structurally blind to the rank/scale collapse the KD objective induces in the unrouted tensor. Relocating the frozen anti-collapse functional to the unrouted feature tensor makes the regularizer see and limit that side effect at unchanged dose, without changing the CE channel, the KD anchor, the APG operator, the readout or any stored state.
- created_utc: None  updated_utc: 2026-12-28T22:39:55Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `71740bf94f3d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `71740bf94f3d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2810
- deltas: `{"P0": {"d_A_inc": 0.7624603174603237, "d_A_last": 1.9499999999999993, "d_F_last": 1.7799999999999994}, "P3": {"d_A_inc": 0.9635728325252373, "d_A_last": 1.7300000000000004, "d_F_last": 0.5}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7624603174603237, "P0.d_A_last": 1.9499999999999993, "P0.d_F_last": 1.7799999999999994, "P3.d_A_inc": 0.9635728325252373, "P3.d_A_last": 1.7300000000000004, "P3.d_F_last": 0.5}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `71740bf94f3d` | keep_or_complete | 1.2810 | ALGORITHM_GATE_FAILED | native Executor candidate |

