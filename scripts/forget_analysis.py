import glob, json, os, statistics as st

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

def forgetting(d, T=10):
    """FACIL-style forgetting.

    FIELD SEMANTICS (verified 06:12 from the raw key dump):
        d[(round, task)]  --  key = (evaluation round, task being evaluated)
    so for task u, its accuracy history is d[(t,u)] for t = u..T-1.
    forgetting(u) = max_t acc[t,u] - acc[T-1,u]
    """
    vals = []
    for u in range(T - 1):
        seq = [d[(t, u)] for t in range(u, T) if (t, u) in d]
        if len(seq) != T - u:
            return None
        vals.append(max(seq) - d[(T - 1, u)])
    return st.fmean(vals), vals

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE) if os.path.basename(_HERE) == "scripts" else _HERE
_EV = os.path.join(_ROOT, "evidence", "runs")
runs = {
    "ours_s1993": os.path.join(_EV, "p0_200_s1993"),
    "ours_s1994": os.path.join(_EV, "p0_200_s1994"),
    "official_s1993": os.path.join(_EV, "official_cf_lbi1_s1993"),
    "official_s1994": os.path.join(_EV, "official_cf_lbi1_s1994"),
}
print("%-16s %8s %8s %8s %8s %8s" % ("run", "A_inc", "A_last", "Forget", "cur9", "t0_end"))
res = {}
for k, root in runs.items():
    d = tag(root)
    if len(d) != 55:
        print("%-16s incomplete (%d pairs)" % (k, len(d))); continue
    rows = [st.fmean([d[(t, u)] for u in range(t + 1)]) for t in range(10)]
    f = forgetting(d)
    res[k] = (st.fmean(rows), rows[-1], f[0])
    print("%-16s %8.2f %8.2f %8.2f %8.2f %8.2f" % (
        k, st.fmean(rows), rows[-1], f[0], d[(9, 9)], d[(9, 0)]))

print("\n=== forgetting per task (t=0..8) ===")
for k, root in runs.items():
    d = tag(root)
    if len(d) != 55: continue
    f = forgetting(d)
    print("%-16s %s" % (k.split("_")[0], ["%.1f" % x for x in f[1]]))

if len(res) == 4:
    print("\n=== mean over seeds ===")
    for who in ("ours", "official"):
        a = st.fmean([res[who + "_s1993"][0], res[who + "_s1994"][0]])
        b = st.fmean([res[who + "_s1993"][1], res[who + "_s1994"][1]])
        c = st.fmean([res[who + "_s1993"][2], res[who + "_s1994"][2]])
        print("%-10s A_inc=%.3f A_last=%.3f Forget=%.3f" % (who, a, b, c))
