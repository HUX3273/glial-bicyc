# C082 GBLS — research evidence

## 0. Startup Read Manifest

| # | path / ref | kind | purpose | read |
|---|---|---|---|---|
| 1 | `session_agent.py list` task JSON for `evolve_C081_01_fab96388` (saved `_claim_evolve_C081.json`) | task contract | task id, candidates C081/C082, gates, parent, postmortem C076, sibling C075, manual_research (absent) | full (fields) |
| 2 | `memory_snapshots/ms_a5676cde578b2700/RESEARCH_CONSTITUTION.md` | constraint | immutable rules (protocols, seeds, gates, hard algorithm constraints) | full (39 lines) |
| 3 | `memory_snapshots/ms_a5676cde578b2700/H6_CURRENT_ARCHITECTURE.md` | source navigation | entry/module overview, pitfalls | full (48 lines) |
| 4 | `memory_snapshots/ms_a5676cde578b2700/RESEARCH_KNOWLEDGE.md` | frontier (Layer 1) | frontier, verified findings, do-not-repeat; `stale=false`, frontier sha `4d2213cc…` matches live | full (122 lines) |
| 5 | `memory_snapshots/ms_a5676cde578b2700/CANDIDATE_HISTORY.md` | history index | per-candidate status / stage verdicts C001–C082 | full (89 lines) |
| 6 | `memory_snapshots/ms_a5676cde578b2700/mechanism_fingerprints.json` | mechanism dedup (7-field) | C040–C082 7-field digest; C001–C039 compact digest; C077–C082 empty placeholder | partial (digest fields) |
| 7 | `memory_snapshots/.../knowledge_archive/C074.md` | postmortem evidence | C074 30ep + 200ep postmortem, per-task deltas, unresolved questions | full |
| 8 | `memory_snapshots/.../knowledge_archive/C075.md` | postmortem evidence | C075 BTWA hypothesis / 10ep failure | full |
| 9 | `memory_snapshots/.../knowledge_archive/C076.md` | postmortem evidence | C076 VMMP hypothesis, do-not-repeat | full |
| 10 | `memory_snapshots/.../knowledge_archive/C069.md` | prior evidence | grep only: per-hop covariance trace growth (~1.09–1.10×/hop) | partial (2 matches) |
| 11 | `memory_snapshots/.../directions/A_A_MAP.md` | direction clue (non-binding) | lane-A historical clue and its failure notes | full |
| 12 | `src/approach/bicyc.py` | source | base Appr (train loop, prototypes, adapt, eval, cov utilities) | full (782 lines) |
| 13 | `src/approach/bicyc_lebt.py` | source | `_distill_routed`, `_adapt_routed`, `_adapt_unrouted_quadrature`, eval | full (2 chunks) |
| 14 | `src/approach/bicyc_lebt_apg.py` | source | H6-AR class, `_install_apg_support_prior`, `_current_operator`, `post_train_process` | full (703 lines) |
| 15 | `src/approach/bicyc_apg.py` | source | APG training loop and operator routing | full (1102 lines) |
| 16 | `src/approach/glia61/config.py` | source | `FROZEN_H6_EFF`, `H6-AR` config entry | full (379 lines) |
| 17 | `src/approach/h6_c074_ttfc.py` | source (base candidate) | TTFC readout module (flag/telemetry pattern) | full (157 lines) |
| 18 | `src/approach/h6_invariant_ops.py` | source | `H6InvariantConfig`, `apg_support_confidence`, `amap_separability_loss`, `DiscriminativeSpectralRouter` incl. `build_full_discriminative_basis` / `whitened_centers_fisher_basis`, hooks | partial (lines 1–479, 534–800, 1023–1169) |
| 19 | `src/approach/lebt_controller.py` | source | `build()` (Sig→C_slow→masks), `fisher_discriminative_basis`, `wrap`, `LEBTSpectralTransport` | partial (52–226, 430–452, 695–1190, 2500–2560) |
| 20 | `src/approach/pgq_state.py` | source | QMC-GC quadrature state transport | full (610 lines) |
| 21 | `src/approach/h6_affine_support.py` | source | ridge-affine support teacher | full (65 lines) |
| 22 | `fsccl74/run_h6_reset.py` | source | runner flags, H6-AR timing (LEBT start 5, APG start 6), eval patch | full (649 lines) |
| 23 | `fsccl74/run_b0_official.py`, `tools/autoresearch/h6_rules.py`, `src/official_metrics.py` | source (read-only) | B0 definition, gate coverage formula, canonical metric formulas | partial |
| 24 | Evidence commits `7fe1d03e`, `2624a7a9`, `7f08d218`, `ea46f2e8`, `6b921fa3`, `63c974e3` | raw evidence | result.json, per-seed acc_tag / b0 matrices, diag_counts, report | fields + matrices |
| 25 | `autoresearch-lifecycle/validation/C076/30ep/*`, `validation/C074/{30ep,200ep}/result.json` | raw evidence | gate vectors / reasons | full |
| 26 | `tests/test_h6_c074_ttfc.py`, `tests/test_h6_c015_support_pold_calibration.py`, `tests/test_h6_invariant_ops.py` | test conventions | fake-Appr harness, router tests | partial (relevant functions) |
| 27 | `research/h6_autoresearch/variants/C074/*` + `candidate_cards/C074-impl.md` | format reference | research file / card / scientific_fields format | full |

Missing / not read: `candidate_history.json` (`.md` mirror read instead); `peer_registry` lane
snapshots (not needed); `mechanism_fingerprints.json` raw entries C001–C039 beyond digest;
`manual_research` / `user_requirements` are **absent** in this task.

## 1. Raw observations (task evidence)

