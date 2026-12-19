# R349 — DSP finite-step feasibility and A0 curvature audit (offline only)

**Base Executor HEAD:** `de727ccae259ccc506ccbd889e7fd22f0f8b5698`  
**Purpose:** determine whether the corrected DSP profile gradient has a useful finite-step direction that preserves H6's actual adapter objective. This is a measurement/geometry audit, not a new candidate implementation.  
**Authorization:** immutable R346 capsules and frozen R348 inputs only. No changes to `src/approach/`, no training, no optimizer step, no B0/10ep/30ep/200ep.

## 1. Brain ruling on R348

R348 repairs the invalid R347 gradient-direction test. The corrected result supports the following claims on 26 valid boundaries (P0 8, P3 18; task 1 in each protocol remains `PRESTATE_UNAVAILABLE`):

- The old teacher has higher true generating-class top-1 than the transported student on the measured support: 0.4014 vs 0.3752 on P0 and 0.2679 vs 0.2349 on P3.
- The centered, normalized score profile is measurably different on all 26 boundaries (mean profile MSE 0.0806).
- The corrected full A-only DSP gradient is finite/nonzero and includes both query and A-dependent statistics paths.
- The one-sided held-out profile-loss deltas are negative in all 416 saved rows (26 boundaries × 4 hold designs × 4 epsilon values); 104 class-bootstrap design rows show stable profile improvement and none show stable harm.

This is meaningful evidence that the DSP profile objective is optimizable and generalizes across the sampled old-Gaussian support. It is **not** evidence that a DSP update improves benchmark accuracy, and the 416 rows are not 416 independent gradient replications: the same boundary gradient is evaluated at four epsilons and on four hold designs. Treat hold designs as the query-design replicates and epsilon as a sensitivity sweep; cluster summaries by boundary/protocol.

R348 also records an A0 increase at P3/task 8: +0.0032386 (0.0232626 → 0.0265012) after a normalized parameter step of 0.01. My recomputation of the committed CSV finds A0 total increased on 24/26 boundaries and decreased on 2/26; the mean increase is +0.001055. The 5% relative threshold used in the finalizer is not specified numerically in the Brain-issued R348 PR/taskbook, so it must not be described as a Brain-pre-registered acceptance threshold.

There is a further scale issue: official `loss_ac` is `-mean(clamp(diag(cholesky(cov + 1e-6 I)), max=beta))`. Thus `A0=MSE+loss_ac` is signed and can sit near zero through cancellation. Dividing its change by `abs(A0_before)` can inflate the relative percentage. The +0.00324 remains a real absolute increase, but its materiality is unresolved until the components and local curvature are reported separately.

Finally, the R348 taskbook explicitly requested central finite-difference slopes for held-out sets. The committed audit records one-sided deltas only. R349 must complete the central-difference check.

## 2. Research question and hypothesis

**Question:** Is there a nontrivial parameter-space direction that decreases the held-out DSP profile objective while not worsening the actual H6 adapter objective at the same finite step?

**Current bet:** the DSP gradient is not a failed gradient path. It is a valid gradient for a different objective, but near-orthogonal alignment with the H6 adapter gradient (median cosine 0.010 P0, 0.040 P3) plus strong finite-step curvature can create an objective-interference problem. Do not add a DSP loss to H6 until finite-step feasibility is established.

The next audit distinguishes:
1. first-order conflict: `g_A0 · d_raw > 0`;
2. curvature-induced increase: the exact finite-step `A0(theta + epsilon*d)` rises despite a non-positive first-order derivative;
3. scale/cancellation artifact: percentage harm changes materially when A0 is normalized by the sum of absolute component magnitudes rather than the signed total.

## 3. Frozen mathematical definitions

Let `theta` be only the saved A adapter parameters, `g_D = grad_theta J_DSP(theta)`, and `g_0 = grad_theta J_A0(theta)`. Define the raw unit DSP descent direction:

```math
d_raw = -g_D / ||g_D||
```

Define the first-order non-worsening half-space for the actual H6 adapter objective:

```math
H_0 = { d : g_0^T d <= 0 }.
```

The Euclidean projection of `d_raw` onto this half-space is:

```math
v = d_raw - max(0, (g_0^T d_raw)/||g_0||^2) g_0,
d_proj = v / ||v||.
```

If `||v||` is numerically zero, mark the projected direction infeasible; do not silently substitute another vector. The positive normalization does not change the first-order sign constraint. This is an offline comparator only, not authorization to add gradient projection to H6.

For either direction `d`, all objective evaluations must rebuild the student means, covariances and precision from the same frozen `F_fit` under the perturbed adapter. The teacher, fit nodes, query nodes, labels, class ordering, covariance policy and readout remain fixed.

## 4. Stage 0A — evidence and exact-objective audit

