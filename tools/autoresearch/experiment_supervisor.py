#!/usr/bin/env python3
"""Async Experiment Supervisor for H6 Autoresearch (Stage 1C-R3).

Single-writer contract: the Controller main thread remains the sole writer of
authoritative lifecycle state, event logs, research memory and Gate decisions.
This supervisor only:

  * spawns formal experiment subprocesses inside OS containment (Windows Job
    Object with kill-on-job-close, POSIX independent session/process group);
  * waits for the whole process tree in background daemon threads;
  * reports exit facts through an in-memory queue polled by the main loop;
  * persists fact files with a strict fail-closed durability protocol;
  * verifies process identity and containment state before cancellation.

It never writes authoritative Controller state files or Gate decisions.
"""
from __future__ import annotations

import ctypes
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

try:
    import containment as CT
except Exception:  # pragma: no cover
    from . import containment as CT

ContainmentError = CT.ContainmentError

NO_WINDOW = 0x08000000 if os.name == "nt" else 0
CREATE_NEW_PROCESS_GROUP = 0x00000200 if os.name == "nt" else 0
IDENTITY_TOLERANCE = 0.01

TREE_ENUM_SUCCESS = "SUCCESS"
TREE_ENUM_INCOMPLETE = "INCOMPLETE"
TREE_ENUM_UNAVAILABLE = "UNAVAILABLE"

_WIN_K32 = None
_WIN_K32_LOCK = threading.Lock()
_MOVE_K32 = None
_MOVE_K32_LOCK = threading.Lock()


class FactWriteError(RuntimeError):
    """Raised when an experiment fact file cannot be durably persisted."""

    def __init__(self, message, pid=None, process_start_epoch=None,
                 confirmed_dead=False, phase="fact", containment=None):
        super().__init__(message)
        self.pid = pid
        self.process_start_epoch = process_start_epoch
        self.confirmed_dead = bool(confirmed_dead)
        self.phase = phase
        self.containment = containment
        self.cleanup_error = None


class KillResult:
    """Structured termination outcome: request, signal and death are separate."""

    def __init__(self, confirmed_dead=False, requested=False, request_ok=None,
                 request_error=None, signal_sent=False, method="",
                 reason="", unknown=False, identity_state=None, attempts=0,
                 request_detail=None):
        self.confirmed_dead = bool(confirmed_dead)
        self.requested = bool(requested)
        self.request_ok = request_ok
        self.request_error = request_error
        self.signal_sent = bool(signal_sent)
        self.method = method
        self.reason = reason
        self.unknown = bool(unknown)
        self.identity_state = identity_state
        self.attempts = int(attempts)
        self.request_detail = request_detail

    def __bool__(self):
        return self.confirmed_dead

    def to_dict(self):
        return {
            "confirmed_dead": self.confirmed_dead, "requested": self.requested,
            "request_ok": self.request_ok, "request_error": self.request_error,
            "signal_sent": self.signal_sent, "method": self.method,
            "reason": self.reason, "unknown": self.unknown,
            "identity_state": self.identity_state, "attempts": self.attempts,
            "request_detail": self.request_detail,
        }


def _utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _win_kernel32():
    """Return kernel32 with explicit 64-bit-safe argtypes/restype for process APIs."""
    global _WIN_K32
    if _WIN_K32 is not None:
        return _WIN_K32
    with _WIN_K32_LOCK:
        if _WIN_K32 is not None:
            return _WIN_K32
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


def _win_movefile_write_through():
    global _MOVE_K32
    if _MOVE_K32 is not None:
        return _MOVE_K32
    with _MOVE_K32_LOCK:
        if _MOVE_K32 is not None:
            return _MOVE_K32
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
        k32.MoveFileExW.restype = wintypes.BOOL
        _MOVE_K32 = k32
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
        k32 = _win_kernel32()
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        from ctypes import wintypes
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
    """Probe a PID with explicit liveness semantics (alive None = unknown)."""
    try:
        pid = int(pid)
    except Exception:
        return {"alive": False, "start_epoch": None, "reason": "invalid_pid"}
    if pid <= 0:
        return {"alive": False, "start_epoch": None, "reason": "invalid_pid"}
    if os.name == "nt":
        try:
            from ctypes import wintypes
            k32 = _win_kernel32()
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            h = k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not h:
                err = ctypes.get_last_error()
                if err == 87:
                    return {"alive": False, "start_epoch": None, "reason": "no_such_process"}
                if err == 5:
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
    return pid_probe(pid).get("alive") is True


