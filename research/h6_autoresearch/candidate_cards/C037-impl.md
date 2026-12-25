# C037: Curvature-only A-map continuity with fresh momentum

## Scientific hypothesis

A persistent diagonal second moment of clipped adaptation gradients can stabilize successive A-map fits without carrying stale update direction. A per-tensor-relative gain bounded in `(0,2]` should reduce anisotropic boundary-composition damage while preserving plasticity.

## Failure model and historical evidence

C036's 10ep and 30ep P0/P3 matrices are byte-identical to C015, so its eval-only self-distance gauge changed zero predictions. At 30ep it retained P0 5/10 and P3 13/20 coverage, with P0 `d_F_last=-0.430`. This leaves the upstream retention defect unresolved; it does not prove that self-distance miscalibration is causally irrelevant. C005/C020/C025 direction-carry variants and C030's A-loss normalization also failed coverage, motivating curvature-only—not momentum or global-dose—continuity.

## Mechanism and mathematical design

For clipped pre-weight-decay gradient `g̃`, persist `v←ρv+(1-ρ)g̃²` and its bias-correction count across adaptation boundaries, with `ρ=0.99`. Fresh momentum remains `m←0.9m+(g̃+5e-4p)`. For `v̂=v/(1-ρ^n)` and per-tensor `r=sqrt(mean(v̂))`, apply

`q=2(r+1e-8)/(sqrt(v̂)+r+2e-8)`,   `p←p-ηq⊙m`.

Uniform or zero second moments give `q=1` exactly; all inputs give `0<q≤2`. Only adaptation-time A-map SGD changes. Backbone training, scheduler, LEBT/APG, QMC-GC, Gaussian state, and evaluation remain unchanged.

## Causal path, non-redundancy, and distinction from failures

The mechanism targets relative coordinate conditioning, not gradient direction, covariance closure, readout scaling, or global loss dose. Unlike C005/C020/C025, no momentum crosses a boundary. Unlike C030, uniform-energy updates reduce exactly to parent SGD and per-coordinate amplification is bounded. The expected chain is smoother A-map composition → less old-support damage → improved age-tail coverage without sacrificing A_inc.

## Falsifiable predictions

Raw `c037_curvature_*` records must show non-unit gains, positive steps, loaded `(v,n)` after the first boundary, bounded `q`, and zero carried momentum. At 30ep, P0/P3 coverage should move toward at least 8/10 and 16/20 with all six signed deltas positive; oldest-half terminal deltas should improve relative to C015. At 200ep, bounded active gains should not coexist with continued early-task collapse. Failure under verified non-unit carry falsifies sufficiency; unit-only gains make the experiment mechanism-inconclusive.

## Verification plan

Closed-form tests must verify the uniform/zero identities, anisotropic values, first-step bias correction, exact SGD parity under uniform gradients, fresh momentum across boundaries, atomic non-finite rejection, scheduler invariance, legacy isolation, and raw diagnostics. Controller-owned 10ep/30ep/200ep canonical matrices and strict coverage remain the only formal scientific adjudication.

<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Persistent diagonal A-map gradient energy with fresh momentum and a per-tensor-relative gain bounded in (0,2] reduces anisotropic boundary-composition damage without carrying stale direction or changing global loss dose. Uniform or zero second moments exactly recover parent SGD.", "falsifier": "Raw C037 records show non-unit gains and loaded (v,n) after the first boundary, yet strict P0/P3 coverage or signed deltas fail, oldest-half retention does not improve at 30ep, or early-task collapse persists at 200ep. Unit-only gains or missing carry make the result mechanism-inconclusive.", "activation_counts": ["apg", "lebt", "pgq", "pgq_eval"]} -->

## Engineering verification record (outer Research Engineer)

- Base SHA: `5a214ae103179c2aa5ce665f33c4144210aedd44`
- Changed/new files: `research/h6_autoresearch/candidate_cards/C037-impl.md`, `research/h6_autoresearch/research_specs/C037_research_evidence.md`, `research/h6_autoresearch/research_specs/C037_research_pseudocode.md`, `research/h6_autoresearch/research_specs/C037_research_spec.md`, `research/h6_autoresearch/research_specs/C037_scientific_fields.json`, `src/approach/bicyc_lebt.py`, `src/approach/glia61/config.py`, `src/approach/h6_amap_curvature.py`, `src/approach/h6_invariant_ops.py`, `tests/test_h6_c037_amap_curvature.py`
- Server verification (independent pinned copy, CPU): `PYTHONPATH=<tmp>/repo/src:<tmp>/repo`, `CUDA_VISIBLE_DEVICES=""`, `/home/hxz/miniconda3/envs/jittor_env/bin/python -B`
- Commands / exit codes (round 2): py_compile=rc0; c037_suite=rc0; reg_c015=rc0; reg_r341_pgq=rc0; import_dispatch=rc0
- Payload SHA256 verification: 9/9 files matched the manifest
- Unit tests: `tests/test_h6_c037_amap_curvature.py` 13/13 OK; inherited `tests/test_h6_c015_support_pold_calibration.py` 9/9 OK; inherited `tests/test_r341_pgq.py` 9/9 OK; `py_compile` rc=0; import/dispatch check OK
- Objective round count: 2 CPU server rounds (round 1: suite 13/13 OK, inherited 9/9 and 9/9 OK, only the driver's inline `legacy` check failed; round 2: all commands rc=0)
- Logs: `D:/Desktop/H6 generalization/_test_evolve_C037_01_46477bec_1.log`, `D:/Desktop/H6 generalization/_test_evolve_C037_01_46477bec_2.log`
- Manifest: `D:/Desktop/H6 generalization/_test_evolve_C037_01_46477bec_payload.sha256.json`
- Server result: `D:/Desktop/H6 generalization/_evidence_evolve_C037_01_46477bec/server_test_round2.json`
