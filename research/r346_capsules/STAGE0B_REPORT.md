# R346 Stage 0B — live capsule capture smokes

**Verdict: `PASS_CAPSULE_PIPELINE`.** Two 10ep diagnostic captures only (P0/P3, QMC-GC, seed 0, R344 settings). No 30ep/200ep, no DSP loss, no B0, no hyperparameter search.

## 1. Runs and preservation

- Valid runs at executor HEAD `b84ecc31fa921d1be2592b73a4bdfac7c2a127b2` (includes the fingerprint-writer hotfix; parent `9a418a6`, PR #36 merged at `8a6048e`). Clean tree.
- P0: first attempt failed before training because P0/P3 shared a run_id (same seed/config/tag); preserved as `outputs/logs/run_P0_attempt1_collision.log`. Successful retry used protocol-specific tag `R346S10QMC_GC_CAPSULE_P0_V2`.
- P3: `R346S10QMC_GC_CAPSULE_P3_V2`. Both use N=10000, S=64, full covariance, Bayes, normalize on, lambda_bi=2.95, 10ep total, seed 0. Logs + manifests in `outputs/`.

## 2. Capsule verification (`outputs/stage0b_verification.json`)

| protocol | capsules | complete | paired class coverage | wrapped-A fingerprint | readout score finite | canonical identical to R343 capture-off | raw acc_tag SHA256 identical | capsule bytes |
|---|---:|---|---|---|---|---|---|---:|
| P0 | 9 | yes | yes | match | yes | yes | yes | 48,172,614 |
| P3 | 19 | yes | yes | match | yes | yes | yes | 76,102,978 |

Every emitted boundary capsule is complete, hash-verified, and contains paired `z_old/z_new/labels` covering the expected current-task classes; no images or filesystem paths are stored. Reconstructed wrapped-A fingerprint matches the manifest field; R345 score helper reconstructs finite scores from capsule state with identical argmax (Stage 0A proved ≤1e-6 live parity). Most importantly, canonical A_last/A_inc/F_last and the raw `acc_tag` SHA256 are **identical** to the corresponding R343 capture-off QMC-GC seed-0 runs, showing the opt-in capture did not change training state, RNG, or outputs.

## 3. Stage 0A summary (`outputs/stage0a_tests.log`)

83/83 tests OK: capture off/on RNG/params/buffers/loss/gradient invariance; paired feature shape/coverage/no-graph; wrapped-A reconstruction; R345 score parity; manifest hash/atomic/partial-write; no images/paths; historical bundle loader smoke (format only). The fingerprint-writer hotfix `b84ecc3` fixed flattened adapter-state key detection before the valid smoke runs; no behavior change.

## 4. Handoff

`PASS_CAPSULE_PIPELINE`: exact P0/P3 capsules now exist for Brain's offline teacher-reliability, score-profile, and A-only gradient analyses. Capability is diagnostic sidecar only; no DSP implementation, Ca repair, QMC-GC tuning, or benchmark promotion occurred. Stop and return to Brain.
