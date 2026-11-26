"""Compare D1 against P0 on all metrics + the task0 retention trajectory.

Usage:
    python scripts/analyze_d1.py <run_dir_or_rawlog> <run_dir_or_rawlog> [...]

Prints one row per run and, when a P0 run is present, the deltas and Brain's
stage-2 screening verdict:
    task0_end  >= P0 + 2.0
    A_last     >= P0 - 0.2   (no meaningful drop)
    cur9       >= P0 - 1.0   (no meaningful plasticity loss)
"""
from __future__ import annotations

import glob
import json
import os
import sys


def load(path: str) -> dict[tuple[int, int], float]:
    if os.path.isdir(path):
        hits = sorted(glob.glob(os.path.join(path, "raw_log-*.txt")))
        if not hits:
            raise SystemExit(f"no raw_log in {path}")
        path = hits[-1]
    d = {}
    for line in open(path, errors="ignore"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            d[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return d


def metrics(d):
    T = max(t for t, _ in d) + 1
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(T)]
    fg = [max(d[(t, u)] for t in range(u, T)) - d[(T - 1, u)] for u in range(T - 1)]
    return {
        "T": T,
        "A_inc": sum(rows) / T,
        "A_last": rows[-1],
        "Forget": sum(fg) / len(fg),
        "cur9": d[(T - 1, T - 1)],
        "task0_end": d[(T - 1, 0)],
        "task0_traj": [d[(t, 0)] for t in range(T)],
    }


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    res = {}
    for p in sys.argv[1:]:
        name = os.path.basename(os.path.normpath(p))
        m = metrics(load(p))
        res[name] = m
        print(f"{name:<34} T={m['T']:<2} A_inc={m['A_inc']:7.3f} A_last={m['A_last']:7.3f} "
              f"Forget={m['Forget']:6.2f} cur9={m['cur9']:6.2f} task0={m['task0_end']:6.2f}")
        print("    task0 traj:", " ".join(f"{v:.1f}" for v in m["task0_traj"]))

    base = next((k for k in res if k.startswith("p0")), None)
    if base and len(res) > 1:
        b = res[base]
        print(f"\nvs {base}:")
        for k, m in res.items():
            if k == base or m["T"] != b["T"]:
                continue
            d0, da, dc = m["task0_end"] - b["task0_end"], m["A_last"] - b["A_last"], m["cur9"] - b["cur9"]
            ok = (d0 >= 2.0) and (da >= -0.2) and (dc >= -1.0)
            print(f"  {k:<32} d(task0)={d0:+6.2f} d(A_last)={da:+6.2f} d(cur9)={dc:+6.2f}  "
                  f"-> {'PASS' if ok else 'FAIL'} (need +2.0 / >=-0.2 / >=-1.0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
