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
# C143 CRB — research evidence


## Evidence chain

### 1. Failed references (30ep seed-0 confirmation, genuine ALGORITHM_GATE_FAILED, not crashes)
- **C142 TRI** (sha `2c923832515f`): P0 `d_A_inc +1.1976, d_A_last +1.3400, d_F_last -2.2500`, coverage 8/10; P3 `+1.4825, +1.9600, -3.0100`, coverage 11/20. Passed 10ep.
- **C141 PRN** (sha `3c5a7afd9ed2`): P0 `-3.6799, -0.3100, -10.8100`, coverage 7/10; P3 `-1.1832, +1.0200, -9.8800`, coverage 11/20. Passed 10ep.
- Shared premise (aged `s_c < 1` is a free readout bias to remove) is falsified at 30ep: both removals cost 2-11 pp of `d_F_last`.

### 2. Offline state facts (archived C076 200ep P3 seed0 task-19 state, snapshot `RESEARCH_KNOWLEDGE.md` / C140 postmortem)
- deployed single-view Mahalanobis accuracy on 250 newborn validation features 0.488 (cosine 0.516, old-captured 121/250);
- aged `s_c` median 0.864 vs newborn `[1.008, 1.065, 0.995, 0.958, 0.974]`;
- radial/tangential variance ratio aged median 2.062 vs newborn `[1.228, 0.871, 1.424, 1.642, 1.403]`;
- correlation spectra otherwise identical (cond(R) aged median 88.8 vs newborn 68.9-104.7; eff. rank 34.3 vs 33.0-35.9; mean |off-diagonal| 0.095 vs 0.094);
- old-old prototype mean cosine 0.593, old-newborn 0.677, median newborn decision margin 0.006;
- offline replay on that state: newborn radial parity lifts newborn accuracy 0.488 -> 0.552; removing the aged constant lifts 0.488 -> 0.708 (but costs retention at 30ep per C141/C142); all-Euclidean 0.516; newborn P isotropic 0.080; newborn P = mean aged P 0.364;
- transport kinematics on the same state: last-boundary old prototype relative displacement 0.795, cos(pre, mid) 0.694 (~46 deg per boundary), per-boundary covariance trace ratio 1.067.

### 3. Source facts (files actually read, see manifest)
- `bicyc.Appr.train_loop` rebuilds `covs_inverted = inv(norm_cov(sym(shrink_cov(covs, 3))))` after `create_distributions` (lines 350-367), so `P_c = inv(R_c)` depends only on the shape of `Sigma_c + 3 mean(diag Sigma_c) I` and every per-class scale cancels.
- `bicyc.Appr.create_distributions` appends `means/covs/covs_raw` for the task's `num_classes_in_t` classes (lines 550-594); `bicyc_lebt.Appr.create_distributions` then calls `_pgq.on_birth(c, self.means[c], self.covs[c], t)` for the newborn rows (lines 943-963) — hence the CRB write is placed after `super()` and before the PGQ block.
- Deployed readout `bicyc.Appr.eval` computes `diff = normalize(features) - normalize(means)` and `res = diff^T covs_inverted diff` (lines 700-740), i.e. `d_c(u) = (u-m_c)^T P_c (u-m_c)` with the query-independent constant `s_c = m_c^T P_c m_c`.
- Development base port: `h6_c122_avp.py` sha256 `9d8b1b840861...` and `h6_c131_mgo.py` sha256 `618ee0f1825c...` copied verbatim from `ar/C131-10ep` `32e8ad6e7`; the three edited files receive only their C131-stack hunks plus the C143 wiring.

### 4. Novelty / mechanism-level de-duplication (7-field check)
- failure_source: late-hop newborn acquisition deficit at 200ep from cohort asymmetry of the readout class constant `s_c` (aged 0.86 vs newborn 1.00).
- core_hypothesis: equalise `s_c` from the newborn side at birth by matching the aged cohort's median radial/tangential ratio, leaving aged rows bit-identical.
- intervened mechanism: newborn rows of `self.covs` / `self.covs_raw` in `create_distributions` before PGQ birth.
- key math change: `Sigma_c' = Sigma_c + (rho_ref tau_c - rad_c) m_c m_c^T`, `rho_ref = median_{j<n_old} rad_j/tau_j`, newborn only.
- expected path: newborn `s_c` -> aged median -> newborn score parity -> late-hop newborn diagonal up -> terminal coverage up at 200ep with `d_F_last` preserved.
- falsifying prediction: active dose with `crb_sc_new_after_mean ~ crb_sc_old_median` but no late-hop newborn diagonal gain, or `d_F_last` drop > 1.0 pp at 30ep.
- verification result: pending Controller formal experiments; this attempt local AST parse rc=0, server CPU fresh-dir test (12 payload files, SHA256 mismatches 0) new tests 10/10 and 17-module related regression 119/119 passed; remote dir removed.
Compared with C142 TRI (flattened radial variance of EVERY class to tangential mean, which removes aged retention tolerance) and C141 PRN (divides `P_c` by `s_c` on aged rows), C143 rewrites only newborn rows toward the aged cohort's own ratio; the aged retention geometry is untouched. Compared with C137 CNCT (newborn correlation condition-number tempering) the target statistic and reference are different (radial/tangential ratio referenced to the aged cohort, not condition number). No other read-only historical mechanism targets the cohort radial parity from the newborn side.

## 5. Attempt-2 repair note
Controller rejected attempt 1 (`evolve_C143_01_9f49e631`) with `dual bundle rejected: H6_MECHANISM_EVIDENCE effect_counters['crb_ratio_after_mean'] must be a number`: the card declared effect counters as descriptive strings instead of numeric minimum thresholds. Attempt 2 keeps the same scientific design and re-implements it in the fresh worktree; the card declares numeric thresholds for every effect counter, and the telemetry record emits all of them as numeric fields.
