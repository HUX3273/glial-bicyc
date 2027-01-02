## Startup Read Manifest (this attempt)

| Item | Location / ref | Version / time | Purpose | Read |
| --- | --- | --- | --- | --- |
| Task contract + claim result | `_claim_C143.json` (task `evolve_C143_02_f0b27b57`, attempt 2, gen 1, failed ref C142, sibling C141) | created 2027-01-02T05:31:35Z, claimed ~13:33 GMT+8 | constraints / queue / gates / output_schema / agent_feedback | full JSON selected fields |
| Memory snapshot | `glial-bicyc/autoresearch-lifecycle/memory_snapshots/ms_2526079a7e0fc9bc/` | snapshot id ms_2526079a7e0fc9bc, stale=false, frontier sha256 `1a58d910d72a799bb480bedb90ae35afee6ece7b09b273e4c127939a7abcab51` | history / anti-repeat | RESEARCH_CONSTITUTION.md (full), H6_CURRENT_ARCHITECTURE.md (full), RESEARCH_KNOWLEDGE.md (frontier + verified findings + falsified + lessons + do-not-repeat sections), task.research_frontier inline block |
| Postmortem / sibling failures | `task.postmortem` + `task.sibling_failure_summary` (C142 TRI sha 2c923832515f, C141 PRN sha 3c5a7afd9ed2) | 30ep seed0 ALGORITHM_GATE_FAILED | raw evidence / historical hypotheses | full failure_context and summaries |
| Base source tree | worktree `evolve_C143_02_f0b27b57_g1` / `_v2_g1` at `f891b292a349df6fb075b4d0cf00d4db6b33f56c` (tree-identical to `5012e8776c` = C120 + harness `24678f06be47`) | base sha f891b292 | source | `src/approach/bicyc.py` (create_distributions 550-594, adapt_distributions 596-662, shrink_cov/norm_cov 747-761, train_loop covs_inverted 350-367, eval 682-745), `src/approach/bicyc_lebt.py` (C131-stack port from `ar/C131-10ep` 32e8ad6e7: create_distributions 936-1074, _adapt_unrouted_quadrature 730-902, _adapt_routed 1293-1724), `src/approach/glia61/config.py` 330-383, `src/approach/h6_invariant_ops.py` 140-190, `src/approach/h6_c131_mgo.py` (full), `src/approach/h6_c122_avp.py` (hash-verified verbatim copy) |
| Development-parent ancestry | `ar/C131-10ep` 32e8ad6e7; diffs vs C120 98630fa47 | 2027-01-01 | source / provenance | diff of bicyc_lebt.py, glia61/config.py, h6_invariant_ops.py; h6_c122_avp.py hash 9d8b1b840861, h6_c131_mgo.py hash 618ee0f1825c |
| Prior attempt-1 evidence (rejected by Controller for non-numeric effect_counters, worktrees removed) | `_evidence_evolve_C143_01_9f49e631/bundle_submitted.json`, `server_test_C143_r1.json`, `server_test_C144_r1.json` | 2027-01-02 13:30 | prior design record / schema feedback | full JSON fields (design, telemetry names, prior test names); code re-implemented from scratch |
| Literature / mechanism check | snapshot `RESEARCH_KNOWLEDGE.md` C140 200ep findings, C141/C142 postmortems, mechanism_fingerprints via frontier indexes | 2027-01-02 | historical hypotheses / novelty | relevant entries only |

Missing / not read: C141/C142 source and raw per-task matrices (only postmortem/frontier summaries quoted; original worktrees unavailable); `knowledge_archive/<cid>.md` files not opened; `directions/` briefs not read (binding false); `mechanism_fingerprints.json` full 206KB not read exhaustively (frontier index used). Snapshot freshness verified `stale=false` with pinned frontier hash equal to live memory at task creation.
# C144 BTCD — research evidence


## Evidence chain

### 1. Failed references (30ep seed-0 confirmation, genuine ALGORITHM_GATE_FAILED, not crashes)
- **C142 TRI** (sha `2c923832515f`): P0 `+1.1976, +1.3400, -2.2500`, coverage 8/10; P3 `+1.4825, +1.9600, -3.0100`, coverage 11/20.
- **C141 PRN** (sha `3c5a7afd9ed2`): P0 `-3.6799, -0.3100, -10.8100`, coverage 7/10; P3 `-1.1832, +1.0200, -9.8800`, coverage 11/20.
- Both passed 10ep and failed 30ep with negative `d_F_last`; the retention surplus carried by the aged radial geometry must be preserved.

