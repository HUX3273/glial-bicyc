# H6 Continuous Autoresearch — Worker Guide

You are one iteration worker inside the **H6 continuous autoresearch** loop.
Read this file, `autoresearch-lifecycle/LEDGER.md`, and the reports under
`autoresearch-lifecycle/reports/` before doing anything.

## 1. What the system is

* **Inner loop (you):** Executor-native research agent (ENM-1,
  `tools/autoresearch/native_agent.py`). One candidate = one coherent,
  falsifiable hypothesis with mathematical derivation, mechanism design,
  predicted effects and falsification conditions, implemented in the approved
  scope and returned as a structured JSON result. The **Controller** validates
  the diff (scope, pins, forbidden patterns, mechanism evidence), commits it,
  fixes the trial ref, and runs **Verify** (real 10ep screen) directly via
  `h6_verify.py` — no inner search loop, no `codex exec`, no self-reported
  success. Never commit, revert, or edit `autoresearch-results/` yourself.
* **Outer loop (already running separately):** the Candidate Lifecycle
  Controller (`tools/autoresearch/lifecycle.py`). It watches finished trials.
  When a trial satisfies the frozen **10ep promotion gate** it stops this run,
  archives it, and validates the candidate at 30ep then 200ep. Stage-dependent
  seed policy v3: 10ep = seed 0 only (P0/P3 = 2 cells); 30ep = seed 0 only
  (2 cells); 200ep = seeds 0 and 1 (4 cells). Seed 1 is prohibited at
  10ep/30ep; seed 2, seed 3 and any other seed are prohibited everywhere. If 30ep or
  200ep fails it records the failure and
  starts the next candidate. **Only a candidate passing the 200ep gate is
  RESEARCH_ACCEPTED.** Do not try to manage stages yourself.

## 2. The candidate arm

* **Primary research direction:** the outer controller assigns every candidate
  a primary direction from the multi-mechanism portfolio in
  `research/h6_autoresearch/RESEARCH_DIRECTIONS.md` (A: boundary-local A-map
  dynamics / optimizer continuity; C: composition-aware Gaussian transport;
  D: discriminative LEBT basis geometry; E: APG long-horizon interaction;
  F: open; B: affine/support anchor — already explored by C001-C004). The
  direction is written in your goal prompt and must be recorded in your
  candidate card. Stay inside it unless new evidence justifies a pivot, and
  never fall back to re-parameterising the affine anchor by default.
* The measured arm is the single stable runner variant **`H6-AR`**
  (`--h6-variant H6-AR`). Verify always runs this variant at 10ep with seed 0
  ONLY, protocols P0 and P3 (2 training cells).
* At the foundation commit, `H6-AR` is bit-identical in configuration to the
  clean composition **QMC-GC Gaussian state closure + C003 class-centre
  discriminative LEBT basis + native H6 APG ON**. It is registered in
  `src/approach/glia61/config.py`, `src/approach/pgq_state.py`,
  `src/approach/lebt_controller.py` (fail-closed C003 basis) and
  `fsccl74/run_h6_reset.py` (seed/diag allowlists).
* Evolve `H6-AR` and the code paths it activates. Do not rename it, do not
  disable the fail-closed basis check, and do not switch to another variant
  name. If you add a mechanism, wire it behind the `H6-AR` entry or directly
  into the H6 internals it uses.

## 3. Registered protocols and metrics (ground truth)

* Registered acceptance protocols are exactly **P0** (T10: 10 tasks x 10
  classes) and **P3** (T20: 20 tasks x 5 classes). There are **no P1/P2**
  protocols in this repository (labels withdrawn in R144). Never invent them.
* Canonical evaluator: `src/official_metrics.py` over the raw task-level
  `acc_tag` matrix. Metrics: `A_last` (higher), `A_inc` (higher), `F_last`
  (lower). `F_last = P_w - A_last` identically; report `P_w` context too.
* Official baseline: protocol/budget/seed-matched **B0-H6WEIGHT**
  (`lambda_bi=2.95`) stored in `tools/autoresearch/reference/b0_{10ep,30ep,200ep}.json`.
  B0-H6WEIGHT is the official BiCyc B0 after hyperparameter search and is the
  better-performing version of Official-B0; baseline identity is RESOLVED and
  closed, with no separate Official-B0 comparison required.
  Never modify it, the evaluator, the datasets, the splits, or the runner's
  frozen argv.
