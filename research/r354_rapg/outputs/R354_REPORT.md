# R354 — Readout-Aligned Probe Geometry (RAPG): Stage A result

**Verdict: STOP (Stage A P3 seed-0 gate FAILED on 80% terminal coverage: 14/20).** No P0, no 30ep/200ep, no parameter sweep.

## Gate check (P3, seed 0, 10ep)

| condition | value | required | pass |
|---|---|---|---|
| A_last(ON) > A_last(B0) | 8.650 > 7.420 (+1.230) | strict > | YES |
| A_inc(ON) > A_inc(B0) | 21.875 > 20.947 (+0.927) | strict > | YES |
| F_last(ON) < F_last(B0) | 11.870 < 12.780 (-0.910) | strict < | YES |
| terminal per-task strict wins vs B0 | 14/20 = 70% | ≥16/20 (80%) | **NO** |

RAPG fixes the R353 `F_last` failure (11.870 < B0 12.780) and beats B0 on all three canonical metrics, but only 14/20 tasks strictly beat B0 at the final row. Per the 80% strict terminal coverage rule (EXPERIMENT_PROTOCOL §9) the P3 gate fails; R354 is closed.

## Canonical metrics (10ep, seed 0)

| proto | metric | ON | OFF | B0 | ON−OFF | ON−B0 |
|---|---|---:|---:|---:|---:|---:|
| P3 | A_last | 8.650 | 8.350 | 7.420 | +0.300 | +1.230 |
| P3 | A_inc | 21.875 | 21.638 | 20.947 | +0.237 | +0.927 |
| P3 | F_last | 11.870 | 13.570 | 12.780 | -1.700 | -0.910 |
| P3 | coverage | 14/20 | - | - | - | need 16/20 |

P0 was **not run** because the Stage A P3 gate failed.

## Terminal per-task differences (ON − B0, P3 task 1–20, pp)

`[2.8, 1.8, 0.4, 0.8, 4.2, 2.6, 7.4, 0.6, -0.8, 4.4, -1.8, 0.4, 5.0, -2.0, -3.6, 0.2, -0.4, 1.8, 2.8, -2.0]`

Strict wins: **14/20 = 70%**. Failing tasks (1-based): **9, 11, 14, 15, 17, 20**.

## Identity / default-off parity

- New source commit `8cdc05758d630c6c4307c2879016473ab8ba0317`; clean tree; executable manifest `84cf4433...` identical for ON and OFF.
- **Default-off parity**: R354 OFF `acc_tag` SHA256 `083b862491ac...` = R351 QMC-GC P3 control; run config hash `c161a2f7...` identical.
- ON `acc_tag` SHA256 `2f4226e956c9...`; run config hash `f4846639c9f1...`.
- Tests: 6 R354 geometry-parity tests (distance matches Appr.eval formula; input gradient finite/nonzero) + 112/112 full suite pass.

## Probe coverage per boundary (P3, RAPG ON, geometry=mahalanobis)

| task | C_old | C_valid | accepted/attempts | rho |
|---|---:|---:|---:|---:|
| 1 | 5 | 5 | 144/160 | 0.0664 |
| 2 | 10 | 9 | 244/320 | 0.1135 |
| 3 | 15 | 14 | 341/480 | 0.1660 |
| 4 | 20 | 15 | 363/640 | 0.1758 |
| 5 | 25 | 19 | 485/800 | 0.2127 |
| 6 | 30 | 23 | 477/960 | 0.2465 |
| 7 | 35 | 27 | 570/1120 | 0.2775 |
| 8 | 40 | 28 | 543/1280 | 0.2848 |
| 9 | 45 | 33 | 672/1440 | 0.3194 |
| 10 | 50 | 28 | 639/1600 | 0.2848 |
| 11 | 55 | 34 | 759/1760 | 0.3259 |
| 12 | 60 | 39 | 784/1920 | 0.3568 |
| 13 | 65 | 43 | 874/2080 | 0.3795 |
| 14 | 70 | 50 | 938/2240 | 0.4156 |
| 15 | 75 | 45 | 902/2400 | 0.3902 |
| 16 | 80 | 55 | 1069/2560 | 0.4389 |
| 17 | 85 | 58 | 1095/2720 | 0.4520 |
| 18 | 90 | 50 | 1020/2880 | 0.4156 |
| 19 | 95 | 55 | 1134/3040 | 0.4389 |

## Handoff

STOP R354-RAPG. All three canonical metrics beat B0, but terminal coverage is 14/20 < 16/20. Per the 80% strict coverage rule and the no-tuning instruction, close the pixel-generation support-probe route and return to Brain.
