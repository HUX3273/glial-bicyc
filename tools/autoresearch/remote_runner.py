#!/usr/bin/env python3
"""Remote stage runner for the H6 continuous autoresearch harness.

Runs on the GPU server inside a clean worktree of the candidate commit.
Schedules the required (protocol, seed) training cells on free GPUs, one
process per GPU, serialising access to each individual GPU card via a
per-card non-blocking file lock (so multiple independent candidates can
run stages concurrently on different cards without a stage-wide lock).
Writes a JSON summary consumed by the local verify / stage-validate scripts.

The runner never edits tracked files: all outputs go under the configured
run root.  Completed cells are reused by deterministic (sha, stage, cell)
paths, which makes the whole stage idempotent and resumable.
"""
from __future__ import annotations

import argparse
try:
    import fcntl
except ImportError:  # Windows: the runner is launched on the Linux GPU host
    fcntl = None
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
RUNNER = os.path.join(REPO, "fsccl74", "run_h6_reset.py")

# Capability marker checked by lifecycle Controller to know this runner uses
# per-GPU non-blocking file locks and is safe to run concurrently with other
# candidates (legacy runners held a stage-wide exclusive flock).
PARALLEL_RUNNER_MARKER = "per_gpu_flock_v1"

SERVER = {
    "base": "/data/hxz/fsccl74_h6_autoresearch",
    "run_root": "/data/hxz/fsccl74_h6_autoresearch/ar_runs",
    "lock": "/data/hxz/fsccl74_h6_autoresearch/ar_runs/.gpu_scheduler.lock",
    "gpu_lock_dir": "/data/hxz/fsccl74_h6_autoresearch/ar_runs/.gpu_locks",
    "python": "/home/hxz/miniconda3/envs/jittor_env/bin/python",
    "env_lib": "/home/hxz/miniconda3/envs/jittor_env/lib",
}

STAGES = {
    # Stage-dependent seed policy v3 (2026-12-22): 10ep/30ep seed 0 only;
    # 200ep seeds 0 and 1. Seed 2/3 prohibited everywhere.
    "10ep": {"epochs": 10, "seeds": [0], "protocols": ["P0", "P3"], "job_timeout": 3600},
    "30ep": {"epochs": 30, "seeds": [0], "protocols": ["P0", "P3"], "job_timeout": 7200},
    "200ep": {"epochs": 200, "seeds": [0, 1], "protocols": ["P0", "P3"], "job_timeout": 43200},
}


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_json(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def write_json_atomic(path, payload):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def git_out(*args):
    proc = subprocess.Popen(["git"] + list(args), cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    out, err = proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), err.decode("utf-8", "replace")))
    return out.decode("utf-8", "replace").strip()


def source_manifest_sha():
    import hashlib
    raw = git_out("ls-files", "src", "fsccl74", "fsccl61/pipeline")
    files = {}
    for rel in [line.strip() for line in raw.splitlines() if line.strip()]:
        p = os.path.join(REPO, rel)
        if os.path.isfile(p):
            h = hashlib.sha256()
            with open(p, "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
            files[rel] = h.hexdigest()
    payload = json.dumps(files, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest(), len(files)


def read_gpus():
    out = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"],
        universal_newlines=True,
    )
    rows = []
    for line in out.strip().splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) >= 2:
            try:
                rows.append((int(parts[0]), int(float(parts[1]))))
            except ValueError:
                pass
    return rows


def free_gpus(stage, free_mib):
    rows = read_gpus()
    by_idx = dict(rows)
    # Prefer stable cards first; gpu0 is known to be flaky for long jobs and is
    # only used for short stages when nothing else is free.
    order = [2, 3, 4, 5, 6, 7, 1]
    if stage != "200ep":
        order.append(0)
    return [i for i in order if by_idx.get(i, 10 ** 9) <= free_mib]


def wait_for_gpus(stage, free_mib, want, wait_seconds):
    deadline = time.time() + wait_seconds
    last_log = 0.0
    while True:
        gpus = free_gpus(stage, free_mib)
        if len(gpus) >= want:
            return gpus
        now = time.time()
        if now > deadline:
            raise RuntimeError(
                "no free GPUs: need %d, have %d (%s) after waiting %ss"
                % (want, len(gpus), free_gpus(stage, free_mib), wait_seconds)
            )
        if now - last_log > 60:
            print("[remote_runner] waiting for %d free GPUs (currently %s)" % (want, gpus), flush=True)
            last_log = now
        time.sleep(15)


