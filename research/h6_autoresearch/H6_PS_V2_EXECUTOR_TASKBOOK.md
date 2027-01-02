# H6-PS v2 — Executor Taskbook (Official Readout Integration)

**Authority:** Research Brain  
**Decision:** `H6_PS_V2_OFFICIAL_READOUT_DECISION.md`  
**Implementation base:** v1 implementation commit `7abd37fb`; create a new isolated branch, never edit v1 or the evidence branch.  
**Current authorization:** CPU/code work and tests only. **No GPU run is authorized.**  
**Candidate ID:** do not invent one; consult live Controller policy/allocation before any experiment.

## 0. Why this is a new candidate

The evidence audit establishes that the formal runner's `patch_eval_official()` bypasses `bicyc_lebt.Appr.eval` and ultimately invokes `bicyc.Appr.eval` for both LEBT-active and inactive cases. Thus v1's injection in `_evaluate_raw_gate` never participates in official `acc_tag`. The v1 Stage 1 matrix is not a measurement of the Sidecar intervention.

This task changes the formal readout integration and recalibrates all Gaussian gate/score-scale quantities in the official geometry. It is a new architecture/source identity. Do not patch v1 in place or describe v1's Stage 1 as a Sidecar pass/fail.

## 1. Hard boundaries

1. Preserve the official runner `patch_eval_official()`, H6 training, LEBT/APG, Gaussian transport, B0, frozen hashes and identity pins.
2. Do not change LEBT onset, force an active mode, or route around the official runner.
3. Do not change the official distance arithmetic, normalization, covariance estimation, argmin behavior, metric update, offsets or return tuple.
4. Do not inject into `_evaluate_raw_gate`, `bicyc_lebt.Appr.eval`, runner outputs or a separate acceptance harness.
5. No replay, old-task image access, future data, test labels, test-as-validation or task-ID inference.
6. All sidecars execute for every query; each writes only to its own global class columns.
7. Freeze sidecar weights, buffers, prototypes and within-sidecar margin calibration after their task. Later boundaries may update only H6-derived gate and official-score-scale metadata.
8. Default-off must preserve exact bitwise H6 parity and allocate/write no SidecarBank.
9. No GPU until CPU Stage 0 passes, Brain reviews the report, Controller ownership is clear, and Brain explicitly releases the run.

## 2. Branch and preflight

- Create a new branch from `executor/h6-ps-v1` @ `7abd37fb`; do not push changes to that branch.
- Record exact HEAD, clean status, source manifest, frozen base hash and all identity pins.
- Read live Controller state, heartbeat, policy hash and GPU ownership. Record them; do not rely on stale summaries.
- Re-read `H6_PS_EVAL_PATH_AUDIT.md` and the official runner/base eval on the selected commit.
- Verify MRO and both patched branches reach `bicyc.Appr.eval`.
- Verify the target configuration uses the Bayes classifier. If `classifier=linear` can be selected, stop and ask Brain; do not silently omit Sidecar fusion.
- Confirm `self.is_normalization`, `self.means`, `self.covs`, `self.covs_inverted`, `task_offset`, `classes_in_tasks`, and run-directory persistence semantics.
- Verify v1's sidecar persistence can be reused without loading incompatible raw-gate `alpha/gamma/A_t` as v2 calibration.

Preflight failure means stop before editing.

## 3. Required implementation changes

### 3.1 Official injection point

Modify `src/approach/bicyc.py::Appr.eval`.

In the Bayes branch, retain the original calculation of `dist` exactly. Immediately before predictions:
- Define `ell_H = -dist`.
- If H6-PS is enabled and a bank is present, call the bank with raw `images`, current raw H6 `features`, official distance geometry/state, and seen-class count. Do not pass `t`, `task_id`, or current task.
- Obtain `delta` with shape `[batch, num_seen_classes]`.
- Compute `ell_fused = ell_H + delta`.
- Use `argmax(ell_fused)` for task-agnostic prediction.
- Use `argmax(ell_fused[:, offset:offset+n_task]) + offset` for task-aware prediction.

This is decision-equivalent to `argmin(dist - delta)`. Do not change the `classifier=linear` branch; fail preflight if it is the target path.

The no-bank / flag-off branch must execute the old `argmin(dist)` code unchanged. Prefer a separate guarded branch so no new floating-point op touches legacy tensors.

Do not edit `fsccl74/run_h6_reset.py`; the existing patch must remain intact and both of its branches must naturally reach the new base-readout hook.

### 3.2 SidecarBank inference interface

Update `src/approach/h6_plasticity_sidecar.py`:
- The public inference method must not accept task index or task ID.
- Evaluate every stored sidecar on each raw image batch.
- Return a dense residual matrix aligned to global class indices; zero outside owned columns.
- Use the official Bayes distance routine/transform, not raw+Ca gate distances.
- Keep sidecar encoders independent of H6 features. H6 features are used only for Gaussian gate and score-scale calculations.

### 3.3 Official geometry for gate calibration

Let `T(z)` be exactly the official transform used by `bicyc.Appr.eval`: L2 normalization if `self.is_normalization` is true, identity otherwise.

For every seen class j, define the official distance:
`dO_j(z) = (T(z)-T(mu_j))^T covs_inverted[j] (T(z)-T(mu_j))`.

Use the same tensor arithmetic and class ordering as the official readout. Synthetic Gaussian samples are drawn in the stored raw H6 feature space and then passed through T and this official distance routine. No Ca factor is used.

For sidecar t:
- `C_t`: its owned global class set.
- `N_t`: all currently seen classes outside C_t.
- `u_t(z) = min_{j in N_t} dO_j(z)`.

