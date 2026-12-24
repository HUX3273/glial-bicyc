# C033: Boundary-covariant LEBT slow-operator transport

## Scientific hypothesis

The persistent LEBT slow covariance operator is mixed with current transported scatter without being transformed across feature boundaries. C033 transports its historical term with the Jacobian of the actual routed adapter at each stored old-class centre, using the existing deterministic QMC design, then blends it with current `Sig_n` as before. The intended result is lower coordinate-composition error without changing acquisition, Gaussian state moments, basis selection, APG, or evaluator.

## Failure model and historical evidence

C032 had six positive 10ep aggregates but P0/P3 coverage only 7/10 and 15/20; relative to C015 it lost P3 terminal accuracy on 12 of 20 tasks. Its retained generic counters cannot measure raw-write activation or downstream effects. C015 itself passed 10ep but failed 30ep with P0 `d_F_last=-0.43`, coverage 5/10 and P3 13/20. These observations support heterogeneous terminal retention as the target, not a causal claim that raw covariance coherence is the sole defect.

Base `lebt_controller.py` updates `C_slow <- tau*C_slow+(1-tau)*Sig_n` while `bicyc_lebt.py` transports old-class means/covariances through `A_g`; no transform is applied to `C_slow`. This source-level coordinate mismatch motivates BOST. C012's ordered-QR Fisher basis, C017's basis inertia, C022's mask reweighting, C016/C019 covariance interventions, and C018's APG K transport are not repeated. C032's raw-moment assignment is not inherited; pre-onset semantics remain C015's.

## Mechanism and mathematical design

At each completed adaptation, compute `J_c=dA_g(mu_c)/dmu_c` at every old centre. With the existing whitened QMC design `Z`, factor `C_slow=L L^T` via the existing safe Cholesky policy and form `X=Z L^T`, `Q_c=X J_c^T`. Set

`T(C)=mean_c Q_c^T Q_c/(N-1)`,

then `C_slow <- tau*T(C_slow)+(1-tau)*Sig_n` with `tau=0.5`, where `Sig_n` is trace-normalized current `covs_raw`. The first eligible boundary with no C_slow only records initialization; every boundary with an existing C_slow transports once using the current adapter bank and then discards that bank. Linear maps give the exact law `T(C)=W C W^T`; the actual routed wrapper is used after onset. All state updates are detached and use no new random draws.

## Causal path and non-redundancy

Current-frame historical scatter is projected into the existing old/new bases, so consolidation, `P_A/P_D`, and cycle weights can preserve old geometry without mixing it with older coordinates. Unlike basis substitutions, this leaves `U_old` and its Fisher formula untouched; unlike covariance gauges, it changes no stored Gaussian covariance; unlike APG K transport, it changes no APG state; unlike QMC centre or readout projection closures, it changes no mapped cloud or official decision path. It is a single state-transition intervention with no stacked loss.

## Falsifiable predictions

Every eligible later boundary must serialize nonzero centre-Jacobian transport, complete QMC-point and fallback diagnostics, and finite PSD statistics. P0/P3 10ep must retain all six strictly positive deltas and reach at least 8/10 and 16/20 terminal coverage. Long-horizon success requires improved old/task-age retention at 30ep and 200ep, not merely newest-task gains or positive aggregates. Any non-positive required delta, insufficient per-seed coverage, or broad terminal loss despite verified transport rejects this exact mechanism. Material failure of centre-Jacobian covariance to approximate direct mapped-cloud covariance specifically rejects the local approximation.

## Verification plan

Unit oracles must cover identity and non-symmetric linear maps, routed nonlinear Jacobian orientation, unbiased QMC second moments, first/second commit recurrence, current raw-state normalization, zero/singular covariance, detached state, H6-AR-only isolation, and complete serialized diagnostics. Server CPU checks must additionally verify the real routed wrapper, configuration dispatch, and JSONL evidence. Formal experiments and Gate decisions remain exclusively Controller-owned.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Transport LEBT's persistent C_slow through the current boundary adapter's centre Jacobians before mixing it with current covs_raw, reducing mixed-frame composition error without changing stored moments, basis, APG, losses or evaluator.", "falsifier": "Verified transport that fails any strict signed-delta/coverage requirement, fails to improve age-indexed retention at 30ep/200ep, or materially disagrees with direct nonlinear mapped-cloud covariance falsifies this mechanism or its local approximation.", "activation_counts": ["c033_centre_jacobians", "c033_transport_applied", "c033_commit_count", "c033_qmc_points"], "effect_counters": {"c033_relative_change": "Relative Frobenius change of C_slow under centre-Jacobian transport; nonzero verifies a non-identity effect, not accuracy benefit.", "c033_mean_jac_norm": "Mean Frobenius norm of actual centre Jacobians for each eligible boundary.", "c033_max_jac_norm": "Maximum centre-Jacobian Frobenius norm, used to detect collapse or explosion.", "c033_psd_min_eig": "Minimum eigenvalue of the transported slow operator, with small roundoff tolerated and NaN/Inf forbidden.", "c033_cholesky_fallback": "Whether the existing safe-Cholesky SPD fallback was required.", "c033_slow_trace": "Trace of the blended C_slow after commit; should remain finite and near trace-one current-frame normalization.", "c033_bank_age": "Age of the current Jacobian bank, always zero on normal commits; it certifies no earlier-boundary Jacobian was reused."}} -->

## Engineering verification record (outer Research Engineer)

base_sha: c7032156761d231220a568ef25ccfca748b83e0b
covered_payload_files: 5
sha256_remote_verification: OK (5 files matched)
test_command: /home/hxz/miniconda3/envs/jittor_env/bin/python -B -m unittest -v tests.test_h6_c033_slow_operator_transport tests.test_h6_c015_support_pold_calibration tests.test_r341_pgq tests.test_h6_invariant_ops (CPU, CUDA_VISIBLE_DEVICES="")
test_rounds: 2; final_exit_code: 0; Ran 58 tests; OK
test_log: D:/Desktop/H6 generalization/_test_evolve_C033_01_733993a2_2.log
sha256_manifest: D:/Desktop/H6 generalization/_test_evolve_C033_01_733993a2_payload.sha256.json
design_consistency_check: D:/Desktop/H6 generalization/_evidence_evolve_C033_01_733993a2/design_consistency_check.md
