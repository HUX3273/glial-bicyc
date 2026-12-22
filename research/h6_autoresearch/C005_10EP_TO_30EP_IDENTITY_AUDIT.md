# C005 10ep → 30ep Code-Identity Audit (read-only)

Date: 2026-12-22 (UTC). C005 30ep was running at the time of this audit; no
running process, worktree or configuration was modified.

## Question 1 — what commit does the 30ep validation actually run?

* 30ep launch: `stage_validate.py --candidate b5fbe4b52064a20b081bfd24b495bf7666c7d00d --candidate-id C005 --stage 30ep` at `2026-12-22T07:25:07Z`.
* Server worktree: `/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b5fbe4b52064`.
* `git -C <worktree> rev-parse HEAD` = **`b5fbe4b52064a20b081bfd24b495bf7666c7d00d`**
  (not the revert HEAD `6e52310f4fd0…` of the local branch).
* `git status --porcelain` = 0 lines (clean).
* All four running cell `run_record.json` files contain
  `commit = b5fbe4b52064a20b081bfd24b495bf7666c7d00d`,
  `status = STARTED`,
  `source_manifest_sha256 = 63d0929dd163918b8bfc8c872e374366731270801bfa834fbcba0de926839f4e`.
* Remote process arguments point at `<...>/ar_worktrees/b5fbe4b52064/fsccl74/run_h6_reset.py`
  for all four cells (P0_s0, P0_s1, P3_s0, P3_s1).
* Local `ar/C005-10ep` HEAD is `6e52310` (the skill's Revert commit); its parent is
  exactly `b5fbe4b`. `git diff 6e52310 b5fbe4b` contains exactly the C005 trial diff
  (5 files: `fsccl74/run_h6_reset.py`, `src/approach/bicyc_lebt.py`,
  `src/approach/h6_a_optimizer_continuity.py`, `tests/test_h6_a_optimizer_continuity.py`,
  candidate card). The revert only changes branch HEAD, not the object database.

**Result: 30ep runs the exact assessed trial commit `b5fbe4b`, not the revert HEAD.**

## Question 2 — worktree path / HEAD / source commit

| item | value |
|---|---|
| 10ep verify worktree | `/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b5fbe4b52064` |
| 30ep worktree | same path `/data/hxz/fsccl74_h6_autoresearch/ar_worktrees/b5fbe4b52064` |
| worktree HEAD | `b5fbe4b52064a20b081bfd24b495bf7666c7d00d` |
| local source commit | `b5fbe4b52064a20b081bfd24b495bf7666c7d00d` (parent `cfe3886d6e71`) |
| source manifest | `63d0929dd163918b8bfc8c872e374366731270801bfa834fbcba0de926839f4e` (53 files) |

## Question 3 — relation between 10ep Verify, Guard and 30ep code

* 10ep Verify artifact `autoresearch-lifecycle/verify/b5fbe4b52064/result.json`:
  `head = b5fbe4b52064...`, `stage=10ep`, `variant=H6-AR`, `seeds=[0,1]`,
  protocols P0+P3, `manifest_sha256 = 63d0929dd163918b...`, `worktree` = same remote
  worktree path, remote run 06:39:02Z–07:14:49Z; `gate_verdict=STAGE_PASSED`.
* The source manifest computed from the git commit via the new
  `h6_common.source_manifest_commit()` equals the manifest stored in the 10ep
  verify artifact -> verified code corresponds to the commit SHA, not a dirty copy.
* 30ep `run_record.json` commit/manifest equal the 10ep artifact's head/manifest ->
  10ep Verify and 30ep validation tested the same code identity.
* **Guard**: the inner codex-autoresearch Guard did **not** run for this trial
  (`guard=not_run`; no `guard.json` under `verify/b5fbe4b52064/`) because the inner
  search discarded the trial on scalar score (`0.776689` < baseline `0.798412`) and
  reverted it. `guard=not_run` is therefore a consequence of the inner discard, not
  a guard failure.

## Question 4 — independent pre-promotion check for the assessed candidate

A lightweight pre-promotion guard was run read-only against the archived artifacts
(new function `lifecycle.prepromotion_guard`, committed separately):

| check | result | detail |
|---|---|---|
| artifact_ok | PASS | head == candidate SHA |
| stage_variant_seeds | PASS | stage 10ep, variant H6-AR, seeds [0,1] |
| protocols | PASS | P0, P3 |
| manifest_matches_commit | PASS | commit manifest == result manifest `63d0929d…` |
| scope_paths | PASS | 5 changed files, all in allowed mutable scope |
| algorithm_change_present | PASS | `src/approach/bicyc_lebt.py`, `src/approach/h6_a_optimizer_continuity.py` |
| forbidden_scan | PASS | 0 hits (no task_id/task_position/replay/protocol literal/task-count branch) |
| mechanism_evidence | PASS | declared block: hypothesis + falsifier present; effect counter `lebt >= 1` non-zero on all 4 per-seed cells (P0 s0/s1 = 8, P3 s0/s1 = 18) |

Artifact written: `autoresearch-lifecycle/verify/b5fbe4b52064/prepromotion_guard.json`
(git-ignored lifecycle directory; does not modify the trial result).

**Conclusion:** C005 trial #1's promotion object is the code commit `b5fbe4b`, its
10ep verify and 30ep validation share the same immutable manifest, and all
lightweight identity/scope/mechanism checks pass. For all future promotions the
lifecycle now enforces this `prepromotion_guard` before setting
`candidate_sha`/starting 30ep; trial commits are also pinned under
`refs/ar/trials/<sha12>` so a revert/HEAD reset cannot lose them.
