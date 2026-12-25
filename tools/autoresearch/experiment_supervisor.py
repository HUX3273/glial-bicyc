#!/usr/bin/env python3
"""Async Experiment Supervisor for H6 Autoresearch (Stage 1C / Stage 1C-R).

The Controller main thread remains the sole writer of the authoritative
lifecycle state, the event log, research memory and Gate decisions.  This
supervisor only:

  * spawns formal experiment subprocesses (h6_verify.py / stage_validate.py);
  * waits for them in background daemon threads (never on the main thread);
  * reports exit facts through an in-memory queue polled by the main loop;
  * persists execution fact files under ``<lifecycle>/experiments/``;
  * verifies process identity (pid + creation time) before attach or kill;
  * terminates whole experiment process trees and confirms they are gone.

It never modifies authoritative Controller state files.
"""
from __future__ import annotations

import json
import os
import pathlib
import queue
import signal
import subprocess
import threading
import time

NO_WINDOW = 0x08000000 if os.name == "nt" else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if os.name == "nt" else 0
IDENTITY_TOLERANCE = 1.0


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def process_start_epoch(pid):
    """Best-effort process creation time (epoch seconds) for PID-reuse fencing."""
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
            raw = fh.read()
        rest = raw[raw.rfind(")") + 2:].split()
        start_ticks = int(rest[19])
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


def pid_alive(pid):
    """Cross-platform process liveness check (does not trust stale PIDs alone)."""
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h:
                return False
            try:
                code = ctypes.c_ulong()
                if not ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return False
                return int(code.value) == 259
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def pid_identity_state(pid, start_epoch=None, tolerance=IDENTITY_TOLERANCE):
    """Classify a pid's identity: alive_match / alive_mismatch / dead / unknown."""
    if not pid_alive(pid):
        return "dead"
    if start_epoch is None:
        return "unknown"
    try:
        start_epoch = float(start_epoch)
    except Exception:
        return "unknown"
    cur = process_start_epoch(pid)
    if cur is None:
        return "dead" if not pid_alive(pid) else "unknown"
    if abs(cur - start_epoch) <= float(tolerance):
        return "alive_match"
    return "alive_mismatch"


def pid_identity_matches(pid, start_epoch, tolerance=IDENTITY_TOLERANCE):
    return pid_identity_state(pid, start_epoch, tolerance) == "alive_match"


def _psutil_mod():
    try:
        import psutil  # noqa: F401
        return psutil
    except Exception:
        return None


def _capture_descendants(pid):
    """Capture (pid, start_epoch) for all descendants.

    Returns None when tree enumeration is unavailable on Windows (caller must
    fail closed rather than assume the tree is gone).
    """
    ps = _psutil_mod()
    if ps is None:
        return None if os.name == "nt" else []
    out = []
    try:
        parent = ps.Process(int(pid))
        for ch in parent.children(recursive=True):
            try:
                out.append((int(ch.pid), process_start_epoch(ch.pid)))
            except Exception:
                out.append((int(ch.pid), None))
    except Exception:
        return []
    return out


def _tree_alive(root_pid, root_start, descendants, proc=None, pgid=None):
    """True if root or any captured descendant is still alive (identity-aware)."""
    if proc is not None:
        if proc.poll() is None:
            return True
    else:
        if root_start is not None:
            if pid_identity_state(root_pid, root_start) == "alive_match":
                return True
        else:
            if pid_alive(root_pid):
                return True
    if os.name == "nt" and descendants is None:
        # Cannot enumerate/verify the process tree -> fail closed.
        return True
    for cpid, cstart in (descendants or []):
        if cstart is not None:
            if pid_identity_state(cpid, cstart) == "alive_match":
                return True
        else:
            if pid_alive(cpid):
                return True
    if os.name != "nt":
        try:
            os.killpg(int(pgid or root_pid), 0)
            return True
        except Exception:
            pass
    return False


