# Candidate C036

- status: `stage10_running`  stage_status: `10ep_screening`
- direction: `pivot: decision-aware Mahalanobis self-distance gauge on old-class readout covar`  gate_policy: `v3_strict`
- parent: `C015` (C036)  parent_sha: `7dfec3241f23`
- branch: `ar/C036-10ep`  candidate_code_sha: `aec5e32e504e472c80e3c633ff8b5dc28303d068`
- hypothesis: Old-class terminal-coverage loss is partly driven by per-class Mahalanobis self-distance mis-calibration: after A-map transport the readout covariance S_c drifts so E[(x-mu_c)^T S_c^-1 (x-mu_c)] departs from D, asymmetrically shifting the argmin boundary. Re-pinning it to D via a per-class scalar gauge on the eval-time readout inverse covariance (training untouched) should restore calibrated decision boundaries and lift terminal coverage without harming plasticity.
- created_utc: 2026-12-24T16:36:14Z  updated_utc: 2026-12-25T00:27:12Z

