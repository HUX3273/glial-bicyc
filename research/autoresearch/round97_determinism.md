# R97 — The pipeline is bit-reproducible, and that fixes what "uncertainty" means

**Status: verified, single check, large consequence.**

## Measurement

Two official-B0 runs on the same protocol, budget and seed, launched **eleven days apart**
by **different entry points** on the same server:

| | run | launcher | date | acc_tag sha256 |
|---|---|---|---|---|
| old | `BiCyc_official30_v1/runs/cifar100_icarl_bicyc_B0_OFFICIAL_30ep_s0` | original official reproduction harness | 2026-12-03 17:35 | `c36bb193ecc383949a7c2050…` |
| new | `runs/STAGE30_20261213/Official-B0-P0_s0_73c9717621cf_B030P0` | this project's `run_b0_official.py` | 2026-12-14 00:33 | `c36bb193ecc383949a7c2050…` |

`cmp` reports the two raw accuracy matrices **identical**, not merely close.

## What it establishes

1. **Run-to-run noise is zero on this pipeline.** Given the same seed, protocol, budget and
   configuration, the trained model and every metric are reproducible bit-for-bit. Therefore
   **all observed variance is seed variance**, and a paired t-test across the three fixed
   seeds is not just a convenient choice - it is the only source of uncertainty there is.
   Repeating a run cannot narrow an interval; only another seed could, and the constitution
   fixes the seed set at {0,1,2}.

2. **The protocol-matched baseline is a faithful reproduction.** `run_b0_official.py`
   produces the same matrix as the original harness, so the baseline numbers used in every
   paired comparison are the official method's numbers, not a look-alike. This is the
   strongest available form of the "matched baseline" requirement.

3. **The MDE table is final.** The minimum detectable effects in R87/R94 are the correct
   thresholds: `A_last` needs 1.31 pp (T10) / 0.48 pp (T20), `A_inc` 0.29 / 0.18 pp,
   `F_last` 2.06 / 1.03 pp. No amount of additional compute on the *same* seeds changes them.

4. **It also explains why R46's decomposition was so clean and why the C22 null is
   believable.** Effects of 0.05 pp are not noise in the usual sense - with a deterministic
   pipeline they are real, reproducible differences of 0.05 pp. The reason to call C22 null
   is therefore not "within error" but "below any threshold that a three-seed criterion can
   certify", which is a different and more honest statement.

## Caveat

Bitwise determinism is an empirical property of this machine, driver and library set. It is
recorded with the environment manifest; on different hardware the same claim would need its
own check. Nothing in the paper's argument depends on determinism holding elsewhere - it only
means our reported intervals come from seeds, which is what they would do anyway.

## Consequence for the ledger

The `B0-H6WEIGHT`, `C13`, `C14`, `k_norm`, `C18`, `C21` and `C22` records all report paired
deltas against a reference that is itself reproducible. No result in this project rests on a
single unrepeatable measurement of the baseline.
