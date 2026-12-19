# R354-RAPG — P0/10ep/seed0 Result Addendum

Original `R354_REPORT.md` is kept unchanged. This addendum records the P0 screen run
authorized after the 70% coverage rule amendment (`EXPERIMENT_PROTOCOL.md` §9.6).

## P0 / T10 / 10ep / seed 0

| metric | RAPG ON | B0-H6WEIGHT | Δ |
|---|---:|---:|---:|
| A_last ↑ | 19.230 | 17.530 | +1.700 |
| A_inc ↑ | 30.613 | 30.094 | +0.519 |
| F_last ↓ | 8.430 | 10.240 | -1.810 |
| P_w = A_last + F_last | 27.660 | 27.770 | -0.110 |
| terminal per-task strict wins | 9/10 (90%) | — | ≥7/10 required |

Failing task (1-based): 10 (−2.8 pp). Per-task terminal diffs (ON − B0, pp):
`[+3.0, +0.7, +2.3, +0.8, +2.3, +2.2, +5.6, +1.6, +1.3, -2.8]`.

## Combined screen status (10ep, seed 0)

- **P0**: all three canonical metrics strictly beat B0; coverage 9/10 = 90% ≥ 70%.
- **P3** (from R354 P3 run): all three canonical metrics strictly beat B0; coverage
  14/20 = 70% ≥ 70%.
- Both protocols independently satisfy the three aggregate metrics and the amended
  coverage gate. Under the new pre-declared rule this is a 10ep screen pass; it is not
  statistical evidence and does not authorize 30ep automatically. Return to Brain for
  the 30ep decision (seeds 0/1/2, per-protocol judgment).

## Identity and attempts

- Source commit `8cdc05758d630c6c4307c2879016473ab8ba0317` (same R354 source as P3 ON);
  executable manifest `84cf4433...`; RAPG ON run config hash `f4846639...`.
- P0 `acc_tag` SHA256 `734fbe2db281...`; P3 ON `2f4226e956c9...`.
- P0 run used the exact R354 flags (`--a-support-probes on --asp-geometry mahalanobis`,
  QMC-GC, margin off, 10ep, seed 0, lambda_bi=2.95); no tuning.
- Aborted attempts preserved append-only:
  1. `..._R354_RAPG_on_P0_s0_ABORTED_partial`: initial launch terminated when the SSH
     session ended (process was detached incorrectly).
  2. `..._R354_RAPG_on_P0_s0_ABORTED_gpu0_cuda`: rerun on GPU 0 crashed at task 9 with
     `CUDA error: an illegal instruction was encountered` (known faulty GPU 0).
  3. Final run on GPU 2 completed cleanly (rc=0, 813.7 s).
