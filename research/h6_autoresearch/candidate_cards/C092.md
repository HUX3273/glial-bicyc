# Candidate C092

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: readout-geometry old-prototype competition margin (CMG)`  gate_policy: `v3_strict`
- parent: `C074` (C092)  parent_sha: `3e2b536147e6`
- branch: `ar/C092-10ep`  candidate_code_sha: `0ebde93260a2868c885c633983e1916d2ac64b02`
- hypothesis: C074's thin-cell terminal losses (P0 t5/t9; P3 t8/t13/t14/t19) are cross-task absorption: the candidate's within-task accuracy (acc_taw) is at or above B0 on nearly every cell (P3 t19 +12.0, t8 +13.6, t14 +2.6, t13 0.0; P0 t9 0.0), yet stored old-class prototypes win the full argmin on those queries by up to +15.0pp more than B0. During LEBT-active training the only terms touching the current-task feature tensor are the APG-routed CE/AC channel and the new->old KD anchor, which on the plastic modes of P_D degenerates into a raw coordinate pin toward the previous frame; nothing asks a current-task feature to be closer to its own class centroid than to the nearest stored old prototype in the readout's own metric. Adding a one-sided hinge relu(d_own - d_old_min) on the raw feature tensor, evaluated with the exact canonical readout geometry (normalized features and means, covs_inverted precisions, detached running class centroid under the mean old precision), penalises exactly the samples the old prototypes would steal and should reduce absorption at learning time, lifting the thin terminal cells without touching masks, transport, anchor or readout.
- created_utc: None  updated_utc: 2026-12-28T11:05:51Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `0ebde93260a2` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `0ebde93260a2` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0874
- deltas: `{"P0": {"d_A_inc": 0.7427658730158839, "d_A_last": 1.7099999999999973, "d_F_last": 1.3099999999999987}, "P3": {"d_A_inc": 0.9418194981832748, "d_A_last": 1.5500000000000007, "d_F_last": 0.2699999999999996}}`
- coverage: `{"P0": "8/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.7427658730158839, "P0.d_A_last": 1.7099999999999973, "P0.d_F_last": 1.3099999999999987, "P3.d_A_inc": 0.9418194981832748, "P3.d_A_last": 1.5500000000000007, "P3.d_F_last": 0.2699999999999996}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0ebde93260a2` | keep_or_complete | 1.0874 | ALGORITHM_GATE_FAILED | native Executor candidate |