# Windows / non-POSIX fallback registry (only used when fcntl is unavailable).
_INPROC_LOCKS = set()
_INPROC_GUARD = threading.Lock()


def _gpu_lock_path(gpu, lock_dir=None):
    base = lock_dir or SERVER.get("gpu_lock_dir") or os.path.join(SERVER["run_root"], ".gpu_locks")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "gpu_%d.lock" % int(gpu))


def try_acquire_gpu_lock(gpu, lock_dir=None):
    """Non-blocking exclusive lock on one GPU card.

    Returns an open file handle on success (caller must hold it for the whole
    duration of work on that card) or None if another process holds the card.
    On POSIX uses fcntl.flock(LOCK_EX | LOCK_NB); kernel releases the lock on
    process exit/crash so no stale deadlocks are possible.
    """
    path = _gpu_lock_path(gpu, lock_dir)
    if fcntl is not None:
        fh = open(path, "a+")
        try:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            try:
                fh.close()
            except Exception:
                pass
            return None
    # Non-POSIX fallback (local dev / unit tests only).
    with _INPROC_GUARD:
        key = os.path.abspath(path)
        if key in _INPROC_LOCKS:
            return None
        _INPROC_LOCKS.add(key)
        return open(path, "a+")


def release_gpu_lock(fh):
    """Release a lock handle obtained from try_acquire_gpu_lock."""
    if fh is None:
        return
    try:
        if fcntl is not None:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
            except Exception:
                pass
        else:
            with _INPROC_GUARD:
                _INPROC_LOCKS.discard(os.path.abspath(fh.name))
    finally:
        try:
            fh.close()
        except Exception:
            pass


def acquire_free_gpu_items(stage, free_mib, max_cards, lock_dir=None):
    """Return [(gpu_idx, lock_fh), ...] for currently idle AND lock-acquirable cards."""
    items = []
    seen = set()
    for g in free_gpus(stage, free_mib):
        if g in seen:
            continue
        seen.add(g)
        fh = try_acquire_gpu_lock(g, lock_dir=lock_dir)
        if fh is not None:
            items.append((int(g), fh))
            if len(items) >= max_cards:
                break
    return items


def wait_for_gpu_items(stage, free_mib, want, max_cards, wait_seconds, poll_seconds=15, lock_dir=None):
    """Wait until at least ``want`` free+unlocked GPUs can be locked (up to max_cards)."""
    deadline = time.time() + float(wait_seconds)
    last_log = 0.0
    target = max(1, min(int(want), int(max_cards)))
    while True:
        items = acquire_free_gpu_items(stage, free_mib, max_cards, lock_dir=lock_dir)
        if len(items) >= target:
            return items
        now = time.time()
        if now > deadline:
            for _g, fh in items:
                release_gpu_lock(fh)
            raise RuntimeError(
                "no free unlocked GPUs: need %d, have %d (idle candidates %s) after waiting %ss"
                % (target, len(items), free_gpus(stage, free_mib), wait_seconds)
            )
        for _g, fh in items:
            release_gpu_lock(fh)
        if now - last_log > 60:
            print("[remote_runner] waiting for %d free unlocked GPUs (idle candidates %s)"
                  % (target, free_gpus(stage, free_mib)), flush=True)
            last_log = now
        time.sleep(max(1.0, float(poll_seconds)))


CANDIDATE_CRASH_EXIT = 77


def classify_runner_failure(log_path: str):
    """Return a short description iff a cell log shows a deterministic candidate-code
    Python exception (traceback from src/approach/ ending in an Error/Exception).

    Returns None for infrastructure faults (SSH/connection/gpu-wait/timeout/OOM)
    and for incomplete runs without a Python traceback, so those keep retrying.
    """
    try:
        with open(log_path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - 12000))
            text = fh.read().decode("utf-8", "replace")
    except Exception:
        return None
    tb = "Traceback (most recent call last):"
    pos = text.rfind(tb)
    if pos < 0:
        return None
    tail = text[pos:]
    low = tail.lower()
    # GPU OOM / resource exhaustion is transient infra, not a deterministic
    # candidate algorithm defect; leave it to the normal retry policy.
    if "out of memory" in low or "cuda error" in low:
        return None
    if "src/approach/" not in tail:
        return None
    exc = None
    for line in reversed([x.strip() for x in tail.splitlines() if x.strip()]):
        m = re.match(r"^([A-Za-z_][\w.]*(?:Error|Exception)):\s*(.*)$", line)
        if m:
            exc = ("%s: %s" % (m.group(1), m.group(2)))[:260]
            break
    return exc or "candidate Python exception in src/approach/"


