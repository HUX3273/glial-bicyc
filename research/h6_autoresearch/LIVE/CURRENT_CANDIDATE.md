# Candidate C095

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `manual research MR-20261228T133132Z-558498: MRAA cardinality compensation (MRAA-`  gate_policy: `v3_strict`
- parent: `C074` (C095)  parent_sha: `3e2b536147e6`
- branch: `ar/C095-10ep`  candidate_code_sha: `e8212189134311e53db6343a5d1b9993b510f834`
- hypothesis: The feature-gradient norm of the class-averaged memory-referenced angular anchor (MRAA) decays approximately as 1/sqrt(C) as the stored old-class count C grows, because the loss averages C per-prototype cosine-residual contributions with a 1/C factor. This cardinality dilution, rather than lack of activation, limits MRAA's late-stream protection. Rescaling the MRAA loss by sqrt(C/C0), where C0 is the stored old-class count at the first active MRAA batch of the run, restores the effective feature-gradient scale to its initial value and should improve late P3 retention cells (t8/t13) and F_last without destroying immediate acquisition if the weak-correlation scaling approximation is adequate.
- created_utc: 2026-12-28T13:16:40Z  updated_utc: 2026-12-28T14:45:38Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `e82121891343` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `e82121891343` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 1.2654
- deltas: `{"P0": {"d_A_inc": 0.7420873015873077, "d_A_last": 1.7799999999999976, "d_F_last": 1.7299999999999986}, "P3": {"d_A_inc": 0.9505298352318512, "d_A_last": 1.6899999999999995, "d_F_last": 0.6999999999999993}}`
- coverage: `{"P0": "8/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.7420873015873077, "P0.d_A_last": 1.7799999999999976, "P0.d_F_last": 1.7299999999999986, "P3.d_A_inc": 0.9505298352318512, "P3.d_A_last": 1.6899999999999995, "P3.d_F_last": 0.6999999999999993}`

## Failure reason
10ep screening gate failed: coverage P3 seed0 15/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `e82121891343` | keep_or_complete | 1.2654 | ALGORITHM_GATE_FAILED | native Executor candidate |

