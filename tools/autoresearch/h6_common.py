"""Shared local helpers for the H6 continuous autoresearch harness.

All local commands of this harness must be run with a Python that has numpy
(the office-raccoon runtime interpreter used by the previous autoresearch run
satisfies this).  Only the standard library is used on the remote side.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import uuid

ROOT = pathlib.Path(os.environ.get("H6_AR_ROOT") or pathlib.Path(__file__).resolve().parents[2])
# H6_AR_ROOT lets the controller be executed from an alternate code checkout
# that still manages this repository's working tree and lifecycle state.
NO_WINDOW = 0x08000000 if os.name == "nt" else 0  # CREATE_NO_WINDOW
TOOLS = ROOT / "tools" / "autoresearch"
REFERENCE = TOOLS / "reference"
CFG = json.loads((TOOLS / "stage_config.json").read_text(encoding="utf-8"))
SERVER = CFG["server"]
SSH_BASE = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", SERVER["host"]]


def utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def pid_alive(pid) -> bool:
    """Cross-platform process existence check (does not trust stale PIDs alone)."""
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
                return int(code.value) == 259  # STILL_ACTIVE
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


def json_pretty(obj) -> str:
    return json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)


def write_json_atomic(path, obj) -> None:
    """Atomic JSON write with fsync; propagate failures and clean temp files."""
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("%s.tmp.%s" % (path.name, uuid.uuid4().hex[:8]))
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, indent=1, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        last_err = None
        for _try in range(6):
            try:
                os.replace(str(tmp), str(path))
                last_err = None
                break
            except PermissionError as _pe:
                last_err = _pe
                time.sleep(0.04 * (_try + 1))
        if last_err is not None:
            raise last_err
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except Exception:
            pass
        raise


def spawn_detached(argv, cwd=None, creationflags=None):
    """Start a detached fire-and-forget process (never blocks the caller)."""
    return subprocess.Popen(
        [str(a) for a in argv],
        cwd=str(cwd) if cwd is not None else None,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=(NO_WINDOW if creationflags is None else creationflags),
        start_new_session=True,
    )


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text_normalized(path) -> str:
    """sha256 of a text file with CRLF normalized to LF (line-ending safe pins)."""
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


# --------------------------------------------------------------------------
# Local git helpers
# --------------------------------------------------------------------------
def git(*args, cwd=None, check=True, timeout=1800):
    last_out = ""
    last_err = ""
    last_rc = None
    for attempt in range(4):
        proc = subprocess.run(
            ["git"] + list(args),
            cwd=str(cwd or ROOT),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            creationflags=NO_WINDOW,
        )
        last_out = proc.stdout.decode("utf-8", "replace")
        last_err = proc.stderr.decode("utf-8", "replace")
        last_rc = proc.returncode
        if last_rc == 0:
            return last_out
        # Transient index.lock / sharing violations on Windows (rc 5 or 128)
        time.sleep(0.5 * (attempt + 1))
    if check:
        raise RuntimeError("git %s failed (%s): %s" % (" ".join(args), last_rc, last_err.strip()))
    return last_out


def git_head(repo=None) -> str:
    return git("rev-parse", "HEAD", cwd=repo).strip()


def git_branch(repo=None) -> str:
    return git("rev-parse", "--abbrev-ref", "HEAD", cwd=repo).strip()


def repo_clean(repo=None) -> bool:
    return git("status", "--porcelain", cwd=repo).strip() == ""


def source_manifest_commit(sha: str, repo=None):
    """Source manifest of an arbitrary commit (files: src, fsccl74, fsccl61/pipeline).

    Hashes the git blob bytes at that commit, so identity checks do not depend
    on (or disturb) the checked-out working tree.
    """
    repo = repo or ROOT
    raw = git("ls-tree", "-r", sha, "--", "src", "fsccl74", "fsccl61/pipeline", cwd=repo)
    files = {}
    for line in raw.splitlines():
        if "\t" not in line:
            continue
        meta, rel = line.split("\t", 1)
        parts = meta.split()
        if len(parts) < 3 or parts[1] != "blob":
            continue
        blob = subprocess.run(["git", "cat-file", "blob", parts[2]], cwd=str(repo),
                              stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        if blob.returncode == 0:
            files[rel] = hashlib.sha256(blob.stdout).hexdigest()
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {"files": files, "n_files": len(files),
            "manifest_sha256": hashlib.sha256(payload).hexdigest(), "commit": sha}


def source_manifest(repo=None):
    """Mirror fsccl74/run_h6_reset.py source_manifest() exactly.

    The runner on the Linux server hashes the checked-out working-tree bytes.
    On this Windows checkout core.autocrlf may materialise some text files with
    CRLF, which would change those hashes.  We therefore hash the Git blob
    bytes (the exact bytes the server checks out), not the Windows worktree.
    """
    repo = pathlib.Path(repo or ROOT)
    raw = git("ls-files", "-s", "src", "fsccl74", "fsccl61/pipeline", cwd=repo)
    files = {}
    for line in raw.splitlines():
        if "\t" not in line:
            continue
        meta, rel = line.split("\t", 1)
        parts = meta.split()
        if len(parts) < 3:
            continue
        blob = subprocess.run(
            ["git", "cat-file", "blob", parts[1]],
            cwd=str(repo), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW,
        )
        if blob.returncode == 0:
            files[rel] = hashlib.sha256(blob.stdout).hexdigest()
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "files": files,
        "n_files": len(files),
        "manifest_sha256": hashlib.sha256(payload).hexdigest(),
        "commit": git_head(repo),
    }


# --------------------------------------------------------------------------
# Official metrics (canonical; never re-implemented)
# --------------------------------------------------------------------------
def official_metrics(matrix, class_counts):
    src = str(ROOT / "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    from official_metrics import compute_official_metrics, METRIC_DEFINITION_VERSION
    assert METRIC_DEFINITION_VERSION == CFG["metric_definition_version"]
    return compute_official_metrics(matrix, class_counts)


def load_b0_reference(stage: str):
    path = REFERENCE / ("b0_%s.json" % stage)
    return json.loads(path.read_text(encoding="utf-8"))


def protocol_class_counts(protocol: str):
    return list(CFG["protocols"][protocol]["class_counts"])


# --------------------------------------------------------------------------
# SSH helpers
# --------------------------------------------------------------------------
def ssh_run(cmd: str, timeout=180, check=True):
    proc = subprocess.run(
        SSH_BASE + [cmd],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        creationflags=NO_WINDOW,
    )
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    # Drop the benign post-quantum warning lines from the ssh client.
    err = "\n".join(
        line for line in err.splitlines()
        if "WARNING" not in line and "post-quantum" not in line
        and "vulnerable" not in line and "openssh.com" not in line
    ).strip()
    if check and proc.returncode != 0:
        raise RuntimeError("remote command failed (%s): %s\nSTDERR: %s" % (proc.returncode, cmd, err[:2000]))
    return proc.returncode, out, err


def ssh_run_stream(cmd: str, timeout: int, log_path=None, prefix: str = "[remote]", quiet: bool = False):
    """Run a remote command, echo stdout lines, return (rc, stdout, stderr)."""
    proc = subprocess.Popen(
        SSH_BASE + [cmd],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=NO_WINDOW,
    )
    chunks = []
    err = b""
    deadline = time.time() + timeout if timeout else None

    # Read stdout lines in a thread so stderr cannot block the pipe.
    import threading
    err_box = []

    def _read_err():
        err_box.append(proc.stderr.read())

    th = threading.Thread(target=_read_err, daemon=True)
    th.start()
    try:
        while True:
            line = proc.stdout.readline()
            if not line:
                break
            text = line.decode("utf-8", "replace").rstrip("\r\n")
            chunks.append(line)
            if text.strip() and not quiet:
                print("%s %s" % (prefix, text), flush=True)
            if deadline is not None and time.time() > deadline:
                proc.kill()
                raise RuntimeError("remote command timed out after %ss" % timeout)
        proc.wait(timeout=max(1, (deadline - time.time()) if deadline else 60))
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
        raise
    th.join(timeout=5)
    err = err_box[0] if err_box else b""
    out = b"".join(chunks).decode("utf-8", "replace")
    err = err.decode("utf-8", "replace")
    err = "\n".join(
        line for line in err.splitlines()
        if "WARNING" not in line and "post-quantum" not in line
        and "vulnerable" not in line and "openssh.com" not in line
    ).strip()
    if log_path is not None:
        import pathlib as _pl
        _pl.Path(log_path).parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8", errors="replace") as fh:
            fh.write("\n--- remote command: %s\n" % cmd)
            fh.write(out)
            if err:
                fh.write("\n--- stderr:\n" + err + "\n")
    return proc.returncode, out, err


# --------------------------------------------------------------------------
# Server repository / worktree management
# --------------------------------------------------------------------------
def ensure_remote_bare():
    base = SERVER["base"]
    bare = SERVER["bare_repo"]
    ssh_run(
        "mkdir -p {base} {wt} {rr} && ([ -d {bare}/objects ] || git init --bare -q {bare})".format(
            base=base, wt=SERVER["worktree_root"], rr=SERVER["run_root"], bare=bare
        ),
        timeout=60,
    )


def worktree_path(sha: str) -> str:
    return "%s/%s" % (SERVER["worktree_root"], sha[:12])


def sync_worktree(sha: str, timeout=2400) -> str:
    """Push sha to the server bare repo and materialize a clean worktree."""
    ensure_remote_bare()
    url = "ssh://%s%s" % (SERVER["host"], SERVER["bare_repo"])
    git("push", "--quiet", url, "+%s:refs/heads/ar-verify" % sha, timeout=timeout)
    wt = worktree_path(sha)
    check = (
        "if [ -d {wt}/.git ] && [ \"$(git -C {wt} rev-parse HEAD 2>/dev/null)\" = \"{sha}\" ] && "
        "[ -z \"$(git -C {wt} status --porcelain 2>/dev/null)\" ]; then echo REUSE; else echo REBUILD; fi"
    ).format(wt=wt, sha=sha)
    rc, out, err = ssh_run(check, timeout=60)
    state = out.strip().splitlines()[-1].strip() if out.strip() else ""
    if state != "REUSE":
        cmd = (
            "rm -rf {wt} && git clone -q --shared --no-checkout {bare} {wt} && "
            "git -C {wt} checkout -q {sha} && git -C {wt} rev-parse HEAD"
        ).format(wt=wt, bare=SERVER["bare_repo"], sha=sha)
        rc, out, err = ssh_run(cmd, timeout=600)
        got = out.strip().splitlines()[-1].strip() if out.strip() else ""
        if got != sha:
            raise RuntimeError("remote worktree HEAD mismatch: expected %s got %s (%s)" % (sha, got, err[:500]))
    return wt


def fetch_remote_json(path: str, timeout=60):
    rc, out, err = ssh_run("cat %s" % path, timeout=timeout)
    return json.loads(out)


def server_python() -> str:
    return SERVER["python"]


def remote_env_prefix() -> str:
    return "LD_LIBRARY_PATH=%s:$LD_LIBRARY_PATH " % SERVER["env_lib"]
