# C099 — evidence register and startup read manifest

## 0. Task and identity anchors

- Task: `evolve_C099_01_46fc120a`, dual-variant bundle, generation 1 after
  claim (attempt 1), kind `evolve`, lane A.
- Failed reference: `C098` (`GSG`, sha `fbae807f5fd4b33413646c89dcd9d861bb7494e1`,
  parent `3e2b536147e670a70c746673df5307fc30363518`); sibling `C097` (`SGNA`,
  sha `ff3b4d0e093d71e6799f605802d3e44504ee87c5`).
- Claim result fields: `variant_candidates = ["C099","C100"]`,
  `variant_worktrees[0] = .../worktrees/evolve_C099_01_46fc120a_g1`,
  `variant_worktrees[1] = .../worktrees/evolve_C099_01_46fc120a_v2_g1`,
  `worktree_base_sha = d7f2b93ca2feb7b62e087da5393352b91561f9f3` (= `3e2b5361`
  C074 TTFC + `d7f2b93c` harness sync), `claim_ttl_seconds = 14400`.
- Memory snapshot `ms_9a5e079055ec5c50` (claim verified
  `memory_freshness.stale=false`, frontier sha
  `bb706432f11ddaba7a7722f60095808c0e39af9370fbec41a3509e5ae1c25e10`,
  live knowledge sha `aa6706d6502d18d0778a421425df4511bd8150710d2559557e50aa4c5842b111`).
- Binding manual research: `MR-20261228T151336Z-aabfdb`
  (`task.manual_research.binding=true`, created 2026-12-28T15:13:36Z,
  requirements read complete).
- Live gates (`task.candidate.gates`): 10ep/30ep seed 0 and 200ep seeds [0,1],
  `v3_strict`: integrity OK, all six P0/P3 signed deltas strictly > 0
  (A_last, A_inc > B0; F_last < B0), terminal coverage >= 80% (P0 >= 8/10,
  P3 >= 16/20). Matches prompt summary; no divergence found.

## 1. Startup Read Manifest (actual reads)

Paths for snapshot files are under
`glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_9a5e079055ec5c50/`
unless noted. Hashes marked `sha256:` came from `memory_hashes` / local
hashing; source file hashes are git blob prefixes at base `d7f2b93c`.

