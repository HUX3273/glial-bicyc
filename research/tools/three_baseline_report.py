"""Three-baseline comparison for one candidate, so no scorecard can be misread.

Usage: python three_baseline_report.py <protocol>

Baselines:
  aligned   - the hyperparameter-matched official BiCyc (approach=bicyc, lambda_bi 2.95, LEBT/APG
              off, every other field identical).  THIS IS THE ACCEPTANCE BASELINE.
  official  - the paper-default official BiCyc (lambda_bi 5.0).  Reference point only: it is
              easier to beat, and grading against it is the error R137 withdrew.
  frozen    - H6-RESET with its frozen onset (task index 5)
Candidate in this report: the same H6 with the knowledge-based onset (20 class engrams).
All values are recomputed from raw matrices with the one evaluator.

NOTE 2026-12-14: kept for the three-arm view, but `final_verdict.py --baseline aligned` is the
tool of record for any verdict; it is the one that prints the acceptance verdict per protocol.
"""
import glob
import json
import math
import os
import statistics as st
import sys

R = "/data/hxz/fsccl74_h6_autoresearch"
G = os.path.join(R, "gate0_canonical_20261213")
sys.path.insert(0, G)
from official_metrics import compute_official_metrics  # noqa: E402

PROTO = sys.argv[1] if len(sys.argv) > 1 else "P0"


def m_of_matrix(m, n_i):
    r = compute_official_metrics(m, n_i)
    return {"A_last": r["A_last"], "A_inc": r["A_inc"], "F_last": r["F_last"],
            "P_w": r["A_last"] + r["F_last"]}


def from_txt(path):
    rows = [[float(x) * 100 for x in line.split()] for line in open(path) if line.strip()]
    return m_of_matrix(rows, [len(rows[0])] * len(rows))


def load_summaries(root, tag_sub, arm_filter=None):
    out = {}
    for p in glob.glob(os.path.join(root, tag_sub, "summary.json")) + \
             glob.glob(os.path.join(root, tag_sub, "b0_summary.json")):
        if "_aborted" in p:
            continue
        s = json.load(open(p))
        if s.get("protocol") != PROTO or s.get("matrix") is None:
            continue
        if arm_filter and arm_filter not in (s.get("arm") or ""):
            continue
        m = s["matrix"]
        if max(max(r) for r in m) <= 1.5:
            m = [[v * 100 for v in r] for r in m]
        out[int(s["seed"])] = m_of_matrix(m, s.get("task_class_counts") or [len(m[0])] * len(m))
    return out


arms = {}
if PROTO == "P0":
    base = os.path.join(R, "repo", "research", "gate0", "acc_tag")
    arms["official"] = {s: from_txt(os.path.join(base, "B0_s%d.txt" % s)) for s in (0, 1, 2)}
    arms["frozen"] = {s: from_txt(os.path.join(base, "H6-RESET_s%d.txt" % s)) for s in (0, 1, 2)}
    arms["aligned"] = {}
    for p in glob.glob(os.path.join(R, "runs", "B0H6W_200ep_20261213", "*", "b0_summary.json")):
        if "_aborted" in p:
            continue
        s = json.load(open(p))
        m = s["matrix"]
        if max(max(r) for r in m) <= 1.5:
            m = [[v * 100 for v in r] for r in m]
        arms["aligned"][int(s["seed"])] = m_of_matrix(m, s.get("task_class_counts") or [10] * 10)
    arms["candidate"] = load_summaries(os.path.join(R, "runs", "UNIV20_200ep_20261214"), "*U20P0")
else:
    arms["official"] = load_summaries(os.path.join(R, "runs", "P3_200ep_20261214"), "*B0200P3")
    arms["frozen"] = load_summaries(os.path.join(R, "runs", "P3_200ep_20261214"), "*H6REF200P3")
    arms["aligned"] = load_summaries(os.path.join(R, "runs", "ALIGNED200_P3_20261214"), "*ALIGNP3200")
    arms["candidate"] = load_summaries(os.path.join(R, "runs", "UNIV20_200ep_20261214"), "*U20P3")

print("protocol", PROTO, "  (values from raw matrices, Eq.27)\n")
names = ["official", "aligned", "frozen", "candidate"]
print("%-10s %8s %8s %8s %8s   seeds" % ("arm", "A_last", "A_inc", "F_last", "P_w"))
for nm in names:
    d = arms.get(nm) or {}
    if not d:
        print("%-10s %8s %8s %8s %8s   (absent)" % (nm, "-", "-", "-", "-"))
        continue
    ss = sorted(d)
    print("%-10s %8.3f %8.3f %8.3f %8.3f   %s" % (
        nm, st.mean(d[s]["A_last"] for s in ss), st.mean(d[s]["A_inc"] for s in ss),
        st.mean(d[s]["F_last"] for s in ss), st.mean(d[s]["P_w"] for s in ss), ss))

C = arms.get("candidate") or {}
for ref in ("official", "aligned", "frozen"):
    B = arms.get(ref) or {}
    shared = sorted(set(C) & set(B))
    if not shared:
        print("\ncandidate vs %s: no paired seeds" % ref)
        continue
    tag = "  <-- ACCEPTANCE BASELINE" if ref == "aligned" else "  (reference only)"
    print("\ncandidate - %s (paired, n=%d)%s:" % (ref, len(shared), tag))
    for key in ("A_last", "A_inc", "F_last"):
        d = [C[s][key] - B[s][key] for s in shared]
        mean = st.mean(d)
        sd = st.stdev(d) if len(d) > 1 else 0.0
        mde = 4.303 * sd / math.sqrt(len(d)) if len(d) > 1 else float("nan")
        fav = sum(1 for x in d if (x < 0 if key == "F_last" else x > 0))
        print("  %-7s %s mean %+.3f sd %.3f mde %.3f fav %d/%d sig %s" % (
            key, ["%+.2f" % x for x in d], mean, sd, mde, fav, len(d),
            abs(mean) > mde if len(d) > 1 else "n/a"))
