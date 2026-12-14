"""Per-task comparison at the formal budget: candidate vs protocol-matched baseline.

Answers the 'every task is better' clause directly, on final accuracy and on
per-task forgetting, with paired seeds and a per-task win count.
"""
import glob
import json
import os
import statistics as st
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def stats(m):
    k = m.shape[0]
    peak = np.max([m[j] for j in range(k)], axis=0)      # per task, over j>=i handled below
    peak = np.array([max(m[j, i] for j in range(i, k)) for i in range(k)])
    final = m[k - 1]
    fog = np.maximum(0.0, peak - final)
    a_last = final.mean()
    a_inc = np.mean([m[j, :j + 1].mean() for j in range(k)])
    f_last = fog.mean()
    return a_last, a_inc, f_last, final, fog, peak


def load_summary(path):
    s = json.load(open(path))
    m = np.array(s["matrix"], dtype=float)
    if m.max() <= 1.5:
        m = m * 100.0
    return m, s


def main():
    cand_root, base_glob = sys.argv[1], sys.argv[2]
    cands = {}
    for p in glob.glob(os.path.join(cand_root, "*", "summary.json")):
        if "_abandoned" in p or "_aborted" in p:
            continue
        m, s = load_summary(p)
        if s.get("arm") != "H6-RESET":
            continue
        cands[int(s["seed"])] = m
    bases = {}
    for p in sorted(glob.glob(base_glob)):
        m = np.loadtxt(p) * 100.0
        seed = int(p.split("_s")[-1].split(".")[0])
        bases[seed] = m

    seeds = sorted(set(cands) & set(bases))
    print("paired seeds: %s" % seeds)
    if not seeds:
        return

    k = cands[seeds[0]].shape[0]
    print("\n%-5s %10s %10s %9s | %10s %10s %9s" % (
        "task", "cand final", "base final", "delta", "cand fog", "base fog", "delta"))
    dfin, dfog = [], []
    for i in range(k):
        cf = st.mean([cands[s][k - 1, i] for s in seeds])
        bf = st.mean([bases[s][k - 1, i] for s in seeds])
        cg = st.mean([stats(cands[s])[4][i] for s in seeds])
        bg = st.mean([stats(bases[s])[4][i] for s in seeds])
        dfin.append(cf - bf)
        dfog.append(cg - bg)
        print("%-5d %10.2f %10.2f %+9.2f | %10.2f %10.2f %+9.2f"
              % (i, cf, bf, cf - bf, cg, bg, cg - bg))

    win_f = sum(1 for x in dfin if x > 0)
    win_g = sum(1 for x in dfog if x < 0)
    print("\nfinal accuracy: candidate better on %d/%d tasks (mean delta %+.3f)" % (win_f, k, st.mean(dfin)))
    print("forgetting    : candidate better on %d/%d tasks (mean delta %+.3f)" % (win_g, k, st.mean(dfog)))
    print("worst task on final accuracy: %+.3f pp (task %d)" % (min(dfin), int(np.argmin(dfin))))
    print("worst task on forgetting    : %+.3f pp (task %d)" % (max(dfog), int(np.argmax(dfog))))

    for name, idx in (("aggregate", None),):
        cl = [stats(cands[s])[0] for s in seeds]
        bl = [stats(bases[s])[0] for s in seeds]
        ci = [stats(cands[s])[1] for s in seeds]
        bi = [stats(bases[s])[1] for s in seeds]
        cf = [stats(cands[s])[2] for s in seeds]
        bf = [stats(bases[s])[2] for s in seeds]
        print("\n%-8s %8s %8s %9s" % ("metric", "cand", "base", "delta"))
        for nm, a, b in (("A_last", cl, bl), ("A_inc", ci, bi), ("F_last", cf, bf)):
            print("%-8s %8.3f %8.3f %+9.3f" % (nm, st.mean(a), st.mean(b), st.mean(a) - st.mean(b)))


if __name__ == "__main__":
    main()
