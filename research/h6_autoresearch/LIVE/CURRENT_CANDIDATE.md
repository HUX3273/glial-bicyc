# Candidate C134

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `acquisition-channel gradient routing: anchor-redundant protection release (C134 `  gate_policy: `v4_dual_channel`
- parent: `C120` (C134)  parent_sha: `98630fa47059`
- branch: `ar/C134-10ep`  candidate_code_sha: `43683b4154e3674137d4e8196b6feb0c11d4b7f1`
- hypothesis: With the anchor gate opened (C131 MGO: mgo_open_frac_delta 0.917/0.911, mean deltas positive, coverage still P0 [8,7]/10 and P3 [13,11]/20), the only persistent training-side difference from B0 on LEBT-active tasks is the acquisition-channel anisotropy of the APG plastic-channel operator P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T: the CE + loss_ac feature gradient is suppressed by up to 32% along the top-16 stored old-class discriminative directions while the stability anchor L_new2old reaches the backbone unrouted. C074 200ep P3 seed0 telemetry shows this double protection grows with hops: the KD/CE feature-gradient ratio climbs from 0.38 (t6) to 1.14 (t19), the routed CE gradient is shrunk to 0.84 of its pre-routing norm on average (grad_cls_after/before 0.81-0.89), and the backbone preclip gradient grows 1.95 -> 8.67 while clip_scale falls 0.524 -> 0.090. At late hops the unrouted anchor already supplies the dominant stabilising force along the old frame, so the extra old-class projection is redundant: it biases the new-task equilibrium away from the most informative directions and forces the new task to be fitted in the 48-dimensional complement, degrading late-hop newborn accuracy. Releasing the old-class projection in proportion to the measured anchor-to-acquisition force ratio r = ||g_kd||/||g_ce||, after the task's own CE mastery, removes the double protection while keeping retention protection bounded.
- created_utc: None  updated_utc: 2026-12-31T10:41:33Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `43683b4154e3` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `43683b4154e3` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.5869
- deltas: `{"P0": {"d_A_inc": 0.8871468253968366, "d_A_last": 2.6400000000000006, "d_F_last": 1.4699999999999989}, "P3": {"d_A_inc": 1.364168722058814, "d_A_last": 2.4700000000000006, "d_F_last": 0.6899999999999995}}`
- coverage: `{"P0": "10/10", "P3": "16/20"}`
- vector: `{"P0.d_A_inc": 0.8871468253968366, "P0.d_A_last": 2.6400000000000006, "P0.d_F_last": 1.4699999999999989, "P3.d_A_inc": 1.364168722058814, "P3.d_A_last": 2.4700000000000006, "P3.d_F_last": 0.6899999999999995}`

## Failure reason
10ep compliance guard failed: mechanism_evidence

