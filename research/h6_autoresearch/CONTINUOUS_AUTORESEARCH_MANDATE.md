> **2026-12-22 ENM-1 (Executor-native migration, supersedes §2 inner-loop wording):**
> The Codex-specific worker (`codex-autoresearch` / `codex exec`) has been
> replaced by `tools/autoresearch/native_agent.py` invoking the Executor's
> own headless Agent CLI with a structured input/output contract. The Agent
> owns research reasoning and implementation; the Controller owns Git identity,
> registered experiments, gates, evidence sync and final acceptance. Persistent
> scientific memory (`RESEARCH_CONSTITUTION.md`, `H6_CURRENT_ARCHITECTURE.md`,
> `RESEARCH_KNOWLEDGE.md`, `CANDIDATE_HISTORY.md`) is loaded each invocation
> and updated with validated postmortem increments. See
> `ENM1_MIGRATION_REPORT_20261222.md` and `AUTORESEARCH_STATE_MACHINE_POLICY_V4_20261222.md`.

> **2026-12-22 POLICY v3 (supersedes seed wording below):** Stage-dependent
> seed budget — 10ep: seed 0 only (P0/P3 = 2 cells); 30ep: seed 0 only
> (2 cells); 200ep: seeds 0 and 1 (4 cells). Seed 1 is prohibited at
> 10ep/30ep; seed 2/3 prohibited everywhere. Every completed or failed stage
> exports a complete evidence bundle to GitHub branch `autoresearch-evidence`
> and must pass remote read-back verification before the lifecycle advances
> (`SYNC_PENDING` + retry otherwise). See
> `STAGE_SEED_AND_EVIDENCE_POLICY_V3_20261222.md`. Historical two-seed
> 10ep/30ep results (C001-C005) remain under their original policy and are
> not reinterpreted; C005 30ep recovered evidence is published under the
> historical label.

# H6 Continuous Autoresearch — Execution Mandate (formal)

