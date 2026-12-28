# Candidate C087

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual research MR-20261227T235453Z-24fece: acquisition-reserved APG (AR-APG)`  gate_policy: `v3_strict`
- parent: `C074` (C087)  parent_sha: `3e2b536147e6`
- branch: `ar/C087-10ep`  candidate_code_sha: `17520ad753080ede99f11604fa6e367a0e6df60c`
- hypothesis: H6-AR's long-horizon immediate acquisition deficit on later tasks is caused in part by APG's old-class protection operator P attenuating the current task's own discriminative directions on the CE feature-gradient channel. P = 0.975 I + 0.025 P_apg - 0.375 g Q_old diag(pold_w) Q_old^T acts on CE+AC only (KD uses an identity view) and C076's 200ep feature-gradient hook measured ~85% CE retention vs 100% KD retention and a CE/KD ratio falling to ~0.86 after APG while the operator spectrum stayed stable (trace ~59/64, min eig ~0.60). Reserving the current task's generalized-Fisher discriminative subspace U_t (rank <= C-1, estimated online from current-task S_B and S_W only) inside P via P_acq = U_t U_t^T + Q_t P Q_t (Q_t = I - U_t U_t^T) restores identity on span(U_t) while keeping the parent old-class protection on the orthogonal complement, improving immediate acquisition without globally weakening protection, changing KD, LEBT transport, Gaussian state, readout or hyper-parameters.
- created_utc: 2026-12-28T01:55:13Z  updated_utc: 2026-12-28T04:28:02Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `17520ad75308` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `17520ad75308` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2271
- deltas: `{"P0": {"d_A_inc": 0.7338809523809573, "d_A_last": 1.7899999999999991, "d_F_last": 1.6499999999999986}, "P3": {"d_A_inc": 0.9489495646682151, "d_A_last": 1.7100000000000009, "d_F_last": 0.5299999999999994}}`
- coverage: `{"P0": "7/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.7338809523809573, "P0.d_A_last": 1.7899999999999991, "P0.d_F_last": 1.6499999999999986, "P3.d_A_inc": 0.9489495646682151, "P3.d_A_last": 1.7100000000000009, "P3.d_F_last": 0.5299999999999994}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `17520ad75308` | keep_or_complete | 1.2271 | ALGORITHM_GATE_FAILED | native Executor candidate |

