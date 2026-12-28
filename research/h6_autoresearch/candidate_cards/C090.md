# Candidate C090

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `F: support SNR-preserving boundary transport refit (independent mechanism on bou`  gate_policy: `v3_strict`
- parent: `C074` (C090)  parent_sha: `3e2b536147e6`
- branch: `ar/C090-10ep`  candidate_code_sha: `ad5b29e22730286cdecf4c6f6ba0e282ed52087b`
- hypothesis: Repeated nonlinear boundary transport in H6-AR dilates the stored old-class within-class covariance faster than the between-class scatter of class means, collapsing old-class SNR (C076 200ep: within-class scatter growth ~13x vs between-class ~1.6x, SNR 0.63 -> 0.19) and thin-cell readout margins. A one-sided, scale-free support SNR-preservation penalty added to the boundary adapter refit — comparing Cholesky-probe within-class covariance pushforward dilation s_w,c against mapped-mean between-class dilation s_b — prevents excess relative within-class dilation while leaving the parent refit objective unchanged when no relative dilation occurs.
- created_utc: None  updated_utc: 2026-12-28T08:23:50Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `ad5b29e22730` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `ad5b29e22730` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.0684
- deltas: `{"P0": {"d_A_inc": 0.6818849206349213, "d_A_last": 1.7899999999999991, "d_F_last": 1.4799999999999986}, "P3": {"d_A_inc": 0.8684808460373468, "d_A_last": 1.5500000000000007, "d_F_last": 0.03999999999999915}}`
- coverage: `{"P0": "8/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.6818849206349213, "P0.d_A_last": 1.7899999999999991, "P0.d_F_last": 1.4799999999999986, "P3.d_A_inc": 0.8684808460373468, "P3.d_A_last": 1.5500000000000007, "P3.d_F_last": 0.03999999999999915}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `ad5b29e22730` | keep_or_complete | 1.0684 | ALGORITHM_GATE_FAILED | native Executor candidate |

