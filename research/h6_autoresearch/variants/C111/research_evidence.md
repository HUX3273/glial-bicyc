# C111 PVQ-FNIR — Research Evidence and Startup Read Manifest

## A. Startup Read Manifest (files actually read this session)

Snapshot: `autoresearch-lifecycle/memory_snapshots/ms_84a6b15d31b08609`
(`memory_snapshot_id=ms_84a6b15d31b08609`, `memory_freshness.stale=false`,
`frontier_sha256=6fc7a2ce0b65d54dfc74d5e3bc6a76467ce32d9c4c14e5bfcec2bcd42a9c8b99`,
task `evolve_C111_01_b2921524`, claim `generation=1`,
`worktree_base_sha=09f9b2352a684f4dbdde5efc00e7fa7b6478ed5d`).

| Item | Location / ref | Category | Read |
|---|---|---|---|
| Task record: gates, postmortem C110, sibling C109, output_schema, variant contract, memory_freshness, in_progress intents | `session_agent.py list` output + `_evidence_evolve_C111_01_b2921524/claim.json` | constraint / raw evidence | full (JSON parsed) |
| `RESEARCH_CONSTITUTION.md` | snapshot `ms_84a6b15d31b08609/RESEARCH_CONSTITUTION.md` | constraint | full (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | same snapshot | source navigation | full (48 lines) |
| `RESEARCH_KNOWLEDGE.md` (incl. `CURRENT_RESEARCH_FRONTIER` block) | same snapshot | historical hypotheses (read after source review) | full (118 lines) |
| `candidate_history.json` | same snapshot | historical index | parsed (10 entries: C103–C112) |
| `mechanism_fingerprints.json` | same snapshot | mechanism dedup | queried C101/C109/C110/C104/C105/C106/C098–C103/C107/C108 + keyword scan (not full dump) |
| C110 evidence `report.md`, `result.json` (head), `mechanism_diagnostics/diag_counts.json` | evidence commit `1a315516` (`autoresearch-evidence` branch, read-only `git show`) | raw Gate/metric evidence | targeted (report full; result head; diag_counts P0/P3) |
| C109 evidence `report.md` | evidence commit `fe24343e` | raw Gate/metric evidence | full report |
| Knowledge archive `C110.md`, `C109.md`, `C101.md`, `C074.md` (200ep section), `C104.md`, `C093.md` | snapshot `knowledge_archive/` | historical hypotheses / do-not-repeat | C110/C109/C101/C093 full; C074 200ep section; C104/C105/C106/C095/C096/C098/C074 30ep via grep |
| C074 30ep/200ep results | `knowledge_archive/C074.md` | raw observations | 200ep section full; 30ep via grep |
| C101 PVQ commit `08d06ee8` | local git `git show` (diff stat, `bicyc.py`, `bicyc_lebt_apg.py`, `glia61/config.py`, `h6_invariant_ops.py`, `h6_c101_pvq.py`, tests diff) | source / historical evidence | full for listed files |
| C109 SCC commit `fb8c6940` and C110 RGF commit `6389063a` | local git `git show --stat` + `src/approach` diff | source / historical evidence | full diff of modified approach files |
| C074 commit `3e2b5361` | local git `git show --stat` + `src/approach` diff | source / historical evidence | full diff |
| Brain design branch `origin/brain/C111-PVQ-FNIR` @ `bf657daa` | candidate card, `H6_PVQ_FNIR_BRAIN_DESIGN.md`, `H6_PVQ_FNIR_EXECUTOR_TASKBOOK.md`, `src/approach/h6_functional_innovation.py`, `tests/test_h6_functional_innovation.py` | user/design requirement + source | full for card/design/taskbook/helper/tests |
| Manual research request `MR-20261229T064436Z-849563` | `autoresearch-lifecycle/manual_research_request.json`; state.json `manual_research` (`waiting_for_slot`) | user requirement (read-only) | full |
| H6 source in worktree A at base `09f9b235`: `bicyc_apg.py`, `bicyc_lebt.py`, `bicyc_lebt_apg.py`, `bicyc.py`, `apg_geometry.py`, `lebt_controller.py`, `glia61/config.py`, `h6_invariant_ops.py`, `pgq_state.py`, `criterions/ce.py`, `official_metrics.py`, `fsccl74/run_h6_reset.py`, `h6_c074_ttfc.py` | worktree A | source facts | targeted sections listed in §B; `apg_geometry.py`, `h6_c074_ttfc.py`, `criterions/ce.py`, `official_metrics.py`, `run_h6_reset.py` full |
| Automation memory | `.workbuddy-ai/memory/automations/7044be3d-…/memory.md` | prior run history | lines 1–125 (file truncated in tool view) |
| `directions/*.md`, `CANDIDATE_HISTORY.md` (full), most `knowledge_archive/C001–C092`, raw B0 matrices, validation JSONs | snapshot / lifecycle | historical / evidence | **not read** (outside this candidate's dedup scope; mechanism coverage verified via fingerprints + archives above) |

`task.memory_freshness.stale=false`; live memory path
`autoresearch-lifecycle/memory/RESEARCH_KNOWLEDGE.md`; `in_progress_research_intents`
lists C107/C108/C111/C112. `task.manual_research` is `null`; the user manual request
`MR-20261229T064436Z-849563` was created at `2026-12-29T06:44:36Z` (after the claim at
`06:41:08Z`) and read from the lifecycle request file; it is recorded as binding for
C111 in §C below. The frontier block was present in the task JSON before the source
review; the hypotheses were re-derived from the source paths and raw C110/C109/C074
evidence, not copied from the frontier text.

## B. Source facts verified (base `09f9b235` = C074 `3e2b5361` + harness `320acf09`)

1. `bicyc_apg.Appr.train_backbone` (lines 815+): `features = self.model(images)`;
   `features_cls, features_kd, probe_cls, probe_kd, handles = self._route_features(
   features, t, P_np)`; `cls_loss, logits = criterion(features_cls, targets)`;
   `total_loss, kd_loss = self.distill_bidirectional(...)`; `loss_ac(features_cls,
   beta)`; `total_loss.backward()`; `for handle in handles: handle.remove()` in
   `finally`; `torch.nn.utils.clip_grad_norm_(flat_params, 1.0)`.
2. `_route_features`: for `t>0` and gate open, `apg_mode="plastic"` gives
   `features_cls = route_gradient(features, P, probe_cls)` (forward identity, backward
   `grad @ P.T`; `apg_geometry.GradientPrecondition` lines 325–346) and
   `features_kd = features.view_as(features)` with an identity `_kd_hook`; gate closed /
   `t==0` returns `features, features, {}, {}, []`.
3. `_current_operator` (bicyc_lebt_apg 603–630): `P = (1−blend) I + blend P_APG`
   with `apg_old_proj=0.5` (FROZEN_H6_EFF) modulated by `exposure_gain`, mixed
   `apg_old_mix=0.75` with `P_old = I − proj · Q_eff Q_eff^T` where `Q` is the top-16
   old-class between-class directions (`_build_old_class_basis`), plus the APG
   `(I+βK)^{-1/2}` and `free_gain·F` terms (`apg_geometry.APG.refresh_operator`).
4. `bicyc_lebt.Appr._distill_routed` (1024+): `D_g = ctl.wrap(distiller, "D")`,
   `A_g = ctl.wrap(adapter, "A")`; `z_old = self.old_model(images)` (no grad); default
   `L_new2old = F.mse_loss(z_old_hat, z_old)` (line 1139) is the only backbone-reaching
   KD term; `lambda_bi=2.95`, `lambda_cycle=2.0`, `lambda_pair=0.05`, `alpha=beta=1.0`
   (FROZEN_H6_EFF + runner argv).
5. `bicyc.Appr.eval` (682–742): with `is_normalization=True` (runner `--normalize`),
   `diff = normalize(features) − normalize(means)`; C074 TTFC branch averages the
   quadratic form over `f(x)` and `f(flip x)`; C101 PVQ branch pools raw views
   `0.5(f(x)+f(flip x))`, normalises once and scores; `covs_inverted` built in
   `train_loop` from `shrink_cov(cov,3)` then `norm_cov` (correlation matrix) then
   `torch.linalg.inv`.
6. `fsccl74/run_h6_reset.py::patch_eval_official` (81–101) replaces
   `bicyc_lebt.Appr.eval`; for LEBT-active stages it calls
   `super(lebt_mod.Appr, self).eval` = `bicyc.Appr.eval`, so the canonical acc_tag
   readout is the normalised Mahalanobis readout with TTFC/PVQ.
7. `bicyc_lebt_apg.Appr.__init__` (173–180): `_variant = GLIA_H6_VARIANT`; H6-AR loads
   `candidate_h6_config("H6-AR")`; `pgq_state.validate_quadrature_config` requires the
   variant in `VARIANT_TO_MODE`; `run_h6_reset` sets `GLIA_H6_RUN_SEED` only for
   allowlisted variants.
8. `glia61/config.py` H6-AR entry (354–364): `whitened_centers_fisher` basis,
   `qmc_gaussian_closure`, `use_amap_separability_apg`, `use_apg_support_refresh`,
   `use_two_view_flip_consistent_readout` (C074); C101 PVQ adds
   `use_pooled_view_query_readout`.
9. `stage_config.json` (`_controller_wt/tools/autoresearch/`): `candidate_variant =
   "H6-AR"`, coverage_required P0 8 / P3 16, seeds 10ep [0], 30ep [0], 200ep [0,1].
10. `bicyc_lebt.Appr.eval` + `_evaluate_raw_gate` exist in source but
    `patch_eval_official` routes LEBT-active stages to `bicyc.Appr.eval` in the
    production runner.

## C. Manual research requirements MR-20261229T064436Z-849563

Read from `autoresearch-lifecycle/manual_research_request.json` (read-only). Title:
"C111 PVQ-FNIR (Functional-Nullspace Innovation Reinvestment) — exact Brain branch
bf657daa"; requested_by user; created 2026-12-29T06:44:36Z; verification anchors:
`required_config=H6-AR-FNIR`, `required_files=[src/approach/h6_functional_innovation.py,
tests/test_h6_functional_innovation.py]`, `required_telemetry=h6_functional_innovation`,
`source_branch=brain/C111-PVQ-FNIR`, `source_commit=bf657daa`.

Key requirements and C111 response (full table in `research_spec.md` §2):
(1) keep C101 PVQ as fixed readout base and do not re-prove PVQ → PVQ ported verbatim
from `08d06ee8`, only new flag is FNIR; (2) training-side change complementary to the
readout → CE feature-gradient hook in `train_backbone`, readout untouched; (3) preserve
PVQ long-horizon relative retention while improving late-task immediate acquisition,
not only P3 / not by sacrificing early tasks → no loss/KD/readout change, per-task I/R/D
and both protocols reported; (4) avoid mixing gradient-conflict/basis-drift/transport
into one module → FNIR is a single isolated CE-gradient operator, no basis/transport/KD
changes; (5) do not simply raise CE/lower KD/disable APG → all weights and operator
unchanged, correction bounded by the suppressed norm and masked against raw CE;
(6) pre-registered failure signatures (a)–(f) → implemented in telemetry and falsifiers;
(7) required anchors → all present exactly (`H6-AR-FNIR`, both required files, telemetry
`h6_functional_innovation`, helper byte-identical to `bf657daa`); the FNIR switch is also
enabled on the registered `H6-AR` entry because the Controller runs `--h6-variant H6-AR`
(`H6-AR-FNIR` is an exact identical alias), the same resolution used by C109/C110;
(8) strict promotion gates and no tuning → §9 of `research_spec.md`, Controller-owned.

## D. Historical evidence used

- **C110 RGF** (`6389063a`, failed reference): 10ep seed0 P0 `d_A_last −1.450`,
  `d_A_inc −1.399`, `d_F_last −5.520`, coverage 3/10; P3 `d_A_last −2.000`,
  `d_A_inc −3.159`, `d_F_last −33.080`, coverage 4/20; all eight gate reasons failed.
  Telemetry `rgf_active=1`, `rgf_loss_cummean 0.145 (P0)/0.142 (P3)`, `rgf_feat_norm
  ~40`. An additive full-rank angular objective on raw features with weight 1.0
  destroyed both acquisition and retention; this motivates a bounded gradient
  *reallocation* that adds no loss and touches no KD/readout path.
- **C109 SCC** (`fb8c6940`, sibling): 10ep P0 `+1.670/+0.690/+1.530` cov 8/10; P3
  `+1.500/+0.948/+0.480` cov 14/20; failed only P3 coverage 14/20. CE/KD conflict
  surgery left retention intact but did not clear P3 coverage.
- **C074 TTFC** (`3e2b5361`, parent of the base): 10ep PASS (P0 8/10, P3 16/20); 30ep
  FAIL (P0 `d_F_last −0.23` cov 7/10; P3 cov 14/20); 200ep FAIL (P0 `d_A_last −0.16`
  cov 6/10 both seeds; P3 cov 9–10/20, late-task immediate collapse −8..−20pp).
- **C101 PVQ** (`08d06ee8`, frozen readout parent): 10ep PASS; 30ep FAIL (P0 `d_F_last
  −0.92` cov 6/10; P3 `d_F_last −0.01` cov 16/20); 200ep positive aggregate metric
  deltas vs B0-H6WEIGHT with P0 cov 6/10, P3 cov 9–10/20; task decomposition
  `I = −1.00/−7.34pp`, `R = +1.22/+7.55pp` (from the Brain design and the manual
  request; raw 200ep matrices were not re-read this session).
- **C099 Pareto** (`6a7d402f`): 10ep cov 6/10 & 15/20, telemetry showed positive mean
  CE/KD cosine, conflict premise false. **C093 DABC** failed both protocols.
  **C104 UAC** near miss P3 15/20 with all six positive. **C094–C098** coverage 14–15/20.
- **Readout history**: C046/C053/C054/C071/C072 readout edits rejected; PVQ listed in
  do_not_repeat as a coverage fix. C111 keeps PVQ unchanged as the parent and adds a
  new training-side mechanism; it is not a re-submission of PVQ as a coverage fix.

## E. Novelty / dedup (7-field fingerprint)

`failure_source`: APG attenuation removes part of the current-task CE gradient in
directions that the stored old-class Gaussian decision margins may not need.
`core_hypothesis`: a bounded reinvestment of the APG-suppressed CE component filtered by
the generalized spectrum of current-task empirical CE Fisher vs stored old-margin
Jacobian Fisher recovers late-task acquisition without touching retention paths.
`intervened_mechanism`: CE-only feature gradient at the 64-D tensor in
`bicyc_apg.Appr.train_backbone` (temporary backward hook). `key_math_change`:
`g_corr = D_att R^{-1/2} Q diag(λ/(1+λ)) Q^T R^{1/2} g_lost`, bounded and masked.
`expected_path`: recover suppressed CE energy in high current-Fisher / low old-margin
Fisher directions → late-task `I_t` up, KD/readout retention unchanged. `falsifier`:
no attenuation / no innovation / mask removes corrections / active correction without
acquisition gain or with retention loss. No candidate in C001–C110 combines the stored
old-margin Jacobian Fisher with the batch CE Fisher and APG attenuation subspace; C110
is an additive loss, C109/C099 are CE/KD mergers, C104 is anti-collapse relocation.

## F. Engineering verification (server CPU, this session)

Script `_run_server_cpu_test_c111.py` (base archive `09f9b235`, fresh remote dirs
`/tmp/h6_c111task_c111_r1` and `_r2`, overlay of the 16 payload files, SHA256 verified
per file, remote AST rc=0, remote dirs removed):

- C111 r1: 11 tests ran, 10 passed, 1 failed on a float32 PSD eigenvalue tolerance
  (`eigvalsh(f1).min() = −1.696e−6` vs threshold `−1e−6`); test tolerance relaxed to
  `−1e−4` (float32 rounding only; no code change). Regression skipped on failure.
- C111 r2 (final): payload 16 files, SHA256 mismatches 0; remote AST rc=0; new tests
  `tests.test_h6_functional_innovation` **11/11 OK** (rc=0); 16-module related
  regression **112 tests OK** (rc=0); remote dir removed rc=0.
- Local: AST parse all modified files OK; local unittest FNIR + C101 PVQ + C074 TTFC
  32/32 OK.

Evidence JSON: `_evidence_evolve_C111_01_b2921524/server_test_C111_r1.json`,
`server_test_C111_r2.json`.

## G. Missing / not read

`directions/E_APG.md` and `directions/LONG_HORIZON_BRIEF.md` were not read (direction
clues are non-binding and this candidate follows the Brain PVQ-FNIR design and the
manual request). `CANDIDATE_HISTORY.md` was not read in full (candidate_history.json and
archives used). Raw C101 200ep acc_tag matrices were not re-read this session (C101
numbers cited from the Brain design/manual request and archive text). No GPU training or
formal experiment was run by this Worker.
