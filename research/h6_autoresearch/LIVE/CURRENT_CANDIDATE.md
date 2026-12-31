# Candidate C136

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `acquisition-channel gradient routing: anchor-redundant protection release, activ`  gate_policy: `v4_dual_channel`
- parent: `C120` (C136)  parent_sha: `98630fa47059`
- branch: `ar/C136-10ep`  candidate_code_sha: `9b87ed1cefcbf5fd7156f514e2e8c90f204ec413`
- hypothesis: On H6-AR's LEBT-active tasks the backbone feature tensor receives two gradient channels: the APG-routed acquisition gradient grad_z[CE + alpha loss_ac] and the unrouted anchor gradient grad_z[lambda_bi L_new2old]. The APG plastic-channel operator routes the acquisition gradient with P_eff = 0.975 I + 0.025 P_APG - 0.375 Q_eff Q_eff^T, removing up to 32% of it along the top-16 stored old-class discriminative directions (measured grad_cls_after/before 0.81-0.89) while the anchor already pulls the backbone toward the old frame; the measured KD/CE feature-gradient force ratio grows from 0.38 (t6) to 1.14 (t19) at 200ep and is already ~0.98 at the 10ep screen. At large force ratio the old-class projection is redundant double protection that biases the new-task equilibrium away from the most informative directions; its release should lift the late-hop newborn deficit that persists after C131 opened the anchor gate P_D itself (P3 t14..t19 diagonal -16..-23pp). C134 (ARPR) proposed exactly this release but gated it with a mastery dead zone (g = 0 for D <= 10), so on a 10-epoch task s == 1 on every batch and the guard rejected it as an empty op (GUARD_FAILED mechanism_evidence, arpr_r_ema_delta 0.977 < 1); its hypothesis was never tested. C136 keeps the C134 release unchanged and removes the dead zone: g(D) = min(1, (D/20)^2), strictly positive for any D > 0, so the mechanism fires mildly at 10ep and at full strength from 30ep/200ep.
- created_utc: None  updated_utc: 2026-12-31T11:25:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `9b87ed1cefcb` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `9b87ed1cefcb` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `9b87ed1cefcb` | keep | 1.5755 | STAGE_PASSED | native Executor candidate implemented by structured agent |

