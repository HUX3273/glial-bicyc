#!/usr/bin/env python3
"""R330 Stage 1 verification: six instrumented 30ep identity canary cells."""
import glob
import hashlib
import json
import os
import sys

import numpy as np

ROOT = "/data/hxz/fsccl74_h6_autoresearch"
sys.path.insert(0, os.path.join(ROOT, "repo_r330_final", "src"))
from official_metrics import compute_official_metrics  # noqa: E402

CELLS = [
    ("P0", "B0-H6WEIGHT", "runs/R330_B0H6WEIGHT_P0_s0b",
     "runs/BASELINE30_MATCHED_20261215/B0-H6WEIGHT-P0_s0_73c9717621cf_B0H6W30P0"),
    ("P0", "C016", "runs/R330_H6_C016_P0_s0b",
     "runs/C016_STAGE30_P0_R325/H6-RESET_s0_c9044ed1e9f9_5b7fdcd69de8_C016S30P0"),
    ("P0", "C017", "runs/R330_H6_C017_P0_s0b",
     "runs/C017_STAGE30_P0_R328/H6-RESET_s0_1a0018651faa_64077eaefdd8_C017S30P0"),
    ("P3", "B0-H6WEIGHT", "runs/R330_B0H6WEIGHT_P3_s0b",
     "runs/BASELINE30_MATCHED_P3_20261215/B0-H6WEIGHT-P3_s0_73c9717621cf_B0H6W30P3"),
    ("P3", "C016", "runs/R330_H6_C016_P3_s0b",
     "runs/C016_STAGE30_P3_R325/H6-RESET_s0_c9044ed1e9f9_5b7fdcd69de8_C016S30P3"),
    ("P3", "C017", "runs/R330_H6_C017_P3_s0b",
     "runs/C017_STAGE30_P3_R328/H6-RESET_s0_1a0018651faa_64077eaefdd8_C017S30P3"),
]
REQUIRED = {"model_state", "old_model_state", "criterion_state", "criterion_meta",
            "backbone_distiller_state", "backbone_adapter_state", "transport_adapter_state",
            "stats_pre", "stats_post", "covs_inverted", "router", "probe_current",
            "probe_old", "loss_flags"}


def load_metrics(run_dir):
    for name in ("summary.json", "b0_summary.json"):
        p = os.path.join(run_dir, name)
        if os.path.isfile(p):
            s = json.load(open(p))
            acc = s["acc_tag"]
            acc_abs = acc if os.path.isabs(acc) else os.path.join(run_dir, acc)
            M = np.loadtxt(acc_abs) * 100.0
            K = 10 if s["num_tasks"] == 10 else 20
            counts = [s["nc_first_task"]] * K
            c = compute_official_metrics(M, counts)
            return {"A_last": c["A_last"], "A_inc": c["A_inc"], "F_last": c["F_last"],
                    "P_w": c["A_last"] + c["F_last"], "matrix": np.asarray(c["accuracy_matrix"], dtype=float),
                    "sha": hashlib.sha256(open(acc_abs, "rb").read()).hexdigest(),
                    "summary_match": all(abs(c[k] - s[k]) < 1e-8 for k in ("A_last", "A_inc", "F_last")),
                    "arm": s.get("arm")}
    raise RuntimeError("no summary in " + run_dir)


def bundle_check(dump, K):
    out = {"tasks": {}, "complete": True, "errors": []}
    for t in range(K):
        td = os.path.join(dump, f"task{t:02d}")
        mp = os.path.join(td, "manifest.json")
        if not os.path.isfile(mp):
            out["complete"] = False
            out["errors"].append(f"task{t}:no_manifest")
            continue
        m = json.load(open(mp))
        have = {n.split(".")[0] for n in m["files"]}
        miss = sorted(REQUIRED - have)
        bad_sha = []
        for name, rec in m["files"].items():
            p = os.path.join(td, name)
            if not os.path.isfile(p) or hashlib.sha256(open(p, "rb").read()).hexdigest() != rec["sha256"]:
                bad_sha.append(name)
        ok = bool(m.get("complete")) and not miss and not bad_sha
        out["tasks"][t] = {"complete": ok, "missing": miss, "bad_sha": bad_sha,
                           "n_files": len(m["files"]), "errors": m.get("errors", [])[:3]}
        out["complete"] = out["complete"] and ok
    return out


results = {}
all_ok = True
for pr, arm, rel, orig_rel in CELLS:
    run_root = os.path.join(ROOT, rel)
    dirs = [d for d in glob.glob(os.path.join(run_root, "*"))
            if os.path.isfile(os.path.join(d, "summary.json"))
            or os.path.isfile(os.path.join(d, "b0_summary.json"))]
    if len(dirs) != 1:
        print(pr, arm, "FAILED: expected exactly one summary dir, got", len(dirs))
        all_ok = False
        continue
    d = dirs[0]
    new = load_metrics(d)
    orig = load_metrics(os.path.join(ROOT, orig_rel))
    dump = os.path.join(run_root, "tals")
    bun = bundle_check(dump, 10 if pr == "P0" else 20)
    diffs = {k: new[k] - orig[k] for k in ("A_last", "A_inc", "F_last", "P_w")}
    max_cell = float(np.max(np.abs(new["matrix"] - orig["matrix"])))
    ident = max_cell <= 0.05 and all(abs(diffs[k]) <= 0.03 for k in ("A_last", "A_inc", "F_last"))
    rec = None
    rp = os.path.join(d, "run_record.json")
    if os.path.isfile(rp):
        rec = json.load(open(rp))
    identp = None
    ip = os.path.join(d, "identity_audit.json")
    if os.path.isfile(ip):
        identp = json.load(open(ip))
    ok = new["summary_match"] and bun["complete"] and ident
    all_ok = all_ok and ok
    results[f"{pr}_{arm}"] = {
        "run_dir": d, "new": new, "original": orig, "diffs": diffs,
        "max_cellwise_diff_pp": max_cell, "identity_canary_pass": ident,
        "bundle": bun, "ok": ok,
        "commit": rec.get("commit") if rec else None,
        "source_manifest": rec.get("source_manifest_sha256") if rec else None,
        "candidate_keys": identp.get("candidate_keys") if identp else None,
        "digest": identp.get("launch_env_glia_digest")[:16] if identp else None,
    }
    print(f"{pr:2} {arm:13} ok={ok} metrics_match={new['summary_match']} bundles={bun['complete']} "
          f"canary={ident} max_cell={max_cell:.4f}pp dA={diffs['A_last']:+.4f} "
          f"dI={diffs['A_inc']:+.4f} dF={diffs['F_last']:+.4f} sha={new['sha'][:12]}")
    if not bun["complete"]:
        print("   bundle problems:", {t: v for t, v in bun["tasks"].items() if not v["complete"]})

print("ALL_OK:", all_ok)
json.dump(results, open("/tmp/r330_stage1_verify.json", "w"), indent=1)
print("wrote /tmp/r330_stage1_verify.json")