Adopted 2026-12-21 on `executor/h6-continuous` as the persistent execution
specification for the autonomous H6 protocol-generalization research. It
operationalizes the Brain handoff in `research/H6_AUTORESEARCH_FOUNDATION.md`
and `executor/H6_AUTORESEARCH_FOUNDATION_HANDOFF.md` (PR #63).

## 1. Goal and only stop condition

Find an H6-internal algorithmic change that, at 200 epochs/task with seeds
0 and 1 ONLY (2-seed policy, effective 2026-12-22; seed 2 prohibited), strictly beats the protocol/budget/seed-matched official **B0-H6WEIGHT**
(`lambda_bi=2.95`) on every metric of every registered protocol:

* `A_last(candidate) > A_last(B0)`
* `A_inc(candidate) > A_inc(B0)`
* `F_last(candidate) < F_last(B0)`

Registered protocols in this repository are exactly **P0** (T10: 10×10) and
**P3** (T20: 20×5) per `research/EXPERIMENT_PROTOCOL.md` §1. P1/P2 labels were
withdrawn (R144) and do not exist here; the acceptance set is therefore
2 protocols × 3 metrics = **6 protocol–metric conditions** at each budget.
The research status becomes `RESEARCH_ACCEPTED` **only** when all 6 pass at
200ep for the two-seed paired means (and the 70% terminal per-task coverage gate
of §9.4 holds on both protocols). There is no fixed iteration limit and no
fixed candidate limit; a failed candidate never ends the research.

## 2. Architecture

* **Inner loop — codex-autoresearch** (`~/.agents/skills/codex-autoresearch`,
  commit `0089369`): Git-backed experiments on one candidate branch
  (`ar/Cxxx-10ep`). One iteration = one coherent hypothesis → edits in scope →
  `finish` → control script commits, runs Verify, runs Guard on improvement,
  keeps or reverts, appends `autoresearch-results/events.jsonl`.
* **Verify** (`tools/autoresearch/h6_verify.py`): real 10ep screen, seeds 0,1,
  P0+P3 (4 cells), variant `H6-AR` on the GPU server; canonical
  `official_metrics.py` over raw `acc_tag` matrices; `search_score` = mean of
  the 12 signed deltas (P0/P3 x seeds 0,1 x `d_A_last`, `d_A_inc`,
  `d_F_last = B0_F − cand_F`); used ONLY for ranking and keep/revert, never
  as a gate or parent-selection criterion. Full per-seed results, matrices,
  per-task terminal deltas and provenance are stored under
  `autoresearch-lifecycle/verify/<sha>/` plus a two-seed `report.md`.
* **Guard** (`tools/autoresearch/h6_guard.py`): identity pins, scope,
  forbidden-pattern scan, frozen-base hash, runtime variant, mechanism
  activation diagnostics, canonical consistency, full CPU unit tests. A poor
  metric is a discard, never a guard failure.
* **Outer loop — Candidate Lifecycle Controller**
  (`tools/autoresearch/lifecycle.py`): persistent state in
  `autoresearch-lifecycle/state.json`, ledger and reports in
  `autoresearch-lifecycle/`. States: candidate `new` → `stage10_running` →
  (`stage30_running` → `stage200_running`) → `accepted` or `*_failed` → next
  candidate. Stage 30/200 validation is deterministic
  (`tools/autoresearch/stage_validate.py`): P0/P3 × seeds 0,1, cell-idempotent
  on the server, with paired B0 reference cells. Gates live in
  `stage_config.json` and are evaluated by `tools/autoresearch/h6_rules.py`
  (v2 staged policy): 10ep screening (integrity + non-catastrophic + positive
  signal), 30ep confirmation (>=4/6 positive, coverage >=50%, non-catastrophic),
  200ep final acceptance (all six mean deltas strictly >0). Infrastructure,
  incomplete, identity-invalid and result-invalid failures are classified
  separately and retried on the same candidate; they are never recorded as
  algorithm failures. Controller identity (`controller_run_id`, heartbeat,
  startup reconciliation) prevents duplicate experiments after restart.
  Candidate base selection uses the six-dimensional Pareto archive
  (`checkpoint_policy`), never `search_score` alone.

## 3. Candidate lifecycle

1. **Generation:** next candidate Cxxx starts from the Pareto-selected
   development parent (`foundation_checkpoint` is always retained separately),
   inheriting the previous failure analysis, ledger and mechanism lineage
   (`foundation SHA -> parent candidate SHA -> current SHA`).
2. **10ep screening:** exploratory; a run may iterate many hypotheses. v2
   screening gate = integrity OK + no catastrophic degradation + >=1/6 positive
   metric signal; a single slight negative metric does not eliminate a
   candidate. Passing trial promotes to 30ep; controller stops/archives inner
   run and records candidate SHA.
3. **30ep confirmation:** 4 cells, seeds 0,1. v2 gate: integrity OK, no
   catastrophic degradation, >=4/6 mean deltas >0, mean terminal coverage
   >=50% on P0 and P3.
4. **200ep final validation:** same 4 cells at 200ep. v2 final acceptance:
   all six 2-seed-mean signed deltas strictly >0; per-seed results and
   diagnostic coverage fully reported. Only then `RESEARCH_ACCEPTED`.
5. **Failure:** only valid complete experiments can produce
   `ALGORITHM_GATE_FAILED`; preserve candidate branch, artifacts, matrices
   and failure analysis; start next candidate. Infrastructure failures are
   retried on the same candidate and never eliminate it.

## 4. Invariants (non-negotiable)

H6 is the sole algorithmic base. No external learner/controller, no FAMe.
No old-image replay or exemplar memory. No task ID, task position, fixed
epoch/task-index schedule, or future information. No protocol-specific
hyperparameters or branches. Do not modify official B0, `official_metrics.py`,
datasets, splits, data order, evaluation semantics, or the frozen runner
contract. Do not tune `search_score` as an end in itself; always retain the
full per-seed (4-cell) evidence, both seed results, paired deltas and
task-level matrices. Do not merge
experimental branches into production/main.

## 5. Research directions (priorities, not a closed menu)

A. Boundary-local A-map dynamics (R358: matched total optimizer steps,
partitioned differently across P0 9×255 vs P3 19×120; optimizer/scheduler
reset with warm-started adapter weights).
B. Support-extrapolation-aware A fitting (A fitted on current-task pairs,
applied to old-Gaussian support).
C. Composition-aware Gaussian transport (transport→old-class representation→
routing→task accuracy chain, not closure residual alone).
D. Discriminative LEBT/LEBT basis geometry (C003 class-centre basis stability,
rank/rotation, routing effect).
E. APG exposure diagnostics (second priority; native APG remains ON).
F. New source-grounded mechanisms only; re-proposing a failed mechanism
requires a materially new argument.

Each iteration must state: observed failure, causal hypothesis, exact H6
functions, mathematical derivation and expected sign, protocol-generality
argument, falsifier, and isolating ablation. Multiple coordinated edits per
candidate are allowed when their roles are complementary.

## 6. Persistent records

* Skill-owned (never hand-edited): `autoresearch-results/run.json`,
  `events.jsonl`, `logs/`, `runtime.json`, per-stage archives.
* H6 research: `autoresearch-lifecycle/state.json`, `LEDGER.md`,
  `reports/Cxxx.md`, `validation/Cxxx/stage{30,200}/result.json`, server run
  directories under `/data/hxz/fsccl74_h6_autoresearch/ar_runs/<sha>/`.
* Repository: `research/h6_autoresearch/` (audit, ledger, candidate cards),
  `tools/autoresearch/` (immutable harness), `autoresearch-lifecycle/verify/`
  (per-trial 6-cell artifacts, git-ignored).

## 7. Observability and synchronization policy

Policy v4 (`AUTORESEARCH_STATE_MACHINE_POLICY_V4_20261222.md`,
`tools/autoresearch/state_machine.py`) makes controller, experiment-cell and
evidence states explicit and observable through GitHub branch
`autoresearch-live` (`LIVE/CURRENT_STATE.json`, `LIVE/HEARTBEAT.json`,
`LIVE/EVENT_LOG.jsonl`, `LIVE/CURRENT_CANDIDATE.md`, `AUTORESEARCH_STATUS.md`,
`candidate_cards/`, `experiments/`, `decisions/`). Every event is appended and
pushed as it happens; the heartbeat is refreshed only by the live controller and
is `STALE` after 15 minutes. Immutable evidence remains on
`autoresearch-evidence`; no stage promotion, acceptance, or next-candidate
creation may occur before that stage's evidence is remotely verified. Brain
control is a simple polled local `autoresearch-lifecycle/brain_control.json`
(`hold_requested`, `stop_requested`, both default false). C005 10ep/30ep
historical recovery stays read-only (no rerun).
