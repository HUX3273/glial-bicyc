# C035: Neutral-birth reactivation activates H6's dormant Ca readout

## Scientific hypothesis

H6 already evaluates LEBT with a Ca-weighted raw Mahalanobis readout, but its per-class Ca buffer is initialized to zero and never written in production. C035 tests whether measuring the native per-class pattern-completion signal and assigning a neutral lower-median prior to newborn classes can activate this readout without biasing against the newest task. The mechanism should improve terminal coverage while preserving C015's training, QMC-GC transport, LEBT routing, and APG gradients.

## Failure model and historical evidence

C034 kept all six 10ep aggregate deltas positive but coverage fell to P0 7/10 and P3 13/20; all six deltas also decreased relative to C015, and P3's newest terminal delta was -3.0 against B0. Its bundle lacks candidate-specific projection counters, so the precise TCP-APG activation is unknown and the failure does not reject every conflict projection. C015 itself passed 10ep at 8/10 and 16/20 but failed 30ep with P0 d_F_last=-0.43, P0 5/10, and P3 13/20. These results require both a non-gradient mechanism and a long-horizon test.

The new source fact is direct: `class_ca_states` has no production writer, `ca_protect_gate` is therefore exactly one, and `_reactivation` already supplies a detached per-class cosine pattern-completion statistic on the adaptation path.

## Mechanism and mathematical design

For old class `c`, batch `b`, current features `z_{b,i}`, and pre-transport mean `mu_c`, compute the existing statistic

`r_{b,c}=max_i max(0,cos(z_{b,i},mu_c))`, then `R_c=mean_b(r_{b,c})` over every routed adaptation batch. Write `R_c` atomically to `class_ca_states[c]` after adaptation. At prototype birth, assign every new class `torch.median(R_old)` (the lower median for even populations), or zero when no old population exists.

The unmodified readout computes `u_c=(R_c-R_min)/(R_max-R_min)` when the span exceeds `1e-8`, `g_c=clamp(1-0.08*u_c,0.5,1)`, and `score_c=-g_c*d_c`. Thus supported classes receive the bounded advantage `(1-g_c)d_c`, with `g_c in [0.92,1]`. Degenerate Ca is exactly the parent. Median birth preserves the old Ca range, and equal newborn Ca leaves current-task TAw rankings unchanged at birth.

## Causal path, non-redundancy, and difference from failed candidates

The path is `measured support -> bounded readout calibration -> reduced cross-class competition error -> broader terminal retention`. C035 changes no loss, gradient, optimizer, A-map, Gaussian moment, LEBT basis, or APG operator. It is therefore non-redundant with C034's per-sample gradient projection, C015's APG weight calibration, and previous transport/basis/covariance candidates. Unlike age- or exposure-based protection, it has no task-position signal and no unconditional old-class bonus.

## Falsifiable predictions

- P0 should retain at least C015's 8/10 coverage and all positive aggregate deltas; P3 should recover toward at least 16/20 without the newest-task penalty seen in C034.
- Candidate JSONL must show positive old updates at eligible routed boundaries and non-unit gates on at least one boundary. The immutable generic `lebt` count should become `T+B_nonunit` because one extra record is written per non-unit boundary.
- At 30ep and 200ep, repeatedly recomputed Ca should remain non-degenerate without cumulative contraction; oldest-half terminal retention should improve without newest-only acquisition loss. Active gates accompanied by C015's 30ep collapse, negative 200ep mean deltas, per-seed coverage failure, or an A_inc/newest-task sacrifice falsify the mechanism. Uniform Ca everywhere means the mechanism is untested rather than validated.

## Verification plan

Unit tests must check native cosine/max/mean values, atomic ready-state updates, odd/even lower-median birth, exact gates `[1,0.96,0.92]` for Ca `[0,0.5,1]`, degenerate parent parity, unchanged newborn TAw argmin, H6-AR-only enablement, disabled-path state/gradient parity, finite diagnostics, and the extra-LEBT-line contract. A synthetic MRO smoke must verify routed begin/accumulate/finish/birth ordering and zero gradient through Ca. Controller experiments must independently evaluate all canonical metrics and per-task coverage; generic counters alone are not proof of benefit.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Native per-class pattern-completion reactivation, combined with a neutral lower-median prior at class birth, can activate H6's dormant bounded Ca readout and improve broad terminal coverage without changing gradients, transport, or systematically penalizing newborn classes.", "falsifier": "With verified non-unit gates, failure of matched canonical metrics or P0/P3 coverage, renewed newest-task loss, or active 30ep/200ep age-tail collapse falsifies this exact mechanism. Uniform Ca on every eligible boundary means the mechanism is untested, not validated.", "activation_counts": ["lebt", "apg", "pgq", "pgq_eval"], "effect_counters": {}} -->

## Engineering verification record (outer Research Engineer)

