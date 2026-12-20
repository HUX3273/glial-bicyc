# R359 — RAPG Old/New Competition Geometry Diagnostic

**Status:** `COMPLETE`. Four authorized 30ep seed0 runs with boundary state capture;
offline competition/geometry analysis only. No algorithm math change, no tuning, no 200ep,
no new candidate. **Primary verdict: Result E** — competition geometry changes exist and are
mean-dominated, but they do **not** consistently explain the P0/P3 accuracy interaction.
A mean-transport sub-result (Result A-like) is supported locally on homologous boundaries and
on P3, but is contradicted on P0.

---

## 1. Historical asset audit and decision to补跑

- R358 S8 run dirs (4 cells) contain accuracies, logs, APG/LEBT/PGQ telemetry and RAPG
  probe telemetry, but **no backbone checkpoints, no pre/post Gaussian states, no precision
  matrices, no Ca state, no validation features** (`models/` empty; `save_models=false`).
  Therefore R359 boundary competition cannot be rebuilt offline from R358 assets.
- ECAF-R audit: no run or artifact in `research/` or server `runs/` exposes equivalent
  per-boundary old/new competition metrics. R331A exact reprobe reports gradient/overlap/chi
  diagnostics, not Mahalanobis/Ca-gated old-new competition gaps or absorption rates; it is
  **not** mapped to this task.
- Decision: **补跑 the four authorized cells** with a default-off state-capture overlay
  (`GLIA_R359_STATE_DIR`). No other run was started.

**Overlay identity and preservation.** Base algorithm `8cdc0575`; R358 telemetry overlay
`6efdc24e`; R359 state overlay commits: `b34c7a8` (initial capture), `a19bb9f` (post-state
moved to eval), `bd38831` (avoid RNG-consuming `val_loader` iteration), `aab7719` (fused APG
eval hook for LEBT boundaries). All are default-off and read-only.
Aborted attempts preserved: attempt 1 (covs_inverted None at create hook), attempt 2
(val_loader iteration consumed global RNG → identity mismatch), attempt 3 (post_state missing
on LEBT boundaries). Final attempt 4 produced complete states and **bit-identical accuracy
hashes** to R358 references.

---

## 2. Final run identity

| Run | Protocol | RAPG | GPU | rc | elapsed | `acc_tag` (12) | A_last | A_inc | F_last |
|---|---|---|---:|---:|---:|---|---:|---:|---:|
| D-P0-ON | P0 | ON | 1 | 0 | 2009s | `dfb9ba86fb43` | 34.23 | 47.047 | 9.56 |
| D-P0-OFF | P0 | OFF | 2 | 0 | 1681s | `f608ddd9a15a` | 34.44 | 47.034 | 9.09 |
| D-P3-ON | P3 | ON | 3 | 0 | 3150s | `5768ca389a60` | 22.10 | 35.411 | 9.37 |
| D-P3-OFF | P3 | OFF | 4 | 0 | 3246s | `3baf28d989dc` | 22.13 | 35.476 | 10.00 |

ON hashes match R354/R358 reference runs; OFF hashes match R344 controls. State capture did
not change training. Per-boundary state dirs: 10 per P0 run (task00–task09) and 20 per P3 run
(task00–task19), each with backbone checkpoint/hash, pre/mid/post Gaussian states, validation
features, precision, Ca state and readout config.

---

## 3. Backbone homology and allowed cross-counterfactuals

`boundary_backbone_hashes.csv` records ON/OFF backbone SHA256 per boundary. **ON and OFF
backbones are bit-identical for 0-based boundaries 1–5 in both protocols and diverge from
boundary 6 onward** (coinciding with LEBT/APG activation). Validation features also match on
those boundaries.

- Full 2×2 cross-counterfactual (`ON_ON`, `OFF_OFF`, `ON_OFF`, `OFF_ON`) computed only on
  boundaries 1–5 (P0: 150 old-class rows; P3: 75 rows).
- Boundaries 6+ use **group-internal** pre/post transport displacement only; no cross-protocol
  or cross-arm statistic拼接 was performed.

**Cross-counterfactual result (same coordinate system, fixed queries, mean over old-class rows):**

| protocol | ON_ON | OFF_OFF | ON_OFF | OFF_ON | total ON−OFF | mean effect | covariance effect | interaction |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P0 | 461.56 | 466.39 | 462.44 | 466.49 | −4.83 | **−3.95** | +0.09 | −0.98 |
| P3 | 493.99 | 499.35 | 494.81 | 500.97 | −5.36 | **−4.54** | +1.62 | −2.44 |

Mean replacement dominates; covariance/precision replacement is small or mildly opposite.
This is a mechanism decomposition, not a deployed classifier score.

---

## 4. Readout branch and three-layer competition

Readout config from saved states: `GLIA_EVAL_HYBRID_EARLY_TASKS=0`, `GLIA_ASG_PROT=0.08`,
and **all `class_ca_states` are zero** in every boundary. Therefore:
- Pre-LEBT early-hybrid group **does not exist** (hybrid disabled); all old classes use the
  raw-feature Ca-gated Mahalanobis branch.