class NullGpuScheduler:
    """Stage 1 placeholder resource scheduler (GPU leases land in Stage 3).

    Interface is defined now so Experiment launch/release paths are already
    routed through a single resource gateway.  The Controller is the only
    writer of lease state; a future GPU scheduler must follow the Addendum A1
    protocol (UUID leases, runner fact reports only, QUARANTINED on doubt).
    """

    def request(self, lane_id=None, candidate_id=None, stage=None, experiment_id=None, **kw):
        return {"granted": True, "lease_id": None, "resource": "local-unmanaged",
                "state": "RESOURCE_GRANTED", "detail": "stage1_null_gpu_scheduler"}

    def release(self, experiment_id=None, reason=""):
        return {"ok": True, "state": "RELEASED", "reason": reason}

    def check_disk_headroom(self, min_free_gb=None):
        # Stage 1 only defines the interface; real thresholds are measured in Stage 3.
        return {"ok": True, "status": "UNCHECKED_STAGE1", "min_free_gb": min_free_gb}


class ExperimentSupervisor:
    """Spawns and monitors formal experiment subprocesses off the main thread."""

    def __init__(self, lifecycle_dir, repo_root, cfg=None, log_fn=None):
        self.lifecycle = pathlib.Path(lifecycle_dir)
        self.repo = pathlib.Path(repo_root)
        self.cfg = cfg or {}
        self.log = log_fn or (lambda _msg: None)
        self.facts_dir = self.lifecycle / "experiments"
        self.facts_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._events = queue.Queue()
        self._procs = {}
        self._pids = {}
        self._starts = {}
        self._watchers = {}
        self._cancelled = set()

    def _write_fact(self, rec):
        try:
            p = self.facts_dir / ("%s.handle.json" % rec.get("experiment_id"))
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_text(json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                           encoding="utf-8")
            os.replace(str(tmp), str(p))
        except Exception:
            pass

    def start(self, spec):
        """Spawn one experiment subprocess; returns a handle record.

        A durable SPAWNING fact is written before Popen and atomically updated
        with pid + creation time after Popen, so a crash in the spawn window is
        recoverable without duplicate launches.
        """
        eid = spec["experiment_id"]
        log_path = pathlib.Path(spec["log_path"])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        cwd = str(spec.get("cwd") or self.repo)
        intent = dict(spec.get("intent") or {})
        fact = {
            "experiment_id": eid, "state": "SPAWNING",
            "pid": None, "pgid": None, "process_start_epoch": None,
            "started_utc": _utc(), "cmd": spec.get("cmd"), "log_path": str(log_path),
        }
        for k, v in intent.items():
            if k not in ("pid", "pgid", "process_start_epoch", "state"):
                fact.setdefault(k, v)
        fact["experiment_id"] = eid
        fact["state"] = "SPAWNING"
        fact["pid"] = None
        fact["pgid"] = None
        fact["process_start_epoch"] = None
        fact["cmd"] = spec.get("cmd")
        fact["log_path"] = str(log_path)
        self._write_fact(fact)
        lf = open(str(log_path), "a", encoding="utf-8")
        lf.write("\n=== %s experiment %s start ===\n" % (_utc(), eid))
        lf.write("CMD: %s\n" % json.dumps(spec.get("cmd"), ensure_ascii=False))
        lf.flush()
        try:
            proc = subprocess.Popen(
                spec["cmd"], cwd=cwd, stdin=subprocess.DEVNULL, stdout=lf,
                stderr=subprocess.STDOUT,
                creationflags=(NO_WINDOW | CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0,
                start_new_session=(os.name != "nt"))
        finally:
            try:
                lf.close()
            except Exception:
                pass
        started = time.time()
        start_epoch = process_start_epoch(proc.pid)
        rec = dict(fact)
        rec.update({"pid": proc.pid, "pgid": proc.pid,
                    "process_start_epoch": start_epoch,
                    "started_epoch": started, "started_utc": _utc(),
                    "state": "PROCESS_STARTED"})
        with self._lock:
            self._procs[eid] = proc
            self._pids[eid] = proc.pid
            if start_epoch is not None:
                self._starts[eid] = start_epoch
            self._write_fact(rec)
        th = threading.Thread(target=self._watch_proc, args=(eid, proc), daemon=True,
                              name="h6-exp-watch-%s" % eid[:18])
        self._watchers[eid] = th
        th.start()
        return rec

    def _watch_proc(self, eid, proc):
        try:
            rc = proc.wait()
        except Exception:
            rc = -999
        self._events.put({"event": "exited", "experiment_id": eid, "rc": rc,
                          "finished_epoch": time.time(), "pid_gone": True,
                          "cancelled": eid in self._cancelled})

    def attach(self, handle):
        """Re-attach to a still-alive experiment after a Controller restart.

        Requires a persisted process creation time; a bare PID is never
        sufficient because PIDs can be reused.
        """
        eid = handle.get("experiment_id")
        pid = int(handle.get("pid") or 0)
        start_epoch = handle.get("process_start_epoch")
        if not eid or not pid:
            return {"ok": False, "reason": "missing experiment_id/pid"}
        st = pid_identity_state(pid, start_epoch)
        if st != "alive_match":
            return {"ok": False, "reason": "process_identity_%s" % st}
        with self._lock:
            self._pids[eid] = pid
            self._starts[eid] = float(start_epoch)
        rec = dict(handle)
        rec["state"] = "RUNNING"
        rec["attached_utc"] = _utc()
        rec["process_start_epoch"] = float(start_epoch)
        self._write_fact(rec)
        th = threading.Thread(target=self._watch_pid, args=(eid, pid, float(start_epoch)),
                              daemon=True, name="h6-exp-attach-%s" % eid[:18])
        self._watchers[eid] = th
        th.start()
        return {"ok": True, "experiment_id": eid, "pid": pid,
                "process_start_epoch": float(start_epoch)}

    def _watch_pid(self, eid, pid, start_epoch):
        reused = False
        while True:
            st = pid_identity_state(pid, start_epoch)
            if st != "alive_match":
                reused = (st == "alive_mismatch")
                break
            time.sleep(0.5)
        self._events.put({"event": "exited", "experiment_id": eid, "rc": None,
                          "finished_epoch": time.time(), "pid_gone": True,
                          "attached": True, "pid_reused": reused,
                          "cancelled": eid in self._cancelled})

    def poll_events(self):
        out = []
        while True:
            try:
                out.append(self._events.get_nowait())
            except queue.Empty:
                break
        return out

    def is_alive(self, experiment_id):
        with self._lock:
            proc = self._procs.get(experiment_id)
            pid = self._pids.get(experiment_id)
            start = self._starts.get(experiment_id)
        if proc is not None:
            return proc.poll() is None
        if pid:
            if start is None:
                return pid_alive(pid)
            return pid_identity_state(pid, start) == "alive_match"
        return False

    def _kill_tree(self, pid, force=False):
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(int(pid))],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10, creationflags=NO_WINDOW)
            except Exception:
                pass
            return
        sig = signal.SIGKILL if force else signal.SIGTERM
        try:
            os.killpg(int(pid), sig)
        except Exception:
            try:
                os.kill(int(pid), sig)
            except Exception:
                pass

    def cancel(self, experiment_id, grace=3.0, expected_start_epoch=None):
        """Terminate one experiment process tree; True only if tree confirmed gone.

        Identity is verified before killing unless this supervisor owns a live
        Popen handle.  A PID whose creation time mismatches is treated as a
        reused unrelated process and is never killed.  If the process tree
        cannot be enumerated/confirmed on Windows, the call fails closed (False).
        """
        with self._lock:
            proc = self._procs.get(experiment_id)
            pid = self._pids.get(experiment_id)
            stored_start = self._starts.get(experiment_id)
        pid = pid or (proc.pid if proc is not None else None)
        if not pid:
            return False
        if expected_start_epoch is not None:
            start = expected_start_epoch
        elif stored_start is not None:
            start = stored_start
        else:
            start = None
        if proc is None:
            if start is None:
                return False
            st = pid_identity_state(pid, start)
            if st == "dead":
                self._cancelled.add(experiment_id)
                return True
            if st == "alive_mismatch":
                # Original process is gone; the PID now belongs to another process.
                self._cancelled.add(experiment_id)
                return True
            if st != "alive_match":
                return False
        descendants = _capture_descendants(pid)
        self._kill_tree(pid, force=False)
        deadline = time.time() + float(grace)
        while time.time() < deadline:
            if not _tree_alive(pid, start, descendants, proc=proc):
                self._cancelled.add(experiment_id)
                return True
            time.sleep(0.1)
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        self._kill_tree(pid, force=True)
        time.sleep(0.2)
        ok = not _tree_alive(pid, start, descendants, proc=proc)
        if ok:
            self._cancelled.add(experiment_id)
        return ok

    def cancel_all(self, grace=3.0):
        res = {}
        with self._lock:
            ids = sorted(set(list(self._pids.keys()) + list(self._procs.keys())))
            starts = dict(self._starts)
        for eid in ids:
            res[eid] = self.cancel(eid, grace=grace, expected_start_epoch=starts.get(eid))
        return res
