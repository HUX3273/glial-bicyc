# Candidate C145

- status: `stage200_running`  stage_status: `STAGE_PASSED`
- direction: `autonomous (task direction D hint non-binding): boundary-transport / training-ob`  gate_policy: `v4_dual_channel`
- parent: `C120` (C145)  parent_sha: `98630fa47059`
- branch: `ar/C145-10ep`  candidate_code_sha: `85d748baf73fea079d183dca6af7524904ec3354`
- hypothesis: The residual 200ep late-hop newborn acquisition deficit of the C122/C131 lineage (P3 coverage 12-13/20, all six mean deltas positive; newborn diagonal delta growing from -0.8 at t5 to -20.6 at t19) is carried by the spectral gate P_A of the boundary transport map A_g = x + (A(x)-x) P_A. With the distiller gate opened after mastery (C131 MGO, mgo_open_frac 0.91-0.92, mgo_m_mean 0.837) the backbone is freed and the per-boundary frame drift must be absorbed by A_g, but at late hops the old-memory energy profile in the new basis flattens (C074 200ep P3 s0 D-C_slow whitens: P_A trace 40.0 -> 38.7 of 64, M_A_mean 0.625 -> 0.605, i.e. a near-uniform uniform ~0.60 residual damping) exactly when the transport has to track the largest motion. A damped residual cannot represent the pair map, so the transported old-class Gaussians lag and the post-birth recovery of late newborn classes (+5..+11 pp one boundary after birth in the 200ep matrices, the coverage-relevant channel for P3 t11..t18) is capped. Opening the gate itself after CE mastery, P_A^(m) = (1-m) P_A + m I with m(D) = clamp((D-10)/20,0,1)^2 and D the task's mastery-integrated CE epochs, restores the official free-MLP boundary adapter at m=1 and is an exact no-op while D <= 10 (10ep).
- created_utc: 2027-01-02T13:11:17Z  updated_utc: 2027-01-02T16:30:08Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `85d748baf73f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `85d748baf73f` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4700000000000006}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4700000000000006, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `85d748baf73f` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `85d748baf73f` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8255
- deltas: `{"P0": {"d_A_inc": 1.146682539682537, "d_A_last": 1.6099999999999994, "d_F_last": 0.519999999999996}, "P3": {"d_A_inc": 0.7563389319658569, "d_A_last": 1.3900000000000006, "d_F_last": -0.47000000000000064}}`
- coverage: `{"P0": "8/10", "P3": "11/20"}`
- vector: `{"P0.d_A_inc": 1.14668253968253, "P0.d_A_last": 1.6099999999999994, "P0.d_F_last": 0.519999999999996, "P3.d_A_inc": 0.7563389319658569, "P3.d_A_last": 1.3900000000000006, "P3.d_F_last": -0.47000000000000064}`

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `85d748baf73f` | keep | 1.5869 | STAGE_PASSED | native Executor candidate implemented by structured agent |

