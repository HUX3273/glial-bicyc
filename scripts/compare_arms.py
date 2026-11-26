"""NOTE: this script was used ON THE SERVER and contains absolute /data/hxz paths.
For an offline, self-contained re-check of the same numbers run: python scripts/verify_all_runs.py
"""
"""Compare mechanism arms at the same task count (they finish at different times).

Usage: python compare_arms.py [200|30]
"""
import glob
import json
import sys

BUD = sys.argv[1] if len(sys.argv) > 1 else "200"
ROOT = "/data/hxz/official_repro/BiCyc/results_astro"

ARMS = {
    "200": [
        ("P0        ", "p0_200_s1993", "p0_200_s1994"),
        ("A1        ", "a1_200_s1993", "a1_200_s1994"),
        ("NULL(lam0)", "null_200_s1993", "null_200_s1994"),
        ("C1(th.2)  ", "c1b_200_s1993", "c1b_200_s1994"),
    ],
    "30": [
        ("P0        ", "p0_30_s1993", "p0_30_s1994"),
        ("A1        ", "a1_30_s1993", "a1_30_s1994"),
        ("A1hi      ", "a1hi_30_s1993", None),
        ("A2(inf)   ", "a2_30_s1993", None),
        ("C1(th.5)  ", "c1_30_s1993", "c1_30_s1994"),
        ("C1b(th.2) ", "c1b_30_s1993", None),
    ],
}


def tag(name):
    d = ROOT + "/cifar100_icarl_bicyc_lebt_" + name
    g = glob.glob(d + "/raw_log-*.txt")
    if not g:
        return {}
    out = {}
    for line in open(g[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out


def at_n(d, n):
    rows = []
    for t in range(n):
        v = [d[(t, u)] for u in range(t + 1) if (t, u) in d]
        if len(v) != t + 1:
            return None
        rows.append(sum(v) / len(v))
    return sum(rows) / len(rows), rows[-1]


data = {}
avail = []
for label, s1, s2 in ARMS[BUD]:
    for nm in (s1, s2):
        if nm:
            data[nm] = tag(nm)
            if data[nm]:
                avail.append(max(t for t, _ in data[nm]) + 1)
if not avail:
    print("no data")
    sys.exit()
n = min(avail)
print("budget=%s  common tasks=%d" % (BUD, n))
print("%-11s %8s %8s %10s %10s" % ("arm", "A_inc", "A_last", "dA_inc", "dA_last"))
base = None
for label, s1, s2 in ARMS[BUD]:
    ms = [at_n(data[nm], n) for nm in (s1, s2) if nm and data.get(nm)]
    ms = [m for m in ms if m]
    if not ms:
        print("%-11s  (incomplete)" % label)
        continue
    a = sum(m[0] for m in ms) / len(ms)
    b = sum(m[1] for m in ms) / len(ms)
    if base is None:
        base = (a, b)
    print("%-11s %8.3f %8.3f %+10.3f %+10.3f  (n=%d seeds)" %
          (label, a, b, a - base[0], b - base[1], len(ms)))
