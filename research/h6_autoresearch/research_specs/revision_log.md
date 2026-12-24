# C034 Research Revision Log

## R1 — Controller mechanism-evidence contract (2026-12-24)

**Trigger.** Resume 1 identified a B-class contract mismatch: real Controller `diag_counts` contains only `pgq`, `pgq_eval`, `lebt`, and `apg` line counts, while C034 had listed JSONL-internal `c034_*` names as activation keys and descriptive strings as effect thresholds. That contract could cause `GUARD_FAILED` even after a metric/coverage pass.

**Local design resolution.**
- Set `mechanism_evidence.activation_counts` exactly to `["apg","lebt"]` and `effect_counters` to `{}`. These are generic module/file activity checks only. No `c034_*` key and no `active_rows>0` requirement enters prepromotion.
- Keep the TCP-APG mathematics, gradient routing, state lifecycle and all implementation modules unchanged.
- Keep telemetry exclusively on `_apg_emit` → `diag/apg_s<seed>.jsonl`. Exactly one `h6_c034_transport_conflict` task-end record per task is the complete ledger; existing batch-record fields remain sampled and are not totals.
- Official postmortem activation evidence is `<result.json per_seed.run_dir>/diag/apg_s<seed>.jsonl`, filtered for C034 task-end events. GitHub omission is expected because its bundle stores only generic counts. Activation evidence is missing only if external cleanup removed the server run_dir JSONL.
- `diag_counts["apg"]>0` and line-count deltas prove neither projection activation nor active rows. Zero exact-ledger active rows means scientifically untested and does not block prepromotion; any performance benefit must then remain unattributed to TCP-APG. Active projection with metric/coverage/norm failure remains falsifying. Missing server JSONL means unverified activation, not falsification.
- Engineering JSONL samples live outside the worktree under `_evidence_<task_id>/` and verify serialization only; they do not replace official-run evidence.

**Files/sections changed.**
- `C034_research_spec.md`: §§3, 6, 12, 13, 14, 15 and the WORKER_CARD_BODY predictions/verification paragraphs.
- `C034_research_pseudocode.md`: §§1, 6 and 7 evidence-routing notes; executable pseudocode formulas and call order unchanged.
- `C034_scientific_fields.json`: `mechanism_evidence`, `mechanism_design`, `verification_plan`, `falsification_conditions`, `unresolved_questions`, and `research_notes`.

**Engineer verification focus.** Serialize the card without rewriting scientific JSON; with positive real four-key `diag_counts`, `evaluate_mechanism_evidence` must return true without `ValueError`. Verify exactly one task-end C034 record per task, complete ledger aggregation independent of batch sampling, and official run_dir path recovery. No source, test, Controller, tools, B0, evaluator or Gate file was modified by the Scientist in this revision.
