# Candidate C050

- status: `stage10_sync_pending`  stage_status: `SYNC_PENDING`
- direction: `Direction D (LEBT spectral transport dynamics), autonomously focused on branch p`  gate_policy: `v3_strict`
- parent: `C015` (C050)  parent_sha: `7dfec3241f23`
- branch: `ar/C050-10ep`  candidate_code_sha: `0a743e5134d425094f936f57bdcfdf9cf4a0d65e`
- hypothesis: The polarity of the identity and learned branches in the LEBT D_g spectral transport is inverted relative to continual-learning needs: D_g(x)=x+(D(x)-x)P_D applies the direct identity anchor on modes with small P_D (the plastic directions that need to deform for new-task acquisition) and routes consolidated core modes (large P_D) almost entirely through the fresh MLP Jacobian. Removing that identity bypass globally (C045) frees acquisition but loses retention; relaxing its target to an affine quotient (C047) also loses P3 retention. Swapping the two branches by the same mask, D_g^swap(x) = x P_D + D(x)(I - P_D), places a direct well-conditioned coordinate anchor on consolidated modes and delegates plastic-mode compensation to the learned distiller while keeping every branch weight a nonnegative convex weight.
- created_utc: None  updated_utc: 2026-12-26T00:33:20Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `0a743e5134d4` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `0a743e5134d4` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `0a743e5134d4` | keep_or_complete | 0.3359 | ALGORITHM_GATE_FAILED | native Executor candidate |

