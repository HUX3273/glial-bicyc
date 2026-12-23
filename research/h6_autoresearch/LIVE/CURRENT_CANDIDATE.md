# Candidate C020

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C015` (C020)  parent_sha: `7dfec3241f23`
- branch: `ar/C020-10ep`  candidate_code_sha: `1ab247e5d0069ed1f376a0cc2827978831476437`
- hypothesis: C019's affine covariance replacement caused broad old-task retention loss and is excluded. Returning to C015, C020 tests the direction-A hypothesis that C005's unconditional A-map momentum carry fails when previous terminal SGD velocity conflicts with the new boundary's current-pair objective. Transporting only the positive-cosine fraction should retain useful optimizer continuity while eliminating conflict-driven first-step composition error, without changing QMC-GC, LEBT, APG, losses or readout.
- created_utc: 2026-12-23T16:35:09Z  updated_utc: 2026-12-23T20:18:09Z

