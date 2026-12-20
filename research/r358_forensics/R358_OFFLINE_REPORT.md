# R358 — H6 Task-Boundary Dynamics Forensics (Offline Report)

**Status:** `OFFLINE_FORENSICS_COMPLETE`. No training, no H6 source/math change, no tuning,
no new candidate, no baseline rerun, no 200ep.

**Scope:** Existing R351/R344/R354 canonical matrices and R357 diagnostics (Stage A/B),
R346 Stage0B 10ep QMC-GC capsules and R330 30ep TALS bundles (Stage C). Provenance classes
are kept separate and never pooled.

**One-line answer.** The P0/P3 budget interaction is real and is associated with a genuine
protocol difference in boundary-local H6 dynamics: at matched old-class counts P3 makes
smaller per-boundary A-map updates and induces smaller old-Gaussian displacements, while
the *total* A-optimizer budget is nearly identical; APG's actual routed exposure is also
2× larger on P3 (3,360 vs 2,040 batches). However, **no existing artifact identifies a
causal link** from these kinematic differences to the stagewise H6−B0 accuracy change, and
the exact R344/R351 30ep control has no saved adapter/Gaussian state. H1 and H2 are both
verified as *measured protocol differences*; H1 is the leading candidate mechanism, H2 is a
verified exposure confound, H4 is not identifiable. No new H6 math is proposed.

---

## 1. Provenance and asset verification

| class | runs | source | config | assets used |
|---|---|---|---|---|
| 10ep CTRL matrix | R351 QMC-GC P0/P3 s0 | `5b8a1513211a` | `c161a2f7f5f7` | canonical matrices (`research/r351_stage0/...`) |
| 30ep CTRL matrix | R344 QMC-GC P0/P3 s0/1/2 | `56bab2f78020` | `c161a2f7f5f7` | canonical matrices (`research/r344_stage2/...`) |
| 10ep B0 | R351_B0 P0/P3 s0 | official | `73c9717621cf` | canonical matrices |
| 30ep B0 | R330 B0-H6WEIGHT P0/P3 s0/1/2 | official `73c9717621cf` | — | canonical matrices |
| 10ep capsules | R346 Stage0B P0/P3 s0 | `b84ecc31fa92` | run `c161a2f7f5f7` | 9 P0 + 19 P3 capsules, all complete, hashes verified by loader |
| 30ep bundles | R330 C016/C017 P0/P3 s0/1/2 | `e2e5ef5008a6` | C016 `5b7fdcd69de8`, C017 `64077eaefdd8` | 168 bundles (task 1..K−1), all manifest SHA256 match R340-verified MANIFEST |

**Important provenance caveats.**
- R346 capsules have the same run config hash `c161a2f7f5f7` as R351 control, but their
  canonical evaluation is from the pre-R352 readout path: R346 canonical A_last is **1.48 (P0) /
  0.59 (P3)** vs R351 control **19.18 / 8.35** (R346 verification only proved capture-run
  identity to R343). R346 states are therefore used **only for A-map kinematics**, never
  paired with R351/R354 accuracy matrices.
- R330 C016/C017 bundles are 30ep older-source H6 variants (`e2e5ef5008a6`), not the R344
  QMC-GC control. They are used for 30ep boundary-state kinematics and exploratory accuracy
  linkage only, never spliced into the R344/R351 paired learning curve.
- **No checkpoints/adapter/Gaussian state exist for the exact R344/R351 CTRL or R354 runs**
  (R357: `models/` empty, no `.pth/.pt/.npz`). Stage B recovers logs only.
- R344/R351 raw diagnostics exist and were hashed (32 files, `outputs/stageb_hashes.json`);
  original directories untouched. Compact extracts are in `outputs/`.

---

## 2. Stage A — reproduced matrix / exposure tables

`analyze_boundary_dynamics.py` ran on the merged PR #47 branch and produced
`apg_transport_exposure.csv` (8 rows), `stagewise_h6_minus_b0.csv` (120 rows),
`matched_old_class_count.csv` (36 rows). All 39 canonical cells were independently
recomputed with `src/official_metrics.py` in R357 with 0 mismatches; Stage A uses the same
sources. 10ep seed0 is reported separately from the 30ep 3-seed mean throughout.

