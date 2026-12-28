# C101 — Symmetric Conflict-Component Removal (SCC): Brain Design

## Decision

Close C099 (Pareto convex merge) and C100 (Moment-Sufficient KD anchor). The next falsifiable candidate is **C101: H6-AR-SCC**, a symmetric removal of only the mutually conflicting components of the CE and KD feature gradients.

- Branch: `candidate/H6-AR-SymmetricConflict`
- Variant: `H6-AR-SCC`
- Parent foundation: H6-AR / C074 at `fc93a035577de87e73ad7814a860ec5af2c2dfea`
- Only one algorithmic switch is added; original H6-AR remains unchanged.
- No GPU run has been executed by Research Brain.

## 1. What C099 actually taught us

Evidence source: `evidence/PARETO-C099-C100-10ep`, report commit `521baf11`. All reported metrics are 10ep seed0 vs B0-H6WEIGHT, not Official-B0.

C099:
- P0: d_A_inc +0.1960, d_A_last +1.54, d_F_last +1.95, coverage 6/10.
- P3: d_A_inc +0.9119, d_A_last +1.91, d_F_last +0.34, coverage 15/20.
- P0 mean own-task acquisition gap I = -0.780pp; four terminal failures t1/t5/t8/t9.
- P3 t10/t14/t19 improve in own-task training and terminal outcomes; t13's immediate gap improves but subsequent relative erosion becomes worse (R -4.8 -> -7.2); t8 worsens slightly.
- C100's W² pairing reduction did not translate into P3 performance; its P3 three canonical metrics are all negative and coverage is 8/20. Close it.

C099 proves the CE/KD conflict premise, but not the sufficiency of the chosen merge:
- P0 conflict batches 98.4%, mean cosine -0.0580, mean alpha_CE 0.365.
- P3 conflict batches 95.1%, mean cosine -0.0441, mean alpha_CE 0.701.
- Degenerate batches 0; merged norm ratio approximately 1; both post-merge objective dot products positive.

The crucial detail is the **mismatch between conflict angle and objective reweighting**. The gradients are only mildly anti-aligned (cosines near zero), but the minimum-norm convex combination can assign very different mixture coefficients because its alpha depends on the two gradient magnitudes. The P0 mean alpha_CE is 0.365, whereas P3 is 0.701. Thus a low-angle conflict has triggered a substantial, protocol-dependent reweighting of CE versus KD. The resulting own-task learning behavior diverges: P3 acquisition improves, P0 acquisition suffers.

This is not evidence that CE/KD conflict is irrelevant. It shows that *choosing a new convex mixture* is too blunt: it solves a two-objective common-descent problem by changing the relative contribution of the two objectives, which can damage the learning balance that H6 already had.

## 2. Target failure modes

There are two simultaneous taskwise patterns:
1. **Under-acquisition:** t10/t14/t19 in C096 started below baseline at their own task boundary. C099's stronger within-task training trajectories narrowed these deficits and improved terminal D.
2. **Post-boundary relative erosion:** t8/t13 started above baseline but lost relative ground. C099 improved t13's own-task acquisition while making its later relative erosion worse.

At the protocol level, C099's P3 acquisition improvement did not transfer to P0; P0 coverage fell from C096's 8/10 to 6/10. The next candidate must preserve the original objective magnitude balance and remove only the actual harmful directional components.

## 3. C101 mathematical operator

Let the actual routed shared-feature gradients be:
`g_c = d L_CE / d z`, `g_k = d L_KD / d z`.

If `d = <g_c,g_k> >= 0`, retain the original sum exactly.

If `d < 0`, project each objective away from only the component pointing against the other:
`g_c_perp = g_c - (d / ||g_k||^2) g_k`
`g_k_perp = g_k - (d / ||g_c||^2) g_c`
`g_s = g_c_perp + g_k_perp`.

The two removed components are exact orthogonal projections:
`<g_c_perp,g_k> = 0` and `<g_k_perp,g_c> = 0`.

The unscaled merged direction is a common first-order descent direction:
`<g_s,g_c> = ||g_c||^2 - d^2/||g_k||^2 > 0`
`<g_s,g_k> = ||g_k||^2 - d^2/||g_c||^2 > 0`
for non-collinear, non-degenerate conflicting gradients.

Then rescale only to preserve the original shared-feature norm:
`g_new = g_s * ||g_c + g_k|| / ||g_s||`.

