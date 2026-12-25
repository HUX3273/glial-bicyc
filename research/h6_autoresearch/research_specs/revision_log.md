# C036 Revision Log

## R1 — Mechanism-evidence harness contract correction (2026-12-25)

### Targeted B-class problem and root cause

The original `mechanism_evidence` block incorrectly treated mechanism-specific
`c036_selfdist_gauge_*` JSONL fields as if they were top-level `diag_counts`
keys, and used explanatory strings as `effect_counters` values. The protected
harness counts only lines in `diag/{pgq,pgq_eval,lebt,apg}_s{seed}.jsonl` and
requires numeric effect-counter minima. This would make custom activation keys
read as zero and string effect values raise `ValueError` in the gate guard. The
scientific hypothesis, gauge mathematics, state lifecycle, and pseudocode are
unchanged; this is a delivery-contract correction, not a mechanism redesign.

### Minimal edits

- `C036_scientific_fields.json`
  - `mechanism_evidence.activation_counts`: removed
    `c036_selfdist_gauge_classes`, `c036_selfdist_gauge_clipped`, and
    `c036_selfdist_gauge_fallback`; retained only the real `diag_counts` keys
    `lebt`, `apg`, `pgq`, `pgq_eval`.
  - `mechanism_evidence.effect_counters`: replaced the string-valued custom
    field map with `{}`.
  - `verification_plan`: clarified that custom fields are parsed inside
    `diag/lebt_s{seed}.jsonl`, while only the generic `lebt` line count enters
    `diag_counts`.
- `C036_research_spec.md`
  - Section 6 Diagnostics: explicitly distinguished JSONL evidence-audit fields
    from top-level `diag_counts` keys and declared the card contract as
    `activation_counts=["lebt","apg","pgq","pgq_eval"]`,
    `effect_counters={}`.
  - Section 12 item 8 and WORKER_CARD verification plan: smoke verification now
    parses the custom fields from `diag/lebt_s{seed}.jsonl` and checks its line
    count; it does not require custom keys in `diag_counts`.
- `C036_research_pseudocode.md`: unchanged; its existing `GLIA_DIAG_PATH` JSONL
  emission design already conforms to the corrected contract.

### Non-goals and explicit exclusions

No changes to `src/`, `tests/`, `tools/`, `fsccl74/run_h6_reset.py`, B0,
canonical metrics, Gate, Controller, seed policy, or protected harness files.
No mechanism redesign and no new training/evaluation rule. Do not add custom
`c036_selfdist_gauge_*` names to card `activation_counts` or `effect_counters`.

### Re-verification focus

- `mechanism_evidence.activation_counts` contains only
  `lebt/apg/pgq/pgq_eval`; `effect_counters` is an empty object.
- C036 still emits all `c036_selfdist_gauge_*` fields in its per-boundary
  `diag/lebt_s{seed}.jsonl` record for mechanism-specific scientific audit.
- Dispatch smoke parses those JSONL fields and verifies finite values,
  `classes == n_seen`, and an incremented generic `lebt` line count.
- Gate/guard evaluates only generic positive line counts and never calls
  `float()` on explanatory strings.