| Path / ref | SHA256 / blob | Purpose category | Extent |
|---|---|---|---|
| official `list` / `claim` JSON (`_evidence_evolve_C099_01_46fc120a/claim.json`) | n/a | task contract, gates, worktrees, postmortem, manual requirements | structured fields read (token excluded from research notes) |
| `task.candidate` (`task_candidate.json` dumped) | n/a | failure context, gates, parent sha, branch | complete fields read |
| `task.postmortem` (`postmortem.json` dumped) | n/a | C098/C097 failure facts, stage_summary, evidence refs | complete (excluding huge file hash map) |
| `task.research_frontier` (`research_frontier.txt`) | n/a | Layer-1 index read after task/source observations | complete (26 lines) |
| `RESEARCH_CONSTITUTION.md` | sha256:`139968998dd5a7d4...` | immutable constraints | complete (39 lines) |
| `H6_CURRENT_ARCHITECTURE.md` | sha256:`297c93afe4c5ce3c...` | module navigation | complete (48 lines) |
| `RESEARCH_KNOWLEDGE.md` | sha256:`aa6706d6502d18d0...` | Layer-1 frontier/index + prior lessons | complete (113 lines) |
| `CANDIDATE_HISTORY.md` | sha256:`9b25f3aa2c7ed9a5...` | candidate index (rows C001–C094 visible; C095–C098 not in snapshot index) | partial: head + grep recent rows |
| `candidate_history.json` | sha256 unknown (snapshot file) | structured recent statuses | complete list of 10 entries C091–C100 printed |
| `knowledge_archive/C098.md`, `C097.md` | n/a | prior candidate design records (hypotheses, not validated) | complete both |
| `knowledge_archive/C089.md`, `C090.md`, `C091.md`, `C092.md`, `C093.md`, `C094.md` | n/a | failure boundaries and do-not-repeat context | partial: design sections and summaries |
| `mechanism_fingerprints.json` | n/a | 7-field dedup / novelty scan | partial: scripted keyword scans and C001–C100 summaries, not raw line-by-line |
| `directions/*.md`, `LONG_HORIZON_BRIEF.md` | n/a | non-binding clues | **not read** (not needed; anti-anchor order) |
| `glial-bicyc/autoresearch-lifecycle/verify/fbae807f5fd4/result.json`, `report.md` | n/a | C098 10ep gate result and metrics | complete report head (120 lines) + result fields |
| `glial-bicyc/autoresearch-lifecycle/verify/ff3b4d0e093d/report.md` | n/a | C097 10ep gate result | complete head (100 lines) |
| `autoresearch-evidence` C098/C097 `acc_tag_matrix.json` + `b0_acc_tag_matrix.json` (P0/P3) | git branch `autoresearch-evidence` @ `04123d535c8b` | raw per-task matrices (I/R/D decomposition) | complete matrices parsed |
| `autoresearch-evidence` C098/C097 `mechanism_diagnostics/diag_counts.json` | n/a | telemetry schema and activation keys | complete |
| upstream branch `candidate/H6-AR-ParetoFeature` @ `7bad8da9ab5cac79670f4a56499e4bc390668376` tarball | GitHub API tarball | user design source | downloaded complete to `_evidence_evolve_C099_01_46fc120a/upstream_pareto/` |
| upstream `research/analysis/H6_AR_PARETO_FEATURE_BRAIN_DESIGN.md` | n/a | design hypothesis and math | complete (120 lines) |
| upstream `research/analysis/H6_AR_PARETO_FEATURE_EXECUTOR_TASKBOOK.md` | n/a | executor contract (Stage 0/1, stop policy, baseline caveat) | complete (152 lines) |
| upstream `src/approach/h6_pareto_feature.py` | n/a | source to port | complete (96 lines), copied byte-identical |
| upstream `tests/test_h6_pareto_feature.py` | n/a | test contract | complete (125 lines), ported and extended |
| upstream diffs vs worktree base for `bicyc_apg.py`, `h6_invariant_ops.py`, `glia61/config.py`, `pgq_state.py` | n/a | integration points | complete diff inspected |
| worktree `src/approach/bicyc_lebt.py` | blob `78282ea8ec78` | `_distill_routed`, `distill_bidirectional`, create/adapt paths | partial: lines 560–679, 890–1024, 1024–1243 |
| worktree `src/approach/bicyc_apg.py` | blob `3bac07cdc8b4` | `train_backbone`, `_route_features`, proposal record, `_apg_emit` | partial: lines 330–449, 505–590, 815–1102 + grep |
| worktree `src/approach/bicyc.py` | blob `5882c77dec17` | loss/optimizer/readout/create_distributions | partial: lines 200–440, 500–775 |
| worktree `src/approach/h6_invariant_ops.py` | blob `ce47d75e0a72` | config dataclass, hooks facade, amap_separability_loss | partial: lines 1–165, 1020–1170 |
| worktree `src/approach/glia61/config.py` | blob `688d87039901` | H6-AR flag table / variant ids | complete (379 lines) |
| worktree `src/approach/h6_c074_ttfc.py` | blob `76de9aac2ba6` | parent readout flag/kill-switch convention | complete (157 lines) |
| worktree `src/approach/criterions/ce.py` | blob `fc214479547f` | CE head implementation | complete (23 lines) |
| worktree `src/approach/pgq_state.py` | blob `4ff70021c9b5` | variant→QMC mode map | partial: header/map lines 30–45 |
| worktree `src/approach/bicyc_lebt_apg.py` | blob `2f9d6b0163fe` | init config wiring, post_train_process telemetry | partial: lines 62–211, 420–520, 590–703 |
| worktree `fsccl74/run_h6_reset.py` | blob `c1334a721121` | runner optimizer/LR config | partial: grep + lines 150–170, 410–430 |
| worktree `src/datasets/dataset_config.py` | blob `93982ecf518d` | CIFAR100 train/val transforms | partial: lines 1–160 |
| prior card `C076-impl.md`, `C076/scientific_fields.json`, `C076/research_spec.md`, `C076/research_evidence.md` (worktree `evolve_C075_..._v2_g1`) | n/a | format reference only | partial read |

### Missing / stale / unread

- No live re-read of `task.memory_live_path` (`RESEARCH_KNOWLEDGE.md`) was
  needed: claim recorded `memory_freshness.stale=false` and live knowledge sha
  equals the snapshot sha above.