**Stagewise 30ep 3-seed mean H6(CTRL)−B0 around onset (pp).** LEBT is active from 0-based
task 5 (1-based task 6); APG from 0-based task 6 (1-based task 7).

| protocol | pre-onset (t1–5) row_base | post-APG (t≥7) row_base | post-APG old_base | post-APG new_base |
|---|---:|---:|---:|---:|
| P0 10ep | −0.13 | +1.26 | +1.34 | +0.42 |
| P0 30ep | +0.14 | **+0.17** | +0.42 | **−1.57** |
| P3 10ep | −0.38 | +1.12 | +1.08 | +1.41 |
| P3 30ep | −0.32 | +1.30 | +1.43 | +0.20 |

- In 3/4 protocol×budget cells the H6−B0 advantage is negative/zero before onset and turns
  positive after APG activation. **P0 30ep is the exception**: post-onset row_base stays
  +0.17 because the new-task base delta is −1.57 while old-task base is +0.42.
- P3 30ep row_base turns positive at 1-based task 8 (+0.62) and task 9 (+1.20), 1–2 tasks
  after APG onset (task 7), then stays +1.1..+1.7. P0 10ep grows from task 5–6 (+0.24/+0.48)
  to +1.65; P0 30ep never exceeds +0.72 (at task 2) and ends +0.23. **Label: VERIFIED timing
  association; causality NOT_IDENTIFIABLE** (activation is not sufficient on P0 30ep).

**Matched old-class counts (30ep 3-seed mean base deltas, pp).**

| old classes | P0 task / P3 task | P0 old_base | P3 old_base | P0 new_base | P3 new_base |
|---:|---|---:|---:|---:|---:|
| 40 | t5 / t9 | +0.21 | **+1.66** | −0.07 | −2.47 |
| 50 | t6 / t11 | +0.32 | **+1.90** | −0.33 | −5.53 |
| 60 | t7 / t13 | +0.64 | **+1.84** | −2.67 | +1.13 |
| 70 | t8 / t15 | +0.88 | **+1.44** | −1.40 | +0.20 |
| 80 | t9 / t17 | −0.16 | **+1.32** | −1.73 | +3.73 |
| 90 | t10 / t19 | +0.31 | **+1.59** | −0.50 | +1.33 |

**Answer Q2 (VERIFIED):** At matched old-class counts ≥40, P3's per-boundary old-task base
delta is consistently larger than P0's (+1.3..+1.9 vs −0.2..+0.9), while P3's new-task base
delta is more negative at C=20–50 and higher late. The protocol difference is not only task
count; at equal old-class count P3 retains old tasks better relative to B0.

---

## 3. Stage B — recovered raw APG / LEBT diagnostics

Exact runs: R351 CTRL 10ep P0/P3 s0; R344 CTRL 30ep P0/P3 s0/1/2. Raw `apg_s*.jsonl`,
`lebt_s*.jsonl`, `pgq*.jsonl` exist; hashes in `outputs/stageb_hashes.json`. Compact
per-task tables: `outputs/apg_task_counters.csv`, `outputs/lebt_task_diag.csv`,
`outputs/stageb_summary.json`, `outputs/apg_exposure_verification.csv`.

**APG gate semantics (source-verified).** `route_calls` increments on every call to
`_route_features` for t>0 even when the gate is closed; `routed_batches` increments only
when the gate is open and the epoch window is active. `task_end.routed_per_task` is the
actual routed count. `apg_n_batch_events` is only emitted telemetry (every 100 batches or
last batch), not routed steps.

**Actual vs derived APG exposure (VERIFIED, exact match in all 8 runs):**

