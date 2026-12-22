#!/usr/bin/env python3
"""Session-backed Agent task queue for Executor-native Autoresearch (ENM-2).

The WorkBuddy application Agent itself is the scientific reasoning engine.
No external CLI and no credentials are involved: the deterministic Controller
writes a structured research task here; a scheduled in-app Agent session
claims one task, reads the research memory, designs/implements the candidate,
and submits the structured output.  The Controller independently validates
the output and diff, commits, and continues the experiment lifecycle.

Queue files live under ``autoresearch-lifecycle/agents/tasks`` (git-ignored).
The queue is single-writer (Controller owns state; one Agent session claims a
task at a time) and retry-safe: an unclaimed/stale task can be reclaimed.
"""
from __future__ import annotations

import calendar
import json
import os
import pathlib
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import native_agent as NA  # noqa: E402

TASKS_DIRNAME = "tasks"
DEFAULT_CLAIM_TTL = 3600


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def tasks_dir(lifecycle_dir):
    return pathlib.Path(lifecycle_dir) / "agents" / TASKS_DIRNAME


def _task_path(lifecycle_dir, task_id):
    return tasks_dir(lifecycle_dir) / ("%s.json" % task_id)


def _out_path(lifecycle_dir, task_id):
    return tasks_dir(lifecycle_dir) / ("%s.output.json" % task_id)


def _atomic_write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(path))


def write_task(lifecycle_dir, task, kind="candidate", candidate_id="", attempt=1, ttl=DEFAULT_CLAIM_TTL):
    """Create a pending task from the Controller's structured task payload."""
    task_id = "%s_%s_%02d_%s" % (kind, candidate_id or "unknown", int(attempt), uuid.uuid4().hex[:8])
    rec = {
        "task_id": task_id, "kind": kind, "candidate_id": candidate_id, "attempt": int(attempt),
        "status": "pending", "created_utc": _utc(), "claim_ttl_seconds": int(ttl),
        "claimed_by": None, "claimed_utc": None, "completed_utc": None,
        "task": dict(task),
    }
    _atomic_write(_task_path(lifecycle_dir, task_id), rec)
    return rec


def list_tasks(lifecycle_dir, statuses=None):
    d = tasks_dir(lifecycle_dir)
    out = []
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.json")):
        if p.name.endswith(".output.json"):
            continue
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if statuses and rec.get("status") not in statuses:
            continue
        out.append(rec)
    return out


def list_pending(lifecycle_dir):
    return [r for r in list_tasks(lifecycle_dir, statuses=("pending",))]


def reclaim_stale(lifecycle_dir, now=None):
    """Release claims that exceeded their TTL so a dead Agent cannot block research."""
    now = time.time() if now is None else now
    released = []
    for rec in list_tasks(lifecycle_dir, statuses=("claimed",)):
        at = rec.get("claimed_utc") or ""
        try:
            epoch = calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ"))
        except Exception:
            epoch = 0
        if now - epoch >= int(rec.get("claim_ttl_seconds") or DEFAULT_CLAIM_TTL):
            rec["status"] = "pending"
            rec["claimed_by"] = None
            rec["claimed_utc"] = None
            _atomic_write(_task_path(lifecycle_dir, rec["task_id"]), rec)
            released.append(rec["task_id"])
    return released


def claim_task(lifecycle_dir, task_id=None, agent_session_id=None):
    """Claim the oldest pending task (or a specific one). Returns the record or None."""
    reclaim_stale(lifecycle_dir)
    candidates = list_pending(lifecycle_dir)
    if task_id:
        candidates = [r for r in candidates if r["task_id"] == task_id]
    if not candidates:
        return None
    rec = candidates[0]
    rec["status"] = "claimed"
    rec["claimed_by"] = agent_session_id or ("session-%s" % uuid.uuid4().hex[:8])
    rec["claimed_utc"] = _utc()
    _atomic_write(_task_path(lifecycle_dir, rec["task_id"]), rec)
    return rec


def submit_output(lifecycle_dir, task_id, output):
    """Validate and persist a structured Agent output for a claimed task."""
    path = _task_path(lifecycle_dir, task_id)
    if not path.is_file():
        return False, ["task %s not found" % task_id]
    rec = json.loads(path.read_text(encoding="utf-8"))
    if rec.get("status") != "claimed":
        return False, ["task %s is not claimed" % task_id]
    kind = rec.get("kind")
    if kind == "candidate":
        ok, errs = NA.validate_candidate_output(output, rec.get("candidate_id") or "")
    elif kind == "postmortem":
        ok, errs = NA.validate_postmortem_output(
            output, rec.get("candidate_id") or "", (rec.get("task") or {}).get("stage") or "")
    else:
        ok, errs = False, ["unknown task kind %r" % kind]
    if not ok:
        return False, errs
    _atomic_write(_out_path(lifecycle_dir, task_id), {
        "task_id": task_id, "kind": kind, "candidate_id": rec.get("candidate_id"),
        "status": "submitted", "submitted_utc": _utc(), "claimed_by": rec.get("claimed_by"),
        "output": output,
    })
    rec["status"] = "done"
    rec["completed_utc"] = _utc()
    _atomic_write(path, rec)
    return True, []


def read_output(lifecycle_dir, task_id):
    p = _out_path(lifecycle_dir, task_id)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def task_status(lifecycle_dir, task_id):
    p = _task_path(lifecycle_dir, task_id)
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("status")
    except Exception:
        return None


# --------------------------------------------------------------------------
# CLI used by the scheduled in-app Agent session
# --------------------------------------------------------------------------
def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("usage: session_agent.py {list|claim|submit|status} [--root DIR] [--task-id ID] [--output FILE]")
        return 0
    cmd = argv[0]
    root = pathlib.Path(C.ROOT)
    if "--root" in argv:
        root = pathlib.Path(argv[argv.index("--root") + 1])
    life = root / "autoresearch-lifecycle"
    task_id = argv[argv.index("--task-id") + 1] if "--task-id" in argv else None
    try:
        if cmd == "list":
            print(json.dumps(list_tasks(life, statuses=("pending", "claimed")), indent=1, ensure_ascii=False))
            return 0
        if cmd == "claim":
            rec = claim_task(life, task_id=task_id, agent_session_id=os.environ.get("CODEBUDDY_SESSION_ID"))
            print(json.dumps(rec, indent=1, ensure_ascii=False) if rec else "{}")
            return 0 if rec else 1
        if cmd == "submit":
            if not task_id or "--output" not in argv:
                print("submit requires --task-id and --output"); return 2
            out = json.loads(pathlib.Path(argv[argv.index("--output") + 1]).read_text(encoding="utf-8"))
            ok, errs = submit_output(life, task_id, out)
            print(json.dumps({"ok": ok, "errors": errs}, indent=1))
            return 0 if ok else 1
        if cmd == "status":
            print(json.dumps({"task_id": task_id, "status": task_status(life, task_id)}, indent=1))
            return 0
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"ok": False, "error": repr(exc)}, indent=1))
        return 1
    print("unknown command %r" % cmd)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
