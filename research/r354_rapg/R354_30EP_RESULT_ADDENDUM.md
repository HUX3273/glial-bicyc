# R354-RAPG — 30ep/3-seed Result Addendum

Original `R354_REPORT.md` is kept unchanged. This addendum records the Brain-authorized
30ep screen (P0/P3, seeds 0/1/2), reusing the matched B0-H6WEIGHT 30ep baselines
(R330_B0H6WEIGHT_*).

## 30ep 3-seed mean results

| proto | metric | RAPG ON mean | B0-H6WEIGHT mean | Δ | gate |
|---|---|---:|---:|---:|---|
| P0 | A_last ↑ | 34.447 | 34.327 | +0.120 | pass |
| P0 | A_inc ↑ | 47.218 | 47.067 | +0.152 | pass |
| P0 | F_last ↓ | 9.337 | 9.427 | -0.090 | pass |
| P0 | 3-seed terminal coverage | 5/10 | — | — | **FAIL** (need 7/10) |
| P3 | A_last ↑ | 21.763 | 19.910 | +1.853 | pass |
| P3 | A_inc ↑ | 35.214 | 34.453 | +0.761 | pass |
| P3 | F_last ↓ | 9.877 | 11.147 | -1.270 | pass |
| P3 | 3-seed terminal coverage | 16/20 | — | — | pass (need 14/20) |

Per-seed values:
- P0: s0 34.230/47.047/9.560 (B0 34.100/46.748/9.130); s1 34.840/47.727/9.850 (B0 34.720/47.654/9.750); s2 34.270/46.881/8.600 (B0 34.160/46.798/9.400).
- P3: s0 22.100/35.411/9.370 (B0 20.140/34.955/11.200); s1 21.440/35.196/10.350 (B0 20.050/34.291/11.150); s2 21.750/35.035/9.910 (B0 19.540/34.113/11.090).

## Per-task paired 3-seed mean terminal diffs (ON − B0, pp)

- **P0**: `[+2.8, -0.7, +1.3, -0.2, +0.2, -1.9, +0.3, +1.3, -1.1, -0.7]` — 5/10 strict wins; failing tasks (1-based): 2, 4, 6, 9, 10.
- **P3**: `[+5.3, -2.1, -0.3, +3.5, +1.1, -0.7, +1.5, +0.2, +2.4, +5.7, +1.0, +0.8, +2.0, +5.8, +3.3, +0.1, +4.7, +0.5, +2.7, -0.6]` — 16/20 strict wins; failing tasks: 2, 3, 6, 20.

## Gate verdict

**STOP — P0 30ep coverage gate FAILED (5/10 < 7/10).** P0 beats all three aggregate metrics by
small margins (+0.120 / +0.152 / −0.090) but only 5/10 tasks have a strictly positive 3-seed
mean terminal margin. P3 passes all three metrics and coverage (16/20 ≥ 14/20). Because the
rule requires both protocols to pass independently, R354 is NOT eligible for 200ep.
No 200ep is authorized; return to Brain.

## Identity

- All 6 candidate runs: source commit `8cdc05758d630c6c4307c2879016473ab8ba0317` (same R354
  source), manifest `84cf4433...`, run config hash `f4846639...`; flags identical to R354
  (`--a-support-probes on --asp-geometry mahalanobis`, QMC-GC, margin off, 30ep).
- Candidate `acc_tag` SHA256: P0 s0 `dfb9ba86fb43`, s1 `0a7b31673656`, s2 `318bae36316a`;
  P3 s0 `5768ca389a60`, s1 `bdc579d41b58`, s2 `a1328268064f`.
- Reused matched B0-H6WEIGHT 30ep baselines: P0 s0 `0d01103e695f`, s1 `6811ab246586`,
  s2 `b3179ef1c693`; P3 s0 `7f1971bc387e`, s1 `458bd470eb0f`, s2 `bfc0266ed807`.
- All 6 candidate runs completed rc=0; no aborted 30ep attempts.
