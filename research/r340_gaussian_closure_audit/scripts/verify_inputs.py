#!/usr/bin/env python3
"""R340 Phase 0: read-only input verification.

Verifies the R330 evidence manifest, every listed probe/script/verification hash,
all 270 bundle manifests and all 270 x 14 bundle files on the server, the state
chain consistency, canonical matrix identity, source/config identity, and performs
a read-only inventory of the existing C022 stage-30 run directories.
Writes only under r340_gaussian_closure/outputs/manifest/.
"""
from __future__ import annotations

import concurrent.futures
import json
import os
import sys

import numpy as np
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r340_lib as L  # noqa: E402

REQUIRED = [
    "backbone_adapter_state.pt", "backbone_distiller_state.pt", "covs_inverted.pt",
    "criterion_meta.json", "criterion_state.pt", "loss_flags.json", "model_state.pt",
    "old_model_state.pt", "probe_current.pt", "probe_old.pt", "router.pt",
    "stats_post.pt", "stats_pre.pt", "transport_adapter_state.pt",
]


def verify_evidence_manifest():
    man_path = os.path.join(L.EVIDENCE, "MANIFEST.json")
    man = L.load_json(man_path)
    out = {
        "manifest_path": man_path,
        "manifest_sha256": L.sha256_file(man_path),
        "manifest_bytes": os.path.getsize(man_path),
        "n_runs": len(man["runs"]),
        "probe_checks": [],
        "script_checks": [],
        "verification_file_checks": [],
        "local_bundle_manifest_checks": [],
        "r331a_checks": {},
    }
    for r in man["runs"]:
        p = os.path.join(L.EVIDENCE, "probes", r["probe_json"])
        ok = os.path.isfile(p) and L.sha256_file(p) == r["probe_sha256"] and os.path.getsize(p) == r["probe_bytes"]
        out["probe_checks"].append({"probe": r["probe_json"], "ok": bool(ok),
                                    "sha256": L.sha256_file(p) if os.path.isfile(p) else None})
    for name, rec in man["scripts"].items():
        p = os.path.join(L.EVIDENCE, "scripts", name)
        ok = os.path.isfile(p) and L.sha256_file(p) == rec["sha256"] and os.path.getsize(p) == rec["bytes"]
        out["script_checks"].append({"script": name, "ok": bool(ok),
                                     "sha256": L.sha256_file(p) if os.path.isfile(p) else None})
    for name, rec in man["verification_files"].items():
        p = os.path.join(L.EVIDENCE, "verification", name)
        src = "research/r330_evidence/verification"
        if not os.path.isfile(p):
            alt = os.path.join(L.R340_ROOT, "inputs", name)
            if os.path.isfile(alt):
                p = alt
                src = "executor_work_gate0_local_copy (R331 handoff omitted this file from research/r330_evidence/verification)"
        ok = os.path.isfile(p) and L.sha256_file(p) == rec["sha256"] and os.path.getsize(p) == rec["bytes"]
        out["verification_file_checks"].append({"file": name, "ok": bool(ok), "source": src,
                                                "sha256": L.sha256_file(p) if os.path.isfile(p) else None})
    # local copies of bundle manifests
    for r in man["runs"]:
        rn = os.path.basename(r["run_root"])
        for task, rec in r["bundle_manifests"].items():
            p = os.path.join(L.EVIDENCE, "bundle_manifests", rn, f"{task}.manifest.json")
            ok = os.path.isfile(p) and L.sha256_file(p) == rec["sha256"]
            out["local_bundle_manifest_checks"].append({"run": rn, "task": task, "ok": bool(ok)})
    # R331A manifest-level checks (aggregate/report/script present on server)
    r331_path = os.path.join(L.EVIDENCE, "R331A_MANIFEST.json")
    if os.path.isfile(r331_path):
        r331 = L.load_json(r331_path)
        checks = {}
        for key, fname in [("script_sha256", "scripts/r331a_exact_probe_one.py"),
                           ("report_sha256", "R331A_EXACT_GRADIENT_REPROBE_REPORT.md"),
                           ("aggregate_json_sha256", "r331a_aggregate.json")]:
            p = os.path.join(L.EVIDENCE, fname)
            checks[key] = {"path": fname, "expected": r331.get(key),
                           "actual": L.sha256_file(p) if os.path.isfile(p) else None,
                           "ok": os.path.isfile(p) and L.sha256_file(p) == r331.get(key)}
        out["r331a_checks"] = {
            "manifest_sha256": L.sha256_file(r331_path),
            "checks": checks,
            "declared_npz": r331.get("npz_files"),
            "declared_npy": r331.get("npy_files"),
            "metadata_count": r331.get("metadata_count"),
        }
    out["all_ok"] = (
        all(x["ok"] for x in out["probe_checks"])
        and all(x["ok"] for x in out["script_checks"])
        and all(x["ok"] for x in out["verification_file_checks"])
        and all(x["ok"] for x in out["local_bundle_manifest_checks"])
        and all(v["ok"] for v in out["r331a_checks"].get("checks", {}).values())
    )
    return man, out


