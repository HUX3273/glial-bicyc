#!/usr/bin/env python3
"""Build metadata/audit tables for FSCCL-74 200ep evidence."""
from __future__ import annotations

import csv
import hashlib
import json
import pathlib
import shutil

import numpy as np

ROOT = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl74/iusm_200ep")
OUT = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/analysis_fsccl74_iusm_200ep_20261209")
CONFIG_DIR = OUT / "CONFIG_AUDIT"

FORMAL_PIDS = [
    ("H6-RESET", 0, 1, 9864, "fsccl74_200ep"),
    ("H6-IUSM", 0, 3, 9867, "fsccl74_200ep"),
    ("H6-RESET", 1, 4, 9870, "fsccl74_200ep"),
    ("H6-IUSM", 1, 5, 9873, "fsccl74_200ep"),
    ("H6-RESET", 2, 6, 9876, "fsccl74_200ep"),
    ("H6-IUSM", 2, 7, 26925, "fsccl74_200ep_rerun2"),
]


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    CONFIG_DIR.mkdir(exist_ok=True)
    rows = []
    for summary_path in sorted(ROOT.glob("H6-*/summary.json")):
        run_dir = summary_path.parent
        rec = json.loads((run_dir / "run_record.json").read_text(encoding="utf-8"))
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        arm = summary["arm"]
        seed = int(summary["seed"])
        run_id = rec["run_id"]
        inner = next(p for p in run_dir.iterdir() if p.is_dir())
        args_path = next(run_dir.rglob("args-*.txt"))
        req = run_dir / "requested_config.json"
        eff = run_dir / "effective_config.json"
        matrix = np.array(summary["matrix"], dtype=float)
        fg = [matrix[: t + 1, t].max() - matrix[-1, t] for t in range(10)]
        # The formal evidence copy is a compact per-run snapshot.
        dest = CONFIG_DIR / run_id
        dest.mkdir(exist_ok=True)
        shutil.copy2(req, dest / "requested_config.original.json")
        shutil.copy2(eff, dest / "effective_config.env.json")
        shutil.copy2(args_path, dest / "args.full.txt")
        shutil.copy2(run_dir / "run_record.json", dest / "run_record.json")
        shutil.copy2(run_dir / "config_hash.json", dest / "config_hash.json")
        shutil.copy2(run_dir / "env.json", dest / "env.json")
        rows.append({
            "arm": arm, "seed": seed, "run_id": run_id,
            "status": rec.get("status"), "stage": summary.get("stage"),
            "created_utc": rec.get("created_utc"), "completed_utc": rec.get("completed_utc"),
            "commit": rec.get("commit"), "base_config_hash": rec.get("base_config_hash"),
            "run_config_hash": summary.get("config_hash"),
            "source_manifest_sha256": rec.get("source_manifest_sha256"),
            "source_manifest_n_files": rec.get("source_manifest_n_files"),
            "summary_sha256": sha(summary_path), "acc_tag_sha256": summary.get("acc_tag_sha256"),
            "A_last": summary.get("A_last"), "A_inc": summary.get("A_inc"),
            "Forget_F9": float(np.mean(fg[:-1])), "Forget_F10": summary.get("Forget"),
            "cur9": float(matrix[9, 9]),
            "requested_raw_bytes": req.stat().st_size,
            "args_sha256": sha(args_path), "effective_env_sha256": sha(eff),
            "config_snapshot": str(dest),
        })
    with open(OUT / "RUN_MANIFEST.csv", "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)

    with open(OUT / "PIDS_FORMAL.csv", "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["arm", "seed", "gpu", "pid", "formal_tag", "run_id", "note"])
        writer.writeheader()
        for arm, seed, gpu, pid, tag in FORMAL_PIDS:
            match = next(r for r in rows if r["arm"] == arm and r["seed"] == seed)
            writer.writerow({
                "arm": arm, "seed": seed, "gpu": gpu, "pid": pid, "formal_tag": tag,
                "run_id": match["run_id"],
                "note": "formal rerun2 identity after pre-training duplicate/import failures" if tag.endswith("rerun2") else "",
            })

    with open(OUT / "CONFIG_AUDIT.csv", "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["arm", "seed", "run_id", "requested_raw_bytes",
                                                "requested_config_status", "args_sha256",
                                                "effective_env_sha256", "source_manifest_sha256",
                                                "config_snapshot"])
        writer.writeheader()
        for r in rows:
            writer.writerow({
                "arm": r["arm"], "seed": r["seed"], "run_id": r["run_id"],
                "requested_raw_bytes": r["requested_raw_bytes"],
                "requested_config_status": "empty artifact: apply_policy61 overwrote it; args.full.txt + env.json are authoritative",
                "args_sha256": r["args_sha256"], "effective_env_sha256": r["effective_env_sha256"],
                "source_manifest_sha256": r["source_manifest_sha256"],
                "config_snapshot": r["config_snapshot"],
            })
    print(f"metadata rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
