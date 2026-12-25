#!/usr/bin/env python3
"""Async Experiment Supervisor for H6 Autoresearch (Stage 1C / 1C-R / 1C-R2).

The Controller main thread remains the sole writer of the authoritative
lifecycle state, the event log, research memory and Gate decisions.  This
supervisor only:

  * spawns formal experiment subprocesses (h6_verify.py / stage_validate.py);
  * waits for them in background daemon threads (never on the main thread);
  * reports exit facts through an in-memory queue polled by the main loop;
  * persists execution fact files under ``<lifecycle>/experiments/`` with a
    temp + flush + fsync + atomic replace protocol (fail-closed on error);
  * verifies process identity (pid + creation time) before attach or kill;
  * terminates whole experiment process trees and confirms them gone, with
    explicit SUCCESS / INCOMPLETE / UNAVAILABLE tree enumeration status.

It never modifies authoritative Controller state files.
"""
from __future__ import annotations

import errno
import json
import os
import pathlib
import queue
import signal
import subprocess
import threading
import time
import uuid

NO_WINDOW = 0x08000000 if os.name == "nt" else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if os.name == "nt" else 0
IDENTITY_TOLERANCE = 1.0

TREE_ENUM_SUCCESS = "SUCCESS"
TREE_ENUM_INCOMPLETE = "INCOMPLETE"
TREE_ENUM_UNAVAILABLE = "UNAVAILABLE"

_WIN_K32 = None
_WIN_K32_LOCK = threading.Lock()


class FactWriteError(RuntimeError):
    """Raised when an experiment fact file cannot be durably persisted."""

    def __init__(self, message, pid=None, process_start_epoch=None,
                 confirmed_dead=False, phase="fact"):
        super().__init__(message)
        self.pid = pid
        self.process_start_epoch = process_start_epoch
        self.confirmed_dead = bool(confirmed_dead)
        self.phase = phase


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _win_kernel32():
    """Return kernel32 with explicit 64-bit-safe argtypes/restype."""
    global _WIN_K32
    if _WIN_K32 is not None:
        return _WIN_K32
    with _WIN_K32_LOCK:
        if _WIN_K32 is not None:
            return _WIN_K32
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k32.GetExitCodeProcess.restype = wintypes.BOOL
        k32.GetProcessTimes.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME),
            ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME),
        ]
        k32.GetProcessTimes.restype = wintypes.BOOL
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        k32.CloseHandle.restype = wintypes.BOOL
        _WIN_K32 = k32
        return k32


def _proc_start_epoch_posix(pid):
    try:
        with open("/proc/%d/stat" % int(pid), "r") as fh:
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


def _win_start_epoch(pid):
    try:
        import ctypes
        from ctypes import wintypes
        k32 = _win_kernel32()
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
        if not h:
            return None
        try:
            creation = wintypes.FILETIME()
            exit_t = wintypes.FILETIME()
            kernel = wintypes.FILETIME()
            user = wintypes.FILETIME()
            ok = k32.GetProcessTimes(h, ctypes.byref(creation), ctypes.byref(exit_t),
                                     ctypes.byref(kernel), ctypes.byref(user))
            if not ok:
                return None
            val = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
            return float(val) / 1e7 - 11644473600.0
        finally:
            k32.CloseHandle(h)
    except Exception:
        return None


def process_start_epoch(pid):
    """Best-effort process creation time (epoch seconds) for PID-reuse fencing."""
    try:
        pid = int(pid)
    except Exception:
        return None
    if pid <= 0:
        return None
    if os.name == "nt":
        return _win_start_epoch(pid)
    return _proc_start_epoch_posix(pid)


