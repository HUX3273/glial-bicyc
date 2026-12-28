# C090 — SPTR research evidence

## 0. Startup Read Manifest (actual reads only)

| # | Path / ref | Blob / version | Category | Complete? | Use |
|---|---|---|---|---|---|
| 1 | `session_agent.py list` output for `evolve_C089_01_14c29a5c` | task JSON generation 2 -> claimed generation 3; `manual_research.request_id=MR-20261228T064421Z-c19005`, `created_utc=2026-12-28T06:44:21Z` | constraints / task contract | yes | gates, output_schema, variant mapping, manual research |
| 2 | `autoresearch-lifecycle/memory_snapshots/ms_84237648e90acebc/RESEARCH_CONSTITUTION.md` | snapshot `ms_84237648e90acebc` | constraints | yes (39 lines) | immutable rules |
| 3 | `.../ms_84237648e90acebc/H6_CURRENT_ARCHITECTURE.md` | same snapshot | source navigation | yes (48 lines) | module map, pitfalls |
| 4 | `.../ms_84237648e90acebc/RESEARCH_KNOWLEDGE.md` | `frontier_sha256=32f57d2f...a835`; claim check `stale=false`, live matches pinned | historical hypotheses | yes (112 lines; frontier block compacted) | C074/C076/C082/C087/C088 context |
| 5 | `.../ms_84237648e90acebc/knowledge_archive/C074.md` | C074 design + 30ep + 200ep postmortems | historical evidence | yes | parent results, thin cells, 200ep collapse |
| 6 | `.../ms_84237648e90acebc/knowledge_archive/C087.md` | C087 design record | historical hypotheses | yes | failed CE-operator sibling |
| 7 | `.../ms_84237648e90acebc/knowledge_archive/C088.md` | C088 design record | historical hypotheses | yes | failed CE-operator sibling |
| 8 | `.../ms_84237648e90acebc/mechanism_fingerprints.json` | 90 entries | historical hypotheses | partial (C020-C088 summary via script) | mechanism-level dedup |
| 9 | `.../ms_84237648e90acebc/CANDIDATE_HISTORY.md` | snapshot | historical index | partial (grep only) | keyword search |
| 10 | `glial-bicyc/autoresearch-lifecycle/verify/17520ad75308/result.json` and `report.md` | C087 sha `17520ad75308...` | raw gate evidence | yes | C087 six deltas and per-task terminal deltas |
| 11 | `glial-bicyc/autoresearch-lifecycle/verify/3e2b536147e6/result.json` | C074 sha `3e2b5361...` | raw gate evidence | yes | C074 10ep per-task terminal deltas |
| 12 | worktree `src/approach/bicyc_lebt.py` | base `a0337b1e` | source | partial (560-959, 1024-1643, 1644-1756) | `_distill_routed`, `_adapt_unrouted_quadrature`, `_adapt_routed`, readout |
| 13 | worktree `src/approach/bicyc_apg.py` | base `a0337b1e` | source | partial (93-629, 815-1102) | APG operator, routing, train loop order |
| 14 | worktree `src/approach/bicyc_lebt_apg.py` | base `a0337b1e` | source | yes (703 lines) | parent operator, H6-AR guards |
| 15 | worktree `src/approach/bicyc.py` | base `a0337b1e` | source | partial (1-80, 300-658, 660-781) | loss_ac, CE, readout, prototype creation |
| 16 | worktree `src/approach/glia61/config.py` | base `a0337b1e` | source | yes (379 lines) | H6-AR entry and flags |
| 17 | worktree `src/approach/h6_invariant_ops.py` | base `a0337b1e` | source | partial (1-175, 547-760, 1040-1090, 1101-1169) | config flags, basis, support confidence |
| 18 | worktree `src/approach/lebt_controller.py` | base `a0337b1e` | source | partial (779-1010 + grep) | basis build, masks |
| 19 | worktree `src/approach/apg_geometry.py` | base `a0337b1e` | source | yes (477 lines) | APG operator form |
| 20 | worktree `src/approach/h6_affine_support.py` | base `a0337b1e` | source | yes (65 lines) | existing mean-support anchor |
| 21 | worktree `src/approach/h6_c074_ttfc.py` | base `a0337b1e` | source | yes (157 lines) | TTFC readout |
| 22 | worktree `fsccl74/run_h6_reset.py` | base `a0337b1e` | source | partial (1-150, 150-240, 380-460) | runner flags and eval patch |
| 23 | worktree `tools/autoresearch/identity_pins.json` | base `a0337b1e` | constraints | yes | protected files list |
| 24 | `_controller_wt/tools/autoresearch/remote_runner.py` | `524f0a70...` | harness contract | partial (300-360) | diag_counts aggregation |
| 25 | `_controller_wt/tools/autoresearch/lifecycle.py` | `a92f7bb...` | harness contract | partial (1730-1810) | H6_MECHANISM_EVIDENCE normalization |
| 26 | `_controller_wt/tools/autoresearch/h6_rules.py` | `da08d739...` | harness contract | partial (coverage/gate lines) | gate rule details |
| 27 | `_controller_wt/tools/autoresearch/h6_guard.py` | harness | constraints | partial (20-70) | forbidden patterns |

