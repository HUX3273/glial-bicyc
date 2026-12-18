#!/usr/bin/env python3
"""Generate outputs/R340_REPORT.md from report_numbers.json and analysis outputs."""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402


def fmt(x, nd=4):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{float(x):.{nd}f}"


def main():
    r = L.load_json(os.path.join(L.OUTPUTS, "report_numbers.json"))
    v = r["verdict_inputs"]
    inp = r["inputs"]
    cal = r["calibration"]
    bv = inp["bundle_verification"]
    mp = inp["map_parity"]
    c022 = inp["c022_inventory"]
    lines = []
    A = lines.append
    A("# R340 — Repeated Gaussian Closure and Transport Non-associativity Audit (Executor Report)")
    A("")
    A("**Track:** offline, read-only mechanism audit (`track=OFFLINE_AUDIT`; no training, no optimizer, "
      "no backward, no old-image replay, no candidate, no 10ep/30ep/200ep run).")
    A("")
    A("**Taskbook identity.** Brain branch `brain/r338-h6-mathematical-reconstruction` @ "
      "`f3d9469024e4cdfe49c5e5008740ee04054f5188`; PR #30 head `6aca91573f58fbef40d0d7cd1c3374b9ce9e1eba` "
      "(base executor HEAD `e2cb8be628b6aff47cf8944d5472a8768446ae50`); taskbook blob SHA256 "
      "`b1b42fbbbecdbc10d308513598a599ef6d2ab82cb6bd46dbe0043777056cf910`. Executor did not merge PR #30 and "
      "did not modify any Brain branch.")
    A("")
    A("**Inputs.** Only the 18 R330 runs (P0/P3 x B0-H6WEIGHT/C016/C017 x seeds 0/1/2), 270 task-boundary "
      "bundles (14 files each), and the existing R330/R331A evidence files; plus a read-only inventory of the "
      "six C022 stage-30 run directories. Source trees used for reconstruction: `repo_r330_v3` @ "
      "`e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e` (C016/C017 and instrumented B0) and official B0 @ "
      "`73c9717621cfdb9d47d2a07b74809b1c2156a046`; hashes in `manifest/source_version_manifest.json`.")
    A("")
    A("**Execution commit.** Deliverables committed on `executor/h6-autoresearch` on top of base `e2cb8be`; "
      "the commit SHA is recorded in the appended `research/ITERATION_LOG.md` entry.")
    A("")
    A("## 1. Input verification and integrity")
    A("")
    A(f"- R330 evidence manifest SHA256 `{inp['evidence_manifest_sha256']}`; all probe, script, "
      f"verification-file, local bundle-manifest and R331A manifest-level checks passed: "
      f"`evidence_all_ok={inp['evidence_all_ok']}`.")
    A(f"- Bundles: **{bv['n_bundles_ok']}/{bv['n_bundles_expected']} complete**, **{bv['n_files_ok']}/"
      f"{bv['n_files_checked']} files** matched manifest SHA256 and byte size; state chain "
      f"`stats_pre(k) == stats_post(k-1)` max diff **{bv['max_state_chain_diff']:.1e}** (all 252 k>=1 bundles); "
      f"row counts and wrapper semantics all ok (`all_rows_ok={bv['all_rows_ok']}`, "
      f"`all_wrapper_ok={bv['all_wrapper_ok']}`).")
    A(f"- Missing artifacts: only the 18 `task00/transport_adapter_state.pt` absent markers (by protocol: task 0 "
      f"has no adaptation/transport); see `manifest/missing_artifacts.csv`. No corrupt or missing bundle file.")
    A(f"- Run identities and canonical matrices: all 18 runs match manifest commit/source-manifest/run-config "
      f"hash (H6) or official commit `73c9717` (B0); raw `acc_tag` SHA256 matches every summary; canonical "
      f"recomputation matches summary A_last/A_inc/F_last exactly (`identity_all_ok={inp['identity_all_ok']}`).")
    A("- Provenance note: `fv_c017_30.txt` listed in the R330 manifest was absent from the committed "
      "`research/r330_evidence/verification/` directory (R331 handoff omission); its SHA256 matches the "
      "executor `work_gate0/fv_c017_30.txt` copy exactly (`b6fdc5f8...`) and was verified from that copy.")
    A(f"- C022 read-only inventory: **{c022['n_stage30_runs']} stage-30 run directories** (P0/P3 x 3 seeds) "
      "contain only JSON/log/diag artifacts; **no** tals bundle, task-local transport adapter, P_A/router, or "
      "pre/post Gaussian state snapshot exists. `any_complete_snapshot="
      f"{c022['any_complete_snapshot']}`. Therefore R340 cannot attribute C022's particular per-task margins "
      "to the closure mechanism; it tests the general H6/BiCyc mechanism on B0/C016/C017 only. No C022 replay "
      "was started.")
    A("")
    A("## 2. Exact source reconstruction, map parity and QMC calibration")
    A("")
    A("Reconstructed contract (verified against saved artifacts and archived R330 probes):")
    A("")
    A("- `A_g(z) = z + (MLP(z) - z) @ P_A` for routed H6 bundles (tasks >=5, `routed=true`, `P_A` from "
      "`router.pt`); `A_g(z) = MLP(z)` for B0 and H6 tasks <5 (`routed=false`, unwrapped official adapter). "
      "MLP = Linear(64,2048)-GELU-Linear(2048,64).")
    A("- State update: old class Gaussian `(mu, cov)` -> N=10000 samples via `_safe_mvn` -> `A_g` -> mean and "
      "unbiased `torch.cov` -> `shrink_cov(cov, 0.0)` (= `cov + 1e-8 I`), `adaptation_strategy=full` (no diag), "
      "no H6 covariance hook for C016/C017. `covs_raw` is stored separately and is **not** the sampling "
      "covariance (verified: new-class `covs - covs_raw = 1e-8 I` max diff 0.0; old-class `covs_raw` is not "
      "refreshed on the unwrapped official path).")
    A("- Readout: normalized features/means (all runs `normalize=true`), stored `covs_inverted = inv(norm_cov("
      "symmetrize(shrink_cov(covs, 3.0))))`; recomputation matches saved `covs_inverted` with max diff "
      "<=1e-6 across all 18 runs.")
    A(f"- **Map parity vs archived R330 probe JSON**: {mp['n_archived_transport_exact']}/"
      f"{mp['n_archived_transport_compared']} exact within 1e-7 (max |diff support error| = "
      f"{mp['max_abs_diff_support']:.2e}; mean/cov diagnostics max diff 0.0). {mp['n_unwrapped_bundles']} "
      f"unwrapped bundles (B0 + H6 tasks<5) had no archived transport block (B0 early-return / pre-onset skip); "
      f"their wrapper is verified by one-hop state parity below.")
    A("")
    A("**Particle design.** 2048 particles, d=64, scrambled Sobol-normal (seed 20261218), moment-matched to "
      f"exact zero mean and unbiased sample covariance I (Z SHA256 `{inp['design']['Z_sha256'][:16]}...`; "
      f"mean |max| {inp['design']['Z_mean_absmax']:.1e}, cov Frobenius dev {inp['design']['Z_cov_fro_dev']:.1e}). "
      f"Independent reference design Z_ref (seed+1, SHA256 `{inp['design']['Z_null_sha256'][:16]}...`) is used "
      "only for the design-null shape distribution and the moment-matched Gaussian reference cloud. 128 fixed "
      "unit-norm random projection directions (seed 20261219). Whitening makes the Gaussian projection "
      "idempotent on the design bank, so the identity-map moment floor is ~1e-7 instead of drifting.")
    A("")
    A("**One-hop QMC parity** (153 stratified run/class/hop pairs spanning early/middle/late births and both "
      "protocols; 8 repeats of N=10000 MC draws per pair):")
    A("")
    A("| QMC n | mean e_mu | p95 e_mu | mean e_cov | p95 e_cov | mean z_mu | mean z_cov | frac z<=3 (mu/cov) |")
    A("|---:|---:|---:|---:|---:|---:|---:|---:|")
    for n in ("512", "1024", "2048"):
        q = cal["summary"]["n_qmc"][n]
        A(f"| {n} | {q['e_mu_vs_saved_mean']:.5f} | {q['e_mu_vs_saved_p95']:.5f} | "
          f"{q['e_cov_vs_saved_mean']:.5f} | {q['e_cov_vs_saved_p95']:.5f} | {q['z_mu_mean']:.3f} | "
          f"{q['z_cov_mean']:.3f} | {q['frac_z_mu_le_3']:.2f} / {q['frac_z_cov_le_3']:.2f} |")
    A("")
    A(f"MC variability scale (N=10000): e_mu {cal['summary']['mc_scale_mu_mean']:.5f}, e_cov "
      f"{cal['summary']['mc_scale_cov_mean']:.5f}; saved post-transport state vs MC-repeat mean z = "
      f"{cal['summary']['saved_vs_mcmean_z_mu_mean']:.3f} (mu) / {cal['summary']['saved_vs_mcmean_z_cov_mean']:.3f} "
      f"(cov). QMC 2048 parity error is ~1.05x / ~1.10x the N=10000 MC variability; all z<=3; covariance parity "
      f"improves monotonically 512->2048; pre-chain diff 0.0; birth cov processing diff 0.0; zero Cholesky "
      f"jitter/fallback. Full detail: `calibration/QMC_CALIBRATION_REPORT.md`.")
    A("")
    A("**Design null and identity floor.** Birth-Gaussian design-null (independent reference design, 1800 "
      f"classes): SW1_norm p50 {cal['design_null']['sw1_norm_p50']:.5f}, p95 {cal['design_null']['sw1_norm_p95']:.5f}, "
      f"p99 {cal['design_null']['sw1_norm_p99']:.5f}; skew_dim_absmean mean "
      f"{cal['design_null']['skew_dim_absmean_mean']:.5f} (p99 {v['null_skew_p99']:.5f}); kurt_dim_absmean mean "
      f"{cal['design_null']['kurt_dim_absmean_mean']:.5f} (p99 {v['null_kurt_p99']:.5f}). Identity-map two-path "
      "floor across hops: d_mu <=2.3e-7, cov_fro <=1.5e-6, bures_norm <=4.2e-6 (float32 rounding), SW1_norm "
      "stays at the design baseline ~0.0244. Floor thresholds for hop>=2: d_mu "
      f"{v['floor_thresholds_hop2plus']['d_mu']:.2e}, cov_fro {v['floor_thresholds_hop2plus']['cov_fro']:.2e}, "
      f"bures_norm {v['floor_thresholds_hop2plus']['bures_norm']:.2e}.")
    A("")
    A("## 3. Results — 18 run cells")
    A("")
    A("All 18 runs completed: 12,600 old-class/class-boundary rows (4,050 P0 + 8,550 P3), 57,060 readout "
      "class rows, 1,008 boundary-summary rows. Per-run files: `results/closure_moments_shape__<label>.csv`, "
      "`results/readout_class_metrics__<label>.csv`, `results/readout_boundary_summary__<label>.csv`, "
      "`results/confusion__<label>.npz`, `results/moments_full__<label>.npz` (full 64-d means and 64x64 "
      "covariances, archived server-side; SHA256 in `manifest/moments_full_manifest.json`), and "
      "`results/run_summary__<label>.json`.")
    A("")
    A("### 3.1 Level A — single-pushforward non-Gaussianity (continuous cloud after A_g vs moment-matched Gaussian)")
    A("")
    A("| protocol | arm | hop-1 SW1 median | hop-1 frac > null p99 | hop-1 skew | hop-1 kurt | max-hop SW1 median | max-hop frac > null p99 |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for row in r["level_a"]["cell"]:
        A(f"| {row['protocol']} | {row['arm']} | {row['hop1_sw1_median_mean']:.4f} | "
          f"{row['hop1_frac_gt_null99_mean']:.3f} (+-{row['hop1_frac_gt_null99_sd']:.3f}) | "
          f"{row['hop1_skew_mean']:.4f} | {row['hop1_kurt_mean']:.4f} | {row['maxhop_sw1_median_mean']:.4f} | "
          f"{row['maxhop_frac_gt_null99_mean']:.3f} |")
    A("")
    A(f"**Level A verdict: {'SUPPORTED' if r['level_a']['supported'] else 'not supported'}.** In every "
      f"protocol x arm cell, {min(row['hop1_frac_gt_null99_mean'] for row in r['level_a']['cell']):.1%}–"
      f"{max(row['hop1_frac_gt_null99_mean'] for row in r['level_a']['cell']):.1%} of hop-1 old classes exceed "
      "the birth-Gaussian design-null p99 (null expected rate 1%; 22x–57x enrichment), and hop-1 mean "
      "skewness exceeds the null p99 in all six cells. (A heuristic 25% threshold is met in 5/6 cells; "
      "C017/P3 is 21.8%.) Non-Gaussianity is clearly present already after a single A pushforward, and "
      "increases with hops.")
    A("")
    A("### 3.2 Level B — cumulative closure-induced moment divergence (continuous vs projected path)")
    A("")
    A("| protocol | arm | hop>=2 frac cov>floor | frac bures>floor | frac d_mu>floor | hop>=2 median cov_fro | median bures_norm | median d_mu |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for row in r["level_b"]["cell"]:
        A(f"| {row['protocol']} | {row['arm']} | {row['frac_cov_gt_floor']:.3f} | "
          f"{row['frac_bures_gt_floor']:.3f} | {row['frac_dmu_gt_floor']:.3f} | {row['cov_fro_median']:.4f} | "
          f"{row['bures_norm_median']:.4f} | {row['d_mu_median']:.4f} |")
    A("")
    A("At hop 1 the two paths share the same particles and have identical moments by construction (d_mu = 0, "
      "cov_fro = 0 in float32); divergence starts at hop 2 and grows with transport depth. Per-run Spearman "
      "rho(metric, hops) is 0.93–0.98 for cov_fro and 0.91–0.98 for bures_norm across all 18 runs. At the "
      "final boundary, 100% of hop>=2 classes exceed the identity floor (the 8/9 and 18/19 fractions in "
      "`level_b_final_by_cell.csv` are only because hop-1 classes are structurally 0). Median final-boundary "
      "cov_fro: B0 0.053 (P0) / 0.105 (P3); C016 0.055 / 0.054; C017 0.045 / 0.048 (floor ~1.5e-7).")
    A("")
    A(f"**Level B verdict: {'SUPPORTED' if r['level_b']['supported'] else 'not supported'}.** Repeated Gaussian "
      "closure produces a large, monotone-in-hops moment divergence beyond the calibrated design/MC floor. "
      "Notably, the unwrapped B0 adapter accumulates more covariance divergence than the routed H6 arms, "
      "especially on P3 (median max-hop cov_fro B0 0.23–0.27 vs C016 0.13–0.16 vs C017 0.11–0.13).")
    A("")
    A("### 3.3 Level C — exact Gaussian-readout impact (synthetic feature-space diagnostics)")
    A("")
    A("At the final boundary, old-class particle banks used as diagnostic queries under the **actual stored "
      "readout** (normalize -> saved `covs_inverted`) and under the **counterfactual continuous-statistics "
      "readout** (class means/covs computed from continuous-path particles, same official covariance "
      "processing/normalization). These are synthetic feature-space outcomes, **not** official validation "
      "accuracy and not substitutes for A_last/A_inc/F_last.")
    A("")
    A("| protocol | arm | hit cont | hit proj | hit diff (cont-proj) | margin cont | margin proj | margin diff | frac old classes margin(cont)<margin(proj) |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in r["level_c"]["final_cell"]:
        A(f"| {row['protocol']} | {row['arm']} | {row['mean_hit_cont_actual']:.4f} | "
          f"{row['mean_hit_proj_actual']:.4f} | {row['mean_hit_diff_cont_minus_proj']:.4f} | "
          f"{row['mean_margin_cont_actual']:.4f} | {row['mean_margin_proj_actual']:.4f} | "
          f"{row['mean_margin_diff_cont_minus_proj']:.4f} | "
          f"{row['frac_old_class_margin_cont_lt_proj']:.3f} |")
    A("")
    A("| protocol | arm | mean margin(cont)-margin(proj), hop 1 | hop 2 | max hop | cf-readout margin shift (cont, max hop) |")
    A("|---|---|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for arm in ("B0-H6WEIGHT", "C016", "C017"):
            sub = [x for x in r["level_c"]["by_hop"] if x["protocol"] == proto and x["arm"] == arm]
            if not sub:
                continue
            h1 = [x for x in sub if x["hops"] == 1][0]
            h2 = [x for x in sub if x["hops"] == 2][0]
            hm = max(sub, key=lambda x: x["hops"])
            A(f"| {proto} | {arm} | {h1['mean_margin_diff']:.4f} | {h2['mean_margin_diff']:.4f} | "
              f"{hm['mean_margin_diff']:.4f} | {hm['mean_cf_effect_cont']:.4f} |")
    A("")
    A("Under the actual stored readout, the continuous (un-projected) cloud is read systematically worse than "
      "the Gaussianized projected cloud: margin(cont)-margin(proj) is negative in 99–100% of old classes at "
      "the final boundary and grows roughly linearly with hops (e.g., P0 C016 -0.002 at hop 1 -> -0.022 at "
      "hop 9; P3 C017 -0.004 -> -0.041). Using continuous-particle statistics for the readout "
      "(`counterfactual_cont`) changes the continuous-query margin only slightly (+0.0008 to +0.0047), far "
      "smaller than the cont-vs-proj gap, so the divergence is a query-cloud geometry effect rather than a "
      "readout-parameter mismatch. Class-wise confusion top pairs are in "
      "`analysis/confusion_final_top_confusions.csv`; full aggregated final-boundary confusion matrices in "
      "`analysis/confusion_final_aggregated.npz`.")
    A("")
    A(f"**Level C (readout divergence) verdict: {'SUPPORTED' if r['level_c']['readout_divergence'] else 'not supported'}.** "
      "The exact Gaussian readout prefers the Gaussianized (projected) class cloud over the true continuous "
      "pushforward cloud, and the gap accumulates with transport depth.")
    A("")
    A("### 3.4 Link to observed task-level forgetting (Level 3)")
    A("")
    A("**Remaining-hops vs terminal accuracy (R330 arms).** In these 18 runs, terminal accuracy has only a "
      "weak relation to remaining hops: Spearman per run ranges -0.34 to +0.12 (Pearson -0.22 to +0.27), "
      "unlike the C022 R337 pattern (r=-0.951/-0.882). R330 therefore does not exhibit the C022 hop-accuracy "
      "gradient; C022's exact state snapshots are absent, so R340 cannot test that pattern directly.")
    A("")
    A("**Closure discrepancy vs terminal accuracy (final boundary, old tasks).** Task-level Spearman "
      "rho(task-mean cov_fro, terminal accuracy):")
    A("")
    A("| protocol | arm | cov_fro rho (mean over seeds) | seeds negative | bures rho | seeds negative | d_mu rho | seeds negative | partial rho ctrl hops |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for proto in ("P0", "P3"):
        for arm in ("B0-H6WEIGHT", "C016", "C017"):
            rows = [x for x in r["performance"]["task_level_corr_cell"]
                    if x["protocol"] == proto and x["arm"] == arm]
            d = {x["metric"]: x for x in rows}
            A(f"| {proto} | {arm} | {d['cov_fro']['rho_mean']:.3f} (+-{d['cov_fro']['rho_sd']:.3f}) | "
              f"{d['cov_fro']['n_neg_seeds']}/3 | {d['bures_norm']['rho_mean']:.3f} | "
              f"{d['bures_norm']['n_neg_seeds']}/3 | {d['d_mu']['rho_mean']:.3f} | "
              f"{d['d_mu']['n_neg_seeds']}/3 | {d['cov_fro']['partial_rho_mean']:.3f} |")
    A("")
    A("Class-level (all old classes, 300-bootstrap CI in `closure_vs_terminal_accuracy_class_level.csv`) is "
      "consistent in sign but smaller in P0: C016 P0 cov_fro -0.085 (3/3 seeds negative), C017 P0 -0.068 "
      "(3/3), P3 C016 -0.237 (3/3), P3 C017 -0.336 (3/3), B0 P0 -0.083, B0 P3 -0.010. Margin change "
      "`margin(cont)-margin(proj)` correlates positively with terminal accuracy across old classes in P0/P3 "
      "(class-level rho +0.10 to +0.43), i.e., classes whose margin is more damaged by the continuous cloud "
      "have lower terminal accuracy — consistent with the readout divergence being performance-relevant, but "
      "this is still a within-run association, not a causal test.")
    A("")
    A("**Paired C016-B0 / C017-B0 (terminal accuracy and closure diagnostics, per task/seed).** Canonical "
      "metrics: P0 C016 -0.297 A_last (0/3 pos) / P3 +0.743 (3/3); C017 P0 -1.567 / P3 -2.080 (0/3); "
      "F_last worsens for C017 (+1.797 P0 / +2.710 P3). Paired task-level closure deltas:")
    A("")
    A("| protocol | comparison | mean delta terminal acc (pp) | delta cov_fro | delta bures | delta d_mu | corr(delta acc, delta cov_fro) per seed |")
    A("|---|---|---:|---:|---:|---:|---|")
    for row in r["performance"]["paired_summary"]:
        A(f"| {row['protocol']} | {row['comparison']} | {row['delta_terminal_acc_mean']:.3f} | "
          f"{row['delta_cov_fro_mean']:.4f} | {row['delta_bures_norm_mean']:.4f} | {row['delta_d_mu_mean']:.4f} | "
          f"{[round(x,2) for x in row['corr_delta_acc_vs_delta_cov_fro_per_seed']]} |")
    A("")
    A("In P3 both candidates reduce closure divergence relative to B0, but the across-task correlation between "
      "delta-accuracy and delta-cov_fro is **positive** (+0.40..+0.52 for C016, +0.67..+0.75 for C017): tasks "
      "where the candidate reduced closure divergence more did **not** gain more terminal accuracy (if anything "
      "the opposite). This is opposite to the naive causal expectation and prevents claiming a robust "
      "performance link.")
    A("")
    A("**Incremental information beyond the existing R330 A-support / Gaussian-mean / Gaussian-covariance "
      "diagnostics** (cluster-robust OLS by run):")
    A("")
    inc = r["performance"]["incremental_beyond_r330"]
    A("| dataset | outcome | n rows / clusters | R2 base (R330+controls) | R2 +closure | delta R2 | Wald F (closure block) | cluster p |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for key, label, outcome in [
        ("h6_task_boundary", "H6 task-boundary k>=5 (C016,C017)", "accuracy at boundary k"),
        ("h6_boundary", "H6 boundary-level k>=5", "mean old-task accuracy"),
        ("all_boundary_supplementary", "all arms boundary-level k>=5 (B0 R330 recomputed)", "mean old-task accuracy"),
        ("h6_terminal_accuracy", "H6 task-level final boundary", "terminal accuracy"),
        ("all_terminal_accuracy_supplementary", "all arms final boundary (B0 R330 recomputed)", "terminal accuracy"),
    ]:
        x = inc[key]
        A(f"| {label} | {outcome} | {x['n_rows']} / {x['n_clusters']} | {x['model0_r2']:.3f} | {x['model1_r2']:.3f} | "
          f"{x['delta_r2']:+.3f} | {x['wald_F_closure_block']:.2f} | {x['wald_p_closure_block']:.2e} |")
    A("")
    A("The closure block adds substantial and statistically significant explained variance beyond the R330 "
      "diagnostics (terminal-accuracy delta R2 +0.166, p=7.7e-9 in H6; +0.089, p=6.3e-4 including B0). "
      "However, conditional coefficients have **mixed signs** (terminal regression: bures_norm -490 +-278, "
      "cov_fro -126 +-189, d_mu +3696 +-1326, sw1_norm +1821 +-709; R330 diagnostics also have large "
      "conditional coefficients because of collinearity), so this is predictive information from a collinear "
      "block, not a clean directional mechanism. Raw pooled Spearman with terminal accuracy is negative for "
      "all closure metrics (-0.18 to -0.27) and also for R330 support/mean diagnostics (-0.39/-0.41).")
    A("")
    A("**Secondary D∘A cycle audit.** On the projected input support, `||D_g(A_g(z))-z||^2/||z||^2` is "
      "available for every hop; it decreases with hops and is strongly negatively correlated with closure "
      "divergence (rho(cycle, cov_fro) -0.51..-0.96 per cell). Adding it to the final-boundary task-level "
      "regression after closure metrics gives delta R2 +0.024 (cluster Wald p=0.0038), with negative partial "
      "rho(cycle, terminal acc | closure) in all six cells (-0.30..-0.65). It therefore carries additional "
      "statistical information, but with opposite sign to closure and strong collinearity; it remains a "
      "secondary diagnostic, not a primary hypothesis and not an optimization target.")
    A("")
    A("## 4. Decision-tree verdict")
    A("")
    A(f"- Level 1 (non-closure): **{'supported' if v['level_a_supported'] else 'not supported'}** — hop-1 SW1 "
      f"exceeds null p99 in {min(x['hop1_frac_gt_null99_mean'] for x in r['level_a']['cell']):.1%}–"
      f"{max(x['hop1_frac_gt_null99_mean'] for x in r['level_a']['cell']):.1%} of old classes in all cells "
      f"(null 1%), skewness > null p99 in all cells.")
    A(f"- Level 2 (accumulation): **{'supported' if v['level_b_supported'] else 'not supported'}** — 100% of "
      "hop>=2 rows exceed the identity-map floor for d_mu, cov_fro and bures_norm; divergence grows with "
      "hops in all 18 runs (rho 0.91–0.98).")
    A(f"- Level C (readout divergence): **{'supported' if v['readout_divergence'] else 'not supported'}** — "
      "continuous clouds are read worse than Gaussianized clouds by the exact Gaussian readout in 99–100% of "
      "old classes; gap grows with hops; counterfactual continuous-statistics readout changes little.")
    A(f"- Level 3 (robust performance relevance): **{'supported' if v['level3_supported'] else 'not supported'}**. "
      "Components: raw H6 task-level cov_fro direction negative in all four protocol x arm cells (3/3 seeds) and "
      "magnitude >=0.3 in P3 C017; terminal-accuracy incremental R2 significant; **but** (i) P0 magnitude is "
      "weak (~-0.08..-0.09), (ii) B0 P3 shows no negative task-level association despite the largest closure "
      "divergence, (iii) conditional regression coefficients have mixed signs (d_mu/sw1 positive), and "
      "(iv) paired P3 delta correlations are positive (closure reduction not associated with accuracy gain).")
    A("")
    A(f"**Final R340 verdict: `{v['interpretation_branch']}`.** The repeated-Gaussian-closure defect is real "
      "and large at the distribution/moment level and it degrades the exact Gaussian readout of old-class "
      "clouds; however, a robust link from this defect to actual old-task terminal accuracy is **not** "
      "established (weak in P0, opposite-direction paired effect in P3, no B0 P3 association, mixed-sign "
      "conditional regression). Per the taskbook decision tree this is **suggestive, not validated**; no "
      "new loss or correction is proposed by the Executor under R340. In addition, C022 state snapshots are "
      "absent, so R340 tests the general H6/BiCyc mechanism on B0/C016/C017 and cannot attribute C022's "
      "per-task margins to it.")
    A("")
    A("## 5. Limitations")
    A("")
    A("- **Frozen-map open-loop scope.** Both paths replay the saved A_g,k / P_A,k sequence; the continuous "
      "path does not recompute later LEBT masks, backbones or adapters from counterfactual moments. This "
      "isolates the direct repeated-projection effect under the observed map sequence, not a retrained "
      "closed-loop counterfactual.")
    A("- **Gaussian surrogate, not raw images.** The particle banks are deterministic pushforwards of the "
      "stored Gaussian surrogate, not the true raw-data old-class distribution; no old images were used "
      "for analysis or replay.")
    A("- **Finite QMC design.** 2048 particles; one-hop parity is ~1.05x (mean) and ~1.10x (covariance) of "
      "the original N=10000 MC variability, all z<=3. Hop-1 continuous and projected paths share the same "
      "particles, so their hop-1 moment difference is exactly 0 by construction; the causal divergence is "
      "from hop 2 onward. Identity-map floor is ~1e-6 or below for moments.")
    A("- **Readout diagnostics are synthetic feature-space outcomes**, not official validation accuracy and "
      "not a substitute for A_last/A_inc/F_last; they use class-balanced particle banks, not test images.")
    A("- **Statistical dependence.** Classes within a stream/task are dependent and task order is a "
      "confounder; per-run correlations, seed-level means and class-wise bootstrap intervals are reported, "
      "not pooled independent-sample p-values. The cluster-robust regression has only 12/18 clusters and "
      "collinear closure features; its delta R2 is predictive, not causal.")
    A("- **R330 diagnostics for B0** were recomputed with the exact R330 probe definition (the archived B0 "
      "probes omitted the transport block by code path); H6 tasks>=5 use the archived probe values verified "
      "to 1e-7 against recomputation.")
    A("- **C022**: no task-boundary state snapshots exist; no C022 replay was run.")
    A("")
    A("## 6. Next steps (for Brain; no new candidate or loss proposed under R340)")
    A("")
    A("1. **Brain mechanism-level decision.** Decide whether the readout-divergence evidence (Levels A/B/C) "
      "justifies a narrower follow-up. If yes, the natural next diagnostic is a closed-loop / retrained "
      "counterfactual (or a Gaussian-state correction test) that checks whether the readout-geometry damage "
      "actually changes terminal accuracy, with a pre-registered falsifier; this requires Brain authorization "
      "beyond R340's offline scope.")
    A("2. **Do not attribute C022's hop pattern from R330.** C022 snapshots are absent and the R330 arms do "
      "not show C022's hop-accuracy gradient. If C022-specific attribution matters, a future authorized "
      "instrumented replay would be required (not started here).")
    A("3. **Protocol sync remains pending** (80% per-task coverage gate exists on the Brain branch, not on "
      "the Executor branch); R340 did not touch protocols, registries, source algorithms or Brain branches.")
    A("")
    A("## 7. Deliverable index")
    A("")
    A("- `manifest/input_verification.json`, `bundle_verification.json`, `verified_input_sha256.csv`, "
      "`missing_artifacts.csv`, `c022_inventory.json`, `source_version_manifest.json`, "
      "`output_sha256_manifest.json`, `moments_full_manifest.json`")
    A("- `parity/map_parity.csv`, `parity/map_parity_summary.json`")
    A("- `calibration/qmc_design.json`, `qmc_design.npz`, `qmc_calibration.csv`, "
      "`qmc_calibration_summary.json`, `design_null_birth.csv`, `design_null_summary.json`, "
      "`design_floor_identity.csv`, `design_floor_summary.json`, `QMC_CALIBRATION_REPORT.md`")
    A("- `results/closure_moments_shape.csv`, `readout_class_metrics.csv`, `readout_boundary_summary.csv`, "
      "`sweep_all_summary.json`, per-run CSVs/JSON/npz (`confusion__*.npz`, `moments_full__*.npz` server-only)")
    A("- `analysis/class_level_analysis.csv`, `task_level_analysis.csv`, `canonical_*.csv`, "
      "`closure_vs_*.csv`, `level_*.csv`, `paired_cand_vs_b0*.csv`, `cycle_vs_closure_accuracy.csv`, "
      "`confusion_final_*.{npz,csv}`, `boundary_level_analysis.csv`, `verdict_inputs.json`")
    A("- `figures/fig1..fig7*.png`; `report_numbers.json`")
    A("")
    A("All analysis scripts and 16 unit tests are in `research/r340_gaussian_closure_audit/scripts/` "
      "(16/16 tests OK on the server; offline, no training).")
    out = os.path.join(L.OUTPUTS, "R340_REPORT.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("wrote", out, len(lines), "lines")


if __name__ == "__main__":
    main()
