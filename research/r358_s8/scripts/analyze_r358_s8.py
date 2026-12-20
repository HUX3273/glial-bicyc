#!/usr/bin/env python3
"""R358 Section-8: aggregate canonical metrics + telemetry A/B/C/D from 4 runs."""
import csv, glob, json, os, sys
from collections import defaultdict
import numpy as np

BASE = "/data/hxz/fsccl74_h6_autoresearch"
RUNS = os.path.join(BASE, "r358_s8_runs")
REPO = os.path.join(BASE, "repo_r358_s8")
OUT = os.path.join(RUNS, "outputs")
os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(REPO, "src"))
from official_metrics import compute_official_metrics

man = json.load(open(os.path.join(RUNS, "manifest_all.json")))


def read_jsonl(path):
    if not os.path.isfile(path):
        return []
    return [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]


def write_csv(path, rows):
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)


def q(vals, p):
    return float(np.quantile(vals, p)) if vals else None

summary = {"runs": {}, "semantics_by_task": [], "semantics_by_old_class": [],
           "boundary_by_task": [], "identity": []}
sem_groups = defaultdict(list)
sem_class_groups = defaultdict(list)

for rec in man:
    tag = rec["tag"]; proto = rec["protocol"]; arm = rec["rapg"]
    run_dir = rec["run_dir"]; diag = rec["diag_dir"]
    r = {"tag": tag, "protocol": proto, "rapg": arm, "rc": rec["rc"],
         "elapsed_sec": rec["elapsed_sec"], "gpu": rec["gpu"], "run_dir": run_dir,
         "diag_dir": diag, "cmd": rec["cmd"]}
    # identity
    for fn, key in (("run_record.json", "run_record"), ("source_manifest.json", "source_manifest"),
                    ("config_hash.json", "config_hash"), ("summary.json", "summary"),
                    ("env.json", "env")):
        p = os.path.join(run_dir or "", fn)
        r[key] = json.load(open(p)) if os.path.isfile(p) else None
    accs = glob.glob(os.path.join(run_dir or "", "**", "acc_tag-*.txt"), recursive=True)
    accs.sort(key=os.path.getmtime)
    r["acc_tag_path"] = accs[-1] if accs else None
    if accs:
        mat = (np.loadtxt(accs[-1]) * 100.0).tolist()
        nc = 10 if proto == "P0" else 5
        met = compute_official_metrics(mat, [nc] * (10 if proto == "P0" else 20))
        r["matrix"] = mat
        r["A_last"] = met["A_last"]; r["A_inc"] = met["A_inc"]; r["F_last"] = met["F_last"]
        r["acc_tag_sha256"] = r["summary"].get("acc_tag_sha256") if r["summary"] else None
    summary["runs"][tag] = r
    summary["identity"].append({
        "tag": tag, "protocol": proto, "rapg": arm, "run_dir": run_dir,
        "commit": (r["run_record"] or {}).get("commit"),
        "run_config_hash": (r["run_record"] or {}).get("run_config_hash"),
        "base_config_hash": (r["run_record"] or {}).get("base_config_hash"),
        "source_manifest_sha256": (r["run_record"] or {}).get("source_manifest_sha256"),
        "status": (r["run_record"] or {}).get("status"),
        "acc_tag_sha256": r.get("acc_tag_sha256"),
        "A_last": r.get("A_last"), "A_inc": r.get("A_inc"), "F_last": r.get("F_last"),
        "env_r358": {k: v for k, v in (r["env"] or {}).items() if "R358" in k or "SUPPORT_PROBES" in k or "ASP_GEOMETRY" in k},
        "diag_files": sorted(os.listdir(diag)) if os.path.isdir(diag) else [],
    })

    # Telemetry A (ON only)
    for s in read_jsonl(os.path.join(diag, "r358_probe_semantics.jsonl")):
        t = int(s.get("task_index", -1)); c = int(s.get("old_class", -1))
        s_old = 1 if s.get("old_pred_xprime") == c else 0
        s_cur = 1 if s.get("new_pred_xprime") == s.get("current_label") else 0
        s["_s_old"] = s_old; s["_s_cur"] = s_cur
        sem_groups[(proto, t)].append(s)
        sem_class_groups[(proto, t, c)].append(s)

    # Telemetry B/C/D boundary records
    for b in read_jsonl(os.path.join(diag, "r358_boundary.jsonl")):
        row = dict(b); row["tag"] = tag; row["rapg"] = arm
        summary["boundary_by_task"].append(row)

# Semantics by task
for (proto, t), rows in sorted(sem_groups.items()):
    acc = [r for r in rows if r["_s_old"] == 1]
    dmargin = [r["delta_new_margin"] for r in rows if r.get("delta_new_margin") is not None]
    oldm = [r["old_margin"] for r in rows if r.get("old_margin") is not None]
    summary["semantics_by_task"].append({
        "protocol": proto, "task_index": t,
        "n_attempts": len(rows), "n_old_accepted": len(acc),
        "n_conflict": sum(1 for r in acc if r["_s_cur"] == 1),
        "R_conflict": (sum(1 for r in acc if r["_s_cur"] == 1) / (len(acc) + 1e-12)),
        "current_correct_x": sum(1 for r in rows if r.get("new_pred_x") == r.get("current_label")),
        "current_correct_xprime": sum(1 for r in rows if r.get("new_pred_xprime") == r.get("current_label")),
        "pred_changed": sum(1 for r in rows if r.get("new_pred_x") != r.get("new_pred_xprime")),
        "delta_margin_mean": float(np.mean(dmargin)) if dmargin else None,
        "delta_margin_med": q(dmargin, 0.5),
        "delta_margin_q10": q(dmargin, 0.1), "delta_margin_q90": q(dmargin, 0.9),
        "old_margin_mean": float(np.mean(oldm)) if oldm else None,
        "old_margin_med": q(oldm, 0.5),
        "pert_norm_mean": float(np.mean([r["perturbation_norm"] for r in rows])),
    })
# Semantics by old class (top conflict classes)
for (proto, t, c), rows in sorted(sem_class_groups.items()):
    acc = [r for r in rows if r["_s_old"] == 1]
    summary["semantics_by_old_class"].append({
        "protocol": proto, "task_index": t, "old_class": c,
        "n_attempts": len(rows), "n_old_accepted": len(acc),
        "n_conflict": sum(1 for r in acc if r["_s_cur"] == 1),
        "R_conflict": (sum(1 for r in acc if r["_s_cur"] == 1) / (len(acc) + 1e-12)),
    })

json.dump(summary, open(os.path.join(OUT, "analysis_summary.json"), "w"), indent=1, sort_keys=True)
write_csv(os.path.join(OUT, "identity.csv"), summary["identity"])
write_csv(os.path.join(OUT, "semantics_by_task.csv"), summary["semantics_by_task"])
write_csv(os.path.join(OUT, "semantics_by_old_class.csv"), summary["semantics_by_old_class"])
write_csv(os.path.join(OUT, "boundary_by_task.csv"), summary["boundary_by_task"])
with open(os.path.join(OUT, "canonical_matrices.json"), "w") as fh:
    json.dump({k: v["matrix"] for k, v in summary["runs"].items()}, fh, indent=1, sort_keys=True)
print(json.dumps({k: {"A_last": v.get("A_last"), "A_inc": v.get("A_inc"), "F_last": v.get("F_last"),
                      "acc": str(v.get("acc_tag_sha256"))[:12]} for k, v in summary["runs"].items()}, indent=1))
print("semantics_by_task rows", len(summary["semantics_by_task"]),
      "boundary rows", len(summary["boundary_by_task"]))
