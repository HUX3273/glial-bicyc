# H6-AR-MRAA-CC (C095) — Executor Taskbook

## 0. Identity and scope

- Candidate: **C095 — MRAA-CC (Memory-Referenced Angular Anchor with Cardinality Compensation)**
- Branch: `candidate/H6-AR-MRAA-CC`
- Scientific parent: C094 MRAA, `ar/C094-10ep` at `f8a563fabb51919a4aec17421d7b8c1c7b3e5912`
- C094 evidence: `evidence/DABC-C093-C094-10ep` at `85673d1b`
- Controller-facing variant: `H6-AR` (the active registered entry is updated); identity alias: `H6-AR-MRAA-CC`
- Scope authorized by this handoff: CPU validation and **10ep seed0 P0/P3 only**. No 30ep or 200ep.
- Keep the current Executor infrastructure/harness including `executor/h6-infrastructure-v1@b54ff770`. Do not roll it back or modify the live Controller.

C095 is one focused change to C094's active MRAA term. It does not include DABC, RGC, SPTR, RAPG, or any other rejected candidate.

## 1. Evidence and motivation

C094 MRAA was genuinely active on every P3 LEBT task t5–t19 (80 batches per task), but the P3 old-memory geometry continued to deteriorate:

| P3 task | old classes | between/within SNR | old within energy | P_D trace |
|---:|---:|---:|---:|---:|
| 5 | 25 | 0.6662 | 160.79 | 30.53 |
| 8 | 40 | 0.4481 | 586.73 | 13.44 |
| 13 | 65 | 0.4401 | 786.21 | 12.40 |
| 19 | 95 | 0.4223 | 1078.25 | 11.13 |

C094 taskwise decomposition (vs B0-H6WEIGHT, diagnostic only):
- t8: immediate acquisition +3.0pp, subsequent relative-retention component -4.4pp, final delta -1.4pp.
- t13: immediate +2.6pp, subsequent relative-retention -4.8pp, final -2.2pp.
- t14: immediate -4.2pp, final -2.4pp.
- t19: immediate -3.6pp, final -3.6pp (no post-diagonal change).

Thus MRAA helped the aggregate (all six signed metric deltas positive) but failed P3 coverage at 15/20. Its event counter alone was not sufficient evidence that its feature-gradient influence remained adequate late in the stream.

## 2. Hypothesis and derivation

C094 defines the per-batch cosine-profile residual
`delta[i,c] = cos(z_new[i], mu_c) - cos(z_old[i], mu_c)`
and uses
`L_MRAA = mean_{i,c}(delta[i,c]^2)`.

The gradient with respect to the shared feature is a sum over old-prototype contributions, divided by the old-class count C. Under a weakly-correlated residual/Jacobian approximation, the norm of this averaged sum scales approximately as
`sqrt(C)/C = 1/sqrt(C)`.
So the objective's scalar loss can remain nonzero while its aggregate feature-gradient norm is diluted as the old memory grows. This is a plausible, falsifiable explanation for why a continuously active MRAA did not arrest the late P3 geometry decline.

C095 uses a **running first-active-memory reference** C0: the number of stored old classes at the first LEBT-active MRAA call in the run. It then applies

`L_MRAA-CC = sqrt(C / C0) * mean_{i,c}(delta[i,c]^2)`.

Consequences:
- At first activation C=C0, the multiplier is exactly 1; the first active task is identical to C094.
- As the stored old-class memory grows, the multiplier increases by the square root of relative class-count growth (e.g. P3 25→95 gives sqrt(95/25) ≈ 1.949).
- The scaling is derived from the expected norm of an average of C weakly-correlated class contributions; it is not an empirically tuned coefficient.
- C0 is captured from actual state at first activation. No task ID, protocol ID, epoch, dataset literal, future information, replay, or externally supplied controller enters.
- If prototype residual gradients are strongly correlated rather than weakly correlated, square-root compensation may over-strengthen the anchor. This is why C095 must face strict immediate-acquisition and coverage gates; do not assume the hypothesis is true.

This is not a DABC-style update-budget redistribution. It changes only the cardinality scaling of the existing MRAA loss. The original MRAA target, detached tensors, cosine geometry, optimizer, learning rate, clipping, APG, LEBT routing, Gaussian transport, readout, and schedule remain unchanged.

## 3. Code map and telemetry