- `CANDIDATE_HISTORY.md` snapshot index ends at the rows visible up to C094;
  C095–C098 status came from `candidate_history.json` (10 entries) and
  `verify/` + evidence branch.
- No external literature search was performed; novelty check uses the local
  mechanism fingerprint snapshot + archives (same basis as Controller memory).
- `mechanism_fingerprints.json` and large source files were read selectively
  (see Extent column); no claim of full line-by-line read.
- Prior worktree snapshots `evolve_C095_...` were present only at C074 base
  content, so C095/C096 implementation files were not available for direct
  reading; only their bundle summaries in `_evidence_evolve_C097_...` and
  archive/fingerprint records were used (attributed as history).

## 2. Source facts used by the design

- Shared feature routing (`bicyc_apg.py:385-435`): for `t>0` and when the APG
  gate is open, `features_cls = route_gradient(features, P)` (CE/AC plastic
  path) and `features_kd = features.view_as(features)` (identity backward KD
  path). `GradientPrecondition` in `apg_geometry.py:412-422` routes the
  feature gradient by `P`.
- Loss composition (`bicyc_apg.py:925-952`): `cls_loss, logits = criterion(features_cls, targets)`;
  `total_loss, kd_loss = distill_bidirectional(..., features=features_kd, ...)`;
  optional `alpha * loss_ac(features_cls, beta)`; then `total_loss.backward()`
  and one global `clip_grad_norm_(flat_params, 1.0)` over model+criterion+
  distiller+adapter (`flat_params` built at `bicyc_apg.py:858-859`).
- Routed KD anatomy (`bicyc_lebt.py:1024-1224`): `z_new = features`;
  `z_old_hat = D_g(z_new)` (depends on `features`); `z_new_hat = A_g(z_old)`;
  `L_new2old = F.mse_loss(z_old_hat, z_old)` (the only routed term whose
  target is not detached w.r.t. `features`); `L_old2new = F.mse_loss(z_new_hat, z_new.detach())`;
  `L_cycle_new` uses `A_g(z_old_hat.detach()) - z_new.detach()`; `L_cycle_old`
  uses `D_g(z_new_hat.detach()) - z_old.detach()`; `L_pair` uses detached
  `z_new`; `L_engram` acts on `A_g`; `lambda_bi=2.95` multiplies
  `(L_new2old + L_old2new)` plus cycle/pair terms.
- Config (`glia61/config.py:354-362`): H6-AR enables `QMC-GC`
  (`qmc_gaussian_closure`), `whitened_centers_fisher` basis, adaptive rank
  `[2,12]`, `use_amap_separability_apg`, `use_apg_support_refresh`,
  `use_two_view_flip_consistent_readout`. `FROZEN_H6_EFF` hash is asserted
  unchanged `2d93f81d...b287`.
- Baseline facts (attributed): C098 10ep seed0 canonical deltas P0
  `+1.950/+0.760/+1.760`, coverage 8/10 (uncovered t5, t9); P3
  `+1.630/+0.911/+0.520`, coverage 15/20 (uncovered t5, t8, t13, t14, t19);
  gate fail only `coverage P3 seed0 15/20 < 16/20`. C097 10ep deltas P0
  `+1.670/+0.724/+1.490` cov 7/10; P3 `+1.960/+1.053/+0.470` cov 15/20; gate
  fail coverage P0 7/10 & P3 15/20. C096 P3 taskwise I/R/D from manual
  research (t8 +3.0/−4.4/−1.4; t10 −2.0/+1.8/−0.2; t13 +2.6/−4.8/−2.2;
  t14 −4.2/+1.8/−2.4; t19 −3.6/0.0/−3.6).
- C089 P3 APG feature probe (attributed from knowledge archive C092/C094):
  `grad_cls_norm_before ~0.01` vs `grad_distill_norm_before ~0.08-0.12` on
  LEBT-active tasks; private (distiller+adapter) parameter gradient norm
  dominates shared blocks (e.g. t13 backbone 46.7 / classifier 11.7 /
  distiller 177.2 / adapter 86.3, clip scale ~0.005).
- C096/C074 taskwise decomposition from `acc_tag` matrices: two failure
  shapes coexist (acquisition-shaped diagonal deficits vs relative-retention
  collapse); full matrices are in evidence bundle C098/C097 (parsed).

## 3. Novelty and mechanism-level dedup (7 fields)

