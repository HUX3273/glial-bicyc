# C038 Research Specification — RACE: Residual-Augmented Closure for Gaussian Transport

Candidate: C038; generation 1; development parent C015 (`7dfec3241f237c271ae61f773497d01d52c36b6f`). RACE (Residual-Augmented Closure for Exemplar-free transport) is a state-estimation intervention in H6-AR. It does not change training losses, learned maps, optimizer, replay policy, task split, evaluator, B0, budget or Gate.

## 1. Research Question

Can a final-boundary, observable A-map residual improve old-class Gaussian transport while retaining QMC-GC's nonlinear support, rather than replacing its means or covariance? QMC-GC stores `mean(A_g(X))` and `Cov(A_g(X))` for deterministic old-class clouds `X=mu+Z L^T`. It discards the error of the learned old-to-new map against the new-backbone target. C038 asks whether a bounded residual correction reduces distributed terminal retention loss on P0 (10x10), P3 (20x5) and long accumulated compositions without hurting newest-task acquisition.

## 2. Historical Evidence

[E01] C037's immutable 10ep result passed all six signed deltas but failed only P0 coverage, 7/10: P0 `d_A_last/d_A_inc/d_F_last=+1.20/+0.396599/+1.60`; P3 `+1.65/+0.839430/+0.58`, coverage 16/20. Relative to C015 it worsened five P0 and thirteen P3 terminal tasks. Retained diagnostics only contain generic `apg/lebt/pgq/pgq_eval`; active curvature continuity cannot be established. C037 is rejected as an improvement, but its mechanism activation and 30/200ep behavior are unknown.

[E02] C015, the stronger parent, passed 10ep with P0/P3 coverage 8/10 and 16/20 and vectors `+1.44/+0.469095/+1.73`, `+1.94/+0.909362/+0.74`; at 30ep it had P0 `+0.020/+0.268187/-0.430`, coverage 5/10, and P3 coverage 13/20. Distributed old-task retention is the unresolved problem; raw covariance growth is a diagnostic association, not a proven cause.

[E03–E08] C026 `A(mu)` mean closure gave 6/10 and 9/20; C016 scalar birth-trace gauge gave 7/10 and 12/20; C021 local-Jacobian covariance replacement caused early-task/F collapse; C028 frozen-D inverse projection strongly harmed early tasks; C031 margin correction failed P3 coverage; C032 raw-moment synchronization failed both coverage thresholds; C033 centre-Jacobian C_slow transport failed P3 coverage. These falsify their specific mean/covariance replacements, projections and state repairs, not every possible residual estimator. RACE therefore preserves QMC covariance and raw-state semantics and adds a bounded residual instead of substituting a surrogate.

[E09, audited source] The actual base calls `map_class -> Y=A_g(X)` under no-grad, computes `Y.mean` and `Cov(Y)`, and writes these to old `means/covs`; raw routed `covs_raw=Cov(Y)`. The final adapter was trained on current-task pairs `z_old=old_model(images), z_new=model(images)`. `run_h6_reset.patch_eval_official` installs the base normalized-Mahalanobis eval. Exact paths and immutable citations are indexed in `C038_research_evidence.md`.

## 3. Scientific Hypothesis

The final map's residual against a deterministic new-backbone target is an observable boundary-local transport approximation error. A bounded correction using that residual's mean and leading covariance directions should improve old-class state alignment while preserving the QMC mapped covariance and its nonlinear support. The mean correction must be bounded by a quarter residual norm; covariance augmentation must be PSD and preserve total residual trace, so it cannot cause uncontrolled multiplicative covariance growth. If this residual is useful, real post-onset corrections should improve old-task tails and terminal coverage without a plasticity penalty.

This is not C026's mean replacement, C016's covariance shell, C021's Jacobian substitution, C028's inverse projection, C032's raw-moment repair, C033's C_slow transport or C037's optimizer state. It is a new closure of the same QMC-GC state estimator, not a new training objective or post-hoc learned corrector.

## 4. Mathematical Formulation

For an old class `c`, use exactly the inherited QMC `X=[x_1,...,x_N]`, `N=10000,D=64`, and final deployed `f=A_g` (raw adapter pre-onset, LEBT-routed `LEBTSpectralTransport` post-onset). Compute