| run | active tasks (0-based) | routed_per_task | derived potential | actual `routed_batches` | refresh total | post-onset refreshes |
|---|---|---:|---:|---:|---:|---:|
| R351 CTRL 10ep P0 s0 | 6–9 (4) | 170 | 680 | **680** | 223 | 68 |
| R351 CTRL 10ep P3 s0 | 6–19 (14) | 80 | 1,120 | **1,120** | 187 | 112 |
| R344 CTRL 30ep P0 s0/1/2 | 6–9 (4) | 510 | 2,040 | **2,040** | 669 | 204 |
| R344 CTRL 30ep P3 s0/1/2 | 6–19 (14) | 240 | 3,360 | **3,360** | 561 | 336 |

- Post-onset operator refreshes are exactly 204 (P0, 4×51) and 336 (P3, 14×24), matching
  floor(batches_per_task/10) × active tasks. Refresh cadence is fixed 10 batches.
- **Actual total backbone batches** are larger than nominal `K × batches_per_task` because
  task 0 uses the rotation wrapper with batch 64: P0 30ep = 2,100 + 9×510 = 6,690; P3 30ep =
  1,050 + 19×240 = 5,610. Routed share of actual total batches is therefore **30.5% (P0)** and
  **59.9% (P3)** (40%/70% only relative to the nominal non-rotation total).
- `route_calls_total` = 4,590 (P0) / 4,560 (P3) for 30ep; these are gate calls, not routed
  steps. The raw counters resolve the caution in the R358 design: the derived routed exposure
  is confirmed exactly.
- **LEBT exposure:** env `GLIA_LEBT_START_TASK=5`, `GLIA_LEBT_ONSET=fixed` (the `ONSET_CLASSES=50`
  value is not used in fixed mode). LEBT active tasks: P0 5/10 (0-based 5–9), P3 15/20
  (0-based 5–19). Before onset, adaptation uses `_adapt_unrouted_quadrature` (unwrapped
  adapter); from task 5 it uses `_adapt_routed` with `P_A`.
- **A-adapter per boundary (source + logs):** new MLP warm-started from `self.adapter_module`,
  new optimizer/scheduler per boundary (`_adapt_routed`), `for epoch in range(nepochs//2)`
  → 5 epochs (10ep) / 15 epochs (30ep), one optimizer step per `trn_loader` batch (17 P0 /
  8 P3 per epoch), `clip_grad_norm 1.0`. A steps/boundary: 85/40 (10ep), 255/120 (30ep);
  backbone batches/task: 170/80 (10ep), 510/240 (30ep). **A steps per backbone batch = 0.5 in
  all four protocol×budget cells**; total A steps per run are nearly matched (765 vs 760 at
  10ep; 2,295 vs 2,280 at 30ep).
- **Unavailable from R344/R351 logs:** A-objective pair-loss/cycle-loss values, per-step A
  gradient norms, per-boundary adapter weights, pre/post Gaussian states, paired feature
  residuals. `lebt_s*.jsonl` provides only router diagnostics (`P_A_trace/fro`, rank, SNR,
  bridge/core means, entropy); stdout prints only `epoch 009` and warm-start lines for LEBT
  boundaries (no losses). Marked NOT_RECOVERABLE.

---

## 4. Stage C — boundary-local A-map measurements from existing states

### 4.1 R346 10ep QMC-GC capsules (P0/P3 seed0; 9/19 boundaries)

All capsules complete and hash-verified. For capsule boundary k (old classes = nc·k),
`z_old_pairs/z_new_pairs` are the full first-epoch current-task pair set (4,352 P0 / 2,048 P3);
`old_means/old_covs` are the post-task state; pre-adapt state at boundary k is capsule k−1
state. `A_k(x)=x+(MLP(x)−x)P_A` for k≥5 (routed), unwrapped MLP for k<5.

Routed-boundary means (k≥5):

