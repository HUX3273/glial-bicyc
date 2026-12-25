# C036: Decision-aware Mahalanobis self-distance gauge on the old-class readout covariance

**Scientific hypothesis.** The recurring old-class terminal-coverage collapse
(C015/C035 30ep: P0 5/10, P3 13/20, P0 d_F_last=-0.43) is partly caused by
per-class Mahalanobis **self-distance mis-calibration**: as old covariances are
re-transported through A_g, each readout covariance `S_c` drifts so the expected
self-distance `E_{x∼c}[(x-μ_c)ᵀS_c⁻¹(x-μ_c)]` departs from the feature dimension
`D`. Re-pinning it to `D` via a per-class scalar gauge on the **readout inverse
covariance only** (eval-time, training untouched) should restore a calibrated
decision boundary and lift terminal coverage without harming plasticity.

**Failure model & historical evidence.** C035's 30ep `acc_tag` matrices are
**identical cell-for-cell to C015** (P0 and P3) — its reactivation-Ca gate was
mathematically **inert**, because `ca_protect_gate` is min-max normalized and
clamped to `[0.92,1]` (β=0.08), able to flip an argmax only when competing raw
distances lie within ~8.7%. C016's scalar covariance gauge on the QMC sampling
cloud was active yet *reduced* 10ep coverage — scalar scale on the cloud is the
wrong lever and cloud perturbation harms A-map learning. C015 30ep shows broad
per-task terminal losses and strong old-class covariance-trace growth with flat
between-class scatter (old SNR 0.525→0.265 on P0). The live, untouched decision
variable is the per-class Mahalanobis normalization in the LEBT raw readout.

**Mechanism & mathematical design.** For a calibrated Gaussian,
`E[(x-μ_c)ᵀΣ_c⁻¹(x-μ_c)] = D`. After transport the readout uses
`S_c = norm_cov(sym(shrink_cov(Σ_c,3))) ≠ Σ_c`, so `E[dist_c] = tr(S_c⁻¹Σ_c) ≠ D`.
Define `g_c = tr(S_c⁻¹Σ_c)/D`, clamp to `[0.25,4]`, and set the readout inverse
covariance to `S_c⁻¹/g_c`, which re-pins `E[dist_c]=D` exactly
(`tr((g_cS_c)⁻¹Σ_c) = (1/g_c)·g_c·D = D`). The gauge is **scale-invariant**
(invariant to `Σ_c→kΣ_c`), so it corrects the shrink/normalize-induced *shape*
distortion, not C016's scalar scale. Applied uniformly to all seen classes (no
age/task/protocol conditioning); new classes have `g_c≈1`.

**Causal path & non-redundancy.** Eval-only: `means`, `covs`, `covs_inverted`,
A-map, LEBT/APG/PGQ state and all losses are byte-identical to C015. Unlike C016
it never touches the sampling cloud; unlike C035 it is a per-class **absolute**
logit rescale (factor in `[1/4,4]`), not a bounded 8% ranking tweak, so it is
non-inert by construction. It touches no gradient, routing, or APG weight.

**Difference from failed candidates.** Not a covariance-cloud gauge (C016), not
a Ca distance gate (C035), not an APG/basis/transport modification
(C007–C012, C017, C026–C034). It is the first candidate to calibrate the
**eval-time readout decision geometry** directly while leaving the entire
training path frozen.

**Falsifiable predictions.** (1) With `g_c` non-unit and active, 10ep terminal
coverage ≥ C015's P0 8/10, P3 16/20, else the mechanism is falsified at
screening. (2) If `g_std≈0 ∧ g_mean≈1` the distortion is absent and the
mechanism is vacuous. (3) **Long-horizon**: the gauge must keep P0 `d_F_last>0`
and coverage ≥8/10, ≥16/20 at 30ep and 200ep; a 10ep gain followed by a 30ep
sign flip (as in C015/C035) falsifies the robustness claim. (4) Plasticity
(A_inc, taw) must not drop despite eval-only isolation.

