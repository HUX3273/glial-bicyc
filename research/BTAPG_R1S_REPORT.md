# BT-APG R1-S Screening Report

**Stage:** R1-S, 30 epochs/task, 10 tasks, 5 arms × seeds 1993/1994 = 10 runs  
**Status:** complete, 10/10 runs, each with 55/55 test points  
**Date:** 2026-11-29  
**Parent protocol:** `research/BTAPG_R1S_PROTOCOL.md` (time scale), `research/BTAPG_R1_PROTOCOL.md` (R1.1)

## 0. Verdict

**R1-S does not provide a positive signal sufficient to launch R1-F (15 × 200 epochs).**

At 30 epochs/task:

1. **B0 is still the strongest overall arm.** B0 has the best `A_inc` (52.76), `A_last` (39.57), and final-task plasticity (`cur9=40.95`). No APG arm beats B0 on either `A_inc` or `A_last`.
2. **B2 does what the split-routing hypothesis predicts, but as a trade.** Relative to B1, B2 improves `A_inc` (+0.77), `A_last` (+1.58), `Forgetting` (−3.20), and first-task retention (+9.30), while reducing `cur9` by 4.30. It shifts the operating point toward stability; it does not create a free improvement.
3. **The isotropic control removes the geometry claim.** B4 (`P=0.295 I`, Frobenius-dose-matched) is statistically indistinguishable from B3 (shuffled geometry) and slightly better than B2 on `A_inc`/`A_last`/`cur9`. At this budget, the measured effect is consistent with **gradient-dose attenuation**, not with a beneficial learned spectral direction.
4. **Do not close the APG line.** APG clearly changes the learning trajectory, and the P spectrum is strongly anisotropic. But the screen shows that the change is not yet a net gain. The next step should be a small dose/scale calibration, not a 200-epoch validation.

## 1. Protocol integrity

- All five arms ran on the same server crop+flip track, with the same staged CIFAR-100 copy and the same data shim (`shims/sitecustomize.py`, md5 `7a00590e9173f0ffee844531857c6328`).
- `resnet18.py` is unchanged and recorded as `OBSERVED_ONLY` in `BASELINE_CODE_LOCK.md` §1.6, explicitly accepted for R1-S.
- `B0_s1993` reproduces the prior official 30-epoch baseline exactly: `A_inc=53.128`, `A_last=40.200`, `Forgetting=15.389`, `cur9=42.8`, `task0=44.4`. This is a strong check that the server track, parser, and task order are correct.
- GPU 0 produced `CUDA error: an illegal instruction was encountered` under full training load for both `B0_s1993` and `B4_s1993`. Both failed runs were archived, excluded from the table, and rerun on healthy GPUs (B0 on GPU 2, B4 on GPU 2). GPU 0 was not used for any final run.
- Final raw logs have 55 accuracy points each; `scripts/btapg_metrics.py --strict` passes for all 10 runs.

## 2. Main results (mean of seeds 1993/1994)

| Arm | Configuration | A_inc | A_last | Forgetting ↓ | cur9 | task0 |
|---|---|---:|---:|---:|---:|---:|
| B0 | official BiCyC | **52.76** | **39.57** | 15.26 | **40.95** | 44.75 |
| B1 | APG-ALL | 47.71 | 33.16 | 14.13 | 32.40 | 50.00 |
| B2 | APG-PLASTIC | 48.48 | 34.74 | **10.93** | 28.10 | **59.30** |
| B3 | Shuffled APG | 49.85 | 36.85 | 12.24 | 34.40 | 53.15 |
| B4 | Isotropic APG | 50.12 | 37.27 | 11.92 | 35.05 | 52.05 |

Per-run values and the full 55-point matrices are in `results/BTAPG_R1S/metrics/btapg_r1s_metrics.json` and `results/BTAPG_R1S/tables/btapg_r1s_metrics.csv`.

Paired directions are consistent across both seeds (seed 1993 / seed 1994):

