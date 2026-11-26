import glob, json

def tag(root):
    g = glob.glob(root + "/**/raw_log-*.txt", recursive=True)
    if not g:
        return {}
    out = {}
    for line in open(sorted(g)[-1], errors="ignore"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("group") == "test" and r.get("name") == "acc_tag":
            out[(int(r["task"]), int(r["iter"]))] = float(r["value"])
    return out

import os
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE) if os.path.basename(_HERE) == "scripts" else _HERE
_EV = os.path.join(_ROOT, "evidence", "runs")
A = os.path.join(_EV, "p0_200_s1994")
B = os.path.join(_EV, "official_cf_lbi1_s1994")
a, b = tag(A), tag(B)
print("pairs ours=%d official=%d" % (len(a), len(b)))
print("\n=== per-task accuracy on the CURRENT task (diagonal, t==u) ===")
print("%4s %8s %8s %8s" % ("task", "ours", "official", "diff"))
for t in range(10):
    if (t, t) in a and (t, t) in b:
        print("%4d %8.2f %8.2f %+8.2f" % (t, a[(t, t)], b[(t, t)], a[(t, t)] - b[(t, t)]))

print("\n=== task0 retention over time (.0 column) ===")
print("%4s %8s %8s %8s" % ("iter", "ours", "official", "diff"))
for u in range(10):
    if (0, u) in a and (0, u) in b:
        print("%4d %8.2f %8.2f %+8.2f" % (u, a[(0, u)], b[(0, u)], a[(0, u)] - b[(0, u)]))

print("\n=== row means (A_inc trajectory) ===")
print("%4s %8s %8s %8s" % ("task", "ours", "official", "diff"))
for t in range(10):
    va = [a[(t, u)] for u in range(t + 1) if (t, u) in a]
    vb = [b[(t, u)] for u in range(t + 1) if (t, u) in b]
    if len(va) == t + 1 and len(vb) == t + 1:
        ma, mb = sum(va) / len(va), sum(vb) / len(vb)
        print("%4d %8.2f %8.2f %+8.2f" % (t, ma, mb, ma - mb))
