# C100 — evidence register and startup read manifest

## 0. Task and identity anchors

- Task: `evolve_C099_01_46fc120a`, dual-variant bundle, generation 1 after
  claim (attempt 1), kind `evolve`, lane A.
- Failed reference `C098` (`GSG`, sha
  `fbae807f5fd4b33413646c89dcd9d861bb7494e1`, parent
  `3e2b536147e670a70c746673df5307fc30363518`); sibling `C097` (`SGNA`, sha
  `ff3b4d0e093d71e6799f605802d3e44504ee87c5`). Both 10ep seed0
  `ALGORITHM_GATE_FAILED` on coverage only (C098 P0 8/10 P3 15/20; C097 P0
  7/10 P3 15/20) with all six signed deltas positive.
- Claim fields: `variant_candidates=["C099","C100"]`,
  `variant_worktrees[1] = .../worktrees/evolve_C099_01_46fc120a_v2_g1`,
  `worktree_base_sha=d7f2b93ca2feb7b62e087da5393352b91561f9f3` (C074 +
  harness sync).
- Memory snapshot `ms_9a5e079055ec5c50`, claim freshness `stale=false`;
  binding manual research `MR-20261228T151336Z-aabfdb` read complete.
- Live gates (`task.candidate.gates`): 10ep/30ep seed 0, 200ep seeds [0,1],
  `v3_strict` (six signed deltas strictly > 0 and terminal coverage >= 80%:
  P0 >= 8/10, P3 >= 16/20). Matches prompt summary.

## 1. Startup Read Manifest (actual reads)

Snapshot files under
`glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_9a5e079055ec5c50/`;
source blob prefixes are git blob ids at base `d7f2b93c`.

