# AUTORESEARCH_REPAIR_REPORT — H6 Continuous Autoresearch Reliability Repair

Date: 2026-12-22 (UTC ~04:24 at writing). Branch:
`executor/h6-reliability-repair`; base `executor/h6-continuous`; PR **#64**
(https://github.com/HUX3273/glial-bicyc/pull/64).

Repair commits on the PR branch:

| commit | content |
|---|---|
| `b0683a4` | prior H6_AR_ROOT control-checkout support (carried from ar/base) |
| `eb8ccfc` | Stage 1-5 code: v2 staged gates (`h6_rules.py`, `stage_config.json`), `h6_verify`, `stage_validate`, `h6_guard` mechanism evidence, `lifecycle` gate/retry/identity/Pareto changes, docs in tools |
| `be762d9` | Stage 9 tests (`tests/test_h6_autoresearch_reliability.py`, 29 tests) + `repair_test_log.txt` |
| `bb07c6a` | Stage 0 snapshot `C004_RUNTIME_SNAPSHOT.md`, `LONG_HORIZON_DIAGNOSTICS.md`, revised mandate/audit notes |
| (this report) | Stage 12 deliverable report (new commit on PR #64) |

Research-backbone equivalents cherry-picked onto the retained C001 anchor
source (`ar/base-v2`, parent `1a437a9`): `e07e0a9` (code), `895a1d4` (tests),
`b145835` (docs). Full test suite on `b145835` server worktree: **173 tests OK
(25.2 s)**; repair unit suite: **29 tests OK** locally; `h6_verify` v2 cache
migration on `b145835` returned `search_score=0.798412, gate_verdict=STAGE_PASSED`
and wrote `report.md` without retraining.

## 1. Stage 0 — C004 field protection (DONE, no interruption)

Full evidence in `research/h6_autoresearch/C004_RUNTIME_SNAPSHOT.md`.
At snapshot (04:15Z):

* Outer lifecycle PID 45256 (started 04:13:01Z from `autoresearch-lifecycle/admin_wt`
  with `H6_AR_ROOT=main repo`), inner controller PID 53760, codex worker PID 80312,
  sync watcher PID 6168.
* C004 `stage10_running`, run `a62438633d24416db9d7fe83964bd792`, branch
  `ar/C004-10ep`, HEAD `729086197652`, clean worktree; 30/200ep not queued.
* C004 trial #1 verify was in progress (2/4 cells had summaries: P0 s0/s1 done;
  P3 s0/s1 still running on server; no verify artifact written yet; 0 trials
  recorded).
* No process was killed, no worktree touched, no config/branch reset. All repair
  code was developed in a separate worktree (`autoresearch-lifecycle/repair_wt`)
  and tested in separate commit/worktree (`ar/base-v2`).

C004 continuing status at report writing (04:24Z): still `stage10_running`,
verify PID 45296 active; C004 keeps its original code SHA `7290861` and legacy
10ep boundary. Deployment of the repaired controller and state will happen only
after its current experiment/run reaches a safe boundary; C004 results will be
archived with their original SHA/config and not reinterpreted.

## 2. Stage 1 — Staged gates (10ep screening / 30ep confirmation / 200ep acceptance)

Implemented in `tools/autoresearch/h6_rules.py`, `stage_config.json` (`schema_version: 2`,
`gates`), and used by `h6_verify.py` / `stage_validate.py` / `lifecycle.py`.

* **10ep screening:** integrity/canonical/identity OK AND no catastrophic
  degradation (`d_A_last >= -3.0 pp`, `d_A_inc >= -1.5 pp`, `d_F_last >= -3.0 pp`,
  terminal coverage >= 40% on each of P0/P3) AND positive signal (>= 1 of 6
  mean signed deltas > 0). Single slight negative metric does NOT eliminate.
* **30ep confirmation:** integrity OK AND no catastrophic degradation AND
  >= 4 of 6 mean deltas > 0 AND mean terminal coverage >= 50% on both protocols.
* **200ep final acceptance (unchanged strict science):** integrity OK AND all
  six (P0/P3 x A_last/A_inc/F_last) 2-seed paired mean signed deltas strictly > 0.
  Coverage and per-seed consistency are reported diagnostics; both seeds always
  shown.
* Thresholds documented in `stage_config.json.threshold_evidence`: derived from
  observed 10ep 2-seed spread (up to 1.16-1.27 pp on A_last/F_last) and historical
  failure magnitudes (C001 30ep P0 A_last -0.233; R376 -1.10; R371 200ep -1.247),
  i.e. 2-3x noise. No future results were used.
* Single source of truth: `stage_config.json` + `h6_rules.evaluate_gate`.
  `h6_verify` writes `gate_verdict`, `gate_reasons`, 6-dim `vector`,
  `seed_direction_consistency`, and `report.md`. Old schema-2 cached artifacts
  are migrated in-place by recomputing the v2 gate (no retraining).
* Legacy boundary: candidates whose 10ep run already started before the repair
  (C001-C004; specifically C004 live) keep `gate_policy=legacy_v1` for that 10ep
  stage only. All new candidates get `gate_policy=v2`.

## 3. Stage 2 — Algorithm failure vs infrastructure failure (DONE in code/tests)

* `h6_rules.classify_measurement_failure` + failure artifacts write
  `failure_class` in {`INFRA_RETRYING`, `EXPERIMENT_INCOMPLETE`,
  `IDENTITY_INVALID`, `RESULT_INVALID`}; `stage_validate.py` writes these classes
  on early fail and quarantines invalid result files (`result.invalid.HHMMSS.json`).
* `lifecycle.validate_loop`: any failure class retries the SAME candidate/SHA/
  protocol/budget/seed with configured backoff (`infra_policy.backoff_seconds`),
  never sets `stage30_failed`/`stage200_failed`; after `retire_after_attempts`
  logs `PAUSED_INFRA` and keeps retrying at 3600 s. Only a valid complete result
  can yield `ALGORITHM_GATE_FAILED`.
* `poll_stage10`: inner run status `error`/`blocked` or terminal status with zero
  evaluated valid trials becomes `stage10_infra_retry` (same candidate), not
  `stage10_failed`. Only terminal run with evaluated valid trials that failed
  the gate marks `ALGORITHM_GATE_FAILED`.
* Vocabularies also include `GUARD_FAILED`, `STAGE_PASSED` in `h6_rules.py`.

## 4. Stage 3 — Controller/run identity and reconciliation

* Each controller start generates unique `controller_run_id`, `pid`,
  `started_utc`, host; writes `autoresearch-lifecycle/heartbeat.json` each loop;
  uses `h6_common.pid_alive` (ctypes on Windows) plus fresh-heartbeat check
  (`<180 s`) before declaring another controller alive (stale PID reuse does not
  block takeover).
* Structured event log `autoresearch-lifecycle/events.jsonl`: every
  `controller_started`, `controller_takeover`, `startup_reconciliation`,
  `candidate_created`, `trial_evaluated`, `checkpoint_updated`,
  `validation_failure_classified`, `stage_gate_evaluated`,
  `candidate_promoted`, `candidate_algorithm_failed`, `research_accepted`, etc.
  contains ts, controller_run_id/pid, candidate, stage, code_sha, event result.
* Startup reconciliation reads state, HEAD, branch, inner run status/run_id;
  adopts matching active inner run; records conflict events
  (`conflict_other_active_run`, `conflict_branch_mismatch_for_active_inner`);
  restarts candidate as `EXPERIMENT_INCOMPLETE` only when state says
  `stage10_running` but inner run vanished with no trials.

## 5. Stage 4 — best checkpoint separation and Pareto archive

* `search_score` remains ranking only.
* New state fields: immutable `foundation_checkpoint` (clean H6 foundation
  vector seeded from baseline verify artifact), `pareto_archive` (6-dim
  non-dominated entries with per-protocol coverage, source, gate_policy, sha),
  `development_parent` (currently best eligible v2 trial), `best_checkpoint`
  retained for display/compat and updated only through the same policy.
* `h6_rules.dominates/update_pareto_archive/select_parent`:
  parent must have all six deltas >= -`checkpoint_policy.max_protocol_regression_pp`
  (1.0 pp) and >= 4 positive cells; sorted by min/mean/positive count.
  `consider_checkpoint` records every guarded kept/gate-passing trial in Pareto
  archive; a mixed huge-P0-gain/P3-regression trial with higher scalar average
  does NOT replace the parent (unit test `test_conflicting_protocol_gains_do_not_replace_parent`).
* `lineage` recorded per candidate: foundation_sha, parent_sha, parent_candidate,
  parent_vector, inherited mechanisms pointer, new mechanism hypothesis.
  Legacy/pre-repair trial entries are excluded from v2 parent selection so the
  next candidate gets a repaired harness base.

## 6. Stage 5 — Mechanism-effect evidence (beyond module activation)

* `h6_rules.evaluate_mechanism_evidence` validates an optional structured block
  in candidate cards:
  `<!-- H6_MECHANISM_EVIDENCE {"hypothesis": "...", "activation_counts": ["pgq", ...], "effect_counters": {"counter": min_value}, "falsifier": "..."} -->`
  All declared `activation_counts` must be >0 and all `effect_counters` must be
  >= minimum on every per-seed cell; missing hypothesis/falsifier or malformed
  JSON fails. This catches a declared mechanism whose counter is zero (empty op).
* `h6_guard` adds checks: `algorithm_change_present` (diff must touch
  `src/approach` for trial commits), `mechanism_effect_evidence`, plus existing
  identity pins / scope / forbidden scan / activation / canonical / unit tests.
  A trial without declared spec passes generic activation with detail
  "spec not declared" (does not block normal candidates); declared spec with
  zero contribution fails Guard. Worker guide requires the block.

## 7. Stage 6 — Policy/document cleanup

* `stage_config.json` now single truth: seeds `[0,1]`, protocols `[P0,P3]`,
  budgets 10/30/200, metric version/frozen hash unchanged; added `gates`,
  `threshold_evidence`, `checkpoint_policy`, `infra_policy`, `h6_rules.py`
  added to protected pins.
* Revised `CONTINUOUS_AUTORESEARCH_MANDATE.md` (v2 gates, 12-delta score,
  Pareto, failure classes, lineage) and `WORKER_GUIDE.md` (v2 gates, mechanism
  block, long-horizon prediction); `BASE_FOUNDATION_AUDIT.md` marked historical;
  lifecycle/stage_validate docstrings corrected (2-seed, 4 cells).
* No remaining active text says seeds 0,1,2 or P0-P3 four protocols; remaining
  mentions refer to historical records and are marked superseded.

## 8. Stage 7 — Two-seed reporting

* `h6_rules.format_two_seed_report` writes `report.md` next to every verify and
  validation result: B0 and candidate per seed, paired deltas, 2-seed mean,
  seed-direction consistency, per-seed coverage, code SHA, manifest hash,
  config sha256, result sha256, gate verdict/reasons, and explicit statistical
  caveat (two seeds satisfy the pre-registered engineering rule, not broad
  statistical significance/seed robustness). `stage_validate` result includes
  `config_sha256`; verify includes config/result hashes in report meta.

## 9. Stage 8 — Long-horizon mechanism diagnostics

`research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md` added with operator
composition formulation `S_{t+1}=T_t(S_t,Δθ_t)`, `S_T=T_{T-1}∘...∘T_0(S_0)`,
six concrete candidate-level observable predictions (`ΔD_old-support < 0`,
`ΔE_transport-composition < 0`, A-map contraction, LEBT basis drift, APG
exposure interaction, task-age tail curve), measurement definitions, report
columns, separation training-time telemetry vs offline held-out diagnostics,
and no-replay rule. Worker guide requires one such falsifiable prediction per
candidate. Not blocking current C004; no new external controller/learner.

## 10. Stage 9 — Tests and verification status

* New suite `tests/test_h6_autoresearch_reliability.py`: **29 tests OK**
  covering: 10ep slight negative passes, catastrophic degradation/coverage fails,
  no-positive fails, 30ep 4-of-6/coverage, 200ep all-six passes, one negative
  fails, P0 pass/P3 fail, missing seed/protocol incomplete, variant/frozen-hash
  identity invalid, non-finite result invalid, legacy policy, infra
  classification, migration tags, conflicting protocol gains don't replace
  parent, positive candidate replaces parent, dominated ignored, mechanism
  evidence zero counter fails/nonzero passes/missing spec passes/missing
  falsifier fails, config consistency, report caveat, simulated validate_loop
  retries two INFRA failures then advances to stage200 without algorithm failure.
  Log: `research/h6_autoresearch/repair_test_log.txt` (local); full server test
  suite 173 tests OK on `b145835` (see above).
* Verified behaviors: gate rules, cache migration, report generation, state
  migration/Pareto, guard mechanism validator, validate_loop retry simulation,
  full existing unit tests on server.
* Not yet verified on live server: an end-to-end new v2 candidate run through
  10ep verify/guard/30ep/200ep with the repaired controller (will occur from C005),
  live heartbeat/takeover on a restarted controller (unit-level logic only), and
  actual GPU timing unchanged. These are explicitly pending, not claimed.

## 11. State machine before/after

Before:
```
new -> stage10_launching -> stage10_running --(strict 6-win gate)--> stage30_running
   -> stage30_failed (after 2 attempts, including infra faults)
   -> stage200_running -> accepted / stage200_failed
best_checkpoint = max(search_score, scalar) ; no Pareto/lineage/failure classes
```

After (v2):
```
new(v2, parent=Pareto-selected/development_parent, lineage)
  -> stage10_running -> trial_evaluated {STAGE_PASSED|ALGORITHM_GATE_FAILED|...}
     | failure -> stage10_infra_retry (same candidate, backoff, never algorithm fail)
     | gate pass -> stop/archive -> stage30_running
  -> stage30_confirmation -> failure classes retry same candidate forever/backoff
     | ALGORITHM_GATE_FAILED -> stage30_failed -> next candidate (Cxxx+1, direction rotated)
     | STAGE_PASSED -> stage200_running
  -> stage200_final_acceptance -> STAGE_PASSED -> accepted/RESEARCH_ACCEPTED
                                 | ALGORITHM_GATE_FAILED -> stage200_failed -> next candidate
State adds: controller_run_id/heartbeat, gate_policy, lineage, pareto_archive,
foundation_checkpoint, development_parent, stage_status, infra_retry_count,
structured events.jsonl. C004 keeps legacy_v1 for its already-started 10ep.
```

## 12. Impact on C004 / effective candidate

* C004 unaffected: original SHA/config, running processes untouched; legacy
  policy preserved for its 10ep stage; results archived as-is.
* New v2 rules become effective for the **first newly created candidate after
  the repaired harness is deployed to the research base** (planned **C005**,
  parent repaired base `ar/base-v2@b145835` / new base commit after report,
  direction A `a_map_continuity` by least-used rotation). Deployment is pending
  the C004 safe boundary and will be announced separately; it is not silently
  applied to an active stage.
* Continuous iteration remains unbounded: no max candidates; 200ep six-condition
  strict acceptance unchanged; failure analysis feeds next candidate.

## 13. Known limitations / honest boundaries

* Two-seed evidence remains an engineering acceptance rule, not statistical
  significance proof; caveat is embedded in every report.
* Mechanism effect validation depends on declared `effect_counters`; remote
  runner currently exposes generic diag counters (`pgq`, `pgq_eval`, `lebt`,
  `apg`) — candidate-specific counters require the worker to emit them into diag
  logs; without declaration guard only verifies activation + algorithm change.
* Repair branch base lacks the C001 anchor source (clean foundation); the
  retained anchor + repair combination is on `ar/base-v2` (`b145835`).
* Pending live deployment and C004 completion; PR #64 open for review.