**Verification plan.** Unit tests assert: identity gauge when `S_c=Σ_c`; exact
repair of a known scale distortion (`tr(covs_inverted_readout·Σ)=D`); clamp and
fallback behaviour; readout argmin follows the calibrated matrix only when the
flag is on; flag-off bit-identity; training state untouched; no forbidden
conditioning. jittor_env dispatch smoke asserts that each per-boundary record in
`diag/lebt_s{seed}.jsonl` contains finite `c036_selfdist_gauge_*` fields and
increments the generic `lebt` line count. The card mechanism contract is
`activation_counts=["lebt","apg","pgq","pgq_eval"]`, `effect_counters={}`; the
custom JSONL fields are for evidence audit, not `diag_counts` lookups.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Old-class terminal-coverage loss is partly caused by per-class Mahalanobis self-distance mis-calibration after A-map transport (E[dist_c]!=D). Re-pinning E[dist_c]=D via a per-class scalar gauge g_c=tr(S_c^-1 Sigma_c)/D on the eval-time readout inverse covariance (clamped [0.25,4], training untouched) restores calibrated decision boundaries and lifts coverage without harming plasticity.", "falsifier": "Falsified if (a) with g_c non-unit and active, 10ep coverage does not beat C015's P0 8/10 and P3 16/20; (b) g_std~0 and g_mean~1 everywhere (distortion absent); (c) long-horizon 30ep/200ep P0 d_F_last<0 or coverage collapse despite 10ep gains; (d) A_inc/taw drops despite eval-only isolation.", "activation_counts": ["lebt", "apg", "pgq", "pgq_eval"], "effect_counters": {}} -->

## Engineering verification record (outer Research Engineer)

Base SHA: `4b4a073d436ca4773c85dca688c003deb32b9184`.
- Worktree files delivered: 9 payload files; remote SHA256 manifest check `sha_checked=9`, `sha_mismatch=[]` on a fresh `git archive 4b4a073d436ca4773c85dca688c003deb32b9184` unpack on the CPU server (jittor_env, `CUDA_VISIBLE_DEVICES=""`).
- Test round 1 (`_test_evolve_C036_01_1db77689_1.log`): C036 suite 8/8 OK; `tests/test_r342_1_readout_parity.py` errored on a duck-typed `DummyAppr` lacking the new method -> source-side `getattr` guard added (A-class, disabled path unchanged).
- Test round 2 (`_test_evolve_C036_01_1db77689_2.log`, `_evidence_evolve_C036_01_1db77689/server_test_round2.json`): `python -B tests/test_h6_c036_readout_selfdist_gauge.py -v` rc=0, Ran 8 tests, OK; 10 regression files rc=0 (test_h6_c015_support_pold_calibration.py, test_r341_pgq.py, test_r342_1_readout_parity.py, test_h6_invariant_ops.py, test_r352_readout_scope.py, test_scope_inert.py, test_h6_c009_separability_apg_exposure.py, test_apg_refresh_cadence.py, test_r343_stage1_wiring.py, test_lamb_inert.py).
- Pre-existing baseline condition: `tests/test_h6_ar_foundation.py` rc=1 on the candidate and rc=1 on the untouched base `4b4a073d436ca4773c85dca688c003deb32b9184` (same single `asdict(H6-AR) != asdict(QMC-GC-C003)` failure introduced by C015 before this task); not modified.
- Logs: `D:/Desktop/H6 generalization/_test_evolve_C036_01_1db77689_1.log`, `D:/Desktop/H6 generalization/_test_evolve_C036_01_1db77689_2.log`; manifest: `D:/Desktop/H6 generalization/_test_evolve_C036_01_1db77689_payload.sha256.json`; evidence dir: `D:/Desktop/H6 generalization/_evidence_evolve_C036_01_1db77689/`.
