#!/usr/bin/env python3
"""FSCCL-76 batch scheduler with one run per GPU and no silent skipping.

Smoke:      P3 B0 seed0 + H6-EFF-PHASE20 seed0, 10ep, max 2 GPUs.
Validation: P1/P2/P3 × seeds 0/1/2 × B0/H6, 30ep, max 6 GPUs.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNNER = ROOT / "fsccl76" / "run_protocol.py"
USABLE_GPUS = [1, 3, 4, 5, 6, 7]
MIN_FREE_MIB = 9000


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def gpu_state() -> dict[int, dict[str, int]]:
    raw = subprocess.check_output([
        "nvidia-smi",
        "--query-gpu=index,memory.used,memory.total",
        "--format=csv,noheader,nounits",
    ], text=True)
    out = {}
    for line in raw.splitlines():
        parts = [x.strip() for x in line.split(",")]
        if len(parts) != 3:
            continue
        idx, used, total = (int(parts[0]), int(parts[1]), int(parts[2]))
        out[idx] = {"used_mib": used, "total_mib": total, "free_mib": total - used}
    return out


def assert_gpu_free(gpu: int, state: dict[int, dict[str, int]]) -> None:
    if gpu not in state:
        raise RuntimeError(f"GPU {gpu} not reported by nvidia-smi")
    if state[gpu]["free_mib"] < MIN_FREE_MIB:
        raise RuntimeError(
            f"GPU {gpu} free={state[gpu]['free_mib']} MiB < {MIN_FREE_MIB} MiB; "
            "refusing to change batch size or oversubscribe")


def definitions(mode: str, run_root: pathlib.Path, tag: str) -> list[dict]:
    runs = []
    if mode == "smoke":
        for method, gpu in (("B0", 1), ("H6", 3)):
            runs.append({
                "protocol": "P3",
                "method": method,
                "seed": 0,
                "gpu": gpu,
                "nepochs": 10,
                "stage": "smoke",
                "tag": tag or "fsccl76_smoke10",
            })
    elif mode == "validation":
        for protocol in ("P1", "P2", "P3"):
            for seed in (0, 1, 2):
                for method in ("B0", "H6"):
                    runs.append({
                        "protocol": protocol,
                        "method": method,
                        "seed": seed,
                        "gpu": -1,
                        "nepochs": 30,
                        "stage": "validation",
                        "tag": tag or "fsccl76_validation30",
                    })
    else:
        raise ValueError(mode)
    for r in runs:
        r["run_root"] = str(run_root)
    return runs


def command(run: dict) -> list[str]:
    return [
        sys.executable, str(RUNNER),
        "--protocol", run["protocol"],
        "--method", run["method"],
        "--seed", str(run["seed"]),
        "--gpu", str(run["gpu"]),
        "--nepochs", str(run["nepochs"]),
        "--stage", run["stage"],
        "--run-root", run["run_root"],
        "--tag", run["tag"],
    ]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["smoke", "validation"])
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="")
    ap.add_argument("--max-parallel", type=int, default=6)
    ap.add_argument("--gpus", default=",".join(str(x) for x in USABLE_GPUS))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    gpus = [int(x) for x in args.gpus.split(",") if x.strip()]
    if any(g not in USABLE_GPUS for g in gpus):
        raise RuntimeError(f"GPU list contains excluded GPU: {gpus}; allowed {USABLE_GPUS}")
    if args.mode == "smoke" and args.max_parallel > 2:
        args.max_parallel = 2
    if args.max_parallel > len(gpus):
        args.max_parallel = len(gpus)

    run_root = pathlib.Path(args.run_root).resolve()
    run_root.mkdir(parents=True, exist_ok=True)
    sched_dir = run_root / "_schedule"
    sched_dir.mkdir(parents=True, exist_ok=True)
    before = gpu_state()
    write_json(sched_dir / "gpu_before.json", {"utc": utc(), "gpus": before})

    runs = definitions(args.mode, run_root, args.tag)
    # Smoke uses fixed GPUs; validation assigns dynamically from the pool.
    pool = list(gpus)
    for r in runs:
        if r["gpu"] < 0:
            r["gpu"] = pool.pop(0) if pool else -1
    if args.mode == "validation":
        # Interleave protocols so each wave is balanced, but keep a deterministic
        # order: P1 s0, P2 s0, P3 s0, P1 s1, ...
        runs.sort(key=lambda r: (r["seed"], r["protocol"], r["method"]))
        free = list(gpus)
        for r in runs:
            r["gpu"] = free.pop(0)
            free.append(r["gpu"])

    if args.dry_run:
        for r in runs:
            print(json.dumps({k: r[k] for k in ("protocol", "method", "seed", "gpu", "nepochs")}))
        print(f"[scheduler] dry-run: {len(runs)} runs, max_parallel={args.max_parallel}")
        return 0

    if len(runs) > 6:
        print(f"[scheduler] {len(runs)} runs; will execute at most {args.max_parallel} at once", flush=True)

    pending = list(runs)
    running: dict[int, dict] = {}
    completed: list[dict] = []
    failed: list[dict] = []
    while pending or running:
        launched = False
        while pending and len(running) < args.max_parallel:
            state = gpu_state()
            r = pending[0]
            gpu = r["gpu"]
            # If the pre-assigned GPU is busy, search a free pool GPU.
            if gpu not in state or state[gpu]["free_mib"] < MIN_FREE_MIB:
                candidates = [g for g in gpus if g not in running and
                              state.get(g, {}).get("free_mib", -1) >= MIN_FREE_MIB]
                if not candidates:
                    break
                gpu = candidates[0]
                r["gpu"] = gpu
            assert_gpu_free(gpu, state)
            log_path = sched_dir / f"{r['protocol']}_{r['method']}_s{r['seed']}.log"
            log_fh = open(log_path, "w", encoding="utf-8")
            cmd = command(r)
            print("[scheduler] launch", gpu, " ".join(cmd), flush=True)
            proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=log_fh, stderr=subprocess.STDOUT)
            running[gpu] = {
                "proc": proc,
                "log_fh": log_fh,
                "run": r,
                "log": str(log_path),
                "started_utc": utc(),
            }
            pending.pop(0)
            launched = True
            write_json(sched_dir / "gpu_launch.json", {
                "utc": utc(), "gpu": gpu, "run": r, "pid": proc.pid, "log": str(log_path),
            })
            time.sleep(2)
        if not launched and len(running) == 0 and pending:
            raise RuntimeError("no free GPU and no running job; refusing to change batch/epochs")

        for gpu, item in list(running.items()):
            rc = item["proc"].poll()
            if rc is None:
                continue
            item["log_fh"].close()
            rec = dict(item["run"])
            rec.update({
                "gpu": gpu,
                "returncode": int(rc),
                "log": item["log"],
                "started_utc": item["started_utc"],
                "finished_utc": utc(),
            })
            if rc == 0:
                completed.append(rec)
                print("[scheduler] DONE", rec, flush=True)
            else:
                failed.append(rec)
                print("[scheduler] FAILED", rec, flush=True)
            del running[gpu]
            write_json(sched_dir / "status.json", {
                "utc": utc(),
                "completed": completed,
                "failed": failed,
                "pending": len(pending),
                "running": len(running),
            })
        if failed:
            # Stop launching new runs.  Existing runs are allowed to finish so
            # their artifacts are not corrupted; aggregation is forbidden.
            print("[scheduler][STOP] a run failed; no new launches", flush=True)
            pending = []
        time.sleep(5)

    final = {
        "mode": args.mode,
        "utc": utc(),
        "n_expected": len(runs),
        "n_completed": len(completed),
        "n_failed": len(failed),
        "completed": completed,
        "failed": failed,
        "gpu_after": gpu_state(),
        "status": "COMPLETE" if not failed and len(completed) == len(runs) else "INCOMPLETE",
    }
    write_json(sched_dir / "schedule_result.json", final)
    print(json.dumps(final, ensure_ascii=False, indent=2), flush=True)
    return 0 if final["status"] == "COMPLETE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
