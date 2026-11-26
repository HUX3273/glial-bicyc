"""Finalise the 200ep D1-fd0.05 confirmation: pull, archive, compare with P0.

Usage:  python scripts/finalize_200.py
Requires the two runs to have finished (55 points each).
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sys

import paramiko

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELIV = os.path.join(ROOT, "ASTRO_MEM_SPECTRAL_GLIAL_20261126")
EVID = os.path.join(DELIV, "evidence", "runs")
TAGS = {1993: "d1fd005_200_s1993", 1994: "d1fd005_200_s1994"}
REMOTE_BASE = "/data/hxz/official_repro/BiCyc/results_d1"


def creds():
    text = open(os.path.join(ROOT, "docs", "server_manual.txt"), encoding="utf-8").read()
    return (re.search(r"服务器ip([0-9.]+)", text).group(1),
            re.search(r"用户名([^，,\s]+)", text).group(1),
            re.search(r"密码([^，,\s]+)", text).group(1))


def metrics(d):
    T = max(t for t, _ in d) + 1
    rows = [sum(d[(t, u)] for u in range(t + 1)) / (t + 1) for t in range(T)]
    fg = [max(d[(t, u)] for t in range(u, T)) - d[(T - 1, u)] for u in range(T - 1)]
    return {"T": T, "A_inc": sum(rows) / T, "A_last": rows[-1], "Forget": sum(fg) / len(fg),
            "cur9": d[(T - 1, T - 1)], "task0": d[(T - 1, 0)],
            "task0_traj": [d[(t, 0)] for t in range(T)]}


def load(path):
    d = {}
    for line in open(path, errors="ignore"):
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            d[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return d


def main() -> int:
    host, user, pwd = creds()
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(host, username=user, password=pwd, timeout=20, look_for_keys=False, allow_agent=False)
    s = c.open_sftp()
    ok = True
    for seed, tag in TAGS.items():
        rdir = f"{REMOTE_BASE}/cifar100_icarl_bicyc_lebt_{tag}"
        dst = os.path.join(EVID, tag)
        os.makedirs(dst, exist_ok=True)
        names = s.listdir(rdir)
        for n in names:
            if n.startswith(("raw_log-", "args-", "stdout-")):
                s.get(f"{rdir}/{n}", os.path.join(dst, n))
        n_pts = sum(1 for l in open(glob.glob(dst + "/raw_log-*.txt")[0]) if '"acc_tag"' in l)
        print(f"{tag}: {n_pts} points")
        ok &= n_pts == 55
    s.close()
    c.close()
    if not ok:
        print("NOT FINISHED")
        return 1

    res = {}
    for seed, tag in TAGS.items():
        m = metrics(load(glob.glob(os.path.join(EVID, tag, "raw_log-*.txt"))[0]))
        res[seed] = m
        p0 = metrics(load(glob.glob(os.path.join(EVID, f"p0_200_s{seed}", "raw_log-*.txt"))[0]))
        print(f"\n{tag}: A_inc={m['A_inc']:.3f} A_last={m['A_last']:.3f} Forget={m['Forget']:.2f} "
              f"cur9={m['cur9']:.2f} task0={m['task0']:.2f}")
        print(f"  vs P0_s{seed}: dtask0={m['task0']-p0['task0']:+.2f} "
              f"dA_last={m['A_last']-p0['A_last']:+.2f} dcur9={m['cur9']-p0['cur9']:+.2f} "
              f"dForget={m['Forget']-p0['Forget']:+.2f}")
        print("  task0 traj:", " ".join(f"{v:.1f}" for v in m["task0_traj"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
