#!/usr/bin/env python3
"""Generate FSCCL-76 Stage-0R config identity artifacts.

The H6 base values are read from the already-audited Stage-0 CONFIG_IDENTITY
file; nothing here mutates training code or historical evidence.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / "protocol"
EXPECTED_H6_HASH = "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287"


def config_hash(cfg: dict[str, str]) -> str:
    payload = json.dumps(dict(cfg), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")
    tmp.replace(path)


def main() -> None:
    stage0 = json.loads((PROTOCOL / "CONFIG_IDENTITY.json").read_text(encoding="utf-8"))
    h6 = dict(stage0["stage3_h6_reset"]["effective_config"])
    h6_hash = config_hash(h6)
    if h6_hash != EXPECTED_H6_HASH:
        raise SystemExit(f"H6 effective config hash mismatch: {h6_hash}")

    required = {
        "GLIA_LEBT_START_TASK": "5",
        "GLIA_APG_START_TASK": "6",
        "GLIA_LEBT_LAMBDA_TASK_SCALES": ",".join(["1.0"] * 10),
        "GLIA_APG_BLEND": "0.10",
        "GLIA_APG_OLD_PROJ": "0.5",
        "GLIA_LAMBDA_BI": "2.95",
        "GLIA_VAR": "lebt",
        "GLIA_GLIAL": "off",
    }
    for key, value in required.items():
        if h6.get(key) != value:
            raise SystemExit(f"H6 field mismatch {key}: {h6.get(key)!r} != {value!r}")

    phase20 = dict(h6)
    phase20["GLIA_LEBT_START_TASK"] = "10"
    phase20["GLIA_APG_START_TASK"] = "12"
    phase20["GLIA_LEBT_LAMBDA_TASK_SCALES"] = ",".join(["1.0"] * 20)
    phase20_hash = config_hash(phase20)
    if phase20_hash != "a6b4d217b6b0ed85f9038054e6f449041b2d71bf5e62680b119a4c8009b577f4":
        raise SystemExit(f"phase20 hash mismatch: {phase20_hash}")

    expected_p3 = {
        "GLIA_LEBT_START_TASK": "10",
        "GLIA_APG_START_TASK": "12",
        "GLIA_LEBT_LAMBDA_TASK_SCALES": ",".join(["1.0"] * 20),
        "GLIA_APG_BLEND": "0.10",
        "GLIA_APG_OLD_PROJ": "0.5",
        "GLIA_LAMBDA_BI": "2.95",
    }
    for key, value in expected_p3.items():
        if phase20.get(key) != value:
            raise SystemExit(f"phase20 field mismatch {key}: {phase20.get(key)!r} != {value!r}")

    profiles = {
        "status": "APPROVED_STAGE0R",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "source": "FSCCL76/protocol/CONFIG_IDENTITY.json.stage3_h6_reset.effective_config",
        "h6_eff": {
            "profile": "H6_eff",
            "commit": "e7b2946509eefe699e0246096dbd840a49a40476",
            "base_config_hash": h6_hash,
            "n_fields": len(h6),
            "effective_config": h6,
        },
        "h6_phase20": {
            "profile": "H6-EFF-PHASE20",
            "purpose": "P3 T=20 stage-index proportional migration; not a parameter search",
            "source_profile": "H6_eff",
            "base_config_hash": phase20_hash,
            "n_fields": len(phase20),
            "effective_config": phase20,
            "changed_fields": [
                "GLIA_LEBT_START_TASK",
                "GLIA_APG_START_TASK",
                "GLIA_LEBT_LAMBDA_TASK_SCALES",
            ],
        },
    }
    write_json(PROTOCOL / "H6_EFF_PROFILE.json", profiles["h6_eff"])
    write_json(PROTOCOL / "H6_PHASE20_PROFILE.json", profiles["h6_phase20"])

    identity = {
        "status": "APPROVED_STAGE0R",
        "series": "FSCCL-76",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "supersedes": "protocol/CONFIG_IDENTITY.json (Stage 0 blocked state)",
        "decisions": {
            "h6": "A: freeze FSCCL-74 Stage 3 H6_eff; H6-legacy revoked",
            "p3": "B1: task-risk projection hard-off; H6 math unchanged",
            "p3_mapping": "H6-EFF-PHASE20: LEBT 10 / APG 12 / scales 1.0x20",
            "p0": "official_loader_v1: RandomCrop + RandomHorizontalFlip + TrivialAugmentWide + Normalize",
        },
        "h6_eff": profiles["h6_eff"],
        "h6_phase20": profiles["h6_phase20"],
        "h6_legacy": {
            "status": "REVOKED_FOR_FSCCL76",
            "commit": "545b3d128c841e581299439bea207e5a06b96f91",
            "values": {
                "GLIA_LEBT_START_TASK": "5",
                "GLIA_APG_START_TASK": "5",
                "GLIA_LEBT_LAMBDA_TASK_SCALES": "0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
                "GLIA_APG_BLEND": "0.25",
                "GLIA_APG_OLD_PROJ": "0.75",
            },
        },
        "p0_loader": {
            "name": "official_loader_v1",
            "data_loader_blob": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
            "train_transform": "RandomCrop(32,padding=4)+RandomHorizontalFlip+TrivialAugmentWide(BILINEAR)+ToTensor+Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))",
            "test_transform": "ToTensor+Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))",
            "shared_by_b0_and_h6": True,
            "pure_crop_flip_is_different_protocol": True,
        },
        "p3_task_proj_guard": {
            "env": "GLIA_APG_TASK_PROJ",
            "required": "unset or 0",
            "checks": ["runner_preflight", "after_policy_application", "runtime_branch_observation"],
            "hardcoded_path": "src/approach/bicyc_lebt_apg.py:169-205",
            "active_when": "GLIA_APG_TASK_PROJ > 0",
            "stop_on": ["nonzero", "unexpected_trigger", "unverifiable"],
        },
        "t20_index_audit": {
            "required": [
                "class_ca_states",
                "prototype_storage",
                "old_new_class_indices",
                "adapter_input_dim",
                "task_boundary",
                "classes_per_task",
            ],
            "not_inferred_from_task_proj_zero": True,
        },
        "reuse_audit": {
            "required": [
                "official_code_blob",
                "data_md5",
                "loader_blob",
                "augmentation",
                "class_order",
                "training_budget",
                "h6_effective_config",
                "original_acc_tag_sha256",
            ],
            "summary_only_reuse_forbidden": True,
        },
        "gpu_policy": {
            "excluded": [0, 2],
            "usable": [1, 3, 4, 5, 6, 7],
            "max_parallel": 6,
            "one_run_per_gpu": True,
            "batch_size_must_not_change": True,
            "epochs_must_not_change": True,
            "failed_runs_must_not_be_skipped": True,
        },
        "authorization": {
            "stage0r": True,
            "p3_10ep_smoke": True,
            "p1_p2_p3_30ep_validation": True,
            "200ep_formal": False,
            "brain_review_required_before_200ep": True,
        },
    }
    write_json(PROTOCOL / "CONFIG_IDENTITY_V1.1.json", identity)
    print(json.dumps({
        "h6_hash": h6_hash,
        "phase20_hash": phase20_hash,
        "n_h6": len(h6),
        "n_phase20": len(phase20),
    }, indent=2))


if __name__ == "__main__":
    main()
