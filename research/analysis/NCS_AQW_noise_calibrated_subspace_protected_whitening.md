# NCS-AQW: Noise-Calibrated Subspace-Protected Acquisition Whitening

Status: research design only; no production code changed and no training launched.

Branch: research/ncs-aqw-noise-calibrated-guarded-whitening
Evidence parent: evidence/FG-CBW-audit @ 4c089a9c9c6c5d9e469f6766b9fbcc943d0b9a8b
Intended algorithm parent for a new candidate: frozen C074/H6-AR lineage (3e2b5361), not C082/C087/C088 production branches.

## 1. Decision from the completed audit

Do not stack C082 GBLS, C087 AR-APG, and C088 AQW as-is.

- C082 changes only two cross-class uses of stored, repeatedly transported old-class covariance: LEBT slow-Ca Sig and APG support-confidence within scatter. It does not change the current-task feature gradient. Its 10ep P0/P3 coverage is 8/10 and 16/20, but at 30ep coverage falls to 7/10 and 14/20; P0 also fails the F_last signed gate. The P3 taskwise pattern is heterogeneous, not a monotone gauge-CV effect. Do not use old-class gauge normalization as a generic rule for current-task covariance: current-task within-class scale can be genuine data geometry, not transport-age gauge.
- C087 already tested a generalized-Fisher current-task subspace release:
  P_acq = U U^T + Q P Q, Q=I-UU^T. It restores identity on the estimated discriminative span and removes cross-block coupling. Despite all six aggregate signed deltas being positive, task coverage is only P0 7/10 and P3 13/20. Its taskwise P3 failures include T8/T13/T14/T19. Repeating this release under another name is not a new direction.
- C088 applies full-space M P where M is proportional to (S_W+rho tr(S_W)/d I)^(-1/2). It measurably rotates CE gradients (post-transform cosine roughly 0.94–0.97 on P3), but coverage is P0 8/10 and P3 15/20. Its taskwise P3 failures again include T8/T13/T14/T19. It has no discriminative-direction guard.
- C076 200ep remains the long-horizon reference: P3 immediate acquisition on T11–T19 is deeply negative while relative post-training change is much less negative. The APG spectrum remains globally stable; CE feature-gradient retention after APG is about 0.85 while KD is unchanged. These are evidence of a directional/channel imbalance, not proof that APG alone causes the long-horizon collapse.

The overlap of the C087/C088 weak task cohort is important: T8/T13 often have positive immediate acquisition but lose the advantage by terminal evaluation; T14/T19 include immediate acquisition failures. A global stronger correction is therefore the wrong response. The next candidate must intervene only when the estimated discriminative subspace is statistically credible and temporally stable, and must preserve the parent APG action there.

## 2. Proposed algorithm

**NCS-AQW — Noise-Calibrated Subspace-Protected Acquisition Whitening.**

This is a guarded version of C088's acquisition-metric whitening. It is deliberately not C087's APG subspace release.

For a current-task window in the raw 64-D model feature coordinates, compute per-class sufficient statistics:
- count n_c,
- mean mu_hat_c,
- unbiased within-class covariance Sigma_hat_c.

Require at least two classes with at least two samples each. All labels are task-local after the existing task-offset subtraction. These are the same feature coordinates consumed by route_gradient; no transform into the LEBT U_old/U_new basis is permitted.

### 2.1 Noise-corrected between-class signal

Use macro/class-balanced between scatter:
\[
B_{obs}=\frac1K\sum_{c=1}^K(\hat\mu_c-\bar\mu)(\hat\mu_c-\bar\mu)^T.
\]

The observed scatter contains sampling noise because each class mean is estimated from a finite window. Under independent class-mean estimation errors with covariance Sigma_hat_c/n_c, the expected centered-mean noise contribution is:
\[
B_{noise}=\frac{K-1}{K^2}\sum_{c=1}^K\frac{\hat\Sigma_c}{n_c}.
\]

This coefficient follows from centering K independent class-mean errors by their sample grand mean:
\[
\frac1K\sum_c\operatorname{Cov}(\epsilon_c-\bar\epsilon)
=\frac{K-1}{K^2}\sum_c\operatorname{Cov}(\epsilon_c).
\]

Set:
\[
B_{sig}=\Pi_+(B_{obs}-B_{noise}),
\]
where Pi_+ replaces negative eigenvalues by zero. This is an explicit correction for finite-window mean noise; it is not a claim that all remaining positive eigenvalues are true signal.

Define the class-balanced within scatter:
\[
W=\frac1K\sum_c\hat\Sigma_c.
\]
Unlike C082's old-class transport gauge correction, do not divide each current-task covariance by its own trace. That would erase potentially meaningful heteroscedastic class structure.

Regularize:
\[
A=W+\rho\frac{\operatorname{tr}(W)}d I,
\]
with rho=0.1, matching the existing C088 regularization scale.

Whiten both signal and estimated mean-noise:
\[
F=A^{-1/2}B_{sig}A^{-1/2},\\
N=A^{-1/2}B_{noise}A^{-1/2}.
\]
Let nu=||N||_2. Keep eigenvectors v_j of F only when lambda_j(F)>nu, with rank capped at K−1. Map them back by A^{-1/2}v_j and QR-orthonormalize to obtain U_t.

