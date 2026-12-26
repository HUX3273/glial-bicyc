# Candidate C064

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (stability-plasticity temporal allocation audit); assigned direction_`  gate_policy: `v3_strict`
- parent: `C015` (C064)  parent_sha: `7dfec3241f23`
- branch: `ar/C064-10ep`  candidate_code_sha: `8a7d44ee8efddfcb657e25663abad41c904ec1bd`
- hypothesis: H6-AR's LEBT-era acquisition (peak) deficit is a within-task temporal allocation problem: the routed bidirectional distillation anchor is applied at constant relative strength from the first optimizer step of each task, when the backbone still equals old_model, the distiller/adapter MLPs are freshly random, and the learning rate is at its largest. The KD feature gradient therefore competes with the new-task CE gradient exactly during the high-LR acquisition phase, producing negative peak (diag) deltas on LEBT-era tasks (C051 30ep P0 t5..t9 all negative; newest tasks P0 t9 -2.0 and P3 t19 -2.6 at 10ep have no forgetting component). Scaling the whole routed KD term by a parameter-free linear epoch ramp m(e) = 0.5 + 0.5*e/(N-1) (half strength at epoch 0, full strength at the final epoch) separates acquisition (early, low anchor weight) from consolidation (late, full anchor weight) in time rather than space, leaves the end-of-task consolidated state identical to the parent, and is protocol-generic because it is defined on the epoch fraction.
- created_utc: None  updated_utc: 2026-12-26T15:02:51Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8a7d44ee8efd` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8a7d44ee8efd` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1056
- deltas: `{"P0": {"d_A_inc": 0.43095238095238386, "d_A_last": 1.379999999999999, "d_F_last": 1.67}, "P3": {"d_A_inc": 0.8625726729840508, "d_A_last": 1.6999999999999993, "d_F_last": 0.5899999999999999}}`
- coverage: `{"P0": "6/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.43095238095238386, "P0.d_A_last": 1.379999999999999, "P0.d_F_last": 1.67, "P3.d_A_inc": 0.8625726729840508, "P3.d_A_last": 1.6999999999999993, "P3.d_F_last": 0.5899999999999999}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8a7d44ee8efd` | keep_or_complete | 1.1056 | ALGORITHM_GATE_FAILED | native Executor candidate |

