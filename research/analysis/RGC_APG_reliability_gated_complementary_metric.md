# RGC-APG — Reliability-Gated Complementary Whitening of the H6 Plastic Route

Status: **research design only**. No production source changed and no training run launched.
Parent evidence snapshot: `evidence/FG-CBW-audit` (user-supplied head `4c089a9c`).
This note is based on source-level inspection of C082/C087/C088 and their exported taskwise/runtime evidence.

## 1. Decision

Do not stack C082 GBLS, C087 AR-APG and C088 AQW verbatim.

The next candidate should be **RGC-APG**: estimate a *reliable* current-task discriminative subspace from two interleaved halves of the same short feature window; use that reliability to gate a within-class metric correction to the complementary feature geometry; compose the correction with the existing final H6 APG operator by a symmetric positive-definite congruence.

It is deliberately neither:
- C087's hard reservation (P_D + Q_D P Q_D), nor
- C088's unrestricted left product (widetilde M P).

The design preserves the existing H6/LEBT/APG state and changes only the CE+AC plastic feature-gradient operator.

## 2. What the audited evidence says (and does not say)

### C082 GBLS

The exact C082 diff changes only two active cross-class covariance averages:
1. `LEBTController.build` slow-Ca `Sig`;
2. the within-class term in `apg_support_confidence`.

It does not change stored `means/covs/covs_raw`, Gaussian transport, readout, losses, KD, or the active APG mask definition.

At 30ep it is a no-go: P0 terminal coverage is 7/10 and `F_last` delta is -0.33; P3 coverage is 14/20. P3 mean terminal delta improves from +1.51pp at 10ep to +2.29pp at 30ep, while coverage drops 16/20 to 14/20. Taskwise changes are heterogeneous (e.g. P3 T12 +9.2→-0.6; T13 -2.6→+7.0; T16 +2.4→+9.6). This is not evidence that GBLS fixes the long-horizon acquisition problem. Do not merge it into RGC-APG.

### C088 AQW

The exact source constructs `M~ = d A^{-1/2}/tr(A^{-1/2})`, with (A=S_W+0.1,tr(S_W)/d,I), and sends (C=M~P) into `route_gradient`. The training path is the raw 64-D feature tensor; the operator is applied to the CE+AC feature-gradient channel, while KD receives an identity view.

C088 is active and materially changes gradients (P3 anisotropy around 15–18; cosine often moves from ~0.996–0.999 to ~0.936–0.970). Yet P3 terminal coverage is 15/20, one below the 16/20 gate. P0 passes coverage at 8/10. The taskwise outcomes are mixed, including large positive and negative cells. Thus “the gradient changed” is established; “the change was discriminatively correct” is not.

A source-level mathematical issue is that (M~) and (P) are each symmetric, but (M~P) is not generally symmetric because they need not commute. The existing code returns the raw product. The symmetric part is logged, but is not the operator actually used. Consequently, PSD/energy interpretations of the effective gradient map are not guaranteed.

### C087 AR-APG

The source-level operator is (P_{res}=U U^T+(I-UU^T)P(I-UU^T)), where (U) is a generalized-Fisher subspace estimated from a short current-task window. The construction is symmetric and PSD when (P) is.

