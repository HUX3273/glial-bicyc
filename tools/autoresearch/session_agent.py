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
import hashlib
import json
import os
import pathlib
import random
import shutil
import subprocess
import sys
import threading
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import h6_common as C  # noqa: E402
import native_agent as NA  # noqa: E402
import research_memory as RM  # noqa: E402
import pin_consistency as PC  # noqa: E402
import manual_anchors as MA  # noqa: E402

TASKS_DIRNAME = "tasks"
# Lease must be materially longer than the hourly automation interval.
DEFAULT_CLAIM_TTL = 7200
LEASE_RENEW_SECONDS = 3600
# Kept for diagnostics/backward compatibility only.  Mutual exclusion uses
# OS-level locks (released by the kernel on process death), so a live holder
# is never pre-empted by an age threshold.
LOCK_STALE_SECONDS = 300
LOCK_ACQUIRE_TIMEOUT = 30.0

try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover - Windows
    fcntl = None
try:  # Windows
    import msvcrt
except ImportError:  # pragma: no cover - POSIX
    msvcrt = None

_THREAD_LOCKS = {}
_THREAD_LOCKS_GUARD = threading.Lock()


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def tasks_dir(lifecycle_dir):
    return pathlib.Path(lifecycle_dir) / "agents" / TASKS_DIRNAME


def _task_path(lifecycle_dir, task_id):
    return tasks_dir(lifecycle_dir) / ("%s.json" % task_id)


def _out_path(lifecycle_dir, task_id):
    return tasks_dir(lifecycle_dir) / ("%s.output.json" % task_id)