ATTEMPT_DIR_RE = re.compile(r"^attempt(\d+)$")


def next_attempt_number(cell_dir: str) -> int:
    """Resume attempt numbering from the highest REAL attempt directory.

    Log files, temporary files and unrelated `attempt*` names must not consume
    retry budget, and the number is intentionally NOT capped at max_attempts:
    callers compare against max_attempts so budget exhaustion is detected on
    every invocation rather than silently replaying the last attempt index
    forever (the old `min(best+1, max_attempts)` made the exhaustion branch
    unreachable across Controller restarts).
    """
    best = 0
    for name in os.listdir(cell_dir):
        m = ATTEMPT_DIR_RE.match(name)
        if not m or not os.path.isdir(os.path.join(cell_dir, name)):
            continue
        n = int(m.group(1))
        if n > 0:
            best = max(best, n)
    return best + 1


# Structural fields in h6_* candidate telemetry JSONL that are not mechanism
# counters (they are kept out of diag_counts so declared effect_counters can
# only reference genuine mechanism statistics).
_TELEMETRY_STRUCTURAL_KEYS = frozenset({
    "event", "phase", "task", "stage", "nepochs", "seed", "protocol", "epoch",
    "rho", "alpha", "top_k", "beta", "mode", "apg_base_mode",
    "op_refresh_count", "op_step", "op_refresh_every", "step", "batch",
})


def diag_counts(run_dir, seed):
    """Per-cell activation counts plus candidate-specific mechanism counters.

    The four generic JSONL line counts (pgq/pgq_eval/lebt/apg) are always
    present.  In addition, numeric fields emitted inside ``h6_*`` telemetry
    records (e.g. ``gbls_gauge_cv``, ``gbls_sites_total``) are aggregated as
    their maximum observed value so the mechanism-effect guard can verify
    declared effect_counters without re-reading raw telemetry.  Kept bounded
    and fail-closed: malformed JSON lines never invalidate a cell.
    """
    counts = {}
    diag = os.path.join(run_dir, "diag")
    for prefix in ("pgq", "pgq_eval", "lebt", "apg"):
        path = os.path.join(diag, "%s_s%s.jsonl" % (prefix, seed))
        n = 0
        if os.path.isfile(path):
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if not line.strip():
                        continue
                    n += 1
                    if '"event"' not in line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(rec, dict) or not str(rec.get("event", "")).startswith("h6_"):
                        continue
                    for k, v in rec.items():
                        if k in _TELEMETRY_STRUCTURAL_KEYS or k in ("pgq", "pgq_eval", "lebt", "apg"):
                            continue
                        if isinstance(v, bool) or not isinstance(v, (int, float)):
                            continue
                        try:
                            fv = float(v)
                        except Exception:
                            continue
                        if fv != fv:  # NaN
                            continue
                        prev = counts.get(k)
                        counts[k] = fv if prev is None else max(float(prev), fv)
        counts[prefix] = n
    return counts


