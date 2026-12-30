# Candidate C123

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `boundary transport state geometry: off-support contraction of the deployed trans`  gate_policy: `v4_dual_channel`
- parent: `C122` (C123)  parent_sha: `4befe30fe9cf`
- branch: `harness/C123-6d6c4e67`  candidate_code_sha: `6d6c4e67249598a960b2304981c926674b3f5db5`
- hypothesis: C122 and its sibling C121 pass 10ep (Channel A) and 30ep (Channel B) and fail the 200ep two-seed gate on the same front-loaded profile as the parent C074: old tasks born before LEBT onset end far above B0 (P3 s0 t0 +15.6) while LEBT-active tasks lose immediate and terminal accuracy roughly linearly with the number of boundary hops (P3 s0 diagonal -2.0 at t5 to -19.6 at t18; P0 t9 -4.3 at the same 90 stored classes), with aggregate accuracy conserved. The boundary transport map A_g = x + (adapter(x)-x) P_A is fitted on the current-task pairs but deployed on the stored old-class prototypes, which lie far outside that support; an over-parameterised GELU MLP reverts to the mean of its targets off support, so each hop contracts the stored prototype cloud toward the current-task centroid (hub-ization) and old prototypes absorb newborn-task queries. The same boundary already fits a ridge-affine teacher T on the same pairs; the measured scatter ratio s_MLP / s_AFF on the stored prototypes gives the exact lost fraction w = clip(1 - s_MLP/s_AFF, 0, 1), and restoring it with the convex displacement blend A_OCT = x + (1-w)(A_g(x)-x) + w(A_aff(x)-x) removes the contraction without touching the in-support refit, the training path or the readout.
- created_utc: 2026-12-30T03:33:30Z  updated_utc: 2026-12-30T05:30:19Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `6d6c4e672495` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `6d6c4e672495` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.5834
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.363277849042941, "d_A_last": 2.4499999999999993, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "14/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.363277849042941, "P3.d_A_last": 2.4499999999999993, "P3.d_F_last": 0.6899999999999995}`

## Failure reason
10ep compliance guard failed: mechanism_evidence

