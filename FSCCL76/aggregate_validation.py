#!/usr/bin/env python3
"""Aggregate FSCCL-76 30ep paired protocol validation.

Reads each run's summary.json, run_identity.json and task_index_audit.jsonl.
Refuses to aggregate a protocol if any expected run is missing, failed,
has the wrong identity, or has an audit error.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys

EXPECTED_BASE = {
    ("P1", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P2", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P3", "B0"): "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
    ("P1", "H6"): "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
    ("P2", "H6"): "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
    ("P3", "H6"): "a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4",
}
EXPECTED_ORDER = {
    "P1": "f6d9351e79d81d152bc787be2d81e584b87afe4f40539051f1981759dae7d3d4",
    "P2": "3fa848d6b7d4fa05ae03031b5cc3e64f69734af92f5c5090f8b5940c582d7297",
    "P3": "997a048a5344d216db0a03489cfdfd9b82e9353c7e9494f77f8d8bca56121c7e",
}
PROTOCOLS = {
    "P1": {"T": 10, "metric": "F9"},
    "P2": {"T": 10, "metric": "F9"},
    "P3": {"T": 20, "metric": "F20"},
}


def load(path: pathlib.Path) -> dict:
    with path.open() as f:
        return json.load(f)


def find_run(root: pathlib.Path, protocol: str, method: str, seed: int) -> pathlib.Path:
    hits = sorted(root.glob(f"{protocol}_{method}_*_s{seed}_*"))
    if len(hits) != 1:
        raise RuntimeError(f"{protocol} {method} s{seed}: expected 1 run, found {len(hits)}")
    return hits[0]


def check_run(protocol: str, method: str, seed: int, d: pathlib.Path) -> dict:
    summary = load(d / "summary.json")
    identity = load(d / "run_identity.json")
    expected = EXPECTED_BASE[(protocol, method)]
    errs = []
    if identity["base_config_hash"] != expected:
        errs.append(f"base hash {identity['base_config_hash']} != {expected}")
    if summary["base_config_hash"] != expected:
        errs.append(f"summary base hash {summary['base_config_hash']} != {expected}")
    if summary["class_order_csv_sha256"] != EXPECTED_ORDER[protocol]:
        errs.append("class order sha mismatch")
    if summary["T"] != PROTOCOLS[protocol]["T"] or summary["num_tasks"] != PROTOCOLS[protocol]["T"]:
        errs.append("T mismatch")
    if not summary.get("acc_tag_sha256"):
        errs.append("missing acc_tag sha")
    audit = d / "audit" / "task_index_audit.jsonl"
    if not audit.exists():
        errs.append("missing task audit")
        lines = []
    else:
        lines = [json.loads(line) for line in audit.read_text().splitlines() if line.strip()]
        if len(lines) != 2 * PROTOCOLS[protocol]["T"]:
            errs.append(f"task audit lines {len(lines)} != {2 * PROTOCOLS[protocol]['T']}")
        for rec in lines:
            if rec.get("errors"):
                errs.append(f"task audit error {rec.get('event')} t={rec.get('task')}: {rec['errors']}")
    if (d / "failure.json").exists():
        errs.append("failure.json present")
    if method == "H6" and protocol == "P3":
        rt = summary.get("task_proj_runtime") or {}
        if not rt.get("passed"):
            errs.append(f"task_proj runtime not passed: {rt}")
        if rt.get("task_proj") != 0.0:
            errs.append(f"task_proj != 0: {rt.get('task_proj')}")
    return {
        "protocol": protocol, "method": method, "seed": seed,
        "run": d.name, "errors": errs,
        "A_last": summary["A_last"], "A_inc": summary["A_inc"],
        "F9": summary.get("F9"), "F10": summary.get("F10"),
        "F19": summary.get("F19"), "F20": summary.get("F20"),
        "base_config_hash": identity["base_config_hash"],
        "final_config_hash": summary.get("final_config_hash"),
        "acc_tag_sha256": summary.get("acc_tag_sha256"),
        "task_proj_runtime": summary.get("task_proj_runtime"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()
    root = pathlib.Path(args.run_root)
    runs = []
    for protocol in PROTOCOLS:
        for method in ("B0", "H6"):
            for seed in (0, 1, 2):
                d = find_run(root, protocol, method, seed)
                runs.append(check_run(protocol, method, seed, d))
    any_error = [r for r in runs if r["errors"]]
    if any_error:
        print(json.dumps(any_error, indent=2))
        return 1
    rows = []
    for protocol in PROTOCOLS:
        metric = PROTOCOLS[protocol]["metric"]
        by_method = {}
        for method in ("B0", "H6"):
            vals = [r for r in runs if r["protocol"] == protocol and r["method"] == method]
            by_method[method] = {
                "A_last_mean": statistics.mean(r["A_last"] for r in vals),
                "A_inc_mean": statistics.mean(r["A_inc"] for r in vals),
                f"{metric}_mean": statistics.mean(r[metric] for r in vals),
                "seeds": {r["seed"]: {k: r[k] for k in ("A_last", "A_inc", metric)} for r in vals},
            }
        deltas = []
        for seed in (0, 1, 2):
            b = next(r for r in runs if r["protocol"] == protocol and r["method"] == "B0" and r["seed"] == seed)
            h = next(r for r in runs if r["protocol"] == protocol and r["method"] == "H6" and r["seed"] == seed)
            deltas.append({
                "seed": seed,
                "dA_last": h["A_last"] - b["A_last"],
                "dA_inc": h["A_inc"] - b["A_inc"],
                f"d{metric}": h[metric] - b[metric],
            })
        rows.append({
            "protocol": protocol, "T": PROTOCOLS[protocol]["T"], "metric": metric,
            "B0": by_method["B0"], "H6": by_method["H6"], "paired_deltas": deltas,
            "mean_delta": {
                "dA_last": statistics.mean(x["dA_last"] for x in deltas),
                "dA_inc": statistics.mean(x["dA_inc"] for x in deltas),
                f"d{metric}": statistics.mean(x[f"d{metric}"] for x in deltas),
            },
        })
    out = {"run_root": str(root), "runs": runs, "aggregate": rows}
    text = json.dumps(out, indent=2)
    if args.out:
        pathlib.Path(args.out).write_text(text + "\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
