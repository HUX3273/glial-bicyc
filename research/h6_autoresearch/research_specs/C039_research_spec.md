# C039 Research Specification — Trace-Normalized QMC Slow-State Covariance (TNSC)

Scientific owner: Research Scientist. Implementation owner: outer Research Engineer. The authoritative statement-level pseudocode is `C039_research_pseudocode.md`; evidence provenance is `C039_research_evidence.md`.

## 1. Research Question

Can the persistent LEBT `C_slow` operator be kept in the same feature frame as the QMC-transported old Gaussians, without allowing its scalar norm to become an uncontrolled distillation dose? At each LEBT-active boundary, `_adapt_routed` transports `means/covs/covs_raw` from frame t to frame t+1 through the actual routed `A_g`, but the next `build()` blends the still-frame-t `C_slow` with the frame-(t+1) normalized within-class scatter. This coordinate mismatch affects `v_old`, `v_new`, consolidation/overlap, and downstream `M_D/P_D`. The candidate tests whether exact empirical QMC pushforward of this state, followed by trace-one normalization, improves P0/P3 terminal retention and remains bounded over long compositions.

## 2. Historical Evidence

Observed facts and their distinction from hypotheses are indexed in E01–E08 of `C039_research_evidence.md`.

- C038 (E01) failed only P3 10ep coverage, 15/20, despite six positive signed deltas; P3 `d_F_last=+0.10` was thin and task losses were interspersed. Its immutable retained bundle has generic counters only, so residual activation is unverified. C039 does not inherit RACE.
- C015 (E02) passed 10ep at 8/10 and 16/20 but failed 30ep at 5/10 and 13/20, with P0 `d_F_last=-0.43`; this is the stronger parent failure to address.
- C033 (E03) established that centre-Jacobian `C_slow` transport retained six positive 10ep deltas and P0 8/10, but reduced P3 coverage to 14/20 and its newest-task delta to -3.8. Its formula used centre Jacobians without trace normalization. C039 changes both the support estimator and scalar-dose semantics, rather than retuning C033.
- C007/C012/C017/C022 (E04) reject whitened-Fisher swaps, basis inertia and SNR-mask reweighting as sufficient coverage fixes. C039 leaves the old/new bases and spectral mask formulas unchanged.
- C016/C021/C026 (E05) reject scalar covariance gauges, tangent-Jacobian covariance replacement and `A(mu)` mean closure. C039 changes only LEBT's routing-history operator, never Gaussian readout moments.
- Source evidence E06–E07 verifies the actual C_slow recurrence, QMC support, routed wrapper, adaptation lifecycle, official normalized-Mahalanobis evaluation and current C015-source identity. E08 records Gate definitions and integrity checks.

Historical results are single-seed screening/confirmation evidence, not proof of cross-seed or long-horizon causality.

## 3. Scientific Hypothesis

A trace-one empirical-QMC pushforward of `C_slow` through the actual deployed `A_g` will remove mixed-frame routing drift while preventing covariance-scale inflation from becoming an unbounded routing-dose change. Unlike C033's unnormalized centre-Jacobian approximation, this estimator integrates the full nonlinear old-class support and preserves unit trace exactly after each adaptation. The routing history can then adapt its orientation to the transported representation without changing A-map training, QMC-GC moments, APG, the spectral bases, loss weights or readout.

## 4. Mathematical Formulation

At boundary t, let C be `C_slow` before adaptation, a symmetric PSD `[S,S]` operator. Let the current stored old covariances be `Sigma_c`, `c=1..C_old`, and let the deployed routed adapter be `A_g(x)=x+(net(x)-x)P_A`, with row-vector features.