def _atomic_write(path, obj):
    """Atomic JSON write (unique temp + flush/fsync + os.replace); fail-closed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("%s.tmp.%s" % (path.name, uuid.uuid4().hex[:8]))
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp), str(path))
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except Exception:
            pass
        raise


def _lock_path(lifecycle_dir, name="queue"):
    return tasks_dir(lifecycle_dir) / (".%s.lock" % name)


def _thread_lock_for(path):
    key = str(pathlib.Path(path).resolve())
    with _THREAD_LOCKS_GUARD:
        lk = _THREAD_LOCKS.get(key)
        if lk is None:
            lk = threading.RLock()
            _THREAD_LOCKS[key] = lk
        return lk


def _process_start_epoch(pid):
    """Best-effort process creation time (epoch seconds) for owner fencing."""
    try:
        pid = int(pid)
    except Exception:
        return None
    if pid <= 0:
        return None
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h:
                return None
            try:
                creation = wintypes.FILETIME()
                exit_t = wintypes.FILETIME()
                kernel = wintypes.FILETIME()
                user = wintypes.FILETIME()
                ok = ctypes.windll.kernel32.GetProcessTimes(
                    h, ctypes.byref(creation), ctypes.byref(exit_t),
                    ctypes.byref(kernel), ctypes.byref(user))
                if not ok:
                    return None
                val = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
                return float(val) / 1e7 - 11644473600.0
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            return None
    try:
        with open("/proc/%d/stat" % pid, "r") as fh:
            parts = fh.read().split()
        start_ticks = int(parts[21])
        hz = os.sysconf("SC_CLK_TCK")
        btime = 0
        with open("/proc/stat", "r") as fh:
            for line in fh:
                if line.startswith("btime "):
                    btime = int(line.split()[1])
                    break
        return float(btime) + float(start_ticks) / float(hz)
    except Exception:
        return None


def lock_owner_is_alive(meta):
    """True only when the recorded owner PID is alive AND its start time matches.

    Diagnostics/audit + PID-reuse fencing helper.  Mutual exclusion itself is
    enforced by the OS lock; a dead holder's OS lock is released by the kernel.
    """
    if not isinstance(meta, dict):
        return False
    pid = meta.get("pid")
    if not pid or not C.pid_alive(pid):
        return False
    recorded = meta.get("process_start_epoch")
    if recorded is not None:
        actual = _process_start_epoch(pid)
        if actual is None:
            return False
        try:
            if abs(float(actual) - float(recorded)) > 2.0:
                return False
        except Exception:
            return False
    return True


def _audit_lock_event(lock_path, event, **fields):
    try:
        p = pathlib.Path(lock_path).parent / "locks_audit.jsonl"
        rec = {"ts": _utc(), "event": event}
        rec.update(fields)
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
    except Exception:
        pass


def _read_lock_meta(fd):
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        raw = os.read(fd, 4096)
        first = raw.split(b"\n")[0].decode("utf-8", "replace").strip()
        return json.loads(first) if first else {}
    except Exception:
        return {}


def _write_lock_meta(fd, meta):
    try:
        data = (json.dumps(meta, sort_keys=True) + "\n").encode("utf-8")
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, data)
    except Exception:
        pass


def _release_lock_meta(fd, owner_token):
    """Clear/annotate lock metadata only when it still belongs to owner_token.

    Returns True when the caller owned the metadata (and it was marked
    released), False when another owner's metadata was found (never cleared).
    """
    meta = _read_lock_meta(fd)
    if meta.get("owner_token") and meta.get("owner_token") != owner_token:
        return False
    if meta.get("owner_token") == owner_token:
        _write_lock_meta(fd, {"released": True, "owner_token": owner_token,
                              "pid": os.getpid(), "released_epoch": time.time()})
    return True


@contextlib.contextmanager
def _cross_process_lock(path, timeout=None, purpose="queue"):
    """Cross-process exclusive lock using OS-level file locking.

    - POSIX: fcntl.flock(LOCK_EX | LOCK_NB)
    - Windows: msvcrt.locking(LK_NBLCK, 1 byte at offset 0)

    The OS releases the lock automatically when the holder exits/crashes, so a
    live holder is never pre-empted by a time threshold and a dead holder needs
    no takeover protocol.  Owner metadata (pid, process start time, owner
    token, purpose) is recorded for audit; release verifies ownership.
    """
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    timeout = float(LOCK_ACQUIRE_TIMEOUT if timeout is None else timeout)
    tlock = _thread_lock_for(path)
    if not tlock.acquire(timeout=timeout):
        _audit_lock_event(path, "thread_lock_timeout", purpose=purpose)
        raise RuntimeError("timed out acquiring in-process lock %s" % path.name)
    deadline = time.time() + timeout
    waited_start = time.time()
    fd = None
    owner = {
        "pid": os.getpid(),
        "process_start_epoch": _process_start_epoch(os.getpid()),
        "owner_token": uuid.uuid4().hex,
        "acquired_epoch": time.time(),
        "purpose": purpose,
    }
    try:
        fd = os.open(str(path), os.O_RDWR | os.O_CREAT, 0o600)
        if os.fstat(fd).st_size == 0:
            try:
                os.write(fd, b"\n")
            except Exception:
                pass
        while True:
            try:
                if os.name == "nt" and msvcrt is not None:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                elif fcntl is not None:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:
                    raise RuntimeError("no OS file-lock primitive available")
                break
            except OSError:
                if time.time() >= deadline:
                    meta = _read_lock_meta(fd)
                    _audit_lock_event(path, "acquire_timeout", purpose=purpose,
                                      waited_ms=int((time.time() - waited_start) * 1000),
                                      holder_pid=meta.get("pid"),
                                      holder_purpose=meta.get("purpose"))
                    raise RuntimeError("timed out acquiring queue lock %s (holder=%s)" % (
                        path.name, json.dumps(meta, ensure_ascii=False)[:200]))
                time.sleep(0.02 + random.random() * 0.05)
        waited = time.time() - waited_start
        if waited > 0.5:
            _audit_lock_event(path, "contention_acquired", purpose=purpose,
                              waited_ms=int(waited * 1000))
        _write_lock_meta(fd, owner)
        yield owner
    finally:
        if fd is not None:
            if not _release_lock_meta(fd, owner["owner_token"]):
                _audit_lock_event(path, "release_owner_mismatch", purpose=purpose,
                                  expected=owner["owner_token"],
                                  found=_read_lock_meta(fd).get("owner_token"))
            try:
                if os.name == "nt" and msvcrt is not None:
                    os.lseek(fd, 0, os.SEEK_SET)
                    msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
                elif fcntl is not None:
                    fcntl.flock(fd, fcntl.LOCK_UN)
            except Exception:
                pass
            try:
                os.close(fd)
            except Exception:
                pass
        try:
            tlock.release()
        except Exception:
            pass


def _write_task_locked(lifecycle_dir, rec, expected_generation=None):
    """Atomic task write with monotonic generation fencing (caller holds queue lock)."""
    path = _task_path(lifecycle_dir, rec["task_id"])
    old = _load(path)
    if isinstance(old, dict):
        old_gen = int(old.get("generation", 0) or 0)
        new_gen = int(rec.get("generation", 0) or 0)
        if new_gen < old_gen:
            _audit_lock_event(path, "generation_regression_refused",
                              task_id=rec.get("task_id"), old_generation=old_gen,
                              new_generation=new_gen)
            raise RuntimeError("generation regression refused for %s: old=%d new=%d" % (
                rec.get("task_id"), old_gen, new_gen))
        if expected_generation is not None and old_gen != int(expected_generation):
            raise RuntimeError("expected generation mismatch for %s: on_disk=%d expected=%d" % (
                rec.get("task_id"), old_gen, int(expected_generation)))
    _atomic_write(path, rec)
    return rec


def _quarantine_output(lifecycle_dir, task_id, out_path):
    qdir = tasks_dir(lifecycle_dir) / ".quarantine"
    qdir.mkdir(parents=True, exist_ok=True)
    dst = qdir / ("%s.output.%s.quarantine.json" % (task_id, uuid.uuid4().hex[:8]))
    try:
        os.replace(str(out_path), str(dst))
        return str(dst)
    except Exception:
        return None


def _validate_existing_output(lifecycle_dir, rec, out_path):
    """Validate an existing .output.json against the task record (for crash recovery)."""
    try:
        payload = json.loads(pathlib.Path(out_path).read_text(encoding="utf-8"))
    except Exception as exc:
        return False, "unreadable: %r" % (exc,)
    if not isinstance(payload, dict):
        return False, "not a JSON object"
    if payload.get("task_id") != rec.get("task_id"):
        return False, "task_id mismatch"
    out = payload.get("output")
    if not isinstance(out, dict):
        return False, "missing output object"
    try:
        ok, errs = _validate_for_task(rec, out)
    except Exception as exc:
        return False, "validation error: %r" % (exc,)
    if not ok:
        return False, "schema: " + "; ".join(str(e) for e in errs[:3])
    return True, ""


def _recover_hanging_outputs_unlocked(lifecycle_dir):
    """Converge tasks with an existing output file but non-done task state.

    Crash window: output written (os.replace) then process died before task
    JSON was marked done.  A valid output is promoted to done; an invalid or
    mismatched output is quarantined so the task can be retried safely.
    """
    out = []
    for p in sorted(tasks_dir(lifecycle_dir).glob("*.json")):
        if p.name.endswith(".output.json"):
            continue
        rec = _load(p)
        if not isinstance(rec, dict):
            continue
        tid = rec.get("task_id") or p.stem
        if rec.get("status") in ("done", "superseded"):
            continue
        op = _out_path(lifecycle_dir, tid)
        if not op.exists():
            continue
        ok, why = _validate_existing_output(lifecycle_dir, rec, op)
        if ok:
            rec["status"] = "done"
            rec["completed_utc"] = rec.get("completed_utc") or _utc()
            rec["claim_token"] = None
            rec["recovered_from_hanging_output"] = True
            try:
                _write_task_locked(lifecycle_dir, rec)
                out.append({"task_id": tid, "action": "done_recovered"})
            except Exception as exc:
                out.append({"task_id": tid, "action": "recover_failed", "error": repr(exc)[:200]})
        else:
            q = _quarantine_output(lifecycle_dir, tid, op)
            out.append({"task_id": tid, "action": "output_quarantined", "reason": why[:200], "path": q})
    return out


def _recover_corrupt_tasks_unlocked(lifecycle_dir):
    """Quarantine unreadable/corrupt task JSON files instead of silently ignoring them."""
    out = []
    d = tasks_dir(lifecycle_dir)
    if not d.is_dir():
        return out
    qdir = d / ".quarantine"
    for p in sorted(d.glob("*.json")):
        if p.name.endswith(".output.json"):
            continue
        rec = _load(p)
        if isinstance(rec, dict) and rec.get("task_id") and rec.get("status"):
            continue
        try:
            qdir.mkdir(parents=True, exist_ok=True)
            dest = qdir / ("%s.corrupt.%s.json" % (p.stem, uuid.uuid4().hex[:6]))
            os.replace(str(p), str(dest))
            _audit_lock_event(_lock_path(lifecycle_dir), "task_corrupt_quarantined",
                              path=str(p), quarantine=str(dest))
            out.append({"task_id": p.stem, "action": "task_corrupt_quarantined",
                        "path": str(dest)})
        except Exception as exc:
            out.append({"task_id": p.stem, "action": "task_corrupt_quarantine_failed",
                        "error": repr(exc)[:200]})
    return out


def recover_task_state(lifecycle_dir):
    """Public crash-recovery entrypoint (queue lock protected)."""
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="recover"):
        return (_recover_corrupt_tasks_unlocked(lifecycle_dir)
                + _recover_hanging_outputs_unlocked(lifecycle_dir))


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def supersede_task(lifecycle_dir, task_id, reason="superseded"):
    """Atomically retire a PENDING task (single-writer queue domain).

    Only pending tasks are superseded; claimed/done tasks are never touched so an
    active Worker lease or completed output can never be lost.
    """
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="supersede"):
        rec = read_task(lifecycle_dir, task_id)
        if not isinstance(rec, dict) or rec.get("status") != "pending":
            return False
        rec["status"] = "superseded"
        rec["superseded_utc"] = _utc()
        rec["superseded_reason"] = str(reason or "superseded")[:400]
        rec["claim_token"] = None
        _write_task_locked(lifecycle_dir, rec, expected_generation=int(rec.get("generation", 0) or 0))
        return True


def rewrite_pending_task_dual(lifecycle_dir, task_id, task_payload, variant_candidates):
    """Upgrade an unclaimed pending task payload to the dual-candidate contract.

    Preserves task_id/generation; refuses if task already claimed/done.
    """
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="upgrade_dual"):
        rec = read_task(lifecycle_dir, task_id)
        if not isinstance(rec, dict) or rec.get("status") != "pending":
            return False
        rec["task"] = dict(task_payload or {})
        rec["task"]["algorithm_count"] = 2
        rec["task"]["variant_candidates"] = list(variant_candidates or [])
        rec["task"]["worktree_isolation"] = True
        rec["algorithm_count"] = 2
        rec["variant_candidates"] = list(variant_candidates or [])
        rec["worktree_isolation"] = True
        rec["variant_worktrees"] = None
        _write_task_locked(lifecycle_dir, rec, expected_generation=int(rec.get("generation", 0) or 0))
        return True


def attach_manual_research_to_pending(lifecycle_dir, task_id, manual_payload):
    """Attach user manual-research requirements to an unclaimed PENDING task.

    Preserves task_id/generation/claim fields; refuses if the task is already
    claimed/done or already carries manual_research.  Atomic under the queue lock.
    """
    payload = dict(manual_payload or {})
    if not payload or not str(payload.get("requirements") or "").strip():
        return False
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="attach_manual"):
        rec = read_task(lifecycle_dir, task_id)
        if not isinstance(rec, dict) or rec.get("status") != "pending":
            return False
        td = rec.get("task")
        if not isinstance(td, dict) or td.get("manual_research"):
            return False
        td["manual_research"] = payload
        td["user_requirements"] = payload.get("requirements")
        rec["task"] = td
        rec["manual_research_request_id"] = payload.get("request_id")
        _write_task_locked(lifecycle_dir, rec, expected_generation=int(rec.get("generation", 0) or 0))
        return True


_FRESHNESS_TASK_KEYS = (
    "memory_snapshot_id", "memory_snapshot_dir", "memory_hashes",
    "memory_manifest_path", "frontier_sha256", "mechanism_fingerprints_path",
    "research_frontier", "in_progress_research_intents", "memory_freshness",
    "direction_brief_path", "long_horizon_brief_path",
)


def _claim_memory_freshness(lifecycle_dir, rec):
    """Compare the claimed task's pinned memory/frontier with live read-only memory.

    Pure read + sha256 (no snapshot writes, no Controller state mutation).  The
    Worker uses this to decide whether its task snapshot is behind newer
    completed results and must consult the live read-only frontier instead.
    """
    try:
        live_kp = RM.memory_dir(lifecycle_dir) / "RESEARCH_KNOWLEDGE.md"
        live_bytes = live_kp.read_bytes() if live_kp.is_file() else b""
        live_text = live_bytes.decode("utf-8", errors="replace").replace("\r\n", "\n")
        live_frontier = RM.extract_frontier_block(live_text)
        live_frontier_sha = hashlib.sha256(live_frontier.encode("utf-8")).hexdigest()
        live_knowledge_sha = hashlib.sha256(live_bytes).hexdigest()
        pinned = (rec.get("task") or {}).get("memory_hashes") or rec.get("memory_hashes") or {}
        pinned_knowledge_sha = pinned.get("RESEARCH_KNOWLEDGE.md")
        pinned_frontier_sha = (rec.get("task") or {}).get("frontier_sha256") or rec.get("frontier_sha256")
        stale = bool(pinned_knowledge_sha and pinned_knowledge_sha != live_knowledge_sha)
        reasons = []
        if stale:
            reasons.append("live RESEARCH_KNOWLEDGE.md newer than task memory snapshot")
        if pinned_frontier_sha and pinned_frontier_sha != live_frontier_sha:
            reasons.append("live CURRENT_RESEARCH_FRONTIER newer than task frontier")
            stale = True
        return {
            "checked_utc": _utc(),
            "snapshot_id": (rec.get("task") or {}).get("memory_snapshot_id") or rec.get("memory_snapshot_id"),
            "live_memory_path": str(live_kp),
            "live_frontier_sha256": live_frontier_sha,
            "live_knowledge_sha256": live_knowledge_sha,
            "pinned_frontier_sha256": pinned_frontier_sha,
            "pinned_knowledge_sha256": pinned_knowledge_sha,
            "stale": stale,
            "stale_reason": "; ".join(reasons),
            "note": ("read the live memory/frontier before forming hypotheses; task snapshot may lag "
                     "completed prior work") if stale else "task snapshot frontier matches live memory",
        }
    except Exception as exc:  # noqa: BLE001
        return {"checked_utc": _utc(), "stale": True,
                "stale_reason": "freshness check failed: %r" % exc,
                "note": "cannot confirm full cross-window deduplication"}


def refresh_pending_task_context(lifecycle_dir, task_id=None, context_builder=None):
    """Atomically refresh memory/frontier/intent refs on pending tasks only.

    Strictly touches ``status == 'pending'`` records under the queue lock;
    preserves generation and all claim/lease/worktree fields.  ``context_builder``
    receives the pending record and returns a dict of task-level context fields
    to merge (both top-level and ``rec['task']``).  Returns refreshed task_ids.
    """
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="context_refresh"):
        refreshed = []
        for p in sorted(tasks_dir(lifecycle_dir).glob("*.json")):
            if p.name.endswith(".output.json"):
                continue
            rec = _load(p)
            if not isinstance(rec, dict) or rec.get("status") != "pending":
                continue
            if task_id and rec.get("task_id") != task_id:
                continue
            old_gen = int(rec.get("generation", 0) or 0)
            patch = context_builder(rec) if context_builder else {}
            if not isinstance(patch, dict) or not patch:
                continue
            clean = {k: v for k, v in patch.items() if k in _FRESHNESS_TASK_KEYS}
            if not clean:
                continue
            td = rec.get("task")
            if not isinstance(td, dict):
                td = {}
                rec["task"] = td
            td.update(clean)
            rec.update(clean)
            if rec.get("status") != "pending" or int(rec.get("generation", 0) or 0) != old_gen:
                raise RuntimeError("pending context refresh violated status/generation invariant")
            _write_task_locked(lifecycle_dir, rec, expected_generation=old_gen)
            refreshed.append(rec.get("task_id"))
        return refreshed


def write_task(lifecycle_dir, task, kind="candidate", candidate_id="", attempt=1, ttl=DEFAULT_CLAIM_TTL,
               lane_id=None):
    """Create a pending task from the Controller's structured task payload."""
    task_id = "%s_%s_%02d_%s" % (kind, candidate_id or "unknown", int(attempt), uuid.uuid4().hex[:8])
    lane = str(lane_id or (task or {}).get("lane_id") or "A")
    rec = {
        "task_id": task_id, "kind": kind, "candidate_id": candidate_id, "attempt": int(attempt),
        "lane_id": lane,
        "algorithm_count": int((task or {}).get("algorithm_count") or 1),
        "variant_candidates": (task or {}).get("variant_candidates"),
        "status": "pending", "created_utc": _utc(), "claim_ttl_seconds": int(ttl),
        "claimed_by": None, "claimed_by_is_real": False, "claim_token": None,
        "claimed_utc": None, "lease_expires_epoch": None, "last_heartbeat_utc": None,
        "heartbeat_count": 0, "generation": 0, "completed_utc": None,
        "task": dict(task),
    }
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="write_task"):
        _write_task_locked(lifecycle_dir, rec)
    return rec