| Contrast | ΔA_inc | ΔA_last | ΔForgetting | Δcur9 | Δtask0 |
|---|---:|---:|---:|---:|---:|
| B1 − B0 | −4.97 / −5.13 | −6.77 / −6.05 | −1.06 / −1.19 | −10.6 / −6.5 | +7.6 / +2.9 |
| B2 − B0 | −4.18 / −4.38 | −4.95 / −4.71 | −4.29 / −4.36 | −14.0 / −11.7 | +16.0 / +13.1 |
| B3 − B0 | −2.87 / −2.96 | −3.15 / −2.29 | −2.58 / −3.46 | −7.8 / −5.3 | +10.2 / +6.6 |
| B4 − B0 | −2.77 / −2.51 | −2.75 / −1.85 | −2.99 / −3.68 | −6.8 / −5.0 | +8.4 / +6.2 |
| B2 − B1 | +0.79 / +0.75 | +1.82 / +1.34 | −3.23 / −3.16 | −3.4 / −5.2 | +8.4 / +10.2 |
| B4 − B3 | +0.10 / +0.44 | +0.40 / +0.44 | −0.41 / −0.23 | +1.0 / +0.3 | −1.8 / −0.4 |
| B2 − B4 | −1.41 / −1.87 | −2.20 / −2.86 | −1.30 / −0.67 | −7.2 / −6.7 | +7.6 / +6.9 |

The B0 advantage over every APG arm is consistent in direction and larger than the seed spread on `A_inc` (B0 spread 0.74; B1 0.90; B2 0.94; B3 0.82; B4 0.48). The B4−B3 difference is smaller than seed noise and should not be read as a significant B4 win; the correct reading is **B3 shows no advantage over the no-geometry control**.

## 3. What APG actually did to the trajectory

The accuracy curve shows the mechanism directly: all arms start at `A_0=88.0`, then APG arms fall below B0 from task 1 onward. B2 is the most stability-biased: it keeps the highest `task0` (59.30) and lowest `Forgetting` (10.93), but its final-task current accuracy is the lowest (28.10). B4 is the least damaged APG arm on `A_inc`/`A_last`, while still paying a large `cur9` cost versus B0.

This is a **stability–plasticity trade**, not an overall improvement. B2 is not simply "better than B1"; it moves the operating point toward retention.

## 4. Routing and APG state

### 4.1 Gradient routing (final-task mean)

| Arm | ‖g_CE‖ after/before | ‖g_distill‖ after/before | q_mean | q>0.99 fraction |
|---|---:|---:|---:|---:|
| B1 | 0.264 | 0.159 | 2.93 | 1.0 |
| B2 | 0.290 | **1.000** | 3.53 | 1.0 |
| B3 | 0.349 | **1.000** | 3.53 | 1.0 |
| B4 | 0.295 | **1.000** | 3.20 | 1.0 |

The routing check passes: B2/B3/B4 leave the D-path distillation gradient exactly untouched, while B1 suppresses it to 0.159. B2 applies the strongest CE-path attenuation (0.290), B3 the weakest (0.349).

`q_saturated_fraction=1.0` is the diagnostic `q>0.99` fraction, not a hard clip; because q is an unnormalized event-gate × eligibility product, this threshold is not informative at the current feature scale. The meaningful evidence for strong modulation is the gradient ratio, not this flag.

### 4.2 P spectrum: dose-matched, shape-different

Final-task mean across seeds:

| Arm | P_min eig | P_max eig | P_max/P_min | P_fro | K_trace | q_end |
|---|---:|---:|---:|---:|---:|---:|
| B1 | 0.00139 | 0.5172 | 372 | 2.342 | 422k | 2.98 |
| B2 | 0.00127 | 0.5177 | 408 | 2.341 | 770k | 4.66 |
| B3 | 0.00109 | 0.5217 | 479 | 2.358 | 784k | 4.17 |
| B4 | **0.2950** | **0.2950** | **1** | 2.360 | 600k | 3.72 |

B2/B3/B4 have essentially the same Frobenius norm (`2.34–2.36`), but B2/B3 are strongly anisotropic (suppression to ~0.1% along the top 43 directions, ~52% along the rest), whereas B4 is a scalar `0.295 I`. That is the clean dose-matched isotropic control: same average operator magnitude, no spectral direction.

The key comparison is therefore not "APG vs no APG" but "same dose, different shape":

- B4 (no geometry) ≥ B3 (shuffled geometry) on `A_inc`, `A_last`, `Forgetting`, and `cur9`, with only a small `task0` disadvantage. The two are within seed noise, so there is no evidence that random spectral directions help.
- B4 (no geometry) > B2 (learned geometry) on `A_inc` (+1.64), `A_last` (+2.53), and `cur9` (+6.95); B2 is better on `Forgetting` (−0.99) and `task0` (+7.25). The learned geometry buys retention at the cost of plasticity; it does not expand the frontier.

### 4.3 P is essentially fixed after task 0