`Y_i=f(x_i)`, `mu_Q=(1/N)sum_i Y_i`, `Sigma_Q=(1/(N-1))sum_i(Y_i-mu_Q)(Y_i-mu_Q)^T`.

To obtain a target in the current new-backbone coordinates, evaluate the final raw adapter on the frozen old model's current training features:

`z_old^(b)=old_model(images_b)`, `z_new^(b)=model(images_b)`, `h_i=adapter(z_old^(b))`, `q_i=z_new^(b)`, `r_i=h_i-q_i`.

These are current training data only, used under no-grad after all training; `q_i` is a detached target, not a label replay or held-out statistic. Let `M=len(dataset)`, `r_bar=M^{-1}sum r_i`, `Sigma_R=(M-1)^{-1}sum_i(r_i-r_bar)(r_i-r_bar)^T`. This measures residual relative to the final adapter's training target, not `A_g-adapter` (which is zero pre-onset and merely routing post-onset).

A deterministic low-variance QMC residual summary may optionally replace this for tests or diagnostics by fitting the inherited affine support `(W_aff,b_aff)` to `adapter(z_old)->z_new` and using `q_i^*=x_i W_aff+b_aff`, but the **algorithmic primary** is the current-training-feature residual above. The outer engineer must not silently substitute `A_g(X)-adapter(X)` or `A_g(X)-A_g(mu)` for `R`.

Set `mu_R=mu_Q+r_bar`, `mu*=(1-g)mu_Q+g mu_R=mu_Q+g r_bar`, `g=0.25`. Thus `||mu*-mu_Q||<=0.25||r_bar||`; no cloud translation is performed.

For residual shape, use `Sigma_R=U diag(v)U^T` in float64, with negative roundoff clamped at zero. Let `r=min(8,D)>0`, `U_r=U[:,:r]`, `v_j` descending, `bar_v=r^{-1}sum_{j=1}^r v_j`, `beta=0.50`:

`a_j=max(0,1+beta(v_j/bar_v-1))`; `Z=sum_j a_j v_j`; `w_j=a_j*bar_v*r/Z` if `Z>1e-20`, otherwise `w_j=1`.

For `bar_v>1e-12`, `sum_j w_j v_j=sum_j v_j` exactly up to floating point. Define `trace_R=sum_{j=1}^r v_j` as the **retained top-r trace**, not the full D-dimensional trace. Define `Sigma_aug=sum_j (w_j v_j) U_j U_j^T=U_r diag(w⊙v)U_r^T`, with no `1/r` factor. Then `tr(Sigma_aug)=sum_j w_j v_j=trace_R` and `Sigma_aug` is PSD. Uniform retained energy gives `w_j=1` and `Sigma_aug=U_r diag(v)U_r^T`. Define

`Sigma_RACE=Sigma_Q+gamma Sigma_aug`, `gamma=0.05`.

`Sigma_RACE-Sigma_Q` is PSD and has trace `gamma*trace_R`. This preserves the retained top-r residual trace rather than shrinking to a fixed covariance shell. `Sigma_Q`, not `Sigma_RACE`, remains routed `covs_raw`, preserving raw-moment semantics and isolating the correction to `means/covs` used by the readout and next QMC state. Existing `shrink_cov` and optional diagonalization apply afterward.

Under zero residual, `mu*=mu_Q`, `Sigma_RACE=Sigma_Q` exactly. Under identity `A_g=I`, parent mapped moments are preserved and the residual is only the observed target mismatch; RACE must not be claimed to improve an exact affine map without evidence. At boundary `G_c^{t+1}=C(G_c^t,A_t)`, mean movement is bounded by residual norm and covariance addition is PSD and observed-energy bounded; there is no non-PSD residual or multiplicative compounding.

## 5. Algorithm Specification