At every task boundary, after H6's Gaussian update:
1. Deterministically sample null features from every class in N_t; pool their `u_t` values and set `alpha_t = Q99(null)`.
2. For each owned class c separately, deterministically sample features from its H6 Gaussian and compute `gamma_t,c = Q50(u_t(owned_c))`.
3. Gate validity is class-specific: if `gamma_t,c <= alpha_t + eps`, disable only class c. Otherwise `g_t,c(z)=clip((u_t(z)-alpha_t)/(gamma_t,c-alpha_t+eps),0,1)`.
4. If N_t is empty, set the gate to one for owned classes.
5. Recalibrate every stored sidecar after every H6 Gaussian update, including newly seen classes in N_t. Do not alter old sidecar weights/prototypes/margin calibration.

This replaces v1's pooled `gamma_t=Q50(u_t(owned)` across all owned classes. Do not use per-protocol or per-task thresholds. Keep alpha quantile at 0.99 and the class-specific owned quantile at 0.50; do not tune quantiles in this task.

### 3.4 Official score scale and residual

For each sidecar, use deterministic owned-class Gaussian draws and official H6 logits `ell_H(z)=-dO(z)`. Define:
`A_t = median_z [Q90_c(ell_H,c(z)) - Q10_c(ell_H,c(z))]`.

Recompute A_t at every task boundary for every stored sidecar. Require finite, positive scale; otherwise fail closed for that sidecar and record the reason.

For each valid owned class:
`delta_t,c(x) = 0.5 * A_t * g_t,c(z_H(x)) * r_t,c(x)`.
Residual is zero for invalid classes and all non-owned columns. Keep coefficient 0.5 fixed and shared by P0/P3. Do not add task bias or directly modify old-class columns.

### 3.5 Covariance telemetry and numerical safety

At each boundary, record per-class:
- covariance eigenvalue min/max, condition number and effective rank;
- finite/SPD/factorization checks;
- official-distance quantiles for owned and null draws;
- `alpha_t`, every `gamma_t,c`, gate-validity flags;
- synthetic null and owned gate-open fractions (explicitly label these as quantile-derived diagnostics, not real-image safety metrics).

Use fp32 for synthetic sampling and distance calibration, local RNG generators only, and no global RNG mutation. Preserve deployed official scoring arithmetic. Fail closed on non-finite, non-SPD or failed-factorization cases. Do not add a condition-number cutoff or change covariance regularization without a separate Brain decision.

## 4. Mandatory tests

Extend existing tests; all are required before Stage 0 sign-off.

1. **Official runner reachability:** test the actual `patch_eval_official()` dispatch for both `lebt_active=False` and `True`; prove the base `bicyc.Appr.eval` hook is reached and the SidecarBank is called exactly once per eval batch.
2. **Default-off bit parity:** compare old and new code on fixed state/images through the formal runner; exact matrix and tensor equality; no SidecarBank allocation or files.
3. **Official score correctness:** with fixed tensors, compare helper `dO` to the original base eval distance exactly for normalized and non-normalized modes.
4. **Fusion placement:** residual is added after official distance construction and before both predictions; both predictions derive from the same fused logits; returned tuple and metric updates unchanged.
5. **No task ID:** SidecarBank inference signature excludes task index/task ID; all sidecars execute for every query and only owned columns receive residuals.
6. **Class-specific gate:** toy Gaussian tests demonstrate one owned class can fail closed while another class in the same sidecar remains enabled; pooled gamma is not used.
7. **Official-geometry calibration:** synthetic draws are transformed and scored by the exact official distance routine; test alpha, per-class gamma, gate ordering and deterministic repeatability.
8. **Score scale:** A_t is derived from official negative distances, finite/positive checks work, and residual units are correct.
9. **Freeze and no replay:** old sidecar model tensors, buffers, prototypes and margin calibration remain unchanged across later task training; only gate/scale metadata changes; only current-task train/validation data are accessed.
10. **Persistence:** round-trip all model and calibration state; checksums and schema validated; v1 raw-gate calibration is not silently loaded as v2.
11. **Identity/config isolation:** H6_PS enables only the Sidecar feature; frozen base hash, official B0 and identity pins unchanged.
12. **Determinism/RNG:** fixed seeds reproduce all calibration; local sampling does not perturb global training RNG.
13. **Resource budget:** parameter/FLOP limits from v1 taskbook remain in force; profile aggregate P3 sidecars on CPU where possible; GPU profiling remains pending until separately authorized.

## 5. Stage 0 deliverables — CPU only

- Clean committed implementation branch and source manifest.
- Preflight table with exact commit/function paths/MRO/patch dispatch.
- Exact default-off bit parity through official runner.
- Test report for all items above.
- Official-geometry calibration unit-test report.
- Sidecar parameter count, P3 total parameter estimate, FLOP estimate and checkpoint-size estimate.
- A small deterministic toy example proving class-local fail-closed behavior.
- No GPU jobs, no candidate experiment, no change to v1/evidence branches.

**Stop and return to Brain** on any test failure, parity mismatch, uncertain runner dispatch, identity drift, leakage, task-ID inference, or unverified persistence.

## 6. After Stage 0

Do not start a 30ep diagnostic. If Stage 0 passes, send the complete report and wait for Brain's review and explicit GPU release. The next experiment, if authorized, is a new v2 **10ep P0/P3 seed0** official-runner screening against exact paired official B0. Only if both protocols pass the live promotion gates may a 30ep stage be considered. Do not reuse v1's 10ep metrics as v2 metrics or as a Sidecar baseline.
