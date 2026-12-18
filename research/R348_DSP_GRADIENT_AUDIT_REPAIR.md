# R348 — R347 DSP offline audit repair (no training)

**Parent Executor HEAD:** `eb6121440a3981e0c8feb4a32df69cd000cf6cf1`.
**Purpose:** repair invalid R347 measurement code before accepting or rejecting the DSP hypothesis. This is not a DSP-v2 proposal.
**Authorization:** offline analysis of immutable R346 capsules only. No training, no DSP loss implementation, no optimizer step, no B0/10ep/30ep/200ep, no Ca-gate/QMC-GC change.

## 1. Brain ruling: R347 result is not a valid gradient-path falsification

R347's profile-drift observation is supported: its `stage0b_boundary_metrics.csv` reports 1/C-normalized profile MSE above the 1e-3 floor on all 26 valid boundaries, with mean about 0.109. The exact A fingerprint and QMC-GC Z hash match, and the post-moment reconstruction error is <=4e-6.

However, source inspection of `research/r347_offline/scripts/dsp_offline.py` found three defects that invalidate key interpretations:

### Defect A — the finite-difference parameter update is not `theta - epsilon * grad`

The script flattens all parameter gradients into `g_full`, then runs:

```python
for p, gg in zip(A2.parameters(), g_full):
    p.data.sub_(1e-3 * gg / (g_full.norm() + 1e-12))
```

`gg` is one scalar from the flattened vector, broadcast over every element of one parameter tensor. It is not the matching gradient tensor. Therefore `held_direction_delta` does not measure the directional derivative along `-g_DSP`. The reported 12/23 (or CSV-recomputed 11/23; see reconciliation below) sign count cannot falsify the gradient direction.

### Defect B — the post-perturbation evaluation freezes stale student statistics

The full DSP gradient includes both:

- query path: `A(u)` in the deployed readout;
- statistics path: `A`-dependent transported means, covariances and inverse covariances.

But R347 evaluates the perturbed A using `means_S.detach()` and `invs_S.detach()` from before the perturbation. This evaluates a different function from the closed-loop objective whose gradient was computed. Every perturbed evaluation must recompute the student moments and precision matrices from the fixed fit-node set under the perturbed A.

### Defect C — teacher top-1 is group detection, not generating-class accuracy

`profile_metrics()` currently defines:

```python
tp_t = te.argmax(-1)
teacher_top1 = (tp_t < old_n).float().mean()
```

This only asks whether the winner belongs to the old-class block. It does not ask whether the predicted class equals the Gaussian component that generated the query. The same applies to `student_top1`. Thus the report's teacher reliability claim (23/26 boundaries) is not an old-class classification-accuracy estimate. Preserve this quantity under the explicit name `old_block_win_rate`; compute true `generating_class_top1` by carrying the source class index through query generation and comparing `argmax(scores)` to that index.

## 2. Additional metric-contract inconsistencies to repair

1. `gamma_half_frac` compares `max|q(s_student)-q(s_teacher)|` (normalized profile coordinates) against half the **raw-score** top-two margin `gamma(s_teacher)`. These are different units. Compute `gamma_q` from the teacher's normalized centered profile `q(s_teacher)` and test `||q_s-q_t||_infinity < gamma_q/2`. Keep the old raw-margin statistic only as a clearly named diagnostic; do not call it the theorem's sufficient condition.
2. `centered_score_rms` in the CSV is computed from raw centered scores, and grows to hundreds on later tasks. The report's statement that centered RMS is about 0.28–0.30 is not describing that same field. Report both `raw_centered_score_rms` and `normalized_profile_rms`; verify the latter is near 1 by construction. Do not conflate them.
3. Recompute the directional sign count directly from `stage0c_gradient_metrics.csv`. The checked-in rows appear to contain 11 negative and 12 positive `held_direction_delta` values, whereas the report says 12/23 negative. The corrected run must generate report summaries from the saved rows programmatically.
4. R347's `base` gradient must be checked against the exact resolved adapter objective. In `_adapt_routed`, the active adapter objective is `MSE(A_g(z_old), z_new)` plus `alpha * loss_ac` when alpha>0, plus any enabled engram/ECafr terms. Read the exact resolved config and active flags from the capsule/run manifest. Do not silently hard-code `loss_ac(..., 1.0)` or omit an active term. If the base objective is exactly the two-term H6 objective, prove that from config and source.