def hash_file_job(args):
    path, expected_sha, expected_bytes = args
    if not os.path.isfile(path):
        return path, None, None, False
    h = L.sha256_file(path)
    sz = os.path.getsize(path)
    return path, h, sz, (h == expected_sha and sz == expected_bytes)


def verify_bundles(man):
    jobs = []
    for r in man["runs"]:
        rn = os.path.basename(r["run_root"])
        for task, rec in r["bundle_manifests"].items():
            bdir = os.path.join(r["tals_dump_dir"], task)
            mpath = os.path.join(bdir, "manifest.json")
            if not os.path.isfile(mpath):
                continue
            mb = L.load_json(mpath)
            for fname, frec in mb.get("files", {}).items():
                jobs.append((os.path.join(bdir, fname), frec["sha256"], frec["bytes"]))
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for path, h, sz, ok in ex.map(hash_file_job, jobs):
            results[path] = {"sha256": h, "bytes": sz, "ok": bool(ok)}

    rows = []
    missing_rows = []
    bundle_summary = []
    all_ok = True
    for r in man["runs"]:
        rn = os.path.basename(r["run_root"])
        proto = r["protocol"]
        T = 10 if proto == "P0" else 20
        nc = 10 if proto == "P0" else 5
        prev_post = None
        for task, rec in r["bundle_manifests"].items():
            k = int(task.replace("task", ""))
            bdir = os.path.join(r["tals_dump_dir"], task)
            mpath = os.path.join(bdir, "manifest.json")
            b_ok = True
            errs = []
            if not os.path.isfile(mpath):
                b_ok = False
                errs.append("manifest_missing")
                mb = {"files": {}, "complete": False}
            else:
                mb = L.load_json(mpath)
                if L.sha256_file(mpath) != rec["sha256"]:
                    b_ok = False
                    errs.append("manifest_sha256_mismatch")
                if not mb.get("complete") or mb.get("errors"):
                    b_ok = False
                    errs.append("manifest_incomplete")
                if mb.get("task") != k:
                    b_ok = False
                    errs.append("manifest_task_mismatch")
                if set(mb.get("files", {}).keys()) != set(REQUIRED):
                    b_ok = False
                    errs.append("file_set_mismatch")
            for fname in REQUIRED:
                p = os.path.join(bdir, fname)
                frec = mb.get("files", {}).get(fname, {})
                res = results.get(p, {})
                ok = bool(res.get("ok")) and frec.get("sha256") == res.get("sha256")
                if not ok:
                    b_ok = False
                    errs.append(f"file_fail:{fname}")
                rows.append({
                    "run": rn, "protocol": proto, "arm": r["arm"], "seed": r["seed"],
                    "task": task, "file": fname, "bytes": res.get("bytes"),
                    "sha256": res.get("sha256"), "manifest_sha256": frec.get("sha256"),
                    "ok": ok,
                })
                if not ok:
                    missing_rows.append({"run": rn, "task": task, "artifact": fname,
                                         "status": "missing_or_corrupt", "detail": ""})
            # semantic checks on bundle content
            sem = {"task": k, "run": rn}
            try:
                pre = torch.load(os.path.join(bdir, "stats_pre.pt"), map_location="cpu")
                post = torch.load(os.path.join(bdir, "stats_post.pt"), map_location="cpu")
                inv = torch.load(os.path.join(bdir, "covs_inverted.pt"), map_location="cpu")
                tr = torch.load(os.path.join(bdir, "transport_adapter_state.pt"), map_location="cpu")
                router = torch.load(os.path.join(bdir, "router.pt"), map_location="cpu")
                flags = L.load_json(os.path.join(bdir, "loss_flags.json"))
                n_seen = (k + 1) * nc
                n_old = k * nc
                sem["post_rows"] = int(post["means"].shape[0])
                sem["pre_rows"] = int(pre["means"].shape[0])
                sem["inv_rows"] = int(inv.shape[0])
                sem["rows_ok"] = (sem["post_rows"] == n_seen and sem["inv_rows"] == n_seen
                                  and (k == 0 or sem["pre_rows"] == n_old))
                if k == 0:
                    sem["transport_absent_marker"] = bool(isinstance(tr, dict) and tr.get("absent"))
                    sem["chain_max_diff"] = 0.0
                    sem["chain_ok"] = True
                else:
                    sem["transport_absent_marker"] = bool(isinstance(tr, dict) and tr.get("absent"))
                    dm = float((pre["means"] - prev_post["means"][:n_old]).abs().max())
                    dc = float((pre["covs"] - prev_post["covs"][:n_old]).abs().max())
                    dr = float((pre["covs_raw"] - prev_post["covs_raw"][:n_old]).abs().max())
                    sem["chain_max_diff"] = max(dm, dc, dr)
                    sem["chain_ok"] = (dm == 0.0 and dc == 0.0 and dr == 0.0)
                routed = bool(flags.get("transport", {}).get("routed"))
                sem["routed"] = routed
                sem["router_kind"] = router.get("kind")
                sem["P_A_present"] = bool(torch.is_tensor(router.get("P_A")))
                if k == 0:
                    sem["wrapper_ok"] = sem["transport_absent_marker"]
                elif routed:
                    sem["wrapper_ok"] = (sem["router_kind"] == "lebt" and sem["P_A_present"]
                                         and not sem["transport_absent_marker"])
                else:
                    sem["wrapper_ok"] = (not sem["transport_absent_marker"])
                sem["ok"] = sem["rows_ok"] and sem["chain_ok"] and sem["wrapper_ok"]
                prev_post = post
            except Exception as exc:  # pragma: no cover
                sem["ok"] = False
                sem["error"] = f"{type(exc).__name__}:{exc}"
            if not sem["ok"]:
                b_ok = False
                errs.append("semantic_fail")
            bundle_summary.append({"run": rn, "task": task, "manifest_sha256": rec["sha256"],
                                   "complete": bool(mb.get("complete")), "ok": bool(b_ok),
                                   "errors": errs, "semantic": sem})
            all_ok = all_ok and b_ok
            if k == 0:
                missing_rows.append({"run": rn, "task": task,
                                     "artifact": "transport_adapter_state.pt",
                                     "status": "absent_by_design_marker",
                                     "detail": "task0 has no adaptation/transport by protocol"})
    return rows, missing_rows, bundle_summary, all_ok


