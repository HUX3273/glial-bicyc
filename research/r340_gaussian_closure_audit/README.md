# R340 — Repeated Gaussian Closure and Transport Non-associativity Audit

Offline, read-only mechanism audit (no training, optimizer, backward pass, old-image replay, candidate, or new run).
Taskbook: Brain branch `brain/r338-h6-mathematical-reconstruction` @ `f3d94690` / PR #30 head `6aca9157`
(blob SHA256 `b1b42fbb...`). Executed on the 18 R330 runs (P0/P3 x B0-H6WEIGHT/C016/C017 x seeds 0/1/2),
270 task-boundary bundles, and a read-only inventory of the six C022 stage-30 directories.

## Headline result

- **Inputs:** 270/270 bundles, 3780/3780 files SHA256-verified; state chains exact; 18/18 run identities and
  canonical matrices verified; map reconstruction matches 120/120 archived R330 transport probes (<=1e-7);
  QMC 2048 one-hop parity ~1.05x (mean) / ~1.10x (covariance) of the N=10000 MC variability (all z<=3).
- **Level 1 (non-closure): SUPPORTED.** 21.8%–56.7% of hop-1 old classes exceed the birth-Gaussian design-null
  SW1 p99 (null 1%); hop-1 skewness > null p99 in all six protocol x arm cells.
- **Level 2 (accumulation): SUPPORTED.** 100% of hop>=2 rows exceed the identity-map floor for d_mu, cov_fro
  and bures_norm; divergence grows with hops in all 18 runs (rho 0.91–0.98).
- **Level C (readout divergence): SUPPORTED.** Under the exact stored Gaussian readout, the continuous cloud is
  read worse than the Gaussianized projected cloud in 99–100% of old classes at the final boundary; the margin
  gap grows with hops; continuous-statistics counterfactual readout changes little.
- **Level 3 (robust terminal-accuracy link): NOT SUPPORTED.** Raw task-level H6 cov_fro association is negative
  in both protocols (P0 weak ~-0.08..-0.09; P3 -0.23/-0.32) and the closure block adds terminal-accuracy
  R2 +0.166 (cluster p=7.7e-9) beyond R330 diagnostics, **but** conditional coefficients have mixed signs, B0 P3
  shows no negative task-level association, and paired P3 delta correlations are positive (closure reduction
  not associated with accuracy gain).
- **Final verdict:** `readout_divergence_without_robust_terminal_link` — suggestive, not validated. No new loss
  or correction is proposed by the Executor under R340.
- **C022:** six stage-30 directories exist but contain **no** task-boundary state snapshots (no tals bundle,
  task-local adapter, P_A/router, or pre/post Gaussian states); R340 cannot attribute C022's per-task margins
  to this mechanism, and no C022 replay was run.

## Directory guide

- `R340_REPORT.md` — full report, tables, decision-tree verdict, limitations, next steps.
- `report_numbers.json` — machine-readable numbers behind the report.
- `scripts/` — analysis scripts and 16 unit tests (`test_r340.py`; 16/16 OK on server).
- `manifest/` — input verification, verified file SHA256 list, missing-artifact table, C022 inventory,
  source/version manifest, input immutability check, output SHA256 manifest (all server outputs), full-moment
  manifest, and `repo_file_sha256_manifest.json` (files in this directory).
- `parity/` — map reconstruction parity vs archived R330 probes.
- `calibration/` — QMC design (npz/json), one-hop parity vs N=10000 MC variability, design-null and
  identity-floor tables, `QMC_CALIBRATION_REPORT.md`.
- `results/` — combined per-class/per-boundary closure + shape table (`closure_moments_shape.csv`), readout
  class metrics and boundary summary, per-run confusion npz and run summaries, `sweep_all_summary.json`.
  Full 64-d means / 64x64 covariances (`moments_full__*.npz`, 312 MB) and the per-run split CSVs remain
  archived on the server at
  `/data/hxz/fsccl74_h6_autoresearch/r340_gaussian_closure/outputs/results/` with SHA256 in
  `manifest/output_sha256_manifest.json` and `manifest/moments_full_manifest.json`.
- `analysis/` — class-level and task-level joins, canonical task accuracy, correlations, paired C016/C017-B0
  analyses, incremental regressions, cycle audit, confusion summaries, `verdict_inputs.json`.
- `figures/` — 7 PNG figures (Level A/B/C, final closure vs terminal accuracy, paired deltas, calibration,
  margin change vs terminal accuracy).