1. Obtain the existing fixed QMC design `Z=[N,S]` from `QuadratureState._Z_on(device)`. Center it: `Z0=Z-mean_n Z_n`.
2. For each class, use the existing `safe_cholesky_pgq(Sigma_c)` to obtain `L_c`, so `Sigma_c≈L_c L_c^T`. Construct `X_c=mu_c+Z L_c^T`; for the covariance operator only, use `Q_c=Z0 L_c^T`. These are the same Gaussian support and factorization as `map_class`, not a tangent approximation.
3. Evaluate `Y_c=A_g(X_c)` and `R_c=A_g(Q_c)` under no-grad, with `A_g.eval()`. Define the empirical pushed-forward covariance
   `T_c = (R_c-mean_n R_c)^T (R_c-mean_n R_c)/(N-1)`.
   Aggregate `T = mean_c T_c`, then symmetrize `T=(T+T^T)/2`. Equivalent cloud form is `T=mean_c Cov(A_g(X_c))`.
4. Normalize shape, not scale: `N(T)=T/max(tr(T),epsilon)`, with `epsilon=1e-12`. For the current post-transport raw state, `Sig=mean_c Sigma_c^{post,raw}`, `S_n=Sig/max(tr(Sig),epsilon)`.
5. Commit exactly once per active adaptation:
   `C_slow <- sym(tau*N(T) + (1-tau)*S_n)`, `tau=0.5` (the existing H6 value).

Properties: every `T_c` is PSD as a Gram matrix; convex averaging and the convex EMA preserve PSD; `tr(N(T))=1` when `tr(T)>epsilon`; the final trace is `tau+(1-tau)=1`; identity `A_g` gives `T=mean_c Sigma_c` up to the QMC/factorization error and therefore `N(T)=S_n` before adaptation. No mean displacement enters the covariance operator. If `tr(T)<=epsilon` or `tr(Sig)<=epsilon`, fail closed rather than substitute a basis/Jacobian or reset C_slow. Small negative eigenvalues caused by floating point are reported, not clipped; Cholesky handling is solely the existing per-class Gaussian factorization. No extra regularizer, gamma, cap or swept strength is introduced.

## 5. Algorithm Specification

- During ordinary pre-onset adaptation (`C_slow is None`), leave the entire parent behavior untouched and record `c039_tnsc_applied=0`, `c039_tnsc_skip_reason="missing_previous_slow_operator"` when the enabled H6-AR/QMC path requests a record. Do not initialize C_slow early.
- At every LEBT-active post-onset boundary with an existing C_slow, finish the normal routed adapter training and all old-class QMC-GC moment writes exactly as in C015. Then call the C039 commit with the same `A_g` used for state mapping, pre-adaptation `old_covs`, post-adaptation `covs_raw[:n_old]`, current PGQ design and tau.
- Compute T from all old classes as in Section 4. Normalize T and the post-transport Sig independently, blend with tau, symmetrize, validate finite PSD up to tolerance, and write only `self._lebt.C_slow`.
- Merge the complete diagnostics into `LEBTController.records` at the matching boundary and emit them in the next `glial_diag(t)` JSONL record written by `create_distributions`. Use one event per active boundary, with `c039_tnsc_commit_count` monotonically increasing and `c039_tnsc_applied=1`.
- The next `pre_train_process/build()` consumes the transported trace-one C_slow. Existing v_old/v_new/consolidation/overlap/P_A/P_D construction then runs unchanged. Evaluation remains the official path patched by `run_h6_reset.py`; no training-time statistic is consumed from validation data.

## 6. H6 Integration

Suggested algorithm-file modifications (outer Engineer only):

