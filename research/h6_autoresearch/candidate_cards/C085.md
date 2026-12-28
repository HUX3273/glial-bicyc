# Candidate C085

- status: `stage30_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: gauge-balanced LEBT/APG sufficient statistics (compliant resubmissio`  gate_policy: `v3_strict`
- parent: `C074` (C085)  parent_sha: `3e2b536147e6`
- branch: `ar/C085-10ep`  candidate_code_sha: `8e773461b9a73fc1d46ac5b50dfd94d581be817e`
- hypothesis: Boundary transport re-estimates each stored old-class covariance from the mapped QMC cloud at every hop, so the covariance trace follows the local Jacobian of A_g (~1.09-1.10x per LEBT hop) and a class born at task s reaches task t with a covariance gauge ~1.1^(t-s) (up to ~4x at t=15 on P3). The readout is gauge-free (norm_cov normalises each class by its own diagonal), but the ACTIVE cross-class covariance averages of the LEBT/APG state are not: the slow-Ca mean covariance Sig = mean_c covs_raw_c (which drives C_slow, the consolidation/overlap profiles and hence M_A, M_D, P_A, P_D, W_cyc) and the within-class term w_j = mean_c q_j^T Sigma_c q_j of the APG support confidence (which drives pold_w and the free-gain channel). Weighting by the un-normalised traces lets the oldest classes dominate these averages as boundaries accumulate. Replacing each class covariance by its unit-mean-diagonal shape Sigma~_c = Sigma_c/(tr(Sigma_c)/S) inside those two averages removes the age bias without any new parameter, leaving stored state, masks' definitions, losses and readout untouched. This is the compliant resubmission of the C082 GBLS hypothesis, whose 10ep canonical metrics satisfied the strict gate but whose evidence block failed the schema guard; the Controller memory marks GBLS as explicitly NOT falsified.
- created_utc: 2026-12-27T17:56:31Z  updated_utc: 2026-12-28T00:55:51Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8e773461b9a7` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8e773461b9a7` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.1738
- deltas: `{"P0": {"d_A_inc": 0.7363730158730206, "d_A_last": 1.7799999999999976, "d_F_last": 1.6799999999999997}, "P3": {"d_A_inc": 0.8961924472156717, "d_A_last": 1.5099999999999998, "d_F_last": 0.4399999999999995}}`
- coverage: `{"P0": "8/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.7363730158730206, "P0.d_A_last": 1.7799999999999976, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 0.8961924472156717, "P3.d_A_last": 1.5099999999999998, "P3.d_F_last": 0.4399999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `8e773461b9a7` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `8e773461b9a7` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.9892
- deltas: `{"P0": {"d_A_inc": 1.1836468253968206, "d_A_last": 1.1499999999999986, "d_F_last": -0.33000000000000185}, "P3": {"d_A_inc": 1.2017636076513725, "d_A_last": 2.289999999999999, "d_F_last": 0.4399999999999995}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 1.1836468253968135, "P0.d_A_last": 1.1499999999999986, "P0.d_F_last": -0.33000000000000185, "P3.d_A_inc": 1.2017636076513725, "P3.d_A_last": 2.289999999999999, "P3.d_F_last": 0.4399999999999995}`

## Failure reason
30ep confirmation gate failed: {"P0": {"d_A_inc": 1.1836468253968206, "d_A_last": 1.1499999999999986, "d_F_last": -0.33000000000000185}, "P3": {"d_A_inc": 1.2017636076513725, "d_A_last": 2.289999999999999, "d_F_last": 0.4399999999999995}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `8e773461b9a7` | keep | 1.1738 | STAGE_PASSED | native Executor candidate implemented by structured agent |

