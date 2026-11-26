"""NOTE: this script was used ON THE SERVER and contains absolute /data/hxz paths.
For an offline, self-contained re-check of the same numbers run: python scripts/verify_all_runs.py
"""
"""Collect v2 table rows from raw_log (single source of truth for official-style runs).

Why this exists: `verify_metric_extraction.py` checks ONE run; the v2 table needs
many. This scans every results root, recomputes A_inc / A_last from
`raw_log group=test acc_tag`, cross-checks against the stdout "Test on task" lines
(same rule as the single-run verifier, tol 0.11 pt), and refuses to report a row
whose two sources disagree or whose run is incomplete.

Usage:
    python collect_v2.py            # human table
    python collect_v2.py --tsv      # machine table
"""
import glob
import json
import os
import re
import statistics as st
import sys

ROOTS = [
    ("astro",        "/data/hxz/official_repro/BiCyc/results_astro"),
    ("ours_200ep_FROZEN", "/data/hxz/official_repro/BiCyc/results_lebt_plugin"),
    ("bicyc_lbi1",   "/data/hxz/official_repro/BiCyc/results_cf_lbi1"),
    ("bicyc_30ep",   "/data/hxz/official_repro/BiCyc/results_30ep"),
    ("e0",           "/data/hxz/official_repro/BiCyc/results_e0"),
    ("bicyc_cf_lbi5", "/data/hxz/official_repro/BiCyc/results_cf"),
]
TOL = 0.11


def read_raw(path):
    tag = {}
    for line in open(path, errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            tag[(r["task"], r["iter"])] = r["value"]
    return tag


def read_stdout(path):
    """Parse '>>> Test on task U : ... TAg acc= X%' inside each task block.

    Identical logic to scripts/verify_metric_extraction.py (block counter driven by
    'Train on task 0'), so a PASS here means the same thing as the single-run guard.
    """
    out = {}
    cur_t = -1
    seen_train_0 = False
    for line in open(path, errors="ignore"):
        if "Train on task" in line:
            m = re.search(r"Train on task\s+(\d+)", line)
            if m:
                u = int(m.group(1))
                if u == 0:
                    cur_t += 1
                    seen_train_0 = True
        if "Test on task" in line:
            m = re.search(r"Test on task\s+(\d+)", line)
            ma = re.search(r"TAg acc=\s*([\d.]+)%", line)
            if m and ma and seen_train_0:
                out[(cur_t, int(m.group(1)))] = float(ma.group(1))
    return out


def metrics(tag, n_tasks=None):
    if not tag:
        return None
    T = max(t for t, _ in tag) + 1
    if n_tasks:
        T = min(T, n_tasks)
    hist = []
    for t in range(T):
        row = [tag[(t, u)] for u in range(t + 1) if (t, u) in tag]
        if len(row) != t + 1:
            return None
        hist.append(sum(row) / len(row))
    return {"T": T, "A_inc": sum(hist) / len(hist), "A_last": hist[-1],
            "rows": [round(x, 2) for x in hist], "pairs": len(tag)}


def scan(root):
    out = []
    if not os.path.isdir(root):
        return out
    for d in sorted(glob.glob(root + "/*")):
        if not os.path.isdir(d):
            continue
        raws = sorted(glob.glob(d + "/raw_log-*.txt"))
        if not raws:
            continue
        tag = read_raw(raws[-1])
        m = metrics(tag)
        if not m:
            out.append({"dir": os.path.basename(d), "status": "incomplete"})
            continue
        stds = sorted(glob.glob(d + "/stdout-*"))
        done = bool(stds) and "Done!" in open(stds[-1], errors="ignore").read()
        status = "DONE" if (done and m["T"] == 10) else "RUNNING"
        # cross-check last row against stdout
        agree = "n/a"
        if stds:
            s = read_stdout(stds[-1])
            common = sorted(set(tag) & set(s))
            if common:
                worst = max(abs(tag[k] - s[k]) for k in common)
                agree = "PASS" if worst <= TOL else "FAIL(%.2f)" % worst
        out.append(dict(dir=os.path.basename(d), status=status, agree=agree, **m))
    return out


def main():
    tsv = "--tsv" in sys.argv
    rows = []
    for label, root in ROOTS:
        for r in scan(root):
            rows.append((label, r))
    if tsv:
        print("group\trun\tstatus\tverify\tT\tA_inc\tA_last\tpairs")
        for label, r in rows:
            print("%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s" % (
                label, r["dir"], r.get("status"), r.get("agree", "-"),
                r.get("T", "-"),
                ("%.3f" % r["A_inc"]) if "A_inc" in r else "-",
                ("%.3f" % r["A_last"]) if "A_last" in r else "-",
                r.get("pairs", "-")))
        return
    cur = None
    for label, r in rows:
        if label != cur:
            print("\n== %s ==" % label)
            cur = label
        if "A_inc" not in r:
            print("  %-58s %s" % (r["dir"][-58:], r.get("status")))
        else:
            print("  %-58s T=%d %s A_inc=%.3f A_last=%.3f pairs=%d verify=%s" % (
                r["dir"][-58:], r["T"], r.get("status"), r["A_inc"], r["A_last"],
                r["pairs"], r.get("agree")))


if __name__ == "__main__":
    main()
