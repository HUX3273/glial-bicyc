"""Per-task comparison of a candidate arm against the protocol-matched official baseline.

The acceptance criterion is stated on three *means*, but the stronger reading of the task book
("every task must be better") is a per-task statement, and the two can disagree: a mean margin
can be produced entirely by a few tasks.  This tool reports the per-task difference, paired by
seed, so that gap is visible instead of buried in a mean.

Accuracy is compared per task at the final stage (row K-1, column i); forgetting is compared
per task as max_{j>=i} R[j,i] - R[K-1,i], the same positive-part term Eq.27 uses (the
truncation is inactive because j=K is inside the maximum).

Usage (on the server, where the run directories are):
    python3 per_task_vs_baseline.py --cand-dirs DIR [DIR ...] --official-phase file.json \
        [--label NAME]
"""
import argparse
import glob
import json
import os
import sys

import numpy as np


def densify(mdict):
    k = int(max(max(int(a) for a in kk.split(",")) for kk in mdict)) + 1
    out = np.zeros((k, k))
    for kk, v in mdict.items():
        i, j = (int(x) for x in kk.split(","))
        out[i, j] = float(v)
    return out


def load_candidate(d):
    hits = sorted(glob.glob(os.path.join(d, "summary.json")))
    if not hits:
        # the official-path runner (run_b0_official.py, used for the aligned control) writes
        # b0_summary.json instead of summary.json; the matrix field is the same shape.
        hits = sorted(glob.glob(os.path.join(d, "b0_summary.json")))
    if not hits:
        raise SystemExit("no summary.json / b0_summary.json in %s" % d)
    s = json.load(open(hits[0]))
    m = np.array(s["matrix"], dtype=float)
    if m.max() <= 1.5:
        m = m * 100.0
    seed = s.get("seed")
    if seed is None:
        seed = int(str(d).rstrip("/").split("_s")[-1].split("_")[0])
    return int(seed), m


def load_official(phase_path):
    blob = json.load(open(phase_path))
    out = {}
    for e in blob.get("runs") or []:
        m = e.get("metrics", {}).get("matrix")
        if not m:
            continue
        out[int(e["seed"])] = densify(m)
    return out


def per_task(m):
    k = m.shape[0]
    acc = m[-1, :]
    forg = np.array([max(0.0, float(np.max(m[i:, i])) - float(m[-1, i])) for i in range(k)])
    return acc, forg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-dirs", nargs="+", required=True)
    ap.add_argument("--official-phase", default="",
                    help="batch phase_summary.json holding the official matrices")
    ap.add_argument("--official-dirs", nargs="*", default=[],
                    help="official run directories instead of a phase file")
    ap.add_argument("--label", default="candidate")
    ap.add_argument("--seeds", nargs="*", type=int, default=[0, 1, 2])
    args = ap.parse_args()

    if args.official_dirs:
        off = {}
        for d in args.official_dirs:
            s_, m_ = load_candidate(d)
            off[s_] = m_
    elif args.official_phase:
        off = load_official(args.official_phase)
    else:
        raise SystemExit("need --official-phase or --official-dirs")
    cand = {}
    for d in args.cand_dirs:
        s, m = load_candidate(d)
        cand[s] = m

    seeds = [s for s in args.seeds if s in cand and s in off]
    if not seeds:
        raise SystemExit("no seed present on both sides (cand %s, official %s)"
                         % (sorted(cand), sorted(off)))

    k = off[seeds[0]].shape[0]
    dacc, dforg = [], []
    for s in seeds:
        a_c, f_c = per_task(cand[s])
        a_o, f_o = per_task(off[s])
        dacc.append(a_c - a_o)
        dforg.append(f_c - f_o)
    dacc = np.array(dacc)
    dforg = np.array(dforg)
    ma, mf = dacc.mean(axis=0), dforg.mean(axis=0)

    print("%s vs official B0, %d seeds %s, %d tasks" % (args.label, len(seeds), seeds, k))
    print("%-5s %9s %9s %9s | %9s %9s %9s" % ("task", "dA_mean", "dA_min", "dA_max",
                                              "dF_mean", "dF_min", "dF_max"))
    for i in range(k):
        print("%-5d %+9.3f %+9.3f %+9.3f | %+9.3f %+9.3f %+9.3f"
              % (i, ma[i], dacc[:, i].min(), dacc[:, i].max(),
                 mf[i], dforg[:, i].min(), dforg[:, i].max()))
    print()
    acc_ok = int((ma > 0).sum())
    forg_ok = int((mf < 0).sum())
    print("mean dA %+.3f  (tasks better: %d/%d)   mean dF %+.3f  (tasks lower: %d/%d)"
          % (ma.mean(), acc_ok, k, mf.mean(), forg_ok, k))
    both = int(((ma > 0) & (mf < 0)).sum())
    print("tasks better on BOTH: %d/%d" % (both, k))
    worst = int(np.argmin(ma))
    print("worst task by accuracy: %d (%+.3f)" % (worst, ma[worst]))
    print()
    print("per-seed mean dA:", " ".join("%+.3f" % x for x in dacc.mean(axis=1)))
    print("per-seed mean dF:", " ".join("%+.3f" % x for x in dforg.mean(axis=1)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