1. Finish the existing adapter training and evaluation-mode transition unchanged. For each old class, call the inherited `map_class` to obtain `Y`, `mu_Q`, `Sigma_Q` and existing metadata. Keep `Y` and hashes unchanged.
2. Once per boundary (not once per class), under `torch.no_grad()`, iterate the deterministic current `trn_loader.dataset` with `shuffle=False,drop_last=False`, same batch size/workers. Compute `old_model(images)`, `model(images)` and `adapter(old_model(images))`, concatenate all residuals `adapter(z_old)-z_new`. The adapter is raw (unwrapped) here so its target residual is well-defined pre-onset; the deployed `A_g` remains used for `Y`. No target or residual enters any training loss.
3. Compute `r_bar` and full `Sigma_R` using unbiased covariance (`M>1`). Float64 eigendecompose `Sigma_R`, calculate `U_8,w,Sigma_aug` as above. Require finite values. Compute `mu*=mu_Q+0.25*r_bar` and `Sigma_RACE=Sigma_Q+0.05*Sigma_aug`.
4. Write `means[c]=mu*`, `covs[c]=shrink_cov(Sigma_RACE,self.shrink)` with the existing diag branch. Routed `covs_raw[c]=Sigma_Q`; pre-onset retains parent's no-write. Existing QMC hash and mapped cloud remain original `Y`.
5. Preserve all learned parameters, optimizers, LEBT/APG state, births and official eval. RACE adds no persistent residual state, no cloud and no training signal.
6. Aggregate compact class diagnostics into the existing `pgq_s<seed>.jsonl` adapt record: `c038_race_applied_count`, `nonzero_count`, `mean_changed_count`, `cov_changed_count`, `finite_after_count`, `zero_skip_count`, residual/augmented trace ratios, mean-shift norm, residual eig_min/max, and boundary residual norm. Count one per old class; P0 total 450 and P3 total 1900 over all post-task0 boundaries. Diagnostics are never read by the algorithm.

## 6. H6 Integration

Suggested implementation modules (outer Research Engineer only):

- `src/approach/h6_invariant_ops.py`: append `use_amap_residual_closure: bool=False` to `H6InvariantConfig`; do not reorder old fields.
- `src/approach/glia61/config.py`: set `use_amap_residual_closure=True` only in the registered `H6-AR` entry, preserving C015 QMC/Fisher/APG fields.
- `src/approach/pgq_state.py`: add pure residual-moment and RACE helpers; optionally extend `map_class` to return existing `X` for residual evaluation. Default legacy behavior must be exact. No altered `Y` or cloud hash.
- `src/approach/bicyc_lebt.py`: in `_adapt_unrouted_quadrature` and `_adapt_routed`, after adapter training and before the per-class moment loop, collect the boundary residual using raw `adapter`; pass `mu_Q,Sigma_Q,residual` into the RACE helper and then parent state writes. Keep `A_g` for `Y`; raw `adapter` is for target residuals. Add aggregate fields to existing `_pgq.record_task(t,"adapt",extra)`.
- `src/approach/bicyc_lebt_apg.py`: audit-only dependency; no change needed. Preserve constructor, APG support and dispatch.
- `fsccl74/run_h6_reset.py`: no change required. Its `GLIA_H6_VARIANT=H6-AR`, `--normalize`, `patch_eval_official` and official metrics path remain intact.

Call chain: `train_loop -> pre_train_process/LEBT build -> train_backbone/final adapter -> adapt_distributions -> raw-adapter boundary residual -> map_class(A_g) -> RACE moment write -> create_distributions -> base covs_inverted -> official_eval -> acc_tag/official_metrics`.

Required counters are `c038_race_applied_count`, `c038_race_nonzero_count`, `c038_race_mean_changed_count`, `c038_race_cov_changed_count`, `c038_race_finite_after_count`, `c038_race_zero_skip_count`, `c038_race_residual_trace_to_qmc_mean`, `c038_race_augmented_trace_to_qmc_mean`, `c038_race_mean_shift_absmax`, `c038_race_svd_eig_min`, `c038_race_svd_eig_max`, `c038_race_boundary_residual_norm`, all finite. Emit per class only compact summaries, no raw cloud/target sidecar.

## 7. Tensor Contract

