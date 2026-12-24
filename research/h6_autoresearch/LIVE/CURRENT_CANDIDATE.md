# Candidate C027

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `E/bidirectional_cycle_consistency: adapter-only two-sided BiCyc cycle gradients`  gate_policy: `v3_strict`
- parent: `C015` (C027)  parent_sha: `7dfec3241f23`
- branch: `ar/C027-10ep`  candidate_code_sha: `12ff07fbeb5f429dcd8e2d986dedffb52f3c36c8`
- hypothesis: The existing BiCyc cycle objectives are one-sided in autograd: each detached inner map prevents cycle stationarity with respect to that map, permitting inverse-inconsistent A/D transport to persist and compose across boundaries. Restoring both adapter gradients while keeping the backbone input and targets detached should reduce inverse-composition error and terminal task loss without buying stability through additional feature-learning constraints.
- created_utc: 2026-12-24T04:32:49Z  updated_utc: 2026-12-24T05:02:41Z