def pid_probe(pid):
    """Probe a PID with explicit liveness semantics.

    Returns {"alive": True|False|None, "start_epoch": float|None, "reason": str}.
    alive=None means the OS could not determine liveness (e.g. access denied)
    and MUST be treated fail-closed, never as dead.
    """
    try:
        pid = int(pid)
    except Exception:
        return {"alive": False, "start_epoch": None, "reason": "invalid_pid"}
    if pid <= 0:
        return {"alive": False, "start_epoch": None, "reason": "invalid_pid"}
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k32 = _win_kernel32()
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h:
                err = ctypes.get_last_error()
                if err == 87:  # ERROR_INVALID_PARAMETER -> no such process
                    return {"alive": False, "start_epoch": None, "reason": "no_such_process"}
                if err == 5:  # ERROR_ACCESS_DENIED -> exists but unverifiable
                    return {"alive": None, "start_epoch": None, "reason": "access_denied"}
                return {"alive": None, "start_epoch": None,
                        "reason": "openprocess_error_%s" % err}
            try:
                code = wintypes.DWORD(0)
                if not k32.GetExitCodeProcess(h, ctypes.byref(code)):
                    err = ctypes.get_last_error()
                    return {"alive": None, "start_epoch": None,
                            "reason": "getexitcode_error_%s" % err}
                creation = wintypes.FILETIME()
                exit_t = wintypes.FILETIME()
                kernel = wintypes.FILETIME()
                user = wintypes.FILETIME()
                start = None
                if k32.GetProcessTimes(h, ctypes.byref(creation), ctypes.byref(exit_t),
                                       ctypes.byref(kernel), ctypes.byref(user)):
                    val = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
                    start = float(val) / 1e7 - 11644473600.0
                alive = (int(code.value) == STILL_ACTIVE)
                return {"alive": alive, "start_epoch": start,
                        "reason": "ok" if start is not None else "start_time_unavailable"}
            finally:
                k32.CloseHandle(h)
        except Exception as exc:
            return {"alive": None, "start_epoch": None,
                    "reason": "probe_exception:%r" % (exc,)}
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return {"alive": False, "start_epoch": None, "reason": "no_such_process"}
    except PermissionError:
        return {"alive": None, "start_epoch": _proc_start_epoch_posix(pid),
                "reason": "permission_denied"}
    except Exception as exc:
        return {"alive": None, "start_epoch": None,
                "reason": "probe_exception:%r" % (exc,)}
    start = _proc_start_epoch_posix(pid)
    return {"alive": True, "start_epoch": start,
            "reason": "ok" if start is not None else "start_time_unavailable"}


def pid_alive(pid):
    """Cross-platform liveness check; unknown/denied is not reported as alive."""
    return pid_probe(pid).get("alive") is True


def pid_identity_state(pid, start_epoch=None, tolerance=IDENTITY_TOLERANCE):
    """Classify a pid's identity: alive_match / alive_mismatch / dead / unknown.

    Identity-read failures (access denied, missing creation time) return
    "unknown" and are never silently interpreted as "dead".
    """
    probe = pid_probe(pid)
    alive = probe.get("alive")
    if alive is False:
        return "dead"
    if alive is None:
        return "unknown"
    if start_epoch is None:
        return "unknown"
    try:
        start_epoch = float(start_epoch)
    except Exception:
        return "unknown"
    cur = probe.get("start_epoch")
    if cur is None:
        cur = process_start_epoch(pid)
    if cur is None:
        return "unknown"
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
    """Capture descendants as a status-tagged record.

    status is one of SUCCESS / INCOMPLETE / UNAVAILABLE.  An empty list is
    only valid together with SUCCESS; callers must treat INCOMPLETE or
    UNAVAILABLE as "tree not confirmed".
    """
    ps = _psutil_mod()
    if ps is None:
        return {"status": TREE_ENUM_UNAVAILABLE, "descendants": [],
                "reason": "psutil_unavailable"}
    try:
        parent = ps.Process(int(pid))
    except ps.NoSuchProcess:
        return {"status": TREE_ENUM_SUCCESS, "descendants": [], "reason": "root_not_found"}
    except ps.AccessDenied:
        return {"status": TREE_ENUM_INCOMPLETE, "descendants": [],
                "reason": "access_denied_root"}
    except Exception as exc:
        return {"status": TREE_ENUM_INCOMPLETE, "descendants": [],
                "reason": "root_probe_error:%r" % (exc,)}
    try:
        children = parent.children(recursive=True)
    except ps.AccessDenied:
        return {"status": TREE_ENUM_INCOMPLETE, "descendants": [],
                "reason": "access_denied_children"}
    except Exception as exc:
        return {"status": TREE_ENUM_INCOMPLETE, "descendants": [],
                "reason": "children_error:%r" % (exc,)}
    out = []
    for ch in children:
        try:
            cpid = int(ch.pid)
        except Exception:
            return {"status": TREE_ENUM_INCOMPLETE, "descendants": out,
                    "reason": "child_pid_error"}
        cstart = process_start_epoch(cpid)
        if cstart is None:
            cprobe = pid_probe(cpid)
            if cprobe.get("alive") is False:
                continue  # child already exited; not a live member of the tree
            return {"status": TREE_ENUM_INCOMPLETE, "descendants": out,
                    "reason": "child_identity_unavailable"}
        out.append((cpid, cstart))
    return {"status": TREE_ENUM_SUCCESS, "descendants": out, "reason": ""}


