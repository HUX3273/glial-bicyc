# Candidate C065

- status: `stage10_sync_pending`  stage_status: `SYNC_PENDING`
- direction: `autonomous (open direction F): gradient-interference geometry at the shared feat`  gate_policy: `v3_strict`
- parent: `C015` (C065)  parent_sha: `7dfec3241f23`
- branch: `ar/C065-10ep`  candidate_code_sha: `a2b55c392c626437f06307f33cab905424fbac75`
- hypothesis: At LEBT-active tasks the routed stability anchor kd and the acquisition objective (CE + alpha*L_ac on the APG-routed feature view) both send gradients into the shared 64-d feature tensor z, where the only z-dependent KD terms are L_new2old and the pair term through D_g(z_new). The persistence of the LEBT-era acquisition deficit (newest-task deltas P0 t9 -2.0, P3 t19 -2.6 at C015; C063/C064 coverage P0 6/10, P3 15/20 with six positive deltas) is caused by destructive gradient interference at this shared representation: on samples where <d(kd)/dz, d(acq)/dz> < 0 the anchor undoes part of the new-task learning step, while a global scalar rescale cannot separate conflicting from agreeing samples. Removing only the conflicting component of the stability gradient per sample (PCGrad-style orthogonal projection, parameter-free) preserves the anchor exactly wherever it is aligned or orthogonal to acquisition and switches it off only where it conflicts, so peak/newest-task accuracy and terminal coverage should rise on both protocols while retention is kept.
- created_utc: 2026-12-26T15:04:08Z  updated_utc: 2026-12-26T16:37:38Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `a2b55c392c62` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `a2b55c392c62` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `a2b55c392c62` | keep_or_complete | 1.0271 | ALGORITHM_GATE_FAILED | native Executor candidate |