def pid_identity_state(pid, start_epoch=None, tolerance=IDENTITY_TOLERANCE):
    """alive_match / alive_mismatch / dead / unknown (unknown never means dead)."""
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
    """Capture descendants with explicit SUCCESS / INCOMPLETE / UNAVAILABLE status."""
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
                continue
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
    """Fallback tree liveness (when OS containment is absent): fail-closed."""
    root_state = pid_identity_state(root_pid, root_start)
    if root_state in ("alive_match", "unknown"):
        return True
    cap = capture if isinstance(capture, dict) else {
        "status": TREE_ENUM_UNAVAILABLE, "descendants": [], "reason": "no_capture"}
    if cap.get("status") != TREE_ENUM_SUCCESS:
        return True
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


# ---------------------------------------------------------------------------
# Fact durability helpers (strict, fail-closed)
# ---------------------------------------------------------------------------
def _durable_replace(tmp, target):
    """Atomic replace with write-through on Windows; os.replace on POSIX."""
    if os.name == "nt":
        k32 = _win_movefile_write_through()
        ok = k32.MoveFileExW(str(tmp), str(target), 0x1 | 0x8)
        if not ok:
            err = ctypes.get_last_error()
            raise OSError("MoveFileExW failed err=%s" % err)
        return "MoveFileExW(REPLACE_EXISTING|WRITE_THROUGH)"
    os.replace(str(tmp), str(target))
    return "posix_os_replace"


def _fsync_dir_posix(path, open_fn=None, fsync_fn=None, close_fn=None):
    """Strict POSIX directory fsync; open/fsync/close failures raise."""
    of = open_fn or os.open
    ff = fsync_fn or os.fsync
    cf = close_fn or os.close
    fd = None
    try:
        fd = of(str(path), os.O_RDONLY)
    except Exception as exc:
        raise OSError("dir open failed: %r" % (exc,)) from exc
    sync_err = None
    try:
        ff(fd)
    except Exception as exc:
        sync_err = exc
    close_err = None
    if fd is not None:
        try:
            cf(fd)
        except Exception as exc:
            close_err = exc
    if sync_err is not None:
        raise OSError("dir fsync failed: %r" % (sync_err,)) from sync_err
    if close_err is not None:
        raise OSError("dir close failed: %r" % (close_err,)) from close_err
    return True


def _sync_parent_dir(path, platform_name=None):
    """Synchronise directory entry semantics explicitly.

    Windows: directory flush via FlushFileBuffers is not supported (verified on
    Windows 11: err=5); durability uses MoveFileExW WRITE_THROUGH in
    _durable_replace, and does NOT claim full POSIX-style dir fsync.
    POSIX: strict directory fsync; failures propagate.
    """
    plat = platform_name or ("windows" if os.name == "nt" else "posix")
    if plat == "windows":
        return {"dir_fsync": "not_supported_windows", "full_dir_fsync": False,
                "replace_semantics": "MoveFileExW_WRITE_THROUGH"}
    _fsync_dir_posix(path)
    return {"dir_fsync": "fsync_directory", "full_dir_fsync": True,
            "replace_semantics": "posix_os_replace"}