| Path / ref | SHA256 / blob | Purpose category | Extent |
|---|---|---|---|
| `list`/`claim` JSON (`_evidence_evolve_C099_01_46fc120a/claim.json`) | n/a | task contract, gates, worktrees, postmortem | structured fields read (token not recorded in research notes) |
| `task.candidate`, `task.postmortem`, `task.research_frontier` dumps | n/a | raw failure context, hypothesis of C098, sibling summary, Layer-1 index | complete structured fields / 26 frontier lines |
| `RESEARCH_CONSTITUTION.md` | sha256:`139968998dd5a7d4...` | immutable constraints | complete (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | sha256:`297c93afe4c5ce3c...` | module navigation | complete (48 lines) |
| `RESEARCH_KNOWLEDGE.md` | sha256:`aa6706d6502d18d0...` | prior lessons / frontier | complete (113 lines) |
| `CANDIDATE_HISTORY.md` | sha256:`9b25f3aa2c7ed9a5...` | candidate index | partial: head + recent rows (index ends at C094 in snapshot) |
| `candidate_history.json` | n/a | structured recent statuses | complete list of 10 entries C091–C100 printed |
| `knowledge_archive/C098.md`, `C097.md` | n/a | prior design hypotheses (unvalidated) | complete both |
| `knowledge_archive/C089.md`–`C094.md` | n/a | failure boundaries / do-not-repeat context | partial (design sections + summaries) |
| `mechanism_fingerprints.json` | n/a | 7-field dedup scan | partial: scripted keyword queries + C001–C100 summaries |
| `directions/*.md`, `LONG_HORIZON_BRIEF.md` | n/a | non-binding clues | **not read** |
| `verify/fbae807f5fd4/{result.json,report.md}` | n/a | C098 10ep gate result/metrics | complete result + report head |
| `verify/ff3b4d0e093d/report.md` | n/a | C097 10ep result | complete head |
| `autoresearch-evidence` C098/C097 `acc_tag_matrix.json` + `b0_acc_tag_matrix.json` (P0/P3) | branch @ `04123d535c8b` | raw per-task matrices; I/R/D decomposition | complete matrices parsed |
| C098/C097 `mechanism_diagnostics/diag_counts.json` | n/a | telemetry schema | complete |
| `_manual_research_C098_Pareto.md` / `task.manual_research` | n/a | user design + requirements | complete (179 lines / 5041 chars) |
| upstream `candidate/H6-AR-ParetoFeature` @ `7bad8da9` docs/code | GitHub API tarball | understand candidate A and user intent | complete design doc, taskbook, h6_pareto_feature.py, test; diff for 4 wired files |
| worktree `src/approach/bicyc_lebt.py` | blob `78282ea8ec78` | `_distill_routed` anchor branch, `distill_bidirectional`, adaptation | partial: lines 560–679, 890–1024, 1024–1243 + grep |
| worktree `src/approach/bicyc_apg.py` | blob `3bac07cdc8b4` | `train_backbone`, `_route_features`, APG probe/telemetry | partial: lines 330–449, 505–590, 815–1102 |
| worktree `src/approach/bicyc.py` | blob `5882c77dec17` | `train_loop`, `create_distributions`, readout, optimizers | partial: lines 200–440, 500–775 |
| worktree `src/approach/h6_invariant_ops.py` | blob `ce47d75e0a72` | config dataclass, hooks, separability helpers | partial: lines 1–165, 1020–1170 |
| worktree `src/approach/glia61/config.py` | blob `688d87039901` | H6-AR flag table | complete (379 lines) |
| worktree `src/approach/h6_c074_ttfc.py` | blob `76de9aac2ba6` | flag/kill-switch & telemetry convention | complete (157 lines) |
| worktree `src/approach/criterions/ce.py` | blob `fc214479547f` | CE head loss | complete (23 lines) |
| worktree `src/approach/pgq_state.py` | blob `4ff70021c9b5` | QMC mode map | partial (lines 30–45) |
| worktree `src/approach/bicyc_lebt_apg.py` | blob `2f9d6b0163fe` | init/config wiring, post_train_process telemetry hooks | partial: lines 62–211, 415–520, 590–703 |
| worktree `fsccl74/run_h6_reset.py` | blob `c1334a721121` | runner optimizer/LR config | partial: grep + lines 150–170, 410–430 |
| worktree `src/datasets/dataset_config.py` | blob `93982ecf518d` | CIFAR100 transforms | partial: lines 1–160 |
| prior `C076` research files/card in old worktree | n/a | format reference | partial read |

### Missing / stale / unread

- Live `RESEARCH_KNOWLEDGE.md` not re-read separately: claim confirmed
  `stale=false` and equal hashes to snapshot.
- `CANDIDATE_HISTORY.md` snapshot ends before C095–C098 rows; those statuses
  came from `candidate_history.json` + verify/evidence.
- No external web literature search; novelty check is on the local 100-entry
  mechanism fingerprint snapshot + archives.
- `mechanism_fingerprints.json` and large source files read selectively, not
  line-by-line; no prior-worker C095/C096 source tree was available (only
  summaries/archives).

## 2. Source facts used by the design

- Anchor anatomy: `bicyc_lebt.py:1024-1224` `_distill_routed`;
  `L_new2old = F.mse_loss(z_old_hat, z_old)` where `z_old_hat = D_g(z_new)`
  and `z_new = features`; only this term has a non-detached feature target
  reaching the backbone. `L_old2new` target is `z_new.detach()`; cycles use
  detached inner maps; `L_pair` detached; `L_engram` on `A_g`;
  `kd = lam_bi*(L_new2old+L_old2new) + lambda_cycle*(...) + lambda_pair*L_pair`
  plus optional TCTC and engram terms (`lambda_bi=2.95` in FROZEN_H6_EFF).
- Shared feature path: `bicyc_apg.py:385-435` `_route_features`:
  `features_cls = route_gradient(features, P)`, `features_kd =
  features.view_as(features)` (identity backward); CE criterion on
  `features_cls`, KD on `features_kd`; single `clip_grad_norm_(flat_params,
  1.0)` over model+criterion+distiller+adapter.
- Memory/readout are moment-based: `bicyc.py:550-590` `create_distributions`
  stores per-class pooled two-view mean/covariance (plus raw covariance);
  `bicyc.py:360-366` builds `covs_inverted` as
  `inv(norm_cov(shrink_cov(covs_i, 3)))`; `bicyc.py:700-760` canonical
  readout compares normalized query to normalized prototypes through the
  quadratic form with `covs_inverted`.
- Config: H6-AR entry `glia61/config.py:354-362` enables QMC-GC, Fisher basis,
  adaptive rank [2,12], `use_amap_separability_apg`, `use_apg_support_refresh`,
  `use_two_view_flip_consistent_readout`; `FROZEN_H6_EFF` hash unchanged
  `2d93f81d...b287`.
- Historical evidence (attributed): C096 P3 taskwise I/R/D from manual
  research (t8 +3.0/−4.4/−1.4; t10 −2.0/+1.8/−0.2; t13 +2.6/−4.8/−2.2;
  t14 −4.2/+1.8/−2.4; t19 −3.6/0.0/−3.6); C098 10ep P0
  +1.950/+0.760/+1.760 cov 8/10, P3 +1.630/+0.911/+0.520 cov 15/20 (gate fail
  only P3 coverage); C097 10ep P0 +1.670/+0.724/+1.490 cov 7/10, P3
  +1.960/+1.053/+0.470 cov 15/20; C089 APG probes: grad_cls_norm_before ~0.01
  vs grad_distill_norm_before ~0.08–0.12 on LEBT tasks; C093 DABC reallocated
  clip and failed badly (P0 1/10, P3 6/20), so clip unchanged here.
- Parent profiles used as risk baselines: C074 TTFC 10ep pass (P0
  8/10, P3 16/20), 30ep fail (P0 d_F_last −0.23 cov 7/10, P3 14/20), 200ep
  fail; recurring P3 thin cells t5/t8/t13/t14/t19.

## 3. Novelty and mechanism-level dedup (7 fields)

| field | C100 |
|---|---|
| failure_source | The only backbone-reaching KD anchor `L_new2old = mean||D_g(z_new)-z_old||²` is an instance-wise pairing statistic whose expansion contains a cross-covariance term `−2tr(Cov(D(z),z_old))` that the moment-based class memory and quadratic readout never use; it spends shared-backbone capacity matching arbitrary instance correspondences, limiting acquisition (`I`) while not specifically constraining the Gaussian moments that retention uses (`R`) |
| core_hypothesis | Replacing the paired MSE anchor by the permutation-invariant squared Bures–Wasserstein distance between the D-mapped and teacher batch Gaussians (`W2²/S`, mean + covariance) removes the non-memory pairing excess and preserves the batch mean/covariance geometry, improving current-task acquisition while protecting old-class retention geometry |
| intervened_mechanism | `bicyc_lebt.Appr._distill_routed` default `L_new2old` branch (the only KD term with backbone gradient); new `h6_c100_mskd.py` (`bures_wasserstein_anchor`, `MomentAnchorStats`); flag `use_moment_sufficient_anchor=True` on H6-AR; telemetry `h6_c100_mskd` via `bicyc_lebt_apg.post_train_process` |
| key_math_change | `L_new2old = mean_{b,s}(D(z)_bs−z_old_bs)² -> (1/S)[||mu_new−mu_old||² + tr(Σ_new+Σ_old−2(Σ_old^{1/2}Σ_newΣ_old^{1/2})^{1/2})]`; `lambda_bi=2.95` and all other terms unchanged; degree-2 homogeneous; shared scale-adaptive jitter `1e-6`; `pairing_excess = parent_mse − W2²/S ≥ 0` |
| expected_path | Flatter, pairing-invariant anchor gradient leaves instance-level feature capacity to CE (helps P3 t14/t19, P0 t9 diagonals); mean+cov batch matching preserves inter-class spread and within-class covariance of teacher features that the stored Gaussian readout uses (protects P3 t8/t13 relative retention and F_last) |
| falsifying_prediction | `w2_ratio_mean≈1` / zero pairing excess (inert); or active moment anchor with `w2_ratio_mean < 1` yet any signed delta ≤ 0 or coverage shortfall; or retention collapse (`d_F_last`, t8/t13 `R`) despite acquisition gains; or acquisition diagonals fail to improve despite large pairing excess |
| verification_result | Engineering verified locally (10/10 new tests; AST/import ok) and on server CPU (see §5 / `mechanism_fingerprint.verification_result`); formal 10ep/30ep/200ep Controller experiments pending |

Nearest prior mechanisms checked (no duplicate):

- **C094 MRAA / C095 MRAA-CC / C096 control**: additive sample-wise angular
  anchor `mean cos(z_new, m_c) − cos(z_old, m_c)`; still pairs samples and
  modifies the loss additively; C100 replaces the functional by a joint
  moment divergence, no additive term, no coefficient.
- **C097 SGNA**: rescales the same instance-wise MSE by teacher feature-power
  gauge; C100 changes the statistic itself (mean+cov vs paired coordinates),
  and is gauge-homogeneous degree 2 without an explicit factor.
- **C081 SPMA**: imposes `P_D` metric on the same sample-wise MSE; C100 drops
  the sample pairing and uses the Gaussian Bures metric (mean+cov equality).
- **C051 SRWA**: weights samples in the same paired MSE; C100 has no
  instance weights.
- **C020/C021 posterior transport**: per-sample KL on `D(z_new)` old-class
  posteriors; C100 matches the distribution's first two moments in feature
  space, no class posteriors/prototypes.
- **C042/C069/C070/C073/C084/C090**: boundary adapter refit/transport
  changes, different mechanism and locus.
- **C065 FGC / C093 DABC / C099 Pareto**: CE/KD gradient conflict or clip
  budget; different causal story and locus (C100 never inspects cosine signs).
- **C066 BNC** (BatchNorm cumulative estimator) and **C068 IWO** (companion
  MLP init) are auxiliary state/initialization changes; C100 modifies the
  training anchor objective on the exact existing feature path.

## 4. Manual research mapping (evidence-level)

- Requirement 1 (I/R/D two failure families): C100 is designed against the
  same decomposition and explicitly predicts both an acquisition channel
  (removing pairing excess) and a retention channel (mean/cov preservation),
  with per-task I/R/D + `epoch_end.train_acc` observables in §8 of
  `research_spec.md`.
- Requirements 2–3 (Pareto candidate + hardening): delivered as C099 in its
  own worktree; C100 is an independent second hypothesis, not a parameter
  variant of Pareto (independence table in `research_spec.md` §2).
- Requirements 4–5 (Stage 0 checks/trajectory analysis; close if conflict
  low or weak cells don't move; baseline caveat): reflected in §7–§9 of
  `research_spec.md` and bundle notes; C100's analogous stop rule is the
  falsifier set (`w2_ratio≈1` inert or active non-binding).
- No conflict with a hard constraint was needed for C100; no manual
  requirement assigns a second specific algorithm, so C100 uses the closest
  legal interpretation (independent hypothesis on the same two-failure
  problem within H6 internals).

## 5. Verification evidence (this round)

- Local AST: all new/edited Python files parse (rc=0); imports of
  `approach.bicyc_lebt_apg`, `approach.bicyc_lebt`, `approach.h6_c100_mskd`
  succeed.
- Local new tests: `tests/test_h6_c100_mskd.py` 10/10 OK (`Ran 10 tests`,
  `OK`, rc=0); local `test_h6_invariant_ops.py` 29/29 OK.
- Local numerical checks included in tests: float64 finite-difference
  gradient agreement, covariance scaling formula, degree-2 gauge homogeneity,
  row-permutation invariance with parent MSE contrast, identity zero.
- Server CPU (independent fresh dir `/tmp/h6_c099task_c100_r1`, exact base
  `d7f2b93c` git archive + 11-file payload overlay): payload SHA256 0
  mismatches; remote AST rc=0; `test_h6_c100_mskd` 10/10 OK rc=0; 16-module
  related regression 112/112 OK rc=0; remote dir removed rc=0. Evidence:
  `_evidence_evolve_C099_01_46fc120a/server_test_C100_r1.json` (and final
  re-verification `server_test_C100_r2.json` on the final payload).
