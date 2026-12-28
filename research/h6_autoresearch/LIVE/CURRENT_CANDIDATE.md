# Candidate C089

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `F / manual research MR-20261228T064421Z-c19005: RGC-APG version-bound (reliabili`  gate_policy: `v3_strict`
- parent: `C074` (C089)  parent_sha: `3e2b536147e6`
- branch: `ar/C089-10ep`  candidate_code_sha: `909cf745dcc33c2a9a4084f6e9296bb8431f8923`
- hypothesis: H6-AR's APG plastic-channel parent operator P_t is built from persistent old-class geometry (APG activity covariance plus old-class projection) and cannot separate reliable current-task discriminative directions from noisy or weakly supported ones; applying a reliability-gated complementary within-class metric on the residual complement of split-half Fisher consensus directions, composed per batch as C_t = H^{1/2} P_t H^{1/2}, conditions plastic updates where the current task needs them while leaving the parent untouched on reliable discriminative directions. The mechanism is only valid with strict causal version binding: window statistics are immutable and versioned, every batch composes the window metric with the live parent operator, and forward routing, backward probes and telemetry share the same immutable batch snapshot.
- created_utc: 2026-12-28T04:28:06Z  updated_utc: 2026-12-28T07:48:43Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `909cf745dcc3` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `909cf745dcc3` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `909cf745dcc3` | keep_or_complete | 1.1724 | ALGORITHM_GATE_FAILED | native Executor candidate |

