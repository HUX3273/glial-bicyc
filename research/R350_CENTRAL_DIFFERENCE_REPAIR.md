# R350 — Repair R349 negative perturbations and central finite differences

**Base Executor HEAD:** `116bfd4e7b639d10bdeca28b839ec3597cd696f8`  
**Scope:** offline-only correction of R349 finite-difference measurements using the exact R349 capsules and frozen outputs. No training, no optimizer step, no H6 source change, no benchmark run.

## 1. Brain finding: R349 central differences are invalid

In `research/r349_a0_curvature/scripts/audit_r349.py`, the parameter loop does:

```python
for sign, tag in ((1.0, "plus"), (-1.0, "minus")):
    set_adapter_params(A, step_by(params, dvec, sign * eps))
    states[tag] = evaluate_state(...)
```

But `step_by(params, ...)` uses the **current mutable parameter objects**:
```python
return [p.detach() + eps * d for p, d in zip(params, direction)]
```

After the plus evaluation, the live parameters are already `theta + eps*d`. The next call with `-eps` therefore constructs:
[
(	heta+epsilon d)-epsilon d=	heta,
]
not (	heta-epsilon d).

The committed `finite_diffs.csv` confirms this: `J_minus == J_before` (or differs only by float noise) for essentially every record; `delta_minus` is zero for all the sampled rows. Consequently:
- R349's reported central slopes are actually `(J_plus-J_before)/(2 eps)`, not central differences.
- The reported counts of negative central slopes must be withdrawn.
- The reported `a0_central_slope` and central-vs-analytic gaps must be recomputed.
- R349's forward one-sided `delta_plus`, component deltas, first-order `g0·d`, forward curvature residual `delta_plus - eps*(g0·d)`, and Q5 per-boundary feasibility calculation are not invalidated by this bug, because the plus state was formed from the original `theta`.
- R349 bootstrap code runs after the epsilon loop has restored `orig`, and constructs its step from the restored state; verify this with explicit parameter-distance assertions, but do not discard it without evidence.

This is a measurement implementation failure, not evidence against DSP.

## 2. Required repair

Use the frozen original parameter tensors `orig` as the base for **both** signs. For example:

```python
for sign, tag in ((+1.0, "plus"), (-1.0, "minus")):
    candidate = step_by(orig, dvec, sign * eps)
    set_adapter_params(A, candidate)
    states[tag] = evaluate_state(...)
set_adapter_params(A, orig)
```

Do not use live `params` as the base after the first perturbation. A dedicated helper `make_perturbed_params(theta0, direction, signed_eps)` is preferred.

Add tests that fail under the R349 implementation:
1. For arbitrary nonzero parameter tensors and direction, verify plus and minus each differ from theta0 by the requested signed displacement.
2. Verify `theta_plus + theta_minus = 2*theta0` elementwise within tolerance.
3. Verify the model parameters are restored to theta0 after the two evaluations.
4. Use a known quadratic `f(theta)=0.5 theta^T H theta+b^T theta`; confirm the central difference matches the analytic directional derivative and converges as expected.
5. Add an audit-time fail-closed assertion that both perturbation distances are nonzero and symmetric before evaluating any objective.

## 3. R350 computation

Reuse exact immutable R349 inputs:
- 26 valid boundaries (P0 8, P3 18); do not reconstruct the two unavailable task-1 pre-states.
- Exact source parent `de727ccae259ccc506ccbd889e7fd22f0f8b5698`.
- Exact R346 capsules and frozen R348 teacher/query designs.
- Keep the same raw and projected directions, same epsilon sweep `[1e-4, 1e-3, 1e-2, 3e-2]`, same A0 definition and same score/profile objective.

Only the negative perturbation states need recomputation if, and only if, the original R349 plus states and all source/capsule identities are verified by SHA256. Otherwise recompute both signs from the original theta. Do not mutate the R349 evidence; write all corrected outputs under `research/r350_central_diff_repair/`.

For each boundary × direction × epsilon, save:
- theta0/plus/minus parameter displacement norms and symmetry error;
- `J_before, J_plus, J_minus`, both one-sided deltas, central slope;
- all four held-out designs, U_train, A0 components, GC top-1 and old-block win;
- analytic directional derivative and central-minus-analytic discrepancy;
- corrected curvature table and bootstrap integrity check.

Use the exact closed-loop recomputation of moments/precision from fixed F_fit at theta0, theta+, theta−. The frozen teacher and query nodes remain unchanged.

## 4. Required report corrections

Explicitly mark the R349 central-difference section as superseded due to the parameter-base bug. Preserve valid R349 forward-only findings but label them as one-sided evidence.

Answer:
1. Do true central DSP directional derivatives remain negative across P0/P3 and all four hold designs?
2. Do central A0 slopes agree with analytic `g0·d` as epsilon decreases? Report numerical precision/roundoff limits.
3. Does the P3/task8 forward curvature residual remain positive when recomputed from verified theta+? Does the new central derivative support the same local-vs-finite-step interpretation?
4. Does projected direction still have zero first-order A0 conflict and what is its actual finite-step A0 behavior?
5. Does any conclusion from R349 Q5 (no common finite-step feasible epsilon) change? Q5 uses valid theta+ data, but independently recompute it from immutable data and explain.
6. Does the R349 bootstrap remain valid after verifying theta0 restoration and theta+ displacement? If not, rerun it correctly.

Do not infer 416 independent replications. Summarize by protocol and boundary, with hold-design and epsilon sensitivity.

## 5. Stop conditions

- If any source, capsule, or R349 plus-output identity fails, stop and report `BLOCKED_IDENTITY`.
- If the signed perturbation symmetry assertions fail, stop before producing scientific results.
- No optimizer, training, adapter fitting, benchmark, registry mutation, or H6 source edit.
- No parameter tuning or epsilon selection.
- Return scripts, tests, corrected per-boundary/per-design CSVs, hashes, JSON and report.

**Brain follow-up:** R350 is only a repair of a numerical measurement. It does not authorize DSP implementation. After corrected results, Brain will decide whether the profile direction is scientifically worth reformulating around H6's decision-sensitive objective.
