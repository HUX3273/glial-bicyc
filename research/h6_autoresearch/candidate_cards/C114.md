# Candidate C114

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `open_direction: training-side pooled-view statistic parity with the C101 PVQ rea`  gate_policy: `v3_strict`
- parent: `C074` (C114)  parent_sha: `3e2b536147e6`
- branch: `ar/C114-10ep`  candidate_code_sha: `af9d604fdabb68bf51831fd80f1ae8f2fe51ba72`
- hypothesis: C101 PVQ scores the canonical readout on the pooled two-view query statistic z_pool = 0.5 (f(x) + f(flip x)) and builds stored prototypes with the same pooled estimator, while the training path optimises only the single-view feature f(x) (CE, anti-collapse, new->old anchor, cycles) and evaluates the frozen old teacher on the unflipped view only. This estimator-coordinate mismatch is a training-side loss channel for new-task information entering the shared representation: the view-chord component is uncontrolled gradient noise and the anchor fixed point does not coincide with the stored pooled prototypes. Training on the pooled two-view statistic (z_new = 0.5(f(x)+f(flip x))) and on the pooled frozen teacher (z_old = 0.5(f_old(x)+f_old(flip x))) should lower view-noise variance in the acquisition and anchor gradients, make the representation flip-consistent by training, and align the anchor target with the stored memory, improving late-task immediate acquisition on top of the frozen C101 PVQ readout without touching losses, weights, masks, APG, transport or readout.
- created_utc: None  updated_utc: 2026-12-29T09:58:50Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `af9d604fdabb` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `af9d604fdabb` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.3014
- deltas: `{"P0": {"d_A_inc": 1.823777777777778, "d_A_last": 2.66, "d_F_last": 0.7799999999999994}, "P3": {"d_A_inc": 1.0743870249977086, "d_A_last": 1.040000000000001, "d_F_last": 0.4299999999999997}}`
- coverage: `{"P0": "8/10", "P3": "12/20"}`
- vector: `{"P0.d_A_inc": 1.823777777777778, "P0.d_A_last": 2.66, "P0.d_F_last": 0.7799999999999994, "P3.d_A_inc": 1.0743870249977086, "P3.d_A_last": 1.040000000000001, "P3.d_F_last": 0.4299999999999997}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 12/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `af9d604fdabb` | keep_or_complete | 1.3014 | ALGORITHM_GATE_FAILED | native Executor candidate |

