#!/usr/bin/env python3
"""Async Experiment Supervisor for H6 Autoresearch (Stage 1C).

The Controller main thread remains the sole writer of state.json, the event
log, research memory and Gate decisions.  This supervisor only:

  * spawns formal experiment subprocesses (h6_verify.py / stage_validate.py);
  * waits for them in background daemon threads (never on the main thread);
  * reports exit facts through an in-memory queue polled by the main loop;
  * terminates experiment process trees on cancel/timeout/stop;
  * writes per-experiment execution fact files under
    ``<lifecycle>/experiments/<experiment_id>.handle.json``.

It never modifies state.json, EVENT_LOG.jsonl, CURRENT_STATE.json, research
memory or Gate state.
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


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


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
        """Spawn one experiment subprocess; returns a handle record."""
        eid = spec["experiment_id"]
        log_path = pathlib.Path(spec["log_path"])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        cwd = str(spec.get("cwd") or self.repo)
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
        rec = {"experiment_id": eid, "pid": proc.pid, "pgid": proc.pid,
               "started_epoch": started, "started_utc": _utc(),
               "state": "PROCESS_STARTED", "cmd": spec.get("cmd"),
               "log_path": str(log_path)}
        with self._lock:
            self._procs[eid] = proc
            self._pids[eid] = proc.pid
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
        """Re-attach to a still-alive experiment after a Controller restart."""
        eid = handle.get("experiment_id")
        pid = int(handle.get("pid") or 0)
        if not eid or not pid:
            return {"ok": False, "reason": "missing experiment_id/pid"}
        with self._lock:
            self._pids[eid] = pid
        rec = dict(handle)
        rec["state"] = "RUNNING"
        rec["attached_utc"] = _utc()
        self._write_fact(rec)
        th = threading.Thread(target=self._watch_pid, args=(eid, pid), daemon=True,
                              name="h6-exp-attach-%s" % eid[:18])
        self._watchers[eid] = th
        th.start()
        return {"ok": True, "experiment_id": eid, "pid": pid}

    def _watch_pid(self, eid, pid):
        while pid_alive(pid):
            time.sleep(0.5)
        self._events.put({"event": "exited", "experiment_id": eid, "rc": None,
                          "finished_epoch": time.time(), "pid_gone": True,
                          "attached": True, "cancelled": eid in self._cancelled})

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
        if proc is not None:
            return proc.poll() is None
        if pid:
            return pid_alive(pid)
        return False

    def cancel(self, experiment_id, grace=3.0):
        """Terminate one experiment process tree; returns True if confirmed dead."""
        with self._lock:
            self._cancelled.add(experiment_id)
            proc = self._procs.get(experiment_id)
            pid = self._pids.get(experiment_id)
        pid = pid or (proc.pid if proc is not None else None)
        if not pid:
            return True
        if os.name == "nt":
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(int(pid))],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10, creationflags=NO_WINDOW)
            except Exception:
                pass
        else:
            try:
                os.killpg(int(pid), signal.SIGTERM)
            except Exception:
                try:
                    os.kill(int(pid), signal.SIGTERM)
                except Exception:
                    pass
        deadline = time.time() + float(grace)
        while time.time() < deadline:
            alive = (proc.poll() is None) if proc is not None else pid_alive(pid)
            if not alive:
                return True
            time.sleep(0.1)
        if proc is not None:
            try:
                proc.kill()
            except Exception:
                pass
        elif os.name != "nt":
            try:
                os.killpg(int(pid), signal.SIGKILL)
            except Exception:
                pass
        else:
            try:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(int(pid))],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=10, creationflags=NO_WINDOW)
            except Exception:
                pass
        time.sleep(0.2)
        return not ((proc.poll() is None) if proc is not None else pid_alive(pid))

    def cancel_all(self, grace=3.0):
        res = {}
        with self._lock:
            ids = sorted(set(list(self._pids.keys()) + list(self._procs.keys())))
        for eid in ids:
            res[eid] = self.cancel(eid, grace=grace)
        return res
