# C096 — MRAA-CTRL research evidence

## 1. Startup Read Manifest (actual reads this session)

| Path / ref | Version / id | Category | Read | Use |
|---|---|---|---|---|
| claim result + task JSON (`_claim_C095_02.json`) | task `evolve_C095_01_8c53af7d`, gen 3, base `fc93a035577de87e73ad7814a860ec5af2c2dfea`, snapshot `ms_ff054552c8cc47eb` | constraint | parsed full JSON; all contract/gate/postmortem/manual fields read | contract, gates, failure context, manual research |
| `task.manual_research` | `MR-20261228T133132Z-558498`, `binding: true`, created 2026-12-28T13:31:32Z | user_requirements | full (requirements + operator clarification note) | R1-R6 and §5C conflict |
| `task.memory_freshness` / `task.research_frontier` | stale=false, frontier sha `b7cb5cf8...a6ee71` | constraint | full | freshness, frontier index (not directive) |
| snapshot `RESEARCH_CONSTITUTION.md` | `ms_ff054552c8cc47eb` | constraint | full | immutable constraints |
| snapshot `H6_CURRENT_ARCHITECTURE.md` | `ms_ff054552c8cc47eb` | navigation | full | module map |
| snapshot `RESEARCH_KNOWLEDGE.md` | `ms_ff054552c8cc47eb` | historical hypotheses | full (117 lines) | verified findings, open questions, do-not-repeat |
| snapshot `knowledge_archive/C094.md`, `C093.md` | `ms_ff054552c8cc47eb` | historical hypotheses | full | failed reference and sibling design knowledge |
| snapshot `CANDIDATE_HISTORY.md` | `ms_ff054552c8cc47eb` | historical index | tail (C093/C094 rows and lineage) | parent/failed candidate identity |
| snapshot `mechanism_fingerprints.json` | `ms_ff054552c8cc47eb` | historical fingerprints | selective (`C093`, `C094`, `C095`, `C096` entries) | mechanism-level dedup |
| C094 evidence bundle `research/h6_autoresearch/candidates/C094/10ep/` | `autoresearch-evidence` commit `a0d50337a1275068f99245f5f275a26adc0ee697` | raw evidence | `report.md` full; `result.json` key fields; `acc_tag_matrix.json` / `b0_acc_tag_matrix.json` P0/P3 seed0 full parsed; `diag_counts.json` relevant MRAA/LEBT fields | exact metrics, taskwise decomposition, activation counters |
| `research/analysis/H6_AR_MRAA_CC_BRAIN_DESIGN.md`, `..._EXECUTOR_TASKBOOK.md` | branch `candidate/H6-AR-MRAA-CC` @ `26ffb626272d717d743cc2a65c8a685054663fdd` | user_requirements / design | full | C095 formula, taskbook, stop policy, operator clarification |
| branch C094 deliverables `candidate_cards/C094-impl.md`, `variants/C094/{research_spec.md,research_evidence.md,research_pseudocode.md,scientific_fields.json}` | `26ffb626` | historical design | full | MRAA base semantics and verification contract |
| branch source diff `fc93a035..26ffb626 -- src/approach tests` | `26ffb626` | source | full | C094/C095 base implementation reference |
| worktree B base source `src/approach/{bicyc_lebt.py,bicyc_lebt_apg.py,glia61/config.py,h6_invariant_ops.py,pgq_state.py}` | `fc93a035` | source | selective sections (imports, `_distill_routed`, `post_train_process`, config tables, dataclass tail, variant map) | hook placement, config identity |
| `_controller_wt/tools/autoresearch/{lifecycle.py,session_agent.py,native_agent.py,h6_guard.py}` | local controller worktree `b54ff770` | constraint | selective preflight/validation sections | mutable scope, forbidden patterns, changed_files rule |
| `stage_config.json` (`mutable_scope`) | base `fc93a035` | constraint | selective | allowed paths |
| `服务器使用手册.txt`, `_run_server_cpu_test_c093.py` | local workspace | tooling | head / full | server CPU test procedure |

Missing / not read: `task.agent_feedback` is null; earlier `CANDIDATE_HISTORY.md`
rows and other `knowledge_archive/*.md` not read; C094 raw per-batch telemetry
JSONL is not present in the immutable evidence bundle; live memory file not read
separately because the task snapshot matches live memory (stale=false).

## 2. Source locations

Base `fc93a035` (worktree B):

- `src/approach/h6_c096_mraa_control.py` (new): `flag_enabled` requiring
  `use_mraa_anchor` and `use_mraa_cardinality_control`;
  `memory_referenced_anchor_control` with fixed `fixed_scale = 1.0`,
  `counterfactual_scale = (n_old/n_ref)**0.5`, loss `weight * loss_raw`,
  analytical feature-gradient norm and counterfactual norm in `torch.no_grad()`.
- `src/approach/bicyc_lebt.py`: import; `_c096_mraa_control_term` inserted before
  `_distill_routed`; call after `L_engram`; `kd = kd + _mraa_ctrl_term`.
