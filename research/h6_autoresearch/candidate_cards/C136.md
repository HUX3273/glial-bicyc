# Candidate C136

- status: `stage200_failed`  stage_status: `ALGORITHM_GATE_FAILED`
- direction: `acquisition-channel gradient routing: anchor-redundant protection release, activ`  gate_policy: `v4_dual_channel`
- parent: `C120` (C136)  parent_sha: `98630fa47059`
- branch: `ar/C136-10ep`  candidate_code_sha: `9b87ed1cefcbf5fd7156f514e2e8c90f204ec413`
- hypothesis: On H6-AR's LEBT-active tasks the backbone feature tensor receives two gradient channels: the APG-routed acquisition gradient grad_z[CE + alpha loss_ac] and the unrouted anchor gradient grad_z[lambda_bi L_new2old]. The APG plastic-channel operator routes the acquisition gradient with P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T, removing up to 32% of it along the top-16 stored old-class discriminative directions (measured grad_cls_after/before 0.81-0.89) while the anchor already pulls the backbone toward the old frame; the measured KD/CE feature-gradient force ratio grows from 0.38 (t6) to 1.14 (t19) at 200ep and is already ~0.98 at the 10ep screen. At large force ratio the old-class projection is redundant double protection that biases the new-task equilibrium away from the most informative directions; its release should lift the late-hop newborn deficit that persists after C131 opened the anchor gate P_D itself (P3 t14..t19 diagonal -16..-23pp). C134 (ARPR) proposed exactly this release but gated it with a mastery dead zone (g = 0 for D <= 10), so on a 10-epoch task s == 1 on every batch and the guard rejected it as an empty op (GUARD_FAILED mechanism_evidence, arpr_r_ema_delta 0.977 < 1); its hypothesis was never tested. C136 keeps the C134 release unchanged and removes the dead zone: g(D) = min(1, (D/20)^2), strictly positive for any D > 0, so the mechanism fires mildly at 10ep and at full strength from 30ep/200ep.
- created_utc: None  updated_utc: 2026-12-31T19:28:09Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |

- gate_verdict: **STAGE_PASSED**  pass: False  score: 1.5755
- deltas: `{"P0": {"d_A_inc": 0.8770357142857215, "d_A_last": 2.599999999999998, "d_F_last": 1.42}, "P3": {"d_A_inc": 1.3756825154120058, "d_A_last": 2.4299999999999997, "d_F_last": 0.75}}`
- coverage: `{"P0": "10/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.8770357142857215, "P0.d_A_last": 2.599999999999998, "P0.d_F_last": 1.42, "P3.d_A_inc": 1.3756825154120058, "P3.d_A_last": 2.4299999999999997, "P3.d_F_last": 0.75}`

## 30ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |

- gate_verdict: **STAGE_PASSED**  pass: True  score: 0.8502
- deltas: `{"P0": {"d_A_inc": 1.1128174603174585, "d_A_last": 1.5399999999999991, "d_F_last": 0.3099999999999987}, "P3": {"d_A_inc": 0.8484398491085798, "d_A_last": 1.5, "d_F_last": -0.21000000000000085}}`
- coverage: `{"P0": "8/10", "P3": "13/20"}`
- vector: `{"P0.d_A_inc": 1.1128174603174514, "P0.d_A_last": 1.5399999999999991, "P0.d_F_last": 0.3099999999999987, "P3.d_A_inc": 0.8484398491085798, "P3.d_A_last": 1.5, "P3.d_F_last": -0.21000000000000085}`

## 200ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |
| P0_s1 | P0 | 1 | ARCHIVED | 1 | `9b87ed1cefcb` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `9b87ed1cefcb` |
| P3_s1 | P3 | 1 | ARCHIVED | 1 | `9b87ed1cefcb` |

- gate_verdict: **ALGORITHM_GATE_FAILED**  pass: False  score: 0.8998
- deltas: `{"P0": {"d_A_inc": 1.001079365079356, "d_A_last": 0.09000000000000341, "d_F_last": 1.0099999999999998}, "P3": {"d_A_inc": -0.007218141035085779, "d_A_last": -0.379999999999999, "d_F_last": 3.6849999999999987}}`
- coverage: `{"P0": "6/10", "P3": "11/20"}`
- vector: `{"P0.d_A_inc": 1.001079365079356, "P0.d_A_last": 0.09000000000000341, "P0.d_F_last": 1.0099999999999998, "P3.d_A_inc": -0.007218141035085779, "P3.d_A_last": -0.379999999999999, "P3.d_F_last": 3.6849999999999987}`

## Failure reason
200ep final acceptance failed: {"P0": {"d_A_inc": 1.001079365079356, "d_A_last": 0.09000000000000341, "d_F_last": 1.0099999999999998}, "P3": {"d_A_inc": -0.007218141035085779, "d_A_last": -0.379999999999999, "d_F_last": 3.6849999999999987}}

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `9b87ed1cefcb` | keep | 1.5755 | STAGE_PASSED | native Executor candidate implemented by structured agent |

