# Candidate C125

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `boundary transport state geometry: angular-dispersion gauge on the transported p`  gate_policy: `v4_dual_channel`
- parent: `C122` (C125)  parent_sha: `4befe30fe9cf`
- branch: `harness/C125-73431cbe`  candidate_code_sha: `73431cbeb3c2cb27f463c1179dd15e4adf288eab`
- hypothesis: The C122 lineage passes 10ep/30ep and fails the 200ep two-seed gate on a newborn-task acquisition collapse: the diagonal (immediate) accuracy of each LEBT-active task falls linearly with the number of boundary hops (C122 200ep P3 s0 t5 -2.0 -> t18 -19.6; P0 s0 t5 -1.1 -> t9 -4.3), the row-mean accuracy is conserved and old-task retention improves, and a task's own accuracy recovers one boundary later (C122 P3 s0 t15 45.8 -> 60.4, t16 49.4 -> 60.4, t18 42.2 -> 51.0). The canonical readout is the L2-normalised Mahalanobis readout of bicyc.Appr.eval with covs_inverted = inv(norm_cov(shrink_cov(covs, 3))), which is cosine-dominated, so prototype directions are the readout-consumed coordinate. The boundary map A_g is fitted on current-task pairs only and reverts towards the mean of its targets off support, so every hop concentrates the stored old-class prototype directions towards a common direction: C123 10ep telemetry shows hub cosine 0.648 -> 0.702 per boundary, and C074 200ep LEBT telemetry shows between-class scatter flat (85.9 -> 131.5) while within-class covariance trace grows 5.6x (123 -> 686) and feature scale grows ~2.5x, i.e. the unit-sphere angular dispersion of the stored old prototypes collapses ~4-5x over 14 hops. Under the cosine readout a concentrated transported cohort is a set of central hubs that absorb the newborn cohort's queries; the newborn diagonal therefore collapses with hops and recovers one boundary later when the task joins the transported cohort (C124 measured the old-vs-newborn centrality gap +0.084 P0 / +0.173 P3).
- created_utc: 2026-12-30T05:35:52Z  updated_utc: 2026-12-30T06:30:24Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `73431cbeb3c2` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `73431cbeb3c2` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `73431cbeb3c2` | keep_or_complete | 2.0949 | ALGORITHM_GATE_FAILED | native Executor candidate |