1. `src/approach/lebt_controller.py`: add pure helpers `c039_qmc_covariance_pushforward`, `c039_commit_slow_operator` and small scalar-summary helpers. Add constructor-owned `_c039_tnsc_last_record` and `_c039_tnsc_commit_count`. In `build()`, retain the legacy recurrence when disabled. In `glial_diag(t)`, merge the matching record and fail closed on missing/incomplete active-boundary evidence. `LEBTSpectralTransport.forward` remains unchanged.
2. `src/approach/bicyc_lebt.py`: add `_c039_finish_slow_transport(old_covs, A_g)` called once after the QMC-GC state write in `_adapt_routed`, after the existing `if _pgq is not None: record_task(...)` block and before later diagnostics. It must not call a second adaptation or optimizer step. Pre-onset `_adapt_unrouted_quadrature` is algorithmically untouched; optionally record the explicit missing-C_slow skip without changing state. Routed-only is sufficient because H6 creates C_slow only after LEBT onset.
3. `src/approach/h6_invariant_ops.py`: append `use_qmc_slow_operator_transport: bool = False` to `H6InvariantConfig`.
4. `src/approach/glia61/config.py`: set that flag true only in the existing `H6-AR` dict; retain all C015 QMC/APG/Fisher parameters.

Required telemetry fields: `c039_tnsc_applied`, `c039_tnsc_skip_reason`, `c039_tnsc_commit_count`, `c039_tnsc_n_classes`, `c039_tnsc_qmc_points`, `c039_tnsc_trace_before`, `c039_tnsc_trace_transport_raw`, `c039_tnsc_trace_transport_normalized`, `c039_tnsc_trace_after`, `c039_tnsc_shape_change_rel`, `c039_tnsc_frame_correction_rel`, `c039_tnsc_psd_min_eig`, `c039_tnsc_asymmetry`, `c039_tnsc_jitter_count`, `c039_tnsc_fallback_count`, `c039_tnsc_diag_complete`. `shape_change_rel=||T-N(C)||_F/max(||N(C)||_F,1e-12)` measures transported orientation change without scalar dose. `frame_correction_rel=||T-C||_F/max(||C||_F,1e-12)` exposes the pre-normalization correction. `cholesky_jitter` may be summarized by max and count. Counters must reach the real `lebt_s<seed>.jsonl` path, not just an in-memory dict.

Call chain: `run_h6_reset` -> `bicyc_lebt_apg.Appr` -> `pre_train_process` -> `LEBTController.build` -> `_distill_routed` -> `_adapt_routed` -> `pgq.map_class` -> C039 post-adapt commit -> next `build`. No new module is needed.

## 7. Tensor Contract

- `C_slow`, `T`, `Sig`, `S_n`: `[S,S]` (S=64), float32 on `self.device`, symmetric, detached; no `requires_grad`.
- `old_covs`: `[C_old,S,S]` pre-adaptation raw Gaussian covariances; post_covs is `[C_old,S,S]` from `self.covs_raw`; C_old>0 at commit. Never use `self.covs` for Sig because it contains readout shrinkage.
- `Z`: `[N,S]` fixed float32 QMC design from existing PGQ; N>1; no new RNG. `L_c`: `[S,S]`; `X_c,R_c`: `[N,S]`; per-class `T_c`: `[S,S]`.
- `A_g`: actual `LEBTSpectralTransport` routed map in eval mode, with P_A `[S,S]` detached. Its forward gradients are irrelevant because all mapping is inside `torch.no_grad()`; no autograd Jacobian is constructed.
- Scalar tau is Python float in [0,1], expected 0.5. `trace_before` is the pre-adapt C_slow trace and is not forced to one; `trace_transport_normalized` and `trace_after` must be one within `atol=2e-5`.
- Diagnostics are finite Python scalars except nullable `c039_tnsc_skip_reason`; booleans are JSON booleans. Avoid storing clouds or matrices in records.

## 8. Pseudocode

Authority: `C039_research_pseudocode.md` in this directory. It contains exact signatures, loops, shape rules, state writes, disabled behavior, diagnostics and exceptions.

Interface summary:
- `c039_qmc_covariance_pushforward(A_g, old_covs, quadrature_state, device) -> (T, stats)`
- `c039_commit_slow_operator(controller, old_covs, A_g) -> record`
- `Appr._c039_finish_slow_transport(old_covs, A_g) -> record|None`
- `LEBTController.glial_diag(t)` merges and validates the record at the same task.

