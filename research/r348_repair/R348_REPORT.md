# R348 — Corrected DSP offline audit (no training)

**Verdict: `INCONCLUSIVE`.** No DSP loss, no optimizer.step, no adapter update, no B0/10ep/30ep/200ep, no Ca/QMC-GC/readout change, no R346 capsule modification.

## 1. Identity & preservation (Stage 0A)

- Parent pinned at `eb6121440a3981e0c8feb4a32df69cd000cf6cf1`; source HEAD `eb6121440a3981e0c8feb4a32df69cd000cf6cf1`, clean=True.
- R347 outputs preserved immutable (SHA256): dsp_offline_result.json=8d47d6fe6746, stage0a_capsule_audit.csv=8789d6568e15, stage0b_boundary_metrics.csv=cf63dad47d2e, stage0c_gradient_metrics.csv=830a97ef4468.
- Input file hashes: capsule.py=b85e0826366f, pgq_state.py=c58c812eec15, score_helper.py=21c66ddd2b0d.
- Math-contract unit tests: 8/8 OK (unflatten round trip, quadratic directional derivative, moment recompute after perturbation, generating-class labels, normalized-margin units, summary-from-rows, profile RMS/scale invariance, class bootstrap).
- Node sets: F_fit, U_train, U_hold0, U_hold1, U_hold2, U_hold3; derived from run_seed+S only, disjoint; never protocol/task ID.
- A0 objective: MSE(A(z_old),z_new) + 1.0*loss_ac(A(z_old),1.0); resolved runner --alpha/--beta and no ECAF keys. Every J_U(theta) evaluation recomputes student moments/precision from F_fit under current theta.

## 2. Boundary coverage

- Valid boundaries: 26; blocked: 2 (P0/t1:PRESTATE_UNAVAILABLE, P3/t1:PRESTATE_UNAVAILABLE).
- Post-moment reconstruction max error: 3.81e-06 (threshold 1e-2). A fingerprint + Z hash match all valid boundaries.

## 3. Corrected teacher reliability (generating-class top-1)

| proto | n | teacher gc-top1 | student gc-top1 | old-block win T/S | old→new takeover | gc boot mean [lo,hi] |
|---|---:|---:|---:|---|---|---|
| P0 | 8 | 0.4014 | 0.3752 | 0.948 / 0.919 | 0.081 | 0.0262 [0.0176, 0.0350] |
| P3 | 18 | 0.2679 | 0.2349 | 0.952 / 0.943 | 0.057 | 0.0329 [0.0206, 0.0455] |

Teacher reliably worse (gc bootstrap hi<0) on 0/26 boundaries (0.0%). R347's 'teacher top-1 = old-block membership' is retained only as `old_block_win_*` and is NOT accuracy.

## 4. Score-profile drift & margin (correct q units)

- Profile MSE above 1e-3 floor on 26/26 boundaries; mean 0.0806.
- normalized_profile_rms dev from 1: max 6.35e-05; raw_centered_score_rms range [0.282, 688.396].
- gamma_q_half_frac (correct q units) mean 0.0037; gamma_raw_half_diag_frac (R347 raw diagnostic) mean 0.7250. These are different quantities; R347's 0% claim was a unit mismatch.

## 5. A-only gradient & derivative consistency

| proto | n | grad_norm | query / stats norm | a0 norm | ratio | cosine |
|---|---:|---:|---|---|---:|---:|
| P0 | 8 | 0.4459 | 0.2966 / 0.2633 | 0.2933 | 0.673 | 0.010 |
| P3 | 18 | 0.4308 | 0.2496 / 0.3555 | 1.3325 | 0.210 | 0.040 |

- Gradient finite/nonzero on all valid boundaries; train-objective derivative consistency passes on all (0 failures). fd_slope ≈ analytic −||g|| (verified by unit test + per-boundary rows).

## 6. Held-out directional generalization (multi-design, class bootstrap)

- Direction sign counts recomputed from 416 saved rows: 416 negative, 0 positive, 0 zero; frac_negative=1.000 (R347's 12/23 report was inconsistent with its CSV; now programmatic).
- Epsilon sweep: [0.0001, 0.001, 0.01, 0.03]. Class bootstrap (student-before vs student-after, q units): 104 designs with stable improvement (hi<0), 0 with stable harm (lo>0). Bootstrap baseline bug found and fixed in Stage 0A (R347-style teacher-vs-teacher baseline would give ~0 and invalidate the comparison).
- Harm checks at the DSP step: 0 boundaries with gc-top1 drop >1pp, 1 with A0 loss rise >5%.
- P0: 8 boundaries, 128/128 negative directions, profile MSE 0.0884, grad ratio median 0.673, cosine median 0.010.
- P3: 18 boundaries, 288/288 negative directions, profile MSE 0.0771, grad ratio median 0.210, cosine median 0.040.

## 7. Handoff

Per R348 §6 stop codes. R347 `FAIL_GRADIENT_PATH` is retained only as a superseded result whose directional test implementation was invalid; this corrected run is the current evidence. No DSP training is authorized regardless of verdict. Return to Brain with per-boundary CSVs, JSON, source hashes, unit tests and this report.
