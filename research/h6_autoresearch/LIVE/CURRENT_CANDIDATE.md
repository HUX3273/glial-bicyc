# Candidate C037

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `A/a_map_continuity: curvature-only second-moment continuity with fresh momentum`  gate_policy: `v3_strict`
- parent: `C015` (C037)  parent_sha: `7dfec3241f23`
- branch: `ar/C037-10ep`  candidate_code_sha: `d7aef4ab181d619e3519b168532bf6148a91dcdd`
- hypothesis: A persistent, bias-corrected diagonal second moment of clipped A-map adaptation gradients provides direction-free optimizer continuity across task boundaries. Applying a per-tensor-relative gain bounded in (0,2] to freshly initialized heavy-ball momentum should reduce anisotropic boundary-composition damage and improve old-task coverage without the stale-momentum and global-dose failures of prior candidates.
- created_utc: 2026-12-25T01:55:24Z  updated_utc: 2026-12-25T02:58:36Z