`X,Y`: `[N,D]` float32 detached, same adapter device; `z_old,z_new,h`: `[B,D]` detached; concatenated residuals `R`: `[M,D]` float32/float64 for moments, `M>1`, same device. `r_bar,mu_Q,mu*`: `[D]`; `Sigma_Q,Sigma_R,Sigma_aug,Sigma_RACE`: `[D,D]`; `U_8`: `[D,r]`, `r=min(8,D)`; eigenvalues and `w,v`: `[r]` float64 nonnegative.

`Y=A_g(X)` and residual `R=adapter(z_old)-z_new` are computed under `torch.no_grad()`, with raw adapter in `eval()` mode. No `requires_grad`, no parameter gradients, no autograd graph; final `mu*,Sigma_RACE` cast to stored state's original dtype/device before parent covariance processing. `Sigma_R` and `eigh` use float64; symmetrize covariance before and after factorization. No random probes, no extra RNG, no per-class dataset passes. `z_new` is detached throughout and never treated as a trainable target.

## 8. Pseudocode

The authoritative complete statement-level pseudocode is `C038_research_pseudocode.md` in this directory. Principal interfaces:

- `collect_boundary_residual(appr, adapter, trn_loader) -> (R, stats)` under no-grad.
- `compute_residual_closure(R, top_k=8, beta=0.5) -> (r_bar, Sigma_aug, stats)` using float64 `eigh`.
- `apply_race_moments(mu_Q, Sigma_Q, r_bar, Sigma_aug, mean_gain=0.25, gamma=0.05) -> (mu_star, Sigma_race, stats)`.
- `QuadratureState.map_class(c,mu,cov,A_g,device)` remains the inherited Y/meta source; `apply_race_moments` never mutates Y or its hash.
- `_adapt_unrouted_quadrature` and `_adapt_routed`: preserve all training lines, collect raw-adapter residual once per boundary, use `A_g` for QMC mapping and RACE for stored `means/covs`, then preserve parent `covs_raw` semantics.

The pseudocode fixes accumulation, exact zero/low-rank behavior, unbiased covariance, trace normalization, dtype/device and no-grad boundaries, state ordering and compact diagnostics.

## 9. State Lifecycle

`QuadratureState` retains its existing `Z`, `cloud_hashes`, `birth_task`, `last_meta`; RACE adds no persistent residual state and no cloud. Boundary residuals are temporary `[M,D]` tensors, freed after aggregate statistics. The existing QMC hash is for original `Y`, not corrected moments. Per-class `last_meta` may contain only compact summaries, never consumed by training.

The final raw `adapter` and deployed `A_g` are unchanged for the entire boundary. Old `means/covs` are updated in the original class order. Routed `covs_raw=Sigma_Q`; pre-onset retains the parent's no-write (does not import C032's failed synchronization). New classes are born afterward unchanged. On the next boundary, corrected `means/covs` generate QMC clouds. `covs_inverted` is recomputed afterward by base `train_loop` using unchanged normalization/shrinkage. No checkpoint or serialization additions; current fail-closed IUSM behavior stays unchanged.

## 10. Invariants

RACE is isolated to `GLIA_H6_VARIANT=="H6-AR"` and `cfg.use_amap_residual_closure=True`. Other variants and legacy paths have no residual collection, extra allocations, config changes or behavioral effects. Existing `map_class` without RACE retains identical `(Y,meta)`, hash, RNG and moments.

The training loop, raw adapter/A_g forward, warm start, losses, SGD/momentum, scheduler, clipping, QMC `Z/L/X/Y`, `covs_raw` write semantics, births, LEBT `P_A/P_D/U_old/U_new/M_A/M_D/C_slow`, APG and official normalized-Mahalanobis eval are unchanged. RACE never feeds back into a loss, gradient or controller, never uses future/held-out data, and never changes budgets, seeds, canonical metrics or Gate. It is not the closed mean replacement, covariance gauge/Jacobian substitution, inverse-QMC projection, raw-moment repair, C_slow transport or curvature carry.

## 11. Numerical Constraints

