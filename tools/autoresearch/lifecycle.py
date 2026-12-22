#!/usr/bin/env python3
"""Outer candidate lifecycle controller for H6 continuous autoresearch.

Inner loop  : codex-autoresearch (Git experiments, verify/guard, keep/revert)
              on one candidate development branch, budget 10ep seed 0 P0/P3.
Outer loop  : this controller.  For every candidate Cxxx:
                10ep screen (codex-autoresearch background run)
                  -> promote when a finished trial satisfies the frozen
                     10ep gate (EXPERIMENT_PROTOCOL 9.2)
                30ep validation (defineits: P0/P3 x seeds 0,1,2; gate 9.3)
                200ep validation (gate 9.4, 6 protocol-metric cells)
                  -> RESEARCH_ACCEPTED if all pass; otherwise archive the
                     candidate, record the failure analysis, start Cxxx+1.
There is no fixed candidate or iteration limit.  Persistent state lives in
the git-ignored autoresearch-lifecycle/ directory; the controller resumes
from it after a crash or restart (idempotent stage validation).
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402

LIFECYCLE = ROOT / "autoresearch-lifecycle"
STATE_PATH = LIFECYCLE / "state.json"
LOGS = LIFECYCLE / "logs"
REPORTS = LIFECYCLE / "reports"
LEDGER = LIFECYCLE / "LEDGER.md"
SKILL_CLI = pathlib.Path(os.path.expanduser("~")) / ".agents" / "skills" / "codex-autoresearch" / "scripts" / "autoresearch.py"
PY = sys.executable
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = "[%s] %s" % (utc(), msg)
    print(line, flush=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(LOGS / "controller.log", "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def load_state():
    if STATE_PATH.is_file():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return None


def save_state(state):
    state["updated_at"] = utc()
    C.write_json_atomic(STATE_PATH, state)
    write_ledger(state)


def verify_command():
    return "\"%s\" tools/autoresearch/h6_verify.py --stage 10ep" % PY


def guard_command():
    return "\"%s\" tools/autoresearch/h6_guard.py --stage 10ep" % PY


def run_skill(args, timeout=180):
    cmd = [PY, str(SKILL_CLI)] + list(args) + ["--repo", str(ROOT)]
    proc = subprocess.run(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                          creationflags=NO_WINDOW)
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    return proc.returncode, out, err


def skill_status():
    rc, out, err = run_skill(["status"], timeout=120)
    if rc == 0:
        try:
            payload = json.loads(out)
        except Exception:
            return None
        if isinstance(payload, dict) and payload.get("status") == "not_initialized":
            return None
        return payload
    return None


def archive_inner_run():
    rc, out, err = run_skill(["archive"], timeout=300)
    if rc == 0:
        log("inner run archived: %s" % out.strip().replace("\n", " ")[:300])
        return True
    log("archive_inner_run rc=%s out=%s err=%s" % (rc, out.strip()[:300], err.strip()[:300]))
    return False


def start_inner_controller(cand):
    """Spawn the skill controller as a live child of this persistent lifecycle process.

    The skill's own `launch` detaches the controller; in this Windows harness
    that detached process can vanish right after starting a worker.  The
    controller only needs runtime.json to name its PID within 5 s, which we
    write here as the launcher.  Being a non-detached child of the (long-lived)
    lifecycle background task keeps it alive for the whole run.
    """
    log_path = LOGS / "inner_controller_stdout.log"
    logf = open(log_path, "ab")
    flags = NO_WINDOW | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
    proc = subprocess.Popen(
        [PY, str(SKILL_CLI), "_controller", "--repo", str(ROOT)],
        cwd=str(ROOT), stdin=subprocess.DEVNULL, stdout=logf, stderr=subprocess.STDOUT,
        creationflags=flags, close_fds=True,
    )
    rt_path = ROOT / "autoresearch-results" / "runtime.json"
    rt = {}
    if rt_path.is_file():
        try:
            rt = json.loads(rt_path.read_text(encoding="utf-8"))
        except Exception:
            rt = {}
    rt.update({
        "run_id": cand.get("run_id"), "controller_pid": proc.pid, "child_pid": None,
        "state": "running", "started_at": rt.get("started_at") or utc(), "updated_at": utc(),
    })
    C.write_json_atomic(rt_path, rt)
    log("spawned inner controller pid=%s for %s" % (proc.pid, cand.get("id")))
    return proc


def ensure_inner_controller(state, cand):
    """Keep the inner codex-autoresearch controller alive for an active run."""
    st = skill_status()
    if not st or st.get("status") != "active":
        return st
    rt = st.get("runtime") or {}
    if rt.get("controller_alive"):
        return st
    if rt.get("child_alive"):
        return st  # a worker is still running; respawn only after it exits
    start_inner_controller(cand)
    time.sleep(3)
    st2 = skill_status() or {}
    if not (st2.get("runtime") or {}).get("controller_alive"):
        raise RuntimeError("inner controller did not stay alive after respawn")
    return st2


def force_kill_worker():
    """Terminate a recorded orphan worker tree and restore a clean tracked tree."""
    st = skill_status() or {}
    rt = st.get("runtime") or {}
    pid = rt.get("child_pid")
    if pid and rt.get("child_alive"):
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        time.sleep(3)
    # Drop any uncommitted edits of the killed worker (ignored dirs are kept).
    try:
        if C.git("status", "--porcelain").strip():
            C.git("reset", "--hard", "HEAD", check=False)
            C.git("clean", "-fd", check=False)
    except Exception as exc:  # noqa: BLE001
        log("force_kill_worker cleanup warning: %s" % exc)


def has_unarchived_artifacts():
    res = ROOT / "autoresearch-results"
    if not res.exists():
        return False
    return sorted(x.name for x in res.iterdir() if x.name != "archive")


def read_events():
    p = ROOT / "autoresearch-results" / "events.jsonl"
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def write_ledger(state):
    lines = [
        "# H6 Continuous Autoresearch — Candidate Ledger",
        "",
        "Updated: %s" % state["updated_at"],
        "",
        "Research status: **%s**   Current candidate: **%s**   Best checkpoint: `%s` (%.4f)" % (
            state["status"], state.get("current_candidate"), state["best_checkpoint"]["sha"][:12],
            state["best_checkpoint"].get("search_score", 0.0)),
        "",
        "| Candidate | Parent | Hypothesis | 10ep | 30ep | 200ep | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for cid in sorted(state["candidates"]):
        c = state["candidates"][cid]
        s10 = c.get("stage10_summary") or {}
        s30 = c.get("stage30_summary") or {}
        s200 = c.get("stage200_summary") or {}
        def fmt(s):
            if not s:
                return "-"
            return "%s (score %.3f)" % ("PASS" if s.get("gate_pass") else "FAIL", s.get("search_score", s.get("score", 0.0)))
        lines.append("| %s | `%s` | %s | %s | %s | %s | %s |" % (
            cid, c["parent_sha"][:12], (c.get("hypothesis") or "")[:60].replace("|", "/"),
            fmt(s10), fmt(s30), fmt(s200), c["status"]))
    lines += ["", "Failure modes / useful knowledge are recorded in `autoresearch-lifecycle/reports/`."]
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    LEDGER.write_text("\n".join(lines) + "\n", encoding="utf-8")


# --------------------------------------------------------------------------
# Stage 10ep: inner codex-autoresearch run
# --------------------------------------------------------------------------
GOAL_TEMPLATE = (
    "You are the research worker of the H6 CONTINUOUS AUTORESEARCH project, working on candidate {cid} "
    "(10ep screening stage). Parent checkpoint: {parent}. Working branch: {branch}. "
    "FIRST read AGENTS.md, tools/autoresearch/WORKER_GUIDE.md, autoresearch-lifecycle/LEDGER.md and the "
    "latest reports under autoresearch-lifecycle/reports/. "
    "{failure_note}"
    "Objective: design, implement and measure H6-internal algorithmic changes behind the stable "
    "--h6-variant H6-AR entry (start from the clean foundation QMC-GC + C003 + native APG ON) that move "
    "toward simultaneous A_last/A_inc improvement and F_last reduction on P0 and P3. Priority research "
    "directions: (A) boundary-local A-map dynamics / optimizer-scheduler continuity, (B) "
    "support-extrapolation-aware A fitting, then (C) composition-aware Gaussian transport, (D) "
    "discriminative LEBT basis geometry, (E) APG exposure diagnostics; any new source-grounded direction is allowed. "
    "Each iteration: one coherent falsifiable hypothesis; you may include several coordinated edits whose "
    "mathematical roles complement each other; keep changes in the approved scope; then call finish exactly "
    "once with a precise description. The verify command runs a real 10ep P0/P3 screen on the GPU server "
    "(about 35 minutes) and guard checks identity/activation/tests; do NOT launch training yourself. "
    "Promotion to 30ep happens only when a finished trial passes the frozen 10ep gate: all three canonical "
    "metrics strictly beat matched B0-H6WEIGHT and terminal per-task coverage is >=70% on BOTH P0 and P3. "
    "When that happens the outer controller stops this run and continues the candidate lifecycle. "
    "Never modify tools/, src/official_metrics.py, datasets, B0, or autoresearch-results; never use replay, "
    "task IDs/positions, protocol-specific settings, or modify evaluation. Do not ask questions; after "
    "finish or block, exit immediately."
)


def initial_hypothesis(state):
    if state["next_index"] == 1:
        return "Boundary-local A-map dynamics and support-extrapolation-aware A fitting on QMC-GC + C003 + native APG ON"
    return "Next mechanism from the failure analysis of the previous candidate"


def checkout_candidate_branch(cand):
    if C.git("status", "--porcelain").strip():
        raise RuntimeError("working tree is not clean; cannot switch to candidate branch")
    C.git("checkout", "-B", cand["branch"], cand["parent_sha"])
    log("checked out %s at %s" % (cand["branch"], cand["parent_sha"][:12]))


def launch_stage10(state, cand):
    cid = cand["id"]
    # Adopt an already-active inner run belonging to this candidate.
    st = skill_status()
    if st and st.get("status") == "active":
        if cand.get("run_id") and st.get("run_id") == cand["run_id"]:
            log("adopting active inner run %s" % cand["run_id"])
            cand["status"] = "stage10_running"
            save_state(state)
            return
        raise RuntimeError("another active inner run exists (%s); refusing to overwrite" % st.get("run_id"))
    if st is not None or has_unarchived_artifacts():
        archive_inner_run()

    checkout_candidate_branch(cand)
    failure_note = ""
    prev = cand.get("failure_context")
    if prev:
        failure_note = "Previous candidate failure context: %s. " % prev
    goal = GOAL_TEMPLATE.format(
        cid=cid, parent=cand["parent_sha"][:12], branch=cand["branch"], failure_note=failure_note)
    args = [
        "launch", "--goal", goal,
        "--scope", "src/approach",
        "--scope", "fsccl74/run_h6_reset.py",
        "--scope", "tests",
        "--scope", "research/h6_autoresearch",
        "--metric-name", "search_score",
        "--direction", "higher",
        "--verify", verify_command(),
        "--metric-key", "search_score",
        "--target", "100",
        "--guard", guard_command(),
        "--timeout-seconds", "5400",
        "--execution-policy", "danger-full-access",
        "--codex-bin", C.CFG["codex_bin"],
    ]
    log("launching codex-autoresearch for %s (baseline verify takes about 35 min)" % cid)
    cand["status"] = "stage10_launching"
    save_state(state)
    rc, out, err = run_skill(args, timeout=7200)
    if rc != 0:
        cand["launch_attempts"] = cand.get("launch_attempts", 0) + 1
        state["consecutive_launch_failures"] = state.get("consecutive_launch_failures", 0) + 1
        log("launch failed rc=%s (consecutive=%s) out=%s err=%s" % (
            rc, state["consecutive_launch_failures"], out.strip()[-800:], err.strip()[-800:]))
        if state["consecutive_launch_failures"] >= 3:
            # Repeated launch failure is an infrastructure fault, not an
            # algorithm failure: stop the controller cleanly instead of
            # spinning and spawning processes.
            state["status"] = "BLOCKED"
            state["blocked_reason"] = "launch_failed x%d: %s" % (
                state["consecutive_launch_failures"], err.strip()[-400:] or out.strip()[-400:])
            cand["failure_reason"] = state["blocked_reason"]
            log("INFRA BLOCKED: %s" % state["blocked_reason"])
            save_state(state)
            return
        if cand["launch_attempts"] >= 3:
            cand["status"] = "stage10_failed"
            cand["failure_reason"] = "launch_failed: %s" % (err.strip()[-400:] or out.strip()[-400:])
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
        else:
            cand["status"] = "new"
            time.sleep(min(60, 10 * cand["launch_attempts"]))
        save_state(state)
        return
    state["consecutive_launch_failures"] = 0
    try:
        payload = json.loads(out)
    except Exception:
        payload = {}
    cand["run_id"] = payload.get("run_id")
    cand["baseline_metric"] = payload.get("baseline")
    cand["status"] = "stage10_running"
    cand["updated_at"] = utc()
    if (payload.get("baseline") is not None and state["best_checkpoint"].get("kind") == "foundation"
            and state["best_checkpoint"].get("sha") == cand["parent_sha"]):
        state["best_checkpoint"]["search_score"] = float(payload["baseline"])
    save_state(state)
    log("candidate %s run_id=%s baseline=%s status=%s" % (cid, cand["run_id"], cand.get("baseline_metric"), payload.get("status")))
    if payload.get("status") == "active":
        try:
            ensure_inner_controller(state, cand)
        except Exception as exc:  # noqa: BLE001
            log("controller supervision warning after launch: %s" % exc)


def stage10_gate_artifact(sha):
    p = ROOT / "autoresearch-lifecycle" / "verify" / sha[:12] / "result.json"
    if not p.is_file():
        return None
    try:
        res = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not res.get("ok") or res.get("head") != sha or res.get("stage") != "10ep":
        return None
    if res.get("variant") != C.CFG["candidate_variant"]:
        return None
    return res


def poll_stage10(state, cand):
    events = read_events()
    seen = set(cand.get("trials_seen", []))
    promote = cand.get("promote_sha")
    promote_score = cand.get("promote_score")
    for ev in events:
        if ev.get("event") != "iteration":
            continue
        sha = ev.get("trial_commit")
        if not sha or sha in seen:
            continue
        seen.add(sha)
        res = stage10_gate_artifact(sha)
        trial = {
            "iteration": ev.get("iteration"), "trial_commit": sha, "outcome": ev.get("outcome"),
            "description": ev.get("description"), "trial_metric": ev.get("trial_metric"),
            "guard": ev.get("guard"), "head": ev.get("head"),
        }
        if res is not None:
            trial.update({
                "search_score": res["search_score"], "gate_pass": bool(res.get("gate_pass_10ep")),
                "seeds": res.get("seeds"),
                "deltas": {p: res["protocols"][p].get("mean_signed_deltas", res["protocols"][p].get("signed_deltas")) for p in ("P0", "P3")},
                "coverage": {p: res["protocols"][p]["terminal_coverage_count"] for p in ("P0", "P3")},
            })
        else:
            trial.update({"search_score": None, "gate_pass": False})
        cand.setdefault("trials", []).append(trial)
        log("candidate %s trial #%s %s score=%s gate=%s keep=%s" % (
            cand["id"], trial["iteration"], sha[:12], trial["search_score"], trial["gate_pass"], trial["outcome"]))

        if ev.get("outcome") == "keep" and ev.get("guard") == "pass":
            if res is not None and res["search_score"] > state["best_checkpoint"].get("search_score", -1e9):
                state["best_checkpoint"] = {
                    "sha": sha, "search_score": res["search_score"], "candidate_id": cand["id"],
                    "kind": "trial", "updated_at": utc(),
                }
                log("best_checkpoint -> %s score=%.4f" % (sha[:12], res["search_score"]))
        if trial["gate_pass"] and not promote:
            promote = sha
            promote_score = trial["search_score"]
    cand["trials_seen"] = sorted(seen)
    if promote:
        cand["promote_sha"] = promote
        cand["promote_score"] = promote_score
    save_state(state)

    st = skill_status()
    if not promote and st and st.get("status") == "active":
        st = ensure_inner_controller(state, cand)
    if promote:
        if st and st.get("status") == "active":
            rt = st.get("runtime") or {}
            if rt.get("controller_alive"):
                log("trial %s passed 10ep gate; requesting stop of inner run" % promote[:12])
                run_skill(["stop"], timeout=120)
                deadline = time.time() + 3 * 3600
                while time.time() < deadline:
                    time.sleep(20)
                    st = skill_status()
                    if st is None:
                        continue
                    rt = st.get("runtime") or {}
                    if st.get("status") not in ("active",) and not rt.get("controller_alive") and not rt.get("child_alive"):
                        break
                else:
                    raise RuntimeError("inner run did not stop within 3h after promotion")
            else:
                # Controller is gone.  If a worker is still alive, give it a
                # chance to finish its current experiment and exit; otherwise
                # force-terminate it and clean the tree so the run can be
                # closed through the skill CLI as an orphaned active run.
                log("trial %s passed 10ep gate (controller absent); waiting for worker" % promote[:12])
                deadline = time.time() + 900
                while time.time() < deadline:
                    stx = skill_status() or {}
                    rtx = stx.get("runtime") or {}
                    if not rtx.get("child_alive") or stx.get("status") != "active":
                        break
                    time.sleep(5)
                stx = skill_status() or {}
                rtx = stx.get("runtime") or {}
                if rtx.get("child_alive"):
                    log("worker still alive after 900s; terminating orphan worker tree")
                    force_kill_worker()
                rc_stop, out_stop, err_stop = run_skill(["stop"], timeout=120)
                if rc_stop != 0:
                    log("orphan stop failed rc=%s err=%s; cleaning tree and retrying" % (rc_stop, err_stop.strip()[-300:]))
                    force_kill_worker()
                    rc_stop, out_stop, err_stop = run_skill(["stop"], timeout=120)
                    if rc_stop != 0:
                        raise RuntimeError("cannot stop orphaned inner run: %s" % (err_stop.strip()[-300:] or out_stop.strip()[-300:]))
                st = skill_status() or {}
        else:
            st = skill_status()
        # wait for any residual worker to disappear
        deadline = time.time() + 600
        while time.time() < deadline:
            st2 = skill_status()
            if st2 is None or (not (st2.get("runtime") or {}).get("controller_alive")
                               and not (st2.get("runtime") or {}).get("child_alive")):
                break
            time.sleep(10)
        res = stage10_gate_artifact(promote) or {}
        archive_inner_run()
        cand["candidate_sha"] = promote
        cand["stage10_summary"] = {
            "gate_pass": True, "search_score": res.get("search_score"), "seeds": res.get("seeds"),
            "deltas": {p: (res.get("protocols", {}).get(p, {}).get("mean_signed_deltas")
                           or res.get("protocols", {}).get(p, {}).get("signed_deltas")) for p in ("P0", "P3")},
            "coverage": {p: res.get("protocols", {}).get(p, {}).get("terminal_coverage_count") for p in ("P0", "P3")},
            "artifact": str(ROOT / "autoresearch-lifecycle" / "verify" / promote[:12] / "result.json"),
        }
        if res.get("search_score") is not None and res["search_score"] > state["best_checkpoint"].get("search_score", -1e9):
            state["best_checkpoint"] = {"sha": promote, "search_score": res["search_score"],
                                        "candidate_id": cand["id"], "kind": "candidate", "updated_at": utc()}
        cand["status"] = "stage30_running"
        cand["updated_at"] = utc()
        save_state(state)
        write_candidate_report(cand)
        log("candidate %s promoted at %s -> stage30" % (cand["id"], promote[:12]))
        return

    status = st.get("status") if st else None
    if status in ("complete", "stopped", "blocked", "error"):
        rt = (st or {}).get("runtime") or {}
        # If the controller reports terminal but a worker is still alive, wait a bit.
        if rt.get("child_alive"):
            return
        archive_inner_run()
        cand["status"] = "stage10_failed"
        cand["failure_reason"] = "inner run ended with status=%s (no 10ep gate pass)" % status
        last = (cand.get("trials") or [None])[-1]
        cand["failure_context"] = (
            "%s ended with status %s; %d trials; last trial: %s" % (
                cand["id"], status, len(cand.get("trials") or []),
                (last or {}).get("description") or "none"))
        state["last_failed_candidate"] = cand["id"]
        state["current_candidate"] = None
        cand["updated_at"] = utc()
        save_state(state)
        write_candidate_report(cand)
        log("candidate %s stage10 failed: %s" % (cand["id"], cand["failure_reason"]))


def pick_next_from_failure(state):
    """Create the next candidate, carrying the failure knowledge."""
    prev_id = state.get("last_failed_candidate")
    prev = state["candidates"].get(prev_id) if prev_id else None
    cand = None
    cid = "C%03d" % state["next_index"]
    prev_failure = ""
    if prev is not None:
        prev_failure = (prev.get("failure_context") or prev.get("failure_reason") or "")
        prev_failure = "Previous candidate %s ended %s. " % (prev_id, prev.get("status")) + prev_failure
    hypothesis = initial_hypothesis(state)
    state["next_index"] += 1
    parent = state["best_checkpoint"]
    cand = {
        "id": cid,
        "parent_sha": parent["sha"],
        "parent_candidate": parent.get("candidate_id", "foundation"),
        "hypothesis": hypothesis,
        "status": "new",
        "branch": "ar/%s-10ep" % cid,
        "trials_seen": [],
        "trials": [],
        "launch_attempts": 0,
        "failure_context": prev_failure,
        "created_at": utc(),
        "updated_at": utc(),
    }
    state["candidates"][cid] = cand
    state["current_candidate"] = cid
    save_state(state)
    log("created candidate %s (parent=%s) after %s" % (cid, parent["sha"][:12], prev_id))
    return cand


# --------------------------------------------------------------------------
# Stage 30ep / 200ep validation
# --------------------------------------------------------------------------
def run_validation(state, cand, stage):
    cid = cand["id"]
    sha = cand["candidate_sha"]
    report_dir = REPORTS
    report_dir.mkdir(parents=True, exist_ok=True)
    log_path = report_dir / ("validation_%s_%s.log" % (cid, stage))
    cmd = [PY, str(HERE / "stage_validate.py"), "--candidate", sha, "--candidate-id", cid, "--stage", stage]
    log("starting %s validation for %s at %s" % (stage, cid, sha[:12]))
    with open(log_path, "a", encoding="utf-8") as lf:
        lf.write("\n=== %s start %s ===\n" % (utc(), " ".join(cmd)))
        lf.flush()
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        rc = proc.wait()
    log("%s validation subprocess rc=%s" % (stage, rc))
    res_path = LIFECYCLE / "validation" / cid / stage / "result.json"
    if not res_path.is_file():
        return None
    try:
        res = json.loads(res_path.read_text(encoding="utf-8"))
    except Exception:
        return None
    if not res.get("ok") or res.get("candidate_sha") != sha:
        return None
    return res

def summarize_validation(res):
    out = {"gate_pass": bool(res.get("gate_pass")), "score": 0.0, "delta": {}, "coverage": {}}
    ds = []
    for p in ("P0", "P3"):
        po = res["protocols"][p]
        md = po["mean_signed_deltas"]
        out["delta"][p] = md
        out["coverage"][p] = "%d/%d" % (po["terminal_coverage_count"],
                                        C.CFG["protocols"][p]["num_tasks"])
        ds.extend(md.values())
    out["score"] = sum(ds) / float(len(ds)) if ds else 0.0
    return out


def write_candidate_report(cand):
    REPORTS.mkdir(parents=True, exist_ok=True)
    lines = ["# Candidate %s — %s" % (cand["id"], cand["status"]), "",
             "- parent: `%s` (%s)" % (cand["parent_sha"], cand.get("parent_candidate")),
             "- branch: `%s`" % cand.get("branch"),
             "- candidate SHA: `%s`" % cand.get("candidate_sha"),
             "- hypothesis: %s" % cand.get("hypothesis"), ""]
    if cand.get("stage10_summary"):
        lines.append("## 10ep\n`%s`" % json.dumps(cand["stage10_summary"], sort_keys=True))
    if cand.get("stage30_summary"):
        lines.append("## 30ep\n`%s`" % json.dumps(cand["stage30_summary"], sort_keys=True))
    if cand.get("stage200_summary"):
        lines.append("## 200ep\n`%s`" % json.dumps(cand["stage200_summary"], sort_keys=True))
    if cand.get("failure_reason"):
        lines.append("## Failure reason\n%s" % cand["failure_reason"])
    trials = cand.get("trials") or []
    if trials:
        lines.append("\n## Inner trials")
        lines.append("| # | sha | outcome | score | gate | description |")
        lines.append("|---|---|---|---|---|---|")
        for t in trials:
            sc = t.get("search_score")
            lines.append("| %s | `%s` | %s | %s | %s | %s |" % (
                t.get("iteration"), str(t.get("trial_commit"))[:12], t.get("outcome"),
                ("%.4f" % sc) if isinstance(sc, (int, float)) else "n/a",
                t.get("gate_pass"), (t.get("description") or "")[:80].replace("|", "/")))
    (REPORTS / ("%s.md" % cand["id"])).write_text("\n".join(lines) + "\n", encoding="utf-8")


def validate_loop(state, cand, stage):
    """Run/retry validation deterministically until a result exists."""
    attempts = 0
    while True:
        res = run_validation(state, cand, stage)
        if res is not None:
            break
        attempts += 1
        log("%s validation produced no valid result (attempt %d)" % (stage, attempts))
        if attempts >= 2:
            cand["status"] = "%s_failed" % stage
            cand["failure_reason"] = "%s validation failed (measurement/identity fault; see reports/validation_%s_%s.log)" % (stage, cand["id"], stage)
            cand["failure_context"] = "%s %s validation could not be completed" % (cand["id"], stage)
            cand["updated_at"] = utc()
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
            save_state(state)
            write_candidate_report(cand)
            return
        time.sleep(60)
    summary = summarize_validation(res)
    cand["%s_summary" % ("stage30" if stage == "30ep" else "stage200")] = summary
    cand["updated_at"] = utc()
    if stage == "30ep":
        if summary["gate_pass"]:
            cand["status"] = "stage200_running"
            save_state(state)
            write_candidate_report(cand)
            log("candidate %s passed 30ep -> stage200" % cand["id"])
        else:
            cand["status"] = "stage30_failed"
            cand["failure_reason"] = "30ep gate failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 30ep gate: deltas %s coverage %s" % (
                cand["id"], json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]))
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
            save_state(state)
            write_candidate_report(cand)
            log("candidate %s failed 30ep" % cand["id"])
    else:
        if summary["gate_pass"]:
            cand["status"] = "accepted"
            state["status"] = "ACCEPTED"
            state["accepted"] = {"candidate_id": cand["id"], "sha": cand["candidate_sha"], "at": utc()}
            save_state(state)
            write_candidate_report(cand)
            log("RESEARCH_ACCEPTED: candidate %s sha=%s" % (cand["id"], cand["candidate_sha"]))
        else:
            cand["status"] = "stage200_failed"
            cand["failure_reason"] = "200ep gate failed: %s" % json.dumps(summary["delta"], sort_keys=True)
            cand["failure_context"] = "%s failed 200ep gate: deltas %s coverage %s" % (
                cand["id"], json.dumps(summary["delta"], sort_keys=True), json.dumps(summary["coverage"]))
            state["last_failed_candidate"] = cand["id"]
            state["current_candidate"] = None
            save_state(state)
            write_candidate_report(cand)
            log("candidate %s failed 200ep -> next candidate" % cand["id"])


def main():
    LIFECYCLE.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    state = load_state()
    if state is None:
        foundation = C.git_head()
        state = {
            "schema": 1, "created_at": utc(), "updated_at": utc(), "pid": os.getpid(),
            "status": "RUNNING", "foundation_sha": foundation,
            "best_checkpoint": {"sha": foundation, "search_score": -1e9, "candidate_id": "foundation",
                                "kind": "foundation", "updated_at": utc()},
            "next_index": 1, "current_candidate": None, "candidates": {}, "accepted": None,
        }
        # baseline check score is filled when the first launch completes
    if state.get("pid") and state["pid"] != os.getpid():
        try:
            os.kill(int(state["pid"]), 0)
            print("another lifecycle controller is alive (pid %s); exiting" % state["pid"])
            return 0
        except OSError:
            pass
    state["pid"] = os.getpid()
    save_state(state)
    log("lifecycle controller start pid=%s status=%s" % (os.getpid(), state["status"]))

    while True:
        if state["status"] in ("ACCEPTED", "BLOCKED"):
            log("controller exits with status %s" % state["status"])
            return 0
        had_error = False
        try:
            cid = state.get("current_candidate")
            if not cid:
                cand = pick_next_from_failure(state)
            else:
                cand = state["candidates"][cid]
            st = cand["status"]
            if st == "new":
                launch_stage10(state, cand)
            elif st in ("stage10_launching", "stage10_running"):
                # stage10_launching can only be observed after a crash mid-launch
                if st == "stage10_launching":
                    cand["status"] = "new"
                    save_state(state)
                else:
                    poll_stage10(state, cand)
            elif st == "stage30_running":
                validate_loop(state, cand, "30ep")
            elif st == "stage200_running":
                validate_loop(state, cand, "200ep")
            elif st == "accepted":
                state["status"] = "ACCEPTED"
                save_state(state)
            elif st.endswith("_failed"):
                if state.get("current_candidate"):
                    state["current_candidate"] = None
                    save_state(state)
            else:
                raise RuntimeError("unknown candidate status %r" % st)
        except Exception as exc:  # noqa: BLE001
            had_error = True
            state["consecutive_errors"] = state.get("consecutive_errors", 0) + 1
            log("CONTROLLER EXCEPTION #%d: %s\n%s" % (
                state["consecutive_errors"], exc, traceback.format_exc()[-1500:]))
            try:
                save_state(state)
            except Exception:
                pass
            if state["consecutive_errors"] >= 12:
                state["status"] = "BLOCKED"
                state["blocked_reason"] = "controller exception loop: %s" % exc
                log("INFRA BLOCKED after repeated exceptions: %s" % exc)
                try:
                    save_state(state)
                except Exception:
                    pass
                return 2
        if not had_error:
            state["consecutive_errors"] = 0
            time.sleep(10)
        else:
            time.sleep(min(60, 10 * (2 ** min(state["consecutive_errors"] - 1, 3))))


if __name__ == "__main__":
    raise SystemExit(main())
