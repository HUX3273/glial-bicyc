# C118 — CSWR research evidence

## Startup Read Manifest (actual reads this round)

| item | location / ref | version / blob | category | complete? |
|---|---|---|---|---|
| task + claim JSON | `session_agent.py list` / `claim --task-id evolve_C117_01_d74004b2` | created 2026-12-29T12:52:35Z; generation 1; candidates `[C117,C118]`; base `9d4ac14ece884f642771785a7a7ad73f0dbcfb71` | constraint | yes |
| live gate contract | claim JSON `task.gates` and `task.output_schema` (10ep/30ep v4_dual_channel, 200ep seeds [0,1]; coverage P0>=8/10 P3>=16/20) | 2026-12-29T12:52:35Z | constraint | yes |
| C115/C116 failure context | claim JSON `task.postmortem` (`stage10_failed: INFRA_RETRYING`, `failure_observation_source=controller_gate_metrics_only`) | C115 `96a8e502f3e1`, C116 `a2bf6297db95` | raw evidence pointer | yes |
| RESEARCH_CONSTITUTION.md | snapshot `ms_3ac4df9b38f42a64` | sha256 715c7a9b… | constraint | yes |
| H6_CURRENT_ARCHITECTURE.md | snapshot | sha256 297c93af… | source nav | yes |
| RESEARCH_KNOWLEDGE.md + frontier | snapshot | sha256 4aa86fb9…; frontier 2526df6b…; `stale=false` | history hypotheses | yes |
| CANDIDATE_HISTORY.md | snapshot | sha256 64d67861… | history index | yes |
| candidate_history.json | snapshot | recent entries incl. C115/C116 metadata | history | partial (recent entries) |
| mechanism_fingerprints.json | snapshot | 118 entries; queries for covariate|density ratio|importance weight, support/weight/proximity, boundary-refit/objective/metric, plus entries C001–C004, C042, C044, C057, C058, C069, C070, C073, C084, C090, C105, C106, C112, C115, C116 | history hypotheses | selective (script queries) |
| directions/A_A_MAP.md, directions/LONG_HORIZON_BRIEF.md | snapshot | 1892 B / 1282 B | historical hints (binding:false) | yes |
| knowledge_archive C074/C015/C020/C025/C037/C057/C105/C106/C115/C116 | snapshot | targeted summaries/sections | history/raw evidence | partial |
| knowledge_archive C005.md | snapshot | file absent | history | missing; `git show b5fbe4b52064` diff read instead |
| C115/C116 canonical artifacts | `autoresearch-lifecycle/verify/96a8e502f3e1/result.json`, `verify/a2bf6297db95/result.json`; `reports/verify_10ep_C115.log`, `verify_10ep_C116.log`; `reports/C115.md`, `C116.md` | ok=true, head verified | raw evidence | yes |
| controller log C115/C116 | `autoresearch-lifecycle/logs/controller.log` lines ~68169–68236 | 2026-12-29 | raw evidence | targeted |
| C074 and peer verify artifacts | `verify/3e2b536147e6/result.json` (matrix, terminal deltas) and vector/terminal summaries for C076/C082/C085/C101/C104/C111/C113/C115/C116/C057/C042/C069/C070/C084/C090/C105/C106 | 10ep/30ep/200ep as present | raw evidence | summary fields/vectors |
| base source `bicyc_lebt.py` | worktree 1 @ `9d4ac14e` | lines 369–788, 890–1023, 1024–1756 (both refit loops, QMC write, readout) | source | targeted full coverage |
| base source `h6_affine_support.py` | worktree 1 | full (ridge-affine teacher + support anchor loss/weight) | source | yes |
| base source `pgq_state.py` | worktree 1 | lines 1–420 (Sobol design, map_class QMC pushforward) | source | targeted |
| base source `h6_c074_ttfc.py`, `bicyc_lebt_apg.py`, `glia61/config.py`, `bicyc_apg.py` (60–359, 815–1102), `bicyc.py` (120–230, 286–372, 372–505, 540–820), `h6_invariant_ops.py` (28–192), `lebt_controller.py` (433–478, 779–1065, 2436–2530), `fsccl74/run_h6_reset.py` (1–520) | worktree 1 | `9d4ac14e` | source | targeted |
| `research/r358_forensics/R358_OFFLINE_REPORT.md` | worktree 1 | lines 1–131 + keyword hits (85/40, 255/120 A-steps; 17 vs 8 batches/epoch; 9 vs 19 boundaries) | raw evidence | targeted |
| `tools/autoresearch/remote_runner.py` diag_counts, `h6_rules.py` evaluate_mechanism_evidence, `lifecycle.py` stage10_gate_artifact | main repo | live harness | constraint/source | targeted |
| `tests/test_h6_c074_ttfc.py`, `tests/test_h6_c117_amoc.py` | worktree 1 / sibling worktree | style reference | test style | partial |

Missing/stale:
- `knowledge_archive/C005.md` absent; C005 code inspected via git.
- `autoresearch-lifecycle/evidence/C115` / `C116` absent (Controller classified
  both INFRA_RETRYING before evidence sync; `task.postmortem.evidence` null).
- Snapshot frontier listed C115/C116 as `stage10_failed|-`; raw artifacts exist
  and are cited below.
- `task.manual_research = null`, `task.user_requirements = null`.
- GitHub PRs not fetched.

## Tentative hypotheses written before reading frontier/direction/history

From `task` + current source only:

