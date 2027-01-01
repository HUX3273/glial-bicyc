# Candidate C139

- status: `stage10_failed`  stage_status: `GUARD_FAILED`
- direction: `state/readout prototype estimation: empirical-Bayes held-out bias correction of `  gate_policy: `v4_dual_channel`
- parent: `C120` (C139)  parent_sha: `98630fa47059`
- branch: `ar/C139-10ep`  candidate_code_sha: `b430145c172c9826c0780b704d70de2278690436`
- hypothesis: The 200ep coverage failure of the C074/C122/C131 lineage is a newborn acquisition deficit: the per-task diagonal delta is negative from the LEBT onset and deepens with hops (C137 P3 s0 t14..t19 -16.2/-15.8/-12.6/-22.4/-23.8/-20.2 pp) while the terminal row mean is conserved and old-task retention is strongly positive. The deployed readout (bicyc.Appr.eval via patch_eval_official) is a normalised quadratic form whose 3x-mean-diagonal ridge reduces it to an almost isotropic cosine nearest-prototype rule on the unit sphere, so the decision input is the prototype direction m_c. For a newborn class that direction is the two-view pooled mean of the current model's features on the task's training split; at long budgets the backbone memorises that split (train accuracy saturates ~87% by epoch ~20 in C074 200ep telemetry), so m_tr is a biased estimate of the unseen-query mean direction and newborn test queries fall closer to the numerous transported old prototypes (13.4% -> 50.2% capture). Hypothesis C139: the newborn prototype direction carries a measurable memorisation bias against the task's held-out validation split; an empirical-Bayes shrinkage of m_tr toward the unbiased but noisier held-out direction m_val, with weight tau^2/(tau^2 + noise_c) estimated from the measured angular gap versus its sampling noise (positive-part method of moments pooled over the task's new classes), removes the bias when it exceeds noise and is an exact identity otherwise, lifting late-task acquisition without touching training, transport, covariances or the old cohort.
- created_utc: 2027-01-01T18:06:33Z  updated_utc: 2027-01-01T19:42:00Z

## 10ep cells
| cell | protocol | seed | state | attempt | sha |
|---|---|---|---|---|---|
| P0_s0 | P0 | 0 | ARCHIVED | 1 | `b430145c172c` |
| P3_s0 | P3 | 0 | ARCHIVED | 1 | `b430145c172c` |

- gate_verdict: **GUARD_FAILED**  pass: False  score: 1.6595
- deltas: `{"P0": {"d_A_inc": 0.9700317460317507, "d_A_last": 2.6999999999999993, "d_F_last": 1.6799999999999997}, "P3": {"d_A_inc": 1.3368805613031611, "d_A_last": 2.41, "d_F_last": 0.8599999999999994}}`
- coverage: `{"P0": "10/10", "P3": "15/20"}`
- vector: `{"P0.d_A_inc": 0.9700317460317507, "P0.d_A_last": 2.6999999999999993, "P0.d_F_last": 1.6799999999999997, "P3.d_A_inc": 1.3368805613031611, "P3.d_A_last": 2.41, "P3.d_F_last": 0.8599999999999994}`

## Failure reason
10ep compliance guard failed: mechanism_evidence