Use float64 for residual covariance/eigendecomposition and symmetrize all covariance matrices. Require finite inputs and outputs; `M>1,D>0`. Clamp eigenvalue negative roundoff only if `|lambda|<=1e-10*max(1,lambda_max)`, otherwise raise. `r=min(8,D)`, eigenvalues descending. Define `trace_R=sum_{j=1}^r v_j` as the retained top-r trace; `trace_full=sum_{j=1}^D max(lambda_j,0)` and `tail_trace=trace_full-trace_R` are optional diagnostics only and never enter the RACE covariance formula. `bar_v<=1e-12` makes `Sigma_aug=0` exactly, with `zero_skip=1`; if `Z<=1e-20` for positive residual energy, raise rather than silently inflate. `w>=0`, `sum(w*v)=sum(v)=trace_R`, `Sigma_aug=U_r diag(w⊙v)U_r^T`, and `abs(tr(Sigma_aug)-trace_R)<=1e-6*max(1,trace_R)`.

`Sigma_aug` is PSD, `Sigma_RACE-Sigma_Q` is PSD, and `tr(Sigma_RACE-Sigma_Q)=0.05*trace_R`. `||mu*-mu_Q||<=0.25||r_bar||`. No arbitrary residual clipping or task-dependent floor is allowed. Record `trace_R/max(tr(Sigma_Q),1e-12)` and `tr(Sigma_aug)/max(tr(Sigma_Q),1e-12)` under consistent retained-trace semantics, plus mean shift and eig_min/max. Fail closed for non-finite values, invalid shapes or material negative eigenvalues; never silently switch to a different transport rule.

## 12. Verification Contract

The outer Research Engineer must implement and run these tests against the assigned base plus C038 changes; CPU tensor tests can use small `N,M,D`, and full integration uses the designated server Jittor environment (CPU preferred). They must not change protected files or use task-specific constants.

1. `test_c038_residual_zero_identity`: `R=0` gives `Sigma_aug=0`, `mu*=mu_Q`, `Sigma_RACE=Sigma_Q` exactly within `atol=rtol=1e-7`, `zero_skip=1`; no gradients.
2. `test_c038_residual_mean_formula`: fixed residual with nonzero mean verifies `mu*=mu_Q+0.25*r_bar`, not `A(mu)` or `adapter(X).mean`; no cloud translation.
3. `test_c038_trace_preserving_augmentation`: full-rank/low-rank residual verifies `Sigma_aug=U_r diag(w⊙v)U_r^T` and `tr(Sigma_aug)=trace_R=sum_{j=1}^r v_j` within `1e-6*max(1,trace_R)`, `Sigma_aug` and `Sigma_RACE-Sigma_Q` PSD (`eigvalsh>=-1e-7`), `w>=0`, `sum(w*v)=sum(v)=trace_R`, top-rank cap 8; uniform retained energy gives `w=1` and `Sigma_aug=U_r diag(v)U_r^T`. For `v=[10,5,2,1,1,1,1,1]`, require `sum(w*v)=22` and `tr(Sigma_aug)=22`; for a single nonzero direction require `tr(Sigma_aug)=1`. Check zero/low-rank behavior without NaN or a spurious fail-closed exception. Full-D tail energy is diagnostic-only and is not asserted equal to the rank-r augmentation trace.
4. `test_c038_zero_energy_and_degenerate`: constant residual gives zero residual covariance and exact covariance no-op; one-direction and mixed energy do not NaN; nonfinite inputs and material negative eigenvalues raise.
5. `test_c038_target_residual_collection`: with fake `old_model`, `model`, `adapter`, verify `R=adapter(z_old)-z_new`, dataset order preserved, all samples included once, `adapter.eval()` and no parameter gradients. Pre-onset residual need not be zero; do not assert routing-minus-unrouted semantics.
6. `test_c038_map_class_parity_no_grad`: RACE does not change `X,Y,Z,mapped_hash,cloud_hash` or Python/NumPy/Torch RNG state; original Y returned, no parameter gradients, off path has no residual collection/allocation.
7. `test_c038_state_write_contract`: tiny fake appr verifies `means=mu_Q+0.25*r_bar`, `covs=shrink_cov(Sigma_Q+0.05 Sigma_aug)`, routed `covs_raw=Sigma_Q`, pre-onset no-write, diag applied after RACE exactly as parent.
8. `test_c038_dispatch_and_legacy_isolation`: H6-AR flag on and inherited C015 QMC/Fisher/APG fields unchanged; other variants off and base behavior unchanged.
9. `test_c038_telemetry_finite`: required counters finite, counts equal eligible old classes, zero-skip for zero residual, JSONL round trip parses, no dense residual/target dumps, `finite_after=applied_count`.
10. `test_c038_integration_and_regression`: run focused suite plus `tests.test_r341_pgq`, `tests.test_h6_c015_support_pold_calibration`, `tests.test_h6_ar_foundation` as applicable, relevant state tests and compile/import checks on server. Verify official eval wrapper and base covs_inverted normalization, and no protected diff. Tests are engineering evidence, not Gate success.

