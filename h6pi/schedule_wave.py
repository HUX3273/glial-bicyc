#!/usr/bin/env python3
"""H6-PI wave scheduler: one training process per GPU, idempotent, never overwrites.

Usage:
    python h6pi/schedule_wave.py --jobs wave.json --run-root RUNS --log-dir LOGS

``wave.json`` is a list of jobs::

    {"name": "P3_H6_s0", "protocol": "P3", "method": "H6",
     "approach": "bicyc_pi_h6", "snap": true, "profile": ["GLIA_X=1"],
     "argv_extra": [], "seed": 0, "nepochs": 200, "tag": "base200", "gpu": 1}

* A job whose run directory already exists with status COMPLETED is skipped.
* A FAILED / interrupted run directory is never reused; the job is retried with a
  new tag suffix (``_r1`` ...) on a different GPU, up to ``max_retries``.
* GPU 0 is refused for jobs with >= 100 epochs/task (project rule: GPU0 only for
  short tasks).
* The final table is written to ``<log-dir>/wave_summary.json``.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import pathlib
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import h6pi.run_pi as R  # noqa: E402

LOCK = threading.Lock()
COND = threading.Condition(LOCK)
QUEUES: dict[int, collections.deque] = {}
ACTIVE = [0]
RESULTS: dict[str, dict] = {}


def status_of(run_dir: pathlib.Path):
    p = run_dir / "run_record.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())["status"]
    except Exception:
        return None


def plan(job, tag, commit):
    return R.plan_run(protocol=job["protocol"], method=job["method"], approach=job.get("approach", ""),
                      seed=int(job["seed"]), nepochs=int(job["nepochs"]),
                      overrides={k: v for k, _, v in (str(x).partition("=") for x in job.get("profile", []))},
            argv_extra=job.get("argv_extra", []),
                      snap=bool(job.get("snap", False)), tag=tag, commit=commit)


def record(name, payload):
    with LOCK:
        RESULTS[name] = payload


def gpu_is_free(gpu: int, threshold_mib: int = 1200) -> bool:
    """True when no other process occupies the GPU (guards against orphan jobs).

    ``H6PI_GPU_THRESHOLD_MIB`` overrides the default so that a second scheduler
    may deliberately share a GPU with a known small job (e.g. GPU0 screening).
    """
    threshold_mib = int(os.environ.get("H6PI_GPU_THRESHOLD_MIB", str(threshold_mib)))
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"], text=True)
        for line in out.strip().splitlines():
            idx, used = [x.strip() for x in line.split(",")]
            if int(idx) == int(gpu):
                return int(used) < int(threshold_mib)
    except Exception:
        return True
    return True


def worker(gpu, run_root, log_dir, commit, pool):
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = R.ENV_LIB + ((":" + env["LD_LIBRARY_PATH"]) if env.get("LD_LIBRARY_PATH") else "")
    while True:
        with COND:
            while True:
                if QUEUES[gpu]:
                    if gpu_is_free(gpu):
                        job = QUEUES[gpu].popleft()
                        ACTIVE[0] += 1
                        break
                    # GPU still occupied by an earlier process: wait, do not oversubscribe.
                    COND.wait(timeout=20.0)
                    continue
                if not any(QUEUES.values()) and ACTIVE[0] == 0:
                    return
                COND.wait(timeout=30.0)
        try:
            run_one(gpu, job, run_root, log_dir, commit, pool, env)
        except Exception as exc:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            record(job["name"], {"status": "FAILED", "error": f"{type(exc).__name__}: {exc}"[:400], "gpu": gpu})
        finally:
            with COND:
                ACTIVE[0] -= 1
                COND.notify_all()


def run_one(gpu, job, run_root, log_dir, commit, pool, env):
    name = job["name"]
    attempt = int(job.get("attempt", 0))
    tag = job["tag"] + (("_r%d" % attempt) if attempt else "")
    _, _, run_id = plan(job, tag, commit)
    _root = pathlib.Path(job["root"]) if job.get("root") else pathlib.Path(run_root)
    _root.mkdir(parents=True, exist_ok=True)
    run_dir = _root / run_id
    st = status_of(run_dir)
    if st == "COMPLETED":
        rec = json.loads((run_dir / "run_record.json").read_text())
        record(name, {"run_dir": str(run_dir), "status": "COMPLETED", "skipped": True, "gpu": rec.get("gpu"),
                      "A_last": rec.get("A_last"), "A_inc": rec.get("A_inc"), "F_last": rec.get("F_last"),
                      "F_old": rec.get("F_old"), "acc_tag_sha256": rec.get("acc_tag_sha256"),
                      "elapsed_hours": rec.get("elapsed_hours")})
        return
    if st in ("STARTED", "FAILED"):
        if st == "STARTED":
            record(name, {"run_dir": str(run_dir), "status": "INTERRUPTED_PREVIOUS"})
            return
        attempt += 1
        if attempt > int(job.get("max_retries", 2)):
            record(name, {"run_dir": str(run_dir), "status": "FAILED", "note": "retries exhausted"})
            return
        job = dict(job, attempt=attempt)
        tag = job["tag"] + "_r%d" % attempt
        _, _, run_id = plan(job, tag, commit)
        _root = pathlib.Path(job["root"]) if job.get("root") else pathlib.Path(run_root)
    _root.mkdir(parents=True, exist_ok=True)
    run_dir = _root / run_id

    cmd = [sys.executable, "-u", str(ROOT / "h6pi" / "run_pi.py"),
           "--protocol", job["protocol"], "--method", job["method"], "--seed", str(job["seed"]),
           "--gpu", str(gpu), "--nepochs", str(job["nepochs"]), "--run-root", str(_root), "--tag", tag]
    if job.get("approach"):
        cmd += ["--approach", job["approach"]]
    if job.get("snap"):
        cmd += ["--snap"]
    for kv in job.get("profile", []):
        cmd += ["--profile", kv]
    if job.get("argv_extra"):
        cmd += ["--argv-extra", json.dumps(job["argv_extra"])]
    log = pathlib.Path(log_dir) / (name + ".log")
    t0 = time.time()
    print("[wave] start %s gpu=%d tag=%s" % (name, gpu, tag), flush=True)
    with open(log, "w") as f:
        f.write("CMD " + " ".join(cmd) + "\n")
        f.flush()
        rc = subprocess.call(cmd, cwd=str(ROOT), stdout=f, stderr=subprocess.STDOUT, env=env)
    st = status_of(run_dir)
    if rc != 0 or st != "COMPLETED":
        attempt += 1
        others = [g for g in pool if g != gpu]
        # GPU0 is reserved for short tasks (<100 epochs/task); a retry must not
        # silently move a long job there.
        if int(job.get("nepochs", 0)) >= 100:
            others = [g for g in others if g != 0]
        # Only hardware-level failures (CUDA / OOM) deserve a retry on another GPU.
        transient = False
        try:
            err = json.loads((run_dir / "failure.json").read_text())
            blob = (str(err.get("type", "")) + " " + str(err.get("message", "")) + " " + str(err.get("traceback", ""))).lower()
            transient = any(k in blob for k in ("cuda", "illegal instruction", "out of memory", "device-side assert", "cublas", "cudnn"))
        except Exception:
            pass
        if transient and attempt <= int(job.get("max_retries", 2)) and others:
            target = others[attempt % len(others)]
            print("[wave] FAILED %s (rc=%s status=%s) -> retry on gpu %d" % (name, rc, st, target), flush=True)
            with COND:
                QUEUES[target].append(dict(job, attempt=attempt))
                COND.notify_all()
            return
        record(name, {"run_dir": str(run_dir), "status": st or "FAILED", "rc": rc, "gpu": gpu})
        print("[wave] FAILED %s (final)" % name, flush=True)
        return
    rec = json.loads((run_dir / "run_record.json").read_text())
    record(name, {"run_dir": str(run_dir), "status": "COMPLETED", "gpu": gpu, "tag": tag,
                  "A_last": rec.get("A_last"), "A_inc": rec.get("A_inc"), "F_last": rec.get("F_last"),
                  "F_old": rec.get("F_old"), "acc_tag_sha256": rec.get("acc_tag_sha256"),
                  "elapsed_hours": rec.get("elapsed_hours"), "wall_hours": (time.time() - t0) / 3600.0})
    print("[wave] done  %s gpu=%d A_last=%s A_inc=%s F_last=%s" % (name, gpu, rec.get("A_last"), rec.get("A_inc"), rec.get("F_last")), flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", required=True)
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--log-dir", required=True)
    ap.add_argument("--allow-gpu0", action="store_true")
    ap.add_argument("--pool", default="", help="comma list of GPUs used as retry targets (default: job GPUs)")
    args = ap.parse_args()
    jobs = json.loads(pathlib.Path(args.jobs).read_text())
    run_root = pathlib.Path(args.run_root).resolve()
    log_dir = pathlib.Path(args.log_dir).resolve()
    run_root.mkdir(parents=True, exist_ok=True)
    log_dir.mkdir(parents=True, exist_ok=True)
    commit = R.git(ROOT, "rev-parse", "HEAD")
    if R.git(ROOT, "status", "--porcelain"):
        raise SystemExit("source tree is dirty (untracked job files count): move wave JSON out of the repo and commit")
    pool = sorted({int(j["gpu"]) for j in jobs})
    if args.pool.strip():
        pool = sorted(set(pool) | {int(x) for x in args.pool.split(",") if x.strip()})
    for j in jobs:
        g = int(j["gpu"])
        if g == 0 and int(j["nepochs"]) >= 100 and not args.allow_gpu0:
            raise SystemExit(f"job {j['name']}: GPU0 is reserved for short tasks (<100 epochs/task)")
        QUEUES.setdefault(g, collections.deque()).append(j)
    threads = [threading.Thread(target=worker, args=(g, run_root, log_dir, commit, pool), daemon=False) for g in pool]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    summary = {"commit": commit, "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "jobs": {k: RESULTS.get(k, {"status": "NOT_RUN"}) for k in [j["name"] for j in jobs]}}
    (log_dir / "wave_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    for k, v in sorted(summary["jobs"].items()):
        print("%-28s %-10s A_last=%s A_inc=%s F_last=%s" % (k, v.get("status"), v.get("A_last"), v.get("A_inc"), v.get("F_last")), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
