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

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Final raw-adapter target residuals provide a bounded correction to old-class QMC-GC state while preserving mapped support. RACE applies a quarter residual mean shift and 5% top-8 residual-direction covariance augmentation with exact residual trace conservation, without changing losses, learned maps, optimizer or official readout.", "falsifier": "If post-onset nonzero residual and state changes are active but 10ep coverage or any signed delta fails, or residual/trace corrections grow with worsening old-task tails at 30ep/200ep, reject the residual-closure hypothesis. Zero post-onset residual means inert, not beneficial.", "activation_counts": ["c038_race_applied_count", "c038_race_nonzero_count", "c038_race_mean_changed_count", "c038_race_cov_changed_count", "c038_race_finite_after_count", "c038_race_zero_skip_count"], "effect_counters": {"c038_race_residual_trace_to_qmc_mean": "Mean over old classes of trace_R/max(trace(Sigma_Q),1e-12), where trace_R=sum of the retained top-r residual eigenvalues and equals trace(Sigma_aug).", "c038_race_augmented_trace_to_qmc_mean": "Mean over old classes of 0.05*trace(Sigma_aug)/max(trace(Sigma_Q),1e-12), measuring actual covariance augmentation.", "c038_race_mean_shift_absmax": "Maximum over old classes of ||mu_star-mu_Q||, which must equal 0.25||r_bar||.", "c038_race_svd_eig_min": "Minimum retained top-8 nonnegative residual eigenvalue per boundary.", "c038_race_svd_eig_max": "Maximum retained top-8 nonnegative residual eigenvalue per boundary.", "c038_race_boundary_residual_norm": "Frobenius norm of the full current-training raw-adapter residual, collected once per boundary."}} -->

## Engineering verification record (outer Research Engineer)

- Task: `evolve_C038_01_c5961789`; candidate: `C038`; generation: 1.
- Worktree: `D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C038_01_c5961789_g1`; assigned base SHA: `7ab2c900c93b4151a4bce88b1a72872fcc4271cf`.
- Modified source files: `src/approach/pgq_state.py`, `src/approach/bicyc_lebt.py`, `src/approach/h6_invariant_ops.py`, `src/approach/glia61/config.py`; new test: `tests/test_h6_c038_race.py`; research deliverables under `research/h6_autoresearch/research_specs/`; this candidate card.
- Protected files (`fsccl74/run_h6_reset.py`, `src/approach/bicyc_lebt_apg.py`, `src/approach/lebt_controller.py`, `src/approach/bicyc.py`, `tools/autoresearch/`) unchanged; no worker git commit/push; no training or GPU use.
- One B-class research revision (same Research Scientist AID, recorded in `research_specs/revision_log.md`): `Sigma_aug = U_r diag(w⊙v) U_r^T` with retained top-r trace `trace_R=sum_{j<=r} v_j`; no algorithmic edits by the Engineer.
- Independent server test copy (CPU, `CUDA_VISIBLE_DEVICES=""`, `PYTHONDONTWRITEBYTECODE=1`, Jittor env python) overlaid from C015 snapshot `7dfec3241f23` (byte-identical to base for all non-`tools/autoresearch` files) plus 10 payload files; SHA256 verified 10/10 (`_test_evolve_C038_01_c5961789_payload.sha256.json`, `payload_round3.sha256.json`).
- Server test rounds: round 1 failed 5/10 C038 tests (test-side/interface bugs fixed by Engineer); round 2 passed 10/10; round 3 final after LF normalization passed 10/10. Three rounds total, 0 additional B-class resumes.
- Final commands and exit codes (log: `D:/Desktop/H6 generalization/_test_evolve_C038_01_c5961789_3.log`; JSON: `D:/Desktop/H6 generalization/_evidence_evolve_C038_01_c5961789/server_test_round3.json`):
  - `python -B -m py_compile src/approach/pgq_state.py src/approach/bicyc_lebt.py src/approach/h6_invariant_ops.py src/approach/glia61/config.py tests/test_h6_c038_race.py` → rc=0.
  - `python -B tests/test_h6_c038_race.py -v` → rc=0, Ran 10, OK.
  - `python -B tests/test_r341_pgq.py` → rc=0, Ran 9, OK.
  - `python -B tests/test_h6_c015_support_pold_calibration.py` → rc=0, Ran 9, OK.
  - `python -B tests/test_h6_invariant_ops.py` → rc=0, Ran 29, OK.
  - `python -B tests/test_scope_inert.py` → rc=0, Ran 2, OK.
  - `python -B tests/test_h6_ar_foundation.py` → rc=1, Ran 3, 1 failure at line 25 `asdict(ar)==asdict(clean)`; identical failure reproduced on unmodified base copy (`base_h6_ar_foundation` rc=1, same line), pre-existing stale test.
  - import/dispatch check (`candidate_h6_config('H6-AR').use_amap_residual_closure is True`, other variants/legacy off, `bicyc_lebt_apg.Appr` import) → rc=0.
- Design consistency check: `D:/Desktop/H6 generalization/_evidence_evolve_C038_01_c5961789/design_consistency_check.md`.