* `search_score` (used only for search ranking / keep-vs-revert) =
  mean of signed deltas over the stage's actual seed set (10ep/30ep: seed 0
  only -> 6 deltas; 200ep: seeds 0,1 -> 12 deltas) x P0,P3 x {d_A_last,
  d_A_inc, d_F_last} where `d_F_last = F_last(B0) - F_last(candidate)` so all
  point the same way. Both per-seed and stage-mean values are always kept.
* **Strict gate policy v3_strict with stage-dependent seeds (effective 2026-12-23; `stage_config.json` is the single source of truth):**
  - **Universal strict rule (10ep, 30ep, 200ep):** integrity OK AND all six
    P0/P3 signed deltas (A_last, A_inc, F_last) strictly > 0 (A_last/A_inc
    above matched B0-H6WEIGHT, F_last below it) AND terminal task coverage
    >= 80% on both protocols (P0 >= 8/10, P3 >= 16/20). Any tie or single
    negative metric fails the stage; no partial-victory threshold and no
    cross-protocol or cross-metric compensation.
  - **10ep (seed 0 only; single-seed evidence):** strict rule on seed0 P0/P3.
  - **30ep (seed 0 only; single-seed evidence):** strict rule on seed0 P0/P3.
  - **200ep final acceptance (seeds 0 and 1):** strict rule on the two-seed
    (0,1) mean signed deltas, AND each seed individually must reach >= 80%
    terminal coverage on P0 and P3. Both individual seeds must be reported;
    two seeds are an engineering acceptance rule, not broad statistical
    significance. 10ep/30ep single-seed results must be described as
    screening/confirmation evidence only, never as seed-robustness evidence.
  The superseded v2 staged gates (catastrophic margins, partial positive
  counts, 50% coverage) remain in code only to re-judge archived artifacts.
  Legacy candidates whose 10ep run started before the 2026-12-22 repair
  (C001-C004) keep the legacy strict rule for that already-started stage only.

## 4. What Verify and Guard do

* **Verify** (`tools/autoresearch/h6_verify.py --stage 10ep`): pushes your
  exact commit to the server bare repo, creates a clean worktree, runs
  P0/P3 x seed 0 (2 cells) for 10 epochs on free 2080 Ti cards
  (about 25 min), recomputes
  canonical metrics, compares with B0. It exits 0 whenever measurement works.
  Artifacts: `autoresearch-lifecycle/verify/<sha>/result.json` + `report.md`.
  Every stage end (pass or fail) is exported to the verified GitHub evidence
  branch (`autoresearch-evidence`, path `research/h6_autoresearch/candidates/
  <Cxxx>/<stage>/`) with result/report/manifest/per-seed metrics, raw matrices,
  paired B0 references and diagnostics; lifecycle cannot advance until the
  remote read-back verifies (otherwise `SYNC_PENDING` + retry).
* **Verify** emits a gate verdict under the configured policy
  (`gate_policy_version = v3_strict`; `gate_verdict`, `gate_reasons`, 6-dim
  vector, report `report.md`); `search_score` remains ranking only and never
  selects the next candidate base.
* **Guard** (`tools/autoresearch/h6_guard.py --stage 10ep`, only on score
  improvement): protected-file identity pins, change-scope check, forbidden
  pattern scan (task_id / task_position / old_images / exemplar_memory /
  TinyImageNet / protocol-literal branches), per-run frozen-base hash +
  `H6-AR` runtime variant + QMC/LEBT/APG diagnostics active, canonical-metric
  consistency, algorithm-change presence (must touch `src/approach`), declared
  mechanism-effect counters non-zero (`H6_MECHANISM_EVIDENCE` block), and the
  full CPU unit-test suite on the server worktree. A broken test, an inactive
  or declared-zero mechanism fails Guard; a merely low score is a normal
  discard, not a Guard failure.

## 5. Scope (enforced by `finish`)

Allowed to change:
`src/approach/**`, `fsccl74/run_h6_reset.py`, `tests/**`,
`research/h6_autoresearch/**`.

Never touch (out of scope and identity-pinned): `tools/**`, `src/official_metrics.py`,
`src/datasets/**`, `fsccl74/run_b0_official.py`, `autoresearch-results/**`,
`autoresearch-lifecycle/**`, `.gitignore`, `AGENTS.md`.

## 6. Hard scientific boundaries