def list_tasks(lifecycle_dir, statuses=None, lane_id=None):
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
        if lane_id is not None and str(rec.get("lane_id") or "A") != str(lane_id):
            continue
        out.append(rec)
    return out


def list_pending(lifecycle_dir, lane_id=None):
    return [r for r in list_tasks(lifecycle_dir, statuses=("pending",), lane_id=lane_id)]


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
            retired = list(rec.get("retired_worktrees") or [])
            known_paths = {x.get("path") for x in retired if isinstance(x, dict)}
            seen_now = set()
            for _p in [rec.get("worktree")] + list(rec.get("variant_worktrees") or []):
                if _p and _p not in seen_now:
                    seen_now.add(_p)
                    if _p not in known_paths:
                        retired.append({"path": _p, "generation": int(rec.get("generation", 0)) - 1,
                                        "retired_utc": _utc(), "retired_epoch": now})
                        known_paths.add(_p)
            if retired:
                rec["retired_worktrees"] = retired
            rec["worktree"] = None
            rec["variant_worktrees"] = None
            if isinstance(rec.get("task"), dict):
                rec["task"]["variant_worktrees"] = None
                rec["task"]["worktree"] = None
            rec["worktree_base_sha"] = None
            _write_task_locked(lifecycle_dir, rec)
            released.append(rec["task_id"])
    return released


