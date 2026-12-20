# R357 — R354-30EP Net-Gain Collapse Forensics (Offline)

**Status: `FORENSICS_COMPLETE`.** Offline analysis of already-completed R354 10ep/30ep runs,
matched QMC-GC probes-off controls, and official B0-H6WEIGHT baselines. No new training, no
tuning, no H6 math change, no new candidate.

**Central finding (correction to the working hypothesis).** The P0 collapse of the *total*
RAPG-vs-B0 advantage (+1.700 → +0.120 A_last) is real, but **~90% of it is not RAPG-specific**:
it is the collapse of the **non-RAPG QMC-GC base advantage over B0** (+1.650 → +0.233), which
shrinks on P0 at 30ep and grows on P3 (+0.930 → +1.727). The RAPG probe intervention's own
incremental A_last effect was small at both budgets: +0.050 (10ep P0) / +0.300 (10ep P3),
and −0.113 ± 0.194 (30ep P0) / +0.127 ± 0.138 (30ep P3). What does degrade with budget in a
RAPG-attributable way is **forgetting benefit**: probe F_last effect −0.500 → +0.047 on P0
(lost) and −1.700 → −0.897 on P3 (roughly halved, still consistent across 3 seeds).

---

## 1. Data, identity, and validity of the probes-off control

| arm | 10ep seed0 | 30ep seeds 0/1/2 | source commit | manifest | config hash |
|---|---|---|---|---|---|
| RAPG ON (R354) | P0/P3 | P0/P3 × 3 | `8cdc05758d63` | `84cf4433c5` | `f4846639c9f1` |
| QMC-GC probes-off control | R351 P0/P3 | R344 P0/P3 × 3 | R351 `5b8a1513211a`; R344 `56bab2f78020` | `16aebf95e8` / `84030c0e7d` | `c161a2f7f5f7` |
| B0-H6WEIGHT | R351_B0 P0/P3 | R330 P0/P3 × 3 | official `73c9717621cf` | — | `73c9717621cf` |

- All 39 canonical cells (candidate/control/B0, 10ep/30ep) recomputed from their matrices with
  `src/official_metrics.py`; **0 mismatches** against stored A_last/A_inc/F_last.
- B0 matrices in the R344 canonical file are bit-identical to the R354 30ep canonical B0 cells
  (same `acc_tag` hashes for all 6 cells).
- **Probes-off control validity.** R354 ON differs from the QMC-GC control only by
  `GLIA_H6_A_SUPPORT_PROBES=on` + `GLIA_H6_ASP_GEOMETRY=mahalanobis` (config `f4846639` vs
  `c161a2f7`). Source diff `56bab2f7 → 8cdc0575` on `src/`/`fsccl74/` adds only default-off
  blocks (capsule writer, margin helper, support probes) and flag plumbing. Direct check:
  R354 probes-OFF 10ep P3 at `8cdc0575` has `acc_tag_sha256=083b862491ac` and metrics
  8.350/21.638/13.570, **bit-identical** to R351 control P3 at `5b8a1513`. R344 30ep is therefore
  used as the matched probes-off control for the 30ep budget. (No 30ep probes-off rerun at
  `8cdc0575` exists; see §7 for the verification condition.)
- **No checkpoints / adapter / Gaussian states exist for any R354 or R344 run**: `models/`
  directories are empty, no `.pth/.pt/.ckpt/.npz/.npy/.pkl` or capsule files. `effective_config`
  has no save flags. Only logs/diagnostics: `asp_s*.jsonl`, `apg_s*.jsonl`, `lebt_s*.jsonl`,
  `pgq*.jsonl`, telemetry, stdout/raw logs (backbone epoch loss only).

---

## 2. Q1 — Where does the net gain disappear? (metric and stage decomposition)

Additive decomposition by construction: `total (ON−B0) = base (CTRL−B0) + probe (ON−CTRL)`.

### 2.1 Aggregate metrics

