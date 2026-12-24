# Candidate C029

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `F/open_direction: readout-consistent target-norm spherical A-map regression`  gate_policy: `v3_strict`
- parent: `C015` (C029)  parent_sha: `7dfec3241f23`
- branch: `ar/C029-10ep`  candidate_code_sha: `d4e936ecf6aa0556794b95736477594f6fb6d74e`
- hypothesis: The normalized Bayes readout discards positive radial rescaling, yet the parent trains A_g with raw-coordinate MSE during both backbone learning and boundary adaptation. This mismatch spends clipped A-map updates on a classification-irrelevant radial component and permits readout-visible angular transport errors to compose. Replacing only direct old-to-new A regression by target-norm spherical MSE should reduce angular old-centre transport error while preserving current-task directional learning. Unlike C028, no old cloud is corrected and D is not used as an inverse teacher; unlike C027, cycle gradients are unchanged.
- created_utc: 2026-12-24T06:31:59Z  updated_utc: 2026-12-24T07:06:32Z