| metric | P0 | P3 |
|---|---:|---:|
| current-task feature shift `‖z_new−z_old‖/‖z_old‖` | 0.286 | 0.302 |
| current-task A fit residual `‖A(z_old)−z_new‖/‖z_new‖` | 0.121 | 0.180 |
| identity displacement on current pairs | 0.295 | 0.310 |
| old-Gaussian mean displacement rel. | 0.470 | 0.462 |
| old-Gaussian cov rel. Frobenius | 0.261 | 0.291 |
| `A(pre_mean)−pre_mean` rel. | 0.349 | 0.340 |
| `A(pre_mean)−post_mean` rel. (mean closure residual) | 0.186 | 0.197 |
| consecutive adapter weight rel. change | 1.414 | 1.415 |
| `P_A` Fro / consecutive change Fro | 5.32 / 1.04 | 5.57 / 1.72 |

At matched old-class counts (C≥20 mean): P3/P0 ratios are 0.92 (feature shift), 0.90
(old-Gaussian map displacement), 0.91 (Gaussian cov), **but 1.33 for current-task fit
residual**. So in the 10ep QMC-GC capsules the per-boundary update is only ~8–10% smaller on
P3, and P3's relative current-task fit residual is *larger*, not smaller.

### 4.2 R330 30ep C016/C017 TALS bundles (older source; 3 seeds)

All 168 bundles read (task 1..K−1) have manifest SHA256 matching the R340-verified MANIFEST;
model-forward probe metrics computed for seed0 C016/C017 P0/P3 (56 bundles); tensor metrics
for all 3 seeds. (Bundle `task k` has pre-adapt state `stats_pre` with nc·k old classes and
post state `stats_post`; `model_state/old_model_state` are used only in memory, not copied.)

Routed-boundary 3-seed tensor means (seed0 model-forward in last 3 columns):

| arm/proto | gauss mean disp rel | gauss cov rel | map_old rel | map_vs_post rel | feature shift | fit_cur rel | fit_old rel |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 C016 | 1.042 | 0.358 | 0.592 | 0.462 | 0.628 | 0.101 | 0.108 |
| P3 C016 | 0.597 | 0.228 | 0.318 | 0.304 | 0.298 | 0.093 | 0.106 |
| P0 C017 | 0.993 | 0.367 | 0.572 | 0.446 | 0.597 | 0.100 | 0.109 |
| P3 C017 | 0.477 | 0.219 | 0.274 | 0.264 | 0.240 | 0.087 | 0.108 |

**Matched old-class counts (C≥20 mean, seed0; P3/P0 ratio):**

| arm | feature shift | fit_cur rel | fit_old rel | map_old rel | gauss mean disp | gauss cov rel |
|---|---:|---:|---:|---:|---:|---:|
| C016 | 0.56 | 0.91 | 0.98 | 0.60 | 0.68 | 0.62 |
| C017 | 0.49 | 0.87 | 1.00 | 0.55 | 0.58 | 0.59 |

**Answer Q3 (VERIFIED in R330 30ep; WEAK in R346 10ep):** P3 makes substantially smaller
per-boundary feature shifts and A-map/Gaussian updates (0.5–0.7× P0 at matched old-class
counts) despite having more boundaries (19 vs 9) and nearly identical total A steps
(2,280 vs 2,295). The 10ep QMC-GC capsules show the same direction but only ~8–10% smaller,
and do not show a smaller relative fit residual. This is a measured kinematic difference,
not yet a causal explanation.

**Answer Q4 (VERIFIED):** In both provenances the current-task fit residual is small while
the map's old-Gaussian displacement is much larger. In R330 30ep (C≥20 mean):
P0 `map_old/fit_cur = 5.2`, P3 `3.4`; P0 `gauss_disp/fit_cur = 8.1`, P3 `6.1`.
In R346 10ep: P0 `2.7`, P3 `1.9` (map_old/fit_cur). The support-extrapolation gap exists in
both protocols, and is larger on P0 at 30ep; but the two provenances differ in source and
budget, so a budget effect cannot be separated from a source effect. Old-probe-image fit
residual (`fit_old_rel`) is ~0.11 for both protocols, i.e. A maps old images with small
residual yet displaces old Gaussian means substantially.