| proto | metric | 10ep seed0 ON/CTRL/B0 | 10ep total = base + probe | 30ep 3-seed ON/CTRL/B0 | 30ep total = base + probe |
|---|---|---|---|---|---|
| P0 | A_last ↑ | 19.230 / 19.180 / 17.530 | **+1.700 = +1.650 + 0.050** | 34.447 / 34.560 / 34.327 | **+0.120 = +0.233 − 0.113** |
| P0 | A_inc ↑ | 30.613 / 30.583 / 30.094 | +0.519 = +0.490 + 0.030 | 47.218 / 47.225 / 47.067 | +0.152 = +0.158 − 0.006 |
| P0 | F_last ↓ | 8.430 / 8.930 / 10.240 | −1.810 = −1.310 − 0.500 | 9.337 / 9.290 / 9.427 | −0.090 = −0.137 + 0.047 |
| P0 | immediate forgetting ↓* | 8.130 / 8.570 / 10.240 | −2.110 = −1.670 − 0.440 | 8.830 / 8.677 / 9.383 | −0.553 = −0.707 + 0.153 |
| P3 | A_last ↑ | 8.650 / 8.350 / 7.420 | **+1.230 = +0.930 + 0.300** | 21.763 / 21.637 / 19.910 | **+1.853 = +1.727 + 0.127** |
| P3 | A_inc ↑ | 21.875 / 21.638 / 20.947 | +0.927 = +0.690 + 0.237 | 35.214 / 35.276 / 34.453 | +0.761 = +0.823 − 0.062 |
| P3 | F_last ↓ | 11.870 / 13.570 / 12.780 | −0.910 = +0.790 − 1.700 | 9.877 / 10.773 / 11.147 | −1.270 = −0.373 − 0.897 |
| P3 | immediate forgetting ↓* | 11.260 / 12.880 / 12.490 | −1.230 = +0.390 − 1.620 | 7.513 / 8.447 / 10.330 | −2.817 = −1.883 − 0.933 |

\* immediate forgetting = mean_i (a[i,i] − a[−1,i]), an alternative to the max-based official F_last.

**P0 collapse shares (10ep seed0 → 30ep 3-seed mean):**

| metric | total change | base (CTRL−B0) change | probe (ON−CTRL) change | base share / probe share |
|---|---:|---:|---:|---|
| A_last | −1.580 | −1.417 | −0.163 | **90% / 10%** |
| A_inc | −0.368 | −0.332 | −0.036 | **90% / 10%** |
| F_last | +1.720 (worse) | +1.173 | +0.547 | **68% / 32%** |
| immediate forgetting | +1.557 (worse) | +0.963 | +0.593 | **62% / 38%** |

Per-seed 30ep probe effect (ON−CTRL) on P0: A_last `[−0.21, +0.11, −0.24]` (mean −0.113,
SD 0.194, SE 0.112); base `[+0.34, +0.01, +0.35]` (mean +0.233). P3 probe A_last
`[−0.03, +0.23, +0.18]` (mean +0.127, SD 0.138); base `[+1.99, +1.16, +2.03]` (mean +1.727).
P3 probe F_last `[−0.63, −0.95, −1.11]` (all 3 seeds improve forgetting); P3 probe A_inc
`[−0.07, −0.04, −0.08]` (all 3 seeds slightly negative).

### 2.2 Per-stage trajectory (30ep 3-seed mean, pp)

P0: row_total (ON−B0 mean over tasks seen so far) never builds an advantage:
`t1..t10 = [0.00, +0.63, −0.06, −0.15, +0.17, +0.28, +0.07, +0.65, −0.20, +0.12]`.
The 10ep P0 row advantage instead built late: `[0.00, +0.15, −0.70, −0.25, +0.42, +0.55,
+0.51, +1.29, +1.52, +1.70]`, mostly from tasks 7–10. At 30ep the corresponding rows 7–10 are
base `[+0.17, +0.59, −0.33, +0.23]` vs 10ep base `[+0.56, +1.27, +1.57, +1.65]`.
Probe row effect is small at both budgets (30ep P0: −0.10/+0.06/+0.13/−0.11 over t7–t10;
10ep P0: −0.04/+0.01/−0.04/+0.05).

The P0 30ep *new-task* disadvantage appears late and is also mostly base: new_total at
t7–t10 = `[−2.47, −1.53, −1.47, −0.70]`, of which new_base `[−2.67, −1.40, −1.73, −0.50]`,
new_probe `[+0.20, −0.13, +0.27, −0.20]`.