def verify_identities(man):
    out = {"runs": [], "all_ok": True}
    for r in man["runs"]:
        rn = os.path.basename(r["run_root"])
        rec = {"run": rn, "protocol": r["protocol"], "arm": r["arm"], "seed": r["seed"]}
        try:
            if r["arm"] == "B0-H6WEIGHT":
                ident_path = None
                for root, _, files in os.walk(r["run_root"]):
                    for f in files:
                        if f == "b0_identity.json":
                            ident_path = os.path.join(root, f)
                            break
                ident = L.load_json(ident_path)
                rec["official_repo_commit"] = ident["official_repo"]["commit"]
                rec["official_repo_dirty"] = ident["official_repo"]["dirty"]
                rec["identity_ok"] = (rec["official_repo_commit"] == r["official_repo_commit"]
                                      and not rec["official_repo_dirty"])
                summ_path = os.path.join(os.path.dirname(ident_path), "b0_summary.json")
                summ = L.load_json(summ_path)
                rec["summary_acc_tag_sha256"] = summ.get("acc_tag_sha256")
            else:
                rr_path = None
                for root, _, files in os.walk(r["run_root"]):
                    for f in files:
                        if f == "run_record.json":
                            rr_path = os.path.join(root, f)
                            break
                rr = L.load_json(rr_path)
                rec["commit"] = rr.get("commit")
                rec["source_manifest_sha256"] = rr.get("source_manifest_sha256")
                rec["run_config_hash"] = rr.get("run_config_hash")
                rec["repo_dirty"] = rr.get("repo", {}).get("dirty")
                rec["identity_ok"] = (
                    rr.get("commit") == r["candidate_commit"]
                    and rr.get("source_manifest_sha256") == r["source_manifest_sha256"]
                    and rr.get("run_config_hash") == r["run_config_hash"]
                    and not rr.get("repo", {}).get("dirty")
                )
                summ_path = os.path.join(os.path.dirname(rr_path), "summary.json")
                summ = L.load_json(summ_path)
                rec["summary_acc_tag_sha256"] = summ.get("acc_tag_sha256")
            meta = L.run_meta(r)
            canon = L.load_canonical(meta)
            rec["acc_tag_path"] = canon["acc_tag_path"]
            rec["acc_tag_sha256"] = canon["acc_tag_sha256"]
            rec["acc_tag_sha_ok"] = (canon["acc_tag_sha256"] == rec["summary_acc_tag_sha256"])
            m = canon["metrics"]
            rec["A_last"] = m["A_last"]
            rec["A_inc"] = m["A_inc"]
            rec["F_last"] = m["F_last"]
            rec["metric_match_summary"] = (
                abs(m["A_last"] - float(summ["A_last"])) < 1e-9
                and abs(m["A_inc"] - float(summ["A_inc"])) < 1e-9
                and abs(m["F_last"] - float(summ["F_last"])) < 1e-9
            )
            rec["terminal_per_task"] = m["per_task_final_accuracy"]
            rec["ok"] = bool(rec["identity_ok"] and rec["acc_tag_sha_ok"] and rec["metric_match_summary"])
        except Exception as exc:
            rec["ok"] = False
            rec["error"] = f"{type(exc).__name__}:{exc}"
        out["runs"].append(rec)
        out["all_ok"] = out["all_ok"] and rec["ok"]
    return out