Interpretation: a direction is eligible for protection only when its corrected Fisher signal exceeds the spectral scale of the estimated finite-sample mean noise. This replaces C087's extremely permissive relative eigenvalue cutoff as the sole reliability test.

### 2.2 Temporal stability gate

A single window can still produce a noisy Fisher subspace. Let U_prev be the previously installed valid window subspace and U_cand the current candidate.

Compute the principal-angle overlap matrix:
\[
G=U_{cand}^T U_{prev}U_{prev}^T U_{cand}.
\]
Its eigenvalues are squared cosines of principal angles. Retain only the candidate combinations whose overlap eigenvalue is greater than 1/2, i.e. the direction is more aligned with the previous subspace than with its orthogonal complement. Re-orthonormalize the retained span.

- On the first valid window, use the noise-floor criterion alone.
- On later windows, require both noise-floor and temporal-stability criteria.
- If no direction survives, do not use full AQW as a fallback. Return the parent APG operator P unchanged for that batch/window.
- A degenerate or failed window never overwrites the last valid immutable state.

The one-half threshold is a geometric majority-overlap criterion, not a tuned task/epoch schedule. It is fixed across P0/P3 and all budgets.

### 2.3 Complement-only whitening

Let U=U_t, P_D=UU^T, and Q=I-P_D. Restrict the current-task within scatter to the orthogonal complement:
\[
W_N=QWQ.
\]
On the d-r dimensional complement, form:
\[
A_N=W_N+\rho\frac{\operatorname{tr}(W_N)}{d-r}Q.
\]
Use the symmetric inverse square root restricted to Q and normalize its trace to d-r:
\[
M_N=\frac{d-r}{\operatorname{tr}(A_N^{-1/2}|_Q)}A_N^{-1/2}|_Q.
\]
Thus tr(M_N)=d-r; the complement's mean gain is one. Regularization bounds its spectral gain spread. No extra arbitrary gain clipping is introduced in the first implementation.

Define the post-APG guard:
\[
G_t=P_D+QM_NQ.
\]
The actual CE+AC route is:
\[
\boxed{C_t=G_tP_t}
\]
where P_t is the exact final parent operator returned by the existing H6-AR _current_operator after all existing APG/LEBT blends and old-class support terms. KD remains the identity path.

If no statistically credible and stable U exists, C_t=P_t.

### 2.4 Exact invariant and distinction from C087

Because U^TQ=0, U^TG_t=U^T. Therefore:
\[
\boxed{U^TC_t=U^TP_t.}
\]
For every incoming CE gradient g, the component of the already APG-routed gradient in the protected subspace is unchanged:
\[
U^T(C_tg)=U^T(P_tg).
\]

This is intentionally weaker and less invasive than C087:
- C087 replaced the APG action in U with identity and removed P's cross-block terms.
- NCS-AQW does not release or amplify U; it preserves the exact parent APG result in U, including old-class protection and its cross-coupling contribution.
- NCS-AQW applies covariance whitening only to the orthogonal complement, where the class-mean Fisher signal is not supported by the current window.

It is also different from C088:
- C088 changes all directions via M P.
- NCS-AQW has an exact invariant for the reliable discriminative component and only redistributes the complement gradient.

This invariant is directly testable to numerical precision and is the core contract of the candidate.

## 3. Why this addresses the observed failure pattern

1. C088's main risk is uncontrolled rotation of useful directions. NCS-AQW prevents the within-class preconditioner from changing the parent-routed gradient projection on the reliable current-task discriminative span.
2. C087's main risk is acting on an unreliable/unstable estimated span and releasing it too aggressively. NCS-AQW subtracts finite-sample mean noise, requires signal above a noise spectral floor, requires temporal subspace consistency, and never releases the parent APG operator.
3. C082's gauge correction is not generalized to the wrong statistic. Current-task within-class covariance retains its real class-dependent scale; only the old-class transported covariance averages remain the C082-specific concern.
4. The repeated weak P3 cohort motivates conservative gating. T8/T13/T14/T19 must not be treated as tasks that simply need more gradient gain. The method only intervenes when their estimated discriminative geometry is supported by signal and stability evidence.

## 4. Scope and non-claims

NCS-AQW is a candidate for testing the directional geometry of current-task CE gradients. It does not:
- claim to solve the entire C076 200ep acquisition collapse;
- directly rebalance the CE/KD scalar gradient ratio;
- modify lambda_bi, LEBT transport, Gaussian moments, stored old-class covariance, readout, APG K dynamics, or task schedule;
- use task ID, future information, replay, protocol-specific settings, or an external controller.

The C076 CE/KD ratio decline has two parts: a decline already present before APG as tasks accumulate, and an additional approximately 15% CE attenuation after APG. NCS-AQW preserves the parent APG result in U and therefore does not claim to correct the latter attenuation. If the next evidence shows that the primary bottleneck is insufficient CE magnitude rather than directional distortion, this candidate will not solve it; that would require a separate H6-internal objective/gradient-balance hypothesis and evidence from shared-backbone CE/KD gradients, not another whitening variant.