P3: row_total grows to +1.85; base grows from +0.93 (10ep) to +1.73 (30ep). Probe row effect
is +0.30 (10ep) vs +0.13 (30ep). At late P3 tasks probe hurts new-task accuracy while helping
old tasks: new_probe at t15–t20 = `[−0.93, −2.47, −1.73, −1.47, −1.27, −2.27]`, old_probe
`[+0.07, +0.13, +0.16, +0.23, −0.01, +0.25]`.

### 2.3 Per-task terminal (30ep 3-seed mean, pp)

- P0 terminal total `[+2.8, −0.7, +1.27, −0.17, +0.17, −1.90, +0.27, +1.30, −1.13, −0.70]`
  (5/10 strict wins vs B0). Probe effect `[+0.77, −0.27, +0.17, −0.40, −0.13, −0.27, −0.17,
  −0.43, −0.20, −0.20]` — negative on 8/10 tasks (mean −0.113). Base effect
  `[+2.03, −0.43, +1.10, +0.23, +0.30, −1.63, +0.43, +1.73, −0.93, −0.50]` (6/10 positive).
- Tasks flagged by Brain (10ep seed0 → 30ep 3-seed mean):
  - task 6: total +2.2 → −1.90 (base +1.9 → −1.63; probe +0.3 → −0.27)
  - task 7: total +5.6 → +0.27 (base +5.1 → +0.43; probe +0.5 → −0.17)
  - task 9: total +1.3 → −1.13 (base +2.1 → −0.93; probe −0.8 → −0.20)
  In all three, the base component accounts for the majority of the collapse.
- P3 terminal total `[+5.33, −2.07, −0.27, +3.47, +1.07, −0.67, +1.47, +0.20, +2.40, +5.73,
  +1.00, +0.80, +2.00, +5.80, +3.33, +0.07, +4.73, +0.53, +2.73, −0.60]` (16/20 wins).
  Probe effect `[+3.60, −0.33, +1.07, +0.60, +0.27, +1.27, −0.80, +0.67, 0.00, +0.60,
  +0.67, +0.40, +0.60, +0.07, +0.20, −1.47, −1.73, −0.73, −0.13, −2.27]` (12/20 positive;
  negative on the last five tasks 16–20).

---

## 3. Q2 — Did the probe constraint overfit at 30ep?

### 3.1 Actual A-adapter budget (from `apg` init + code at `8cdc0575`)

