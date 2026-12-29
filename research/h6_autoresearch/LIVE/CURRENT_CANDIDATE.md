# Candidate C115

- status: `stage10_failed`  stage_status: `INFRA_RETRYING`
- direction: `Protocol-invariant stored-class-state activation of LEBT routing and APG protect`  gate_policy: `v4_dual_channel`
- parent: `C074` (C115)  parent_sha: `3e2b536147e6`
- branch: `ar/C115-10ep`  candidate_code_sha: `96a8e502f3e1ccd89833c7e3d317efcbbfd8f63f`
- hypothesis: The H6-AR arm activates its LEBT transport router and APG plastic-channel protection with hard-coded task indices (t>=5, t>=6). Those indices are protocol-dependent constants: at the same index P0 holds 50/60 stored old-class Gaussians while P3 holds only 25/30, so on P3 the state-estimated operators act on a rank-deficient old-class geometry (whitened Fisher rank <= 24 of 64; APG top-16 protection basis spans 16/24 = 67% of the achievable between-class subspace versus 16/49 = 33% on P0) and for 75%/70% of the chain instead of 50%/40%. Replacing the task-index indicator with a stored-class-count indicator on n_old, thresholded at the verified P0 reference onset state (LEBT n_old >= 50, APG n_old >= 60), makes the mechanism's operating point protocol-invariant: P0 is reproduced bit-for-bit and P3 opens both mechanisms at the same stored-class state (tasks 10 and 12), testing whether the fixed-index activation regime is a cause of the recurring P3 terminal coverage deficit (thin cells t8/t13/t14/t19).
- created_utc: 2026-12-29T10:01:48Z  updated_utc: 2026-12-29T12:50:07Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | RETRYING | 12 | `` |
| P3_s0 | P3 | 0 | RETRYING | 12 | `` |

## Failure reason
10ep verification retries exhausted (12 attempts): INFRA_RETRYING

