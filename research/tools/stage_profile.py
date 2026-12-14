"""Per-stage weighted accuracy difference between a candidate arm and a baseline arm.

A_inc is the unweighted mean of the per-stage weighted accuracy.  A single scalar difference does
not say *where* the incremental accuracy is lost, so this prints the per-stage difference, which is
what any mechanism proposal has to act on.

Usage (server):
    python3 stage_profile.py --cand-dirs D... --base-dirs D...
"""
import argparse
import glob
import json
import os

import numpy as np


def load(d):
    for f in ("summary.json", "b0_summary.json"):
        p = glob.glob(os.path.join(d, f))
        if p:
            return json.load(open(p[0]))
    raise SystemExit("no summary in %s" % d)


def stage_acc(s):
    if s.get("per_stage_weighted_accuracy"):
        return np.array(s["per_stage_weighted_accuracy"], dtype=float)
    m = np.array(s["matrix"], dtype=float)
    if m.max() <= 1.5:
        m = m * 100.0
    k = m.shape[0]
    n = s.get("task_class_counts") or [100 // k] * k
    n = np.asarray(n, dtype=float)
    return np.array([float(np.dot(n[:j + 1], m[j, :j + 1]) / n[:j + 1].sum())
                     for j in range(k)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cand-dirs", nargs="+", required=True)
    ap.add_argument("--base-dirs", nargs="+", required=True)
    ap.add_argument("--label", default="candidate - baseline")
    args = ap.parse_args()

    c = [stage_acc(load(d)) for d in args.cand_dirs]
    b = [stage_acc(load(d)) for d in args.base_dirs]
    k = min(min(x.shape[0] for x in c), min(x.shape[0] for x in b))
    c = [x[:k] for x in c]
    b = [x[:k] for x in b]
    d = np.array([ci - bi for ci, bi in zip(c, b)])

    print("%s   (per-stage weighted accuracy, %d seeds)" % (args.label, len(d)))
    print("stage  " + " ".join("%+7.2f" % v for v in d.mean(axis=0)))
    print("min    " + " ".join("%+7.2f" % v for v in d.min(axis=0)))
    print("max    " + " ".join("%+7.2f" % v for v in d.max(axis=0)))
    print("mean over stages: %+.3f" % d.mean())
    worst = int(np.argmin(d.mean(axis=0)))
    print("worst stage: %d (%+.3f)" % (worst, d.mean(axis=0)[worst]))
    print("stages with mean<0: %d / %d" % (int((d.mean(axis=0) < 0).sum()), k))
    print("sum of negative stage means: %+.3f" % d.mean(axis=0)[d.mean(axis=0) < 0].sum())


if __name__ == "__main__":
    main()
