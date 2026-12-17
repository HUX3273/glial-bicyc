import glob, hashlib, json, os, subprocess
R = "/data/hxz/fsccl74_h6_autoresearch"
PROBES = R + "/runs/_r330_probes"
OUT = "/tmp/r330_evidence_manifest.json"

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

runs = []
for pr in ("P0", "P3"):
    for arm in ("B0-H6WEIGHT", "C016", "C017"):
        for seed in (0, 1, 2):
            suffix = "s0b" if seed == 0 else f"s{seed}"
            root = (f"{R}/runs/R330_B0H6WEIGHT_{pr}_{suffix}" if arm == "B0-H6WEIGHT"
                    else f"{R}/runs/R330_H6_{arm}_{pr}_{suffix}")
            dirs = [d for d in glob.glob(root + "/*")
                    if os.path.isfile(d + "/summary.json") or os.path.isfile(d + "/b0_summary.json")]
            assert len(dirs) == 1, (root, len(dirs))
            d = dirs[0]
            rec = json.load(open(d + "/run_record.json")) if os.path.isfile(d + "/run_record.json") else None
            aud = json.load(open(d + "/identity_audit.json")) if os.path.isfile(d + "/identity_audit.json") else None
            ident = json.load(open(d + "/b0_identity.json")) if os.path.isfile(d + "/b0_identity.json") else None
            probe_name = f"{pr}_{arm}_s{seed}.json"
            probe_path = os.path.join(PROBES, probe_name)
            item = {
                "protocol": pr, "arm": arm, "seed": seed, "run_root": root,
                "run_id": (rec["run_id"] if rec else os.path.basename(d)),
                "candidate_commit": (rec["commit"] if rec else None),
                "source_manifest_sha256": (rec["source_manifest_sha256"] if rec else None),
                "run_config_hash": (rec["run_config_hash"] if rec else None),
                "candidate_keys": (aud["candidate_keys"] if aud else None),
                "launch_env_glia_digest": (aud["launch_env_glia_digest"] if aud else None),
                "official_repo_commit": (ident["official_repo"]["commit"] if ident else None),
                "tals_dump_dir": (ident.get("tals_dump_dir") if ident else (json.load(open(d + "/env.json")).get("GLIA_TALS_DUMP_DIR") if os.path.isfile(d + "/env.json") else None)),
                "probe_json": probe_name,
                "probe_sha256": sha(probe_path),
                "probe_bytes": os.path.getsize(probe_path),
                "bundle_manifests": {},
            }
            for t in range(10 if pr == "P0" else 20):
                mp = f"{root}/tals/task{t:02d}/manifest.json"
                m = json.load(open(mp))
                item["bundle_manifests"][f"task{t:02d}"] = {
                    "sha256": sha(mp), "complete": bool(m["complete"]),
                    "n_files": len(m["files"]), "errors": m["errors"][:3],
                }
            runs.append(item)

scripts = {}
for p in glob.glob(R + "/work_gate0/r330_*.py") + glob.glob("/tmp/r330_*.py") + glob.glob(R + "/cycle12b_r330_stage1.sh") + glob.glob(R + "/cycle13_r330_stage2.sh"):
    if os.path.isfile(p):
        scripts[os.path.basename(p)] = {"server_path": p, "sha256": sha(p), "bytes": os.path.getsize(p)}

verif = {}
for p in ["/tmp/r330_stage1_verify.json", "/tmp/r330_stage2_verify.json", "/tmp/r330_aggregate.json", "/tmp/r330_aggregate.txt", "/tmp/fv_c017_30.txt"]:
    if os.path.isfile(p):
        verif[os.path.basename(p)] = {"sha256": sha(p), "bytes": os.path.getsize(p)}

out = {
    "purpose": "R330 raw offline-analysis evidence for R331 independent re-analysis; no training, no parameter updates",
    "server_root": R,
    "executor_branch_commit": "5e0def1b0e1db2ab74fb47a85d265abbe6028d3a",
    "recorder_branch_commit": "e2e5ef5008a6bd4b7a3d4e08d1c0b2557b1b148e",
    "brain_taskbook_commit": "009f5c36ee4a2a35145a9b104ffdcdf7cc9894a0",
    "note": ("Full 270 task-boundary bundles (~30 GB) remain on the server at the run_root/tals paths listed below; "
             "their per-file SHA256 values are preserved in the copied bundle manifests. Probe JSONs contain the "
             "per-task gradient/Fisher/Jacobian/transport numbers derived from those bundles by r330_probe_one.py."),
    "runs": runs,
    "scripts": scripts,
    "verification_files": verif,
}
json.dump(out, open(OUT, "w"), indent=1)
print("runs", len(runs), "bundle manifests", sum(len(r["bundle_manifests"]) for r in runs), "scripts", len(scripts))
print("wrote", OUT)
