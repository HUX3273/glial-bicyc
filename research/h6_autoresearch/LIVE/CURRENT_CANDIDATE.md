# Candidate C055

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `autonomous: backbone anti-collapse spectrum geometry (unit-sphere spectral isotr`  gate_policy: `v3_strict`
- parent: `C015` (C055)  parent_sha: `7dfec3241f23`
- branch: `ar/C055-10ep`  candidate_code_sha: `10c5dc0b95cd76346fff1963a0f6f15f02df00a2`
- hypothesis: Backbone anti-collapse in H6-AR (alpha*loss_ac(features_cls, beta=1) in train_backbone) is a canonical-coordinate Cholesky variance hinge on unnormalized features: its gradient is identically zero once every Cholesky diagonal exceeds beta=1 (while feature second moment grows 3.4x T10 / 6x T20 along a chain), below beta it carries 1/L_kk backprop amplification and no singular fallback, and its absolute variance target mixes radial feature-norm variance discarded by the unit-sphere readout with tangent variance, exerting stronger relative pressure on 5-class P3 batches and coinciding with 2.2x P0 / 6.1x P3 within-class trace inflation at 30ep. Replacing it on LEBT-active tasks with a unit-sphere, trace-normalized, rotation-equivariant covariance-spectrum isotropy penalty L_USIA = -(gain/D) logdet(I+M), M = D*S/tr(S), keeps a strictly non-zero, Lipschitz-bounded isotropic-spreading gradient at every feature scale, never calls Cholesky, and should reduce trace/norm inflation and improve LEBT-era acquisition and terminal coverage across protocols and budgets.
- created_utc: 2026-12-26T04:10:22Z  updated_utc: 2026-12-26T05:52:40Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `10c5dc0b95cd` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `10c5dc0b95cd` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0833
- deltas: `{"P0": {"d_A_inc": 0.5590277777777821, "d_A_last": 1.4800000000000004, "d_F_last": 1.5199999999999996}, "P3": {"d_A_inc": 0.9708602522778236, "d_A_last": 1.6400000000000006, "d_F_last": 0.33000000000000007}}`
- coverage: `{"P0": "7/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.5590277777777821, "P0.d_A_last": 1.4800000000000004, "P0.d_F_last": 1.5199999999999996, "P3.d_A_inc": 0.9708602522778236, "P3.d_A_last": 1.6400000000000006, "P3.d_F_last": 0.33000000000000007}`

## Failure reason
10ep screening gate failed: coverage P0 seed0 7/10 < 8/10 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `10c5dc0b95cd` | keep_or_complete | 1.0833 | ALGORITHM_GATE_FAILED | native Executor candidate |