**Important telemetry correction:** the current C087 train loop reads (P_{np}) from `_current_operator()) *before* the current batch is observed. The subsequent `tracker.observe(); tracker.step()` can install a new (U). The gradient hook then reads the mutable `tracker.U`, while the routed (P_{np}) may have been built from the previous (U). Therefore `c087_ce_u_atten` can compare the gradient routed by (U_{t-1}) with (U_t). It is not a valid same-snapshot measurement unless the install did not occur on that batch. Do not use its small reported values as evidence that APG barely attenuates the current discriminative subspace.

The C087 *accuracy matrices* remain valid run outcomes: six signed aggregate deltas were positive, but coverage failed (P0 7/10; P3 13/20). They do not identify which internal operator component caused the gains/losses.

C088 has a related but narrower bookkeeping issue: the batch's parent/composed operator is built before the forward pass; the tracker can install a newer (M) after observing that batch. Its gradient hook uses the actual routed (P_{np}), so the per-batch cosine/norm probe is tied to the operator used. However, the task-end `aqw_aniso/gain` fields are read from the mutable current tracker while `aqw_trace_after/fro_ratio` were written by the last operator build; those summary fields can describe adjacent versions. Future telemetry must version-tag both rather than treating them as one same-window tuple.

### C076 long-budget reference

The C076 200ep diagnostic taskwise report shows the core tension: P3 immediate acquisition on late tasks becomes strongly negative (T11–T19 mean immediate gap about -14.78pp), while the candidate's relative diagonal-to-terminal trajectory remains better than the comparator. This is a diagnostic rerun, not official C076 Gate evidence. RGC-APG must therefore target acquisition without casually removing the existing retention/protection structure.

## 3. Coordinate and autograd audit

- `bicyc_apg._route_features` calls `route_gradient(features, P)` for the CE+AC path; `GradientPrecondition.backward` maps row gradients as `grad_output @ P.T`. In column notation, (g_{out}=Pg_{in}).
- The feature tensor observed by the online trackers is the same raw feature tensor supplied to `route_gradient`; therefore the current-task scatter, Fisher basis, and APG operator all inhabit the same (d=64) feature coordinates. No separate classifier-head coordinate transform is inserted between them.
- `bicyc_lebt_apg._current_operator` first obtains the parent APG operator, then applies the existing blend / old-class protection mixture. RGC-APG must compose **after those existing operations**, not before them.
- The parent APG operator is symmetric positive definite: its spectral term has strictly positive eigenvalues ((1+\beta w)^{-1/2}), its free-gain term is PSD, and the existing old-protection mixture uses a positive-semidefinite contraction. The candidate must still validate the actual final (P) at runtime and fail closed to (P) if symmetry/positive-definiteness checks fail.
- The current C087/C088 window cadence is causal: (P) is read before the forward pass; the current batch updates tracker state only for a later batch. Preserve this causality, but freeze an immutable operator snapshot for every routed batch.

## 4. RGC-APG construction

Let (d=64). For each existing 10-optimizer-step statistics window, split every batch deterministically into two interleaved sample halves (even/odd sample positions). Accumulate per-class counts, sums and second moments independently for halves (a,b), and also accumulate pooled statistics for the metric.

For each half (h\in\{a,b\}), form:
[
S_W^{(h)}=\sum_c\left(Q_c^{(h)}-\frac{s_c^{(h)}s_c^{(h)T}}{n_c^{(h)}}\right),
\quad
S_B^{(h)}=\sum_c n_c^{(h)}(\mu_c^{(h)}-\bar\mu^{(h)})(\mu_c^{(h)}-\bar\mu^{(h)})^T.
]
Use only classes with at least two observations in that half. Let
[
A_h=S_W^{(h)}+0.1\frac{tr(S_W^{(h)})}{d}I.
]
Solve the symmetric whitened Fisher problem
[
A_h^{-1/2}S_B^{(h)}A_h^{-1/2}v_i=\lambda_i v_i,
\qquad
u_i=A_h^{-1/2}v_i,
]
then orthonormalize the positive between-class directions. Rank is naturally at most (C_{present}-1); do not force all (C-1) directions to be trusted by a permissive fixed relative eigenvalue cutoff.

### 4.1 Split-half reliability

Let (U_a,U_b) be the two orthonormal Fisher bases. Compute
[
U_a^TU_b=L\,diag(\sigma_i)\,R^T,\qquad 0\le\sigma_i\le1.
]
For each paired principal direction define the sign-aligned consensus vector
[
v_i=\frac{U_a l_i+U_b r_i}{\sqrt{2(1+\sigma_i)}}.
]
The (v_i) are orthonormal principal consensus directions. Set
[
D=\sum_i \sigma_i^2 v_i v_i^T,\qquad R_D=I-D.
]
Thus (0\preceq D\preceq I), and (D) is a *soft reliability-weighted discriminative projector*. A direction is strongly protected only if independently estimated in both halves. If a half cannot identify a basis, use (D=0) for that window.

Set the dimensionless overall confidence
[
\gamma=\frac{tr(D)}{\min(C_{present}-1,d)}\in[0,1].
]
This is derived from observed split-half agreement and the maximum possible Fisher rank; it is not a protocol-specific parameter or tuned onset.

### 4.2 Within-class metric and guarded correction

From pooled (S_W), use the C088 trace-normalized metric:
[
A=S_W+0.1\frac{tr(S_W)}{d}I,qquad
M=\frac{dA^{-1/2}}{tr(A^{-1/2})}.
]
(M\succ0) and (tr(M)=d). Define
[
H=I+\gamma R_D(M-I)R_D.
]
Because (R_D) is a symmetric contraction,
[
H=(I-\gamma R_D^2)+\gamma R_DMR_D\succ0.
]
Finally, for the **final parent H6 operator** (P\succ0), use the symmetric congruence
[
\boxed{P_{RGC}=H^{1/2}PH^{1/2}.}
]
The existing gradient router then applies (g_{out}=P_{RGC}g_{in}). KD remains identity-routed.

## 5. Why this construction addresses the observed failures

1. **C088's unguarded all-space whitening:** high within-class variance does not imply a direction is non-discriminative. RGC-APG attenuates the metric correction on directions where independently estimated Fisher subspaces agree.
2. **C088's non-symmetric product:** symmetric congruence preserves symmetry and positive definiteness of the parent route. It does not create a non-normal (MP) product.
3. **C087's hard full release:** RGC-APG does not set a whole Fisher subspace to identity. When a consensus direction is perfectly reliable ((\sigma_i=1)), (R_Dv_i=0), (Hv_i=v_i), so its APG Rayleigh protection is retained:
   [
   v_i^TP_{RGC}v_i=v_i^TPv_i.
   ]
   For imperfect agreement, the correction matrix itself obeys (v_i^T(H-I)v_i=\\gamma(1-\\sigma_i^2)^2v_i^T(M-I)v_i); this is an exact identity for (H), not a claim that the final routed Rayleigh quotient has the same scalar formula.
4. **C087/C088 telemetry race:** every batch must capture an immutable snapshot ((P,H,M,D,\gamma,version)) before forward; the gradient hook must close over that exact snapshot. Tracker updates after the optimizer step affect only the next snapshot. No hook may read mutable `tracker.U` or `tracker.M` after the snapshot is created.
5. **Long-horizon acquisition vs retention:** the candidate changes only the plastic CE+AC feature-gradient geometry; it does not weaken LEBT, change Gaussian state, touch KD, or modify the readout. The hypothesis is that better-conditioned updates in the unreliable/non-discriminative complement improve acquisition while preserving parent APG protection on stable discriminant directions. This is a hypothesis, not yet established.

## 6. Exact invariants and falsifiers

Required algebraic invariants:
- (D=D^T), eigenvalues of (D\in[0,1]); (R_D=I-D\succeq0).
- (M=M^T\succ0), (tr(M)=d); (H=H^T\succ0).
- (P=P^T\succ0) and (P_{RGC}=P_{RGC}^T\succ0).
- (M=I\Rightarrow P_{RGC}=P); (D=0\Rightarrow\gamma=0\Rightarrow P_{RGC}=P).
- If a consensus direction has (\sigma_i=1), its parent APG Rayleigh value is unchanged.
- The snapshot version used by the gradient hook must equal the version used to construct the current batch's (P_{RGC}); mismatch count must be exactly zero.
- Any non-finite, rank-deficient, or failed factorization path fails closed to the parent (P), never to a partially composed operator.

Required telemetry per installed window / used snapshot:
- split-half ranks and present class counts;
- all principal cosines (or min/mean/max), (tr(D)), (\gamma);
- (M) gain min/max and mean absolute log gain;
- (H) eigen min/max/condition and trace;
- parent and composed operator symmetry residual, min eigenvalue and max eigenvalue;
- exact snapshot version, used version, and tracker version;
- per-batch CE gradient energy in (D) and (R_D) before/after routing, cosine and norm ratio, computed with the same immutable snapshot.

Scientific falsifiers:
- Split-half agreement is generally negligible, so (\gamma\approx0) and the method is effectively inert.
- (M\approx I) on active tasks, so there is no metric correction to test.
- The correction is active and version-aligned but P3 late-task diagonal acquisition does not improve relative to the matched C074/C076 control profile.
- Improvements in acquisition come with loss of old-task terminal coverage or worse official (F_{last}).
- The 10ep result passes but the 30ep profile collapses or misses the established coverage gate. Do not promote by aggregate metrics alone.

## 7. Implementation boundary / next verification

Implement as one new H6-AR-internal candidate module and one appended config flag. Do not enable C082, C087 or C088 alongside it. Do not change frozen H6, LEBT transport, PGQ, VMMP, loss weights, optimizer, task schedule, readout, or protocol definitions.

Before any GPU run:
1. CPU unit tests for the matrix identities, split-half principal-vector construction, scale invariance, degeneracy/fail-closed behavior, and exact `GradientPrecondition` convention.
2. A source-level wiring test proving the snapshot is constructed before forward and captured immutably by the hook; the tracker can only update the *next* snapshot.
3. Synthetic numerical tests over random SPD (P,M) and random split-half subspaces, checking symmetry, positive definiteness, the (sigma_i=1) Rayleigh invariant, and the no-op limits.
4. Run existing H6/APG/LEBT regression tests and exact source identity checks.

Only after those checks should the Executor receive a 10ep seed0 P0/P3 task. The experiment must export full taskwise matrices and per-batch same-version telemetry. Use the established 10ep→30ep promotion gates; do not start 200ep unless both 30ep protocol gates pass.

## 8. Evidence links

- [Unified audit branch](https://github.com/HUX3273/glial-bicyc/tree/evidence/FG-CBW-audit)
- [C082/C088 code and data audit](https://github.com/HUX3273/glial-bicyc/blob/evidence/FG-CBW-audit/research/h6_autoresearch/FG_CBW_BRAIN_DATA.md)
- [C082 10ep→30ep taskwise comparison](https://github.com/HUX3273/glial-bicyc/blob/evidence/FG-CBW-audit/research/h6_autoresearch/candidates/C082/full/matrices/C082_10ep_to_30ep_comparison.md)
- [C087 source patch and telemetry export](https://github.com/HUX3273/glial-bicyc/tree/evidence/FG-CBW-audit/research/h6_autoresearch/candidates/C087/10ep_full)
- [C076 200ep diagnostic taskwise report](https://github.com/HUX3273/glial-bicyc/blob/evidence/FG-CBW-audit/research/h6_autoresearch/candidates/C076/200ep_full_diag/taskwise_report.md)
