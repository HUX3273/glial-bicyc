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
import contextlib
import json
import os
import pathlib
import random
import shutil
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import native_agent as NA  # noqa: E402

TASKS_DIRNAME = "tasks"
# Lease must be materially longer than the hourly automation interval.
DEFAULT_CLAIM_TTL = 7200
LEASE_RENEW_SECONDS = 3600
LOCK_STALE_SECONDS = 300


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


def _lock_path(lifecycle_dir, name="queue"):
    return tasks_dir(lifecycle_dir) / (".%s.lock" % name)


def _task_lock_path(lifecycle_dir, task_id):
    return _lock_path(lifecycle_dir, "task_" + str(task_id).replace("/", "_"))


@contextlib.contextmanager
def _cross_process_lock(path, timeout=30.0):
    """Cross-process exclusive lock via O_EXCL lock file (Windows-safe).

    A stale lock file is broken only after LOCK_STALE_SECONDS, which covers a
    crashed Agent session without allowing a live holder's lock to be stolen.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.time() + float(timeout)
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.write(fd, ("%s\n" % os.getpid()).encode("ascii"))
            os.close(fd)
            break
        except FileExistsError:
            try:
                age = time.time() - path.stat().st_mtime
            except Exception:
                age = 0.0
            if age > LOCK_STALE_SECONDS:
                try:
                    path.unlink()
                except Exception:
                    pass
                continue
            if time.time() >= deadline:
                raise RuntimeError("timed out acquiring queue lock %s" % path.name)
            time.sleep(0.05 + random.random() * 0.1)
        except Exception:
            raise
    try:
        yield
    finally:
        try:
            path.unlink()
        except Exception:
            pass


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_task(lifecycle_dir, task, kind="candidate", candidate_id="", attempt=1, ttl=DEFAULT_CLAIM_TTL):
    """Create a pending task from the Controller's structured task payload."""
    task_id = "%s_%s_%02d_%s" % (kind, candidate_id or "unknown", int(attempt), uuid.uuid4().hex[:8])
    rec = {
        "task_id": task_id, "kind": kind, "candidate_id": candidate_id, "attempt": int(attempt),
        "status": "pending", "created_utc": _utc(), "claim_ttl_seconds": int(ttl),
        "claimed_by": None, "claimed_by_is_real": False, "claim_token": None,
        "claimed_utc": None, "lease_expires_epoch": None, "last_heartbeat_utc": None,
        "heartbeat_count": 0, "generation": 0, "completed_utc": None,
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
        rec = _load(p)
        if rec is None:
            continue
        if statuses and rec.get("status") not in statuses:
            continue
        out.append(rec)
    return out


def list_pending(lifecycle_dir):
    return [r for r in list_tasks(lifecycle_dir, statuses=("pending",))]


def _lease_expiry(rec, now=None):
    exp = rec.get("lease_expires_epoch")
    if isinstance(exp, (int, float)):
        return float(exp)
    at = rec.get("claimed_utc") or ""
    try:
        epoch = calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ"))
    except Exception:
        epoch = 0.0
    return float(epoch) + float(rec.get("claim_ttl_seconds") or DEFAULT_CLAIM_TTL)


def _reclaim_stale_unlocked(lifecycle_dir, now=None):
    now = time.time() if now is None else now
    released = []
    for rec in list_tasks(lifecycle_dir, statuses=("claimed",)):
        if _lease_expiry(rec, now) <= now:
            path = _task_path(lifecycle_dir, rec["task_id"])
            rec["status"] = "pending"
            rec["claimed_by"] = None
            rec["claimed_by_is_real"] = False
            rec["claim_token"] = None          # old token is immediately invalid
            rec["claimed_utc"] = None
            rec["lease_expires_epoch"] = None
            rec["last_heartbeat_utc"] = None
            rec["heartbeat_count"] = 0
            rec["generation"] = int(rec.get("generation", 0)) + 1
            _atomic_write(path, rec)
            released.append(rec["task_id"])
    return released


def reclaim_stale(lifecycle_dir, now=None):
    """Release claims whose lease expired without a valid renewal."""
    with _cross_process_lock(_lock_path(lifecycle_dir)):
        return _reclaim_stale_unlocked(lifecycle_dir, now=now)


def _create_claim_worktree(lifecycle_dir, task_id, generation):
    """Create an isolated per-claim worktree at current HEAD (best effort)."""
    try:
        repo = pathlib.Path(lifecycle_dir).resolve().parent
        if not (repo / ".git").exists():
            return None
        root = pathlib.Path(lifecycle_dir) / "worktrees"
        root.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(task_id))
        wt = root / ("%s_g%d" % (safe, int(generation)))
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=str(repo),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        proc = subprocess.run(["git", "worktree", "add", "--detach", str(wt), "HEAD"], cwd=str(repo),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 0 and wt.is_dir():
            return str(wt)
    except Exception:
        pass
    return None


def claim_task(lifecycle_dir, task_id=None, agent_session_id=None, ttl=None):
    """Atomically claim the oldest pending task; returns a record with claim_token."""
    with _cross_process_lock(_lock_path(lifecycle_dir)):
        _reclaim_stale_unlocked(lifecycle_dir)
        candidates = list_pending(lifecycle_dir)
        if task_id:
            candidates = [r for r in candidates if r["task_id"] == task_id]
        if not candidates:
            return None
        rec = candidates[0]
        now = time.time()
        sid = str(agent_session_id or "").strip()
        rec["status"] = "claimed"
        rec["claimed_by"] = sid or "unattributed-session"
        rec["claimed_by_is_real"] = bool(sid)
        rec["claim_token"] = uuid.uuid4().hex
        rec["claimed_utc"] = _utc()
        rec["claim_ttl_seconds"] = int(ttl or rec.get("claim_ttl_seconds") or DEFAULT_CLAIM_TTL)
        rec["lease_expires_epoch"] = now + float(rec["claim_ttl_seconds"])
        rec["last_heartbeat_utc"] = _utc()
        rec["heartbeat_count"] = 0
        rec["generation"] = int(rec.get("generation", 0)) + 1
        try:
            _iso = (os.environ.get("H6_WORKTREE_ISOLATION") == "1"
                    or bool((rec.get("task") or {}).get("worktree_isolation", False))
                    or bool(((C.CFG.get("infra_policy") or {}).get("worker_worktree_isolation", False))))
        except Exception:
            _iso = False
        rec["worktree"] = (_create_claim_worktree(lifecycle_dir, rec["task_id"], rec["generation"])
                           if _iso else None)
        _atomic_write(_task_path(lifecycle_dir, rec["task_id"]), rec)
        return rec


def renew_lease(lifecycle_dir, task_id, claim_token, extend_seconds=LEASE_RENEW_SECONDS):
    """Agent heartbeat: extend the claim only while its token is still current."""
    with _cross_process_lock(_lock_path(lifecycle_dir)):
        path = _task_path(lifecycle_dir, task_id)
        rec = _load(path)
        if rec is None or rec.get("status") != "claimed":
            return False
        if not claim_token or rec.get("claim_token") != claim_token:
            return False
        now = time.time()
        if _lease_expiry(rec, now) <= now:
            return False
        rec["lease_expires_epoch"] = max(now, float(rec.get("lease_expires_epoch") or now)) + float(extend_seconds)
        rec["last_heartbeat_utc"] = _utc()
        rec["heartbeat_count"] = int(rec.get("heartbeat_count", 0)) + 1
        _atomic_write(path, rec)
        return True


def claim_is_current(lifecycle_dir, task_id, claim_token, generation=None):
    """Fencing check: token (and optional generation) must match the live claim."""
    rec = read_task(lifecycle_dir, task_id)
    if not isinstance(rec, dict) or rec.get("status") != "claimed":
        return False, "task is not claimed"
    if not claim_token or rec.get("claim_token") != claim_token:
        return False, "claim token mismatch"
    if generation is not None and int(generation) != int(rec.get("generation", 0)):
        return False, "claim generation mismatch"
    if _lease_expiry(rec) <= time.time():
        return False, "claim lease expired"
    return True, "current"


def submit_output(lifecycle_dir, task_id, output, claim_token=None, generation=None):
    """Validate and persist one output for a claimed task; never overwrite."""
    with _cross_process_lock(_task_lock_path(lifecycle_dir, task_id)):
        path = _task_path(lifecycle_dir, task_id)
        rec = _load(path)
        if rec is None:
            return False, ["task %s not found" % task_id]
        if rec.get("status") != "claimed":
            return False, ["task %s is not claimed" % task_id]
        expected = rec.get("claim_token")
        if expected and claim_token != expected:
            return False, ["claim token mismatch (stale or concurrent Agent rejected)"]
        if not expected and not rec.get("legacy_claim"):
            return False, ["task has no active claim token"]
        if generation is not None and int(generation) != int(rec.get("generation", 0)):
            return False, ["claim generation mismatch (stale Agent rejected)"]
        if _lease_expiry(rec) <= time.time():
            return False, ["claim lease expired; renew or reclaim before submitting"]
        kind = rec.get("kind")
        if kind == "candidate":
            ok, errs = NA.validate_candidate_output(output, rec.get("candidate_id") or "")
        elif kind == "postmortem":
            ok, errs = NA.validate_postmortem_output(
                output, rec.get("candidate_id") or "", (rec.get("task") or {}).get("stage") or "")
        elif kind == "evolve":
            # ONE output must satisfy BOTH the postmortem and successor candidate halves.
            ok, errs = NA.validate_candidate_output(output, rec.get("candidate_id") or "")
            if ok and not (bool(str(output.get("analysis_summary") or "").strip())
                           or bool(output.get("lessons"))):
                ok, errs = False, ["evolve output missing postmortem analysis_summary/lessons"]
        else:
            ok, errs = False, ["unknown task kind %r" % kind]
        if not ok:
            return False, errs
        out_path = _out_path(lifecycle_dir, task_id)
        if out_path.exists():
            return False, ["output already submitted for %s" % task_id]
        payload = {
            "task_id": task_id, "kind": kind, "candidate_id": rec.get("candidate_id"),
            "status": "submitted", "submitted_utc": _utc(), "claimed_by": rec.get("claimed_by"),
            "claim_token": claim_token, "generation": rec.get("generation", 0),
            "claim_generation": rec.get("generation", 0),
            "worktree": rec.get("worktree"),
            "output": output,
        }
        try:
            with open(str(out_path), "x", encoding="utf-8") as fh:
                fh.write(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
        except FileExistsError:
            return False, ["output already submitted for %s" % task_id]
        rec["status"] = "done"
        rec["completed_utc"] = _utc()
        rec["claim_token"] = None
        _atomic_write(path, rec)
        return True, []


def read_task(lifecycle_dir, task_id):
    p = _task_path(lifecycle_dir, task_id)
    return _load(p) if p.is_file() else None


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
        print("usage: session_agent.py {list|claim|renew|submit|status} [--root DIR] [--task-id ID] [--claim-token TOKEN] [--output FILE] [--extend SEC]")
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
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            gen = argv[argv.index("--generation") + 1] if "--generation" in argv else None
            ok, errs = submit_output(life, task_id, out, claim_token=token, generation=gen)
            print(json.dumps({"ok": ok, "errors": errs}, indent=1))
            return 0 if ok else 1
        if cmd == "check":
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            gen = argv[argv.index("--generation") + 1] if "--generation" in argv else None
            ok, reason = claim_is_current(life, task_id, token, gen) if task_id else (False, "missing --task-id")
            print(json.dumps({"ok": ok, "reason": reason}, indent=1))
            return 0 if ok else 1
        if cmd == "renew":
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            ext = int(argv[argv.index("--extend") + 1]) if "--extend" in argv else LEASE_RENEW_SECONDS
            ok = bool(task_id and token and renew_lease(life, task_id, token, ext))
            print(json.dumps({"ok": ok, "task_id": task_id}, indent=1))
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
