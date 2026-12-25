# C040: Discriminative-Subspace-Aware Transport Decay

## Scientific Hypothesis
Transport decay based on effective discriminative rank, not raw class count, recovers late-chain plasticity without sacrificing early retention. The effective rank of between-class scatter measures actual subspace occupancy; cubic decay on this normalized rank provides a protocol-generic, scale-free transport modulation.

## Failure Model & Historical Evidence
R115/R122/R123 established that late-chain (tasks 6-9) accuracy deficit is caused by transport strength, not distillation weight. C31's raw class fraction decay failed because raw count poorly proxies discriminative subspace. C038/C039 failed on coverage with active but insufficient mechanisms. C015's APG calibration was active but didn't prevent transport covariance accumulation. The binding constraint is the mismatch between transport strength and actual discriminative subspace occupancy.

## Mechanism & Mathematical Design
Compute effective rank `r_eff(theta=0.90)` from eigenvalues of between-class scatter `Sb`. Decay transport blend by `g = 1 - (r_eff/S)^3`. Scale APG operator: `P_eff = (1 - b*g) I + b*g P_APG`. Eigenvalue analysis in float64 on CPU for stability. No new persistent state; computed on-the-fly from stored means.

## Causal Path & Non-redundancy
Single-factor change: only the transport decay function changes. APG support priors, adapter training, loss terms, and evaluation are untouched. The mechanism is complementary to C015's support calibration (which addresses direction weighting, not overall strength) and distinct from C031's raw count decay.

## Difference from Historical Failures
C031 used raw `n_old/(n_old+n_new)` which conflates class count with subspace occupancy. C040 uses effective rank of `Sb` eigenvalues, which measures actual discriminative structure. C008's raw displacement gate was monotone and aggressive; C040's rank-based decay is bounded and structure-aware.

## Falsifiable Predictions
- P0/200ep tasks 6-9 accuracy delta improves by >= 1.0 pp vs C015 parent.
- F_last margin shrinks but stays positive (not catastrophic).
- `r_eff` increases monotonically with task index but with decreasing marginal rate.
- At 30ep, P0 coverage >= 8/10 and P3 >= 16/20 maintained.

## Verification Plan
Unit tests for eigenvalue computation, decay shape, and blend scaling. Integration test for operator activation across boundaries. 10ep smoke test on P0. Canonical 10ep/30ep/200ep gates via Controller.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Transport decay based on effective discriminative rank of between-class scatter eigenvalues recovers late-chain plasticity without sacrificing early retention. Effective rank measures actual discriminative subspace occupancy, providing a protocol-generic signal for transport strength modulation.", "falsifier": "P0/200ep tasks 6-9 accuracy delta does not improve; r_eff saturates early; 30ep coverage drops below thresholds; eigenvalue spectrum shows no meaningful structure", "activation_counts": ["apg", "pgq"], "effect_counters": {}} -->

## Engineering verification record (outer Research Engineer)

Changed files (worktree vs base):
- research/h6_autoresearch/candidate_cards/C040-impl.md
- research/h6_autoresearch/research_specs/C040_research_evidence.md
- research/h6_autoresearch/research_specs/C040_research_pseudocode.md
- research/h6_autoresearch/research_specs/C040_research_spec.md
- research/h6_autoresearch/research_specs/C040_revision_log.md
- research/h6_autoresearch/research_specs/C040_scientific_fields.json
- src/approach/bicyc_lebt_apg.py
- src/approach/glia61/config.py
- src/approach/h6_invariant_ops.py
- tests/test_h6_c040_rank_transport_decay.py

- Base SHA: becfdd0f5e627cb3a2746e1e6981c7eef268e96f; payload files: 9; server SHA256 check: 9/9 match, 0 mismatch.
- Round 1 (server CPU, jittor_env, CUDA_VISIBLE_DEVICES=""): py_compile rc=0; c040_suite Ran 8 tests, 7 OK / 1 FAIL (wrong oracle assertion in the new test: eig_top1_frac > eig_top4_frac; fixed in tests only, src unchanged).
- Round 2 (server CPU, fresh /tmp unpack, same 9-file payload): py_compile rc=0; tests/test_h6_c040_rank_transport_decay.py Ran 8 tests OK; dispatch rc=0 ("dispatch ok 28"); regressions rc=0: test_h6_c015_support_pold_calibration (9 OK), test_h6_invariant_ops (29 OK), test_r341_pgq (9 OK), test_scope_inert (2 OK), test_r343_stage1_wiring (2 OK), test_apg_onset (5 OK), test_apg_subspace (5 OK), test_dose_schedule (7 ok lines), test_h6_c009_separability_apg_exposure (3 OK).
- Logs: D:/Desktop/H6 generalization/_test_evolve_C040_01_aa75e394_1.log, D:/Desktop/H6 generalization/_test_evolve_C040_01_aa75e394_2.log; payload manifest: D:/Desktop/H6 generalization/_test_evolve_C040_01_aa75e394_payload.sha256.json; evidence: D:/Desktop/H6 generalization/_evidence_evolve_C040_01_aa75e394/ (design_consistency_check.md, server_test_round1.json, server_test_round2.json, payload_round1.sha256.json, payload_round2.sha256.json).
- Worker did not run formal training; canonical 10ep/30ep/200ep gates are Controller-side.