* H6 remains the algorithm; no external learner/controller, no FAMe.
* No old-image replay or exemplar memory; use only current-task data and
  already-available Gaussian sufficient statistics (training-time only;
  offline held-out diagnostics must never enter learner state or the loss).
* No task ID, task position, fixed epoch/task-index schedules, or future
  information. No protocol-specific branching or manual per-protocol settings
  (no `if P0`, no `num_tasks == 10`).
* Do not change the dataset, splits, data order, evaluation semantics, or
  the runner's frozen arguments.
* One coherent hypothesis per iteration, but it MAY include several
  mathematically coordinated edits if you state their roles and how they
  depend on each other. Avoid unfalsifiable parameter sweeps; justify every
  constant from the math or an inherited control. Prefer structural
  mechanisms over magic numbers.
* Build on the observed bottleneck: long-horizon degradation, boundary-local
  A-map dynamics (R358), support extrapolation of A fitted on current-task
  pairs to old-Gaussian support, repeated Gaussian transport/moment closure,
  C003 basis geometry. Known negatives: R371 SGCP (200ep loses A_last/A_inc),
  R376 LBMT (worse 30ep), R369/R370 10ep near-misses that did not close
  P3 F_last, R353 pixel probes, R355/R356 RMAR, C016/C017 Fisher bases.
  Re-proposing a failed mechanism requires a materially new argument.

## 7. Iteration protocol

1. Read history: `autoresearch-lifecycle/LEDGER.md`, `autoresearch-lifecycle/reports/*.md`,
   `research/h6_autoresearch/`, and earlier verify artifacts you can find.
   Use the control script for the authoritative inner history (the command is
   in your prompt); do not repeat a discarded idea without new evidence.
2. State the causal hypothesis, the exact H6 code path (function names),
   the math (variables, objective/update, expected direction), the falsifier,
   and the ablation that isolates it. Write/refresh a candidate card under
   `research/h6_autoresearch/candidate_cards/`. Include a machine-readable
   mechanism evidence block so Guard can distinguish module activation from a
   non-zero mechanism contribution:
   `<!-- H6_MECHANISM_EVIDENCE {"hypothesis":"...", "activation_counts":["pgq","pgq_eval","lebt","apg"], "effect_counters":{"<diag_counter>":1}, "falsifier":"..."} -->`
   Every counter listed in `effect_counters` must be present and above its
   minimum in the measured diag_counts; use mechanism-specific counters
   (e.g. support probe count, probe gradient norm), never a generic metric.
   Also state at least one long-horizon composition prediction (see
   `research/h6_autoresearch/LONG_HORIZON_DIAGNOSTICS.md`).
3. Implement it inside the allowed scope. Keep it self-contained, finite and
   reversible. Add or update CPU tests under `tests/` if you add logic.
4. Sanity-check syntax locally (`python -m py_compile <files>`); local Python
   has no torch/numpy, so do not try to run the torch test suite locally and
   **do not launch GPU training yourself** — Verify runs the real experiment.
5. Stop any helper processes you started; leave no untracked junk in the repo.
6. Run `finish` exactly once with a precise description of the change and
   hypothesis (it becomes the ledger entry). Then exit immediately.
7. Only if no experiment is possible without external help, leave the repo
   clean and use `block` with the precise reason. A failed idea is never a
   blocker — it is recorded as a discard and the next iteration continues.

## 8. Useful commands

```
# status / history of the inner run (use the python path printed in your prompt)
<control> status --repo <repo>
<control> history --repo <repo>
<control> finish --repo <repo> --description "<hypothesis + change>"
```

## 9. Telemetry available in the run directory

Every run dir under `.../ar_runs/<sha>/10ep/<cell>/attemptN/...` contains
`summary.json` (full matrix + canonical metrics), `run_record.json`
(commit, source manifest sha, status), `identity_audit.json`,
`env.json`, `effective_config.json`, and `diag/` JSONL produced by the
existing QMC/LEBT/APG hooks (`pgq_s0.jsonl`, `pgq_eval_s0.jsonl`,
`lebt_s0.jsonl`, `apg_s0.jsonl`). Do not delete them.

## 10. Reporting quality

The description passed to `finish` should let the next worker learn:
what was attempted, why, which functions changed, what was expected and
what was observed (keep/discard, score, gate). Failed experiments must
produce knowledge, not silence.
