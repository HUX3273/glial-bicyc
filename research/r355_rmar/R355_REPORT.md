# R355 — Readout-Metric Adapter Regression (RMAR): Stage A result

**Verdict: STOP — FAIL_P0_GATE / FAIL_P3_GATE (both protocols fail all three metrics and coverage).** No 30ep/200ep, no tuning.

## Gate check (10ep, seed 0)

| protocol | condition | RMAR | B0-H6WEIGHT | Δ | pass |
|---|---|---:|---:|---:|---|
| P0 | A_last | 10.130 | 17.530 | -7.400 | NO |
| P0 | A_inc | 26.967 | 30.094 | -3.127 | NO |
| P0 | F_last | 29.890 | 10.240 | +19.650 | NO |
| P0 | terminal coverage | 2/10 | - | - | NO (need 8/10) |
| P3 | A_last | 3.740 | 7.420 | -3.680 | NO |
| P3 | A_inc | 16.859 | 20.947 | -4.089 | NO |
| P3 | F_last | 41.860 | 12.780 | +29.080 | NO |
| P3 | terminal coverage | 2/20 | - | - | NO (need 16/20) |

RMAR catastrophically degrades both protocols: final-row accuracy collapses on almost all previous tasks while the newest task is learned much more strongly. The candidate fails every aggregate inequality and the 80% terminal coverage gate on both P0 and P3.

## Canonical metrics (10ep, seed 0)

| proto | metric | RMAR | B0 | RMAR−B0 |
|---|---|---:|---:|---:|
| P0 | A_last | 10.130 | 17.530 | -7.400 |
| P0 | A_inc | 26.967 | 30.094 | -3.127 |
| P0 | F_last | 29.890 | 10.240 | +19.650 |
| P0 | coverage | 2/10 | - | need need 8/10 |
| P3 | A_last | 3.740 | 7.420 | -3.680 |
| P3 | A_inc | 16.859 | 20.947 | -4.089 |
| P3 | F_last | 41.860 | 12.780 | +29.080 |
| P3 | coverage | 2/20 | - | need need 16/20 |

## Per-task terminal deltas (RMAR − B0, pp)

- **P0** (task 1–10): `[-23.9, -9.1, -16.2, -8.0, -23.4, -12.1, -9.1, -8.4, +5.5, +30.7]` — 2/10 strict wins (tasks 9, 10).
- **P3** (task 1–20): `[-17.8, -7.2, -3.8, -2.4, -1.6, -7.0, -3.8, -1.8, -7.4, -15.6, -13.6, -1.8, -4.4, -10.0, -8.6, -6.4, -7.4, -3.4, +3.2, +47.2]` — 2/20 strict wins (tasks 19, 20).

## Identity

- Source commit `13eb94b4c5ad1aec4de3c3407a91b0286544f70e` (R355 code); clean tree; executable manifest `a4205971...`.
- RMAR ON run config hash `f2a0f187...`; P0 `acc_tag` SHA256 `633be5a64e58...`, P3 `0819675d8d33...`.
- Pre-onset rows 0–4 of both protocols are **bit-identical** to the R351 QMC-GC no-margin control, confirming RMAR only acts in the routed path from task 5.
- RMAR active at tasks 5–9 (P0) and 5–19 (P3); precision bank valid (P0 qbar eig_min 0.31–0.34, cond_max ≤4.75; P3 eig_min 0.16–0.20, cond_max ≤8.7).
- Tests: 7 R355 tests + 119/119 full suite pass (official precision parity, isotropic identity, normalization parity, pairwise algebra/permutation, gradient/finite-difference, no state/RNG mutation, default-off).

## Handoff

STOP R355-RMAR. Both P0 and P3 fail all three canonical metrics and the 80% terminal coverage gate. Per the promotion rule, no 30ep/200ep and no parameter sweep. Return to Brain.