- `P_fro` is almost constant across tasks: task0 mean `2.3628`; task9 mean `2.34–2.36` for all APG arms.
- `P_min` for the anisotropic arms (B1–B3) drops from `0.0177` at task0 to `0.0011–0.0014` after task1 and then stays there; their `P_max` stays near `0.52`. B4 remains isotropic at `P=0.295 I` by construction.
- `P_delta_fro` after task1 is small (at most `0.083` per batch, depending on arm) compared with the task0 formation value `0.245` for B1–B3.
- `K_trace` is not monotonic: task0 is already `~723k`; B1 declines to `422k`, B2/B3 rise to `770–784k`, B4 is `600k`.

Interpretation: **the operator's anisotropy is set by task-0 statistics and is not visibly reorganized across the ten tasks**. Later tasks change `q` and `K`, but not the P spectrum in a way that accumulates new geometry. This is exactly the kind of state-evolution question R1-S was meant to expose; it also means the current operator is not yet a task-by-task transported geometry. That is a motivation for the later A-Jacobian transport question, not something R1-S can settle.

## 5. Decision rules

| Rule | Result |
|---|---|
| B2 clearly better than B0, B3, B4 → R1-F | **Not met.** B2 is worse than B0 and B4 on `A_inc`/`A_last`; its advantage is confined to `Forgetting`/`task0`. |
| B1 better than B2 → inspect D-path over-protection | **Not met.** B2 is better on `A_inc`, `A_last`, `Forgetting`, `task0`; B1 is better only on `cur9`. B2 is the stability-biased arm, not a free improvement. |
| B2 ≈ B4 → do not claim spectral geometry | **Supported in substance.** B4 is not worse overall; B2 only wins the retention axis. No geometry-specific gain is established. |
| B2 ≈ B3 → direction evidence insufficient | **Supported.** B3 is better on `A_inc`/`A_last`/`cur9`; B2 is better on `Forgetting`/`task0`. The direction effect is a trade, not a validated mechanism. |
| All five arms similar → analyze state first | **Not applicable.** B0 is clearly better on overall accuracy; APG changes the trajectory but not favorably. |

**Gate decision: do not start R1-F.** The screen does not meet the positive-signal requirement. This is not a claim that APG fails at 200 epochs; it is a claim that the present 30-epoch, current-α implementation does not justify spending the full budget.

## 6. Caveats

1. **30 epochs is a different learning problem.** R1-S uses `H=570`, `rho=0.998247`, `alpha=0.876`; R1-F uses `H=3800`, `rho=0.999737`, `alpha=0.132`. The gain `alpha/(1-rho)=500` is matched, but finite-horizon state formation and the amount of learning around the operator are not the same. R1-S numbers must not be presented as 200-epoch predictions.
2. **The P spectrum is task0-dominated.** The conclusion "geometry is not yet beneficial" applies to this operator at this stage. It does not rule out a different transport or normalization at 200 epochs.
3. **Two seeds only.** The B0 advantage is consistent and larger than seed spread, but no confidence intervals are claimed. B4 vs B3 is within seed noise and should be treated as "no evidence of a B3 advantage", not "B4 is significantly better".
4. **`q_saturated_fraction` is a threshold diagnostic, not a saturation proof.** The strong-suppression conclusion rests on the measured gradient ratios and the P spectrum.
5. **The failed GPU-0 runs are excluded.** They are archived under `results/BTAPG_R1S/raw_logs/failed_*`; the final 55-point logs are the only inputs to the table.

## 7. Recommended next step

Do **not** launch R1-F. Before any 200-epoch run, run a small, explicitly separate **R1-S2 dose/scale calibration**:

- Keep B0 as the anchor; keep B2 (learned geometry, split routing) and B4 (isotropic control). Drop B1/B3 from the first calibration because B1 is dominated and B3 adds no direction signal.
- At 30 epochs, same track and seeds, scan the operator strength rather than the time constant: add an explicit `--apg-beta`/scale argument (it is fixed at 10 in R1-S and is not currently exposed) and scan `beta ∈ {1, 3}` with the existing `beta=10` as the current point, or use an equivalent trace-normalization of K. The purpose is to find a non-saturated regime, because the present `P_min≈1e-3` and CE ratio `0.26–0.35` indicate very strong attenuation.
- Pre-register the gate: only if B2 at some dose beats B0 on both `A_inc` and `A_last` while retaining a `Forgetting` advantage, and B2 is not matched by B4 at the same dose, does R1-F become justified.
- Do not add A-Jacobian transport in this calibration. R1-T remains a later mechanism question.

The scientifically useful result of R1-S is negative but sharp: **APG changes the trajectory, B2's split routing shifts it toward stability, and the isotropic control shows that the current benefit is dose-shaped rather than geometry-shaped.** That is a reason to calibrate the operator, not a reason to spend 15 × 200 epochs on it yet.