- `src/approach/bicyc_lebt_apg.py`: task-end `h6_c096_mraa_control` telemetry
  flush in `post_train_process` after C074 TTFC block.
- `src/approach/h6_invariant_ops.py`: appended-last `use_mraa_anchor` and
  `use_mraa_cardinality_control`.
- `src/approach/glia61/config.py`: registered `H6-AR` enables both flags;
  `H6-AR-MRAA-CTRL` identical alias; ids list updated.
- `src/approach/pgq_state.py`: `VARIANT_TO_MODE["H6-AR-MRAA-CTRL"] =
  "qmc_gaussian_closure"`.
- `tests/test_h6_c096_mraa_control.py`: 16 tests covering V1-V12.

## 3. Historical evidence and mechanism-level dedup

C094 MRAA (`f8a563fa`, 10ep seed0 vs B0-H6WEIGHT, diagnostic screening):
P0 d_A_last +1.860, d_A_inc +0.756, d_F_last +1.750, coverage 8/10;
P3 d_A_last +1.580, d_A_inc +0.941, d_F_last +0.590, coverage 15/20; gate
`ALGORITHM_GATE_FAILED` only for `coverage P3 seed0 15/20 < 16/20`.
Taskwise P3: t8 I+3.0 / D-1.4 / R-4.4; t13 I+2.6 / D-2.2 / R-4.8;
t14 I-4.2 / D-2.4 / R+1.8; t19 I-3.6 / D-3.6 / R0.0.
MRAA activation: `c094_mraa_batches` 170 (P0) / 80 (P3); `c094_mraa_loss_sum`
1.503 / 3.742; `c094_mraa_pairs` 3,916,800 / 1,945,600.

C096 7-field distinction as a control:

- **failure_source**: same C094 retention shortfall; C096 isolates whether
  cardinality dilution is its cause by removing the compensation.
- **core_hypothesis**: null-control hypothesis — fixed multiplier 1.0
  reproduces C094 and does not recover the decaying MRAA feature-gradient norm.
- **intervened_mechanism**: same MRAA term in `_distill_routed` with applied
  multiplier fixed at 1.0 plus paired counterfactual telemetry.
- **key_math_change**: `L_MRAA-CTRL = 1.0 * L_MRAA`; counterfactual
  `sqrt(C/C0)` reported but not applied.
- **expected_path**: reproduces C094 trajectory and exposes the uncompensated
  gradient-norm trend for direct comparison with C095.
- **falsifying_prediction**: no decay of analytical feature-gradient norm with C,
  or C095/C096 metrics identical despite scale reaching ~1.95 late in P3.
- **verification_result**: engineering verification only; formal Gate
  verdicts Controller-owned and not yet available.

Mechanism-level novelty: C096 is intentionally not a new mechanism; it is the
paired ablation/control of C095 requested by binding manual research
`MR-20261228T133132Z-558498`. The §3 A/B independence conflict is stated
explicitly in spec §9.

## 4. Implementation evidence (this round)

- Worktree B changes are the new control module, wiring, 16 tests, and C096
  research deliverables/card; no file is shared with worktree A.
- Local AST: all 7 changed Python files parse OK.
- Local CPU unit tests: `test_h6_c096_mraa_control` 16/16 OK (rc=0, torch
  2.15.0+cpu).
- Server CPU verification (independent fresh directory, 12 payload files, SHA256
  mismatches 0, remote AST rc=0, remote dir removed rc=0):
  - round r1 (`/tmp/h6_c095_task_c096_r1`): `test_h6_c096_mraa_control` 16/16
    OK (rc=0); 15-module regression 108 tests, 107 pass, 1 pre-existing failure
    `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
    reproduced identically on pristine base `fc93a035`.
  - round r2 (`/tmp/h6_c095_task_c096_r2`): 29-module extended regression 166
    tests, 165 pass, the same single pre-existing failure;
    `test_h6_c096_mraa_control` 16/16 OK (rc=0).
  - Evidence JSON: `_evidence_evolve_C095_01_8c53af7d/server_test_C096_r1.json`
    and `server_test_C096_r2.json`. No GPU training was run by the Worker.

## 5. Manual research requirements — response (see spec §9 for detail)

- **R1** DABC stop / no radius tuning: respected.
- **R2** decompose C094 and test actionable feature: C096 is the fixed-scale
  control arm for the cardinality-dilution feature.
- **R3** MRAA-CC formula: C096 applies the formula with multiplier fixed at 1.0
  and records the counterfactual multiplier.
- **R4** direct gradient telemetry: same analytical formula and autograd checks,
  separate `c096_*` counters, explicit counterfactual gradient norm.
- **R5** Stage 0 CPU then Controller Stage 1 10ep seed0 P0/P3; baseline identity
  caveat recorded; stop on gate failure; no 30ep/200ep.
- **R6 / §5C conflict**: follows operator clarification (B is an
  ablation/control of the same MRAA-CC mechanism, not an unrelated algorithm);
  explicitly states the conflict with general §3 A/B independence in spec §9 and
  bundle `research_notes`.
