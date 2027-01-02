# Candidate C140

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `boundary transport optimisation: validation-gated boundary refit early stopping `  gate_policy: `v4_dual_channel`
- parent: `C120` (C140)  parent_sha: `98630fa47059`
- branch: `ar/C140-10ep`  candidate_code_sha: `6fee63b88c0202e0731d9bb79c1ad974e7a09511`
- hypothesis: The 200ep coverage failure of the C074/C122/C131 lineage is a newborn acquisition deficit that appears only at long budgets: the per-task diagonal delta is negative from the LEBT onset and deepens with hops (C137 P3 s0 t14..t19 -16.2/-15.8/-12.6/-22.4/-23.8/-20.2 pp) while the terminal row mean is conserved and old-task retention is strongly positive; at 10ep and 30ep the same candidates pass and C122's 30ep P3 diagonal shows no hop trend. Between 30ep and 200ep the boundary adapter refit budget grows 6.7x (nepochs // 2 = 5/15/100 epochs at 10/30/200ep) while the pair data do not, and the refit is fitted on the newborn support only and then applied to all stored old-class Gaussians. Hypothesis C140: at 200ep the boundary refit overfits the newborn training pairs; an interpolating transport map has uncontrolled off-support behaviour and drags old prototypes toward the newborn region (C074 200ep: newborn->old capture 13.4% -> 50.2%). Monitoring the deployed map's pair MSE on the task's own held-out validation split and stopping the refit at the best held-out epoch when a generalisation gap is observed yields a smoother map and better placed old prototypes, while short budgets (no gap, and the rule cannot fire on the 10ep budget) stay bit-identical to the parent.
- created_utc: None  updated_utc: 2027-01-02T00:37:21Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6fee63b88c02` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6fee63b88c02` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4700000000000006}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4700000000000006, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6fee63b88c02` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6fee63b88c02` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.7885
- deltas: `{"P0": {"d_A_inc": 1.0931507936507927, "d_A_last": 1.509999999999998, "d_F_last": 0.3499999999999961}, "P3": {"d_A_inc": 0.8376763519847898, "d_A_last": 1.3099999999999987, "d_F_last": -0.3699999999999992}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.0931507936507856, "P0.d_A_last": 1.509999999999998, "P0.d_F_last": 0.3499999999999961, "P3.d_A_inc": 0.8376763519847898, "P3.d_A_last": 1.3099999999999987, "P3.d_F_last": -0.3699999999999992}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6fee63b88c02` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `6fee63b88c02` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6fee63b88c02` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `6fee63b88c02` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2705
- deltas: `{"P0": {"d_A_inc": 1.2056805555555528, "d_A_last": 1.1950000000000038, "d_F_last": 1.0199999999999978}, "P3": {"d_A_inc": 0.5823398931434873, "d_A_last": 0.11000000000000298, "d_F_last": 3.51}}`
- coverage: `{"P0": "7/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.2056805555555528, "P0.d_A_last": 1.1950000000000038, "P0.d_F_last": 1.0199999999999978, "P3.d_A_inc": 0.5823398931434873, "P3.d_A_last": 0.11000000000000298, "P3.d_F_last": 3.51}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.2056805555555528, "d_A_last": 1.1950000000000038, "d_F_last": 1.0199999999999978}, "P3": {"d_A_inc": 0.5823398931434873, "d_A_last": 0.11000000000000298, "d_F_last": 3.51}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6fee63b88c02` | keep | 1.5869 | STAGE_PASSED | native Executor candidate implemented by structured agent |

