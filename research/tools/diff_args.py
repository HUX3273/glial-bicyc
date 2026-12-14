"""Field-by-field diff of two runs' resolved namespaces (args-*.txt).

Used where the two arms live in unrelated directory trees (e.g. the archived
official 200ep baseline vs the H6 run), so the grouping-by-protocol tool cannot
pair them automatically.
"""
import glob
import json
import os
import sys

TREAT = {
    "approach", "lambda_bi", "lamb", "exp_name", "results_path", "gpu", "log",
    "apg_mode", "apg_beta", "apg_seed", "apg_stage", "apg_horizon_tasks", "apg_diag_path",
}


def load(d):
    if os.path.isdir(d):
        hits = sorted(glob.glob(os.path.join(d, "**", "args-*.txt"), recursive=True))
        if not hits:
            raise SystemExit("no args-*.txt under %s" % d)
        d = hits[0]
    return json.load(open(d)), d


def norm(v):
    if isinstance(v, list) and len(v) == 1:
        return norm(v[0])
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 12)
    if isinstance(v, str):
        try:
            return round(float(v), 12)
        except ValueError:
            return v.strip()
    return v


def main():
    a, pa = load(sys.argv[1])
    b, pb = load(sys.argv[2])
    print("A = %s" % pa)
    print("B = %s" % pb)
    keys = sorted(set(a) | set(b))
    ident, treat, unexp, absent = [], [], [], []
    for k in keys:
        if k not in a or k not in b:
            absent.append((k, a.get(k, "<ABSENT>"), b.get(k, "<ABSENT>")))
            continue
        va, vb = norm(a[k]), norm(b[k])
        if va == vb:
            ident.append(k)
        elif k in TREAT:
            treat.append((k, a[k], b[k]))
        else:
            unexp.append((k, a[k], b[k]))

    print("\nidentical: %d fields" % len(ident))
    print("  " + ", ".join(ident))
    print("\ntreatment (%d):" % len(treat))
    for k, va, vb in treat:
        print("  %-20s %r  vs  %r" % (k, va, vb))
    print("\nUNEXPLAINED (%d):" % len(unexp))
    for k, va, vb in unexp:
        print("  %-20s %r  vs  %r" % (k, va, vb))
    print("\nabsent in one side (%d):" % len(absent))
    for k, va, vb in absent:
        print("  %-20s %r  vs  %r" % (k, va, vb))
    print("\nVERDICT: %s" % ("ALIGNED on every shared field" if not unexp else "NOT ALIGNED"))


if __name__ == "__main__":
    main()