**Missing / not fully read / caveats.**
- `.../directions/F_OPEN_DIRECTION.md` and `task.long_horizon_brief_path` were not read.
- `candidate_history.json` was not parsed directly; `CANDIDATE_HISTORY.md` was only keyword-grepped.
- `RESEARCH_KNOWLEDGE.md` frontier block in the snapshot is compacted; `mechanism_fingerprints.json` is the fuller index. Claim-time check recorded `stale=false` with live frontier/knowledge hashes matching the pinned snapshot (`32f57d2f...a835`), so the snapshot was current at claim; still a curated view, not complete evidence search.

---

## 1. Manual research requirements (`MR-20261228T064421Z-c19005`) — point-by-point response

1. **RGC window version vs APG parent operator version; do not cache window
   parent.** The manual's RGC-APG algorithm is Candidate A's design. Candidate
   B does not create a windowed tracker or cache any parent operator; its
   support-SNR statistics are computed at each boundary refit step from the
   stored Gaussians and the current map and discarded after that step. This
   adopts the same causal discipline (no stale cross-step state) without
   duplicating A's mechanism.
2. **Window update only produces immutable `(H,D,M,gamma)` +
   `tracker_version`.** Applies to A; B has no window state; its probe bank is
   immutable and deterministic (fixed local generator seed, no global RNG).
3. **Per-batch live parent `P_t` and `H^{1/2}P_tH^{1/2}`.** Applies to A; B
   does not touch `P_t` or the CE plastic gradient route.
4. **Forward route, backward probe and telemetry bind one batch snapshot.**
   Applies to A; B adds no backward hook. Its telemetry values come from the
   same local tensors used in the refit loss of that step.
5. **Current-batch stats only after `optimizer.step()` and APG update.**
   Applies to A's tracker. B's penalty is part of the refit loss before the
   refit optimizer step (it shapes the adapter update itself); no batch
   statistics are reused later.
6. **GitHub branch `candidate/RGC-APG-version-bound` HEAD `7ba9d087...`,
   implementation `2d73eb69...`, parent `3e2b5361`, 7 files, no merge/B0
   change.** A's branch was fetched read-only and ported onto base `a0337b1e`;
   B is independent and does not modify or merge RGC-APG. No push.
7. **Version binding enforced in code/runtime checks/tests.** Implemented for
   A; B's tests enforce null behavior, scale invariance, one-sidedness,
   gradient flow, and fail-open behavior.
8. **Modified file list.** A modifies the five manual files plus flag/alias
   wiring; B independently modifies `h6_c090_snr_transport.py` (new),
   `bicyc_lebt.py`, `h6_invariant_ops.py`, `glia61/config.py`, and tests.
9. **Telemetry events/counters.** A emits `h6_rgc_*` with
   `rgc_version_mismatches` expected 0; B emits `h6_c090_snr_transport` with
   `c090_snr_events`, `c090_snr_ratio_mean/max`, `c090_snr_pen_mean`,
   `c090_snr_skips` (`h6_*` records aggregated by `diag_counts`).
10. **Tests authored but unexecuted on GitHub; CPU tests first; 10ep seed0
    P0/P3 only; no 30ep/200ep authorization.** B's tests are executed on the
    server CPU in this round; formal GPU experiments remain Controller-owned;
    no 30ep/200ep requested.
11. **Candidate at engineering-validation stage.** Delivered as
    `IMPLEMENTATION_READY`; no GPU or gate claim.

**Conflict noted.** The manual's intended launch `GLIA_H6_VARIANT=RGC-APG`
conflicts with the official `candidate_variant=H6-AR`; for Candidate A we
enabled the RGC flag on `H6-AR` and kept `RGC-APG` as alias. Candidate B does
not need a new variant: its flag is enabled on the stable `H6-AR` entry.

---

## 2. Source facts and prior evidence used

- Parent C074 10ep (`3e2b5361`, verify `3e2b536147e6/result.json`):
  P0 `+1.99/+0.767/+1.74` coverage 8/10, terminal deltas
  `[4.2, 0.9, 3.4, 1.6, 3.7, -0.4, 6.5, 0.5, 1.2, -1.7]`; P3
  `+1.78/+0.924/+0.68` coverage 16/20, terminal deltas
  `[1.0, 2.0, 1.0, 1.6, 5.2, 0.6, 7.2, 2.0, -0.8, 3.8, 1.0, 0.0, 8.6, -2.6,
  -1.0, 0.6, 3.2, 1.0, 4.2, -3.0]`.
