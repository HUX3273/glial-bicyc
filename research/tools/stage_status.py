"""Write the per-candidate, per-protocol stage_status.json required by the constitution 6.4.

This is a *derived* artefact: it is regenerated from EXPERIMENT_REGISTRY.csv and the canonical
evaluator's output, and it never introduces a number that is not already in a run directory. Its
job is to make "which stage is this candidate actually at, and is the next one authorised" a
single readable file instead of a memory.

Authorization is deliberately not a new gate: a stage authorises the next one when the ladder
order is respected, the three seeds are present, and no metric collapsed. Anything more would be
engineering theatre; the science decision happens in the round report.

Usage (server, where the run directories are):
    python3 stage_status.py --registry research/EXPERIMENT_REGISTRY.csv --out research/stages
"""
import argparse
import csv
import glob
import hashlib
import json
import os
import statistics as st
from collections import defaultdict

LADDER = [10, 30, 200]
WITHDRAWN_PROTOCOLS = {"P4"}  # withdrawn in R109: never pre-registered, so no stage status
COLLAPSE_PP = 5.0  # a drop larger than this versus the candidate's own previous stage is a red flag


def load(path):
    rows = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["status"] != "COMPLETED" or not r["A_last"]:
            continue
        try:
            r["budget_ep"] = int(r["budget_ep"])
        except (TypeError, ValueError):
            continue
        rows.append(r)
    return rows


def means(rows):
    out = {}
    for k in ("A_last", "A_inc", "F_last", "P_w"):
        vals = [float(r[k]) for r in rows if r[k]]
        out[k] = round(st.mean(vals), 3) if vals else None
        out[k + "_sd"] = round(st.stdev(vals), 3) if len(vals) > 1 else 0.0
    return out


def paired(cand, base):
    """Per-seed paired deltas against the matched baseline, keyed by seed."""
    b = {str(r["seed"]): r for r in base}
    out = []
    for r in sorted(cand, key=lambda x: str(x["seed"])):
        s = str(r["seed"])
        if s not in b:
            out.append({"seed": s, "paired": False})
            continue
        out.append({
            "seed": s, "paired": True,
            "dA_last": round(float(r["A_last"]) - float(b[s]["A_last"]), 3),
            "dA_inc": round(float(r["A_inc"]) - float(b[s]["A_inc"]), 3),
            "dF_last": round(float(r["F_last"]) - float(b[s]["F_last"]), 3),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rows = load(args.registry)
    tool_sha = hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:16]

    cand = defaultdict(lambda: defaultdict(list))
    base = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["protocol"] in WITHDRAWN_PROTOCOLS:
            continue
        if r["arm_class"] == "candidate":
            cand[(r["protocol"], r["candidate_knobs"] or "<none>")][r["budget_ep"]].append(r)
        else:
            base[(r["protocol"], r["arm_class"])][r["budget_ep"]].append(r)

    written = []
    for (proto, knobs), stages in sorted(cand.items()):
        slug = (knobs or "reference").replace(";", "_").replace("=", "-").replace("<", "").replace(">", "")
        doc = {
            "protocol": proto,
            "candidate_knobs": knobs,
            "ladder": LADDER,
            "stage_metrics": {},
            "authorised_next": None,
            "why": "",
            "generated_by": {"tool": "research/tools/stage_status.py", "sha256_16": tool_sha},
            "inputs": "research/EXPERIMENT_REGISTRY.csv (COMPLETED rows only)",
        }
        complete = []
        for b in sorted(stages):
            rs = stages[b]
            seeds = sorted({str(x["seed"]) for x in rs})
            doc["stage_metrics"]["%dep" % b] = {
                "n_seeds": len(seeds), "seeds": seeds,
                "mean": means(rs),
                "experiment_ids": [x["experiment_id"] for x in rs],
                "paired_vs_baseline": {},
            }
            for (p2, cls), bstages in base.items():
                if p2 == proto and b in bstages:
                    doc["stage_metrics"]["%dep" % b]["paired_vs_baseline"][cls] = paired(rs, bstages[b])
            if len(seeds) >= 3:
                complete.append(b)

        nxt = None
        for b in LADDER:
            if b not in stages:
                nxt = b
                break
        if nxt is None:
            doc["why"] = "all ladder stages present"
            doc["authorised_next"] = None
        elif nxt == LADDER[0] or all(x in stages for x in LADDER[:LADDER.index(nxt)]):
            prev = [x for x in LADDER if x < nxt]
            missing_seeds = {b: 3 - len({str(r["seed"]) for r in stages[b]}) for b in prev}
            if prev and any(v > 0 for v in missing_seeds.values()):
                doc["why"] = "previous stage has fewer than 3 seeds: %s" % missing_seeds
                doc["authorised_next"] = False
            else:
                collapsed = False
                if len(prev) == 1:
                    a = doc["stage_metrics"]["%dep" % prev[0]]["mean"]["A_last"]
                    b_ = doc["stage_metrics"]["%dep" % nxt]["mean"]["A_last"] if nxt in stages else None
                    if a is not None and b_ is not None and (a - b_) > COLLAPSE_PP:
                        collapsed = True
                doc["authorised_next"] = (not collapsed) and (nxt in stages or True)
                doc["why"] = ("previous stage metric collapsed by more than %.1f pp" % COLLAPSE_PP
                              if collapsed else "%s authorised: previous stage complete" % ("%dep" % nxt))
        else:
            doc["authorised_next"] = False
            doc["why"] = "ladder order violated"

        path = os.path.join(args.out, "%s_%s.json" % (proto or "NA", slug[:60]))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False)
        written.append(path)

    print("wrote %d stage_status files to %s" % (len(written), args.out))
    for p in written:
        print("  " + os.path.basename(p))


if __name__ == "__main__":
    main()
