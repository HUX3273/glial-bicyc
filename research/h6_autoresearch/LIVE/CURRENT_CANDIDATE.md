# Candidate C030

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `pivot: identity-risk-normalized A-map transport objective`  gate_policy: `v3_strict`
- parent: `C015` (C030)  parent_sha: `7dfec3241f23`
- branch: `ar/C030-10ep`  candidate_code_sha: `7d9ef798277c4729b0b18de872586c9aae8400e0`
- hypothesis: The parent's raw-coordinate A-map MSE measures absolute error, so identical relative transport quality can produce different effective A-map doses as old/new feature displacement changes across protocols and budgets. Normalizing only direct old-to-new A regression by the detached identity-map risk should make A training scale-invariant without creating C029's radial nullspace, thereby preserving plasticity while reducing dose-driven recursive old-support damage.
- created_utc: 2026-12-24T07:41:10Z  updated_utc: 2026-12-24T08:44:40Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `7d9ef798277c` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `7d9ef798277c` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.7938
- deltas: `{"P0": {"d_A_inc": 0.3180198412698445, "d_A_last": 1.2099999999999973, "d_F_last": 1.5899999999999999}, "P3": {"d_A_inc": 0.7750707140726476, "d_A_last": 1.5, "d_F_last": -0.6300000000000008}}`
- coverage: `{"P0": "6/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.3180198412698445, "P0.d_A_last": 1.2099999999999973, "P0.d_F_last": 1.5899999999999999, "P3.d_A_inc": 0.7750707140726476, "P3.d_A_last": 1.5, "P3.d_F_last": -0.6300000000000008}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-0.6300); coverage P0 seed0 6/10 < 8/10 (80%); coverage P3 seed0 14/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `7d9ef798277c` | keep_or_complete | 0.7938 | ALGORITHM_GATE_FAILED | native Executor candidate |