Order: train/map as parent -> compute empirical T -> normalize T and current Sig -> EMA -> validate/write C_slow -> merge task record -> serialize through existing LEBT diag.

## 9. State Lifecycle

`_c039_tnsc_last_record` starts as None; `_c039_tnsc_commit_count=0`. C_slow retains its existing creation rule at the first eligible `build()`: `C_slow=Sig_n` when previously None. C039 never creates it at birth or during pre-onset adaptation. It is transported once after each active adaptation with non-None C_slow and persists until the next build/adaptation. The one-boundary QMC clouds are temporary and discarded; only the 64x64 C_slow remains. There is no new learned parameter, optimizer state or checkpoint/resume mechanism; IUSM remains unsupported by the existing QMC validation. Skip records do not increment commit_count and cannot alter C_slow.

## 10. Invariants

- Off flag or non-H6-AR variant: exactly the parent `tau*C_slow+(1-tau)*Sig_n` recurrence at next build; no QMC extra forward, allocation or state write.
- H6-AR variant key, official `patch_eval_official`, official normalized-Mahalanobis scores, canonical evaluator, B0, Gate, protocol, budgets and seeds unchanged.
- Existing A_g parameters, P_A/P_D values for the current task, QMC-GC means/covs/covs_raw, class births/hops, losses, SGD/scheduler, warm start, lambda_bi and APG support/P_old remain unchanged.
- No modification of spectral basis, Fisher weight, rank, soft mask, C_slow tau, floors or bridge coefficients. Only the next-boundary C_slow history is changed.
- No task-ID/task-position/protocol condition, future information, old images/replay or held-out feedback. The existing active route determines eligibility structurally.
- Current-boundary routed map and all old classes are used exactly once. Skip/no-op cannot increment commit_count.

## 11. Numerical Constraints

Use float32 to match PGQ and disable autocast for the boundary linalg. Symmetrize inputs and outputs. Reuse `safe_cholesky_pgq`; count every nonzero jitter and fallback. N>1 and C_old>0 are required. Reject non-finite inputs, clouds, traces, C_slow or diagnostics. `tr(T)>1e-12` and `tr(Sig)>1e-12` are required; a zero/near-zero operator is a scientific degeneracy, not permission to return identity. PSD min eigenvalue must be `>=-2e-5` after final symmetrization (float32 tolerance); asymmetry must be `<=1e-6`. Do not clip C_slow eigenvalues. Report raw trace before normalization so scale effects remain auditable. Avoid CPU/GPU mixing by deriving device from `A_g`/controller and co-locating Z, covariances and computations.

## 12. Verification Contract

Suggested outer tests, e.g. `tests/test_h6_c039_tnsc.py`, run by the outer Engineer on the registered CPU server environment:

1. **Identity closure**: `A_g(x)=x`, two non-isotropic SPD covariances, fixed whitened deterministic Z. Assert `T=mean Sigma` within `atol=2e-5,rtol=2e-5`, normalized trace=1, and committed C_slow equals normalized post Sig within the same tolerance when pre/post covariances match.
2. **Affine exactness**: `A_g(x)=x W^T+b` (including nonzero bias). For exactly whitened Z, assert `T=mean W Sigma W^T`; mean shift/bias must not affect T. Verify orientation change can be nonzero while normalized trace stays one.
3. **Nonlinear support**: a nonzero `P_A` and nonlinear MLP fixture. Assert direct `Cov(A_g(mu+Z L^T))` matches helper within `atol=2e-5,rtol=2e-5`; prove it uses the actual wrapper, not `net` or a centre Jacobian.
4. **PSD/trace/EMA**: arbitrary positive finite covariances and C_slow trace 3.0. Assert final symmetry `<=1e-6`, min eig `>=-2e-5`, trace=1, and `C_new=tau*N(T)+(1-tau)*S_n` within `2e-5`. No trace-before normalization is assumed.
5. **Commit lifecycle**: two commits produce count 1,2 and each task owns one record; a missing-C_slow skip produces count 0, applied=0, explicit reason and unchanged state. Off flag preserves parent recurrence and produces no extra map call.
6. **Tensor/evidence contract**: N,C,S device/dtype shapes, no gradients, no stored cloud, all required JSON fields finite, complete and serializable. `glial_diag(t)` selects the same-task record, not a previous task. An enabled active boundary missing its record raises rather than claiming activation.
7. **Numerical failures**: NaN/Inf input, non-square/wrong shapes, N<=1, zero trace and missing QMC fail closed; near-PD input follows existing safe-Cholesky fallback and increments counters.
8. **Parent regression**: existing QMC/PGQ, C015 APG support and foundation tests selected by the outer Engineer remain passing. C015 path must not inherit C038 RACE or C033 Jacobian changes.

