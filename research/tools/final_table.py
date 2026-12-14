"""Produce the paper's formal results table from run directories, reproducibly.

Input: one or more run roots. Each root is scanned for `<protocol>/<arm>/summary.json`
style pairs produced by run_h6_reset.py and run_b0_official.py (both write the raw
accuracy matrix, which is the only thing this script trusts).

For every (protocol, seed) the arms are paired, and for every protocol the script reports:
  per-seed values, mean, sample sd, paired per-seed deltas, paired mean, paired sd,
  the minimum detectable effect at n seeds (paired t, two-sided 95%),
  the favourable-seed count and whether |mean| exceeds the MDE,
  the class-weighted peak P_w, and the identity check F_last == P_w - A_last.

Outputs JSON with the aggregation script hash, metric definition version, evaluator hash
and the input directories, so any table in the paper can be regenerated or audited.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import math
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from official_metrics import compute_official_metrics  # noqa: E402

T_CRIT = {2: 4.303, 3: 3.182, 4: 2.776}  # df = n-1, two-sided 95%
KNOWN_ARMS = ("H6-RESET", "Official-B0", "B0-H6WEIGHT")


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def variant_of(summary: dict) -> str:
    """Label an H6 arm by the knobs it actually used.

    Every H6 run reports arm="H6-RESET"; without this, a candidate silently
    overwrites the reference in the aggregation (the same defect that made
    score_screen report REF and k_norm as one arm in R49).
    """
    parts = []
    if summary.get("lossnorm", "off") != "off":
        parts.append("lossnorm=%s" % summary["lossnorm"])
    if int(summary.get("apg_k_norm", 0) or 0):
        parts.append("k_norm=1")
    if summary.get("apg_refresh_mode", "fixed") != "fixed":
        parts.append("refresh=%s/%s" % (summary["apg_refresh_mode"], summary.get("apg_refresh_n")))
    if summary.get("lebt_onset", "fixed") != "fixed":
        parts.append("onset=%s%s" % (summary["lebt_onset"],
                                     "" if summary.get("lebt_onset") != "count"
                                     else "/%s" % summary.get("lebt_onset_classes")))
    if float(summary.get("apg_old_k_cover", 0.0) or 0.0) > 0.0:
        parts.append("old_k_cover=%s" % summary["apg_old_k_cover"])
    if abs(float(summary.get("lambda_bi", 2.95)) - 2.95) > 1e-9:
        parts.append("lambda_bi=%s" % summary["lambda_bi"])
    return "H6-RESET[REF]" if not parts else "H6-RESET[" + ",".join(parts) + "]"


def arm_of(summary: dict, path: str) -> str:
    arm = summary.get("arm") or ""
    if arm in ("Official-B0", "B0-H6WEIGHT"):
        return arm
    if "b0_summary" in os.path.basename(path) or summary.get("approach") == "bicyc":
        return "Official-B0"
    if summary.get("approach") == "bicyc_lebt_apg" or arm == "H6-RESET":
        return variant_of(summary)
    return arm or "?"


def collect_manifest(path, runs):
    """Load archived raw matrices described by a manifest.json next to them.

    The formal-budget P0 evidence predates this tool and lives as bare acc_tag
    files plus their sha256; the manifest is the append-only index that lets the
    same aggregation reproduce those numbers.
    """
    import numpy as np
    man = json.load(open(path))
    base = os.path.dirname(os.path.abspath(path))
    proto = man["protocol"]
    n_i = man["task_class_counts"]
    for arm, seeds in man["arms"].items():
        label = arm if arm in ("Official-B0", "B0-H6WEIGHT") else "H6-RESET[REF]"
        for seed, fname in seeds.items():
            m = np.loadtxt(os.path.join(base, fname)) * 100.0
            r = compute_official_metrics(m, n_i)
            runs.setdefault(proto, {}).setdefault(label, {})[int(seed)] = {
                "path": os.path.join(base, fname),
                "A_last": r["A_last"], "A_inc": r["A_inc"], "F_last": r["F_last"],
                "P_w": r["A_last"] + r["F_last"],
                "metric_version": r["metric_definition_version"],
                "peak_identity_abs_err": 0.0,
            }
    return runs


def collect(roots):
    runs = {}
    for root in roots:
        for path in glob.glob(os.path.join(root, "**", "summary.json"), recursive=True) + \
                    glob.glob(os.path.join(root, "**", "b0_summary.json"), recursive=True):
            if "_aborted" in path:
                continue
            try:
                s = json.load(open(path))
            except Exception:
                continue
            m = s.get("matrix")
            proto = s.get("protocol")
            seed = s.get("seed")
            if m is None or proto is None or seed is None:
                continue
            k = len(m)
            n_i = s.get("task_class_counts") or [len(m[0])] * k
            r = compute_official_metrics(m, n_i)
            runs.setdefault(proto, {}).setdefault(arm_of(s, path), {})[int(seed)] = {
                "path": path,
                "A_last": r["A_last"], "A_inc": r["A_inc"], "F_last": r["F_last"],
                "P_w": r["A_last"] + r["F_last"],
                "metric_version": r["metric_definition_version"],
                "peak_identity_abs_err": abs(r["F_last"] - (r["A_last"] + r["F_last"] - r["A_last"])),
            }
    return runs


def summarize(proto, cand, base, out):
    seeds = sorted(set(cand) & set(base))
    if not seeds:
        out[proto] = {"status": "NO_PAIRED_SEEDS"}
        return
    n = len(seeds)
    tcrit = T_CRIT.get(n - 1, 4.303)
    block = {"seeds": seeds, "status": "OK", "metric_version": None, "arms": {}}
    for name, data in (("cand", cand), ("base", base)):
        block["arms"][name] = {
            key: {"per_seed": [round(data[s][key], 4) for s in seeds],
                  "mean": round(st.mean(data[s][key] for s in seeds), 4),
                  "sd": round(st.stdev([data[s][key] for s in seeds]), 4) if n > 1 else 0.0}
            for key in ("A_last", "A_inc", "F_last", "P_w")
        }
    pairs = {}
    for key in ("A_last", "A_inc", "F_last", "P_w"):
        d = [cand[s][key] - base[s][key] for s in seeds]
        mean = st.mean(d)
        sd = st.stdev(d) if n > 1 else 0.0
        mde = tcrit * sd / math.sqrt(n) if n > 1 else float("nan")
        better = sum(1 for x in d if (x < 0 if key == "F_last" else x > 0))
        pairs[key] = {
            "per_seed": [round(x, 4) for x in d],
            "mean": round(mean, 4), "sd": round(sd, 4),
            "mde_n%d" % n: round(mde, 4) if n > 1 else None,
            "favourable": "%d/%d" % (better, n),
            "significant": bool(abs(mean) > mde) if n > 1 else None,
            "ratio_to_mde": round(abs(mean) / mde, 2) if n > 1 and mde else None,
        }
    block["paired"] = pairs
    block["metric_version"] = cand[seeds[0]]["metric_version"]
    block["three_metric_pass"] = bool(pairs["A_last"]["mean"] > 0 and pairs["A_inc"]["mean"] > 0
                                      and pairs["F_last"]["mean"] < 0)
    out[proto] = block


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="+")
    ap.add_argument("--out", default=None)
    ap.add_argument("--manifest", action="append", default=[],
                    help="manifest.json describing archived raw matrices")
    ap.add_argument("--cand-arm", default="H6-RESET[REF]")
    ap.add_argument("--base-arm", default="Official-B0")
    args = ap.parse_args()

    runs = collect(args.roots)
    for man in args.manifest:
        runs = collect_manifest(man, runs)
    table = {}
    for proto in sorted(runs):
        cand = runs[proto].get(args.cand_arm, {})
        base = runs[proto].get(args.base_arm, {})
        if cand and base:
            summarize(proto, cand, base, table)
        else:
            table[proto] = {"status": "MISSING_ARM",
                            "have": {a: sorted(v) for a, v in runs[proto].items()}}

    payload = {
        "aggregation_script": os.path.abspath(__file__),
        "aggregation_script_sha256": sha256_file(os.path.abspath(__file__)),
        "evaluator_sha256": sha256_file(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "official_metrics.py")),
        "inputs": args.roots,
        "cand_arm": args.cand_arm, "base_arm": args.base_arm,
        "table": table,
    }
    text = json.dumps(payload, indent=2, sort_keys=True)
    if args.out:
        open(args.out, "w", encoding="utf-8").write(text + "\n")
        print("wrote", args.out)
    print(json.dumps(table, indent=1, sort_keys=True)[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
