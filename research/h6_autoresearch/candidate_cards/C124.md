# Candidate C124

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `readout competition geometry: prototype-cloud hubness (centrality) bias calibrat`  gate_policy: `v4_dual_channel`
- parent: `C122` (C124)  parent_sha: `4befe30fe9cf`
- branch: `harness/C124-2e94b3fe`  candidate_code_sha: `2e94b3fe0a0d960e2f21d27e88576060195865a1`
- hypothesis: C122 and its sibling C121 pass 10ep/30ep and fail the 200ep two-seed gate on the same front-loaded profile as C074: pre-LEBT tasks end far above B0 while LEBT-active tasks lose accuracy roughly linearly with the number of boundary hops (C122 P3 s0 diagonal -2.0 at t5 to -19.6 at t18; P0 t9 -4.3 at the same stored-class count), aggregate accuracy is conserved and retention improves. The canonical readout is a near-cosine nearest-prototype market-share competition over the stored prototypes, which suffers from high-dimensional hubness: a prototype in a dense region of the memory cloud wins queries its class-conditional likelihood does not warrant. Because the boundary transport is applied only to old prototypes, the transported cohort is progressively displaced toward the dense central region and absorbs newborn-task queries as hops accumulate. Subtracting the shift-free prototype-cloud centrality bias kappa_c - mean(kappa), with kappa_c = mean_{c' != c} q_c(m_c') computed from the stored prototypes and precisions the readout already consumes, is exactly CSLS with the whole memory as neighbourhood: it penalises hubs, boosts isolated prototypes, is parameter-free, readout-only and reduces to the parent readout when centrality is uniform.
- created_utc: None  updated_utc: 2026-12-30T05:33:42Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `2e94b3fe0a0d` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `2e94b3fe0a0d` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: -2.3016
- deltas: `{"P0": {"d_A_inc": -5.554281746031744, "d_A_last": -4.65, "d_F_last": 0.009999999999999787}, "P3": {"d_A_inc": -2.8252154428388927, "d_A_last": -0.7400000000000002, "d_F_last": -0.05000000000000071}}`
- coverage: `{"P0": "1/10", "P3": "7/20"}`
- vector: `{"P0.d_A_inc": -5.554281746031744, "P0.d_A_last": -4.65, "P0.d_F_last": 0.009999999999999787, "P3.d_A_inc": -2.8252154428388927, "P3.d_A_last": -0.7400000000000002, "P3.d_F_last": -0.05000000000000071}`

## Failure reason
10ep screening gate failed: P0.d_A_inc not > 0 (-5.5543); P0.d_A_last not > 0 (-4.6500); P3.d_A_inc not > 0 (-2.8252); P3.d_A_last not > 0 (-0.7400); P3.d_F_last not > 0 (-0.0500)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `2e94b3fe0a0d` | keep_or_complete | -2.3016 | ALGORITHM_GATE_FAILED | native Executor candidate |