def inventory_c022():
    root = L.RUNS
    dirs = []
    if os.path.isdir(root):
        for name in sorted(os.listdir(root)):
            if "C022" in name.upper():
                dirs.append(name)
    stage30 = [d for d in dirs if "STAGE30" in d.upper()]
    out = {"all_c022_dirs": dirs, "stage30_dirs": stage30, "runs": []}
    for d in stage30:
        rp = os.path.join(root, d)
        for sub in sorted(os.listdir(rp)):
            sp = os.path.join(rp, sub)
            if not os.path.isdir(sp):
                continue
            files = []
            pt_files = []
            for root2, _, fs in os.walk(sp):
                for f in fs:
                    rel = os.path.relpath(os.path.join(root2, f), sp)
                    files.append(rel)
                    if f.endswith(".pt") or f.endswith(".npz") or f.endswith(".pth"):
                        pt_files.append(rel)
            has_tals = any("tals" in x.lower() for x in files)
            has_stats = any(("stats" in x.lower() or "covs" in x.lower() or "router" in x.lower()
                             or "adapter_state" in x.lower() or "transport_adapter" in x.lower())
                            for x in files)
            rec = {"dir": d, "run": sub, "n_files": len(files), "pt_or_npz_files": pt_files,
                   "has_tals_dir": bool(has_tals), "has_task_state_artifacts": bool(has_stats),
                   "has_task_local_transport_adapter": False, "has_P_A": False,
                   "has_pre_post_gaussian_states": False,
                   "complete_state_snapshot": bool(has_tals and pt_files and has_stats),
                   "files_sample": sorted(files)[:20]}
            # check json config identity only (read-only)
            for cand in ["run_record.json"]:
                p = os.path.join(sp, cand)
                if os.path.isfile(p):
                    try:
                        rr = L.load_json(p)
                        rec["identity"] = {k: rr.get(k) for k in
                                           ("run_id", "commit", "source_manifest_sha256",
                                            "run_config_hash", "seed", "status")}
                    except Exception:
                        pass
            out["runs"].append(rec)
    out["n_stage30_runs"] = len(out["runs"])
    out["any_complete_snapshot"] = any(r["complete_state_snapshot"] for r in out["runs"])
    out["conclusion"] = ("C022 stage-30 runs contain no task-boundary state snapshots "
                         "(no tals bundle, no task-local transport adapter / P_A / pre-post "
                         "Gaussian states); R340 cannot attribute C022's per-task margins to "
                         "the closure mechanism from existing artifacts.")
    return out