1. Pin Executor source at `de727ccae259ccc506ccbd889e7fd22f0f8b5698`; stop if the branch moved before the audit starts. Hash all R348 reports, scripts, JSON and CSV inputs; keep them immutable.
2. Verify the exact adapter path used by the capsule: bare adapter state, `P_A` wrapper, any APG adapter operator, and all active flags from the exact run-resolved config/environment.
3. Explicitly verify `GLIA_ECAF`, `GLIA_ECAFR`, `GLIA_ECAFR2`, `GLIA_ECAFR3`, their A-side subflags, and any `apg_adapter_operator`. The source has A-side terms beyond MSE + `loss_ac` when those flags are enabled. If any were active, include the exact active term(s) and gradients in A0; if the resolved environment cannot prove them inactive/active, mark the affected boundary `BLOCKED_OBJECTIVE_IDENTITY`.
4. Reconstruct and report A0 components separately:
   - `L_MSE = mse(A_g(z_old), z_new)`;
   - `L_AC = loss_ac(A_g(z_old), beta)` (signed; normally non-positive);
   - each additional active A-side term and its configured coefficient;
   - the exact total `L_A0`.
5. Preserve R348's original signed total and +0.0032386 result; do not overwrite its 5% label. Add the scale-aware diagnostic
   `S_A0 = L_MSE + abs(L_AC) + sum(abs(active_term_i))`
   and report `delta_L_A0 / max(S_A0_before, 1e-12)` alongside raw component deltas. Do not introduce a pass/fail percentage threshold in this audit.

## 5. Stage 0B — finite-difference and curvature audit

Run on the same 26 valid R346 boundaries only. Do not reconstruct or substitute task-1 pre-states.

For each boundary, compute `g_D` and `g_0` from the exact objectives, then evaluate both `d_raw` and `d_proj` at the fixed epsilon sweep:

`[1e-4, 1e-3, 1e-2, 3e-2]`.

For each direction and epsilon:
- evaluate `J_DSP(theta + epsilon*d)`, `J_DSP(theta)`, and `J_DSP(theta - epsilon*d)`;
- recompute `M_+(theta +/- epsilon*d)` and precision from fixed `F_fit` each time;
- report one-sided `delta_plus`, `delta_minus`, and central slope
  `[J(theta + epsilon*d) - J(theta - epsilon*d)] / (2*epsilon)`;
- evaluate the same plus/minus states for every A0 component and total;
- compare the central A0 slope at the smallest epsilon to the analytic `g_0^T d` and report the finite-step curvature residual (one-sided finite change minus its first-order prediction);
- report the generating-class top-1 change on **all four** held-out designs, not only the final loop design, and retain old-block win rate as a separate statistic;
- report the held-out class-bootstrap change for all four designs at epsilon 1e-2, with paired class resampling.

Do not treat the four epsilon values as independent samples. Summaries must show P0 and P3 separately, boundary-level results, hold-design variation, and epsilon sensitivity. Do not pool the 416 one-sided rows as an independent (n=416) test.

## 6. Required interpretation

The report must answer these separately:

1. Does the raw DSP direction decrease held-out profile loss in central as well as one-sided differences?
2. Is the A0 increase at P3/task 8 first-order conflict, finite-step curvature, component cancellation, or a combination?
3. Across boundaries, how often does raw DSP descent increase exact A0 at each epsilon? Give absolute and scale-aware component-normalized changes.
4. Does the half-space projection remove first-order A0 conflict, and does it retain held-out DSP improvement at a common epsilon?
5. Is there a **single common epsilon** (not chosen per task or protocol) where raw or projected direction decreases held-out DSP loss while not increasing exact A0 on both P0 and P3? Report feasible coverage, not a tuned winner.
6. Does true generating-class accuracy stay within the R348 diagnostic range on every hold design?

A projected-gradient result is only a geometry diagnostic. It is not yet a candidate, not an online controller and not authorization to change H6 source.

## 7. Stop conditions and prohibitions

- No training, optimizer step, adapter fitting, benchmark run, B0 rerun or registry mutation.
- No changes to `src/approach/`, QMC-GC, Ca, D, router, APG or readout.
- No task/protocol-specific epsilon, projection coefficient or per-boundary hand tuning.
- No retrospective threshold adjustment. No binary PASS claim based only on all-negative one-sided deltas.
- If exact active A0 terms cannot be established, stop the affected boundary as blocked rather than assuming MSE + `loss_ac`.
- Return per-boundary CSVs, per-design directional CSVs, component-level A0 tables, machine-generated JSON/report, hashes and tests.

**Brain follow-up rule:** If a common finite-step feasible direction exists on both protocols, I will derive a minimal H6-internal constrained-adaptation candidate and its falsifier before any implementation. If not, we close the naive DSP profile objective as a standalone addition and investigate a decision-sensitive constraint that is aligned with H6's adapter target. Neither outcome authorizes 10ep/30ep/200ep by itself.