- **T1 (covariate-shift weighting of boundary refit).**  The boundary refit
  minimizes risk on current-task pairs `q_t` while `A_g` is applied to stored
  old-class Gaussians `p_old`; bounded density-ratio weights `p_old/(p_old+q_t)`
  target the overlap distribution without new hyperparameters or probes.
  → became **C118**.
- **T2 (phase-split optimizer continuity).**  The task-trained adapter's SGD
  momentum on the exact warm-start parameters is discarded at the boundary
  refit; restoring it is exact optimizer-state continuation.  → became **C117**
  (sibling, independent worktree).
- **T3 (synthetic old-support probes / affine anchor re-parameterization).**
  Rejected: C001–C004, C058, C090 already explored affine anchors and Gaussian
  probe penalties; CSWR changes sample weights of real pairs only.
- **T4 (state-count activation gating).**  C115; raw canonical artifact shows
  P3 coverage 11/20 and negative P3 d_A_inc/d_F_last → not revived.

## Source facts used (base `9d4ac14e`)

- `bicyc_lebt.Appr._adapt_unrouted_quadrature` (`bicyc_lebt.py:712–856`) and
  `_adapt_routed` (`1226–1629`): before the refit loop
  `old_means = self.means.clone(); old_covs = self.covs.clone()` (old classes
  only; called by `train_loop` before `create_distributions` appends new
  classes).  Refit loop `for epoch in range(self.nepochs // 2)`, per batch
  `loss_cur = F.mse_loss(adapter(z_old), z_new)` (unrouted) or
  `F.mse_loss(z_old_to_new, z_new)` with `z_old_to_new = A_g(z_old)` (routed),
  then `+ w_aff * support_anchor_loss(...)`, `+ alpha * loss_ac(...)`.
  `z_old = self.old_model(images)`, `z_new = self.model(images)` under
  `torch.no_grad()`.
- `_h6_affine_support_teacher` fits a ridge affine teacher on the same
  current-task pairs; `support_observation_weight = n_centres / n_pairs`;
  parent already anchors class centres but not the pair loss weights.
- `pgq_state.QuadratureState.map_class` pushes a deterministic N=10000 Sobol
  cloud of each stored Gaussian `(means[c], covs[c])` through `A_g` and writes
  back empirical mean/cov; this is where the fitted map meets the old support.
- Stored `covs` are PSD (`shrink_cov` adds `1e-8 I`); `_transport_overlap` uses
  jitter `(1e-4*mean_diag + 1e-8)I` — the same convention CSWR adopts.
- `R358_OFFLINE_REPORT.md` lines 129–131: boundary refit runs 17 P0 / 8 P3
  batches per epoch; 85/40 steps at 10ep, 255/120 at 30ep; 9/19 boundaries.

## Historical evidence and novelty check

- **Support-extrapolation family**: C001–C004 affine/support anchors (repeated
  re-parameterization failed 30ep; parent keeps one support anchor);
  C058/C070 frozen-distiller cycle closure on Gaussian probes (10ep failed);
  C090 support SNR-preservation penalty (P3 14/20); C073 clean-view pairs
  (P3 13/20); C106 two-view pooled pairs (P3 14/20).  CSWR adds no probes, no
  penalty and no view change: it reweights the real pairs by
  `p_old/(p_old+q_t)`, an importance-sampling correction for covariate shift.
- **C042** removed `loss_ac` from the refit loops (P0 7/10, P3 15/20); CSWR
  keeps every loss term and changes only per-sample weights of the pair MSE.
- **C074** (parent) verify `3e2b536147e6`: 10ep P0 8/10 (+0.7666/+1.9900/+1.7400),
  P3 16/20 (+0.9240/+1.7800/+0.6800); 30ep P0 +1.198/+1.360/-0.230 cov 7/10,
  P3 +1.192/+2.410/+0.520 cov 14/20; 200ep P0 cov 6/10, P3 cov 9–10/20; negative
  cells concentrate in early/mid tasks (accumulated boundary state drift).
- **C115/C116 raw artifacts** (correcting controller `INFRA_RETRYING` label):
  C115 `96a8e502f3e1` canonical `ok=true`, `ALGORITHM_GATE_FAILED`: P0 identical
  to C074, P3 d_A_inc -0.1494, d_F_last -0.1100, coverage 11/20; C115 state-gate
  hypothesis falsified by metrics.  C116 `a2bf6297db95` canonical `ok=true`,
  `STAGE_PASSED`: P0 +0.9995/+2.0400/+1.8600 cov 8/10; P3 +1.0157/+1.8700/+0.7700
  cov 16/20; telemetry epochs_run=6, stopped_early=0 (5→6 epochs realized
  change); Controller never adjudicated due identity-hash mismatch.
- **Novelty**: no fingerprint/candidate implements density-ratio importance
  weighting of boundary-refit pairs; code search for covariate/density ratio/
  importance weight finds no prior boundary candidate.  `in_progress_research_intents`
  lists only C107/C108 as generic direction-C placeholders (no hypotheses);
  CSWR is a boundary-refit regression-distribution mechanism, not a moment
  closure.

## Verification Contract test mapping

`tests/test_h6_c118_cswr.py`: V1 flag/config, V2 exact weight oracle vs
MultivariateNormal densities + 0.5 coincidence, V3 weighted_mse oracle, V4
synthetic covariate-shift MSE reduction, V5 degenerate fallback + malformed
model None, V6 accumulator/telemetry numeric fields, V7 source wiring.  Server
CPU verification result is recorded in `scientific_fields.json`
(`mechanism_fingerprint.verification_result`) and the bundle
`verification_plan`.
