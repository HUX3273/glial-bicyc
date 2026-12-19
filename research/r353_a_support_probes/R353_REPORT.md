# R353 — A-Adapter Support-Pair Augmentation (ASP): Stage A result

**Verdict: STOP (Stage A P3 seed-0 gate FAILED on F_last).** No P0, no 30ep/200ep, no parameter sweep.

## Gate check (P3, seed 0, 10ep)

| condition | value | required | pass |
|---|---|---|---|
| A_last(ASP) > A_last(B0) | 9.220 > 7.420 | strict > | YES |
| A_inc(ASP) > A_inc(B0) | 21.912 > 20.947 | strict > | YES |
| F_last(ASP) < F_last(B0) | 13.020 vs 12.780 (+0.240) | strict < | **NO** |
| A_last vs same-source OFF | +0.870 | no regression > 0.5pp | YES |
| A_inc vs same-source OFF | +0.274 | no regression > 0.5pp | YES |

The candidate improves P3 A_last (+1.80 vs B0) and A_inc (+0.96 vs B0), and beats the same-source OFF control on both, but **F_last (13.020) is worse than B0 (12.780) by 0.240**. Per §6.2 the P3 screening gate fails; R353-ASP is closed.

## Canonical metrics (10ep, seed 0)

| proto | metric | ON | OFF | B0 | ON−OFF | ON−B0 |
|---|---|---:|---:|---:|---:|---:|
| P3 | A_last | 9.220 | 8.350 | 7.420 | +0.870 | +1.800 |
| P3 | A_inc | 21.912 | 21.638 | 20.947 | +0.274 | +0.964 |
| P3 | F_last | 13.020 | 13.570 | 12.780 | -0.550 | +0.240 |

P0 was **not run** because the Stage A P3 gate failed (per §6.2/§6.3).

## Identity / default-off parity

- New source commit `34839c7e4b2e3584a9f52cec46ea55fef16326f1` (R353 code), clean tree; executable manifest `b2c9a866...` identical for ON and OFF.
- **Default-off parity confirmed at integration level**: R353-ASP OFF `acc_tag` SHA256 = `083b862491ac...` = R351 QMC-GC no-margin P3 control; run config hash `c161a2f7...` identical. The OFF path is bit-identical to the pre-R353 path.
- ON `acc_tag` SHA256 = `b876e61670cb...`; run config hash `cf5136fac8b8...`.
- Tests: 10 R353 tests + 106/106 full suite pass.

## Probe coverage per boundary (P3, ASP ON)

| task | C_old | C_valid | accepted/attempts | rho |
|---|---:|---:|---:|---:|
| 1 | 5 | 5 | 149/160 | 0.0664 |
| 2 | 10 | 10 | 309/320 | 0.1245 |
| 3 | 15 | 14 | 374/480 | 0.1660 |
| 4 | 20 | 20 | 486/640 | 0.2215 |
| 5 | 25 | 25 | 601/800 | 0.2623 |
| 6 | 30 | 30 | 625/960 | 0.2991 |
| 7 | 35 | 35 | 732/1120 | 0.3323 |
| 8 | 40 | 39 | 784/1280 | 0.3568 |
| 9 | 45 | 44 | 859/1440 | 0.3849 |
| 10 | 50 | 41 | 838/1600 | 0.3683 |
| 11 | 55 | 50 | 971/1760 | 0.4156 |
| 12 | 60 | 54 | 963/1920 | 0.4344 |
| 13 | 65 | 57 | 1111/2080 | 0.4477 |
| 14 | 70 | 63 | 1165/2240 | 0.4726 |
| 15 | 75 | 64 | 1198/2400 | 0.4765 |
| 16 | 80 | 62 | 1099/2560 | 0.4686 |
| 17 | 85 | 72 | 1400/2720 | 0.5059 |
| 18 | 90 | 55 | 1102/2880 | 0.4389 |
| 19 | 95 | 58 | 1195/3040 | 0.4520 |

## Handoff

STOP R353-ASP. P3 canonical A_last/A_inc beat B0, but F_last 13.020 > B0 12.780, so the three-metric gate fails. Per §6.2, do not run P0, 30ep, 200ep, or tune the candidate. Return to Brain.