### 2. Offline state facts (archived C076 200ep P3 seed0 task-19 state)
- old-old prototype mean cosine 0.593, old-newborn cosine 0.677; newborn queries captured by old classes 121/250; median newborn decision margin 0.006;
- last-boundary old prototype relative displacement 0.795, cos(pre, mid) 0.694 (~46 deg rotation per boundary), per-boundary covariance trace ratio 1.067;
- newborn prototype estimator is near-optimal on held-out data (train-mean 0.488 vs 25-sample val-mean 0.454; val-split covariance 0.365 vs train covariance 0.488), so the deficit is a competition/representation problem, not estimator noise;
- offline replays (C140): removing the aged constant 0.488 -> 0.708; newborn radial parity 0.488 -> 0.552; all-Euclidean 0.516.

### 3. Source facts (files actually read, see manifest)
- Boundary refit loops `bicyc_lebt.Appr._adapt_unrouted_quadrature` (lines 730-902) and `_adapt_routed` (lines 1293-1724) are fitted on current-task `(z_old, z_new)` pairs only (`loss_cur = F.mse_loss(map(z_old), z_new)` plus weak affine support anchor, alpha `loss_ac`, optional margin). Neither objective contains a term measuring where transported old prototypes end up relative to the current task's classes.
- `old_means = self.means.clone()` is available before both loops; `targets` is yielded by `trn_loader`; `A_g = ctl.wrap(adapter, "A")` routes the old->new map in `_adapt_routed`, while the unrouted path uses `adapter` directly.
- `_apg_emit` is defined in the H6 APG mixins (`bicyc_lebt_apg.py` / `bicyc_apg.py`) and writes `h6_*` JSONL telemetry records; numeric fields are aggregated into `diag_counts` as the max per key.
- Development base port: `h6_c122_avp.py` sha256 `9d8b1b840861...` and `h6_c131_mgo.py` sha256 `618ee0f1825c...` copied verbatim from `ar/C131-10ep` `32e8ad6e7`.

### 4. Novelty / mechanism-level de-duplication (7-field check)
- failure_source: late-hop newborn acquisition deficit at 200ep from stored old prototypes crowded against the newborn cohort (old-newborn cosine 0.677 vs old-old 0.593; capture 121/250).
- core_hypothesis: the boundary transport refit increases old-prototype / new-class alignment beyond the old model's own alignment and drags old prototypes toward the newborn cluster; a one-sided self-calibrated hinge on that alignment increase damps the crowding at its source.
- intervened mechanism: boundary adapter refit objective in `bicyc_lebt._adapt_routed` and `_adapt_unrouted_quadrature`.
- key math change: `L_BTCD = relu(mean_{j,k} cos(A_g(mu_j), C_k^new) - mean_{j,k} cos(mu_j, C_k^old))` added to the adapter loss with weight 1.0.
- expected path: transported old prototypes stay out of the newborn cluster -> newborn capture drops -> late-hop newborn diagonal up -> terminal coverage up at 200ep.
- falsifying prediction: `btcd_hinge > 0` with no late-hop newborn diagonal gain over C131, or `d_F_last` drop > 1.0 pp at 30ep, or `btcd_hinge ~ 0` everywhere (inert).
- verification result: pending Controller formal experiments; this attempt local AST parse rc=0, server CPU fresh-dir test (12 payload files, SHA256 mismatches 0) new tests 8/8 and 17-module related regression 119/119 passed; remote dir removed.
Compared with C120/C121/C122 boundary closure variants, C140 VGR (refit early stopping), C123 OCT, C090 SNR-preserving refit, the C122 AVP and the C131 MGO stack: those change the refit optimisation/epochs/state write or distiller gate but none constrains where transported old prototypes land relative to the current task's class centroids. The targets are detached and the penalty is one-sided (zero when the transport does not increase alignment), so it cannot degrade a transport that preserves old class geometry.

## 5. Attempt-2 repair note
Controller rejected attempt 1 (`evolve_C143_01_9f49e631`) with `dual bundle rejected: H6_MECHANISM_EVIDENCE effect_counters['crb_ratio_after_mean'] must be a number`: the cards declared effect counters as descriptive strings instead of numeric minimum thresholds. Attempt 2 keeps the same scientific design and re-implements it in the fresh worktree; the card declares numeric thresholds for every effect counter, and the telemetry record emits all of them as numeric fields.
