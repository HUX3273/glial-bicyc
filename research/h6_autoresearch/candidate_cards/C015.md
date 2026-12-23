# Candidate C015

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `a_map_continuity`  gate_policy: `v3_strict`
- parent: `C009` (C015)  parent_sha: `5fac8b01e595`
- branch: `ar/C015-10ep`  candidate_code_sha: `7dfec3241f237c271ae61f773497d01d52c36b6f`
- hypothesis: C014's per-direction historical-support confidence ordering is informative, but its absolute Fisher ratio systematically under-scales APG's old-class protection multiplier (late means 0.15-0.19), causing P3 retention loss and leaving coverage at 15/20. Keeping C014's raw confidence for the small APG free-gain contraction and using max-normalized relative confidence w_j=c_j/max_l c_l only for P_old should restore full protection on the best-supported old direction while still releasing relatively uncertain directions, recovering at least one P3 terminal task and preserving P0 coverage >=8/10 and all six positive signed deltas.
- created_utc: 2026-12-23T10:26:53Z  updated_utc: 2026-12-23T10:52:03Z

