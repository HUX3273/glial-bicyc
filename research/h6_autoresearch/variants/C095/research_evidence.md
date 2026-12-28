# C095 — MRAA-CC research evidence

## 1. Startup Read Manifest (actual reads this session)

| Path / ref | Version / id | Category | Read | Use |
|---|---|---|---|---|
| claim result + task JSON (`_claim_C095_02.json`) | task `evolve_C095_01_8c53af7d`, gen 3, base `fc93a035577de87e73ad7814a860ec5af2c2dfea`, snapshot `ms_ff054552c8cc47eb` | constraint | parsed full JSON; all contract/gate/postmortem/manual fields read | contract, gates, failure context, manual research |
| `task.manual_research` | `MR-20261228T133132Z-558498`, `binding: true`, created 2026-12-28T13:31:32Z | user_requirements | full (requirements + note) | R1-R6 response below |
| `task.memory_freshness` / `task.research_frontier` | stale=false, frontier sha `b7cb5cf8...a6ee71`, live frontier matches snapshot | constraint | full | freshness, frontier index (treated as index, not directive) |
| snapshot `RESEARCH_CONSTITUTION.md` | `ms_ff054552c8cc47eb` | constraint | full | immutable constraints |
| snapshot `H6_CURRENT_ARCHITECTURE.md` | `ms_ff054552c8cc47eb` | navigation | full | module map |
| snapshot `RESEARCH_KNOWLEDGE.md` | `ms_ff054552c8cc47eb` | historical hypotheses | full (117 lines) | verified findings, open questions, do-not-repeat |
| snapshot `knowledge_archive/C094.md`, `C093.md` | `ms_ff054552c8cc47eb` | historical hypotheses | full | failed reference and sibling design knowledge |
| snapshot `CANDIDATE_HISTORY.md` | `ms_ff054552c8cc47eb` | historical index | tail (C093/C094 rows and lineage) | parent/failed candidate identity |
| snapshot `mechanism_fingerprints.json` | `ms_ff054552c8cc47eb` | historical fingerprints | selective (`C093`, `C094`, `C095`, `C096` entries) | mechanism-level dedup |
| C094 evidence bundle `research/h6_autoresearch/candidates/C094/10ep/` | `autoresearch-evidence` commit `a0d50337a1275068f99245f5f275a26adc0ee697` | raw evidence | `report.md` full; `result.json` key fields; `acc_tag_matrix.json` / `b0_acc_tag_matrix.json` P0/P3 seed0 full parsed; `diag_counts.json` relevant MRAA/LEBT fields | exact metrics, taskwise decomposition, activation counters |
| `research/analysis/H6_AR_MRAA_CC_BRAIN_DESIGN.md`, `..._EXECUTOR_TASKBOOK.md` | branch `candidate/H6-AR-MRAA-CC` @ `26ffb626272d717d743cc2a65c8a685054663fdd` (parent `f8a563fa`) | user_requirements / design | full | C095 design, formula, taskbook, stop policy |
| branch C094 deliverables `candidate_cards/C094-impl.md`, `variants/C094/{research_spec.md,research_evidence.md,research_pseudocode.md,scientific_fields.json}` | `26ffb626` (files unchanged from C094 `f8a563fa`) | historical design | full | MRAA base semantics and verification contract |
| branch source diff `fc93a035..26ffb626 -- src/approach tests` and `tests/test_h6_c094_mraa.py` | `26ffb626` | source | full | ported implementation and 15 tests |
| worktree A base source `src/approach/{bicyc_lebt.py,bicyc_lebt_apg.py,glia61/config.py,h6_invariant_ops.py,pgq_state.py}` | `fc93a035` | source | selective sections (imports, `_distill_routed`, `post_train_process`, config tables, dataclass tail, variant map) | hook placement, config identity |
| `_controller_wt/tools/autoresearch/{lifecycle.py,session_agent.py,native_agent.py,h6_guard.py}` | local controller worktree `b54ff770` | constraint | selective preflight/validation sections | mutable scope, forbidden patterns, changed_files rule |
| `stage_config.json` (`mutable_scope`) | base `fc93a035` | constraint | selective | allowed paths |
| `服务器使用手册.txt`, `_run_server_cpu_test_c093.py` | local workspace | tooling | head / full | server CPU test procedure |

Missing / not read: `task.agent_feedback` is null; `CANDIDATE_HISTORY.md` earlier rows
and other `knowledge_archive/*.md` not read (not needed for this focused port);
C094 raw per-batch `apg_s0.jsonl` / `lebt_s0.jsonl` telemetry is not present in
the immutable evidence bundle, so LEBT geometry numbers are cited from the Brain
design record and marked as such; live memory file not read separately because the
task snapshot matches live memory (stale=false).

## 2. Source locations

Base `fc93a035` (worktree A), ported branch `26ffb626`:

- `src/approach/h6_c094_mraa.py` (new): `flag_enabled` and
  `memory_referenced_anchor`; `cardinality_scale = (n_old / n_ref) ** 0.5`;
  `effective_weight = weight * cardinality_scale`; exact analytical feature
  gradient telemetry in `torch.no_grad()` (no extra backward).
- `src/approach/bicyc_lebt.py`: import at line ~62; `_c094_mraa_term` inserted
  before `_distill_routed` (~line 1027); call after `L_engram` (~line 1280);
  `kd = kd + _mraa_term` (~line 1303).
- `src/approach/bicyc_lebt_apg.py`: task-end `h6_c094_mraa` telemetry flush in
  `post_train_process` after the C074 TTFC block (~line 458).
- `src/approach/h6_invariant_ops.py`: appended-last flags `use_mraa_anchor` and
  `use_mraa_cardinality_compensation`.