No formal training or Gate inference is licensed by these tests. Controller alone runs 10ep/30ep seed0 and, only after passes, 200ep seeds0/1. For formal evidence, require `c039_tnsc_commit_count=5` on P0 and 15 on P3 under the registered LEBT onset=5 (one per active boundary), finite nonzero `shape_change_rel` on at least one nontrivial boundary, trace_after within 2e-5 of 1, complete diagnostics, and preservation of ordinary pgq/apg counters. Inspect oldest-half/newest terminal deltas as well as all six canonical deltas.

## 13. Failure Conditions

Engineering (outer fixes): shape/device/dtype errors, using pre/post covariances in the wrong order, calling raw adapter instead of A_g, accidentally wrapping no-grad around training, multiple commits per boundary, stale task record selection, JSON non-finite/missing fields, or expected identity/affine oracle mismatch.

Scientific escalation (B-class): empirical QMC covariance cannot remain PSD/trace-one under the specified arithmetic; nonlinear mapping makes the support definition inconsistent with the actual state map; correct disabled behavior cannot preserve the parent; C_slow and Sig are found not to share the claimed feature-frame semantics; zero-trace handling would require a new algorithmic fallback; or the proposed LEBT onset/commit counts are contradicted by actual dispatch evidence.

A formal negative result is not an engineering bug. If activated TNSC improves only trace diagnostics while P0/P3 coverage or thin F_last worsens, treat the mechanism as insufficient; do not add gain tuning or change readout to rescue it.

## 14. Falsification Criteria

- On any eligible formal boundary, absent/incomplete c039 records, zero commits, unchanged C_slow despite nontrivial A_g, or no actual serialized effect counters means activation is unverified, not success.
- If trace_after differs from 1 beyond 2e-5, PSD tolerance fails, or repeated updates produce non-finite state, the mathematical implementation is rejected.
- At 10ep seed0, any non-positive signed P0/P3 delta or coverage below 8/10 or 16/20 rejects the candidate objective. A P3 F_last margin approaching zero/negative or newest-task loss relative to C015 particularly weakens the claim that normalization avoids C033's plasticity cost.
- At 30ep, coverage below 8/10 or 13/20-equivalent parent failure, P0 d_F_last<=0, or no reduction in oldest-half losses relative to C015 falsifies durable benefit. At 200ep, failure of either seed's 80% coverage or any two-seed mean delta<=0 rejects robustness.
- If bounded shape updates occur but principal routing geometry or old-task terminal tails do not improve, the mixed-frame hypothesis is not a binding retention mechanism. Do not infer the contrary from aggregate A_inc alone.

## 15. Expected Mechanism

The causal chain is: actual full-support A_g pushforward + trace normalization -> C_slow expressed in the post-transport frame with bounded norm -> less spurious old/new energy and consolidation mismatch in the next build -> more faithful `M_D/P_D` routing of old/new bidirectional gradients -> reduced interspersed old-task loss without changing acquisition objective or readout -> potential improvement in A_last/A_inc/F_last and terminal coverage on both protocols.