def reclaim_stale(lifecycle_dir, now=None):
    """Release claims whose lease expired without a valid renewal."""
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="reclaim"):
        return _reclaim_stale_unlocked(lifecycle_dir, now=now)


def _create_claim_worktree(lifecycle_dir, task_id, generation, base_ref=None):
    """Create an isolated per-claim detached worktree at ``base_ref`` (or branch/HEAD).

    Returns (worktree_path, base_sha).  On failure returns (None, None) — the
    caller must NOT fall back to sharing the main writable tree when isolation
    is required.
    """
    try:
        repo = pathlib.Path(lifecycle_dir).resolve().parent
        if not (repo / ".git").exists():
            return None, None
        root = pathlib.Path(lifecycle_dir) / "worktrees"
        root.mkdir(parents=True, exist_ok=True)
        safe = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(task_id))
        wt = root / ("%s_g%d" % (safe, int(generation)))
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=str(repo),
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if wt.exists():
            shutil.rmtree(wt, ignore_errors=True)
        ref = str(base_ref or "HEAD")
        proc = subprocess.run(["git", "worktree", "add", "--detach", str(wt), ref], cwd=str(repo),
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if proc.returncode == 0 and wt.is_dir():
            sha_p = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(wt),
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True)
            base_sha = (sha_p.stdout or "").strip()
            return str(wt), (base_sha or None)
    except Exception:
        pass
    return None, None