## 3. Required mathematical contract

Let `theta` denote only the parameters of the saved A adapter, and let `F_fit` be a fixed deterministic set of old-Gaussian fit nodes. For each theta, compute the deployed student Gaussian state:

\[M_+(\theta)=\operatorname{Moments}(A_\theta(F_{fit})),\qquad R_+(\theta)=\operatorname{Precision}(M_+(\theta)),\]

using the exact R344/QMC-GC node design, covariance estimator, `shrink_cov(cov,3)`, normalization and inverse convention. The teacher state is frozen.

For query points `U`, define:

\[J_U(\theta)=\frac{1}{|C_o|KC}\sum_{c,k}\|q(s_+(A_\theta(u_{ck});M_+(\theta),R_+(\theta)))-q(s_-(u_{ck}))\|_2^2.\]

Every evaluation of `J_U(theta)` must recompute `M_+(theta),R_+(theta)` from `F_fit`. No stale precision or means are allowed after changing theta.

### 3.1 Gradient integrity

- Use `torch.autograd.grad(J_train, tuple(A.parameters()), allow_unused=False)` and retain a per-parameter gradient list with exactly matching shapes.
- Do not flatten until after gradient calculation for reporting. If a flattened vector is used for cosine/norm, implement a separate helper to unflatten it exactly and test round-trip equality.
- No backbone, D, router, Gaussian teacher or readout parameter may be trainable.
- Verify the analytic directional derivative `-||g||` for the same objective before doing finite differences.
- Finite-difference update must be `p_new = p - epsilon * g_p / ||g||` for each corresponding parameter tensor `p,g_p`; test on a tiny quadratic where the expected derivative is known.

### 3.2 Separate optimization consistency from generalization

Use three disjoint deterministic support-node sets derived from run seed and feature dimension, never protocol/task ID:

- `F_fit`: estimates the student transported Gaussian state and is held fixed across evaluations;
- `U_train`: computes the DSP gradient;
- `U_hold[r]`: at least four independent held-out scrambled designs (or independent deterministic normal draws) for directional generalization.

First verify on `U_train` that the exact gradient direction decreases `J_Utrain(theta)` for a small-step range, with moments recomputed. This is an implementation/derivative consistency check, not scientific evidence.

Then evaluate `J_Uhold[r](theta - epsilon*g_hat)` minus `J_Uhold[r](theta)` for a preregistered epsilon sweep, always recomputing student moments from `F_fit`. Report central finite-difference slopes as well as one-sided deltas. Use class-level paired bootstrap or per-class means; do not treat individual support points as independent tasks. A mixed held-out result is `INCONCLUSIVE`, not automatically proof of failure. Do not tune epsilon per task.

### 3.3 Exact adapter base objective

Reconstruct the active A adaptation objective from the actual `_adapt_routed` code and each run's resolved config:

\[J_{A0}=\operatorname{MSE}(A(z^-),z^+) + \alpha L_{AC}(A(z^-);\beta) + \mathbf{1}_{engram}\lambda_{eng}L_{engram}(A) + \mathbf{1}_{ECafr}L_{ECafr,A}.\]

This is a diagnostic comparison only. Include every term actually active and no inactive term. Report individual component gradients and their combined gradient. Verify config values, warm-start adapter identity and A wrapper P_A.

## 4. Stage 0A — script and evidence audit