- C087 10ep (`17520ad75308/result.json`): P0 `+1.790/+0.734/+1.650` cov 7/10;
  P3 `+1.710/+0.949/+0.530` cov 13/20; all six deltas positive. C088 sibling
  10ep: P3 coverage 15/20, all six deltas positive.
- C076 200ep diagnostic: within-class scatter growth ~13x vs between-class
  ~1.6x; old between/within SNR 0.63 -> 0.19; feature norm 12.5 -> ~32;
  KD loss 1.34 -> 4.4; CE/KD feature-gradient ratio after APG 1.507 -> 0.873.
- Source lines (base `a0337b1e`): `bicyc_lebt._adapt_unrouted_quadrature`
  712-856 (adapter loop 768-804, old_means/old_covs 743-744); `_adapt_routed`
  1226-1631 (old_means/old_covs 1244-1247, `A_g` 1266, adapter loop 1324-1454);
  `h6_affine_support.support_anchor_loss` 46-56 (mean-only anchor);
  `glia61/config.py` H6-AR entry 354-362; `bicyc_lebt.py` `h6_affine_support`
  import and guard.
- Nearest transport-family precedents checked for dedup: C042 (remove
  `loss_ac` from adapter), C043 (correlation pooling), C044 (adapter EMA),
  C048 (spherical Fréchet mean), C057 (adapter schedule), C058/C070 (cycle
  closure), C059 (Gram shape penalty on old means), C060 (birth moment
  estimator), C069 (centroid debias), C073 (clean-view refit), C075 (tail
  weight averaging), C076 (VMMP), C082/C085 (GBLS covariance trace gauge),
  C084 (frame decomposition). SPTR is distinct: it is the first to constrain
  the ratio of within-class covariance pushforward dilation to between-class
  scatter dilation during the boundary adapter refit.

---

## 3. Engineering verification (server CPU)

**Local static check.** AST parse of all changed/added files in variant B:
`src/approach/h6_c090_snr_transport.py`, `bicyc_lebt.py`,
`h6_invariant_ops.py`, `glia61/config.py`, `tests/test_h6_c090_snr_transport.py`
all passed. Local CPU unittest `test_h6_c090_snr_transport` 8/8 OK; key
regression modules locally 75/75 + 29/30 (1 pre-existing
`test_h6_ar_foundation` failure: H6-AR config `whitened_centers_fisher` vs
QMC-GC-C003 `efm_grad`, same on pristine base).

**Server CPU verification result (round r1, 2026-12-28).** Fresh remote
directory `/tmp/h6_c089_task_c090_r1` (exact-named for C090/round r1; base
`a0337b1e` from `git archive`, 10 payload files, per-file SHA256 mismatches
= 0, remote AST rc=0). New tests `tests/test_h6_c090_snr_transport.py`: 8/8
OK, rc=0 (flag/config, deterministic antithetic probes, rotating class
selection, identity/global-scale null, dilation penalty and gradient,
one-sided contraction, invalid/Cholesky fail-open). Related regression (15
modules: `test_h6_c015_support_pold_calibration`, `test_h6_invariant_ops`,
`test_r341_pgq`, `test_scope_inert`, `test_h6_affine_support`,
`test_h6_c009_separability_apg_exposure`, `test_h6_c074_ttfc`,
`test_r346_capsules`, `test_r342_1_readout_parity`,
`test_r352_readout_scope`, `test_official_metrics`, `test_apg_onset`,
`test_apg_refresh_cadence`, `test_r343_stage1_wiring`,
`test_h6_ar_foundation`): 108 tests, 107 pass, 1 failure
`test_h6_ar_foundation.test_variant_registered_and_equal_to_clean_foundation`
reproduces on the pristine base (H6-AR config `whitened_centers_fisher` vs
QMC-GC-C003 `efm_grad`; same pre-existing cause, not caused by C090). Remote
directory removed rc=0. Evidence record:
`_evidence_evolve_C089_01_14c29a5c/server_test_C090_r1.json` and
`server_C090_r1.log`. No GPU training was started by Worker.

---

## 4. Candidate card body / mechanism evidence

`<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "Repeated nonlinear boundary transport dilates stored old-class within-class covariance faster than between-class scatter, collapsing old-class SNR and thin-cell readout margins; a one-sided support SNR-preservation penalty comparing Cholesky-probe within-class dilation s_w,c to mapped-mean between-class dilation s_b during the boundary adapter refit should prevent excess relative dilation without changing the refit objective when no dilation occurs.", "falsifier": "Inert if c090_snr_events=0 on a cell; otherwise active telemetry with any of the six P0/P3 10ep seed0 signed deltas <= 0 or terminal coverage < 8/10 (P0) / < 16/20 (P3), or c090_snr_ratio_mean never exceeding 1 (no relative dilation observed), or systematic thin-cell regression vs parent.", "activation_counts": ["apg"], "effect_counters": {"c090_snr_events": 1, "c090_snr_classes_sampled": 1}} -->`