Changed paths on this branch:
- `src/approach/h6_c094_mraa.py`: optional `reference_classes`; multiplier `sqrt(n_old/reference_classes)`; records raw and effective loss.
- `src/approach/bicyc_lebt.py`: captures `_c095_mraa_reference_classes` once at first active call; passes the fixed reference count; accumulates compensation telemetry.
- `src/approach/h6_invariant_ops.py`: adds default-false `use_mraa_cardinality_compensation`.
- `src/approach/glia61/config.py`: enables the flag on active `H6-AR`; registers `H6-AR-MRAA-CC` alias.
- `src/approach/pgq_state.py`: registers the alias to the existing `qmc_gaussian_closure` state mode.
- `tests/test_h6_c094_mraa.py`: adds cardinality formula, positive-reference validation, running-reference behavior, and alias resolution tests.

Task-end APG telemetry:
- Existing raw MRAA fields remain: `c094_mraa_loss_sum/mean`, `c094_mraa_absdiff_mean`.
- New: `c095_mraa_cardinality_scale_sum`, `c095_mraa_cardinality_scale_mean`, `c095_mraa_reference_classes`, `c095_mraa_effective_loss_sum/mean`, and exact analytical feature-gradient norm means `c095_mraa_feature_grad_norm_mean` / `c095_mraa_feature_grad_norm_per_sample_mean`.
- The feature-gradient norm is computed analytically from the cosine-profile Jacobian (no extra backward pass); tests compare it against autograd. This directly tests whether the compensation offsets the expected dilution rather than relying on loss values alone.
- Check reference count is constant within a run; P3 should begin at 25 and P0 at 50 for the currently configured LEBT onset. Do not hard-code these values in the implementation.

## 4. Stage 0 — CPU and identity validation (must pass before GPU)

Checkout the exact branch head recorded at handoff, not a moving name alone. Confirm:
- `H6-AR` resolves with both `use_mraa_anchor=True` and `use_mraa_cardinality_compensation=True`.
- `H6-AR-MRAA-CC` alias resolves to the same config and PGQ mode.
- Legacy / flag-off path remains unchanged.
- C0 is initialized once on first MRAA-active batch and remains constant across later tasks.
- With C=C0, the multiplier is exactly 1; for C=4C0 it is exactly 2.
- All new telemetry fields are finite; raw and effective loss are distinguished.

Run:
```bash
python -m unittest discover -s tests -p 'test_h6_c094_mraa.py' -v
python -m unittest discover -s tests -p 'test_h6_ar_foundation.py' -v
python -m unittest discover -s tests -p 'test_*.py'
```

The prior C094 server regression reported 107/108 pass with one pre-existing
`test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
failure reproduced on pristine base. Re-check on this branch and compare against the pristine C094/base behavior; do not silently classify a new failure as pre-existing.

## 5. Stage 1 — 10ep seed0 diagnostic screen

Only after Stage 0 passes:
```bash
python tools/autoresearch/h6_verify.py --stage 10ep --variant H6-AR
```
Run P0 and P3 at seed0 only, preserving exact source/config/runtime identity and full `acc_tag` matrices.

**Baseline identity blocker:** the currently inspected `h6_verify.py` and
`tools/autoresearch/reference/b0_10ep.json` compare against **B0-H6WEIGHT**, not
Official-B0. The `run_b0_official.py` launcher distinguishes those arms. Therefore:
- Label any run against the current reference as **B0-H6WEIGHT diagnostic/screening evidence**.
- Do not relabel it Official-B0 or claim formal promotion.
- If the active Controller's baseline reference has been independently corrected to a protocol/budget/seed-matched Official-B0, record that exact reference identity before calling the run formal.

Strict screening requirements (same-protocol/same-budget/same-seed baseline):
- All three canonical signed deltas strictly positive for P0 and P3: `A_inc`, `A_last`, `F_last`.
- Final taskwise coverage at least 80%: P0 >=8/10, P3 >=16/20.
- Preserve full task matrix and `acc_tag`; compute taskwise immediate acquisition, terminal delta and relative post-diagonal component.
- Capture complete `apg`, `lebt`, `pgq`, `pgq_eval` telemetry plus candidate code/config/runtime identity and SHA manifest.
- Inspect P3 t8/t13/t14/t19 individually; do not accept aggregate-only improvement.

## 6. Stop / promotion policy

- If either protocol fails any strict metric or coverage gate, stop C095. No in-place coefficient tuning, no 30ep/200ep, and no promotion.
- If both protocols pass all gates, report the evidence to Research Brain. Do not self-authorize 30ep/200ep; the next budget requires a separate explicit decision.
- Do not interrupt or rewrite unrelated queued Worker tasks or the live Controller state.