| field | C099 |
|---|---|
| failure_source | Additive composition of routed CE and identity-path KD feature gradients at the shared 64-D tensor; when `<g_c,g_k> < 0` the sum cancels descent directions on both acquisition and retention objectives (KD dominates CE in norm on LEBT tasks) |
| core_hypothesis | A norm-preserving minimum-norm convex combination (two-objective MGDA) of the two conflicting feature gradients restores a common first-order descent direction without changing the combined gradient norm, improving weak-task acquisition while protecting relative retention |
| intervened_mechanism | `bicyc_apg.train_backbone`: feature-tensor hook on `features` after CE/KD/AC computation; `pareto_feature_merge` from new `h6_pareto_feature.py`; config flag `use_pareto_feature_merge` on H6-AR (+ alias H6-AR-PARETO) |
| key_math_change | `g_in -> g_in - g_c - g_k + g_new`, with `g_new = g_p ||g_c+g_k||/||g_p||`, `g_p = a g_c + (1-a) g_k`, `a = (||g_k||^2 - <g_c,g_k>)/||g_c-g_k||^2` when `<g_c,g_k><0`, identity otherwise; degenerate/antiparallel fallback to sum |
| expected_path | Conflict batches get a non-negative-dot direction for both objectives at fixed norm -> CE acquisition not cancelled by KD (I on P3 t14/t19, P0 t9) and KD retention gradient not cancelled by CE (R on P3 t8/t13) -> lifted coverage with six positive deltas |
| falsifying_prediction | Low conflict rate (pareto_active≈0), or active merges with norm ratio≈1 and non-negative dots yet any of six signed deltas ≤ 0 / coverage below 8/10 P0 or 16/20 P3, or t8/t13 relative retention worsens / d_F_last drops |
| verification_result | Engineering verified locally (10/10 new tests; AST ok; imports ok) and on server CPU (see §5 / `mechanism_fingerprint.verification_result`); formal 10ep/30ep/200ep Controller experiments pending |

Nearest prior mechanisms checked (no duplicate):

- **C065 FGC**: per-sample orthogonal projection of the KD feature gradient
  onto the acquisition gradient (removes conflicting component per sample);
  C099 uses the batch tensor gradient, convex-hull minimum-norm solution with
  positive dot against both objectives and norm preservation.
- **C093 DABC**: shared/private block clip reallocation; C099 leaves clip and
  private gradients untouched.
- **C094 MRAA / C095 MRAA-CC / C096 control**: additive angular anchor and
  cardinality scaling; different objective, different gradient equation.
- **C097 SGNA / C098 GSG**: scale-gauge anchor rescaling / gauge-consistent
  APG separability gate; both modify existing scalar terms, not the CE+KD
  feature-vector composition.
- **C045/C081/C083** (anchor bypass/metric/subspace release), **C054**
  (tangent precision), **C041** (angular old-prototype softmax), **C051**
  (per-sample anchor weights): none arbitrates the CE/KD direction sum.

## 4. Manual research mapping (evidence-level)

- Requirements 1–5 in `research_spec.md` §10 are mapped to C099 features and
  tests; the only conflict is the upstream taskbook's separate-variant
  instruction vs Controller's stable `H6-AR` runtime contract, resolved by
  enabling the flag on `H6-AR` and keeping `H6-AR-PARETO` as an alias.
- Baseline identity caveat (B0-H6WEIGHT vs Official-B0) is preserved and
  repeated in the bundle notes; no promotion claim is made.

## 5. Verification evidence (this round)

- Local AST parse: all changed/added Python files parse (rc=0).
- Local import: `approach.bicyc_lebt_apg`, `approach.bicyc_apg`,
  `approach.h6_pareto_feature` import OK.
- Local new tests: `tests/test_h6_pareto_feature.py` 10/10 OK (`Ran 10 tests`,
  `OK`, rc=0); local `test_h6_invariant_ops.py` 29/29 OK.
- Server CPU (independent fresh dir `/tmp/h6_c099task_c099_r1`, exact base
  `d7f2b93c` git archive + 11-file payload overlay): payload SHA256 0
  mismatches; remote AST rc=0; `test_h6_pareto_feature` 10/10 OK rc=0; 16-module
  related regression 112/112 OK rc=0; remote dir removed rc=0. Evidence:
  `_evidence_evolve_C099_01_46fc120a/server_test_C099_r1.json` (and final
  re-verification `server_test_C099_r2.json` on the final payload).
