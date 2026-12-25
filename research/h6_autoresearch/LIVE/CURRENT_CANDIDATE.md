# Candidate C047

- status: `stage10_sync_pending`  stage_status: `SYNC_PENDING`
- direction: `Autonomous pivot: AFQC - affine-frame-quotient feature consistency in the LEBT n`  gate_policy: `v3_strict`
- parent: `C015` (C047)  parent_sha: `7dfec3241f23`
- branch: `ar/C047-10ep`  candidate_code_sha: `6363456743f9af3b463bdd3808fd7addaac9eec6`
- hypothesis: The frozen LEBT new-to-old objective L_new2old = MSE(D_g(z_new), z_old) penalises the raw coordinate difference between current backbone features z_new and frozen old-model features z_old, so a large part of the penalised difference is a global affine frame motion z_new ~ R(z_old) that prototype transport already reproduces and that is readout-neutral on L2-normalized features. This stale-frame coordinate pull suppresses late-task feature deformation needed for new-class acquisition (the C015 newest-task deficits), while C045's blanket removal of the D_g feature-gradient bypass freed all pointwise deformation and produced post-introduction drift on multi-hop P3 tasks. AFQC instead decomposes the boundary feature change into a closed-form ridge-affine frame map R(z_old) and a non-affine residual: backbone features are anchored to their current-frame affine-transported old features R(z_old), the D network is trained on detached features to keep its parameter trajectory, and global affine frame motion (rotation, anisotropic scaling, translation, radial rescaling) incurs zero feature penalty while non-affine deformation remains penalised.
- created_utc: 2026-12-25T20:07:25Z  updated_utc: 2026-12-25T22:19:53Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | COMPLETED | 1 | `6363456743f9` |
| P3_s0 | P3 | 0 | COMPLETED | 1 | `6363456743f9` |

## Inner trials (10ep screening)
| # | trial sha | outcome | search_score | gate verdict | description |
|---|---|---|---|---|---|
| 1 | `6363456743f9` | keep_or_complete | 0.3346 | ALGORITHM_GATE_FAILED | native Executor candidate |