## 5. Exact runtime and telemetry contract

The existing C088 order is causal: at each batch, P_np = _current_operator() is read before forward; the current batch's features/labels are then observed by the tracker; a newly installed metric is used starting with the next batch. Preserve this ordering.

The new implementation must make the operator and the statistics snapshot atomic:
- each successful tracker install creates a new immutable state with monotonically increasing state_version, U_guard, M_perp, noise floor, retained rank, and overlap spectrum;
- _current_operator snapshots exactly one state version and constructs C=G P from it;
- the gradient probe receives that exact snapshot/version; it must never read the tracker's newer mutable state after the operator has already been built;
- if _current_operator is called multiple times in a batch (e.g. before the glia action and before the forward pass), the final operator and probe snapshot must correspond to the exact P_np passed to _route_features;
- no feature tensor is transformed in the forward pass; only the existing custom gradient node receives C.

Required per-task telemetry:
- activation: valid-window count, install count, state_version, rank, no-op/fallback count;
- statistics: class counts, ||B_obs||_F, ||B_noise||_2, retained Fisher eigenvalues, nu, within-scatter trace/effective rank;
- stability: principal-angle cosines, retained overlap rank, rejected rank;
- operator: parent P hash/version, U/M hash/version, ||U^TC-U^TP||_F, complement gain min/max/trace, ||C-P||_F;
- gradient: CE gradient energy in U and Q before/after, CE norm before/after, KD feature-gradient norm (read-only), shared-backbone CE/KD norms and cosine on the same sampled batches;
- outcome alignment: each task's diagonal acquisition, terminal accuracy, and later terminal delta.

The exact invariant residual ||U^TC-U^TP||_F should be near floating-point tolerance for every operator actually used. Do not compare a newly installed U to an operator built from the preceding state version.

## 6. Falsifiable predictions and stop rules

Predictions:
1. On tasks where C088 meaningfully rotated CE gradients, NCS-AQW reduces the rotation attributable to the protected subspace while retaining nontrivial, bounded complement adjustment.
2. Weak tasks with low Fisher signal/noise or unstable principal angles often fall back to the parent operator instead of receiving a potentially harmful full-space transform.
3. On reliably estimated tasks, complement whitening may improve acquisition over C074 without reproducing C087's broad APG release.
4. If all windows are rejected, or complement whitening is numerically near identity, the algorithm is inert and the hypothesis is not tested.

Reject/no-go if:
- invariant residual exceeds numerical tolerance on any applied batch;
- state/operator version mismatch occurs;
- any six signed metrics fail the agreed promotion gate or terminal task coverage falls below 8/10 P0 or 16/20 P3 at 10ep/30ep;
- P3 T8/T13/T14/T19 or other previously weak cells regress systematically against matched C074/B0 taskwise controls;
- the candidate only changes telemetry but has no useful complement gradient action;
- 30ep fails, do not tune in place or promote to 200ep.

## 7. Minimal validation sequence (Executor-owned)

No experiment is started by this research note.

1. Source implementation and CPU contract tests only: exact row/column convention, PSD/symmetry checks, noise-correction formula against direct sample calculations, scale invariance, temporal-subspace gate, fallback, immutable state versioning, and the exact invariant U^TC=U^TP.
2. One 10ep seed0 screening on P0 and P3, paired to the exact official B0 and same C074 parent assets. Save complete matrices and all required per-task telemetry.
3. Only if both protocols pass six signed deltas and coverage (P0 >=8/10, P3 >=16/20), proceed to 30ep seed0. Any failure is a no-go; no in-place hyperparameter tuning.
4. Only after 30ep passes both protocols may the controller consider 200ep seed0/1 according to the current project policy.

Do not use C082/C087/C088 as acceptance baselines. Use their taskwise results and telemetry as mechanism evidence only; formal promotion remains against protocol-matched official B0.

## 8. Literature grounding (limited, not a repeated broad survey)

The design uses classical finite-sample discriminant geometry: between-class scatter of estimated class means has a nonzero sampling-noise contribution; subtracting its expected covariance is a direct moment correction. Generalized Fisher geometry uses within-class scatter as the metric. The need for sample-aware subspace reliability is consistent with recent work noting that Fisher/subspace estimates become less stable with very few estimation samples and improve with more samples (see the discussion of Fisher-estimation sample count in Unifying Detection and Adaptation in Task-Free Continual Learning, and the classical high-dimensional discriminant-rule literature). These sources motivate the estimator safeguards; they do not validate NCS-AQW on H6.

References:
- High dimensional discriminant rules with shrinkage estimators of the covariance matrix and mean vector, Journal of Statistical Planning and Inference, 2025, DOI: 10.1016/j.jspi.2024.106199.
- Identity and Variation Spaces: Revisiting the Fisher Linear Discriminant, Zhang, Sim, Yeh, 2009.
- Unifying Detection and Adaptation in Task-Free Continual Learning, 2026 preprint; sample-count discussion on Fisher subspace estimation.