- `src/approach/glia61/config.py`: registered `H6-AR` enables both flags;
  `H6-AR-MRAA` and `H6-AR-MRAA-CC` identical aliases; `candidate_h6_config_ids`
  updated.
- `src/approach/pgq_state.py`: `VARIANT_TO_MODE` maps both aliases to
  `qmc_gaussian_closure`.
- `tests/test_h6_c094_mraa.py`: 15 tests covering V1-V12.

## 3. Historical evidence and mechanism-level dedup

C094 MRAA (`f8a563fa`, 10ep seed0 vs B0-H6WEIGHT, diagnostic screening):
P0 d_A_last `+1.860`, d_A_inc `+0.756`, d_F_last `+1.750`, coverage `8/10`;
P3 d_A_last `+1.580`, d_A_inc `+0.941`, d_F_last `+0.590`, coverage `15/20`;
gate `ALGORITHM_GATE_FAILED` only for `coverage P3 seed0 15/20 < 16/20`.
Taskwise P3: t8 I+3.0 / D-1.4 / R-4.4; t13 I+2.6 / D-2.2 / R-4.8;
t14 I-4.2 / D-2.4 / R+1.8; t19 I-3.6 / D-3.6 / R0.0.
MRAA activation: `c094_mraa_batches` 170 (P0) / 80 (P3); `c094_mraa_loss_sum`
1.503 / 3.742; `c094_mraa_pairs` 3,916,800 / 1,945,600.

Sibling C093 DABC (`a951d351`, 10ep seed0): strongly active but P0 d_A_inc
-1.9737, d_A_last -2.32, coverage 1/10; P3 d_A_inc -3.1964, d_A_last -2.43,
coverage 6/20; rejected. Manual round confirms DABC should stop without radius
tuning.

C095's 7-field distinction:

- **failure_source**: MRAA feature-gradient norm dilution as old-class count
  grows, distinct from DABC's update-budget coupling and from C089-C092
  operator/margin/reference edits.
- **core_hypothesis**: class-averaged cosine-profile residual gradient decays
  ~`1/sqrt(C)`; state-derived `sqrt(C/C0)` restores it.
- **intervened_mechanism**: scalar rescaling of the existing MRAA term in
  `_distill_routed` plus analytic gradient telemetry; no clipping/optimizer/
  transport/readout change.
- **key_math_change**: `L_MRAA -> sqrt(C/C0) * L_MRAA` with run-fixed `C0`.
- **expected_path**: late P3 retention cells t8/t13 and F_last improve without
  immediate acquisition loss if compensation is correctly dosed.
- **falsifying_prediction**: inert; any six delta <= 0; coverage < 8/10 or
  < 16/20; late retention cells unchanged while aggregates move; or gradient
  norm does not decay in the fixed-scale control.
- **verification_result**: engineering verification only in this round; formal
  10ep/30ep/200ep Gate verdicts are Controller-owned and not yet available.

Mechanism-level novelty vs history: C094 is the direct parent and shares the
base objective, but C095 adds a new causal variable (cardinality scaling) and a
new direct gradient-norm observable; this is a legitimate extension under the
manual research requirement, not a renamed revival of a failed design. Other
checked families: C020-C023 D-direction target edits; C081/C083/C091 anchor
operator/mask edits; C092 one-sided competition hinge; C051 per-sample anchor
reweighting; C065 gradient projection; C063/C064 parameter anchor / KD ramp;
C093 DABC clip-budget split. None changes the cardinality scaling of MRAA.

## 4. Implementation evidence (this round)

- Ported source/tests from `26ffb626` onto `fc93a035`; worktree A changes are
  exactly the ported files plus C095 research deliverables/card.
- Local AST: all 7 changed Python files parse OK.
- Local CPU unit tests: `test_h6_c094_mraa` 15/15 OK (rc=0, torch 2.15.0+cpu).
- Server CPU verification (independent fresh directory, 12 payload files, SHA256
  mismatches 0, remote AST rc=0, remote dir removed rc=0):
  - round r1 (`/tmp/h6_c095_task_c095_r1`): `test_h6_c094_mraa` 15/15 OK (rc=0);
    15-module regression 108 tests, 107 pass, 1 pre-existing failure
    `test_h6_ar_foundation::test_variant_registered_and_equal_to_clean_foundation`
    reproduced identically on pristine base `fc93a035`.
  - round r2 (`/tmp/h6_c095_task_c095_r2`): 29-module extended regression
    (all existing test modules except the known-hanging reliability suite) 166
    tests, 165 pass, the same single pre-existing failure; `test_h6_c094_mraa`
    15/15 OK (rc=0).
  - Evidence JSON: `_evidence_evolve_C095_01_8c53af7d/server_test_C095_r1.json`
    and `server_test_C095_r2.json`. No GPU training was run by the Worker.

## 5. Manual research requirements — response (see spec §9 for detail)

- **R1** DABC stop / no radius tuning: respected; C095 does not touch clipping.
- **R2** decompose C094 and test an actionable feature: MRAA cardinality dilution
  of the feature gradient; taskwise t8/t13/t14/t19 decomposition recorded.
- **R3** exact `sqrt(C/C0)` formula, no tuned parameter/protocol literal:
  implemented and tested.
- **R4** exact analytical feature-gradient telemetry without extra backward:
  implemented and checked against autograd.
- **R5** Stage 0 CPU validation then Controller Stage 1 10ep seed0 P0/P3;
  baseline identity caveat recorded; stop on any gate failure; no 30ep/200ep.
- **R6** no parallel algorithm: Candidate A is the requested faithful port;
  Candidate B is the paired fixed-unit ablation control. The §3 A/B independence
  tension is stated explicitly in C096 §5C and in both bundle `research_notes`.
