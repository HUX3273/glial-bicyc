# H6-PS v2 — Official Readout Integration Decision

**Decision authority:** Research Brain  
**Status:** Architecture decision; no implementation or GPU run authorized by this document alone.  
**Evidence:** `evidence/H6-PS-GATE-FORENSICS` @ `baa180fe`  
**v1 implementation:** `executor/h6-ps-v1` @ `7abd37fb`  
**v1 strict diagnostic capture:** `executor/h6-ps-diag` @ `e860b084`

## 1. Binding decision

**Choose architecture correction into the official L2-normalized Bayes readout. Do not use a separate non-official evaluation harness as the primary path.**

The formal acceptance metric is the `acc_tag` matrix produced by `fsccl74/run_h6_reset.py`. The evidence audit proves that its `patch_eval_official()` monkey-patch routes both `lebt_active=True` and `False` through `bicyc.Appr.eval`; the raw-gate route `bicyc_lebt.Appr._evaluate_raw_gate` is unreachable under that runner. A harness which bypasses this patch would measure a different readout and cannot establish official candidate performance.

Consequently:
- v1's Stage 1 matrices are valid measurements of the unchanged H6 official path, but **not measurements of H6-PS fusion**.
- Do not call v1 an algorithmic success or failure based on those matrices. Its intended intervention was absent.
- Do not run v1 at 30ep. Its formal fusion path remains unreachable at every budget.
- Do not modify LEBT onset or force `lebt_active` to route around the runner.
- A separate raw-gate harness may be used only as a clearly labelled supplementary diagnostic, never as acceptance evidence.

## 2. Exact injection point

The runner patch in `fsccl74/run_h6_reset.py::patch_eval_official` calls the superclass evaluation method when LEBT is active. The MRO resolves this to `bicyc.Appr.eval`. When LEBT is inactive, the original LEBT eval path also delegates to the same base method. Therefore the stable, shared injection point is:

**`src/approach/bicyc.py::Appr.eval`, after the official Bayes distance matrix is computed and before `argmin` produces either task-agnostic or task-aware predictions.**

For the Bayes classifier:
- Preserve the official feature and mean normalization behavior exactly (`self.is_normalization`).
- Preserve the official quadratic distance arithmetic using `self.covs_inverted`.
- Define official H6 logits as `ell_H = -dist_official`.
- Obtain a sidecar residual from the bank using raw images and the current official-readout geometry; do not pass task index or task ID into the bank.
- Compute `ell_fused = ell_H + delta`.
- Derive both task-agnostic and task-aware predictions from the same `ell_fused` (equivalently `argmin(dist_official - delta)`).
- Keep metric updates, offsets, return tuple and official runner patch unchanged.
- If H6-PS is off or no bank exists, execute the original path bit-for-bit. The `classifier=linear` path is not silently supported; fail preflight if the target H6 configuration can enter it.

Do not inject into `bicyc_lebt.Appr.eval`, `_evaluate_raw_gate`, or the runner's returned metric tuple.

## 3. v2 score and gate must be calibrated in the official geometry

The v1 gate and score scale were defined for raw-feature Mahalanobis + Ca-protection logits. They are not valid calibration constants for the official normalized L2 Bayes readout. v2 must recompute them; do not carry over v1 `alpha`, `gamma`, or `A_t` values.

Let the exact official distance used by `bicyc.Appr.eval` be

`d_j^O(z) = (T(z)-T(mu_j))^T covs_inverted[j] (T(z)-T(mu_j))`,

where `T` is exactly the official readout transform: L2 normalization when `self.is_normalization` is true, identity otherwise. Synthetic samples are drawn in the stored raw H6 feature space, then passed through the same `T` and same official distance routine. No Ca factor is applied because it is absent from the official score.

For sidecar t with owned global classes `C_t`, define `N_t` as all currently seen classes outside `C_t` and

`u_t(z) = min_{j in N_t} d_j^O(z)`.

At each H6 task boundary:
1. Draw deterministic null samples from each non-owned class Gaussian and compute pooled `alpha_t = Q99(u_t(null))`.
2. For each owned class c separately, draw deterministic samples from its H6 Gaussian and compute `gamma_{t,c} = Q50(u_t(owned_c))`.
3. The class-specific gate is valid only when `gamma_{t,c} > alpha_t + epsilon`; otherwise only class c is fail-closed.
4. For valid classes, `g_{t,c}(z)=clip((u_t(z)-alpha_t)/(gamma_{t,c}-alpha_t+epsilon),0,1)`.

This replaces the v1 pooled owned median `gamma_t`. It is the minimal direct response to the measured aggregation failure: a pooled median must not close every class when some owned classes have `gamma_{t,c} > alpha_t`. The pooled null threshold remains a conservative common false-open reference. Report the per-class gates and null/owned synthetic diagnostics; do not treat their quantile-defined open fractions as independent evidence of real-image safety.

For each sidecar, calibrate its H6 score scale from the official logits, not raw+Ca logits:

`A_t = median_z [ Q90_c(ell_H,c(z)) - Q10_c(ell_H,c(z)) ]`

using deterministic owned Gaussian draws and the current official distance routine. Then the initial fixed fusion remains

`delta_{t,c}(x) = 0.5 * A_t * g_{t,c}(z_H(x)) * r_{t,c}(x)`, for c in C_t,

and zero outside the sidecar's owned classes. Keep 0.5 common across P0/P3; do not tune it in this implementation task.

### Covariance reliability

P3's condition number and effective-rank degradation are real warning signals. The gate must use the exact deployed official distance so it does not calibrate against a different metric. Record per-class covariance eigenvalue range, condition number, effective rank, finite/SPD checks and resulting distance quantiles at every task boundary. Fail closed for non-finite, non-SPD or failed-factorization cases. Do not invent a condition-number cutoff in this implementation task; report the observed distribution and let a later evidence-based decision set any regularization change. Do not alter H6 covariance estimation or official readout arithmetic.

## 4. Invariants

- Sidecar raw-image encoder, current-task-only training, no replay, no test labels, no future data, no task-ID inference.
- Every stored sidecar is evaluated for every query.
- Sidecar parameters, buffers, prototypes and margin calibration freeze after their task; only H6-derived gate/score-scale metadata may be recalibrated at later boundaries.
- H6 training, LEBT/APG, Gaussian transport, official B0, frozen hashes and identity pins remain unchanged.
- No runner monkey-patch changes, no onset changes, no second metric definition.
- Default-off is bit-identical to the matched H6 reference.
- Preserve raw matrices, per-task acquisition/terminal deltas and tail diagnostics.

## 5. Experimental status and next gate

The v1 10ep evaluation is **path-invalid for evaluating the Sidecar intervention**, not an algorithmic gate failure. The v1 raw-gate implementation is not eligible for a 30ep run.

v2 is a new architecture/config/source identity. It must complete a fresh CPU Stage 0, including exact default-off parity through the patched official runner, proof that the bank is called from the official base readout, and tests for both argmin-equivalent predictions. Only after Brain review and explicit GPU release may it run the ordinary staged protocol: 10ep P0/P3 seed0 first, then 30ep only if both protocols pass the live promotion policy. No direct 30ep diagnostic shortcut.

No candidate number is assigned here. Read the live Controller policy and obtain any required candidate allocation before an experiment. This document authorizes design/CPU implementation work only; it does not authorize GPU use.
