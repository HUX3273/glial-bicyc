# Candidate C060

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Autonomous (cross-task prototype interference from view-mismatched birth suffici`  gate_policy: `v3_strict`
- parent: `C015` (C060)  parent_sha: `7dfec3241f23`
- branch: `ar/C060-10ep`  candidate_code_sha: `76967ced9bb56a8edecc406db883d3cac46c3323`
- hypothesis: H6 initializes newborn class prototypes by pooling unflipped features f(x) (preprocessed with the deterministic test transform val_loader.dataset.transform) together with horizontally flipped features f(flip(x)) into a single 2n-row sample before computing mean and torch.cov, whereas canonical OfficialAppr.eval classifies only single-view unflipped test features. By the exact two-group ANOVA/Bessel identity, pooled moments equal mu_pool = (mu0+mu1)/2 and cov_pool = [2(n-1)/(2n-1)]*cov_within + [n/(2(2n-1))]*d*d^T (d = mu0 - mu1): they carry a half-view-shift prototype direction bias and a rank-1 phantom variance direction along view discrepancy that unflipped test features do not exhibit, perturbing correlation precision P_c in a cohort-dependent way and increasing cross-task interference (dgap < 0). Replacing H6-AR's newborn moment estimator at birth with the unflipped mean mu* = mean(F0) and the average within-view covariance cov* = 0.5*(Cov(F0)+Cov(F1)) (keeping shrink_cov, covs_raw append, QMC transport, training losses, LEBT/APG masks and readout code unchanged) aligns newborn prototype centers and precision ellipsoids with the evaluated feature distribution, reduces cross-task interference while preserving within-task separability, and improves terminal coverage on both P0 and P3 under one shared configuration.
- created_utc: None  updated_utc: 2026-12-26T11:42:40Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `76967ced9bb5` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `76967ced9bb5` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0162
- deltas: `{"P0": {"d_A_inc": 0.422373015873017, "d_A_last": 1.3699999999999974, "d_F_last": 1.7400000000000002}, "P3": {"d_A_inc": 0.8549421557974242, "d_A_last": 1.4900000000000002, "d_F_last": 0.21999999999999886}}`
- coverage: `{"P0": "7/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.422373015873017, "P0.d_A_last": 1.3699999999999974, "P0.d_F_last": 1.7400000000000002, "P3.d_A_inc": 0.8549421557974242, "P3.d_A_last": 1.4900000000000002, "P3.d_F_last": 0.21999999999999886}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `76967ced9bb5` | keep_or_complete | 1.0162 | ALGORITHM_GATE_FAILED | native Executor candidate |