**Class-age trend (R330 3-seed, routed):** relative displacement decreases with class age
(e.g., C016 P0 age 1: 1.14 → age 9: 0.63; P3 age 1: 0.67 → age 19: 0.32; C017 same
direction). Covariance rel. error shows a mild analogous decline. **Label: VERIFIED
descriptive trend; predictive value NOT SUPPORTED** — exploratory correlations of boundary
metrics with R330 stagewise H6−B0 old-accuracy delta flip sign across arms/protocols
(e.g., P0_C016 `fit_cur` +0.82, P3_C016 −0.50, P3_C017 +0.64; n=27/57, time-confounded), so
class-age displacement adds no consistent predictive information beyond the R340 closure
audit. This matches R340's conclusion that closure/transport descriptors lack a robust
terminal-accuracy link.

---

## 5. Answers to the seven Stage D questions

1. **Does the stagewise H6−B0 advantage begin/grow/disappear around APG/LEBT activation?**
   VERIFIED timing association, NOT causal: pre-onset row_base is negative/near-zero; post-APG
   (t≥7) it is +1.1..+1.3 in P0 10ep, P3 10ep, P3 30ep, but only +0.17 in P0 30ep (new-task
   base −1.57). P3 30ep turns positive at task 8–9, 1–2 tasks after APG onset. Activation is
   not sufficient (P0 30ep counterexample).
2. **At matched old-class counts, are P3's per-boundary new/old deltas different from P0's?**
   VERIFIED: for C≥40 (30ep), P3 old-task base delta is consistently larger (+1.3..+1.9 vs
   −0.2..+0.9); P3 new-task base delta is more negative at C=20–50 and higher late.
3. **Does P3 show smaller per-boundary feature shift and A-map update size despite more
   boundaries?** VERIFIED in R330 30ep (0.5–0.7× P0 at matched C, both C016/C017, 3 seeds);
   WEAK/direction-only in R346 10ep (~0.9× and larger relative fit residual). Total A steps
   are matched (2,280 vs 2,295).
4. **Is the current-task A fit residual small while old-Gaussian support displacement is
   large, and does the gap differ by protocol/budget?** VERIFIED: gap exists in both; P0 gap
   is larger in R330 30ep (5.2× vs 3.4× map/fit) and in R346 10ep (2.7× vs 1.9×). Budget vs
   source cannot be separated (different provenance).
5. **Does class-age-conditioned transport displacement add predictive information beyond
   R340 closure metrics?** NOT SUPPORTED / NOT_IDENTIFIABLE: age trend is descriptive only;
   accuracy correlations are inconsistent in sign across arms/protocols and time-confounded.
6. **Do APG's actual routed batches and operator refreshes match the source-derived
   potential?** VERIFIED exact: 2,040/3,360 (30ep) and 680/1,120 (10ep) routed batches;
   post-onset refreshes 204/336; all 8 runs match. (Routed share of actual total batches
   30.5%/59.9% after accounting for task-0 rotation batches.)
7. **Which of H1/H2/H4 is supported/weakened/not identifiable?**
   - **H1 (boundary-local A-fit granularity / support extrapolation): PARTIALLY SUPPORTED.**
     VERIFIED kinematic differences (smaller P3 per-boundary update at matched old-class
     count; current-fit vs old-support gap larger on P0 at 30ep). Causal link to the
     P0/P3 accuracy interaction remains HYPOTHESIS: no consistent boundary-metric→accuracy
     correlation, 10ep capsules do not show smaller P3 fit residual, and exact R344/R351
     states are missing. Falsification: a state-instrumented 30ep P0/P3 pair showing no
     relation between per-boundary map/old-support displacement and the subsequent
     H6−B0 delta, or P3 not smaller at matched old-class count, would refute H1.
   - **H2 (APG task-index exposure): VERIFIED exposure confound, causal role HYPOTHESIS.**
     Raw counters confirm 2,040 vs 3,360 routed batches (40% vs 70% of nominal; 30.5% vs
     59.9% of actual) and 204 vs 336 post-onset refreshes. Timing aligns with P3 advantage
     growth, but P0 30ep has the same onset and does not grow; R121 C28 was NULL and R333
     APG-off worsened accuracy. Falsification: a run with APG exposure equalized across
     protocols (without retuning) showing no change in the P0/P3 interaction, or showing
     P3 advantage still absent at equal exposure.
   - **H4 (feature vs prototype/readout): NOT_IDENTIFIABLE.** No matched-checkpoint
     LP/NMC/mean-covariance counterfactual is possible from existing artifacts for the
     exact R344/R351 control; R346 states have a different (pre-R352) canonical eval path,
     and R330 bundles are older source. Falsification requires a same-checkpoint LP/NMC
     counterfactual (not authorized here).
   - H3 (readout-only): disfavored; R352 closed the canonical readout-mismatch hypothesis,
     and the R330 raw-gate telemetry is not the canonical evaluator.

