# Candidate C073

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous (open): boundary transport refit covariate-view consistency (clean va`  gate_policy: `v3_strict`
- parent: `C015` (C073)  parent_sha: `7dfec3241f23`
- branch: `ar/C073-10ep`  candidate_code_sha: `0139ce87b95e7436532dd2304e896f9d42917be1`
- hypothesis: H6-AR's stored class memory (means/covs/covs_raw, built by bicyc.Appr.create_distributions with the clean val/test transform of the task's training images) lives in the clean-view feature domain, but the deployed boundary transport A is refit at every boundary on (old_model -> model) feature pairs produced from the augmented train transform (RandomCrop + RandomHorizontalFlip + TrivialAugmentWide). The refit therefore solves a covariate-shifted regression: A is never trained on the clean manifold it is applied to, so every boundary composes an uncontrolled domain-offset error into the stored old-class state (P0: 5 LEBT-active boundaries, P3: 15), driving the C015 lineage's cross-task competition deficit (dtaw > 0, dgap < 0; thin cells P0 t5/t9, P3 t8/t13/t14/t19). Refitting the boundary adapter on the clean view of the same current-task training images (same objective, same dose, same anchors, same optimizer, same moment write) removes the covariate mismatch at its source; it is parameter-free, task/protocol agnostic, and leaves the backbone training path and readout untouched.
- created_utc: 2026-12-27T02:47:33Z  updated_utc: 2026-12-27T05:34:47Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `0139ce87b95e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `0139ce87b95e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.1933
- deltas: `{"P0": {"d_A_inc": 0.45139682539683434, "d_A_last": 1.4699999999999989, "d_F_last": 2.1899999999999995}, "P3": {"d_A_inc": 0.8181830021973227, "d_A_last": 1.2300000000000004, "d_F_last": 1.0}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.45139682539683434, "P0.d_A_last": 1.4699999999999989, "P0.d_F_last": 2.1899999999999995, "P3.d_A_inc": 0.8181830021973227, "P3.d_A_last": 1.2300000000000004, "P3.d_F_last": 1.0}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0139ce87b95e` | keep_or_complete | 1.1933 | ALGORITHM_GATE_FAILED | native Executor candidate |