Base SHA: `2e083453bab294b6b82b7c9c1698ed269c924fa5`.
Payload manifest: `D:\Desktop\H6 generalization\_test_evolve_C035_01_c9a173e9_payload.sha256.json` (8 files; server SHA256 verified `8` files, mismatches `0`).
Final passing round: server isolated test round 2 (`_evidence_evolve_C035_01_c9a173e9/server_test_round2.json` and `test_round2_full.log`).
Targeted C035 CPU tests: 13 ran, OK (skipped=1 CUDA-only test), 12 CPU tests passed. C035 CUDA suite on idle GPU `1`: 13 ran, OK (13/13 passed).
Regression runs: 10 regression files passed identically on candidate and base (78 tests OK each); `test_h6_ar_foundation.py` had 1 pre-existing failure `test_variant_registered_and_equal_to_clean_foundation` at line 25 on both candidate and pristine base (3 ran each). Full discovery (including known-hanging `test_h6_autoresearch_reliability.py` `TestSimulatedLifecycle`) was not run.
Log paths: `D:\Desktop\H6 generalization\_test_evolve_C035_01_c9a173e9_2.log`, `D:\Desktop\H6 generalization\_evidence_evolve_C035_01_c9a173e9\test_round2_full.log`.

### Changed files (`changed_files`)

- `research/h6_autoresearch/candidate_cards/C035-impl.md`
- `research/h6_autoresearch/research_specs/C035_research_evidence.md`
- `research/h6_autoresearch/research_specs/C035_research_pseudocode.md`
- `research/h6_autoresearch/research_specs/C035_research_spec.md`
- `research/h6_autoresearch/research_specs/C035_scientific_fields.json`
- `src/approach/bicyc_lebt.py`
- `src/approach/glia61/config.py`
- `src/approach/h6_invariant_ops.py`
- `tests/test_h6_c035_reactivation_ca.py`

### Per-command exit codes (server round 2)

- `c035_suite_candidate` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c035_reactivation_ca.py -v` -> exit `0` (Ran 13 tests in 0.069s; OK (skipped=1))
- `reg_candidate_test_h6_invariant_ops.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_invariant_ops.py` -> exit `0` (Ran 29 tests in 0.361s; OK)
- `reg_base_test_h6_invariant_ops.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_invariant_ops.py` -> exit `0` (Ran 29 tests in 0.186s; OK)
- `reg_candidate_test_h6_ar_foundation.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_ar_foundation.py` -> exit `1` (Ran 3 tests in 0.013s; FAILED (failures=1))
- `reg_base_test_h6_ar_foundation.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_ar_foundation.py` -> exit `1` (Ran 3 tests in 0.012s; FAILED (failures=1))
- `reg_candidate_test_h6_c015_support_pold_calibration.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c015_support_pold_calibration.py` -> exit `0` (Ran 9 tests in 0.996s; OK)
- `reg_base_test_h6_c015_support_pold_calibration.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c015_support_pold_calibration.py` -> exit `0` (Ran 9 tests in 1.099s; OK)
- `reg_candidate_test_h6_c009_separability_apg_exposure.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c009_separability_apg_exposure.py` -> exit `0` (Ran 3 tests in 0.006s; OK)
- `reg_base_test_h6_c009_separability_apg_exposure.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c009_separability_apg_exposure.py` -> exit `0` (Ran 3 tests in 0.005s; OK)
- `reg_candidate_test_apg_refresh_cadence.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_apg_refresh_cadence.py` -> exit `0` (Ran 7 tests in 0.427s; OK)
- `reg_base_test_apg_refresh_cadence.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_apg_refresh_cadence.py` -> exit `0` (Ran 7 tests in 0.357s; OK)
- `reg_candidate_test_r341_pgq.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r341_pgq.py` -> exit `0` (Ran 9 tests in 0.504s; OK)
- `reg_base_test_r341_pgq.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r341_pgq.py` -> exit `0` (Ran 9 tests in 0.519s; OK)
- `reg_candidate_test_r342_1_readout_parity.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r342_1_readout_parity.py` -> exit `0` (Ran 8 tests in 0.104s; OK)
- `reg_base_test_r342_1_readout_parity.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r342_1_readout_parity.py` -> exit `0` (Ran 8 tests in 0.087s; OK)
- `reg_candidate_test_r343_stage1_wiring.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r343_stage1_wiring.py` -> exit `0` (Ran 2 tests in 0.014s; OK)
- `reg_base_test_r343_stage1_wiring.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r343_stage1_wiring.py` -> exit `0` (Ran 2 tests in 0.014s; OK)
- `reg_candidate_test_r352_readout_scope.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r352_readout_scope.py` -> exit `0` (Ran 5 tests in 0.067s; OK)
- `reg_base_test_r352_readout_scope.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_r352_readout_scope.py` -> exit `0` (Ran 5 tests in 0.061s; OK)
- `reg_candidate_test_scope_inert.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_scope_inert.py` -> exit `0` (Ran 2 tests in 0.051s; OK)
- `reg_base_test_scope_inert.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_scope_inert.py` -> exit `0` (Ran 2 tests in 0.046s; OK)
- `reg_candidate_test_lamb_inert.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_lamb_inert.py` -> exit `0` (Ran 2 tests in 0.597s; OK)
- `reg_base_test_lamb_inert.py` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_base_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_lamb_inert.py` -> exit `0` (Ran 2 tests in 0.586s; OK)
- `c035_suite_cuda` (cwd `/tmp/h6_test_evolve_C035_01_c9a173e9_2`): `/home/hxz/miniconda3/envs/jittor_env/bin/python -B tests/test_h6_c035_reactivation_ca.py` -> exit `0` (Ran 13 tests in 2.657s; OK)
