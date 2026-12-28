# Candidate C100

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `independent hypothesis B: moment-sufficient KD anchor (Bures-Wasserstein batch-G`  gate_policy: `v3_strict`
- parent: `C074` (C100)  parent_sha: `3e2b536147e6`
- branch: `ar/C100-10ep`  candidate_code_sha: `dba21753357e6c5d1c9dc970b527bfce083a8097`
- hypothesis: H6-AR's only backbone-reaching KD term L_new2old = mean_b||D_g(z_new_b)-z_old_b||^2 is an instance-wise paired MSE; expanding it gives ||mu_new-mu_old||^2 + tr(Sigma_new)+tr(Sigma_old) - 2 tr(Cov(D_g(z_new),z_old)), where the cross-covariance term depends on arbitrary sample pairing and on instance-level idiosyncrasies of an out-of-domain teacher response. H6's class memory (one Gaussian mean/covariance per class), boundary QMC transport and canonical quadratic readout use only first and second moments. Replacing the paired MSE anchor by the permutation-invariant squared Bures-Wasserstein distance between the two batch empirical Gaussians (mean+cov, divided by S to match MSE units, degree-2 gauge-homogeneous) removes the non-memory pairing excess (>=0 by optimal coupling) and preserves batch mean/covariance geometry: it should free backbone capacity for current-task acquisition (I on P3 t14/t19, P0 t9) while protecting the Gaussian decision geometry behind relative retention (R on P3 t8/t13) without touching lambda_bi, other losses, masks, transport, readout, optimizer or clip. This is an independent hypothesis from the CE/KD directional-conflict mechanism (C099): it acts on the statistical functional of the anchor gradient field, not on vector cancellation between objectives.
- created_utc: None  updated_utc: 2026-12-28T18:00:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `dba21753357e` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `dba21753357e` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -0.3033
- deltas: `{"P0": {"d_A_inc": 0.541146825396833, "d_A_last": 1.0199999999999996, "d_F_last": 0.9800000000000004}, "P3": {"d_A_inc": -0.6610331013585622, "d_A_last": -1.4500000000000002, "d_F_last": -2.25}}`
- coverage: `{"P0": "6/10", "P3": "8/20"}`
- vector: `{"P0.d_A_inc": 0.541146825396833, "P0.d_A_last": 1.0199999999999996, "P0.d_F_last": 0.9800000000000004, "P3.d_A_inc": -0.6610331013585622, "P3.d_A_last": -1.4500000000000002, "P3.d_F_last": -2.25}`

## Failure reason
10ep screening gate failed: P3.d_A_inc not > 0 (-0.6610); P3.d_A_last not > 0 (-1.4500); P3.d_F_last not > 0 (-2.2500); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 8/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `dba21753357e` | keep_or_complete | -0.3033 | ALGORITHM_GATE_FAILED | native Executor candidate |

