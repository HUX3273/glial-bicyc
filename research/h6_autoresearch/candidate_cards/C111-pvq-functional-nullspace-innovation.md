# C111 — PVQ Functional-Nullspace Innovation Reinvestment (FNIR)

- Candidate: C111
- Parent: C101 PVQ, exact source commit 08d06ee8c598cfc8e9cdd45f940e7ab1aeee405b
- Branch: brain/C111-PVQ-FNIR
- Direction: open_direction; functional old-readout sensitivity × current-task empirical Fisher
- Failure being addressed: C101 PVQ has positive aggregate 200ep metric deltas vs B0-H6WEIGHT but terminal coverage 6/10 on P0 and 9–10/20 on P3; taskwise decomposition shows a large negative immediate acquisition I, especially P3 late tasks, offset only partially by positive relative retention R.
- Hypothesis: some APG-suppressed CE gradient is functionally redundant for old-class Gaussian decision margins but discriminative for the current task. Reinvest only this component, smoothly weighted by generalized current-Fisher / old-margin-Fisher eigenvalues.
- Mathematical object: old margin Jacobian Fisher F_old from nearest competing class Mahalanobis margins at stored class means; current empirical CE Fisher F_new from the exact linear-head per-example feature gradients; generalized operator A=(F_old/trace(F_old)+I/D)^(-1/2) [F_new/trace(F_new)] (...)^(-1/2); smooth gate λ/(1+λ).
- Intervention: add a bounded, per-example CE-only correction to the APG-routed shared feature gradient. Do not change KD, AC, classifier/distiller/adapter parameter gradients, LEBT, Gaussian transport, or PVQ.
- Distinction: not another CE/KD merger (C099/C109 SCC), not one-sided PCGrad (C065/C034), not APG-off (C019), not a new fixed-rank LEBT basis (C003/C016), not margin loss (R376 LBMT), not A-map boundary regression (C106).
- Falsifier: no measurable APG attenuation; old margin Fisher full-rank with no useful generalized innovation; correction is safety-masked to near zero; or active correction fails to improve late-task I / coverage while preserving PVQ-parent F_last.
- Required diagnostics: APG attenuation eigenspectrum; old/new Fisher spectra and ranks; generalized eigenvalues/gates; correction energy and old-margin/new-Fisher quadratic energy; raw/routed/corrected CE norms and cosines; per-example safety mask; full taskwise I/R/D and PVQ decision telemetry.
- Promotion: strict Official-B0 gates at 10ep seed0, 30ep seed0, 200ep seeds0/1 (ΔA_last=candidate−B0>0, ΔA_inc=candidate−B0>0, ΔF_gain=B0_F_last−candidate_F_last>0); at 200ep every seed/protocol has >=80% coverage. Also no F_last or coverage degradation vs exact matched C101 PVQ parent. No tuning after a failed stage.
- Implementation: helper committed at src/approach/h6_functional_innovation.py and initial tests at tests/test_h6_functional_innovation.py; production wiring, integration tests and experiments are Executor-owned per H6_PVQ_FNIR_EXECUTOR_TASKBOOK.md.
