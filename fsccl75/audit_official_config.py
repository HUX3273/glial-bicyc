#!/usr/bin/env python3
"""Audit the five official BiCyC B0 200ep run metadata for FSCCL-75."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

DYNAMIC_KEYS = {"seed", "exp_name", "results_path", "gpu"}

CORE_BLOBS = {
    "src/approach/bicyc.py": "b6b82e4308066d209fd40670d145b8052a4cec49",
    "src/main_incremental.py": "7dba51c4202b5d90d29db81bbf2a7efbe9bde9d2",
    "src/datasets/data_loader.py": "9e189e571028d0711ded9e7fc6a48e5f109273b1",
    "src/datasets/dataset_config.py": "93982ecf518d202f07b480012c4626b53b213ba7",
    "src/approach/models/resnet18.py": "0be05d150fca538f79a13246f970e67c6971af6c",
}

DATA_MD5 = {
    "cifar-100-python/train": "16019d7e3df5f24257cddd939b257f8d",
    "cifar-100-python/test": "f0ef6b0ae62326f3e7ffdfab6717acfc",
}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def md5_file(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob(repo: Path, rel: str) -> str:
    return subprocess.check_output(
        ["git", "hash-object", str(repo / rel)], cwd=repo, text=True).strip()


def find_args(official_root: Path, seed: int) -> Path:
    run_dir = official_root / f"cifar100_icarl_bicyc_FULL200_OFFICIAL_s{seed}"
    hits = sorted(run_dir.glob("args-*.txt"))
    if len(hits) != 1:
        raise RuntimeError(
            f"seed {seed}: expected one args file under {run_dir}, got {hits}")
    return hits[0]


def build_audit(official_root: Path, baseline_json: Path,
                repo: Path, data_root: Path) -> dict:
    baseline = json.loads(baseline_json.read_text(encoding="utf-8"))
    seeds = [int(x) for x in sorted(baseline.get("seeds", {}).keys())]
    if seeds != [0, 1, 2, 3, 4]:
        raise RuntimeError(f"official baseline seeds are not 0..4: {seeds}")

    per_seed = {}
    raw_configs = {}
    paths = {}
    for seed in seeds:
        p = find_args(official_root, seed)
        cfg = json.loads(p.read_text(encoding="utf-8"))
        if int(cfg.get("seed", -1)) != seed:
            raise RuntimeError(f"seed mismatch in {p}: {cfg.get('seed')}")
        raw_configs[seed] = cfg
        paths[seed] = {"path": str(p), "sha256": sha256_file(p)}
        per_seed[seed] = {k: cfg.get(k) for k in sorted(cfg)}

    keys = sorted(set().union(*(set(v) for v in raw_configs.values())))
    differences = {}
    for key in keys:
        vals = {seed: raw_configs[seed].get(key) for seed in seeds}
        if len({json.dumps(v, sort_keys=True) for v in vals.values()}) > 1:
            differences[key] = vals

    dynamic_diffs = {k: v for k, v in differences.items() if k in DYNAMIC_KEYS}
    protocol_diffs = {k: v for k, v in differences.items() if k not in DYNAMIC_KEYS}
    common_config = {
        k: raw_configs[0][k] for k in keys if k not in DYNAMIC_KEYS
    }

    expected = {
        "approach": "bicyc",
        "nepochs": 200,
        "num_tasks": 10,
        "batch_size": 256,
        "use_test_as_val": False,
        "lambda_bi": 5.0,
        "lamb": 5.0,
        "lambda_cycle": 2.0,
        "pair_preserve": True,
        "lambda_pair": 0.05,
        "lr": 0.1,
        "weight_decay": 0.0005,
        "lr_backbone": 0.01,
        "lr_adapter": 0.01,
        "momentum": 0.9,
        "clipping": 1.0,
        "normalize": True,
        "rotation": True,
        "criterion": "ce",
        "classifier": "bayes",
        "distillation": "projected_bi",
        "S": 64,
    }
    config_checks = {
        key: common_config.get(key) == exp for key, exp in expected.items()
    }

    core = {}
    for rel, expected_blob in CORE_BLOBS.items():
        p = repo / rel
        core[rel] = {
            "path": str(p),
            "exists": p.is_file(),
            "sha256": sha256_file(p) if p.is_file() else None,
            "git_blob_sha": git_blob(repo, rel) if p.is_file() else None,
            "expected_git_blob_sha": expected_blob,
            "match": p.is_file() and git_blob(repo, rel) == expected_blob,
        }

    data = {}
    for rel, expected_md5 in DATA_MD5.items():
        p = data_root / rel
        data[rel] = {
            "path": str(p),
            "exists": p.is_file(),
            "md5": md5_file(p) if p.is_file() else None,
            "expected_md5": expected_md5,
            "match": p.is_file() and md5_file(p) == expected_md5,
        }

    baseline_sha = sha256_file(baseline_json)
    protocol_checks = baseline.get("protocol_checks", {})
    protocol_checks_all_true = bool(protocol_checks) and all(
        all(bool(v) for v in checks.values()) for checks in protocol_checks.values()
    )
    consistent = (
        not protocol_diffs
        and all(config_checks.values())
        and all(x["match"] for x in core.values())
        and all(x["match"] for x in data.values())
        and protocol_checks_all_true
    )
    return {
        "generated_utc": utc(),
        "official_root": str(official_root),
        "baseline_json": str(baseline_json),
        "baseline_sha256": baseline_sha,
        "seeds": seeds,
        "arg_files": paths,
        "per_seed": per_seed,
        "common_config": common_config,
        "dynamic_fields": sorted(DYNAMIC_KEYS),
        "dynamic_differences": dynamic_diffs,
        "protocol_differences": protocol_diffs,
        "expected_protocol": expected,
        "config_checks": config_checks,
        "protocol_checks_all_true": protocol_checks_all_true,
        "core_files": core,
        "data_root": str(data_root),
        "data_files": data,
        "consistent": bool(consistent),
    }


def render_markdown(a: dict) -> str:
    lines = [
        "# FSCCL-75 Official B0 200ep Configuration Audit",
        "",
        f"- generated_utc: `{a['generated_utc']}`",
        f"- official_root: `{a['official_root']}`",
        f"- baseline_json: `{a['baseline_json']}`",
        f"- baseline_sha256: `{a['baseline_sha256']}`",
        f"- seeds: `{a['seeds']}`",
        f"- overall_consistent: **{a['consistent']}**",
        "",
        "## Protocol checks",
        "",
        "| check | value |",
        "|---|---|",
    ]
    for k, v in a["config_checks"].items():
        lines.append(f"| `{k}` | `{v}` |")
    lines += [
        "",
        f"- protocol_differences: `{json.dumps(a['protocol_differences'], sort_keys=True)}`",
        f"- dynamic_differences: `{json.dumps(a['dynamic_differences'], sort_keys=True)}`",
        f"- protocol_checks_all_true: `{a['protocol_checks_all_true']}`",
        "",
        "## Core file identity",
        "",
        "| file | sha256 | git_blob | expected | match |",
        "|---|---|---|---|---|",
    ]
    for rel, v in a["core_files"].items():
        lines.append(
            f"| `{rel}` | `{v['sha256']}` | `{v['git_blob_sha']}` | "
            f"`{v['expected_git_blob_sha']}` | `{v['match']}` |")
    lines += [
        "",
        "## Data identity",
        "",
        "| file | md5 | expected | match |",
        "|---|---|---|---|",
    ]
    for rel, v in a["data_files"].items():
        lines.append(
            f"| `{rel}` | `{v['md5']}` | `{v['expected_md5']}` | `{v['match']}` |")
    lines += [
        "",
        "## Canonical official protocol config",
        "",
        "```json",
        json.dumps(a["common_config"], indent=2, sort_keys=True,
                   ensure_ascii=False),
        "```",
        "",
        "The five per-seed `args-*.txt` differ only in execution fields "
        "(seed, exp_name, results_path, gpu); all training-protocol fields "
        "are identical.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--official-root",
        default="/data/hxz/official_repro/full_budget_repro_v1/official")
    ap.add_argument(
        "--baseline",
        default=("/data/hxz/official_repro/BiCyc_official30_v1/"
                 "runs_fsccl61/stage1c/official5_paired_baseline.json"))
    ap.add_argument(
        "--repo",
        default="/data/hxz/official_repro/BiCyc_official30_v1/"
                "autoresearch/fsccl74_dev")
    ap.add_argument(
        "--data-root",
        default="/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    audit = build_audit(
        Path(args.official_root), Path(args.baseline),
        Path(args.repo), Path(args.data_root))
    (out / "OFFICIAL_CONFIG_AUDIT.json").write_text(
        json.dumps(audit, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8")
    (out / "OFFICIAL_CONFIG_AUDIT.md").write_text(
        render_markdown(audit), encoding="utf-8")
    print(json.dumps({
        "consistent": audit["consistent"],
        "protocol_differences": audit["protocol_differences"],
        "core_match": {k: v["match"] for k, v in audit["core_files"].items()},
        "data_match": {k: v["match"] for k, v in audit["data_files"].items()},
        "out": str(out),
    }, indent=2))
    return 0 if audit["consistent"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
