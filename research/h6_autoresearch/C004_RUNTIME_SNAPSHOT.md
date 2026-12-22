# C004 Runtime Snapshot — Stage 0 (repair task)

Captured: 2026-12-22T04:15Z (12:15 local). Purpose: protect the live C004
experiment before any harness code changes. No process was killed, no
worktree was modified, no branch was reset during this capture.

## 1. Live process identity

| Role | PID | Started (local) | Command line evidence |
|---|---|---|---|
| Outer lifecycle controller | **45256** | 2026-12-22 12:13:01 (04:13:01Z) | `python.exe -u tools/autoresearch/lifecycle.py` executed from `autoresearch-lifecycle/admin_wt` with `H6_AR_ROOT=D:\Desktop\H6 generalization\glial-bicyc` |
| Inner codex-autoresearch controller | **53760** | 2026-12-22 11:55:30 (03:55:30Z) | `... autoresearch.py _controller --repo "D:\Desktop\H6 generalization\glial-bicyc"` |
| Inner codex worker | **80312** | 2026-12-22 11:55:31 (03:55:31Z) | `codex.exe exec -C "D:\Desktop\H6 generalization\glial-bicyc" --ephemeral --json --output-last-message autoresearch-results\logs\worker-0001-last-message.txt --dangerously-bypass-approvals-and-sandbox -` |
| GitHub sync watcher | **6168** | 2026-12-22 12:00:20 | `python.exe -u autoresearch-lifecycle/github_sync.py` |

The previous lifecycle PID 34980 was stopped intentionally at 04:12:58Z and
replaced by PID 45256 (same state/run, no candidate interruption). This is
recorded in `controller.log`.

## 2. Research identity / state

* Candidate: **C004**, state `stage10_running`; parent SHA `79481c9c543956ef9a330a8723f5c6aaa18fe39c`.
* Candidate SHA: none yet (no trial promoted); `candidate_sha = null`.
* Inner run ID: `a62438633d24416db9d7fe83964bd792` (status `active`, iterations 0).
* Code checkout: main repo `D:\Desktop\H6 generalization\glial-bicyc`, branch `ar/C004-10ep`,
  HEAD `729086197652917edeeb7d821258cc67f4f8bb2f` (working tree clean at snapshot).
* Baseline 2-seed 10ep score: `search_score = 0.798412`, old strict gate false;
  P0 deltas +1.140/+0.312/+1.085 coverage 6/10; P3 +1.100/+0.539/+0.615 coverage 17/20.
* Direction: `affine_support_anchor` (legacy candidate before direction rotation
  was applied as v2).
* Lifecycle state `status = RUNNING`, `current_candidate = C004`, `next_index = 5`.
* `autoresearch-results/run.json`: run `a62438633d24416db9d7fe83964bd792`,
  branch `ar/C004-10ep`, created 2026-12-22T03:55:30Z.
* `runtime.json`: controller_pid 53760, child_pid 80312, state `running`, updated
  03:55:31Z.
* `events.jsonl` (only 1 record at snapshot):
  `{"event":"baseline","head":"79481c9...","metric":0.798412,"seq":0,"time":"2026-12-22T03:55:30Z"}`.
* `logs/worker-0001.jsonl` grows (~132 KB at 04:15Z); worker reports `finish` is still
  waiting on the first trial verify.

## 3. Current stage and experiment cells

* Stage: 10ep screening of trial #1, trial commit **`7290861`**
  ("Extend the retained H6-AR paired-data ridge-affine A anchor from ...").
* Verify artifact directory `autoresearch-lifecycle/verify/729086197652/` exists but
  is **empty**: the 4-cell remote verify has not finished yet.
* Server `/data/hxz/fsccl74_h6_autoresearch/ar_runs/729086197652/10ep/` has
  4 cell dirs (`P0_s0`, `P0_s1`, `P3_s0`, `P3_s1`); summary.json present for
  `P0_s0` and `P0_s1` at 04:16Z; `P3_s0`/`P3_s1` still running.
* Remote processes at 04:15Z: `remote_runner.py --stage 10ep` PID 45296 (15m37s),
  two `run_h6_reset.py` workers PID 45310/45312 (15m36s) plus short-lived eval
  subprocesses. GPU: 8 cards, 4 busy (util 58/17/19/79 etc.), cards 0/2/3/5 partly free.
* 30ep/200ep: **not queued**; only reachable if C004 trial passes its pre-registered
  10ep rule (old legacy gate for this already-started C004 screen).

## 4. Consistency conclusion

* lifecycle `state.json`, `run.json`/`runtime.json`, `worker-0001.jsonl` and the
  remote worktree `/.../ar_worktrees/729086197652` agree on run ID, candidate,
  branch and HEAD. The ledger/GitHub snapshot is a status summary only.
* C004 is **actively running** (verify in progress), not waiting and not complete.
* Therefore the protection rule applies: no kill, no worktree edit, no branch reset,
  no config overwrite. All repair work is developed in a separate worktree
  (`autoresearch-lifecycle/repair_wt`, branch `executor/h6-reliability-repair`)
  and will only be deployed to the controller at a safe boundary after C004's
  current experiment finishes; C004 keeps its original code SHA and config.
