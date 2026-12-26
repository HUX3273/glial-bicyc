# Candidate C061

- status: `stage10_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `Direction D (discriminative LEBT routing-basis dynamics), autonomously refined t`  gate_policy: `v3_strict`
- parent: `C015` (C061)  parent_sha: `7dfec3241f23`
- branch: `ar/C061-10ep`  candidate_code_sha: `58969ef08ad1efa823c0dcd625f75c9f652a44e9`
- hypothesis: In H6-AR the two LEBT transport maps are spectrally gated in incompatible bases: the new-to-old map D_g is gated in the consolidated old-space discriminative basis U_old (P_D = U_old diag(M_D) U_old^T from ca_old), while the old-to-new map A_g is gated in an unsupervised new-space hypergraph co-activation basis U_new (P_A = U_new diag(M_A) U_new^T from ca_new). Because D_g's identity bypass (I - P_D) anchors the backbone to the old frame outside the consolidated modes, the frame is allowed to move only along the consolidated old-space subspace; gating A_g in the unrelated basis U_new makes transported old prototypes move in directions that do not coincide with where the frame moves, and the cycle residual A_g(D_g(x)) - x cannot close on the consolidated subspace. Making A_g spectrally reciprocal to D_g by setting U_new := U_old (hence ca_new = ca_old, W_cyc_new = W_cyc, P_A = U_old diag(floor_A + (1-floor_A) ca_old) U_old^T) aligns transport with frame movement and should reduce per-hop prototype misalignment (compounding over 15 hops on P3 vs 5 on P0), lowering cross-task interference (dgap) and lifting terminal coverage on both protocols under one shared configuration.
- created_utc: 2026-12-26T11:43:44Z  updated_utc: 2026-12-26T13:31:40Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `58969ef08ad1` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `58969ef08ad1` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.1931
- deltas: `{"P0": {"d_A_inc": 0.11303968253967867, "d_A_last": 0.5599999999999987, "d_F_last": 1.0199999999999996}, "P3": {"d_A_inc": 0.26526791457596843, "d_A_last": 0.4900000000000002, "d_F_last": -1.290000000000001}}`
- coverage: `{"P0": "5/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 0.11303968253967867, "P0.d_A_last": 0.5599999999999987, "P0.d_F_last": 1.0199999999999996, "P3.d_A_inc": 0.26526791457596843, "P3.d_A_last": 0.4900000000000002, "P3.d_F_last": -1.290000000000001}`

## Failure reason
10ep screening gate failed: P3.d_F_last not > 0 (-1.2900); coverage P0 seed0 5/10 < 8/10 (80%); coverage P3 seed0 13/20 < 16/20 (80%)

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `58969ef08ad1` | keep_or_complete | 0.1931 | ALGORITHM_GATE_FAILED | native Executor candidate |