Controller-only checks: 10ep all six signed deltas strictly positive, P0>=8/10,P3>=16/20; 30ep same with improved oldest-half terminal mean versus C015; 200ep two-seed mean six deltas positive and per-seed coverage meets Gate. Require post-onset nonzero residual and at least one changed mean/cov, `finite_after=applied_count`, bounded residual/trace ratios across boundaries. Generic counters alone are insufficient.

## 13. Failure Conditions

Engineering errors (outer fixes without scientific revision): using `A_g-adapter` instead of target residual; wrong target sign; using training-mode adapter or shuffled/dropped data; computing residual separately per class; incorrect row/column covariance or missing `M-1`; using `Sigma_RACE` for routed `covs_raw`; modifying `Y`/hash; gradients from residual collection; random probes; device/dtype mismatch; division by zero in `bar_v/Z`; diagnostics on an in-memory-only stream; applying RACE to legacy. These are implementation deviations from Sections 4,7,9,12.

Scientific concerns requiring resume: residual definition cannot be obtained at the required lifecycle point without changing the algorithm; target residual is systematically unrelated to current A_g output and the intended hypothesis no longer follows; trace/PSD/bounded mean properties fail for valid finite inputs; raw adapter versus deployed routed map ambiguity changes the algorithm; or residual is consistently near zero and all changes are inert. Do not lower floors to force activation. A coverage failure alone is not proof of a formula error and is for Controller/postmortem attribution.

## 14. Falsification Criteria

Reject or weaken RACE if: (i) real post-onset nonzero residual and mean/cov corrections are active but any 10ep signed delta is nonpositive or P0<8/10/P3<16/20; (ii) active correction coexists with worsening oldest-half terminal accuracy/F_last, showing misdirected residual closure; (iii) 10ep passes but 30ep has systematic residual/trace growth with coverage loss, rejecting bounded long-horizon usefulness; (iv) 200ep two-seed mean deltas fail or either seed's coverage is below 80%; or (v) only newest-task accuracy improves while old-task terminal deltas become broadly negative. If post-onset residual is exactly zero, label inert/untested rather than effective. Do not infer causality from generic counters, tests or a single seed.

## 15. Expected Mechanism

Measured final-map target residual -> bounded old-class mean correction and small residual-direction support augmentation -> better alignment of stored old Gaussians with the learned new-frame transport and next QMC state -> reduced old-class mean/support drift without modifying backbone plasticity -> improved old-task terminal accuracy/F_last while preserving A_inc and newest acquisition -> broader P0/P3 coverage. P0 should avoid late-task coverage loss; P3 must improve early/intermediate retention, not merely newest tasks.

Long-horizon prediction: on real post-onset boundaries RACE emits finite nonzero corrections with bounded trace/mean-shift ratios, and at 30ep/200ep oldest-half terminal delta against C015 improves rather than only diagonal newest accuracy. If active residual correction fails that prediction, the hypothesis that target residual is useful for Gaussian closure is falsified. Remaining uncertainty: residual measured on current-task training features may not represent old-class Gaussian transport error; RACE tests that uncertainty without changing the learned map or adding replay.

<!-- WORKER_CARD_BODY_BEGIN -->
# C038: Residual-Augmented QMC Gaussian Transport Closure (RACE)

## Scientific hypothesis

