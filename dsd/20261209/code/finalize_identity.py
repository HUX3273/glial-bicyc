#!/usr/bin/env python3
"""Add final DSD run metadata and correct 30ep used-epoch markers."""
from __future__ import annotations

import csv
import json
from pathlib import Path

OUT = Path("/data/hxz/official_repro/BiCyc_official30_v1/fsccl_dsd_gate0_20261209")


def main():
    runtime_path = OUT / "RUNTIME_IDENTITY.json"
    manifest_path = OUT / "identity_manifest.json"
    csv_path = OUT / "results/CHECKPOINT_AUDIT.csv"
    runtime = json.load(open(runtime_path))
    manifest = json.load(open(manifest_path))

    def fix_rows(rows):
        for r in rows:
            if r.get("budget") == "30ep" and int(r.get("epoch", -1)) in (0, 10, 20, 30):
                r["used_in_dsd"] = True
        return rows

    if "checkpoint_audit" in runtime and "rows" in runtime["checkpoint_audit"]:
        fix_rows(runtime["checkpoint_audit"]["rows"])
        runtime["checkpoint_audit"]["dsd_forward_epochs_30ep"] = [0, 10, 20, 30]
    if "checkpoint_summary" in manifest and "rows" in manifest["checkpoint_summary"]:
        fix_rows(manifest["checkpoint_summary"]["rows"])
        manifest["checkpoint_summary"]["dsd_forward_epochs_30ep"] = [0, 10, 20, 30]

    # CSV rows.
    with open(csv_path, newline="") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0].keys()) if rows else []
    for r in rows:
        if r.get("budget") == "30ep" and int(r.get("epoch", -1)) in (0, 10, 20, 30):
            r["used_in_dsd"] = "True"
    with open(csv_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    run = json.load(open(OUT / "runtime_identity.json"))
    audit = json.load(open(OUT / "FINAL_AUDIT.json"))
    gate = json.load(open(OUT / "results/GATE_SUMMARY.json"))
    for obj in (runtime, manifest):
        obj["dsd_run"] = {
            "script": "code/dsd_gate0.py",
            "runtime": run,
            "final_audit_status": audit["status"],
            "n_200ep_rows": audit["n_200ep_rows"],
            "n_30ep_rows": audit["n_30ep_rows"],
            "verdict": gate["verdict"],
            "trained": False,
            "adapter_reconstructed": False,
            "old_task_images_forwarded": False,
            "old_task_readout_recomputed": False,
            "readout_source": "Stage A-2 offline_readout.json; identity inherited from H-TSI",
        }
    runtime["status"] = "PROCEED" if audit["status"] == "PROCEED" else audit["status"]
    manifest["status"] = runtime["status"]
    with open(runtime_path, "w") as f:
        json.dump(runtime, f, indent=2, sort_keys=True)
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
    print("updated", runtime_path, manifest_path, csv_path)


if __name__ == "__main__":
    main()