- `ca_protect_gate` returns a constant 1 (span=0), so Ca-gated score = raw Mahalanobis
  distance and final readout score = raw distance. The three layers are numerically
  identical in this configuration; this was computed from source, not assumed.

Sign convention: Δ = min_old(score) − min_new(score), so **Δ>0 means new classes win** and
Δ<0 means old classes are more competitive. ON−OFF Δ<0 means RAPG increases old relative
competitiveness.

**Post-onset (task≥6) means:**

| protocol | arm | Δ raw/final | old wins raw | final prediction old |
|---|---|---:|---:|---:|
| P0 | ON | +4.53 | 0.503 | 0.503 |
| P0 | OFF | +6.17 | 0.493 | 0.493 |
| P3 | ON | −47.39 | 0.625 | 0.625 |
| P3 | OFF | −39.73 | 0.608 | 0.608 |

P3's absolute Δ is much smaller because 95 old classes compete against 5 new classes; per
taskbook §7 it must not be compared directly with P0. Paired ON−OFF Δ is negative on **every**
boundary: P0 mean −1.49 pp, P3 mean −6.41 pp (large absolute value from many old classes).
Old-class absorption on true new-class samples rises modestly: P0 +1.0 pp (0.493→0.503),
P3 +1.6 pp (0.608→0.625). Per-class old absorption is ~0.8–1.4% per class (many classes
share absences). Thus RAPG increases old-class competitiveness and slightly increases new
sample absorption, but the prediction-level change is small.

---

## 5. Mean/covariance transport and covariance spectrum (group-internal, task≥6)

| protocol/arm | mean displacement | rel. mean disp | cov rel. change | cov trace | eff. rank | condition | precision eig min |
|---|---:|---:|---:|---:|---:|---:|---:|
| P0 ON | 14.47 | 0.891 | 0.282 | 436.4 | 28.6 | 2587 | 0.389 |
| P0 OFF | 15.34 | 0.917 | 0.295 | 463.2 | 28.3 | 2726 | 0.384 |
| P3 ON | 9.64 | 0.442 | 0.216 | 1040.5 | 20.1 | 4504 | 0.355 |
| P3 OFF | 9.69 | 0.441 | 0.216 | 1031.8 | 19.9 | 4588 | 0.351 |

ON transported means move slightly less than OFF on P0 (14.47 vs 15.34) and essentially
equally on P3; covariance distortion is similar ON/OFF. Precision matrices are numerically
stable (min eigenvalue ~0.35–0.39). No evidence that ON makes old Gaussian covariance more
isotropic or better conditioned in a way that tracks performance.

---

## 6. Link to canonical accuracy and pre-registered verdict

Canonical ON−OFF: P0 A_last −0.21, A_inc +0.013, F_last +0.47 (worse); P3 A_last −0.03,
A_inc −0.065, F_last −0.63 (better). New-task diagonal mean: P0 **+0.344** (ON better),
P3 **−0.821** (ON worse). Spearman correlation between paired ON−OFF Δ(competition) and
new-task accuracy delta: P3 **+0.686** (more negative Δ → worse new acquisition, consistent
with old-class encroachment); P0 **−0.447** (inconsistent: Δ more negative while new-task
accuracy improves).

**Pre-registered branch裁决: Result E (primary).** Geometry changes exist and mean transport
dominates the homologous cross-counterfactual, but the direction does not track accuracy
consistently across protocols: P0 contradicts the proposed chain, P3 supports it locally.
Therefore the claim "RAPG's old-class decision-domain encroachment explains the P0/P3
performance difference" is **not established**. A Result-A-like sub-claim is supported only
for (i) mean-dominant decomposition on homologous boundaries and (ii) P3 new-task acquisition;
it is not sufficient for a global verdict. Results B/C/D are not selected: B is contradicted
by cross decomposition, C is inapplicable (no hybrid branch), D is too strong because a real
competition shift was measured.

Next research must not stack more mean/covariance explanations without resolving P0's
opposite accuracy sign; possible directions are probe information content or A-map
train/deploy support mismatch (R358 H1/H3 unresolved), subject to Brain decision.

---

## 7. Deliverables

`research/r359_geometry/`:
- `R359_GEOMETRY_REPORT.md`, `identity_manifest.json`, `boundary_backbone_hashes.csv`,
  `boundary_class_statistics.csv`, `new_old_competition.csv`, `pre_post_lebt_competition.csv`,
  `mean_covariance_decomposition.csv`, `covariance_spectrum.csv`, `per_class_absorption.csv`,
  `canonical_metrics.csv`.
- Scripts: `launch_r359.py`, `analyze_r359.py`, `build_r359_manifest.py`.
- Original per-boundary state files preserved on server at
  `/data/hxz/fsccl74_h6_autoresearch/r359_runs/<tag>/state/taskXX/` (backbone.pt,
  pre/mid/post_state.pt, val_features.pt, pre_meta.json); aborted attempts preserved as
  documented in §1.

**Stop boundary:** no algorithm modification, no 200ep, no candidate proposed; return to Brain.
