# Claims ledger — what this project can and cannot assert, with evidence grade

Grade definitions
- **A (established)**: verified raw artifact, same-seed paired comparison, effect > 2x MDE, 3/3 seeds.
- **B (directional)**: verified artifact and correct direction on the 3-seed mean, but effect < MDE, or 2/3 seeds.
- **C (measured, not attributed)**: the number is measured but the causal attribution is not isolated.
- **D (hypothesis)**: derives from A/B/C data but has no direct measurement yet.
- **X (not verifiable)**: the required artifact does not exist or cannot be tied to a configuration.

Every row names the artifact that would let a reviewer check it.

**Baseline convention (R137).** "Official B0" in rows written before R137 means the paper-default run
(lambda_bi 5.0) unless stated otherwise; after R137 the acceptance baseline is the hyperparameter-matched
run (B0-H6WEIGHT, lambda_bi 2.95). Rows C3/C4/C5/C8 are therefore reference-only statements. See C27 for
the definition and both sets of numbers.

| # | Claim | Grade | Effect | Artifact |
|---|---|---|---|---|
| C1 | Eq.(27) as implemented in `src/official_metrics.py` matches BiCyc Appendix A.3.2 word for word (weighting by \|C_i\|, stage-then-average for A_inc, `[x]_+` truncation for F). | A | — | `literature/text/01_BiCyc_ICLR2026.txt` lines 1118-1172 vs `src/official_metrics.py` |
| C2 | The historical `A_inc = 67.593` was wrong: it is the diagonal mean, not Eq.(27). Correct value 66.026. | A | 1.57 pp correction | `research/gate0/canonical_metrics.json` vs old summary |
| C3 | At 200ep on P0 (vs **paper-default** official, reference only), H6-RESET beats the protocol-matched official B0 on A_inc. | A | +1.535 pp, sd 0.115, MDE 0.286 (5.4x), 3/3 | 8 archived `acc_tag` sha256 in `research/gate0/acc_tag/` |
| C4 | At 200ep on P0 (vs **paper-default** official, reference only), H6-RESET beats official B0 on A_last. | B+ | +1.433 pp, sd 0.526, MDE 1.308 (clears by 10%), 3/3 | same |
| C5 | At 200ep on P0 (vs **paper-default** official, reference only), H6-RESET has strictly lower F_last than official B0. | **B** | -0.623 pp, sd 0.831, MDE 2.063 (3.3x short), 2/3 | same. **Must be stated as directional, not established.** |
| C6 | At 30ep, the P3 (20 task) margin is 2.1x the P0 (10 task) margin, and P3 passes all three means while P0 fails F. | A for A_last/A_inc, B for F | P3: +2.223 / +1.447 / -0.253; P0: +1.043 / +0.907 / +0.310 | `runs/STAGE30_202613/` 15 runs, `round86` |
| C7 | The prior premise that H6 degrades on T20 is falsified at 30ep. | A (for A_last/A_inc) | dR_end +2.26 (P3) vs +1.12 (P0); dP_slope +0.11 vs -0.21 | `round86`, `score_screen` output |
| C8 | 63% of the A_last margin and 86% of the A_inc margin at 200ep come from the loss weight lambda_bi = 2.95 alone, not from LEBT/APG. | A | control +0.903/+1.317 vs H6 +1.433/+1.535 | `runs/B0H6W_200ep_202613/` 3 seeds, `round70s3` |
| C9 | 100% of the F_last advantage comes from LEBT/APG; the loss weight alone makes F worse in 3/3 seeds. | A for the sign, B for the size | control +1.920 (0/3 favourable) vs H6 -0.623 (2/3) | same |
| C10 | The APG operator refresh cadence is step-based, so the preconditioner is rebuilt 8..340 times per task across the budget ladder and protocols (42.5x). | A (measured + code) | P3/10ep 8, P0/200ep 340 | `round52`, `round84`, `tests/test_apg_refresh_cadence.py` |
| C11 | The APG time constant is NOT a protocol dependence. | A (falsified) | alpha/(1-rho) = 500.000 in all six protocol x budget cases | `round51` |
| C12 | The transport is close to inert on 7 of 10 tasks at 200ep; the whole F margin comes from tasks 0 and 8. | A (measured) | 7 tasks with \|gap\| < 1.3 pp; tasks 0/8 give 4.27 and 3.10 of 6.23 | `round89` |
| C13 | The A_last margin is 97% produced by tasks learned before the transport activated; tasks learned after activation contribute +0.09 pp/task. | A (measured) | +13.90 vs +0.43 of +14.33 | `round88` |
| C14 | Onset at an absolute task index creates a region in which tasks pay a suppression cost with no chance to benefit. | A for the existence (task 9 = -1.23 with dose 0), D for the magnitude of the total loss | — | `round88` |
| C15 | Making the onset index-free (C18) raises the A_last margin. | **D, under test** | pre-registered: tasks 0-4 dose 5 -> 9..5 | C18 30ep running, GPU 7 |
| C16 | A class-conditional (Mahalanobis) normalisation is not a rescaling of a global scalar. | A (proved by construction) | equal-relative-distortion ratio 36.0 (raw/C13) vs 0.8 (class-conditional) | `blockC` R73/R74 |
| C17 | k_norm and C14 have no measurable effect at 10ep or 30ep. | A (null) | max \|delta\| 0.10 pp (10ep), 0.08 pp (30ep) | `round49`, `round86` |
| C18 | The recorded `run_config_hash` is not reproducible from the frozen config, and the runner's own config dumps are overwritten by `apply_policy61`. | A (audited) | recorded c97379ec vs recomputed f99c248a; requested_config.json = {} | `round85b` |
| C19 | H6's mechanism only pays back a forgetting debt created by lambda_bi = 2.95. | **D, under test** | factorial: control +1.920, transport -2.543, net -0.623 | missing cell (lambda_bi 5.0, transport on) |
| C20 | The C28 index-free APG gate is semantically correct and its performance effect is null. | A (null, mechanism verified + measured) | gate open exactly when n_old reaches 20 (tasks 1 -> 0, tasks 2..9 -> 170 routed batches); `never` arm 0/10 tasks routed despite 170 gate calls/task; effect +0.130/+0.026/-0.350 at 10ep seed 0, far below MDE | `runs/C28_LADDER_20261214/*/diag/apg_s0.jsonl` (`routed_per_task`), `src/approach/bicyc_apg.py` `apg_gate_open` |
| C21 | The aligned control differs from the protocol-matched official baseline in exactly one effective knob. | A (audited, field-by-field) | 60 argparse fields identical at P0 and P3; only exp_name/results_path (labels), lamb 5.0->1.0 (inert by code), lambda_bi 5.0->2.95 | `research/audits/ATTRIBUTION_AUDIT_P0_P3.md`, `src/approach/bicyc.py` lambda_bi resolution |
| C22 | Delaying the LEBT onset to 20 old classes (U20) buys a large F_last margin at 200ep P0 at a small A cost. | B (directional, 3 seeds, not yet ladder-complete) | vs official B0: +1.081/+1.191/-2.525; vs H6-REF: -0.223/-0.376/-1.985; F margin 4.7x REF's | `runs/UNIV20_200ep_20261214/*_U20P0`, canonical recompute in `research/EXPERIMENT_REGISTRY.csv` |
| C23 | The official 200ep baseline's forgetting was being mis-read because its metrics were taken from the harness's own summary artefact. | A (corrected) | harness F 16.656 vs canonical Eq.27 recompute 14.788 (mean of 5 seeds) | `phase_summary.json` matrices -> `build_registry.py` canonical path |
| C24 | A large part of the campaign's knob screening entered at 30ep with no 10ep stage. | A (audited) | 15 candidate groups (P0 8 / P3 7) lack a 10ep record; only one of them (U20) ever advanced to 200ep | `research/tools/check_ladder.py`, `research/EXPERIMENT_REGISTRY.csv` |
| C25 | Adding the C30 dose schedule leaves the reference arithmetic bit-identical at kappa=0. | A (byte-level) | U20 10ep P0 s0 on `71cefbd` (no C30) vs `0d3411a` (C30 present, off): same acc_tag sha256 `53c0a114aea46a27...` and identical metrics 20.090/31.542/8.460 | `runs/U20_LADDER10_20261214/...71cefbd...` vs `runs/LADDER10_20261214/...0d3411a...` |
| C26 | An uninformative screening stage is not a skippable stage, and the campaign had been treating it as one. | A (audited, corrected) | 15 candidate groups entered at 30ep; `check_ladder.py` now separates "candidate must climb" from "baseline must exist at the same stage" | `research/tools/check_ladder.py`, `research/EXPERIMENT_PROTOCOL.md` 2 |
| C27 | The acceptance comparison is against the hyperparameter-matched official BiCyc (lambda_bi 2.95), not the paper-default run (lambda_bi 5.0). | A (definition) | Against the matched baseline the candidate is NOT_YET on both protocols: P0 +0.360/-0.153/-4.570, P3 +0.077/-0.653/-5.400; A_inc negative on both, A_last below the 3-seed threshold (0.43x, 0.07x), F_last 2.91x/1.99x. Against the paper-default run the same candidate reads +1.263/+1.164/-2.650 and +0.537/+0.872/-1.833, a reference only | `research/audits/ATTRIBUTION_AUDIT_P0_P3.md`, R137, `final_verdict.py --baseline aligned` |

## What this means for the paper

1. The strongest, most defensible claim is **C3 (A_inc)** and **C8/C9 (attribution)**. A paper built
   on "A_inc is robustly improved, and we can say exactly which component causes it" is stronger
   than one built on a 3-metric sweep where the F effect sits at a third of the detection threshold.
2. **C5 must never be stated as established.** With 3 seeds and sd 0.83 the F effect would need to
   reach ~2.1 pp. Currently 0.62. The honest phrasing is "F_last is lower in 2 of 3 seeds, mean
   -0.62 pp, below the detection threshold at n=3".
3. **C6/C7 are the generalization result** and they are the answer to the project's actual question:
   the mechanism scales with chain length instead of breaking. This is what makes the work a
   protocol-generalization paper rather than a T10 tuning paper.
4. **C12/C13 are the mechanism paper.** "The transport protects only what it can see, and the onset
   index decides what it can see" is a novel, measurable statement about exemplar-free CL that does
   not depend on beating any baseline.
5. C15/C19 are the two live hypotheses. Both have pre-registered directional predictions. A paper
   needs at least one of them to come out positive to have a *method* contribution rather than only
   a *diagnostic* contribution.