1. Pin Executor branch at `eb6121440a3981e0c8feb4a32df69cd000cf6cf1`; if moved, stop and report.
2. Preserve R347 outputs immutable. Hash all source scripts, JSON and CSV inputs.
3. Write unit tests for (a) per-parameter gradient unflatten round trip, (b) a known quadratic directional derivative, (c) recomputation of moments after parameter perturbation, (d) generating-class labels through query reshape, (e) normalized-margin units, and (f) summary counts generated from CSV rows.
4. Recompute Stage 0B teacher metrics with correct generating-class labels and corrected `gamma_q`; do not alter the R346 capsule data. Report old-block win rate separately.
5. Validate that `profile_mse` remains invariant to multiplying all raw scores by a positive scalar (up to epsilon effects), and that normalized profile RMS is one (within numerical tolerance).
6. Reconcile the report-vs-CSV discrepancy in directional signs and RMS. Any remaining mismatch blocks Stage 0C.

## 5. Stage 0B — corrected offline gradient audit

Only if Stage 0A tests pass:

1. Run the corrected analysis over all valid R346 boundaries; task1 remains `PRESTATE_UNAVAILABLE`.
2. Use the same exact A adapter, old/new Gaussians, Z design and QMC reconstruction; verify all hashes and A fingerprints.
3. Calculate true teacher and student generating-class top-1 on held-out old Gaussian support. Report separately: (i) within-old-class accuracy, (ii) old-block win rate, (iii) new-class takeover, (iv) teacher/student agreement.
4. Compute profile discrepancy and normalized margin guarantee using consistent `q` units.
5. Calculate the full A-only DSP gradient with query and statistics paths. Compare to exact active A0 gradient; report per-component norms, total norm, cosine and ratios.
6. Perform train-objective derivative consistency and held-out directional generalization exactly as §3.2. Report all boundaries, four or more held-out designs per boundary, finite-difference epsilon sweep and class bootstrap uncertainty.
7. Check whether the DSP direction worsens true generating-class accuracy, old-to-new takeover or the original paired-feature objective.
8. Report P0/P3 separately. These are single-seed (seed0) offline diagnostics; do not claim seed-level statistical generality.

## 6. Stop codes

- `PASS_DSP_OFFLINE_FEASIBILITY`: implementation checks pass; teacher true generating-class performance is not worse than student on valid support; score drift is above numerical floor; exact train objective derivative is correct; held-out directional slopes are consistently negative across the predeclared design/uncertainty criterion; no material harm to generating-class correctness or A0.
- `FAIL_TEACHER_UNRELIABLE`: corrected true generating-class metrics show the teacher is reliably worse than the student.
- `FAIL_SCORE_ALREADY_CLOSED`: corrected normalized profile drift is at numerical floor.
- `FAIL_GRADIENT_PATH`: corrected full closed-loop gradient is zero/nonfinite, fails train-objective derivative consistency, or consistently fails held-out directional improvement under the predeclared criterion.
- `INCONCLUSIVE`: mixed held-out slopes, insufficient valid boundaries, or class-bootstrap uncertainty overlaps zero.
- `BLOCKED_IMPLEMENTATION`: code/metric/hash invariants do not pass.

Regardless of result, no DSP training loss is authorized. Return CSVs, JSON, source hashes, tests, report and a clear per-boundary diagnosis to Brain.

## 7. Explicit prohibitions

- No DSP loss implementation or wiring into `src/approach/`.
- No optimizer.step, no parameter fitting, no adapter training.
- No B0/10ep/30ep/200ep, no benchmark registry mutation.
- No coefficient/epsilon tuning by task or protocol; epsilon sweep is only a preregistered finite-difference numerical validation.
- No changes to Ca gate, QMC-GC, H6 readout, backbone, D, router, or R346 capsule payloads.
- Do not claim R347's `FAIL_GRADIENT_PATH` as a valid scientific falsification; retain it as a superseded result whose directional test implementation was invalid.

## 8. Brain's research bet

R347 has established one robust fact worth preserving: under the captured QMC-GC H6 states, deployed score profiles differ measurably between old and transported feature supports. It has **not** established that the old teacher is correct at the generating-class level, nor whether a correctly computed A-only gradient improves the true closed-loop held-out objective.

The immediate task is measurement repair, not a new mechanism. If corrected analysis shows the teacher is unreliable, close teacher imitation. If the teacher is reliable but the gradient does not generalize, close this score-matching objective. If it passes, it only earns a separate Brain review for a minimal implementation proposal—not automatic training authorization.

