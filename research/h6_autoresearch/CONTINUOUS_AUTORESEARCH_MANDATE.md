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
  P0+P3, variant `H6-AR` on the GPU server; canonical `official_metrics.py`
  over raw `acc_tag` matrices; `search_score` = mean of the 6 signed deltas
  (`d_A_last`, `d_A_inc`, `d_F_last = B0_F − cand_F`); used only for ranking
  and keep/revert. Full 6-cell results, matrices, per-task terminal deltas and
  provenance are stored under `autoresearch-lifecycle/verify/<sha>/`.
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
  on the server, with paired B0 reference cells. Automatic promotion uses the
  frozen gates §9.2 (10ep), §9.3 (30ep), §9.4 (200ep). Infrastructure faults
  are retried/recovered, never recorded as algorithm failures; a crashed
  controller resumes from persisted state without repeating completed cells.

## 3. Candidate lifecycle

1. **Generation:** next candidate Cxxx starts from the best retained
   checkpoint (foundation or a guarded kept trial), inheriting the previous
   candidate's failure analysis and the ledger.
2. **10ep screen:** exploratory; a run may iterate many hypotheses. A finished
   trial passing §9.2 promotes the candidate even if the inner loop discarded
   it on score. The controller stops the inner run after the current worker,
   archives it, records the candidate SHA.
3. **30ep confirmation:** 4 cells, seeds 0,1. Gate: two-seed mean all
   three metrics strictly > B0 and ≥70% tasks strictly positive on mean paired
   terminal accuracy, separately on P0 and P3.
4. **200ep final validation:** same 4 cells at 200ep. Gate §9.4 decides
   `RESEARCH_ACCEPTED` or failure.
5. **Failure:** preserve the candidate branch, artifacts, matrices and a
   failure analysis; start the next candidate. Never overwrite prior results.

## 4. Invariants (non-negotiable)

H6 is the sole algorithmic base. No external learner/controller, no FAMe.
No old-image replay or exemplar memory. No task ID, task position, fixed
epoch/task-index schedule, or future information. No protocol-specific
hyperparameters or branches. Do not modify official B0, `official_metrics.py`,
datasets, splits, data order, evaluation semantics, or the frozen runner
contract. Do not tune `search_score` as an end in itself; always retain the
full 6-cell (later 18-value) evidence and task-level matrices. Do not merge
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