def extract_cell(run_root_attempt, proto, seed, variant, manifest_sha, reused):
    summaries = sorted(glob.glob(os.path.join(run_root_attempt, "*", "summary.json")))
    if not summaries:
        raise RuntimeError("no summary.json under %s" % run_root_attempt)
    summary_path = summaries[-1]
    run_dir = os.path.dirname(summary_path)
    record_path = os.path.join(run_dir, "run_record.json")
    summary = load_json(summary_path)
    record = load_json(record_path)
    env_path = os.path.join(run_dir, "env.json")
    env_glia = load_json(env_path) if os.path.isfile(env_path) else {}
    ident = {}
    ident_path = os.path.join(run_dir, "identity_audit.json")
    if os.path.isfile(ident_path):
        ident = load_json(ident_path)
    matrix = summary.get("matrix")
    if not matrix:
        raise RuntimeError("summary has no matrix: %s" % summary_path)
    return {
        "protocol": proto,
        "seed": int(seed),
        "ok": True,
        "reused": bool(reused),
        "run_dir": run_dir,
        "summary_path": summary_path,
        "record_path": record_path,
        "status": record.get("status"),
        "commit": record.get("commit"),
        "remote_commit": git_out("rev-parse", "HEAD"),
        "source_manifest_sha256": record.get("source_manifest_sha256"),
        "source_manifest_n_files": record.get("source_manifest_n_files"),
        "variant": env_glia.get("GLIA_H6_VARIANT"),
        "expected_manifest_sha256": manifest_sha,
        "expected_variant": variant,
        "base_config_hash": summary.get("base_config_hash"),
        "config_hash": summary.get("config_hash"),
        "acc_tag": summary.get("acc_tag"),
        "acc_tag_sha256": summary.get("acc_tag_sha256"),
        "metrics": {
            "A_last": summary.get("A_last"),
            "A_inc": summary.get("A_inc"),
            "F_last": summary.get("F_last"),
        },
        "num_tasks": summary.get("num_tasks"),
        "nc_first_task": summary.get("nc_first_task"),
        "lambda_bi": summary.get("lambda_bi"),
        "metric_definition_version": summary.get("metric_definition_version"),
        "matrix": matrix,
        "diag_counts": diag_counts(run_dir, seed),
        "identity_audit_subset": {
            "frozen_base_hash": ident.get("frozen_base_hash"),
            "candidate_keys": ident.get("candidate_keys"),
        },
    }


