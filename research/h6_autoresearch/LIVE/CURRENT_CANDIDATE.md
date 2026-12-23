# Candidate C019

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `open_direction`  gate_policy: `v3_strict`
- parent: `C015` (C019)  parent_sha: `7dfec3241f23`
- branch: `ar/C019-10ep`  candidate_code_sha: `77ecf575e83b3a62577eb897299c5866f43bf2cb`
- hypothesis: Repeated nonlinear QMC pushforward of old-class Gaussians through the current-task-fitted MLP adapter A_g distorts the within-class covariance shape; C015 30ep raw within-class trace grows 273.6->605.2 on P0 and 325.8->1984.6 on P3 while between-class scatter stays flat, halving old SNR. Because the per-class normalised Mahalanobis readout is invariant to scalar covariance scale, the harmful readout-visible degree of freedom is anisotropic covariance shape. Transporting each old-class covariance with the paired-data ridge-affine boundary map W fitted on the same current-task pairs, Sigma' = W Sigma W^T, while keeping the nonlinear QMC/A_g mean pushforward, bounds extrapolation distortion and preserves old-class covariance shape up to the global linear change of frame across boundaries, which should recover long-horizon terminal coverage and forgetting while preserving C015's 10ep pass.
- created_utc: 2026-12-23T15:21:30Z  updated_utc: 2026-12-23T15:57:36Z