`for epoch in range(nepochs // 2)`: A epochs = 5 (10ep) / 15 (30ep). One optimizer step per
`trn_loader` batch (`clip_grad_norm 1.0`). `batches_per_epoch` = **17 (P0) / 8 (P3)**
(logged; Brain's 19/9 estimate is slightly high). Batch size 256.

| protocol | budget | A epochs | batches/epoch | A steps/boundary | probe draws/boundary | total A steps/run | total probe draws/run |
|---|---|---:|---:|---:|---:|---:|---:|
| P0 | 10ep | 5 | 17 | 85 | 21,760 | 765 | 195,840 |
| P0 | 30ep | 15 | 17 | 255 | 65,280 | 2,295 | 587,520 |
| P3 | 10ep | 5 | 8 | 40 | 10,240 | 760 | 194,560 |
| P3 | 30ep | 15 | 8 | 120 | 30,720 | 2,280 | 583,680 |

Total A budget across a whole run is nearly identical for P0 and P3 (2,295 vs 2,280 steps;
587,520 vs 583,680 draws). Per boundary P0 has 2× classes and 2× draws but half as many
boundaries; **"P0 had more A optimization" is not supported**.

### 3.2 Probe pool quality and repeated sampling (`asp_s*.jsonl`)

| protocol | stage | mean coverage C_valid/C_old | late-3 coverage | mean accept rate | rho first → last | draws/probe first → last | cumulative draws/oldest class |
|---|---|---:|---:|---:|---|---|---:|
| P0 | 10ep | 0.90 | 0.76 | 0.65 | 0.066 → 0.299 | 73 → 19 | 6,156 |
| P0 | 30ep (s0) | 0.94 | 0.87 | 0.69 | 0.066 → 0.351 | 209 → 45 | 18,468 |
| P3 | 10ep | 0.72 | 0.61 | 0.50 | 0.066 → 0.439 | 71 → 10 | 7,266 |
| P3 | 30ep (s0) | 0.85 | 0.71 | 0.59 | 0.066 → 0.439 | 197 → 33 | 21,797 |

- **Probe pool quality did not degrade at 30ep — it improved** on both protocols (coverage and
  acceptance higher than 10ep). The fixed pool is sampled with replacement 3× as often
  (expected draws per probe: P0 task 1 73 → 209, task 9 19 → 45; P3 task 1 71 → 197,
  task 19 10 → 33; cumulative draws per oldest class ×3).
- Sampling is class-balanced uniform within class, so probes in classes with few accepted
  probes are drawn more often: at P0 task 9 (30ep s0), a class with 8 accepted probes gets
  `65280/(76×8) ≈ 107` expected draws/probe vs `65280/(76×32) ≈ 27` for a 32-probe class (~4×).
- **`rho_t` is not constant 0.0664.** `rho = 32·C_valid/(N_t + 32·C_valid)` grows with
  `C_valid`: P0 0.066 → 0.30–0.37; P3 0.066 → 0.38–0.50. At late P3 tasks the nominal probe
  loss weight is 44–50%, not 6.6%. Note `rho` uses nominal `32·C_valid`, not the actual
  accepted pool (e.g., P3 task 19: nominal 1,760 vs actual pool 799–919 across seeds), so the effective probe
  weight is high while the pool is smaller than nominal.
- **Probe/current MSE relative contribution: unavailable.** A-objective loss and probe MSE are
  not logged (stdout only records backbone epoch loss); no adapter state exists to recompute.
- **A pre/post old-class mean, covariance, Mahalanobis margin: unavailable** for the candidate
  (no checkpoints/Gaussian states; R346 capsules are 10ep probes-off baseline and cannot stand
  in for candidate state).

### 3.3 rho vs probe effect (30ep, 3-seed mean stages)

P3: corr(rho, new_probe) = **−0.657**, corr(rho, old_probe) = **+0.456**,
corr(rho, row_probe) = +0.515. P0 (narrower rho range 0.125–0.36): corr(rho, new_probe) =
+0.409, corr(rho, old_probe) = +0.373, corr(rho, row_probe) = +0.680. On P3 the trade-off is
clear: higher probe weight shifts A toward old-support fidelity and away from new-task
accuracy. This is a structural trade-off present at both budgets, but it does **not** order
the P0 collapse because P3 has higher rho and still has positive probe A_last (+0.127).

### 3.4 Assessment of the overfitting hypothesis

- **Supported:** A-optimizer steps and repeated draws from the fixed pool triple at 30ep; the
  probe-attributable benefit shrinks on both protocols (probe F_last −0.500 → +0.047 P0,
  −1.700 → −0.897 P3; probe immediate forgetting −0.440 → +0.153 P0, −1.620 → −0.933 P3;
  probe A_last +0.050 → −0.113 P0, +0.300 → +0.127 P3). High rho late in the sequence produces
  a measurable new-task vs old-task trade-off.
- **Counter-evidence:** probe pool quality improved (coverage/acceptance up, not down); P3 has
  higher rho and slightly higher cumulative draws/class yet retains probe A_last and
  forgetting benefits; P0 probe A_last change is within seed noise (SE 0.112). Probe/current
  MSE and gradient norms are unlogged, so "overfitting" remains an inference from budget and
  outcomes, not a directly measured loss/gradient trajectory.

---

## 4. Q3 — Backbone vs A decomposition

- **Structural split `Δ_total = Δ_encoder + Δ_A + Δ_interaction` is not identifiable** from
  existing artifacts: no backbone/adapter/Gaussian checkpoints were saved. No accuracy-based
  back-inference is made.
- **What is identifiable** is the additive arm decomposition against the matched probes-off
  control: `ON−B0 = (CTRL−B0) + (ON−CTRL)`. The base/control component (QMC-GC + LEBT/APG,
  probes off, vs official B0) accounts for 90% of the P0 A_last/A_inc collapse and 62–68% of
  the P0 forgetting-metric collapse; the probe component accounts for 10% and 32–38%.
- **Small downstream coupling exists.** `lebt_s*.jsonl` is identical between ON and CTRL
  through task 4 and first differs at task 5 (LEBT onset), with small relative differences
  (max relative `P_A_trace` difference 2.0–3.0% P0, 2.7–6.0% P3). New-task diagonal accuracy
  also differs slightly ON vs CTRL (P3 late `new_probe` −1.3 to −2.5pp). Thus `ON−CTRL` is the
  RAPG intervention effect plus small downstream coupling, not a pure eval-time A-only term;
  it cannot be split further without checkpoints.

---

## 5. Q4 — Why did P3 not degrade the same way?

1. **The base component behaves oppositely.** QMC-GC vs B0 A_last: P0 +1.650 (10ep) → +0.233
   (30ep); P3 +0.930 → +1.727. P3 base forgetting also improves (+0.390 → −1.883 immediate;
   +0.790 → −0.373 F_last). The P0 "collapse" is primarily a P0-specific convergence of
   official B0 toward the QMC-GC base at longer training, not a universal budget effect.
2. **RAPG probe effect stays positive on P3.** Probe A_last +0.127 ± 0.138 (P0 −0.113 ± 0.194);
   probe F_last −0.897 ± 0.244 (P0 +0.047 ± 0.430); probe immediate forgetting −0.933 ± 0.168
   (P0 +0.153 ± 0.386). P3's probe forgetting benefit is consistent across all 3 seeds.
3. **P3 is not immune — it has a different trade-off.** At high-rho late tasks P3 probe hurts
   new-task accuracy (new_probe t15–t20: −0.93 to −2.47; terminal probe deltas negative on
   tasks 16–20) and probe A_inc is consistently slightly negative (−0.062, 3/3 seeds). P3's
   positive A_last probe effect comes from early tasks and old-task retention, offsetting
   base gains.
4. **Budget/coverage hypotheses do not explain the asymmetry.** Total A steps/draws are nearly
   identical P0 vs P3; P0 has higher coverage (0.94 vs 0.83 mean), higher acceptance
   (0.69 vs 0.57), larger pools, and lower rho; P3 has lower coverage, higher rho, and slightly
   more cumulative draws per oldest class, yet retains probe benefit. Per-old-class budget at
   matched cumulative old-class count is similar by construction (P0 255 steps per boundary /
   10 classes vs P3 120 / 5 classes; cumulative ~25.5 vs 24 steps per old class).

---

## 6. Mechanism ranking for the P0 net-gain collapse

Ranked by share of the observed P0 collapse and evidential strength.

**M1 — Base/baseline convergence (QMC-GC base advantage over B0 shrinks on P0).**
*Dominant: ~90% of A_last/A_inc collapse, 62–68% of forgetting-metric collapse.*
Evidence: matched probes-off control R344 30ep vs R351 10ep: base A_last +1.650 → +0.233;
base A_inc +0.490 → +0.158; base immediate forgetting −1.670 → −0.707; flagged tasks 6/7/9
base changes −3.5/−4.7/−3.0 vs probe changes −0.6/−0.7/+0.6. B0 P0 improved more with budget
(17.53 → 34.327) than QMC-GC control (19.18 → 34.560).
Counter-evidence / refutation: R344 30ep is at commit `56bab2f7`; a probes-off 30ep rerun at
exact `8cdc0575` that differs from R344 would invalidate the control. P3 shows the opposite
base trend, so this is protocol-specific baseline convergence, not a general "longer training
hurts" law.

**M2 — Probe forgetting benefit shrinks with 3× A budget, most on P0.**
*Secondary; the main RAPG-attributable degradation.*
Evidence: probe F_last −0.500 → +0.047 (P0), −1.700 → −0.897 (P3); probe immediate forgetting
−0.440 → +0.153 (P0), −1.620 → −0.933 (P3); probe A_last +0.050 → −0.113 (P0), +0.300 → +0.127
(P3).
Counter-evidence / refutation: P0 probe changes are within seed noise (A_last SE 0.112,
F_last SE 0.248, immediate forgetting SE 0.223); 10ep has only seed 0; probe/current MSE and
gradients unlogged. Refuted if more seeds or saved A states show no budget-dependent shrink.

**M3 — Probe objective weight rho_t grows with old-class count; high rho trades new-task
accuracy for old-task retention.**
*Explains P3 late-task new-task harm and negative probe A_inc; does not explain P0 A_last
collapse.*
Evidence: rho 0.066 → 0.35 (P0) / 0.44–0.50 (P3); P3 corr(rho, new_probe) = −0.657,
corr(rho, old_probe) = +0.456; P3 new_probe −0.93 to −2.47 at t15–t20; P3 probe A_inc −0.062
(3/3 seeds negative); P3 terminal probe deltas negative on tasks 16–20.
Counter-evidence: P3 has higher rho yet positive probe A_last (+0.127) and strong forgetting
benefit (−0.897); P0 has lower rho but negative probe A_last. Refuted if a controlled fixed-rho
or weight-ablated run shows no new/old trade-off (not authorized).

**M4 — Fixed-pool repeated sampling / probe overfitting.**
*Plausible contributor to M2; not established.*
Evidence: A steps/boundary 85 → 255 (P0), 40 → 120 (P3); probe draws/boundary 21,760 → 65,280
(P0), 10,240 → 30,720 (P3); expected draws/probe ×3; cumulative draws per oldest class
6,156 → 18,468 (P0), 7,266 → 21,797 (P3).
Counter-evidence: pool quality improved at 30ep (coverage P0 0.90 → 0.94, P3 0.72 → 0.83;
acceptance P0 0.65 → 0.69, P3 0.50 → 0.57); P3 under equal/higher probe pressure retains
probe benefit; P0 probe A_last change within noise; no A-loss/gradient logs. Refuted if saved
A states show no growth in probe-fit vs current-task-fit gap, or a fixed-epoch control removes
the collapse (not authorized now).

**M5 — Probe pool quality degradation.**
*Ruled out.* Coverage and acceptance improved at 30ep on both protocols; P3 has lower coverage
than P0 yet retains probe benefit; no monotone relation between coverage and collapse.

**M6 — Backbone encoder divergence.**
*Unidentifiable without checkpoints; likely minor.* The dominant collapse sits in the base
component (probes off); ON vs CTRL LEBT diagnostics differ only from task 5 onward and by
2–6% relative in `P_A_trace`. Confirming/refuting requires saved backbone/adapter checkpoints.

---

## 7. Unavailable quantities and next verification conditions

Unavailable from existing artifacts (not reconstructed by rerunning training):
- per-boundary adapter weights, `P_A`/router state, backbone checkpoints (all runs, both budgets);
- pre/post old-class Gaussian means, covariances, precisions, official Mahalanobis margins;
- A-objective `loss_cur`, `loss_probe`, gradient norms, per-batch probe draw indices;
- a 30ep probes-off rerun at exact `8cdc0575` (R344 is `56bab2f7`).

If Brain later authorizes diagnostic-only runs, the minimum evidence to resolve M2/M4/M6 would
be: save per-boundary adapter state + old Gaussian state + `loss_cur`/`loss_probe`/gradient
norms at 10ep and 30ep, plus a probes-off 30ep rerun at the exact R354 source commit. No such
run is started here.

---

## 8. Reproducibility

Scripts: `analyze_r357.py` (metrics, parity, decomposition, per-stage/per-task, matched-class),
`analyze_probe_budget.py` (A budget, probe pool, rho, draws, LEBT ON-vs-CTRL),
`analyze_extra_r357.py` (immediate forgetting, seed stats, rho correlations),
`summarize_r357.py` (collapse shares). Outputs in `outputs/`: `r357_analysis.json`,
`probe_budget.json`, `r357_extra.json`, `collapse_summary.json`, `identity.json`, and CSVs
(`run_identity.csv`, `metric_decomposition.csv`, `per_stage_30ep_P0.csv`,
`per_stage_30ep_P3.csv`, `per_task_30ep_P0.csv`, `per_task_30ep_P3.csv`, `probe_budget.csv`).
Server-side collector: `collected_diag.json` (copied from `r357_forensics/collected_diag.json`).
