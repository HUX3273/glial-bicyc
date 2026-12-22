# Stage-Dependent Seed Budget & Verified Evidence Sync Policy v3

Effective 2026-12-22 (supersedes the uniform 2-seed 10/30/200 policy of the same day).
`tools/autoresearch/stage_config.json` is the single source of truth.

## 1. Stage-dependent seed budget

| Stage | Protocols | Seeds | Training cells per candidate |
|---|---|---|---|
| 10ep screening | P0, P3 | `[0]` | 2 (P0/seed0, P3/seed0) |
| 30ep confirmation | P0, P3 | `[0]` | 2 (P0/seed0, P3/seed0) |
| 200ep final validation | P0, P3 | `[0, 1]` | 4 (P0/P3 x seed0/1) |

* Seed 1 MUST NOT run at 10ep or 30ep. Seed 2/3 (and any other seed) are
  prohibited everywhere. `seed 2` is never scheduled.
* Candidate and official B0 are paired on the identical (protocol, budget, seed).
* 10ep/30ep results are **single-seed screening/confirmation evidence** only;
  they must never be described as cross-seed robustness or statistical
  significance evidence.
* 200ep uses the mean of seeds 0 and 1 for the six strict acceptance
  conditions (P0/P3 x A_last/A_inc/F_last > matched B0); both individual seed
  results, paired deltas, coverage and raw `acc_tag` matrices must be shown.
  Two seeds are a pre-registered engineering rule, not broad statistical proof.
* Historical candidates C001-C005 produced 10ep/30ep results under the earlier
  uniform two-seed / legacy policies. Those decisions are frozen and are NOT
  reinterpreted under v3; historical evidence stays labeled with its original
  seed policy (`historical_seed_policy: two_seed_v2` or `legacy_v1`).

### Gate structure (v2 criteria retained, evaluated on the stage seed set)

* 10ep (seed0 P0/P3): integrity OK + no catastrophic degradation
  (seed0 delta >= -3.0pp A_last / -1.5pp A_inc / -3.0pp F_last; terminal
  coverage >= 40% each protocol) + positive signal (>=1 of 6 seed0 mean deltas > 0).
* 30ep (seed0 P0/P3): integrity OK + no catastrophic degradation (coverage
  >= 50% each) + >=4 of 6 seed0 mean deltas > 0.
* 200ep (seeds 0,1): integrity OK + all six two-seed mean signed deltas > 0.
  Coverage is reported as diagnostic (not part of the six acceptance conditions).

### Verification flow

* `h6_verify.py`: 10ep uses seed 0 only (2 cells). If a cached two-seed
  measurement of the same source manifest exists, seed 0 is projected from it
  without retraining; seed 1 data is dropped. Artifact schema 4 records
  `seed_policy_version: v3_stage_dependent` and `evidence_scope`.
* `stage_validate.py`: 30ep requires seed0 cells only (2); 200ep requires
  seeds 0,1 (4). Unexpected extra seeds -> `IDENTITY_INVALID`; missing stage
  cells -> `EXPERIMENT_INCOMPLETE`.
* `remote_runner.py`: stage seed lists are literal `[0]`, `[0]`, `[0,1]` and
  any other seed set is rejected before scheduling.

## 2. Mandatory verified GitHub evidence sync

Every completed stage — passed, failed, or incomplete — must export a complete
reproducibility bundle and verify it on GitHub before the lifecycle may advance
to the next stage or candidate.

### Bundle location

GitHub branch: **`autoresearch-evidence`**; base path:

```
research/h6_autoresearch/candidates/<CandidateID>/<stage>/
  result.json                 canonical stage result + gate verdict
  report.md                   human-readable stage report (seed caveat)
  manifest.json               code SHA, source manifest, config sha, evaluator
                              identity/hash, frozen base hash, seeds/protocols,
                              gate verdict/reasons, vector, artifact hashes
  per_seed/<P0|P3>/seed<k>/
    metrics.json              candidate & B0 metrics, paired deltas, coverage,
                              terminal deltas, diag counts, identity subset
    acc_tag_matrix.json       raw task-level matrix
    b0_metrics.json           paired official B0 metrics for same cell
    b0_acc_tag_matrix.json    paired official B0 raw matrix
    run_manifest.json         run directory, acc_tag hash, variant, manifest
  mechanism_diagnostics/
    diag_counts.json          per-protocol/per-seed counters
  sync_record.json            local audit copy (not in remote branch)
```

Failed/incomplete stages without a valid result use `failure.json`,
`report.md`, `manifest.json` and still go through the same verification.

### Sync rules

1. Export is written to the git-ignored local audit area
   `autoresearch-lifecycle/evidence/<cid>/<stage>/` and committed to
   `refs/heads/autoresearch-evidence` using in-memory git objects/commit-tree.
   It never touches the candidate worktree or HEAD.
2. Bundle is validated (required files, JSON validity, per-seed matrix/metric
   presence, paired B0 matrix, manifest hashes) before pushing.
3. Push to GitHub uses the local token file (never written into git config);
   tokens are redacted from errors.
4. **Remote read-back**: after push the branch is fetched back from GitHub into
   a temporary ref; remote commit SHA must equal the local commit and every
   uploaded file must be byte-identical (sha256) to the local bundle. Only then
   is the stage `SYNCED` and `remote_verified=true`.
5. On any failure: local artifacts are preserved, status is `SYNC_PENDING`,
   the stage does not advance, and the controller retries after 60 s (it never
   silently drops results or marks an algorithm failure because of sync).
6. Historical evidence is never overwritten: new corrections/counterfactuals
   use separate records/paths; a candidate's stage path is written once at its
   completion and append-only new candidates get new paths.

### Recovery of historical C005 (read-only)

C005 10ep and 30ep artifacts were produced under the original two-seed policy
(seeds 0,1). They are recovered into `candidates/C005/10ep` and
`candidates/C005/30ep` with `historical_seed_policy: two_seed_v2` and the
original 4 cells (P0/P3 x seed0/seed1), original raw matrices and paired B0
references. No C005 experiment is rerun and no value is reconstructed from a
summary: source artifacts are the archived local `result.json` files generated
from the server runs.

## 3. Changed components

* `tools/autoresearch/stage_config.json` — v3 stage seeds, evidence policy.
* `tools/autoresearch/h6_rules.py` — stage seed lookup/validation, stage-specific
  gate seed checks, dynamic report caveat, `format_stage_report`.
* `tools/autoresearch/h6_verify.py` — seed0 10ep, cached two-seed projection.
* `tools/autoresearch/stage_validate.py` — dynamic 30ep/200ep cells.
* `tools/autoresearch/remote_runner.py` — literal stage seed lists + rejection.
* `tools/autoresearch/evidence_sync.py` — bundle build/validate/commit/push/readback.
* `tools/autoresearch/lifecycle.py` — policy validation at startup/loop,
  evidence sync gating before every stage transition and failure archive,
  `stage10_sync_pending` retry status, GOAL_TEMPLATE v3 wording.
* `tools/autoresearch/h6_guard.py` — 10ep seed0-only verification/activation check.
* Tests: `tests/test_h6_policy_v3.py` and updated reliability suite.