- Task evolve `evolve_C081_01_fab96388`, lane A, failed candidate C076 (parent sha `3e2b5361` =
  C074), base `22650455`, candidates C081/C082.
- C076 30ep `ALGORITHM_GATE_FAILED`: P0 `+1.1746/+1.1600/−0.3500` cov 7/10; P3
  `+1.1382/+2.2900/+0.4800` cov 18/20 (reasons: P0 d_F_last −0.35, P0 cov 7/10).
  C076 10ep passed: `P0 +0.767/+1.94/+1.77 cov 8/10; P3 +0.974/+1.77/+0.59 cov 16/20`.
- C075 (BTWA) 10ep failed only P3 coverage 15/20 (six deltas positive).
- C074 (base) 30ep: P0 `+1.198/+1.360/−0.230` cov 7/10, P3 `+1.192/+2.410/+0.520` cov 14/20;
  200ep: P0 A_last −0.16, cov 6/10 both seeds; P3 A_last +0.20, F_last +5.19, cov 9/20, 10/20;
  P3 second-half immediate accuracy collapse (diag delta −8 to −23), P0 t7/t9 negative.
- Per-hop covariance trace growth ≈ 1.09–1.10× (C069 archive, unresolved-question line), i.e.
  a class transported k times carries a covariance gauge ~1.1^k relative to a newborn class.

## 2. Source facts (base 22650455)

- `LEBTController.build` (lebt_controller.py:794): `Sig = appr.covs_raw[:n_old].mean(0)`
  → `Sig_n = Sig / tr(Sig)` → `C_slow = tau*C_slow + (1−tau)*Sig_n` (tau=0.5)
  → `v_old = diag(U_oldᵀ C_slow U_old)`, `v_new = diag(U_newᵀ C_slow U_new)`
  → `ca_old/ca_new` (`_consolidation` on the relative energy profile), `ov_old/ov_new`
  → `M_A`, `M_D`, `P_A`, `P_D`, `W_cyc`, `W_cyc_new`.
- `bicyc_lebt_apg._install_apg_support_prior` → `apg_support_confidence(self.means,
  self.covs, self._apg_old_q)`: `b_j = mean_c (q_jᵀ(mu_c − mu_bar))²`,
  `within = mean_c q_jᵀ Sigma_c q_j`, `c_j = b_j/(b_j + within + 1e-8)`;
  `pold_w = c_j / max c`.  Used by the APG old-class projector `P_old` and the free-gain channel.
- `amap_separability_loss` uses `sw = mean_c tr(Sigma_c)` — a scalar mean: per-class gauge
  normalisation is a mathematical no-op there (mean of normalised traces == mean trace), so GBLS
  deliberately does not touch it.
- **`whitened_centers_fisher_basis` is not on the H6-AR active build path**: `build()` calls
  `discriminative_old_basis(centres, covs=...)` → `build_full_discriminative_basis(...,
  grad_z=None)`, whose mode dispatch requires `grad_z is not None` for `whitened_centers_fisher`
  and otherwise falls to the class-centre scatter `zcᵀzc/B` (means only).  `whitened_centers_fisher_basis`
  is only reachable via `extract_subspace_and_weights` (and that method's signature lacks `covs`).
  GBLS therefore targets the two active cross-class covariance averages only.
- `covs_raw`, `covs` are written in `_adapt_routed` as `cov_raw_new = torch.cov(samples_new.t())`
  of the mapped QMC cloud (`shrink=0`, so `covs ≈ covs_raw + 1e-8 I`).

## 3. Novelty / dedup vs prior mechanisms (7-field)

| candidate | object | relation to C082 |
|---|---|---|
| C016 cov gauge closure | readout precision gauge invariance (`P_c(λΣ)=P_c(Σ)`) | readout-side; GBLS acts on LEBT/APG cross-class covariance averages |
| C039 normalised full-support QMC C_slow | trace-normalised C_slow covariance update | normalises the *overall* matrix; GBLS normalises *per class* before averaging (heterogeneity) |
| C033 boundary-covariant C_slow | Jacobian-whitened C_slow transport | temporal transport covariance of C_slow; GBLS is a static gauge fix of the input average |
| C043 pooled correlation shapes | readout covariance pooling across classes | readout; different objects |
| C046 precision trace equalisation | readout precision scaling | readout; different |
| C049 FMRP | re-allocates ca_old/ov_old via whitened Rayleigh quotients | changes the *statistic* computed from the masks; GBLS changes the *input weighting* of the slow-Ca mean covariance and of the support-confidence within term |
| C014/C015 support refresh / pold calibration | confidence formula and relative calibration | keeps the formulas; only removes the per-class gauge from the within-term average |
| C011 skew closure / C032 moment closure | QMC moment write | state write; GBLS does not touch the write |

No prior candidate normalises per-class covariance gauge in the cross-class sufficient
statistics of the LEBT/APG state (7-field search over `mechanism_fingerprints.json` C001–C082:
no `key_math_change` mentions per-class trace normalisation in LEBT statistics; C043/C046/C054
are readout-side correlation/precision edits).

## 4. Engineering verification (this session)

- Local AST parse of all modified/added files.
- Local CPU unit tests: `tests/test_h6_c082_gbls.py` 9/9 OK (exact gauge normalisation, gauge
  invariance, active-build-basis gauge-freedom, support-confidence equivalence and default
  bit-identity, `_install_apg_support_prior` flag-on/off integration, stats helpers, source wiring).
- Local related regression (worktree B): `test_h6_invariant_ops`,
  `test_h6_c015_support_pold_calibration`, `test_h6_c009_separability_apg_exposure`,
  `test_scope_inert`, `test_h6_c074_ttfc` → 53 tests OK.
- Server CPU independent-copy verification recorded in `_evidence_evolve_C081_01_fab96388/`.