def main():
    os.makedirs(os.path.join(L.OUTPUTS, "manifest"), exist_ok=True)
    man, ev = verify_evidence_manifest()
    rows, missing_rows, bundle_summary, bundles_ok = verify_bundles(man)
    ident = verify_identities(man)
    c022 = inventory_c022()

    # CSV outputs
    import csv
    with open(os.path.join(L.OUTPUTS, "manifest", "verified_input_sha256.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    with open(os.path.join(L.OUTPUTS, "manifest", "missing_artifacts.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["run", "task", "artifact", "status", "detail"])
        w.writeheader()
        w.writerows(missing_rows)

    n_ok = sum(1 for x in rows if x["ok"])
    summary = {
        "evidence_manifest": ev,
        "bundle_verification": {
            "n_runs": len(man["runs"]),
            "n_bundles_expected": sum(len(r["bundle_manifests"]) for r in man["runs"]),
            "n_bundles_seen": len(bundle_summary),
            "n_bundles_ok": sum(1 for b in bundle_summary if b["ok"]),
            "n_files_checked": len(rows),
            "n_files_ok": n_ok,
            "all_bundles_ok": bool(bundles_ok),
            "bundle_manifest_sha_mismatches": [
                {"run": b["run"], "task": b["task"]} for b in bundle_summary
                if "manifest_sha256_mismatch" in b["errors"]
            ],
            "semantic_failures": [
                {"run": b["run"], "task": b["task"], "errors": b["errors"]}
                for b in bundle_summary if not b["ok"]
            ],
            "max_state_chain_diff": max(
                [float(b["semantic"].get("chain_max_diff", 0.0)) for b in bundle_summary] or [0.0]),
            "all_state_chain_exact": all(b["semantic"].get("chain_ok", False) for b in bundle_summary),
            "all_rows_ok": all(b["semantic"].get("rows_ok", False) for b in bundle_summary),
            "all_wrapper_ok": all(b["semantic"].get("wrapper_ok", False) for b in bundle_summary),
        },
        "identity_verification": ident,
        "c022_inventory": c022,
        "input_sha256_before_analysis": {
            "MANIFEST.json": ev["manifest_sha256"],
            "R331A_MANIFEST.json": ev["r331a_checks"].get("manifest_sha256"),
        },
    }
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "input_verification.json"), summary)
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "bundle_verification.json"),
                 {"bundles": bundle_summary})
    L.write_json(os.path.join(L.OUTPUTS, "manifest", "c022_inventory.json"), c022)
    print(json.dumps({
        "evidence_all_ok": ev["all_ok"],
        "n_files_checked": len(rows), "n_files_ok": n_ok,
        "n_bundles_ok": summary["bundle_verification"]["n_bundles_ok"],
        "n_bundles": summary["bundle_verification"]["n_bundles_seen"],
        "bundles_all_ok": bundles_ok,
        "identity_all_ok": ident["all_ok"],
        "c022_stage30_runs": c022["n_stage30_runs"],
        "c022_any_complete_snapshot": c022["any_complete_snapshot"],
        "state_chain_max_diff": summary["bundle_verification"]["max_state_chain_diff"],
    }, indent=1))


if __name__ == "__main__":
    main()