The trace-one condition is essential non-redundancy: QMC pushforward changes orientation; normalization removes the scalar-dose confound implicated as a risk by C033. Long-horizon prediction: repeated `shape_change_rel` remains finite with trace_after=1 at every boundary, and terminal gains should include older/interspersed tasks rather than only newest acquisition. A C033-like newest-task decline or P3 F_last erosion would falsify the safety claim even if 10ep aggregate A_last rises.

<!-- WORKER_CARD_BODY_BEGIN -->
# C039: Trace-normalized full-support QMC transport of LEBT slow-state covariance

## Scientific hypothesis

Transporting LEBT's persistent C_slow through the actual routed A_g on the full nonlinear QMC support, then renormalizing its trace to one before the existing tau=0.5 EMA, will remove mixed-frame routing drift without converting covariance inflation into a growing routing dose. This targets the parent C015's 30ep terminal-retention failure while preserving training, QMC-GC moments, APG and official evaluation.

## Failure model and historical evidence

C038 retained six positive 10ep signed deltas but failed P3 coverage at 15/20 with only +0.10 d_F_last; generic retained counters cannot verify RACE activation. C015 passed 10ep but failed 30ep with P0 d_F_last=-0.43 and P0/P3 coverage 5/10 and 13/20. C033's centre-Jacobian C_slow transport also failed P3 coverage, 14/20, and its newest-task terminal delta reached -3.8. These outcomes reject the tested mechanisms' sufficiency, not every possible covariant slow-state update.

## Mechanism and mathematical design

For every old class c, reuse the existing fixed QMC design Z and safe Cholesky factor L_c. Evaluate the actual routed adapter on the full support `X_c=mu_c+Z L_c^T`, compute `T=mean_c Cov(A_g(X_c))`, and set `N(T)=T/max(tr(T),1e-12)`. After the parent's normal QMC-GC state write, compute `S_n` from the post-transport unshrunk `covs_raw` and commit `C_slow <- sym(0.5*N(T)+0.5*S_n)`. Each empirical covariance is a PSD Gram matrix; convex mixing preserves PSD; trace normalization makes the final trace exactly one. No centre Jacobian, covariance replacement, extra gain or readout modification is used.

## Causal path and non-redundancy

The next LEBT build consumes a C_slow aligned with the transported Gaussian frame, changing v_old/v_new and consolidation/overlap before P_A/P_D construction. The empirical QMC term controls orientation error; independent trace normalization controls norm/dose. The two operations are complementary but act on one state object and one boundary. All current-task A-map optimization and stored class Gaussian states remain identical.

## Difference from failed candidates

C033 approximated the pushforward using old-class centre Jacobians and did not normalize the transported operator before EMA. C039 uses the same nonlinear full-support QMC estimator as the Gaussian state transport and explicitly removes scalar scale after every boundary. C016/C021/C026 are not revived: no scalar covariance gauge, tangent covariance substitution or mean closure touches stored Gaussian moments. C007/C012/C017/C022 basis and mask changes are excluded.

## Falsifiable predictions

Every active P0/P3 boundary must serialize c039_tnsc_applied=1, finite effect statistics, complete diagnostics, commit counts 5 and 15 respectively under onset 5, and trace_after=1 within 2e-5. The transported shape-change statistic should be nonzero on nontrivial boundaries. At 30ep/200ep, bounded shape updates should accompany better old/interspersed terminal tasks, not merely newest-task A_inc. Failure of any strict signed delta or coverage threshold, C033-like newest-task loss, P3 F_last erosion, or trace/PSD violation rejects the candidate or its mechanism claim.

## Verification plan

Outer tests will check identity and affine QMC closure, bias invariance, actual routed nonlinear support, PSD/symmetry/unit trace, exact tau EMA, disabled parent parity, one-commit lifecycle, safe-Cholesky counters, fail-closed degeneracies, no-grad state, and same-task JSONL evidence. Controller-only formal evaluation must inspect complete c039 records and task-age terminal vectors alongside all six canonical metrics at the unchanged v3_strict stages.
<!-- WORKER_CARD_BODY_END -->