def run_job(job, gpu, args, variant):
    proto, seed, attempt = job["protocol"], job["seed"], job["attempt"]
    sha = job["sha"]
    cell_dir = job["cell_dir"]
    run_root_attempt = os.path.join(cell_dir, "attempt%d" % attempt)
    log_path = os.path.join(cell_dir, "attempt%d.log" % attempt)
    os.makedirs(cell_dir, exist_ok=True)
    tag = "AR%s_%s_%s_s%d" % (args.stage, sha[:7], proto, seed)
    cmd = [
        SERVER["python"], RUNNER,
        "--arm", "H6-RESET",
        "--lossnorm", "off",
        "--h6-variant", variant,
        "--margin-arm", "off",
        "--nepochs", str(job["epochs"]),
        "--seed", str(seed),
        "--protocol", proto,
        "--tag", tag,
        "--gpu", str(gpu),
        "--run-root", run_root_attempt,
    ]
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = SERVER["env_lib"] + ":" + env.get("LD_LIBRARY_PATH", "")
    env["OMP_NUM_THREADS"] = "4"
    env["MKL_NUM_THREADS"] = "4"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONUNBUFFERED"] = "1"
    started = time.time()
    print("[remote_runner] START %s %s s%d gpu=%d attempt=%d" % (args.stage, proto, seed, gpu, attempt), flush=True)
    rc = None
    timed_out = False
    with open(log_path, "w", encoding="utf-8", errors="replace") as lf:
        proc = subprocess.Popen(cmd, cwd=REPO, stdout=lf, stderr=subprocess.STDOUT, env=env, preexec_fn=os.setsid)
        job["proc"] = proc
        job["t_start"] = started
        try:
            rc = proc.wait(timeout=args.job_timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
            except Exception:
                pass
            proc.wait()
            rc = -9
    elapsed = round(time.time() - started, 1)
    print("[remote_runner] END %s %s s%d gpu=%d rc=%s elapsed=%ss" % (args.stage, proto, seed, gpu, rc, elapsed), flush=True)
    result = {"ok": False, "rc": rc, "timed_out": timed_out, "elapsed_sec": elapsed, "gpu": gpu,
              "run_root_attempt": run_root_attempt, "log": log_path}
    if rc == 0:
        try:
            manifest_sha, _ = source_manifest_sha()
            cell = extract_cell(run_root_attempt, proto, seed, variant, manifest_sha, reused=False)
            ok = (
                cell.get("status") == "COMPLETED"
                and cell.get("variant") == variant
                and cell.get("source_manifest_sha256") == manifest_sha
                and cell.get("remote_commit") == sha
            )
            if ok:
                cell.update({"ok": True, "rc": 0, "elapsed_sec": elapsed, "gpu": gpu, "attempt": attempt,
                             "timed_out": False})
                # Persist the completed attempt marker for idempotent reuse.
                write_json_atomic(os.path.join(cell_dir, "attempt%d_result.json" % attempt), cell)
                result["cell"] = cell
                result["ok"] = True
            else:
                result["error"] = "identity mismatch on completed run"
        except Exception as exc:  # noqa: BLE001
            result["error"] = "extract failed: %r" % (exc,)
    else:
        result["error"] = "runner rc=%s timed_out=%s log=%s" % (rc, timed_out, log_path)
        if not timed_out:
            crash = classify_runner_failure(log_path)
            if crash:
                result["fatal"] = True
                result["failure_class"] = "CANDIDATE_RUNTIME_ERROR"
                result["error"] = "CANDIDATE_RUNTIME_ERROR: %s (log=%s)" % (crash, log_path)
    return result


def find_reusable(cell_dir, manifest_sha, variant):
    for path in sorted(glob.glob(os.path.join(cell_dir, "attempt*_result.json"))):
        try:
            cell = load_json(path)
        except Exception:
            continue
        if (cell.get("ok") and cell.get("variant") == variant
                and cell.get("source_manifest_sha256") == manifest_sha):
            cell = dict(cell)
            cell["reused"] = True
            return cell
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGES))
    ap.add_argument("--variant", default="H6-AR")
    ap.add_argument("--out", required=True)
    ap.add_argument("--protocols", default="")
    ap.add_argument("--seeds", default="")
    ap.add_argument("--gpu-free-mib", type=int, default=800)
    ap.add_argument("--gpu-wait-seconds", type=int, default=86400)
    ap.add_argument("--job-timeout", type=int, default=0)
    ap.add_argument("--max-attempts", type=int, default=12)
    ap.add_argument("--max-concurrent", type=int, default=4)
    args = ap.parse_args()
    # Server GPU-card budget: never run more than 4 cells concurrently per runner.
    args.max_concurrent = max(1, min(4, int(args.max_concurrent or 4)))

    stage_cfg = STAGES[args.stage]
    if args.job_timeout <= 0:
        args.job_timeout = stage_cfg["job_timeout"]
    protocols = [p.strip() for p in (args.protocols.split(",") if args.protocols else stage_cfg["protocols"]) if p.strip()]
    seeds = [int(s) for s in (args.seeds.split(",") if args.seeds else [str(x) for x in stage_cfg["seeds"]]) if s.strip() != ""]
    if any(s not in (0, 1) for s in seeds):
        raise RuntimeError("seed policy violated: prohibited seed in %s (seed 2/3 never allowed)" % seeds)
    if len(seeds) != len(set(seeds)) or sorted(seeds) != sorted(stage_cfg["seeds"]):
        raise RuntimeError("stage-dependent seed policy violated at %s: got %s, required %s" % (
            args.stage, seeds, stage_cfg["seeds"]))
    sha = git_out("rev-parse", "HEAD")
    dirty = git_out("status", "--porcelain")
    if dirty:
        raise RuntimeError("remote worktree is dirty: %s" % dirty[:400])
    manifest_sha, n_files = source_manifest_sha()

    os.makedirs(SERVER["run_root"], exist_ok=True)
    # No stage-wide lock: concurrent candidates run in parallel on distinct
    # GPUs, coordinated per card via try_acquire_gpu_lock (per_gpu_flock_v1).

    payload = {
        "schema_version": 1,
        "stage": args.stage,
        "variant": args.variant,
        "epochs": stage_cfg["epochs"],
        "sha": sha,
        "manifest_sha256": manifest_sha,
        "manifest_n_files": n_files,
        "worktree": REPO,
        "started_utc": utc(),
        "cells": [],
        "planned": [{"protocol": p, "seed": s} for p in protocols for s in seeds],
    }
    write_json_atomic(args.out, payload)

    cells = []
    pending = []
    for proto in protocols:
        for seed in seeds:
            cell_dir = os.path.join(SERVER["run_root"], sha[:12], args.stage, "%s_s%d" % (proto, seed))
            os.makedirs(cell_dir, exist_ok=True)
            reuse = find_reusable(cell_dir, manifest_sha, args.variant)
            if reuse is not None:
                print("[remote_runner] REUSE %s %s s%d" % (args.stage, proto, seed), flush=True)
                cells.append(reuse)
            else:
                attempt = next_attempt_number(cell_dir)
                if attempt > int(args.max_attempts):
                    print("[remote_runner] RETRY BUDGET EXHAUSTED %s s%d (next=%d budget=%d)" % (
                        proto, seed, attempt, args.max_attempts), flush=True)
                    payload.setdefault("failed", []).append({
                        "protocol": proto, "seed": seed, "attempt": attempt,
                        "failure_class": "RETRY_BUDGET_EXHAUSTED",
                        "error": "retry budget exhausted after controller restart"})
                    continue
                pending.append({"protocol": proto, "seed": seed, "cell_dir": cell_dir, "attempt": attempt,
                                "sha": sha, "epochs": stage_cfg["epochs"]})
    payload["cells"] = cells
    write_json_atomic(args.out, payload)

    if pending:
        # Single lock/condition guards ALL shared scheduler state (work queue,
        # in-flight set, cells/payload lists, fatal flag).  Never join threads or
        # sleep while holding it.  `run_job` and `write_json_atomic` never call
        # back into scheduler state, so holding it for JSON writes is safe.
        cv = threading.Condition(threading.RLock())
        work = list(pending)
        in_flight = {}            # Thread -> job dict (for in-flight inspection/abort)
        fatal_candidate_error = [False]

        def _record_failed(job, res):
            payload.setdefault("failed", []).append({
                "protocol": job["protocol"], "seed": job["seed"],
                "attempt": job["attempt"], "error": res.get("error"), "log": res.get("log"),
            })

        last_progress = [time.time()]

        def worker(job, gpu_item):
            gpu, lock_fh = gpu_item
            res = None
            try:
                try:
                    res = run_job(job, gpu, args, args.variant)
                except Exception as exc:  # noqa: BLE001
                    res = {"ok": False, "error": "runner internal exception: %r" % (exc,),
                           "log": None, "rc": None}
                if not isinstance(res, dict):
                    res = {"ok": False, "error": "runner returned non-dict result", "log": None}
                err_msg = res.get("error")
                with cv:
                    if res.get("ok"):
                        cells.append(res["cell"])
                        payload["cells"] = list(cells)
                    elif job.get("aborted"):
                        # Killed by us because a sibling hit a fatal candidate crash.
                        pass
                    elif res.get("fatal"):
                        # Deterministic candidate-code exception: NEVER retry the same
                        # broken candidate.  Record and trigger immediate stage abort.
                        fatal_candidate_error[0] = True
                        payload.setdefault("failed", []).append({
                            "protocol": job["protocol"], "seed": job["seed"],
                            "attempt": job["attempt"], "failure_class": res.get("failure_class"),
                            "error": err_msg, "log": res.get("log"),
                        })
                        payload["candidate_runtime_error"] = True
                    elif int(job.get("attempt", 1)) < int(args.max_attempts):
                        # Requeue retry at the BACK of the pending queue so never-run
                        # cells get their turn first (fair FIFO, no starvation).
                        nxt = {k: v for k, v in job.items() if k not in ("proc", "t_start", "aborted")}
                        nxt["attempt"] = int(job["attempt"]) + 1
                        work.append(nxt)
                    else:
                        _record_failed(job, res)
                    write_json_atomic(args.out, payload)
                if not res.get("ok") and not job.get("aborted"):
                    print("[remote_runner] FAILED %s s%d: %s" % (
                        job["protocol"], job["seed"], err_msg), flush=True)
            except Exception as exc:  # noqa: BLE001
                print("[remote_runner] worker bookkeeping error: %r" % exc, flush=True)
            finally:
                # GUARANTEED cleanup on every path (even bookkeeping/release
                # exceptions): release the card lock, return the slot, and wake
                # the scheduler so the freed card is backfilled immediately.
                try:
                    release_gpu_lock(lock_fh)
                except Exception:
                    pass
                with cv:
                    in_flight.pop(threading.current_thread(), None)
                    last_progress[0] = time.time()
                    cv.notify_all()

        def _abort_running_jobs():
            """Stop launching new work and kill in-flight training process groups."""
            for th, job in list(in_flight.items()):
                job["aborted"] = True
                pr = job.get("proc")
                if pr is not None and pr.poll() is None:
                    try:
                        os.killpg(os.getpgid(pr.pid), signal.SIGKILL)
                    except Exception:
                        try:
                            pr.kill()
                        except Exception:
                            pass

        max_workers = max(1, int(args.max_concurrent or 1))
        # Worker completion wakes cv immediately (instant backfill on freed card);
        # this timeout only bounds how fast EXTERNALLY freed cards are noticed
        # (no event source for other users'/candidates' jobs finishing).
        poll_interval = 1.5
        last_log = time.time()
        guard = 0
        while True:
            guard += 1
            if guard > 200000:
                raise RuntimeError("scheduler loop guard exceeded")
            dispatched_now = 0
            with cv:
                # Immediate backfill: keep grabbing free+unlocked cards and starting
                # jobs until either no pending jobs remain, no free cards remain, or
                # max_workers is reached.  Runs on EVERY wake (job completion notifies
                # cv, plus a short poll so newly freed cards are picked up promptly).
                while work and not fatal_candidate_error[0] and len(in_flight) < max_workers:
                    want = min(len(work), max_workers - len(in_flight))
                    items = acquire_free_gpu_items(args.stage, args.gpu_free_mib, want)
                    if not items:
                        break
                    for item in items:
                        if not work or fatal_candidate_error[0] or len(in_flight) >= max_workers:
                            # Extra cards (or fatal just happened) -> release immediately.
                            release_gpu_lock(item[1])
                            continue
                        job = work.pop(0)
                        th = threading.Thread(target=worker, args=(job, item), daemon=False)
                        in_flight[th] = job
                        dispatched_now += 1
                        last_progress[0] = time.time()
                        th.start()
                n_pending = len(work)
                n_active = len(in_flight)
                is_fatal = bool(fatal_candidate_error[0])
                if is_fatal:
                    _abort_running_jobs()
            if n_pending == 0 and n_active == 0:
                break
            if is_fatal:
                # Fatal candidate crash: never wait indefinitely on a hung sibling;
                # give running jobs a short grace to observe kill, then exit loop.
                if n_active == 0:
                    print("[remote_runner] ABORT remaining cells after candidate runtime error", flush=True)
                    break
                # Still running (kill signal sent) -> bounded wait below, never re-dispatch.
                with cv:
                    if in_flight:
                        cv.wait(timeout=1.0)
                continue
            now = time.time()
            # GPU-wait deadline applies only when NOTHING is running and pending jobs
            # are starved of free cards for gpu_wait_seconds (unchanged semantics).
            # last_progress is refreshed by both dispatch and job completion, so a
            # just-finished job whose card's GPU memory takes a moment to clear never
            # trips a false stall timeout.
            if n_pending > 0 and n_active == 0 and (now - last_progress[0]) > float(args.gpu_wait_seconds):
                raise RuntimeError(
                    "no free unlocked GPUs for %d pending cells after waiting %ss (idle candidates %s)"
                    % (n_pending, args.gpu_wait_seconds, free_gpus(args.stage, args.gpu_free_mib)))
            if n_pending > 0 and now - last_log > 60:
                print("[remote_runner] pool status: %d queued, %d running, free gpus=%s" % (
                    n_pending, n_active, free_gpus(args.stage, args.gpu_free_mib)), flush=True)
                last_log = now
            # Event-driven wake: worker completion notifies immediately (instant backfill);
            # timeout also polls periodically so newly-freed external cards get picked up.
            with cv:
                if work or in_flight:
                    cv.wait(timeout=poll_interval)
        payload.pop("planned", None)

    payload["finished_utc"] = utc()
    payload["ok"] = (len(cells) == len(protocols) * len(seeds)) and not payload.get("failed")
    write_json_atomic(args.out, payload)
    print("[remote_runner] DONE ok=%s cells=%d/%d candidate_runtime_error=%s" % (
        payload["ok"], len(cells), len(protocols) * len(seeds), bool(payload.get("candidate_runtime_error"))), flush=True)
    if payload.get("candidate_runtime_error"):
        return CANDIDATE_CRASH_EXIT
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
