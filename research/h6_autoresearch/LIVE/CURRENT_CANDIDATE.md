# Candidate C094

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: retention-side memory-referenced angular anchor (MRAA) answering the`  gate_policy: `v3_strict`
- parent: `C074` (C094)  parent_sha: `3e2b536147e6`
- branch: `ar/C094-10ep`  candidate_code_sha: `f8a563fabb51919a4aec17421d7b8c1c7b3e5912`
- hypothesis: Retention of an acquired task's advantage in H6-AR is governed by how the shared feature map's angular relation to the stored old-class memory evolves on new-task data. The canonical readout is cosine-to-prototypes (precision matrices are ridge-dominated and close to identity), but the parent's only training-time stability anchor on the shared feature tensor is a coordinate MSE through a freshly re-initialised distiller that never references the stored old-class means. A two-sided memory-referenced angular anchor - matching the new model's cosine profile to all stored old-class means against the pre-task (old-model) profile on the current batch, with detached targets and unit weight - preserves the readout-relevant relation to stored memory during later training, reducing relative retention collapse of acquired tasks (t13/t8, F_last) without the coordinate pinning that blocks acquisition.
- created_utc: None  updated_utc: 2026-12-28T13:15:05Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `f8a563fabb51` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `f8a563fabb51` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2461
- deltas: `{"P0": {"d_A_inc": 0.7560992063492158, "d_A_last": 1.8599999999999994, "d_F_last": 1.7499999999999982}, "P3": {"d_A_inc": 0.9406738620426651, "d_A_last": 1.58, "d_F_last": 0.5899999999999963}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7560992063492158, "P0.d_A_last": 1.8599999999999994, "P0.d_F_last": 1.7499999999999982, "P3.d_A_inc": 0.9406738620426651, "P3.d_A_last": 1.58, "P3.d_F_last": 0.5899999999999963}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `f8a563fabb51` | keep_or_complete | 1.2461 | ALGORITHM_GATE_FAILED | native Executor candidate |