def prune_retired_worktrees(lifecycle_dir, min_age_seconds=3600, now=None):
    """Remove retired (reclaimed/stale-generation) worktrees after retention.

    Isolated old worktrees never affect the active candidate even before
    removal; this is housekeeping, not a correctness mechanism.  Skips any
    worktree still referenced by an active claim.  Task JSON updates use the
    same queue transaction lock as every other task write.
    """
    import time as _t
    now = float(_t.time() if now is None else now)
    life = pathlib.Path(lifecycle_dir)
    repo = life.resolve().parent
    removed = []
    with _cross_process_lock(_lock_path(life), purpose="prune_worktrees"):
        active = set()
        for r in list_tasks(life, statuses=("claimed", "pending")):
            if r.get("worktree"):
                active.add(str(pathlib.Path(r["worktree"]).resolve()))
        for rec in list_tasks(life):
            changed = False
            keep = []
            for item in (rec.get("retired_worktrees") or []):
                path = item.get("path")
                age = now - float(item.get("retired_epoch") or 0)
                if not path or age < float(min_age_seconds):
                    keep.append(item)
                    continue
                rp = str(pathlib.Path(path).resolve())
                if rp in active:
                    keep.append(item)
                    continue
                subprocess.run(["git", "worktree", "remove", "--force", path], cwd=str(repo),
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if not pathlib.Path(path).exists():
                    removed.append(path)
                    changed = True
                else:
                    keep.append(item)
            if changed:
                rec["retired_worktrees"] = keep
                _write_task_locked(life, rec)
    return removed


def claim_task(lifecycle_dir, task_id=None, agent_session_id=None, ttl=None, lane_id=None):
    """Atomically claim the oldest pending task (optionally lane-scoped)."""
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="claim"):
        _recover_corrupt_tasks_unlocked(lifecycle_dir)
        _recover_hanging_outputs_unlocked(lifecycle_dir)
        _reclaim_stale_unlocked(lifecycle_dir)
        candidates = list_pending(lifecycle_dir, lane_id=lane_id)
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
        if _algorithm_count(rec) >= 2:
            # Dual-candidate tasks always require two isolated worktrees.
            _iso = True
        rec["worktree"] = None
        rec["variant_worktrees"] = None
        rec["worktree_base_sha"] = None
        rec["worktree_isolation"] = bool(_iso)
        if isinstance(rec.get("task"), dict):
            rec["task"]["worktree"] = None
            rec["task"]["variant_worktrees"] = None
        if _iso:
            task_d = rec.get("task") or {}
            branch = ((task_d.get("candidate") or {}).get("branch"))
            base_ref = None
            repo = pathlib.Path(lifecycle_dir).resolve().parent
            explicit_ref = task_d.get("worktree_base_ref") or task_d.get("parent_sha")
            if explicit_ref:
                chk0 = subprocess.run(["git", "rev-parse", "--verify", "%s^{commit}" % str(explicit_ref)],
                                      cwd=str(repo), stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if chk0.returncode == 0 and (chk0.stdout or "").strip():
                    base_ref = (chk0.stdout or "").strip()
            if not base_ref and branch:
                chk = subprocess.run(["git", "rev-parse", "--verify", "refs/heads/" + str(branch)],
                                     cwd=str(repo), stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                if chk.returncode == 0 and (chk.stdout or "").strip():
                    base_ref = (chk.stdout or "").strip()
            wt_path, base_sha = _create_claim_worktree(
                lifecycle_dir, rec["task_id"], rec["generation"], base_ref=base_ref)
            if not wt_path:
                # Fail closed: never grant a claim that would share the main tree
                # when worktree isolation is required.  Roll back to pending.
                rec["status"] = "pending"
                rec["claimed_by"] = None
                rec["claim_token"] = None
                rec["claimed_utc"] = None
                rec["lease_expires_epoch"] = None
                rec["last_heartbeat_utc"] = None
                _write_task_locked(lifecycle_dir, rec)
                return None
            rec["worktree"] = wt_path
            rec["worktree_base_sha"] = base_sha
            if isinstance(rec.get("task"), dict):
                rec["task"]["worktree"] = wt_path
            if _algorithm_count(rec) >= 2:
                # Dual-candidate contract: TWO independent detached worktrees at
                # the exact same base commit.  Never grant a half-isolated claim.
                vwt_path, vbase_sha = _create_claim_worktree(
                    lifecycle_dir, rec["task_id"] + "_v2", rec["generation"], base_ref=base_sha)
                if not vwt_path or (base_sha and vbase_sha != base_sha):
                    repo_dir = str(pathlib.Path(lifecycle_dir).resolve().parent)
                    for _p in (wt_path, vwt_path):
                        if _p:
                            subprocess.run(["git", "worktree", "remove", "--force", str(_p)],
                                           cwd=repo_dir, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    rec["status"] = "pending"
                    rec["claimed_by"] = None
                    rec["claim_token"] = None
                    rec["claimed_utc"] = None
                    rec["lease_expires_epoch"] = None
                    rec["last_heartbeat_utc"] = None
                    rec["worktree"] = None
                    rec["worktree_base_sha"] = None
                    rec["variant_worktrees"] = None
                    if isinstance(rec.get("task"), dict):
                        rec["task"]["variant_worktrees"] = None
                        rec["task"]["worktree"] = None
                    _write_task_locked(lifecycle_dir, rec)
                    return None
                rec["variant_worktrees"] = [wt_path, vwt_path]
                rec["variant_candidates"] = _variant_candidate_ids(rec)
                if isinstance(rec.get("task"), dict):
                    rec["task"]["variant_worktrees"] = [wt_path, vwt_path]
        # Claim-time freshness verdict: compare pinned memory/frontier against
        # live read-only memory so the Worker can detect a stale snapshot.
        try:
            fresh = _claim_memory_freshness(lifecycle_dir, rec)
            rec["memory_freshness"] = fresh
            if isinstance(rec.get("task"), dict):
                rec["task"]["memory_freshness"] = fresh
        except Exception as exc:  # noqa: BLE001
            fresh = {"checked_utc": _utc(), "stale": True,
                     "stale_reason": "freshness check failed: %r" % exc}
            rec["memory_freshness"] = fresh
            if isinstance(rec.get("task"), dict):
                rec["task"]["memory_freshness"] = fresh
        _write_task_locked(lifecycle_dir, rec)
        return rec


def renew_lease(lifecycle_dir, task_id, claim_token, extend_seconds=LEASE_RENEW_SECONDS,
                generation=None, max_ttl_seconds=None):
    """Agent heartbeat: fixed-TTL extension only while token (and generation) match."""
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="renew"):
        path = _task_path(lifecycle_dir, task_id)
        rec = _load(path)
        if rec is None or rec.get("status") != "claimed":
            return False
        if not claim_token or rec.get("claim_token") != claim_token:
            return False
        if generation is not None and int(generation) != int(rec.get("generation", 0)):
            return False
        now = time.time()
        if _lease_expiry(rec, now) <= now:
            return False
        ttl = float(extend_seconds)
        if max_ttl_seconds is not None:
            ttl = min(ttl, float(max_ttl_seconds))
        # Fixed TTL: expires = now + TTL, never accumulates across renewals.
        rec["lease_expires_epoch"] = now + ttl
        rec["last_heartbeat_utc"] = _utc()
        rec["heartbeat_count"] = int(rec.get("heartbeat_count", 0)) + 1
        _write_task_locked(lifecycle_dir, rec)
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


_CAND_TEXT_FIELDS = ("scientific_hypothesis", "mathematical_derivation", "mechanism_design",
                     "implementation_summary", "verification_plan", "research_notes")
_PM_LIST_FIELDS = ("validated_facts", "falsified_hypotheses", "lessons",
                   "unresolved_questions", "recommended_next_directions", "do_not_repeat")


def _str_list(v):
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    if isinstance(v, str) and v.strip():
        return [v.strip()]
    return []


def _ensure_text(d, key, sources, min_len=12):
    cur = d.get(key)
    if isinstance(cur, str) and len(cur.strip()) >= min_len:
        return False
    for s in sources:
        if isinstance(s, str) and s.strip() and len(s.strip()) >= min_len:
            d[key] = s.strip()
            return True
    for s in sources:
        if isinstance(s, str) and s.strip():
            txt = s.strip()
            if len(txt) < min_len:
                txt = txt + " — see accompanying hypothesis and mechanism fields for details"
            d[key] = txt[:4000]
            return True
    return False


def _candidate_tree_files(rec, lifecycle_dir):
    """Best-effort list of modified/new files in the worker's checkout (for schema)."""
    wt = rec.get("worktree") or str(pathlib.Path(lifecycle_dir).resolve().parent) if lifecycle_dir is not None else rec.get("worktree")
    out = []
    try:
        proc = subprocess.run(["git", "status", "--porcelain"], cwd=str(wt),
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
        for line in (proc.stdout or "").splitlines():
            p = line[3:].strip().strip('"') if len(line) > 3 else ""
            if " -> " in p:
                p = p.split(" -> ", 1)[1]
            if p and not p.startswith(".claim_") and ".workbuddy-ai" not in p:
                out.append(p.replace("\\", "/"))
    except Exception:
        pass
    return out


def _algorithm_count(rec):
    try:
        return int(((rec or {}).get("task") or {}).get("algorithm_count")
                   or (rec or {}).get("algorithm_count") or 1)
    except Exception:
        return 1


def _variant_candidate_ids(rec):
    task = (rec or {}).get("task") or {}
    vc = task.get("variant_candidates") or (rec or {}).get("variant_candidates")
    n = _algorithm_count(rec)
    out = list(vc)[:n] if isinstance(vc, list) else []
    base = str((rec or {}).get("candidate_id") or "C000")
    while len(out) < n:
        out.append(base if not out else "%s_V%d" % (base, len(out) + 1))
    return out


def _variant_worktrees(rec):
    task = (rec or {}).get("task") or {}
    vw = task.get("variant_worktrees") or (rec or {}).get("variant_worktrees")
    return list(vw) if isinstance(vw, list) else []


_BUNDLE_PM_KEYS = (
    "analysis_summary", "validated_facts", "falsified_hypotheses",
    "active_but_ineffective_mechanisms", "short_vs_long_horizon",
    "protocol_differences", "lessons", "unresolved_questions",
    "recommended_next_directions", "do_not_repeat",
)


def _single_variant_rec(rec, index):
    import copy as _copy
    task = _copy.deepcopy((rec or {}).get("task") or {})
    task.pop("algorithm_count", None)
    task["kind"] = "candidate"
    vcids = _variant_candidate_ids(rec)
    cid = vcids[index] if index < len(vcids) else str(rec.get("candidate_id") or "")
    task["candidate_id"] = cid
    vws = _variant_worktrees(rec)
    wt = vws[index] if index < len(vws) and vws[index] else rec.get("worktree")
    # A bundle variant object carries ONLY candidate fields; shared evolve
    # postmortem fields live at the bundle top level.  Therefore each variant is
    # validated/normalized as a candidate object, never as a fused evolve record.
    return {"kind": "candidate", "candidate_id": cid, "worktree": wt,
            "worktree_base_sha": (rec or {}).get("worktree_base_sha"),
            "status": (rec or {}).get("status"), "task": task}


def normalize_task_output(rec, output, lifecycle_dir=None):
    """Repair mechanical schema issues using the Worker's OWN content.

    Returns (normalized_copy, notes).  Never invents a scientific hypothesis:
    fallback strings are copied from other fields the Worker already wrote.
    Concurrency/identity fencing (claim token + generation) is untouched.
    """
    import copy as _copy
    out = _copy.deepcopy(output) if isinstance(output, dict) else {}
    notes = []
    kind = rec.get("kind")
    cid = str(rec.get("candidate_id") or "")
    task = rec.get("task") or {}

    if _algorithm_count(rec) >= 2:
        n = _algorithm_count(rec)
        raw_vars = out.get("variants") if isinstance(out.get("variants"), list) else []
        vlist = []
        for i in range(n):
            vin = raw_vars[i] if i < len(raw_vars) and isinstance(raw_vars[i], dict) else {}
            nv, nn = normalize_task_output(_single_variant_rec(rec, i), vin,
                                           lifecycle_dir=lifecycle_dir)
            notes.extend(["variant%d:%s" % (i, x) for x in nn])
            vlist.append(nv)
        bout = {
            "bundle_mode": "dual_variant_bundle",
            "algorithm_count": n,
            "candidate_id": cid,
            "status": "IMPLEMENTATION_READY",
            "variants": vlist,
        }
        if kind == "evolve":
            pm_input = {}
            for pk in _BUNDLE_PM_KEYS:
                if pk in out:
                    pm_input[pk] = out.get(pk)
            _has_pm_src = bool(
                (isinstance(out.get("analysis_summary"), str) and out["analysis_summary"].strip())
                or any(_str_list(out.get(k)) for k in (
                    "lessons", "validated_facts", "falsified_hypotheses",
                    "unresolved_questions", "recommended_next_directions"))
            )
            if _has_pm_src:
                single_rec = _single_variant_rec(rec, 0)
                single_rec["kind"] = "evolve"
                pm_norm, _pn = normalize_task_output(single_rec, pm_input, lifecycle_dir=lifecycle_dir)
                for pk in _BUNDLE_PM_KEYS:
                    if pk in pm_norm:
                        bout[pk] = pm_norm[pk]
            else:
                # Never synthesize placeholder lessons/analysis_summary ("see candidate
                # analysis") for a bundle with no postmortem content at all: schema must
                # fail so the Worker supplies a real postmortem of the failed candidate.
                for pk in _BUNDLE_PM_KEYS:
                    if pk in out:
                        bout[pk] = out[pk]
        return bout, notes

    # Unflatten common LLM nesting mistakes (fields placed under sub-objects).
    for nk in ("candidate", "candidate_output", "implementation", "postmortem"):
        sub = out.get(nk)
        if isinstance(sub, dict):
            for k, v in sub.items():
                if k not in out or out.get(k) in (None, "", []):
                    out[k] = v
                    notes.append("lifted %s from nested %s" % (k, nk))

    if cid and str(out.get("candidate_id") or "") != cid:
        out["candidate_id"] = cid
        notes.append("candidate_id aligned to task")

    if kind in ("candidate", "evolve"):
        if out.get("status") != "IMPLEMENTATION_READY":
            out["status"] = "IMPLEMENTATION_READY"
            notes.append("status normalized to IMPLEMENTATION_READY")
        if not _str_list(out.get("changed_files")):
            out["changed_files"] = _candidate_tree_files(rec, lifecycle_dir) or ["src/approach/"]
            notes.append("changed_files derived from working tree (Controller re-verifies from git)")
        else:
            out["changed_files"] = _str_list(out.get("changed_files"))
        pe = out.get("predicted_effects")
        if not isinstance(pe, dict):
            pe = {}
            notes.append("predicted_effects filled from hypothesis")
        for pk in ("P0", "P3", "long_horizon"):
            if not (isinstance(pe.get(pk), str) and len(pe.get(pk).strip()) >= 4):
                pe[pk] = str(out.get("scientific_hypothesis") or out.get("mechanism_design") or "see hypothesis")[:600]
        out["predicted_effects"] = pe
        fc = _str_list(out.get("falsification_conditions"))
        if not fc:
            fc = (_str_list(out.get("verification_plan"))
                  or [str(out.get("mechanism_design") or out.get("scientific_hypothesis") or "gate metric regression relative to parent")])
            notes.append("falsification_conditions derived from verification/hypothesis")
        out["falsification_conditions"] = fc
        kc = out.get("knowledge_contribution") if isinstance(out.get("knowledge_contribution"), dict) else {}
        for kk in ("validated_facts", "new_hypotheses", "unresolved_questions", "do_not_repeat"):
            kc[kk] = _str_list(kc.get(kk))
        out["knowledge_contribution"] = kc
        _ensure_text(out, "scientific_hypothesis",
                     [out.get("mechanism_design"), out.get("implementation_summary"),
                      " ".join(fc)], min_len=12)
        _ensure_text(out, "mechanism_design", [out.get("scientific_hypothesis")])
        _ensure_text(out, "mathematical_derivation", [out.get("mechanism_design"), out.get("scientific_hypothesis")])
        _ensure_text(out, "implementation_summary", [out.get("mechanism_design"), out.get("scientific_hypothesis")])
        fc_text = " ".join(fc)
        pe_text = " ".join(str(v) for v in pe.values() if isinstance(v, str))
        _ensure_text(out, "verification_plan", [fc_text, pe_text, out.get("scientific_hypothesis")])
        _ensure_text(out, "research_notes", [out.get("implementation_summary"), out.get("mechanism_design"),
                                             out.get("scientific_hypothesis")])

    if kind == "evolve":
        if not _str_list(out.get("lessons")):
            lessons = (_str_list(out.get("validated_facts")) or _str_list(out.get("falsified_hypotheses")))
            if not lessons and isinstance(out.get("analysis_summary"), str) and out["analysis_summary"].strip():
                lessons = [out["analysis_summary"].strip()]
            if not lessons:
                lessons = [str(out.get("scientific_hypothesis") or out.get("implementation_summary") or "see candidate analysis")[:600]]
            out["lessons"] = lessons
            notes.append("lessons synthesized from existing analysis")
        for lk in _PM_LIST_FIELDS:
            if not isinstance(out.get(lk), list):
                out[lk] = _str_list(out.get(lk))
        if not (isinstance(out.get("analysis_summary"), str) and len(out["analysis_summary"].strip()) >= 20):
            base_s = " ".join(out["lessons"]) or str(out.get("scientific_hypothesis") or "")
            if base_s and len(base_s.strip()) < 20:
                base_s = base_s.strip() + " (fused postmortem summary; see candidate fields)"
            if base_s:
                out["analysis_summary"] = base_s[:4000]
                notes.append("analysis_summary filled from lessons/hypothesis")

    if kind == "postmortem":
        stage = str(task.get("stage") or out.get("stage") or "")
        if str(out.get("stage") or "") != stage and stage:
            out["stage"] = stage
            notes.append("stage aligned to task")
        for lk in _PM_LIST_FIELDS:
            out[lk] = _str_list(out.get(lk))
        if not out["lessons"]:
            out["lessons"] = (_str_list(out.get("validated_facts")) or
                              ([out["analysis_summary"]] if str(out.get("analysis_summary") or "").strip() else []))
            if out["lessons"]:
                notes.append("lessons filled from existing summary/facts")
        if not (isinstance(out.get("analysis_summary"), str) and len(out["analysis_summary"].strip()) >= 20):
            base_s = " ".join(out["lessons"]) or str(out.get("scientific_hypothesis") or "")
            if base_s and len(base_s.strip()) < 20:
                base_s = base_s.strip() + " (postmortem summary)"
            if base_s:
                out["analysis_summary"] = base_s[:4000]
                notes.append("analysis_summary filled from lessons")
    return out, notes


def _validate_for_task(rec, out):
    kind = rec.get("kind")
    if _algorithm_count(rec) >= 2:
        n = _algorithm_count(rec)
        if not isinstance(out, dict) or not isinstance(out.get("variants"), list) or len(out.get("variants")) != n:
            return False, ["dual bundle variants must be a list of length %d" % n]
        vcids = _variant_candidate_ids(rec)
        errs_all = []
        hyps = []
        for i in range(n):
            v = out["variants"][i]
            vc = vcids[i]
            ok_v, errs_v = NA.validate_candidate_output(v, vc)
            if not ok_v:
                errs_all.extend(["variant[%d](%s): %s" % (i, vc, e) for e in (errs_v or [])[:5]])
            hyps.append(str((v or {}).get("scientific_hypothesis") or "").strip())
        if any(not h for h in hyps):
            errs_all.append("each variant must have a non-empty scientific_hypothesis")
        elif len(set(hyps)) != len(hyps):
            errs_all.append("variants must have distinct scientific_hypothesis (two genuinely different algorithms)")
        if kind == "evolve":
            if not (str(out.get("analysis_summary") or "").strip() or out.get("lessons")):
                errs_all.append("evolve bundle missing postmortem analysis_summary/lessons")
        ok_a, errs_a = MA.validate_manual_anchors(rec, out)
        errs_all.extend(errs_a)
        return (not errs_all), errs_all
    cid = rec.get("candidate_id") or ""
    if kind == "candidate":
        ok, errs = NA.validate_candidate_output(out, cid)
        ok_a, errs_a = MA.validate_manual_anchors(rec, out)
        return ok and ok_a, list(errs) + list(errs_a)
    if kind == "postmortem":
        stage = (rec.get("task") or {}).get("stage") or out.get("stage") or ""
        return NA.validate_postmortem_output(out, cid, stage)
    if kind == "evolve":
        ok, errs = NA.validate_candidate_output(out, cid)
        if ok and not (bool(str(out.get("analysis_summary") or "").strip()) or bool(out.get("lessons"))):
            ok, errs = False, ["evolve output missing postmortem analysis_summary/lessons"]
        ok_a, errs_a = MA.validate_manual_anchors(rec, out)
        return ok and ok_a, list(errs) + list(errs_a)
    return False, ["unknown task kind %r" % kind]


def submit_output(lifecycle_dir, task_id, output, claim_token=None, generation=None):
    """Validate and persist one output for a claimed task (single queue transaction).

    Fencing invariants are verified inside the queue lock against the latest
    on-disk task record: status==claimed, claim_token match, generation match.
    An expired lease is renewed in place when token+generation are still
    current (no rival claim).  A pre-existing valid output (crash after output
    write, before task done) is recovered to done; an invalid one is
    quarantined and replaced.  Output is written via temp file + os.replace.
    """
    with _cross_process_lock(_lock_path(lifecycle_dir), purpose="submit"):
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
        if generation is None:
            return False, ["generation is required for submit fencing"]
        if int(generation) != int(rec.get("generation", 0)):
            return False, ["claim generation mismatch (stale Agent rejected)"]
        lease_note = False
        if _lease_expiry(rec) <= time.time():
            rec["lease_expires_epoch"] = time.time() + float(rec.get("claim_ttl_seconds") or DEFAULT_CLAIM_TTL)
            rec["last_heartbeat_utc"] = _utc()
            rec["lease_auto_renewed_on_submit"] = True
            lease_note = True
        kind = rec.get("kind")
        out_norm, notes = normalize_task_output(rec, output, lifecycle_dir=lifecycle_dir)
        ok, errs = _validate_for_task(rec, out_norm)
        if not ok:
            return False, errs
        out_path = _out_path(lifecycle_dir, task_id)
        if out_path.exists():
            okx, why = _validate_existing_output(lifecycle_dir, rec, out_path)
            if okx:
                rec["status"] = "done"
                rec["completed_utc"] = rec.get("completed_utc") or _utc()
                rec["claim_token"] = None
                rec["recovered_from_hanging_output"] = True
                _write_task_locked(lifecycle_dir, rec, expected_generation=int(generation))
                return True, []
            q = _quarantine_output(lifecycle_dir, task_id, out_path)
            if q is None:
                return False, ["existing invalid output could not be quarantined for %s" % task_id]
        payload = {
            "task_id": task_id, "kind": kind, "candidate_id": rec.get("candidate_id"),
            "status": "submitted", "submitted_utc": _utc(), "claimed_by": rec.get("claimed_by"),
            "claim_token": claim_token, "generation": rec.get("generation", 0),
            "claim_generation": rec.get("generation", 0),
            "worktree": rec.get("worktree"),
            "worktree_base_sha": rec.get("worktree_base_sha"),
            "algorithm_count": _algorithm_count(rec),
            "variant_worktrees": _variant_worktrees(rec),
            "variant_candidates": (_variant_candidate_ids(rec) if _algorithm_count(rec) >= 2 else None),
            "worktree_isolation": bool(rec.get("worktree_isolation")),
            "memory_snapshot_id": (rec.get("task") or {}).get("memory_snapshot_id"),
            "protocol_version": (rec.get("task") or {}).get("protocol_version"),
            "output": out_norm,
        }
        if notes or lease_note:
            payload["auto_normalization"] = {"schema": notes, "lease_renewed": lease_note}
        tmp_out = out_path.with_name(out_path.name + ".tmp." + uuid.uuid4().hex[:8])
        try:
            tmp_out.write_text(json.dumps(payload, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                               encoding="utf-8")
            os.replace(str(tmp_out), str(out_path))
        except Exception as exc:
            try:
                if tmp_out.exists():
                    tmp_out.unlink()
            except Exception:
                pass
            return False, ["failed to persist output: %r" % (exc,)]
        rec["status"] = "done"
        rec["completed_utc"] = _utc()
        rec["claim_token"] = None
        _write_task_locked(lifecycle_dir, rec, expected_generation=int(generation))
        return True, []



def preflight_task(lifecycle_dir, task_id, claim_token=None, generation=None,
                   output=None, worktree=None, variant_index=None):
    """Read-only pre-submission self-check for a Worker session.

    Never writes task files or output files.  Tells the Worker in its OWN
    session whether claim fencing is valid and whether schema / src/approach
    diff / forbidden patterns would pass, so it can fix before exiting.
    """
    life = pathlib.Path(lifecycle_dir)
    res = {"task_id": task_id, "claim_ok": False, "schema_ok": None,
           "raw_schema_errors": [], "normalization_notes": [],
           "tree_ok": None, "warnings": []}
    rec = read_task(life, task_id)
    if not isinstance(rec, dict):
        res["warnings"].append("task %s not found" % task_id)
        return res
    if rec.get("status") == "done":
        res["warnings"].append("task already done")
        return res
    ok_c, reason = claim_is_current(life, task_id, claim_token, generation)
    res["claim_ok"] = bool(ok_c)
    if not ok_c:
        res["warnings"].append("claim check: %s (lease auto-renews on submit if token still current)" % reason)
    if variant_index is None and _algorithm_count(rec) >= 2:
        # Aggregate dual-variant preflight: validate bundle schema + each variant's worktree.
        n = _algorithm_count(rec)
        if output is not None:
            raw_ok, raw_errs = _validate_for_task(rec, output)
            norm, notes = normalize_task_output(rec, output, lifecycle_dir=lifecycle_dir)
            n_ok, n_errs = _validate_for_task(rec, norm)
            res["schema_ok"] = bool(n_ok)
            res["raw_schema_errors"] = raw_errs if not raw_ok else []
            res["normalization_notes"] = notes
            if not n_ok:
                res["warnings"].append("bundle schema failing: %s" % n_errs[:3])
        vws = _variant_worktrees(rec)
        raw_vars = (output or {}).get("variants") if isinstance(output, dict) else None
        sub_res = []
        for i in range(n):
            sub_out = raw_vars[i] if isinstance(raw_vars, list) and i < len(raw_vars) else None
            wt_i = vws[i] if i < len(vws) else None
            sub_res.append(preflight_task(lifecycle_dir, task_id, claim_token=claim_token,
                                          generation=generation, output=sub_out, worktree=wt_i,
                                          variant_index=i))
        res["variants"] = sub_res
        if output is not None:
            v_schemas = [bool(vr.get("schema_ok")) for vr in sub_res]
            res["schema_ok"] = bool(res.get("schema_ok")) and all(v_schemas)
            res["raw_schema_errors"] = list(res.get("raw_schema_errors") or []) + [
                e for vr in sub_res for e in (vr.get("raw_schema_errors") or [])[:5]]
        res["tree_ok"] = bool(sub_res) and all(vr.get("tree_ok") for vr in sub_res)
        res["forbidden_hits"] = [h for vr in sub_res for h in (vr.get("forbidden_hits") or [])]
        for vr in sub_res:
            for w in (vr.get("warnings") or []):
                if w not in res["warnings"]:
                    res["warnings"].append(w)
        checks = [res["claim_ok"]]
        if res["schema_ok"] is not None:
            checks.append(bool(res["schema_ok"]))
        if res["tree_ok"] is not None:
            checks.append(bool(res["tree_ok"]) and not res["forbidden_hits"])
        res["ok"] = bool(checks and all(checks))
        return res
    if variant_index is not None:
        if not (0 <= int(variant_index) < _algorithm_count(rec)):
            res["warnings"].append("variant_index %r out of range for algorithm_count=%s" % (variant_index, _algorithm_count(rec)))
            res["ok"] = False
            return res
        if _algorithm_count(rec) >= 2:
            if isinstance(output, dict) and isinstance(output.get("variants"), list):
                _vs = output.get("variants") or []
                if 0 <= int(variant_index) < len(_vs) and isinstance(_vs[int(variant_index)], dict):
                    output = _vs[int(variant_index)]
            rec = _single_variant_rec(rec, int(variant_index))
    if output is not None:
        raw_ok, raw_errs = _validate_for_task(rec, output)
        norm, notes = normalize_task_output(rec, output, lifecycle_dir=lifecycle_dir)
        n_ok, n_errs = _validate_for_task(rec, norm)
        res["schema_ok"] = bool(n_ok)
        res["raw_schema_errors"] = raw_errs if not raw_ok else []
        res["normalization_notes"] = notes
        if not n_ok:
            res["warnings"].append("schema still failing after auto-normalization: %s" % n_errs)
    wt = pathlib.Path(worktree or rec.get("worktree") or str(life.resolve().parent))
    try:
        pin_ok, bad_pins = PC.check_tree_pins(wt)
        res["pin_ok"] = bool(pin_ok)
        if not pin_ok:
            res["warnings"].append(
                "identity_pins mismatch in worktree (harness bug; Worker must NOT edit tools/): %s"
                % bad_pins[:4])
    except Exception as exc:
        res["pin_ok"] = False
        res["warnings"].append("identity_pins check failed: %r" % (exc,))
    if rec.get("kind") in ("candidate", "evolve"):
        try:
            import re as _re
            base_ref = str(rec.get("worktree_base_sha") or "HEAD")
            proc = subprocess.run(["git", "diff", "--name-only", base_ref], cwd=str(wt),
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
            tracked = [x.strip() for x in (proc.stdout or "").splitlines() if x.strip()]
            st = subprocess.run(["git", "status", "--porcelain"], cwd=str(wt),
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
            untracked = [ln[3:].strip().strip('"') for ln in (st.stdout or "").splitlines() if ln.startswith("??")]
            paths = set(tracked) | {u.replace("\\", "/") for u in untracked if u}
            # Include pre-committed files vs parent when working tree is clean.
            if not any(p.startswith("src/approach/") for p in paths):
                d2 = subprocess.run(["git", "diff", "--name-only", "HEAD~1"], cwd=str(wt),
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60)
                paths |= {x.strip() for x in (d2.stdout or "").splitlines() if x.strip()}
            srcs = sorted(p for p in paths if p.startswith("src/approach/"))
            res["tree_ok"] = bool(srcs)
            if not srcs:
                res["warnings"].append("no src/approach/ file modified — Controller requires a real algorithm change")
            import h6_guard as G
            diff_p = subprocess.run(["git", "diff", "--unified=0", base_ref, "--", "src/approach", "fsccl74"],
                                    cwd=str(wt), stdin=subprocess.DEVNULL, capture_output=True,
                                    text=True, timeout=60)
            diff_txt = diff_p.stdout or ""
            if not srcs:
                d2u = subprocess.run(["git", "diff", "--unified=0", "HEAD~1", "--", "src/approach", "fsccl74"],
                                     cwd=str(wt), stdin=subprocess.DEVNULL, capture_output=True,
                                     text=True, timeout=60)
                diff_txt += "\n" + (d2u.stdout or "")
            for rel in srcs:
                fp = wt / rel
                if fp.is_file() and rel not in diff_txt:
                    diff_txt += "\n" + fp.read_text(encoding="utf-8", errors="replace")
            hits = []
            for line in diff_txt.splitlines():
                if not line.startswith("+") or line.startswith("+++"):
                    continue
                added = line[1:]
                if not added.strip() or added.lstrip().startswith("#"):
                    continue
                for pname, rx in G.FORBIDDEN_PATTERNS:
                    if rx.search(added):
                        hits.append({"pattern": pname, "line": added.strip()[:120]})
            res["forbidden_hits"] = hits
            if hits:
                res["warnings"].append("forbidden patterns in src/approach additions: %s" % hits[:3])
        except Exception as exc:
            res["warnings"].append("tree check error: %r" % exc)
    checks = [res["claim_ok"]]
    if res["schema_ok"] is not None:
        checks.append(bool(res["schema_ok"]))
    if res["tree_ok"] is not None:
        checks.append(bool(res["tree_ok"]) and not res.get("forbidden_hits"))
    if res.get("pin_ok") is not None:
        checks.append(bool(res["pin_ok"]))
    res["ok"] = bool(checks and all(checks))
    return res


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
        print("usage: session_agent.py {list|claim|renew|submit|preflight|check|status|recover|reclaim} [--root DIR] [--lane ID] [--task-id ID] [--claim-token TOKEN] [--generation N] [--output FILE] [--worktree DIR] [--variant-index N] [--extend SEC]")
        return 0
    cmd = argv[0]
    root = pathlib.Path(C.ROOT)
    if "--root" in argv:
        root = pathlib.Path(argv[argv.index("--root") + 1])
    life = root / "autoresearch-lifecycle"
    task_id = argv[argv.index("--task-id") + 1] if "--task-id" in argv else None
    lane = argv[argv.index("--lane") + 1] if "--lane" in argv else None
    try:
        if cmd == "reclaim":
            # Explicit stale-lease release (generation fencing, old worktrees retired).
            released = reclaim_stale(life)
            print(json.dumps({"ok": True, "released": released}, indent=1, ensure_ascii=False))
            return 0
        if cmd == "list":
            # Release expired claims before listing so a crashed/interrupted Worker
            # session can never permanently strand a task in `claimed` forever.
            # Active lease holders renew well before TTL and are never reclaimed.
            reclaim_stale(life)
            print(json.dumps(list_tasks(life, statuses=("pending", "claimed"), lane_id=lane), indent=1, ensure_ascii=False))
            return 0
        if cmd == "claim":
            rec = claim_task(life, task_id=task_id, agent_session_id=os.environ.get("CODEBUDDY_SESSION_ID"),
                             lane_id=lane)
            print(json.dumps(rec, indent=1, ensure_ascii=False) if rec else "{}")
            return 0 if rec else 1
        if cmd == "submit":
            if not task_id or "--output" not in argv:
                print("submit requires --task-id and --output"); return 2
            if "--generation" not in argv:
                print(json.dumps({"ok": False, "errors": ["submit requires --generation (fencing)"]}, indent=1)); return 2
            out = json.loads(pathlib.Path(argv[argv.index("--output") + 1]).read_text(encoding="utf-8"))
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            gen = int(argv[argv.index("--generation") + 1])
            ok, errs = submit_output(life, task_id, out, claim_token=token, generation=gen)
            print(json.dumps({"ok": ok, "errors": errs}, indent=1))
            return 0 if ok else 1
        if cmd == "preflight":
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            gen = int(argv[argv.index("--generation") + 1]) if "--generation" in argv else None
            wt = argv[argv.index("--worktree") + 1] if "--worktree" in argv else None
            vi = int(argv[argv.index("--variant-index") + 1]) if "--variant-index" in argv else None
            out = (json.loads(pathlib.Path(argv[argv.index("--output") + 1]).read_text(encoding="utf-8"))
                   if "--output" in argv else None)
            res = preflight_task(life, task_id, claim_token=token, generation=gen, output=out, worktree=wt, variant_index=vi)
            print(json.dumps(res, indent=1, ensure_ascii=False))
            return 0 if res.get("ok") else 1
        if cmd == "check":
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            gen = argv[argv.index("--generation") + 1] if "--generation" in argv else None
            ok, reason = claim_is_current(life, task_id, token, gen) if task_id else (False, "missing --task-id")
            print(json.dumps({"ok": ok, "reason": reason}, indent=1))
            return 0 if ok else 1
        if cmd == "renew":
            token = argv[argv.index("--claim-token") + 1] if "--claim-token" in argv else None
            ext = int(argv[argv.index("--extend") + 1]) if "--extend" in argv else LEASE_RENEW_SECONDS
            gen = int(argv[argv.index("--generation") + 1]) if "--generation" in argv else None
            ok = bool(task_id and token and renew_lease(life, task_id, token, ext, generation=gen))
            print(json.dumps({"ok": ok, "task_id": task_id}, indent=1))
            return 0 if ok else 1
        if cmd == "recover":
            print(json.dumps(recover_task_state(life), indent=1, ensure_ascii=False))
            return 0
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
