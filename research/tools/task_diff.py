"""Per-task comparison of a candidate against the reference and the baseline.

Usage: python task_diff.py <cand_summary.json> <ref_summary.json> <b0_summary.json>

All three summaries must be the same protocol and seed. Prints the final accuracy,
peak accuracy and forgetting per task with both paired deltas, so the location of a
change (early / mid / late tasks) and its nature (peak vs forgetting) are visible.
"""
import json
import sys


def mat(d):
    m = d["matrix"]
    if max(max(r) for r in m) <= 1.5:
        m = [[v * 100 for v in r] for r in m]
    return m


def stats(m):
    k = len(m)
    peak = [max(m[j][i] for j in range(i, k)) for i in range(k)]
    fin = [m[k - 1][i] for i in range(k)]
    fog = [max(0.0, peak[i] - fin[i]) for i in range(k)]
    return peak, fin, fog


c, r, b = [json.load(open(p)) for p in sys.argv[1:4]]
cm, rm, bm = mat(c), mat(r), mat(b)
K = len(cm)
cp, cf, cg = stats(cm)
rp, rf, rg = stats(rm)
bp, bf, bg = stats(bm)

print("protocol=%s seed=%s" % (c.get("protocol"), c.get("seed")))
print("%-5s %8s %8s %8s %9s %9s %9s %9s" %
      ("task", "fin_c", "fin_r", "fin_b", "d(c-r)", "d(c-b)", "dfog(c-r)", "dfog(c-b)"))
for i in range(K):
    print("%-5d %8.2f %8.2f %8.2f %+9.2f %+9.2f %+9.2f %+9.2f" % (
        i, cf[i], rf[i], bf[i], cf[i] - rf[i], cf[i] - bf[i], cg[i] - rg[i], cg[i] - bg[i]))

def mn(x):
    return sum(x) / len(x)

print()
print("means  fin: cand %.3f  ref %.3f  b0 %.3f" % (mn(cf), mn(rf), mn(bf)))
print("means  fog: cand %.3f  ref %.3f  b0 %.3f" % (mn(cg), mn(rg), mn(bg)))
print("peak   fog: cand %.3f  ref %.3f  b0 %.3f" % (mn(cp), mn(rp), mn(bp)))
print()
print("A_last delta vs b0: cand %+.3f  ref %+.3f" % (mn(cf) - mn(bf), mn(rf) - mn(bf)))
print("F_last delta vs b0: cand %+.3f  ref %+.3f  (negative is better)" % (mn(cg) - mn(bg), mn(rg) - mn(bg)))
print("peak   delta vs b0: cand %+.3f  ref %+.3f" % (mn(cp) - mn(bp), mn(rp) - mn(bp)))
cross = [i for i in range(K) if (cg[i] - rg[i]) > 0.5]
print("\ntasks where the candidate forgets MORE than the reference (>0.5 pp):", cross)