---

## 6. Ranked falsifiable hypotheses after R358

1. **H1 — boundary-local A-map granularity / support extrapolation (leading).** Supported
   descriptively: P3 per-boundary updates ~0.5–0.7× P0 at matched old-class count (R330 30ep,
   both arms, 3 seeds); total A steps matched; current-task fit residual ~0.1 vs old-Gaussian
   map displacement 0.3–1.0 (gap larger on P0). Not yet causal; needs state-instrumented
   30ep P0/P3 pair (or exact R344/R351 state capture) to link per-boundary metrics to
   subsequent stagewise deltas.
2. **H2 — APG fixed-index exposure (verified confound, secondary).** Actual routed batches
   and refreshes verified exactly; exposure is 1.65× larger on P3 (3,360 vs 2,040) and 70% vs
   40% nominal. Timing aligns with P3 advantage growth but P0 30ep counterexample and prior
   R121/R333 nulls prevent causal claim. No APG retuning proposed.
3. **H4 — feature vs readout/prototype decomposition (not identifiable).** Requires
   same-checkpoint LP/NMC/mean-covariance counterfactual; existing artifacts insufficient.
4. **Gaussian closure / scalar decay / ASP / RMAR:** closure already audited by R340 and
   not revived; C30/C31, ASP, RMAR remain closed.

---

## 7. Exact missing-artifact list

- No adapter, router, Gaussian, or backbone checkpoints for the exact R344 30ep CTRL
  (P0/P3 s0/1/2), R351 10ep CTRL, or R354 ON runs; no paired current-task feature tensors.
- No A-objective loss (`loss_cur`/pair/cycle), per-step gradient norms, or per-boundary
  adapter diagnostics in R344/R351 logs (only router `lebt` diagnostics and stdout epoch
  markers).
- No state snapshot for the exact R344 30ep control; R346 capsules are 10ep and pre-R352
  readout; R330 bundles are 30ep but older source (`e2e5ef5`).
- No 30ep probes-off rerun at exact `8cdc0575` (R357 control validity condition remains
  open for future verification).

---

## 8. Reproducibility / outputs

- Stage A: `analyze_boundary_dynamics.py` → `outputs/apg_transport_exposure.csv`,
  `stagewise_h6_minus_b0.csv`, `matched_old_class_count.csv`, `r358_offline_summary.json`.
- Stage B: `scripts/build_stageb_tables.py` → `outputs/stageb_summary.json`,
  `apg_task_counters.csv`, `lebt_task_diag.csv`, `apg_exposure_verification.csv`,
  `stageb_hashes.json` (32 original diag file SHA256s); compact raw extract
  `stageb_apg.json`.
- Stage C: `scripts/analyze_r346_boundary.py` → `r346_boundary_metrics.json`;
  `scripts/analyze_r330_boundary.py` → `r330_boundary_metrics.json` (all 168 bundle
  manifests verified against R340 MANIFEST; no model checkpoints copied).
- Stage D: `scripts/analyze_r358_integrated.py` → `r358_integrated.json`,
  `stagewise_mean_by_budget.csv`, `matched_amap_r346_10ep.csv`, `matched_amap_r330_30ep.csv`,
  `r330_age_trend.csv`, `r330_boundary_accuracy_link.csv`.
