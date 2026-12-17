# R326 Brain decision — C016 30ep review and C017 diagnostic serialization repair

**Status:** C017 instrumentation repair committed on the isolated feature branch. Awaiting Executor Stage 0 and one diagnostic rerun. No training was launched by Brain.

- Feature branch: `brain/c017-fisher-profile`
- Candidate: `h6_variant=C017`
- Previous integration diagnostic: R325 P0 / 10ep / seed 0, commit `345e7afe3498aa4990d2bdca3868e3d3db9585cf`
- New source includes the diagnostic serialization repair; Executor must resolve and record the actual current branch HEAD before running.

## 1. R325 evidence review

### C016 @30ep

| Protocol | ΔA_last | ΔA_inc | ΔF_last | Brain interpretation |
|---|---:|---:|---:|---|
| P0 | -0.297 ± 0.268 | -0.059 ± 0.045 | +0.727 ± 0.528 | SCREEN_INCONCLUSIVE; all three differences remain below MDE and F_last points the wrong way |
| P3 | +0.743 ± 0.230 | +0.255 ± 0.085 | +0.320 ± 0.756 | SCREEN_PASS for A_last/A_inc only; F_last is seed-variable and 2/3 seeds worsen |

P3's positive 30ep signal is predominantly retention-side (reported R_end +0.733); P0 has a small retention loss (R_end -0.385). The two protocols do not support a claim of protocol-invariant improvement. **Do not authorize C016 200ep.** Do not rerun C016 10ep or 30ep.

The canonical formal acceptance rule remains per protocol: at 200ep × seeds 0/1/2, candidate mean A_last and A_inc must each exceed matched B0, and candidate mean F_last must be lower. R325 does not satisfy this.

### C017 R325 diagnostic

The single P0/10ep/seed0 run completed and shows the C017 trajectory diverging after the first eligible build. The runtime D-trace assertion did not fire, and task-5 P_D_trace matched the C016 R322 same-state value. However, the frozen runner serializes only four old-basis fields from the build record. The C017-specific build fields remained in memory, so the run is **not accepted as complete mechanism evidence**. Its metric result is diagnostic only.

## 2. Brain's GitHub repair

On `brain/c017-fisher-profile`:

1. `LEBTController.glial_diag()` now copies the build-time fields into the task JSONL:
   - `ca_src`, `ca_energy_src`, `c017_fisher_dose_match`;
   - pre/target/post weighted trace terms;
   - expected/actual P_D trace;
   - logit shift;
   - `mask_src`, `shared_effective`;
   - K90 values, profile means, overlap mean and P_D trace.
2. For an eligible C017 build, `glial_diag()` fails closed if required keys are absent, Fisher dose matching is inactive, the expected source/mask is not used, shared routing is active, covariance-derived `slow_ca` is not retained for the cycle profile, or serialized trace values are non-finite/mismatched.
3. The frozen runner now fails closed if C017 has no active controller, no `GLIA_DIAG_PATH`, or JSONL serialization fails.
4. These changes are diagnostics/integrity guards only; they do not alter the C017 mathematical operator.

The key distinction is that the next run must prove each eligible build from the actual JSONL, not infer activation from a successful exit code or from one matching P_D_trace value.

## 3. Executor taskbook — R326

### Track A — closed

C016 P0/P3 30ep × seeds 0/1/2 is complete and reviewed. No further C016 run is authorized in this task. Preserve all R325 artifacts.

### Track B — C017 Stage 0 revalidation

Use a clean, separate worktree of the latest `brain/c017-fisher-profile` HEAD. Do not merge into or modify `executor/h6-autoresearch`.

Run:

```bash
python3 -m py_compile \
  src/approach/h6_invariant_ops.py \
  src/approach/glia61/config.py \
  src/approach/lebt_controller.py \
  src/approach/bicyc_lebt.py \
  tests/test_h6_invariant_ops.py

PYTHONPATH=src python3 -m unittest tests.test_h6_invariant_ops -v
```

Reconfirm:
- clean worktree and exact HEAD;
- source manifest and run_config_hash recomputed from the updated source;
- C017 vs C016 differs only in `use_predictive_fisher_consolidation`;
- C016 still has this flag false;
- normalized official Bayes/Mahalanobis readout;
- `GLIA_LEBT_SHARED=0`, `GLIA_LEBT_SHUFFLE=0`, R1/ECAF/ECAF-R disabled;
- `lambda_bi=2.95`;
- candidate key is only `h6_variant=C017`.

Any failure stops the task before training.

### Track C — exactly one C017 diagnostic rerun

After Stage 0 passes, run exactly:

- P0 / 10ep / seed 0 / C017;
- frozen H6 runner and normalized official readout;
- reuse the matched B0-H6WEIGHT P0/10ep/seed0 baseline;
- no additional candidate keys or hyperparameter changes.

The previous R325 diagnostic is not a substitute because it lacks the serialized build evidence. Give this attempt a new unique run directory; preserve the old run unchanged.

For every eligible build (tasks 5–9), JSONL must contain and pass:

```text
c017_diag_complete=true
old_basis_src=mahalanobis_predictive_fisher
old_basis_geometry=l2_normalized_mahalanobis
ca_src=predictive_fisher_profile_dose_matched
ca_energy_src=slow_ca
c017_fisher_dose_match=true
mask_src=fisher_profile_dose_matched
shared_effective=false
```

Also require finite values for:
- `old_basis_rank`, `old_basis_entropy`;
- `c017_d_trace_extra_pre/target/post`;
- `c017_p_d_trace_expected/actual`;
- `c017_logit_shift`.

Numerical checks:
- `abs(c017_d_trace_extra_post - c017_d_trace_extra_target) <= 1e-5`;
- `c017_p_d_trace_actual` matches `c017_p_d_trace_expected` within `rtol=2e-5, atol=2e-4`;
- covariance-derived cycle profile remains `ca_energy_src=slow_ca`;
- `P_D_trace` is the actual value in the same build record;
- no skipped builds, fallback, NaN, non-finite values, or JSONL serialization warnings.

Recompute canonical A_last/A_inc/F_last/P_w from raw `acc_tag` and verify agreement with summary. This one-cell metric result is diagnostic only; it is not a screening result.

Stop after this single cell. Return full JSONL, run identity, source manifest, config hashes, raw matrix, canonical metrics, logs, and all eligible-build checks.

## 4. Explicit authorization boundary

Authorized now:
- C017 Stage 0 revalidation;
- exactly one C017 P0/10ep/seed0 diagnostic rerun after Stage 0 passes.

Not authorized:
- C017 remaining P0 seeds 1/2;
- C017 P3 seeds 0/1/2;
- any C017 30ep or 200ep;
- any C016 200ep or additional C016 runs.

Brain will inspect the new per-build evidence before authorizing the remaining five 10ep screening cells. R321/R322/R324/R325 artifacts remain append-only and untouched.