class NullGpuScheduler:
    """Stage 1 placeholder resource scheduler (GPU leases land in Phase 3)."""

    def request(self, lane_id=None, candidate_id=None, stage=None, experiment_id=None, **kw):
        return {"granted": True, "lease_id": None, "resource": "local-unmanaged",
                "state": "RESOURCE_GRANTED", "detail": "stage1_null_gpu_scheduler"}

    def release(self, experiment_id=None, reason=""):
        return {"ok": True, "state": "RELEASED", "reason": reason}

    def check_disk_headroom(self, min_free_gb=None):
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
        self._cont_ids = {}
        self._job_handles = {}
        self.last_fact_durability = None

    def _write_fact(self, rec):
        """Atomically persist a fact file; raise FactWriteError on any failure."""
        p = self.facts_dir / ("%s.handle.json" % rec.get("experiment_id"))
        tmp = p.with_name("%s.tmp.%s" % (p.name, uuid.uuid4().hex[:8]))
        out = dict(rec)
        out["fact_durability"] = (
            {"file_fsync": True, "replace": "MoveFileExW_WRITE_THROUGH",
             "dir_fsync": "not_supported_windows", "full_posix_dir_fsync": False}
            if os.name == "nt" else
            {"file_fsync": True, "replace": "posix_os_replace",
             "dir_fsync": "fsync_directory", "full_posix_dir_fsync": True})
        data = json.dumps(out, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
        try:
            self.facts_dir.mkdir(parents=True, exist_ok=True)
            with open(str(tmp), "w", encoding="utf-8") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            replace_mode = _durable_replace(tmp, p)
            dir_info = _sync_parent_dir(self.facts_dir)
            self.last_fact_durability = dict(dir_info, replace_mode=replace_mode)
        except Exception as exc:
            cleanup_err = None
            try:
                if tmp.exists():
                    tmp.unlink()
            except Exception as ce:
                cleanup_err = repr(ce)
            err = FactWriteError("fact write failed for %s: %r" % (
                rec.get("experiment_id"), exc))
            err.cleanup_error = cleanup_err
            if cleanup_err:
                err.args = (err.args[0] + " (temp cleanup failed: %s)" % cleanup_err,)
            raise err from exc

    def containment_state(self, experiment_id, containment=None):
        cont = containment if containment is not None else self._cont_ids.get(experiment_id)
        if not cont:
            return None
        return CT.query_containment_state(cont, job_handle_cache=self._job_handles,
                                          job_name_key=cont.get("job_name"))

    def _tree_dead_status(self, eid, containment, root_pid, root_start, capture=None):
        """True (confirmed dead), False (alive), None (unknown/fail-closed)."""
        cs = self.containment_state(eid, containment) if containment else None
        if cs is not None:
            st = cs.get("state")
            if st in ("EMPTY", "GONE"):
                root_st = pid_identity_state(root_pid, root_start) if root_pid else "dead"
                if root_st in ("alive_match", "unknown"):
                    return False if root_st == "alive_match" else None
                return True
            if st == "ALIVE":
                return False
            return None
        cap = capture if capture is not None else _capture_descendants(root_pid)
        if not isinstance(cap, dict) or cap.get("status") != TREE_ENUM_SUCCESS:
            return None
        if _tree_alive(root_pid, root_start, cap, pgid=root_pid):
            return False
        return True

    def reconcile_process_state(self, rec):
        """Pure decision for recovery: attach / dead / quarantine (+ reason)."""
        cont = rec.get("containment")
        pid = rec.get("pid")
        start = rec.get("process_start_epoch")
        eid = rec.get("experiment_id")
        if cont:
            cs = self.containment_state(eid, cont) or {}
            st = cs.get("state")
            if st == "ALIVE":
                return {"action": "attach", "reason": "containment_alive",
                        "containment_state": cs}
            if st == "UNKNOWN":
                return {"action": "quarantine", "reason": "containment_unknown",
                        "containment_state": cs}
            root_st = pid_identity_state(pid, start) if pid else "dead"
            if root_st in ("alive_match", "unknown"):
                return {"action": "quarantine",
                        "reason": "containment_empty_but_root_%s" % root_st,
                        "containment_state": cs}
            return {"action": "dead", "reason": "containment_empty_or_gone",
                    "containment_state": cs}
        if not pid:
            if rec.get("state") == "PROCESS_LOST":
                return {"action": "dead", "reason": "spawn_failed_before_process"}
            return {"action": "quarantine", "reason": "missing_pid_and_containment"}
        st = pid_identity_state(pid, start)
        if st == "alive_match":
            return {"action": "attach", "reason": "identity_alive"}
        if st == "unknown":
            return {"action": "quarantine", "reason": "process_identity_unverifiable"}
        if st == "alive_mismatch":
            return {"action": "dead", "reason": "pid_reused"}
        return {"action": "dead", "reason": "process_dead"}

    def _terminate_via_containment(self, containment, force=False):
        return CT.terminate_containment(containment, force=force,
                                        job_handle_cache=self._job_handles)

    def _abort_unpersisted_spawn(self, eid, proc, start_epoch, containment=None):
        """Terminate an unpersisted process; True only when whole tree is dead."""
        pid = proc.pid
        if start_epoch is None and proc.poll() is None:
            start_epoch = process_start_epoch(pid)
        capture = _capture_descendants(pid)
        for attempt in range(2):
            status = self._tree_dead_status(eid, containment, pid, start_epoch,
                                           capture=capture)
            if status is True:
                return True
            if containment:
                self._terminate_via_containment(containment, force=(attempt != 0))
            elif start_epoch is not None and pid_identity_state(pid, start_epoch) == "alive_match":
                self._kill_tree(pid, force=(attempt != 0))
            else:
                return False
            deadline = time.time() + 2.0
            while time.time() < deadline:
                status = self._tree_dead_status(eid, containment, pid, start_epoch,
                                               capture=capture)
                if status is True:
                    return True
                if status is None:
                    break
                time.sleep(0.1)
        return self._tree_dead_status(eid, containment, pid, start_epoch,
                                      capture=capture) is True

    def _kill_tree(self, pid, force=False):
        """Structured termination request result (not proof of death)."""
        if os.name == "nt":
            try:
                p = subprocess.run(["taskkill", "/F", "/T", "/PID", str(int(pid))],
                                   stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, timeout=10,
                                   creationflags=NO_WINDOW)
                rc = int(p.returncode)
                out = (p.stdout or b"").decode("utf-8", errors="replace")[-300:]
                err = (p.stderr or b"").decode("utf-8", errors="replace")[-300:]
                return {"requested": True, "request_ok": rc == 0, "signal_sent": rc == 0,
                        "method": "taskkill_tree", "rc": rc, "force": True,
                        "stdout": out, "error": None if rc == 0 else (err or out or "rc=%s" % rc)}
            except Exception as exc:
                return {"requested": True, "request_ok": False, "signal_sent": False,
                        "method": "taskkill_tree", "error": repr(exc)}
        sig = signal.SIGKILL if force else signal.SIGTERM
        try:
            os.killpg(int(pid), sig)
            return {"requested": True, "request_ok": True, "signal_sent": True,
                    "method": "posix_killpg", "signal": int(sig), "error": None}
        except ProcessLookupError:
            return {"requested": True, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "already_gone": True, "error": "esrch"}
        except Exception as exc:
            return {"requested": True, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "error": repr(exc)}

    def _safe_kill_tree(self, pid, start_epoch, force=False):
        if start_epoch is None:
            return {"requested": False, "request_ok": False, "signal_sent": False,
                    "method": "none", "identity_state": "unknown",
                    "error": "missing_process_start_epoch"}
        st = pid_identity_state(pid, start_epoch)
        if st != "alive_match":
            return {"requested": False, "request_ok": False, "signal_sent": False,
                    "method": "none", "identity_state": st,
                    "error": "identity_state_%s" % st}
        res = self._kill_tree(pid, force=force)
        res["identity_state"] = st
        return res

    def _new_job_name(self, eid):
        safe = "".join(c if (c.isalnum() or c == "_") else "_" for c in str(eid))[:80]
        return "Local\\H6Exp_%s_%s" % (safe, uuid.uuid4().hex[:8])

    def start(self, spec):
        """Spawn one contained experiment subprocess; fail-closed on fact/job error."""
        eid = spec["experiment_id"]
        log_path = pathlib.Path(spec["log_path"])
        log_path.parent.mkdir(parents=True, exist_ok=True)
        cwd = str(spec.get("cwd") or self.repo)
        intent = dict(spec.get("intent") or {})
        cont_obj = None
        if os.name == "nt":
            try:
                cont_obj = CT.WindowsJobContainment.create(self._new_job_name(eid))
            except Exception as exc:
                raise ContainmentError("job create failed: %r" % (exc,)) from exc
            cont_desc = cont_obj.identity()
        else:
            cont_desc = {"type": "posix_session", "pgid": None, "sid": None}
        fact = {
            "experiment_id": eid, "state": "SPAWNING",
            "pid": None, "pgid": None, "process_start_epoch": None,
            "containment": cont_desc,
            "started_utc": _utc(), "cmd": spec.get("cmd"), "log_path": str(log_path),
        }
        for k, v in intent.items():
            if k not in ("pid", "pgid", "process_start_epoch", "state", "containment"):
                fact.setdefault(k, v)
        fact["containment"] = cont_desc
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
            if cont_obj is not None:
                cont_obj.close()
            raise FactWriteError("SPAWNING fact write failed: %s" % exc,
                                 phase="spawning") from exc
        lf = open(str(log_path), "a", encoding="utf-8")
        lf.write("\n=== %s experiment %s start ===\n" % (_utc(), eid))
        lf.write("CMD: %s\n" % json.dumps(spec.get("cmd"), ensure_ascii=False))
        lf.flush()
        try:
            env = dict(os.environ)
            env.update(spec.get("env") or {})
            env.setdefault("PYTHONIOENCODING", "utf-8")
            proc = subprocess.Popen(
                spec["cmd"], cwd=cwd, stdin=subprocess.DEVNULL, stdout=lf,
                stderr=subprocess.STDOUT, env=env,
                creationflags=(NO_WINDOW | CREATE_NEW_PROCESS_GROUP) if os.name == "nt" else 0,
                start_new_session=(os.name != "nt"))
        except Exception as exc:
            if cont_obj is not None:
                cont_obj.close()
            raise ContainmentError("Popen failed after SPAWNING fact: %r" % (exc,)) from exc
        finally:
            try:
                lf.close()
            except Exception:
                pass
        started = time.time()
        start_epoch = process_start_epoch(proc.pid)
        if cont_obj is not None:
            try:
                cont_obj.assign(proc._handle)
            except Exception as exc:
                try:
                    proc.kill()
                except Exception:
                    pass
                try:
                    proc.wait(timeout=3)
                    dead = True
                except Exception:
                    dead = (proc.poll() is not None)
                cont_obj.close()
                raise ContainmentError("job assign failed: %r" % (exc,), pid=proc.pid,
                                       process_start_epoch=start_epoch,
                                       confirmed_dead=dead) from exc
        else:
            cont_desc = {"type": "posix_session", "pgid": proc.pid, "sid": proc.pid}
        with self._lock:
            self._cont_ids[eid] = cont_desc
            if cont_obj is not None:
                self._job_handles[cont_desc["job_name"]] = cont_obj
            self._procs[eid] = proc
            self._pids[eid] = proc.pid
            if start_epoch is not None:
                self._starts[eid] = start_epoch
        rec = dict(fact)
        rec.update({"pid": proc.pid, "pgid": proc.pid,
                    "process_start_epoch": start_epoch,
                    "containment": cont_desc,
                    "started_epoch": started, "started_utc": _utc(),
                    "state": "PROCESS_STARTED"})
        try:
            self._write_fact(rec)
        except FactWriteError as exc:
            dead = self._abort_unpersisted_spawn(eid, proc, start_epoch, containment=cont_desc)
            if dead:
                self._procs.pop(eid, None)
                self._pids.pop(eid, None)
                self._starts.pop(eid, None)
            raise FactWriteError(
                "PROCESS_STARTED fact write failed: %s" % exc,
                pid=proc.pid, process_start_epoch=start_epoch,
                confirmed_dead=dead, phase="process_started",
                containment=cont_desc) from exc
        th = threading.Thread(target=self._watch_contained, args=(eid, proc, cont_desc), daemon=True,
                              name="h6-exp-watch-%s" % eid[:18])
        self._watchers[eid] = th
        th.start()
        return rec

    def _watch_contained(self, eid, proc, cont_desc):
        try:
            rc = proc.wait()
        except Exception:
            rc = -999
        unknown_streak = 0
        while True:
            status = self._tree_dead_status(eid, cont_desc, proc.pid,
                                           self._starts.get(eid))
            if status is True:
                break
            if status is None:
                unknown_streak += 1
                if unknown_streak >= 3:
                    self._events.put({"event": "exited", "experiment_id": eid, "rc": rc,
                                      "finished_epoch": time.time(), "pid_gone": False,
                                      "containment_unknown": True,
                                      "cancelled": eid in self._cancelled})
                    return
            else:
                unknown_streak = 0
            time.sleep(0.2)
        self._events.put({"event": "exited", "experiment_id": eid, "rc": rc,
                          "finished_epoch": time.time(), "pid_gone": True,
                          "cancelled": eid in self._cancelled})

    def attach(self, handle):
        """Re-attach to containment (or identity-verified process) after restart."""
        eid = handle.get("experiment_id")
        pid = int(handle.get("pid") or 0)
        start_epoch = handle.get("process_start_epoch")
        cont = handle.get("containment")
        if not eid:
            return {"ok": False, "reason": "missing experiment_id"}
        with self._lock:
            _owned_proc = self._procs.get(eid)
            _owned_th = self._watchers.get(eid)
            _owned_pid = self._pids.get(eid)
            _owned_start = self._starts.get(eid)
            _owned_cont = self._cont_ids.get(eid)
        if _owned_proc is not None and _owned_th is not None and _owned_th.is_alive():
            # Already spawned and watched by THIS supervisor instance: do not spawn a
            # second PID-poll watcher that would race with the Popen wait() watcher.
            return {"ok": True, "experiment_id": eid, "pid": _owned_pid or (_owned_proc and _owned_proc.pid),
                    "process_start_epoch": _owned_start, "containment": _owned_cont or cont,
                    "already_monitored": True}
        if cont:
            cs = self.containment_state(eid, cont) or {}
            if cs.get("state") == "UNKNOWN":
                return {"ok": False, "reason": "containment_unknown"}
            if cs.get("state") in ("EMPTY", "GONE"):
                return {"ok": False, "reason": "containment_empty_or_gone"}
            with self._lock:
                self._cont_ids[eid] = cont
                if pid:
                    self._pids[eid] = pid
                    if start_epoch is not None:
                        self._starts[eid] = float(start_epoch)
            rec = dict(handle)
            rec["state"] = "RUNNING"
            rec["attached_utc"] = _utc()
            try:
                self._write_fact(rec)
            except FactWriteError as exc:
                return {"ok": False, "reason": "fact_write_failed:%s" % str(exc)[:120]}
            th = threading.Thread(target=self._watch_attached_containment,
                                  args=(eid, pid, start_epoch, cont), daemon=True,
                                  name="h6-exp-attach-%s" % eid[:18])
            self._watchers[eid] = th
            th.start()
            return {"ok": True, "experiment_id": eid, "pid": pid,
                    "process_start_epoch": start_epoch, "containment": cont}
        if not pid:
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
        th = threading.Thread(target=self._watch_attached_containment,
                              args=(eid, pid, float(start_epoch), None), daemon=True,
                              name="h6-exp-attach-%s" % eid[:18])
        self._watchers[eid] = th
        th.start()
        return {"ok": True, "experiment_id": eid, "pid": pid,
                "process_start_epoch": float(start_epoch)}

    def _watch_attached_containment(self, eid, pid, start_epoch, cont):
        unknown_streak = 0
        reused = False
        while True:
            if pid:
                rst = pid_identity_state(pid, start_epoch)
                if rst == "alive_mismatch":
                    reused = True
            status = self._tree_dead_status(eid, cont, pid, start_epoch)
            if status is True:
                break
            if status is None:
                unknown_streak += 1
                if unknown_streak >= 3:
                    self._events.put({"event": "exited", "experiment_id": eid, "rc": None,
                                      "finished_epoch": time.time(), "pid_gone": False,
                                      "attached": True, "containment_unknown": True,
                                      "cancelled": eid in self._cancelled})
                    return
            else:
                unknown_streak = 0
            time.sleep(0.3)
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
        cont = self._cont_ids.get(experiment_id)
        if cont:
            return self._tree_dead_status(experiment_id, cont, pid, start) is False
        if proc is not None and proc.poll() is not None:
            return False
        if pid:
            if start is None:
                return proc is not None and proc.poll() is None
            return pid_identity_state(pid, start) == "alive_match"
        return False

    def cancel(self, experiment_id, grace=3.0, expected_start_epoch=None,
               containment=None):
        """Terminate an experiment; returns KillResult (truthy iff confirmed dead)."""
        with self._lock:
            proc = self._procs.get(experiment_id)
            pid = self._pids.get(experiment_id)
            stored_start = self._starts.get(experiment_id)
            cont = containment or self._cont_ids.get(experiment_id)
        pid = pid or (proc.pid if proc is not None else None)
        if expected_start_epoch is not None:
            start = expected_start_epoch
        elif stored_start is not None:
            start = stored_start
        else:
            start = None
        if not pid and not cont:
            return KillResult(confirmed_dead=False, reason="no_pid_or_containment")
        if cont:
            return self._cancel_contained(experiment_id, cont, pid, start, grace)
        if not pid:
            return KillResult(confirmed_dead=False, reason="missing_pid_no_containment")
        if proc is not None and proc.poll() is not None:
            status = self._tree_dead_status(experiment_id, None, pid, start)
            return KillResult(confirmed_dead=(status is True), method="own_popen_exited",
                              reason="own_child_exited" if status is True else "tree_unconfirmed",
                              unknown=(status is None))
        if start is None:
            return KillResult(confirmed_dead=False, identity_state="unknown",
                              reason="identity_unverifiable_no_signal")
        st = pid_identity_state(pid, start)
        if st != "alive_match":
            if proc is not None and proc.poll() is None:
                return KillResult(confirmed_dead=False, identity_state=st,
                                  reason="own_popen_identity_%s_no_signal" % st)
            if st in ("dead", "alive_mismatch"):
                status = self._tree_dead_status(experiment_id, None, pid, start)
                return KillResult(confirmed_dead=(status is True), identity_state=st,
                                  reason="process_gone_identity_%s" % st,
                                  unknown=(status is None))
            return KillResult(confirmed_dead=False, identity_state=st,
                              reason="identity_unknown", unknown=True)
        capture = _capture_descendants(pid)
        details = []
        attempts = 0
        for force in (False, True):
            attempts += 1
            r = self._safe_kill_tree(pid, start, force=force)
            details.append(r)
            deadline = time.time() + float(grace)
            while time.time() < deadline:
                ds = self._tree_dead_status(experiment_id, None, pid, start, capture=capture)
                if ds is True:
                    return KillResult(confirmed_dead=True, requested=True,
                                      request_ok=r.get("request_ok"),
                                      request_error=r.get("error"),
                                      signal_sent=r.get("signal_sent", False),
                                      method="taskkill_or_killpg", attempts=attempts,
                                      identity_state=st, request_detail=details)
                time.sleep(0.1)
        ds = self._tree_dead_status(experiment_id, None, pid, start, capture=capture)
        last = details[-1] if details else {}
        return KillResult(confirmed_dead=(ds is True), requested=True,
                          request_ok=last.get("request_ok"),
                          request_error=last.get("error"),
                          signal_sent=last.get("signal_sent", False),
                          method="taskkill_or_killpg", attempts=attempts,
                          unknown=(ds is None), identity_state=st,
                          reason="confirmed_dead" if ds is True else "kill_unconfirmed",
                          request_detail=details)

    def _cancel_contained(self, eid, cont, pid, start, grace):
        details = []
        attempts = 0
        cs0 = self.containment_state(eid, cont) or {}
        if cs0.get("state") == "UNKNOWN":
            return KillResult(confirmed_dead=False, unknown=True,
                              reason="containment_unknown_no_signal",
                              request_detail=[cs0])
        ds0 = self._tree_dead_status(eid, cont, pid, start)
        if ds0 is True:
            return KillResult(confirmed_dead=True, reason="containment_already_dead",
                              request_detail=[cs0])
        if ds0 is None:
            return KillResult(confirmed_dead=False, unknown=True,
                              reason="containment_death_unknown", request_detail=[cs0])
        for force in (False, True):
            attempts += 1
            tr = self._terminate_via_containment(cont, force=force)
            details.append(tr)
            deadline = time.time() + float(grace)
            while time.time() < deadline:
                ds = self._tree_dead_status(eid, cont, pid, start)
                if ds is True:
                    return KillResult(
                        confirmed_dead=True, requested=tr.get("requested", False),
                        request_ok=tr.get("request_ok"), request_error=tr.get("error"),
                        signal_sent=tr.get("signal_sent", False),
                        method=tr.get("method", "containment"), attempts=attempts,
                        reason="confirmed_dead_via_containment", request_detail=details)
                time.sleep(0.1)
        ds = self._tree_dead_status(eid, cont, pid, start)
        last = details[-1] if details else {}
        return KillResult(
            confirmed_dead=(ds is True), requested=last.get("requested", False),
            request_ok=last.get("request_ok"), request_error=last.get("error"),
            signal_sent=last.get("signal_sent", False),
            method=last.get("method", "containment"), attempts=attempts,
            unknown=(ds is None),
            reason="confirmed_dead_via_containment" if ds is True else "containment_kill_unconfirmed",
            request_detail=details)

    def cancel_all(self, grace=3.0):
        with self._lock:
            ids = sorted(set(list(self._pids.keys()) + list(self._procs.keys()) +
                             list(self._cont_ids.keys())))
            starts = dict(self._starts)
            conts = dict(self._cont_ids)
        res = {}
        for eid in ids:
            res[eid] = bool(self.cancel(eid, grace=grace,
                                        expected_start_epoch=starts.get(eid),
                                        containment=conts.get(eid)))
        return res
