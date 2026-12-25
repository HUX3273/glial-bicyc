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

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Full-support QMC transport of C_slow through the actual routed A_g, normalized to trace one before the existing EMA, aligns routing history with the transported frame while preventing scalar-dose growth and improving terminal retention.", "falsifier": "Missing/incomplete per-boundary c039 records, trace_after!=1 beyond tolerance, PSD/NaN failure, non-positive strict metrics or coverage loss, C033-like newest-task/P3 F_last erosion, or bounded shape updates without old/interspersed terminal improvement falsifies the candidate or its mechanism claim, including at 30ep and two-seed 200ep.", "activation_counts": ["lebt", "apg", "pgq", "c039_tnsc_applied", "c039_tnsc_commit_count"], "effect_counters": {"c039_tnsc_shape_change_rel": "relative Frobenius orientation change after trace normalization", "c039_tnsc_frame_correction_rel": "relative pre-normalization frame correction", "c039_tnsc_trace_after": "final C_slow trace, required within 2e-5 of one", "c039_tnsc_psd_min_eig": "minimum eigenvalue, required >=-2e-5", "c039_tnsc_n_classes": "old classes included in full QMC covariance", "c039_tnsc_diag_complete": "complete same-task JSONL mechanism record"}} -->

## Engineering verification record (outer Research Engineer)

- task_id: evolve_C039_01_6521ba07; candidate_id: C039; generation: 1
- worktree: D:/Desktop/H6 generalization/glial-bicyc/autoresearch-lifecycle/worktrees/evolve_C039_01_6521ba07_g1
- worktree_base_sha: 51b4c770668521a1ae5c3915b0234b76cd552cde
- changed/added source and test files (5): src/approach/bicyc_lebt.py, src/approach/glia61/config.py, src/approach/h6_invariant_ops.py, src/approach/lebt_controller.py, tests/test_h6_c039_tnsc.py
- server CPU test rounds: 2 (round1 rc c039_suite=1, fixture-only failures; round2 final)
- round2 payload SHA256 manifest: 9 files checked, mismatch=0
- round2 commands (rc): py_compile=0, c039_suite=0, reg_r341_pgq=0, reg_c015=0, reg_h6_invariant_ops=0, reg_scope_inert=0, reg_r343_stage1_wiring=0, reg_h6_ar_foundation=1, base_reg_h6_ar_foundation=1, import_dispatch=0
- round2 c039_suite: tests/test_h6_c039_tnsc.py, 10 tests, OK
- round2 regression: test_r341_pgq.py 9 tests OK; test_h6_c015_support_pold_calibration.py 9 tests OK; test_h6_invariant_ops.py 29 tests OK; test_scope_inert.py 2 tests OK; test_r343_stage1_wiring.py 2 tests OK; test_h6_ar_foundation.py fails identically on the base archive (same single test on base and candidate)
- logs: D:/Desktop/H6 generalization/_test_evolve_C039_01_6521ba07_1.log, D:/Desktop/H6 generalization/_test_evolve_C039_01_6521ba07_2.log
- manifest: D:/Desktop/H6 generalization/_test_evolve_C039_01_6521ba07_payload.sha256.json
- evidence dir: D:/Desktop/H6 generalization/_evidence_evolve_C039_01_6521ba07
- no formal training or Gate run was performed by the outer Research Engineer
