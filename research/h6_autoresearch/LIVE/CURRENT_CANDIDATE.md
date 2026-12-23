# Candidate C017

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `lebt_basis_geometry`  gate_policy: `v3_strict`
- parent: `C015` (C017)  parent_sha: `7dfec3241f23`
- branch: `ar/C017-10ep`  candidate_code_sha: `7eb00c99870205dc86a5b1050f6b868b77988f76`
- hypothesis: C003's class-centre LEBT routing basis is rebuilt independently from current stored centres at every boundary; under long-horizon feature drift its eigenbasis can rotate and its spectral rank/entropy can diffuse, making P_D protection directions temporally inconsistent even though each boundary's basis is individually valid. Transporting the previous active routing basis through a ridge affine map fitted on the maturing old-class centres and blending a trace-matched prior into the current class-centre scatter should stabilise basis orientation/rank and recover C015's 30ep terminal coverage while preserving its 10ep v3_strict pass.
- created_utc: 2026-12-23T13:17:08Z  updated_utc: 2026-12-23T13:36:50Z

