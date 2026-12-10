#!/usr/bin/env python3
"""Generate FSCCL-76 Stage-0 static manifests.

Only writes protocol/audit JSON.  No training, no source-code mutation.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROTOCOL = ROOT / "protocol"

CANONICAL = [
    68, 56, 78, 8, 23, 84, 90, 65, 74, 76, 40, 89, 3, 92, 55, 9, 26, 80, 43, 38,
    58, 70, 77, 1, 85, 19, 17, 50, 28, 53, 13, 81, 45, 82, 6, 59, 83, 16, 15, 44,
    91, 41, 72, 60, 79, 52, 20, 10, 31, 54, 37, 95, 14, 71, 96, 98, 97, 2, 64, 66,
    42, 22, 35, 86, 24, 34, 87, 21, 99, 0, 88, 27, 18, 94, 11, 12, 47, 25, 30, 46,
    62, 69, 36, 61, 7, 63, 75, 5, 32, 4, 51, 48, 73, 93, 39, 67, 29, 49, 57, 33,
]
A = [
    87, 96, 43, 91, 80, 61, 67, 58, 64, 29, 11, 1, 51, 81, 35, 57, 95, 89, 92, 70,
    9, 54, 53, 72, 44, 6, 4, 71, 13, 5, 39, 88, 78, 17, 79, 28, 31, 24, 12, 94,
    26, 66, 3, 55, 19, 16, 20, 93, 22, 33, 30, 32, 34, 76, 10, 38, 50, 69, 98, 23,
    99, 62, 97, 42, 84, 52, 68, 7, 27, 47, 0, 14, 86, 83, 90, 25, 59, 15, 2, 49,
    56, 41, 63, 37, 8, 82, 36, 45, 48, 46, 77, 85, 60, 40, 65, 75, 18, 21, 74, 73,
]
B = [
    58, 18, 82, 11, 55, 72, 59, 47, 46, 15, 6, 68, 85, 36, 99, 20, 60, 95, 37, 23,
    74, 62, 90, 91, 21, 53, 80, 7, 39, 66, 83, 45, 16, 34, 1, 75, 71, 92, 38, 41,
    96, 69, 31, 22, 14, 61, 44, 17, 10, 97, 98, 40, 89, 3, 19, 29, 64, 73, 54, 93,
    42, 9, 13, 12, 70, 4, 77, 94, 79, 49, 65, 56, 35, 0, 26, 84, 81, 88, 57, 48,
    50, 32, 27, 86, 51, 30, 5, 52, 63, 33, 67, 43, 25, 8, 2, 76, 87, 24, 28, 78,
]


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def flat_sha(xs: list[int]) -> str:
    return sha_text(",".join(str(x) for x in xs))


def task_groups(xs: list[int], n: int) -> list[list[int]]:
    return [xs[i * n:(i + 1) * n] for i in range(len(xs) // n)]


def assert_unique(xs: list[int], name: str) -> None:
    if sorted(xs) != list(range(100)):
        raise SystemExit(f"{name}: not a permutation of 0..99")


assert_unique(CANONICAL, "canonical")
assert_unique(A, "P1-A")
assert_unique(B, "P2-B")

now = datetime.now(timezone.utc).isoformat()

orders = {
    "P0_CANONICAL_T10": {
        "protocol": "P0",
        "purpose": "canonical CIFAR-100 T=10",
        "num_tasks": 10,
        "nc_first_task": 10,
        "classes_per_task": 10,
        "flat_order": CANONICAL,
        "flat_order_csv_sha256": flat_sha(CANONICAL),
        "task_order": task_groups(CANONICAL, 10),
        "task_order_csv_sha256": [flat_sha(g) for g in task_groups(CANONICAL, 10)],
        "source": "src/datasets/dataset_config.py cifar100_icarl.class_order",
    },
    "P1_PERMUTATION_A_T10": {
        "protocol": "P1",
        "purpose": "CIFAR-100 T=10, permutation A, one fixed order shared by all seeds and both methods",
        "numpy_call": "np.random.RandomState(20261210).permutation(100).tolist()",
        "num_tasks": 10,
        "nc_first_task": 10,
        "classes_per_task": 10,
        "flat_order": A,
        "flat_order_csv_sha256": flat_sha(A),
        "task_order": task_groups(A, 10),
        "task_order_csv_sha256": [flat_sha(g) for g in task_groups(A, 10)],
    },
    "P2_PERMUTATION_B_T10": {
        "protocol": "P2",
        "purpose": "CIFAR-100 T=10, permutation B, one fixed order shared by all seeds and both methods",
        "numpy_call": "np.random.RandomState(20261211).permutation(100).tolist()",
        "num_tasks": 10,
        "nc_first_task": 10,
        "classes_per_task": 10,
        "flat_order": B,
        "flat_order_csv_sha256": flat_sha(B),
        "task_order": task_groups(B, 10),
        "task_order_csv_sha256": [flat_sha(g) for g in task_groups(B, 10)],
    },
    "P3_CANONICAL_T20": {
        "protocol": "P3",
        "purpose": "CIFAR-100 T=20, canonical class order, 5 classes per task",
        "num_tasks": 20,
        "nc_first_task": 5,
        "classes_per_task": 5,
        "flat_order": CANONICAL,
        "flat_order_csv_sha256": flat_sha(CANONICAL),
        "task_order": task_groups(CANONICAL, 5),
        "task_order_csv_sha256": [flat_sha(g) for g in task_groups(CANONICAL, 5)],
        "source": "src/datasets/dataset_config.py cifar100_icarl.class_order split 20x5",
    },
}

# Write individual order files.
for key, obj in orders.items():
    p = PROTOCOL / f"{key}.json"
    p.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

class_manifest = {
    "status": "BLOCKED_IDENTITY_MISMATCH",
    "series": "FSCCL-76",
    "generated_utc": now,
    "n_classes": 100,
    "sha_algorithm": "SHA-256 over the ASCII comma-joined 0-based class ids",
    "rules": {
        "same_permutation_for_all_seeds": True,
        "same_permutation_for_both_methods_within_protocol": True,
        "no_seed_specific_class_order": True,
        "no_test_labels_for_order_search": True,
    },
    "orders": {
        k: {
            "file": f"protocol/{k}.json",
            "num_tasks": v["num_tasks"],
            "nc_first_task": v["nc_first_task"],
            "classes_per_task": v["classes_per_task"],
            "flat_order_csv_sha256": v["flat_order_csv_sha256"],
            "task_order_csv_sha256": v["task_order_csv_sha256"],
        }
        for k, v in orders.items()
    },
    "integrity_checks": {
        "canonical_is_100_unique_classes": sorted(CANONICAL) == list(range(100)),
        "permutation_A_is_100_unique_classes": sorted(A) == list(range(100)),
        "permutation_B_is_100_unique_classes": sorted(B) == list(range(100)),
        "A_differs_from_canonical": A != CANONICAL,
        "B_differs_from_A": B != A,
        "each_T10_task_has_10_classes": all(len(g) == 10 for g in task_groups(A, 10)) and all(len(g) == 10 for g in task_groups(B, 10)),
        "each_T20_task_has_5_classes": all(len(g) == 5 for g in task_groups(CANONICAL, 5)),
    },
}
(PROTOCOL / "CLASS_ORDER_MANIFEST.json").write_text(
    json.dumps(class_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

actual_h6 = {
    "GLIA_APG_BLEND": "0.10",
    "GLIA_APG_FREE_GAIN": "0.5",
    "GLIA_APG_OLD_K": "16",
    "GLIA_APG_OLD_MIX": "0.75",
    "GLIA_APG_OLD_PROJ": "0.5",
    "GLIA_APG_REFRESH": "10",
    "GLIA_APG_START_TASK": "6",
    "GLIA_APG_TOPK": "0",
    "GLIA_EVAL_PRIMARY": "official",
    "GLIA_GLIAL": "off",
    "GLIA_LAMBDA_BI": "2.95",
    "GLIA_LEBT_BRIDGE_D": "0.55",
    "GLIA_LEBT_CA_WIDTH": "0.7",
    "GLIA_LEBT_FLOOR_A": "0.15",
    "GLIA_LEBT_FLOOR_D": "0.15",
    "GLIA_LEBT_K": "8",
    "GLIA_LEBT_LAA": "off",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": "1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0,1.0",
    "GLIA_LEBT_N": "512",
    "GLIA_LEBT_OV_WIDTH": "1.0",
    "GLIA_LEBT_SEED": "1993",
    "GLIA_LEBT_SHARED": "0",
    "GLIA_LEBT_SHUFFLE": "0",
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_LEBT_TAU": "0.5",
    "GLIA_TCTC_GEOM": "0.0",
    "GLIA_VAR": "lebt",
}

taskbook_declared = {
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_APG_START_TASK": "5",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": "0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
}

historical_h6 = {
    "code_commit": "545b3d128c841e581299439bea207e5a06b96f91",
    "source_root": "/data/hxz/official_repro/BiCyc_official30_v1/autoresearch/gate_h6/src",
    "GLIA_GLIAL": "off",
    "GLIA_LAMBDA_BI": "1",
    "GLIA_LEBT_START_TASK": "5",
    "GLIA_LEBT_LAMBDA_TASK_SCALES": "0.339,0.339,0.339,0.339,0.339,1.0339,1.0339,1.0339,1.0339,1.0339",
    "GLIA_APG_START_TASK": "5",
    "GLIA_APG_BLEND": "0.25",
    "GLIA_APG_OLD_PROJ": "0.75",
    "GLIA_APG_OLD_MIX": "0.75",
}

config_identity = {
    "status": "BLOCKED_IDENTITY_MISMATCH",
    "series": "FSCCL-76",
    "generated_utc": now,
    "stage3_h6_reset": {
        "run_id": "H6-RESET_s0_e7b2946509ee_c97379ecb865_fsccl74_200ep",
        "commit": "e7b2946509eefe699e0246096dbd840a49a40476",
        "base_config_hash": "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
        "run_config_hash": "c97379ecb865e80c502d6bd623a61625248741f19c14b72672eab9d9241903c6",
        "effective_config": actual_h6,
        "effective_config_sha256": "456cadc5224d94eb7f2bb5d632caa90f16737183efb22846d94a72153c22f6ed",
    },
    "taskbook_declared_h6": {
        "values": taskbook_declared,
        "candidate_base_config_hash_if_only_these_values_change": "e650bd5bba226e10d9d94bbef2f2b3e058bb91881e18cfae5820975e3cba5e73",
        "matches_stage3_base_config_hash": False,
        "can_be_applied_by_e7b2946_without_code_or_config_change": False,
        "reason": "bicyc_lebt_apg.Appr.__init__ calls apply_policy61()/apply_policy(), which writes FROZEN_H6_EFF / ar_policy_overrides.json values into os.environ and overwrites caller-supplied GLIA_* values.",
    },
    "historical_h6_200ep": {
        "values": historical_h6,
        "observed_metrics": {"A_last": 53.3067, "A_inc": 67.9867, "Forget_F9": 16.311},
        "identity_note": "This is a different code/config identity from Stage-3 H6_eff; it cannot be merged into P0 H6-RESET without redefining P0.",
    },
    "official_b0": {
        "protocol": "official5_200ep_full_budget_cifar100_icarl",
        "n_seeds": 5,
        "baseline_json": "/data/hxz/official_repro/BiCyc_official30_v1/runs_fsccl61/stage1c/official5_paired_baseline.json",
        "baseline_sha256": "72a78fab7d289ded6c8cc439b7f3cee188155eed3a1478949549c7d0d25944c2",
        "seed0_metadata": "/data/hxz/official_repro/full_budget_repro_v1/official/_metadata/seed0.json",
        "seed0_metadata_sha256": "3e9deda33eba9ca70d1915ef4108d3e20a984dcb8cf3be7557798cac5841a05e",
        "source_blobs": {
            "src/approach/bicyc.py": "b6b82e4308066d209fd40670d145b8052a4cec49",
            "src/main_incremental.py": "7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2",
            "src/datasets/data_loader.py": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
            "src/datasets/dataset_config.py": "93982ecf518d202f07b480012c4626b53b213ba7",
            "src/approach/models/resnet18.py": "0be05d150fca538f79a13246f970e67c6971af6c",
            "src/utils.py": "a1ce737a39d7417bf76be05928c1fb529f38ddad",
            "src/approach/__init__.py": "bfc334c7f2c34407c4a70b208ac0f483a1786619",
        },
    },
    "data": {
        "root": "/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100",
        "train_md5": "16019d7e3df5f24257cddd939b257f8d",
        "test_md5": "f0ef6b0ae62326f3e7ffdfab6717acfc",
    },
    "augmentation_audit": {
        "data_loader_blob": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
        "actual_cifar100_train_transform": "RandomCrop(32, padding=4) + RandomHorizontalFlip + TrivialAugmentWide(BILINEAR) + ToTensor + Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))",
        "actual_cifar100_test_transform": "ToTensor + Normalize((0.5071,0.4867,0.4408),(0.2675,0.2565,0.2761))",
        "official_b0_uses_same_blob": True,
        "taskbook_cropflip_label_matches_actual_loader": False,
        "note": "P0 reuse is valid only under the actual shared loader identity; a pure crop+flip protocol is a different experiment (FSCCL-77).",
    },
    "t20_hardcoded_10_class_risk": {
        "file": "src/approach/bicyc_lebt_apg.py",
        "lines": "169-205",
        "code": "n_tasks = n_old // 10; old = means[:n_tasks*10]; reshape(n_tasks,10); Mu = old[u*10:(u+1)*10]",
        "active_when": "GLIA_APG_TASK_PROJ > 0",
        "h6_default": "GLIA_APG_TASK_PROJ=0 (absent), so the path is not active under FROZEN_H6_EFF",
        "action": "P3 blocked pending Brain decision or an explicit runtime assertion/proof that this path cannot run; do not silently patch H6.",
    },
}

(PROTOCOL / "CONFIG_IDENTITY.json").write_text(
    json.dumps(config_identity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

protocol_manifest = {
    "status": "BLOCKED_IDENTITY_MISMATCH",
    "series": "FSCCL-76",
    "title": "H6 Generalization Audit",
    "generated_utc": now,
    "branch": "fsccl76-h6-generalization-audit",
    "head": "e7b2946509eefe699e0246096dbd840a49a40476",
    "tree": "485c50d6e9c25be7906631c6c16b06561d120ff9",
    "working_tree": "clean",
    "source_identity": {
        "official_bicyc_blob": "b6b82e4308066d209fd40670d145b8052a4cec49",
        "official_bicyc_sha256": "55d7744ecf47b6f957d8e7cd9e4fbc6ca83d386ecd92ba5df910d4f4a35235c2",
        "h6_effective_config_hash": "2d93f81d692d69c29ab92dd3948c381e5df0eda0d2be37ed9c190b8859a1b287",
    },
    "blocking_issues": [
        "H6 identity conflict: taskbook env values are the historical H6 schedule, but e7b2946 Stage-3 H6-RESET uses FROZEN_H6_EFF scales=1.0x10 and APG_START_TASK=6. The taskbook values are overwritten at runtime.",
        "P3 T=20 hardcoded 10-class path exists in bicyc_lebt_apg.py task-projection code. It is inactive under H6 defaults but violates the taskbook's no-hidden-10-task-assumption rule until explicitly resolved.",
        "The taskbook calls P0 crop+flip, but the actual official loader blob used by both official B0 and H6 is crop+flip+TrivialAugmentWide. P0 reuse is valid only under the actual loader label.",
        "No FSCCL76 runner exists yet; fsccl74/run_iusm.py hardcodes 10 tasks and a 10-column acc_tag matrix and is unsuitable for P3 T=20.",
    ],
    "pending_brain_decisions": [
        "Freeze H6_eff (recommended) or H6-legacy for P0/P1/P2/P3.",
        "Resolve P3's inactive 10-class task-projection code path before any T=20 run.",
        "Confirm P0 is the actual shared official loader (crop+flip+TAW), not a pure crop+flip protocol.",
    ],
    "protocols": {
        "P0": {
            "status": "REUSE_AND_EXTEND_BLOCKED",
            "dataset": "cifar100_icarl",
            "num_tasks": 10,
            "nc_first_task": 10,
            "epochs_per_task": 200,
            "seeds": [0, 1, 2, 3, 4],
            "methods": ["Official-B0", "H6-RESET"],
            "reuse": {
                "official_b0": {"seeds": [0, 1, 2, 3, 4], "source": "official5_paired_baseline.json"},
                "h6_reset": {"seeds": [0, 1, 2], "source": "FSCCL74 Stage3 H6-RESET"},
                "new_runs": {"h6_reset": [3, 4]},
            },
            "class_order": "P0_CANONICAL_T10",
        },
        "P1": {
            "status": "BLOCKED_BEFORE_STAGE1",
            "dataset": "cifar100_icarl_p1",
            "num_tasks": 10,
            "nc_first_task": 10,
            "epochs_per_task": 200,
            "seeds": [0, 1, 2, 3, 4],
            "methods": ["Official-B0", "H6-RESET"],
            "stage2_validation": {"seeds": [0, 1, 2], "epochs": 30},
            "stage3_formal": {"seeds": [0, 1, 2, 3, 4], "epochs": 200, "n_runs": 10},
            "class_order": "P1_PERMUTATION_A_T10",
        },
        "P2": {
            "status": "BLOCKED_BEFORE_STAGE1",
            "dataset": "cifar100_icarl_p2",
            "num_tasks": 10,
            "nc_first_task": 10,
            "epochs_per_task": 200,
            "seeds": [0, 1, 2, 3, 4],
            "methods": ["Official-B0", "H6-RESET"],
            "stage2_validation": {"seeds": [0, 1, 2], "epochs": 30},
            "stage3_formal": {"seeds": [0, 1, 2, 3, 4], "epochs": 200, "n_runs": 10},
            "class_order": "P2_PERMUTATION_B_T10",
        },
        "P3": {
            "status": "BLOCKED_BEFORE_SMOKE",
            "dataset": "cifar100_icarl_p3",
            "num_tasks": 20,
            "nc_first_task": 5,
            "epochs_per_task": 200,
            "seeds": [0, 1, 2, 3, 4],
            "methods": ["Official-B0", "H6-PHASE20"],
            "stage1_smoke": {"seeds": [0], "epochs": 10, "arms": ["B0", "H6-PHASE20"]},
            "stage2_validation": {"seeds": [0, 1, 2], "epochs": 30},
            "stage3_formal": {"seeds": [0, 1, 2, 3, 4], "epochs": 200, "n_runs": 10},
            "class_order": "P3_CANONICAL_T20",
            "h6_phase20": {
                "GLIA_LEBT_START_TASK": "10",
                "GLIA_APG_START_TASK": "10",
                "GLIA_LEBT_LAMBDA_TASK_SCALES": ",".join(["0.339"] * 10 + ["1.0339"] * 10),
                "n_scales": 20,
                "not_original_h6": True,
            },
        },
    },
    "metrics": {
        "primary_readout": "official acc_tag",
        "required": ["A_last", "A_inc", "Forget_F9", "Forget_F10"],
        "T20_required": ["A_last", "A_inc", "Forget_F19", "Forget_F20"],
        "F_definition": "F_last = mean over tasks of max_{k<=i} a[k,i] - a[last,i]; F_old excludes the final task's zero-forgetting entry",
        "A_inc_definition": "mean(diag(acc_tag)) in percent, matching the Stage-3 aggregator and official baseline validation",
    },
    "gates": {
        "Gate_A": {"mean_delta_A_last_gt_0": True, "mean_delta_A_inc_gt_0": True, "mean_delta_F9_le_0_10pp": True, "mean_delta_F10_le_0_10pp": True},
        "Gate_B": {"paired_A_last_positive_min": "4/5", "paired_A_inc_positive_min": "4/5", "paired_F9_not_worse_min": "4/5"},
        "Gate_C": {"task_level_mean_delta_floor_pp": -1.0, "report_worst_single_seed_single_task_delta": True},
        "protocol_statuses": ["PASS_GENERALIZATION", "MIXED_GENERALIZATION", "FAIL_GENERALIZATION", "INVALID_EXPERIMENT"],
    },
}
(PROTOCOL / "PROTOCOL_MANIFEST.json").write_text(
    json.dumps(protocol_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

print("wrote", len(list(PROTOCOL.glob("*.json"))), "protocol JSON files")
for p in sorted(PROTOCOL.glob("*.json")):
    print(p.name, hashlib.sha256(p.read_bytes()).hexdigest())
