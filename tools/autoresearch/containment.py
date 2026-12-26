#!/usr/bin/env python3
"""OS-level process containment for H6 experiments (Stage 1C-R3).

Windows: named Job Objects with JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE.  Queries
and termination go through the Job Object, so a root PID exiting (or being
reused) never implies the whole experiment process tree is gone and never
targets an unrelated reused PID.

POSIX: independent session / process group (start_new_session=True).  Group
existence is verified with killpg(pgid, 0): only ESRCH means gone; EPERM and
all other errors mean UNKNOWN (fail-closed).

This module only manages containment handles; it never writes Controller
state or Gate state.
"""
from __future__ import annotations

import ctypes
import errno
import os
import threading
import time

IS_WINDOWS = (os.name == "nt")

if IS_WINDOWS:
    from ctypes import wintypes
else:
    wintypes = None


class ContainmentError(RuntimeError):
    def __init__(self, message, pid=None, process_start_epoch=None,
                 confirmed_dead=False, **info):
        super().__init__(message)
        self.pid = pid
        self.process_start_epoch = process_start_epoch
        self.confirmed_dead = bool(confirmed_dead)
        self.phase = info.get("phase", "containment")
        self.info = dict(info)


class JobNotFoundError(ContainmentError):
    pass


if IS_WINDOWS:
    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
    JobObjectBasicAccountingInformation = 1
    JobObjectExtendedLimitInformation = 9
    JOB_OBJECT_ASSIGN_PROCESS = 0x0001
    JOB_OBJECT_SET_ATTRIBUTES = 0x0002
    JOB_OBJECT_QUERY = 0x0004
    JOB_OBJECT_TERMINATE = 0x0008
    ERROR_FILE_NOT_FOUND = 2

    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", wintypes.LARGE_INTEGER),
            ("PerJobUserTimeLimit", wintypes.LARGE_INTEGER),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    class JOBOBJECT_BASIC_ACCOUNTING_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("TotalUserTime", wintypes.LARGE_INTEGER),
            ("TotalKernelTime", wintypes.LARGE_INTEGER),
            ("ThisPeriodTotalUserTime", wintypes.LARGE_INTEGER),
            ("ThisPeriodTotalKernelTime", wintypes.LARGE_INTEGER),
            ("TotalPageFaultCount", wintypes.DWORD),
            ("TotalProcesses", wintypes.DWORD),
            ("ActiveProcesses", wintypes.DWORD),
            ("TotalTerminatedProcesses", wintypes.DWORD),
        ]

    _K32 = None
    _K32_LOCK = threading.Lock()

    def _kernel32():
        global _K32
        if _K32 is not None:
            return _K32
        with _K32_LOCK:
            if _K32 is not None:
                return _K32
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
            k32.CreateJobObjectW.restype = wintypes.HANDLE
            k32.OpenJobObjectW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
            k32.OpenJobObjectW.restype = wintypes.HANDLE
            k32.SetInformationJobObject.argtypes = [
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            k32.SetInformationJobObject.restype = wintypes.BOOL
            k32.QueryInformationJobObject.argtypes = [
                wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
            k32.QueryInformationJobObject.restype = wintypes.BOOL
            k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
            k32.AssignProcessToJobObject.restype = wintypes.BOOL
            k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
            k32.TerminateJobObject.restype = wintypes.BOOL
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            k32.CloseHandle.restype = wintypes.BOOL
            _K32 = k32
            return k32


class WindowsJobContainment:
    """Handle wrapper around a named Windows Job Object."""

    def __init__(self, job_name, handle, owns_handle=True):
        self.job_name = str(job_name)
        self.handle = handle
        self.owns_handle = owns_handle
        self.closed = False
        self._lock = threading.RLock()

    @classmethod
    def create(cls, job_name, kill_on_close=True):
        if not IS_WINDOWS:
            raise ContainmentError("WindowsJobContainment only on Windows")
        k32 = _kernel32()
        h = k32.CreateJobObjectW(None, str(job_name))
        if not h:
            err = ctypes.get_last_error()
            raise ContainmentError("CreateJobObjectW failed err=%s" % err, error=err)
        cont = cls(job_name, h, owns_handle=True)
        if kill_on_close:
            info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
            info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            ok = k32.SetInformationJobObject(
                h, JobObjectExtendedLimitInformation, ctypes.byref(info),
                ctypes.sizeof(info))
            if not ok:
                err = ctypes.get_last_error()
                cont.close()
                raise ContainmentError("SetInformationJobObject(KILL_ON_JOB_CLOSE) failed err=%s" % err,
                                       error=err)
        return cont

    @classmethod
    def open_existing(cls, job_name, access=None):
        if not IS_WINDOWS:
            raise ContainmentError("WindowsJobContainment only on Windows")
        if access is None:
            access = JOB_OBJECT_QUERY | JOB_OBJECT_TERMINATE
        k32 = _kernel32()
        h = k32.OpenJobObjectW(access, False, str(job_name))
        if not h:
            err = ctypes.get_last_error()
            if err == ERROR_FILE_NOT_FOUND:
                raise JobNotFoundError("job not found: %s (err=2)" % job_name, error=err)
            raise ContainmentError("OpenJobObjectW failed err=%s" % err, error=err)
        return cls(job_name, h, owns_handle=True)

    def assign(self, process_handle):
        with self._lock:
            if self.closed or not self.handle:
                raise ContainmentError("job handle closed")
            k32 = _kernel32()
            ok = k32.AssignProcessToJobObject(self.handle, int(process_handle))
            if not ok:
                err = ctypes.get_last_error()
                raise ContainmentError("AssignProcessToJobObject failed err=%s" % err, error=err)
        return True

    def is_process_in_job(self, process_handle):
        with self._lock:
            if self.closed or not self.handle:
                return None
            k32 = _kernel32()
            if not hasattr(k32, "IsProcessInJob"):
                return None
            k32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
            k32.IsProcessInJob.restype = wintypes.BOOL
            flag = wintypes.BOOL(False)
            ok = k32.IsProcessInJob(int(process_handle), self.handle, ctypes.byref(flag))
            if not ok:
                return None
            return bool(flag.value)

    def query_state(self):
        """Return {'state': ALIVE|EMPTY|UNKNOWN, 'active_processes': int|None, ...}."""
        with self._lock:
            if self.closed or not self.handle:
                return {"state": "UNKNOWN", "active_processes": None, "reason": "handle_closed"}
            k32 = _kernel32()
            info = JOBOBJECT_BASIC_ACCOUNTING_INFORMATION()
            ok = k32.QueryInformationJobObject(
                self.handle, JobObjectBasicAccountingInformation, ctypes.byref(info),
                ctypes.sizeof(info), None)
            if not ok:
                err = ctypes.get_last_error()
                return {"state": "UNKNOWN", "active_processes": None,
                        "reason": "query_error_%s" % err}
            active = int(info.ActiveProcesses)
            return {"state": ("ALIVE" if active > 0 else "EMPTY"),
                    "active_processes": active, "reason": "ok"}

    def terminate(self, exit_code=1):
        """Structured terminate request result (not proof of death)."""
        with self._lock:
            if self.closed or not self.handle:
                return {"requested": False, "request_ok": False, "signal_sent": False,
                        "method": "windows_job", "reason": "handle_closed",
                        "error": "job handle closed"}
            k32 = _kernel32()
            ok = k32.TerminateJobObject(self.handle, int(exit_code))
            err = ctypes.get_last_error() if not ok else None
            return {"requested": True, "request_ok": bool(ok), "signal_sent": bool(ok),
                    "method": "TerminateJobObject", "exit_code": int(exit_code),
                    "error": None if ok else ("win_error_%s" % err)}

    def close(self):
        with self._lock:
            if self.closed:
                return
            self.closed = True
            if self.owns_handle and self.handle:
                try:
                    _kernel32().CloseHandle(self.handle)
                except Exception:
                    pass
            self.handle = None

    def identity(self):
        return {"type": "windows_job", "job_name": self.job_name,
                "kill_on_job_close": True}


def probe_windows_job(job_name, cache_handle=None):
    """Open (or reuse handle) and query a named Job Object without raising."""
    if not IS_WINDOWS:
        return None
    if cache_handle is not None and not cache_handle.closed:
        return cache_handle.query_state(), cache_handle
    try:
        cont = WindowsJobContainment.open_existing(job_name)
    except JobNotFoundError:
        return {"state": "GONE", "active_processes": 0, "reason": "job_not_found"}, None
    except ContainmentError as exc:
        return {"state": "UNKNOWN", "active_processes": None,
                "reason": "open_failed:%s" % exc}, None
    return cont.query_state(), cont


class PosixGroupContainment:
    """POSIX session / process group containment."""

    def __init__(self, pgid):
        self.pgid = int(pgid)

    def identity(self):
        return {"type": "posix_session", "pgid": self.pgid, "sid": self.pgid}

    def query_state(self, killpg_fn=None):
        fn = killpg_fn or getattr(os, "killpg", None)
        if fn is None:
            return {"state": "UNKNOWN", "active_processes": None,
                    "reason": "killpg_unavailable", "pgid": self.pgid}
        try:
            fn(self.pgid, 0)
            return {"state": "ALIVE", "active_processes": None, "reason": "signal0_ok",
                    "pgid": self.pgid}
        except ProcessLookupError:
            return {"state": "GONE", "active_processes": 0, "reason": "esrch",
                    "pgid": self.pgid}
        except PermissionError:
            return {"state": "UNKNOWN", "active_processes": None, "reason": "eperm",
                    "pgid": self.pgid}
        except OSError as exc:
            if exc.errno == errno.ESRCH:
                return {"state": "GONE", "active_processes": 0, "reason": "esrch",
                        "pgid": self.pgid}
            if exc.errno == errno.EPERM:
                return {"state": "UNKNOWN", "active_processes": None, "reason": "eperm",
                        "pgid": self.pgid}
            return {"state": "UNKNOWN", "active_processes": None,
                    "reason": "oserror_%s" % exc.errno, "pgid": self.pgid}
        except Exception as exc:
            return {"state": "UNKNOWN", "active_processes": None,
                    "reason": "exception:%r" % (exc,), "pgid": self.pgid}

    def terminate(self, force=False, killpg_fn=None):
        import signal
        fn = killpg_fn or getattr(os, "killpg", None)
        if fn is None:
            return {"requested": False, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "reason": "killpg_unavailable",
                    "error": "killpg unavailable"}
        sig = signal.SIGKILL if force else signal.SIGTERM
        try:
            fn(self.pgid, sig)
            return {"requested": True, "request_ok": True, "signal_sent": True,
                    "method": "posix_killpg", "signal": int(sig), "pgid": self.pgid,
                    "error": None}
        except ProcessLookupError:
            return {"requested": True, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "already_gone": True, "pgid": self.pgid,
                    "error": "esrch"}
        except PermissionError:
            return {"requested": True, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "pgid": self.pgid, "error": "eperm"}
        except Exception as exc:
            return {"requested": True, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "pgid": self.pgid, "error": repr(exc)}


def query_containment_state(containment, job_handle_cache=None, job_name_key=None):
    """Query containment state -> {'state': ALIVE|EMPTY|GONE|UNKNOWN, ...}.

    job_handle_cache is an optional dict used to keep opened Job handles alive.
    """
    if not containment:
        return None
    ctype = containment.get("type")
    if ctype == "windows_job":
        job_name = containment.get("job_name")
        if not job_name:
            return {"state": "UNKNOWN", "active_processes": None, "reason": "missing_job_name"}
        if job_handle_cache is not None:
            key = job_name_key if job_name_key is not None else job_name
            cached = job_handle_cache.get(key)
            if cached is not None and not cached.closed:
                return cached.query_state()
            try:
                cont = WindowsJobContainment.open_existing(job_name)
            except JobNotFoundError:
                return {"state": "GONE", "active_processes": 0, "reason": "job_not_found"}
            except ContainmentError as exc:
                return {"state": "UNKNOWN", "active_processes": None,
                        "reason": "open_failed:%s" % exc}
            st = cont.query_state()
            if st.get("state") != "GONE":
                job_handle_cache[key] = cont
            return st
        st, cont = probe_windows_job(job_name)
        if cont is not None:
            cont.close()
        return st
    if ctype == "posix_session":
        pgid = containment.get("pgid")
        if not pgid:
            return {"state": "UNKNOWN", "active_processes": None, "reason": "missing_pgid"}
        return PosixGroupContainment(pgid).query_state()
    return {"state": "UNKNOWN", "active_processes": None,
            "reason": "unknown_containment_type:%s" % ctype}


def terminate_containment(containment, force=False, job_handle_cache=None):
    """Send a structured termination request via containment; never confirm death."""
    if not containment:
        return {"requested": False, "request_ok": False, "signal_sent": False,
                "method": "none", "error": "no_containment"}
    ctype = containment.get("type")
    if ctype == "windows_job":
        job_name = containment.get("job_name")
        cont = None
        if job_handle_cache is not None and job_handle_cache.get(job_name) is not None:
            cont = job_handle_cache[job_name]
            st = cont.query_state()
            if st.get("state") in ("GONE", "EMPTY"):
                return {"requested": False, "request_ok": None, "signal_sent": False,
                        "method": "TerminateJobObject", "already_empty": True,
                        "error": None}
        if cont is None:
            try:
                cont = WindowsJobContainment.open_existing(job_name)
            except JobNotFoundError:
                return {"requested": False, "request_ok": None, "signal_sent": False,
                        "method": "TerminateJobObject", "already_gone": True,
                        "error": None, "reason": "job_not_found"}
            except ContainmentError as exc:
                return {"requested": True, "request_ok": False, "signal_sent": False,
                        "method": "TerminateJobObject", "error": str(exc)}
            if job_handle_cache is not None:
                job_handle_cache[job_name] = cont
        return cont.terminate(exit_code=1)
    if ctype == "posix_session":
        pgid = containment.get("pgid")
        if not pgid:
            return {"requested": False, "request_ok": False, "signal_sent": False,
                    "method": "posix_killpg", "error": "missing_pgid"}
        return PosixGroupContainment(pgid).terminate(force=force)
    return {"requested": False, "request_ok": False, "signal_sent": False,
            "method": "none", "error": "unknown_containment_type"}
