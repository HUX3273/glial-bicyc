#!/usr/bin/env python3
"""R357: compact collapse decomposition summary (10ep seed0 -> 30ep 3-seed mean)."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "research", "r357_forensics", "outputs")
a = json.load(open(os.path.join(OUT, "r357_analysis.json")))
x = json.load(open(os.path.join(OUT, "r357_extra.json")))
res = {}
for proto in ("P0", "P3"):
    d10 = a["decomposition"][f"10ep_{proto}"]
    d30 = a["decomposition"][f"30ep_{proto}"]["mean"]
    rows = {}
    for k, key10, key30 in (("A_last", "total_ON_minus_B0_A_last", "total"),
                            ("A_inc", "total_ON_minus_B0_A_inc", "total"),
                            ("F_last", "total_ON_minus_B0_F_last", "total")):
        t10, b10, p10 = d10[key10], d10["base_CTRL_minus_B0_" + k], d10["probe_ON_minus_CTRL_" + k]
        t30, b30, p30 = d30[k]["total"], d30[k]["base"], d30[k]["probe"]
        dt, db, dp = t30 - t10, b30 - b10, p30 - p10
        rows[k] = {"total_10": t10, "total_30": t30, "total_change": dt,
                   "base_10": b10, "base_30": b30, "base_change": db,
                   "probe_10": p10, "probe_30": p30, "probe_change": dp,
                   "base_share_of_change": (db / dt) if abs(dt) > 1e-9 else None,
                   "probe_share_of_change": (dp / dt) if abs(dt) > 1e-9 else None}
    # immediate forgetting
    i10 = x["immediate_forgetting"][f"10ep_{proto}"]
    i30 = x["immediate_forgetting"][f"30ep_{proto}"]["mean"]
    dt, db, dp = i30["total"] - i10["total"], i30["base"] - i10["base"], i30["probe"] - i10["probe"]
    rows["immediate_forgetting"] = {"total_10": i10["total"], "total_30": i30["total"], "total_change": dt,
                                    "base_10": i10["base"], "base_30": i30["base"], "base_change": db,
                                    "probe_10": i10["probe"], "probe_30": i30["probe"], "probe_change": dp,
                                    "base_share_of_change": (db / dt) if abs(dt) > 1e-9 else None,
                                    "probe_share_of_change": (dp / dt) if abs(dt) > 1e-9 else None}
    res[proto] = rows
json.dump(res, open(os.path.join(OUT, "collapse_summary.json"), "w"), indent=1, sort_keys=True)
for proto in ("P0", "P3"):
    print("===", proto)
    for k, r in res[proto].items():
        print(f"  {k:20s} total {r['total_10']:+.3f}->{r['total_30']:+.3f} (Δ{r['total_change']:+.3f}) | base {r['base_10']:+.3f}->{r['base_30']:+.3f} (Δ{r['base_change']:+.3f}, {r['base_share_of_change']*100:+.0f}%) | probe {r['probe_10']:+.3f}->{r['probe_30']:+.3f} (Δ{r['probe_change']:+.3f}, {r['probe_share_of_change']*100:+.0f}%)")
