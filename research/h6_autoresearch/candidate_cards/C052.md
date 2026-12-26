# Candidate C052

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous: within-task frame tracking of the old-class protection subspace (ort`  gate_policy: `v3_strict`
- parent: `C015` (C052)  parent_sha: `7dfec3241f23`
- branch: `ar/C052-10ep`  candidate_code_sha: `05d40a109505445a4cbf9453f2c12773b69516af`
- hypothesis: During a routed task the dominant component of the APG plastic-channel operator is the old-class projector whose basis Q is built from the stored old-class prototypes in the previous (old_model) feature frame, while the CE feature gradient it preconditions lives in the moving live frame; rotating Q into the live frame by the orthogonal Procrustes rotation R = U V^T of the paired (old_model, live) minibatch features (Q_live = R^T Q) keeps the protection aligned with the old-class directions the live backbone actually uses, improving LEBT-era acquisition and retention without changing projector rank, weights or strength.
- created_utc: None  updated_utc: 2026-12-26T01:51:07Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `05d40a109505` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `05d40a109505` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1893
- deltas: `{"P0": {"d_A_inc": 0.4527103174603191, "d_A_last": 1.3699999999999974, "d_F_last": 1.75}, "P3": {"d_A_inc": 0.8931549699440566, "d_A_last": 1.9100000000000001, "d_F_last": 0.7599999999999998}}`
- coverage: `{"P0": "6/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.4527103174603191, "P0.d_A_last": 1.3699999999999974, "P0.d_F_last": 1.75, "P3.d_A_inc": 0.8931549699440566, "P3.d_A_last": 1.9100000000000001, "P3.d_F_last": 0.7599999999999998}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `05d40a109505` | keep_or_complete | 1.1893 | ALGORITHM_GATE_FAILED | native Executor candidate |

