# Candidate C025

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C015` (C025)  parent_sha: `7dfec3241f23`
- branch: `ar/C025-10ep`  candidate_code_sha: `b9678c46573e6a572f5d1bfbaf1c94dea37386dc`
- hypothesis: C005's unconditional A-map momentum carry and C020's scalar-gated carry both failed because a direction-uniform transported velocity acts on every feature direction, including well-protected old-class directions. C025 transports only the support-released component of the terminal A-map SGD momentum: the C015 complement projector S_c=I-Q diag(c) Q^T is a PSD contraction that is near identity on weakly supported directions and near zero on well-protected old directions. Carrying v_carried=S_c v preserves beneficial optimizer continuity exactly where the previous velocity cannot harm well-kept old classes while discarding the velocity components that would drag protected old Gaussians, improving terminal task coverage without a global plasticity/retention trade.
- created_utc: 2026-12-24T02:21:23Z  updated_utc: 2026-12-24T02:47:51Z