def _group_alive(pgid, killpg_fn=None):
    """POSIX process-group probe: True alive, False ESRCH gone, None unknown/EPERM."""
    fn = killpg_fn or getattr(os, "killpg", None)
    if fn is None:
        return None
    try:
        fn(int(pgid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return None
    except OSError as exc:
        if exc.errno == errno.ESRCH:
            return False
        if exc.errno == errno.EPERM:
            return None
        return None
    except Exception:
        return None


def _tree_alive(root_pid, root_start, capture, pgid=None, group_probe=None):
    """True if root or tree cannot be confirmed dead (fail-closed)."""
    root_state = pid_identity_state(root_pid, root_start)
    if root_state in ("alive_match", "unknown"):
        return True
    cap = capture if isinstance(capture, dict) else {
        "status": TREE_ENUM_UNAVAILABLE, "descendants": [], "reason": "no_capture"}
    if cap.get("status") != TREE_ENUM_SUCCESS:
        return True  # cannot confirm the tree -> fail closed
    for cpid, cstart in (cap.get("descendants") or []):
        st = pid_identity_state(cpid, cstart)
        if st in ("alive_match", "unknown"):
            return True
    if group_probe is not None:
        ga = group_probe(pgid or root_pid)
        if ga is not False:
            return True
    elif os.name != "nt":
        ga = _group_alive(pgid or root_pid)
        if ga is not False:
            return True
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

    @staticmethod
    def _fsync_dir(path):
        if os.name == "nt":
            # Windows has no portable directory fsync; os.replace is atomic on NTFS.
            return
        try:
            fd = os.open(str(path), os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        except Exception:
            pass

    def _write_fact(self, rec):
        """Atomically persist a fact file; raise FactWriteError on any failure."""
        p = self.facts_dir / ("%s.handle.json" % rec.get("experiment_id"))
        tmp = p.with_name("%s.tmp.%s" % (p.name, uuid.uuid4().hex[:8]))
        data = json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        try:
            self.facts_dir.mkdir(parents=True, exist_ok=True)
            with open(str(tmp), "w", encoding="utf-8") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(str(tmp), str(p))
            self._fsync_dir(self.facts_dir)
        except Exception as exc:
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception:
                pass
            raise FactWriteError("fact write failed for %s: %r" % (
                rec.get("experiment_id"), exc)) from exc

    def _safe_kill_tree(self, pid, start_epoch, force=False):
        """Re-verify root identity immediately before sending a signal."""
        if start_epoch is None:
            return False
        if pid_identity_state(pid, start_epoch) != "alive_match":
            return False
        self._kill_tree(pid, force=force)
        return True

    def _abort_unpersisted_spawn(self, proc, start_epoch):
        """Controlled termination after PROCESS_STARTED fact write failure."""
        pid = proc.pid
        if proc.poll() is not None:
            return True
        if start_epoch is None:
            start_epoch = process_start_epoch(pid)
        if start_epoch is None:
            return False  # identity unavailable -> do not kill blindly
        st = pid_identity_state(pid, start_epoch)
        if st in ("dead", "alive_mismatch"):
            return True
        if st != "alive_match":
            return False
        capture = _capture_descendants(pid)
        self._safe_kill_tree(pid, start_epoch, force=False)
        deadline = time.time() + 2.0
        while time.time() < deadline:
            if not _tree_alive(pid, start_epoch, capture, pgid=pid):
                return True
            time.sleep(0.1)
        self._safe_kill_tree(pid, start_epoch, force=True)
        time.sleep(0.2)
        return not _tree_alive(pid, start_epoch, capture, pgid=pid)

    def start(self, spec):
        """Spawn one experiment subprocess; returns a handle record.

        SPAWNING fact must persist BEFORE Popen.  PROCESS_STARTED fact failure
        triggers controlled termination (or fail-closed error carrying pid +
        identity) instead of pretending the handle is reliable.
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
        try:
            self._write_fact(fact)
        except FactWriteError as exc:
            raise FactWriteError("SPAWNING fact write failed: %s" % exc,
                                 phase="spawning") from exc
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
            try:
                self._write_fact(rec)
            except FactWriteError as exc:
                dead = self._abort_unpersisted_spawn(proc, start_epoch)
                if dead:
                    self._procs.pop(eid, None)
                    self._pids.pop(eid, None)
                    self._starts.pop(eid, None)
                raise FactWriteError(
                    "PROCESS_STARTED fact write failed: %s" % exc,
                    pid=proc.pid, process_start_epoch=start_epoch,
                    confirmed_dead=dead, phase="process_started") from exc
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
        sufficient because PIDs can be reused.  Unknown identity is rejected.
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
        try:
            self._write_fact(rec)
        except FactWriteError as exc:
            with self._lock:
                self._pids.pop(eid, None)
                self._starts.pop(eid, None)
            return {"ok": False, "reason": "fact_write_failed:%s" % str(exc)[:120]}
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
            if st == "dead":
                break
            if st == "alive_mismatch":
                reused = True
                break
            # alive_match or unknown: keep watching; never treat identity read
            # failure as process death.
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
        if proc is not None and proc.poll() is not None:
            return False
        if pid:
            if start is None:
                return proc is not None and proc.poll() is None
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

        Root identity (pid + creation time) is verified before any signal is
        sent, even when this supervisor still holds the Popen object.  Popen
        poll() is only used to skip signalling an already-exited own child; it
        never substitutes for OS identity verification when killing.
        A PID whose creation time mismatches is treated as a reused unrelated
        process and is never killed.  Unknown identity, access denied, or any
        non-SUCCESS tree enumeration fails closed (False).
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
        if proc is not None and proc.poll() is not None:
            # Our own child already exited; no signal will be sent to this PID.
            # Still require a SUCCESS tree enumeration with no live descendants
            # before reporting cancel success (fail-closed otherwise).
            cap = _capture_descendants(pid)
            if cap.get("status") != TREE_ENUM_SUCCESS:
                return False
            for cpid, cstart in (cap.get("descendants") or []):
                if pid_identity_state(cpid, cstart) in ("alive_match", "unknown"):
                    return False
            self._cancelled.add(experiment_id)
            return True
        if start is None:
            return False  # identity unverifiable -> never kill blindly
        st = pid_identity_state(pid, start)
        if st != "alive_match":
            if proc is not None:
                # Own Popen child still alive (poll None) but OS identity does not
                # match -> cannot safely signal; fail closed without killing.
                return False
            if st in ("dead", "alive_mismatch"):
                # Original process is gone (dead, or PID now belongs to another process).
                self._cancelled.add(experiment_id)
                return True
            return False
        capture = _capture_descendants(pid)
        self._safe_kill_tree(pid, start, force=False)
        deadline = time.time() + float(grace)
        while time.time() < deadline:
            if not _tree_alive(pid, start, capture, pgid=pid):
                self._cancelled.add(experiment_id)
                return True
            time.sleep(0.1)
        self._safe_kill_tree(pid, start, force=True)
        time.sleep(0.2)
        ok = not _tree_alive(pid, start, capture, pgid=pid)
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
