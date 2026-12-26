# Candidate C049

- status: `stage10_sync_pending`  stage_status: `SYNC_PENDING`
- direction: `Direction D (LEBT basis/routing dynamics), autonomously refined to actual-column`  gate_policy: `v3_strict`
- parent: `C015` (C049)  parent_sha: `7dfec3241f23`
- branch: `ar/C049-10ep`  candidate_code_sha: `011f30d245cc738027e623127243b9f7bf09fc50`
- hypothesis: The LEBT old-space routing mask in H6-AR is misallocated in metric: the active build path scores the D-mask consolidation (ca_old) from the raw within-class covariance C_slow projected onto the returned old-space basis, while the mode label and basis intent are a within-class-whitened Fisher geometry. On the active base path the returned U_old is actually an unwhitened between-class scatter eigenbasis, and high-variance nuisance directions can receive near-full D protection (M_D close to 1) while low-variance class-separating directions sit near the plastic floor. Scoring each actual returned column u_j by its Fisher Rayleigh quotient r_j = u_j^T S_b u_j / (u_j^T A u_j), with A = S_w + (fisher_reg_rel*tr(S_w)/D + eps)I, and measuring current-task overlap in the same whitened metric g_j = Var(z^T u_j)/(u_j^T A u_j), reallocates D protection from raw variance to actual discriminability and should improve both retention-limited and acquisition-limited terminal tasks without changing basis directions, rank, APG, QMC-GC, adapter fitting or the loss.
- created_utc: 2026-12-25T22:52:39Z  updated_utc: 2026-12-26T00:34:35Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `011f30d245cc` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `011f30d245cc` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `011f30d245cc` | keep_or_complete | 1.0846 | ALGORITHM_GATE_FAILED | native Executor candidate |