A bounded correction from the final A-map's observable residual against the new-backbone target can improve old-class Gaussian transport without replacing QMC's mean/covariance. RACE preserves `Sigma_Q=Cov(A_g(X))`, applies `mu*=mu_Q+0.25*r_bar`, and adds `0.05*Sigma_aug`, where `Sigma_aug` is built from the top 8 residual covariance directions with retained top-r trace preserved exactly. It is computed after training under no-grad from current-task training features and stored sufficient statistics, never from future/held-out data or replay.

## Failure model and historical evidence

C037 passed all six signed 10ep deltas but failed P0 coverage 7/10; its generic retained counters cannot establish active curvature continuity, and it worsened five P0 and thirteen P3 terminal tasks versus C015. C015 passed 10ep but failed 30ep with P0 F_last regression and 5/10 coverage plus P3 13/20. C026 mean closure, C016 scalar covariance gauge, C021 Jacobian covariance replacement, C028 inverse-QMC projection, C031 margin correction, C032 raw-moment synchronization and C033 C_slow transport all failed strict coverage. The design constraint is to preserve QMC support while testing a distinct measurable residual channel; the residual's causal role is a hypothesis, not a Gate-derived fact.

## Mechanism and mathematical design

After training, collect current training features `z_old=old_model(x),z_new=model(x)` and raw-adapter residual `R=adapter(z_old)-z_new`, with `r_bar=mean(R),Sigma_R=Cov(R)`. For `Y=A_g(X)`, keep `mu_Q=mean(Y),Sigma_Q=Cov(Y)` and set `mu*=mu_Q+0.25*r_bar`. With top `r=min(8,D)` eigenpairs `(v_j,u_j)` of `Sigma_R`, `v_bar=mean(v)`, `a_j=max(0,1+0.5*(v_j/v_bar-1))`, `w_j=a_j*v_bar*r/sum(a*v)`, `Sigma_aug=U_r diag(w⊙v)U_r^T` with no `1/r`; hence `tr(Sigma_aug)=sum(w⊙v)=trace_R=sum_{j=1}^r v_j` (retained top-r trace) and `Sigma_aug` is PSD. Store `shrink_cov(Sigma_Q+0.05 Sigma_aug)` to `covs`, `mu*` to `means`, and routed `covs_raw=Sigma_Q` unchanged. QMC design/hash, learned maps, LEBT/APG, optimizer and official normalized-Mahalanobis eval are unchanged.

## Causal path and non-redundancy

The single intervention is the state estimator: target residual -> bounded mean correction plus small residual-shape augmentation -> stored old-class state -> next-boundary QMC/readout alignment -> terminal retention without modifying plasticity or readout. Mean addresses translation mismatch; residual directions address missing uncertainty. The QMC covariance is never discarded, total residual trace cannot inflate, and routed raw moments retain their existing semantics. This is not C026 mean replacement, C016 shell/gauge, C021 covariance replacement, C028 inverse projection, C032 raw-moment repair or C037 curvature carry.

## Falsifiable predictions

At 10ep require all six signed deltas strictly positive and P0>=8/10,P3>=16/20, with real nonzero post-onset residual and changed mean/cov on at least one class and finite JSONL counters. At 30ep require the same Gate plus improved oldest-half terminal accuracy relative to C015, with bounded residual/trace and mean-shift ratios rather than late-chain blow-up. At 200ep require positive two-seed mean canonical deltas and per-seed 80% coverage. If residual correction is active but coverage fails or old-task tails worsen, reject the hypothesis. If residual is exactly zero, label the mechanism inert rather than effective.

## Verification plan

Verify target-residual collection/sign and complete dataset coverage, exact mean formula, top-8 PSD/trace preservation, zero/low-rank behavior, original cloud/hash/RNG parity, no-grad/no-parameter-update boundaries, routed versus pre-onset covs_raw semantics, legacy isolation, H6-AR dispatch and finite candidate-specific JSONL telemetry. Run inherited QMC/APG/H6-AR CPU regression tests in the designated server environment and inspect official normalized-Mahalanobis eval wiring. Formal Gate experiments belong exclusively to Controller; local tests are not experimental promotion.
<!-- WORKER_CARD_BODY_END -->