This operator has a key property absent from C099: the fraction of each objective's norm removed is exactly:
`||g_c - g_c_perp|| / ||g_c|| = |cos(g_c,g_k)|`
and likewise for KD. So when the conflict angle is mild (C099 mean |cos| around 0.04–0.06), each objective loses only about 4–6% of its norm in its opposing component. It does **not** assign an alpha based on the CE/KD norm ratio and does not favor whichever objective happens to be smaller.

For exact/near-antiparallel inputs, the common projected direction approaches zero and norm restoration would amplify noise. C101 therefore fails closed to the original sum for near-degenerate cases. Zero gradients and non-conflicts also retain the original sum.

## 4. Why this is the right next test

C099's P0/P3 alpha split suggests the failure may be caused less by the existence of conflict than by magnitude-dependent reweighting. C101 changes only that property:
- C099: replace CE+KD by a new convex mixture; mixture coefficient depends on gradient norms.
- C101: preserve each objective's non-conflicting component; remove only the opposing component; no convex mixture coefficient.
- Both: use actual routed feature gradients, preserve the norm of the original combined feature gradient, and leave parameter-gradient paths unchanged.

Expected:
- P0 should retain more of its original CE/KD magnitude balance and avoid C099's acquisition regression.
- P3 should retain the benefit of removing mutual cancellation without the stronger CE reweighting that may be linked to t13's post-boundary erosion.
- If C099's gains came from objective reweighting rather than conflict removal, C101 may not reproduce them. That is a valid falsification, not a reason to tune the projection.

No guarantee of improvement is claimed. The experiment is deliberately a narrow test of whether *conflicting components*, rather than *relative objective weights*, are the actionable issue.

## 5. Isolation

- Only shared 64-D feature gradient is changed.
- The exact routed CE and KD gradients are measured with autograd at the shared feature tensor.
- AC and any other auxiliary feature gradients pass through unchanged via the correction hook:
  `incoming - g_c - g_k + g_new`.
- Classifier, distiller and adapter parameter gradients remain on the original autograd paths.
- Global `clip_grad_norm_(flat_params, 1.0)`, optimizer, LR, `lambda_bi`, APG operator, LEBT, PGQ/QMC-GC, Gaussian transport, readout, and schedule remain unchanged.
- No task/protocol IDs, future information, replay, fitted scalar, task-index schedule, or external controller.

## 6. Mandatory telemetry and falsification

Per-batch `h6_symmetric_conflict` telemetry includes:
- cosine and active/degenerate flags;
- CE/KD/original/projected/merged norms;
- per-objective removed norm ratios;
- norm-preservation ratio;
- post-merge dot products with both objectives.

Check that:
1. `scc_ce_removed_ratio` and `scc_kd_removed_ratio` equal `abs(scc_cos)` within numerical tolerance on active batches;
2. `scc_norm_ratio` is approximately 1;
3. both post-merge dot products are positive on active non-degenerate batches;
4. the active fraction is comparable to measured conflict incidence but no large norm-ratio-dependent reweighting appears;
5. P0 task acquisition does not regress as it did under C099;
6. P3 t10/t14/t19 acquisition gains are retained without worsening t8/t13 post-boundary relative erosion;
7. train-accuracy curves and taskwise I/R/D are all preserved for comparison.

If the algebra/telemetry passes but either protocol misses any strict gate, close C101. No multiplier tuning, no 30ep/200ep.

## 7. Evidence links

- C099/C100 full report: https://github.com/HUX3273/glial-bicyc/blob/evidence/PARETO-C099-C100-10ep/research/h6_autoresearch/PARETO_C099_C100_BRAIN_REPORT.md
- C099 taskwise matrix: https://github.com/HUX3273/glial-bicyc/blob/evidence/PARETO-C099-C100-10ep/research/h6_autoresearch/candidates/C099/10ep_full/matrices/taskwise_report.md
- C100 taskwise matrix: https://github.com/HUX3273/glial-bicyc/blob/evidence/PARETO-C099-C100-10ep/research/h6_autoresearch/candidates/C100/10ep_full/matrices/taskwise_report.md
- C099 mechanism summary: https://github.com/HUX3273/glial-bicyc/blob/evidence/PARETO-C099-C100-10ep/research/h6_autoresearch/candidates/C099/10ep_full/mechanism_summary.json
- Executor taskbook: `research/analysis/H6_AR_SCC_EXECUTOR_TASKBOOK.md`
