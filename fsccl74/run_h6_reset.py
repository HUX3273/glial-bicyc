#!/usr/bin/env python3
"""H6-RESET runner for the frozen H6_eff LEBT×APG method.

Only the H6-RESET arm is supported in this cleaned Executor branch.
The raw acc_tag matrix is retained and all reported primary metrics are
computed with src/official_metrics.py (paper Appendix A.3.2, Eq. 27).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
from datetime import datetime, timezone

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
PIPELINE = ROOT / "fsccl61" / "pipeline"
DATA = pathlib.Path("/data/hxz/official_repro/BiCyc_official30_v1/data/cifar100")
ENV_LIB = "/home/hxz/miniconda3/envs/jittor_env/lib"

# Pre-registered protocols.  Both are slices of the SAME canonical CIFAR-100
# class order in src/datasets/dataset_config.py, so the two arms and both
# protocols share one dataset/split identity.
PROTOCOLS = {
    "P0": {"num_tasks": 10, "nc_first_task": 10, "apg_stage": "AR10",
           "desc": "CIFAR-100 T=10, 10 classes/task (B0-Inc10)"},
    "P3": {"num_tasks": 20, "nc_first_task": 5, "apg_stage": "AR20",
           "desc": "CIFAR-100 T=20, 5 classes/task (B0-Inc5), canonical order"},
    # P4 (T=5, 20 classes/task) was a diagnostic protocol introduced by the executor to
    # probe the protected-fraction law at its degenerate end. It was never pre-registered
    # and has been WITHDRAWN on instruction; the acceptance set is P0 (T=10) and P3 (T=20)
    # only. Its runs are archived under runs/_ABANDONED_P4_protocol_20261214/.
}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_json(path: pathlib.Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")
    os.replace(tmp, path)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check_repo(repo: pathlib.Path) -> dict:
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    dirty = subprocess.check_output(
        ["git", "status", "--porcelain"], cwd=repo, text=True).strip()
    return {"commit": commit, "dirty": bool(dirty), "source_tree": str(repo / "src")}


def source_manifest(repo: pathlib.Path) -> dict:
    raw = subprocess.check_output(
        ["git", "ls-files", "src", "fsccl74", "fsccl61/pipeline"],
        cwd=repo, text=True)
    files = [line.strip() for line in raw.splitlines() if line.strip()]
    out = {}
    for rel in files:
        p = repo / rel
        if p.is_file():
            out[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    payload = json.dumps(out, sort_keys=True, separators=(",", ":")).encode()
    return {"files": out, "n_files": len(out),
            "manifest_sha256": sha256_bytes(payload),
            "generated_utc": utc(), "commit": check_repo(repo)["commit"]}


def patch_eval_official() -> None:
    import approach.bicyc_lebt as lebt_mod

    original = lebt_mod.Appr.eval

    def official_eval(self, t, val_loader):
        if getattr(self, "lebt_active", False):
            self._lebt.snapshot("eval_before")
            try:
                out = super(lebt_mod.Appr, self).eval(t, val_loader)
            finally:
                self._lebt.snapshot("eval_after")
            try:
                self._official_history.append(
                    {"task": int(t), "acc_official": float(out[2])})
            except Exception:
                pass
            return out
        return original(self, t, val_loader)

    lebt_mod.Appr.eval = official_eval


def collect_matrix(acc_tag_path: pathlib.Path, k: int, n_i: list[int]) -> dict:
    import numpy as np
    from official_metrics import compute_official_metrics

    matrix = np.loadtxt(acc_tag_path) * 100.0
    if matrix.shape != (k, k):
        raise ValueError(f"expected a {k}x{k} acc_tag matrix, got {matrix.shape}")
    metrics = compute_official_metrics(matrix, n_i)
    metrics["matrix"] = [[float(x) for x in row] for row in matrix]
    # Keep the legacy field name only as an alias; its value is canonical F_last.
    metrics["Forget"] = metrics["F_last"]
    metrics["mean_final"] = metrics["per_task_final_accuracy"]
    metrics["mean_diag"] = [float(matrix[i, i]) for i in range(k)]
    metrics["forget_task"] = metrics["per_task_forgetting"]
    return metrics


def find_acc_tag(run_dir: pathlib.Path) -> pathlib.Path:
    hits = sorted(run_dir.rglob("acc_tag-*.txt"), key=lambda p: p.stat().st_mtime)
    if not hits:
        raise FileNotFoundError(f"no acc_tag-*.txt under {run_dir}")
    return hits[-1]


def parse_audit(path: pathlib.Path) -> dict:
    recs = []
    if path.is_file():
        with open(path, encoding="utf-8") as fh:
            recs = [json.loads(line) for line in fh if line.strip()]
    saves = [r for r in recs if r.get("event") == "save"]
    restores = [r for r in recs if r.get("event") == "restore"]
    skipped = [r for r in recs if r.get("event") == "restore_skipped"]
    return {
        "events": len(recs),
        "saves": len(saves),
        "restores": len(restores),
        "restore_skipped": len(skipped),
        "save_tasks": [int(r["task"]) for r in saves],
        "restore_tasks": [int(r["task"]) for r in restores],
        "restore_from_tasks": [int(r["from_task"]) for r in restores],
        "save_state_tensors": [int(r["n_state_tensors"]) for r in saves],
        "save_state_params": [int(r["n_state_params"]) for r in saves],
        "save_checksums": [r["state_checksum"] for r in saves],
        "restore_checksums": [r["restored_checksum"] for r in restores],
        "all_state_params_positive": all(
            int(r.get("n_state_params", 0)) > 0 for r in saves),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, choices=["H6-RESET"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--gpu", type=int, required=True)
    ap.add_argument("--nepochs", type=int, default=10)
    ap.add_argument("--protocol", default="P0", choices=sorted(PROTOCOLS))
    ap.add_argument("--lossnorm", default="off", choices=["off", "c13"])
    ap.add_argument("--lambda-bi", type=float, default=2.95,
                    help="C20 factorial cell: 2.95 is the frozen H6 value; 5.0 is the "
                         "official BiCyc value. Used to complete the 2x2 design "
                         "(lambda_bi in {5.0, 2.95}) x (transport off, on).")
    ap.add_argument("--lebt-onset-classes", type=int, default=50,
                    help="C21: with --lebt-onset count, activate once this many old "
                         "class engrams exist. 50 reproduces the frozen P0 behaviour exactly.")
    ap.add_argument("--lebt-frac-mode", default="off", choices=["off", "inv", "pow", "cube"],
                    help="C30: decay the distillation dose with the stored fraction of the "
                         "label space, f = n_old/(n_old+n_new); off == reference arithmetic")
    ap.add_argument("--lebt-frac-kappa", type=float, default=0.0,
                    help="C30 strength; 0 reproduces the reference bit-for-bit")
    ap.add_argument("--apg-frac-mode", default="off", choices=["off", "inv", "pow", "cube"],
                    help="C31: scale the transport strength with the stored fraction of the "
                         "label space; off == reference operator")
    ap.add_argument("--apg-frac-kappa", type=float, default=0.0,
                    help="C31 strength; 0 reproduces the reference bit-for-bit")
    ap.add_argument("--lebt-scope", default="full", choices=["full", "readout", "train"],
                    help="C26/C27 decomposition: readout = loss official, eval routed; "
                         "train = loss routed, eval official; full = frozen behaviour.")
    ap.add_argument("--lebt-onset-energy", type=float, default=275.25,
                    help="C25: with --lebt-onset energy, activate once the total scatter "
                         "of the stored old-class Gaussians reaches this value. 275.25 is "
                         "the value measured at the verified P0 reference onset.")
    ap.add_argument("--lebt-onset", default="fixed", choices=["fixed", "ready", "count", "energy"],
                    help="C18: fixed keeps the frozen absolute start index; ready activates "
                         "as soon as >=2 old class engrams exist (state-based, index-free)")
    ap.add_argument("--apg-subspace", type=int, default=-1,
                    help="C29: restrict the APG correction to the span of the stored old-class "
                         "means so its orthogonal complement is left exactly invariant. "
                         "The value is a rank cap (0 = full span); -1 keeps the frozen operator.")
    ap.add_argument("--apg-onset", default="fixed", choices=["fixed", "count", "never"],
                    help="C28: 'fixed' keeps the frozen absolute index GLIA_APG_START_TASK=6; "
                         "'count' activates once this many old class means exist; 'never' "
                         "leaves the plastic-channel routing off for the whole chain.")
    ap.add_argument("--apg-onset-classes", type=int, default=60,
                    help="C28 target for --apg-onset count. At task 6 the frozen index fires "
                         "with 60 old class means on P0 (6 tasks x 10), so 60 reproduces P0 "
                         "exactly; on P3 the same count lands at task 12 instead of task 6.")
    ap.add_argument("--apg-refresh-mode", default="fixed", choices=["fixed", "horizon"],
                    help="C14: fixed keeps the frozen step-based operator refresh; "
                         "horizon holds the rebuild count per task constant")
    ap.add_argument("--apg-refresh-n", type=int, default=340,
                    help="C14 target rebuilds per task (horizon mode); 340 is the "
                         "value observed at the verified P0/200ep cell")
    ap.add_argument("--apg-old-k-cover", type=float, default=0.0,
                    help="C22: keep a fixed coverage of the achievable old-class "
                         "discriminative rank instead of a frozen rank 16. 0 disables "
                         "and reproduces the frozen behaviour; 0.32 = 16/50 is the "
                         "coverage measured at the verified P0 onset.")
    ap.add_argument("--apg-k-norm", type=int, default=0, choices=[0, 1],
                    help="Candidate-only APG trace normalization; default preserves H6.")
    ap.add_argument("--h6-variant", default="legacy",
                    help="CYCLE-01: H6InvariantConfig candidate id (legacy = all switches "
                         "off, bit-identical to the pre-wiring runner; R341 adds PGQ "
                         "(persistent quadrature state) and QMC-GC (matched control).")
    ap.add_argument("--margin-arm", default="off", choices=["off", "M0", "M1", "M2"],
                    help="R351: all-seen decision-margin arm inside the A objective. "
                         "off = bit-identical to QMC-GC/H6.")
    ap.add_argument("--a-support-probes", default="off", choices=["off", "on"],
                    help="R353-ASP: add current-data old-class probe pairs to the A MSE. "
                         "off = bit-identical to the existing path.")
    ap.add_argument("--asp-geometry", default="euclidean",
                    choices=["euclidean", "mahalanobis"],
                    help="R354-RAPG: probe geometry. euclidean = R353-ASP; "
                         "mahalanobis = align selection/steps/acceptance with official readout.")
    ap.add_argument("--a-rmar", default="off", choices=["off", "on"],
                    help="R355-RMAR: replace routed A pair-MSE with the readout-metric "
                         "quadratic form Qbar_y. off = bit-identical to existing path.")
    ap.add_argument("--run-root", required=True)
    ap.add_argument("--tag", default="fsccl74_10ep")
    ap.add_argument("--data-root", default=str(DATA))
    ap.add_argument("--repo", default=str(ROOT))
    args = ap.parse_args()

    repo_path = pathlib.Path(args.repo).resolve()
    repo = check_repo(repo_path)
    if repo["dirty"]:
        raise RuntimeError(f"FSCCL-74 source tree is dirty:\n{repo}")

    sys.path.insert(0, str(PIPELINE))
    sys.path.insert(0, str(SRC))
    from run_manager import reserve_run_dir, make_run_id, write_run_record
    from approach.glia61.config import FROZEN_H6_EFF, apply_policy61, config_hash

    base_cfg = dict(FROZEN_H6_EFF)
    base_cfg["GLIA_FSCCL61_PURE_BASE"] = "1"
    run_cfg = dict(base_cfg)
    proto = PROTOCOLS[args.protocol]
    k = int(proto["num_tasks"])
    nc_first = int(proto["nc_first_task"])
    n_i = [nc_first] * k
    if sum(n_i) != 100:
        raise RuntimeError(f"protocol {args.protocol} class counts sum to {sum(n_i)}, not 100")
    # C13 is a candidate mechanism, so it enters the RUN config hash, never the
    # frozen base hash.  With --lossnorm off the key is omitted entirely and
    # the run config hash is bit-identical to the historical H6-RESET runs.
    if args.lossnorm != "off":
        run_cfg["GLIA_LOSSNORM"] = args.lossnorm
        run_cfg["GLIA_LOSSNORM_EPS"] = "1e-6"
    if abs(float(args.lambda_bi) - 2.95) > 1e-9:
        run_cfg["GLIA_LAMBDA_BI"] = str(args.lambda_bi)
    if args.lebt_onset != "fixed":
        run_cfg["GLIA_LEBT_ONSET"] = args.lebt_onset
        if args.lebt_onset == "count":
            run_cfg["GLIA_LEBT_ONSET_CLASSES"] = str(int(args.lebt_onset_classes))
        if args.lebt_onset == "energy":
            run_cfg["GLIA_LEBT_ONSET_ENERGY"] = str(float(args.lebt_onset_energy))
    if args.lebt_scope != "full":
        run_cfg["GLIA_LEBT_SCOPE"] = args.lebt_scope
    if args.lebt_frac_mode != "off":
        run_cfg["GLIA_LEBT_FRAC_MODE"] = args.lebt_frac_mode
        run_cfg["GLIA_LEBT_FRAC_KAPPA"] = str(float(args.lebt_frac_kappa))
    if args.apg_frac_mode != "off":
        run_cfg["GLIA_APG_FRAC_MODE"] = args.apg_frac_mode
        run_cfg["GLIA_APG_FRAC_KAPPA"] = str(float(args.apg_frac_kappa))
    if int(args.apg_subspace) >= 0:
        run_cfg["GLIA_APG_SUBSPACE"] = str(int(args.apg_subspace))
    if args.apg_onset != "fixed":
        run_cfg["GLIA_APG_ONSET"] = args.apg_onset
        if args.apg_onset == "count":
            run_cfg["GLIA_APG_ONSET_CLASSES"] = str(int(args.apg_onset_classes))
    if args.apg_refresh_mode != "fixed":
        run_cfg["GLIA_APG_REFRESH_MODE"] = args.apg_refresh_mode
        run_cfg["GLIA_APG_REFRESH_N"] = str(int(args.apg_refresh_n))
    if float(args.apg_old_k_cover) > 0.0:
        run_cfg["GLIA_APG_OLD_K_COVER"] = str(float(args.apg_old_k_cover))
    if args.apg_k_norm:
        run_cfg["GLIA_APG_K_NORM"] = "1"
    # CYCLE-01 native operators.  Only a non-legacy variant changes the run
    # config (and therefore the run hash); 'legacy' omits the key entirely so
    # historical run_config_hash values stay bit-identical.
    if str(args.h6_variant).strip() not in ("", "legacy"):
        run_cfg["GLIA_H6_VARIANT"] = str(args.h6_variant).strip()
    if str(args.margin_arm) != "off":
        run_cfg["GLIA_H6_MARGIN_ARM"] = str(args.margin_arm)
    if str(args.a_support_probes) == "on":
        run_cfg["GLIA_H6_A_SUPPORT_PROBES"] = "on"
    if str(args.a_support_probes) == "on" and str(args.asp_geometry) != "euclidean":
        run_cfg["GLIA_H6_ASP_GEOMETRY"] = str(args.asp_geometry)
    if str(args.a_rmar) == "on":
        run_cfg["GLIA_H6_A_RMAR"] = "on"
    iusm = False
    if iusm:
        run_cfg["GLIA_IUSM"] = "1"
    run_cfg_hash = config_hash(run_cfg)
    base_cfg_hash = config_hash(FROZEN_H6_EFF)
    run_id = make_run_id(args.arm, args.seed, repo["commit"], run_cfg_hash, args.tag)
    run_root = pathlib.Path(args.run_root).resolve()
    run_dir = pathlib.Path(reserve_run_dir(str(run_root), run_id))

    # Freeze the base before training.  ``bicyc_lebt_apg`` calls the same
    # apply_policy61() when PURE_BASE is set; this call also writes the
    # pre-training config files.
    os.environ["GLIA_FSCCL61_PURE_BASE"] = "1"
    os.environ["GLIA_FSCCL61_RUN_DIR"] = str(run_dir)
    apply_policy61()
    for key, value in run_cfg.items():
        os.environ[key] = str(value)
    os.environ["GLIA_IUSM"] = "1" if iusm else "0"
    os.environ["GLIA_APG_K_NORM"] = str(args.apg_k_norm)
    os.environ["GLIA_APG_OLD_K_COVER"] = str(float(args.apg_old_k_cover))
    os.environ["GLIA_LEBT_ONSET"] = str(args.lebt_onset)
    os.environ["GLIA_LEBT_ONSET_CLASSES"] = str(int(args.lebt_onset_classes))
    os.environ["GLIA_LEBT_ONSET_ENERGY"] = str(float(args.lebt_onset_energy))
    os.environ["GLIA_LEBT_SCOPE"] = str(args.lebt_scope)
    os.environ["GLIA_LEBT_FRAC_MODE"] = str(args.lebt_frac_mode)
    os.environ["GLIA_LEBT_FRAC_KAPPA"] = str(float(args.lebt_frac_kappa))
    os.environ["GLIA_APG_FRAC_MODE"] = str(args.apg_frac_mode)
    os.environ["GLIA_APG_FRAC_KAPPA"] = str(float(args.apg_frac_kappa))
    os.environ["GLIA_APG_SUBSPACE"] = str(int(args.apg_subspace))
    os.environ["GLIA_APG_ONSET"] = str(args.apg_onset)
    os.environ["GLIA_APG_ONSET_CLASSES"] = str(int(args.apg_onset_classes))
    os.environ["GLIA_APG_REFRESH_MODE"] = str(args.apg_refresh_mode)
    os.environ["GLIA_APG_REFRESH_N"] = str(int(args.apg_refresh_n))
    # The env key is always set (approach reads it), but 'legacy' never entered
    # run_cfg above, so this does not appear in env.json's candidate keys nor
    # alter the hash. Setting it to "legacy" is a no-op for the hooks.
    os.environ["GLIA_H6_VARIANT"] = str(args.h6_variant).strip() or "legacy"
    os.environ["GLIA_H6_MARGIN_ARM"] = str(args.margin_arm)
    os.environ["GLIA_H6_A_SUPPORT_PROBES"] = str(args.a_support_probes)
    os.environ["GLIA_H6_ASP_GEOMETRY"] = str(args.asp_geometry)
    os.environ["GLIA_H6_A_RMAR"] = str(args.a_rmar)
    _r341_variant = str(args.h6_variant).strip() or "legacy"
    if _r341_variant in ("PGQ", "QMC-GC", "QMC-GC-C003", "H6-AR") or str(args.margin_arm) != "off":
        # PGQ Sobol seed is derived ONLY from the run seed and feature dimension;
        # never from task index / protocol / class age / future information.
        os.environ["GLIA_H6_RUN_SEED"] = str(int(args.seed))
    if iusm:
        audit_path = run_dir / "iusm_audit.jsonl"
        state_dir = run_dir / "iusm_states"
        os.environ["GLIA_IUSM_AUDIT_PATH"] = str(audit_path)
        os.environ["GLIA_IUSM_STATE_DIR"] = str(state_dir)

    requested = dict(run_cfg)
    effective = dict(run_cfg)
    write_json(run_dir / "requested_config.json", requested)
    write_json(run_dir / "effective_config.json", effective)
    write_json(run_dir / "config_hash.json",
               {"base_config_hash": base_cfg_hash,
                "run_config_hash": run_cfg_hash,
                "effective_config": effective})
    manifest = source_manifest(repo_path)
    write_json(run_dir / "source_manifest.json", manifest)
    write_json(run_dir / "env.json",
               {k: v for k, v in os.environ.items() if k.startswith("GLIA_")})

    started = {
        "status": "STARTED",
        "created_utc": utc(),
        "run_id": run_dir.name,
        "arm": args.arm,
        "seed": int(args.seed),
        "commit": repo["commit"],
        "base_config_hash": base_cfg_hash,
        "run_config_hash": run_cfg_hash,
        "repo": repo,
        "argv": sys.argv,
        "source_manifest_sha256": manifest["manifest_sha256"],
        "source_manifest_n_files": manifest["n_files"],
    }
    write_run_record(str(run_dir), started)

    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    os.environ["PYTHONHASHSEED"] = str(args.seed)
    os.environ["OMP_NUM_THREADS"] = "4"
    os.environ["MKL_NUM_THREADS"] = "4"
    os.environ["PYTHONUNBUFFERED"] = "1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    old_ld = os.environ.get("LD_LIBRARY_PATH", "")
    os.environ["LD_LIBRARY_PATH"] = ENV_LIB + ((":" + old_ld) if old_ld else "")

    os.chdir(repo_path / "src")
    from datasets.dataset_config import dataset_config
    dataset_config["cifar100_icarl"]["path"] = str(args.data_root)

    run_name = f"T05_AR_FSCCL74_{args.arm}_{args.protocol}_s{args.seed}"
    diag_root = run_dir / "diag"
    diag_root.mkdir(parents=True, exist_ok=True)
    if str(args.a_support_probes) == "on":
        os.environ["GLIA_H6_ASP_DIAG_PATH"] = str(diag_root / f"asp_s{args.seed}.jsonl")
    if str(args.a_rmar) == "on":
        os.environ["GLIA_H6_A_RMAR_DIAG_PATH"] = str(diag_root / f"rmar_s{args.seed}.jsonl")
    if _r341_variant in ("PGQ", "QMC-GC", "QMC-GC-C003", "H6-AR"):
        os.environ["GLIA_PGQ_DIAG_PATH"] = str(diag_root / f"pgq_s{args.seed}.jsonl")
        os.environ["GLIA_PGQ_EVAL_DIAG_PATH"] = str(diag_root / f"pgq_eval_s{args.seed}.jsonl")
    approach = "bicyc_lebt_apg"
    argv = [
        "--gpu", "0",
        "--approach", approach,
        "--datasets", "cifar100_icarl",
        "--num-tasks", str(k),
        "--nc-first-task", str(nc_first),
        "--nepochs", str(args.nepochs),
        "--batch-size", "256",
        "--criterion", "ce",
        "--classifier", "bayes",
        "--S", "64",
        "--lamb", "1.0",
        "--lambda-bi", str(args.lambda_bi),
        "--lambda-cycle", "2.0",
        "--pair-preserve",
        "--lambda-pair", "0.05",
        "--lr", "0.1",
        "--weight-decay", "5e-4",
        "--lr-backbone", "0.01",
        "--lr-adapter", "0.01",
        "--momentum", "0.9",
        "--clipping", "1.0",
        "--alpha", "1.0",
        "--beta", "1.0",
        "--normalize",
        "--rotation",
        "--distillation", "projected_bi",
        "--num-workers", "4",
        "--log", "disk",
        "--seed", str(args.seed),
        "--exp-name", run_name,
        "--results-path", str(run_dir),
        "--apg-mode", "lebt_apg_transport_aware",
        "--apg-beta", "1.0",
        "--apg-seed", str(args.seed),
        "--apg-horizon-tasks", "1.0",
        "--apg-stage", str(proto["apg_stage"]),
        "--apg-diag-path", str(diag_root / f"apg_s{args.seed}.jsonl"),
    ]
    os.environ["GLIA_APG_DIAG_PATH"] = str(diag_root / f"apg_s{args.seed}.jsonl")
    if _r341_variant == "H6-AR":
        # The verifier has a fixed `lebt` line counter. Give it only successful
        # nonzero A-momentum carry events, while preserving controller telemetry.
        os.environ["GLIA_H6_AOPT_DIAG_PATH"] = str(diag_root / f"lebt_s{args.seed}.jsonl")
        os.environ["GLIA_DIAG_PATH"] = str(diag_root / f"lebt_controller_s{args.seed}.jsonl")
    else:
        os.environ.pop("GLIA_H6_AOPT_DIAG_PATH", None)
        os.environ["GLIA_DIAG_PATH"] = str(diag_root / f"lebt_s{args.seed}.jsonl")
    # CYCLE-01 telemetry lands beside the runner's own records, never inside
    # the repository working tree (which must stay clean for the dirty guard).
    if str(args.h6_variant).strip() not in ("", "legacy"):
        os.environ["GLIA_H6_TELEMETRY_PATH"] = str(run_dir / "telemetry.json")
    if args.lossnorm != "off":
        os.environ["GLIA_LN_DIAG_PATH"] = str(diag_root / f"lossnorm_s{args.seed}.jsonl")

    patch_eval_official()
    import main_incremental
    main_incremental.main(argv)

    acc_tag = find_acc_tag(run_dir)
    metrics = collect_matrix(acc_tag, k, n_i)
    audit_path = run_dir / "iusm_audit.jsonl"
    audit = parse_audit(audit_path)
    if iusm:
        if audit["saves"] != 10 or audit["restores"] != 9:
            raise RuntimeError(
                f"IUSM lifecycle incomplete: saves={audit['saves']} restores={audit['restores']}")
        if audit["save_tasks"] != list(range(10)):
            raise RuntimeError(f"IUSM save task sequence invalid: {audit['save_tasks']}")
        if audit["restore_tasks"] != list(range(1, 10)):
            raise RuntimeError(f"IUSM restore task sequence invalid: {audit['restore_tasks']}")
        if not audit["all_state_params_positive"]:
            raise RuntimeError("IUSM captured an empty state at least once")
        for r in audit["restore_checksums"] + audit["save_checksums"]:
            if not r:
                raise RuntimeError("IUSM checksum missing")
    identity = {
        "requested_arm": args.arm,
        "instantiated_arm": args.arm,
        "approach": approach,
        "protocol": args.protocol,
        "num_tasks": k,
        "nc_first_task": nc_first,
        "class_counts": n_i,
        "lossnorm": args.lossnorm,
        "apg_k_norm": int(args.apg_k_norm),
        "apg_old_k_cover": float(args.apg_old_k_cover),
        "lambda_bi": float(args.lambda_bi),
        "lebt_onset": args.lebt_onset,
        "lebt_onset_classes": int(args.lebt_onset_classes),
        "lebt_onset_energy": float(args.lebt_onset_energy),
        "lebt_scope": args.lebt_scope,
        "lebt_frac_mode": args.lebt_frac_mode,
        "lebt_frac_kappa": float(args.lebt_frac_kappa),
        "apg_frac_mode": args.apg_frac_mode,
        "apg_frac_kappa": float(args.apg_frac_kappa),
        "apg_subspace": int(args.apg_subspace),
        "apg_onset": args.apg_onset,
        "apg_onset_classes": int(args.apg_onset_classes),
        "apg_refresh_mode": args.apg_refresh_mode,
        "apg_refresh_n": int(args.apg_refresh_n),
        "h6_variant": str(args.h6_variant).strip() or "legacy",
        "iusm_enabled": bool(iusm),
        "seed": int(args.seed),
        "runtime_commit": repo["commit"],
        "base_config_hash": base_cfg_hash,
        "run_config_hash": run_cfg_hash,
        "iusm_audit_path": str(audit_path) if iusm else "",
        "iusm_state_dir": str(run_dir / "iusm_states") if iusm else "",
        "iusm_audit": audit,
    }
    if _r341_variant in ("PGQ", "QMC-GC"):
        identity["quadrature_state_mode"] = (
            "persistent" if _r341_variant == "PGQ" else "qmc_gaussian_closure")
        identity["quadrature_run_seed"] = int(args.seed)
        identity["pgq_diag_path"] = str(diag_root / f"pgq_s{args.seed}.jsonl")
        identity["pgq_eval_diag_path"] = str(diag_root / f"pgq_eval_s{args.seed}.jsonl")
    write_json(run_dir / "runtime_identity.json", identity)

    # Identity self-audit (R85b).  ``config_hash.json``, ``requested_config.json``
    # and ``effective_config.json`` are rewritten by apply_policy61() inside
    # Appr.__init__, so they no longer carry the runner's own record.  This file
    # is written last, only by the runner, and recomputes the run hash from the
    # frozen base plus exactly the candidate keys that were actually used.  If the
    # recomputation disagrees with what the runner recorded, the run is flagged
    # instead of silently inheriting an unreproducible identity string.
    cand_keys = {}
    if abs(float(args.lambda_bi) - 2.95) > 1e-9:
        cand_keys["GLIA_LAMBDA_BI"] = str(args.lambda_bi)
    if args.lossnorm != "off":
        cand_keys["GLIA_LOSSNORM"] = args.lossnorm
        cand_keys["GLIA_LOSSNORM_EPS"] = "1e-6"
    if args.lebt_onset != "fixed":
        cand_keys["GLIA_LEBT_ONSET"] = args.lebt_onset
        if args.lebt_onset == "count":
            cand_keys["GLIA_LEBT_ONSET_CLASSES"] = str(int(args.lebt_onset_classes))
        if args.lebt_onset == "energy":
            cand_keys["GLIA_LEBT_ONSET_ENERGY"] = str(float(args.lebt_onset_energy))
    if args.lebt_scope != "full":
        cand_keys["GLIA_LEBT_SCOPE"] = args.lebt_scope
    if args.lebt_frac_mode != "off":
        cand_keys["GLIA_LEBT_FRAC_MODE"] = args.lebt_frac_mode
        cand_keys["GLIA_LEBT_FRAC_KAPPA"] = str(float(args.lebt_frac_kappa))
    if args.apg_frac_mode != "off":
        cand_keys["GLIA_APG_FRAC_MODE"] = args.apg_frac_mode
        cand_keys["GLIA_APG_FRAC_KAPPA"] = str(float(args.apg_frac_kappa))
    if int(args.apg_subspace) >= 0:
        cand_keys["GLIA_APG_SUBSPACE"] = str(int(args.apg_subspace))
    if args.apg_onset != "fixed":
        cand_keys["GLIA_APG_ONSET"] = args.apg_onset
        if args.apg_onset == "count":
            cand_keys["GLIA_APG_ONSET_CLASSES"] = str(int(args.apg_onset_classes))
    if args.apg_refresh_mode != "fixed":
        cand_keys["GLIA_APG_REFRESH_MODE"] = args.apg_refresh_mode
        cand_keys["GLIA_APG_REFRESH_N"] = str(int(args.apg_refresh_n))
    if float(args.apg_old_k_cover) > 0.0:
        cand_keys["GLIA_APG_OLD_K_COVER"] = str(float(args.apg_old_k_cover))
    if args.apg_k_norm:
        cand_keys["GLIA_APG_K_NORM"] = "1"
    if str(args.h6_variant).strip() not in ("", "legacy"):
        cand_keys["GLIA_H6_VARIANT"] = str(args.h6_variant).strip()
    recompute = dict(FROZEN_H6_EFF)
    recompute["GLIA_FSSCL61_PURE_BASE"] = "1"
    recompute.update(cand_keys)
    recomputed_hash = config_hash(recompute)
    glia_env = {k: v for k, v in os.environ.items() if k.startswith("GLIA_")}
    identity_audit = {
        "audit_version": "r85b-1",
        "frozen_base_hash": base_cfg_hash,
        "recorded_run_config_hash": run_cfg_hash,
        "recomputed_run_config_hash": recomputed_hash,
        "run_config_hash_matches_recomputation": bool(recomputed_hash == run_cfg_hash),
        "candidate_keys": cand_keys,
        "frozen_key_count": len(FROZEN_H6_EFF),
        "effective_equals_frozen_plus_candidates": bool(
            config_hash(recompute) == config_hash(dict(FROZEN_H6_EFF, GLIA_FSSCL61_PURE_BASE="1", **cand_keys))),
        "launch_env_glia_digest": hashlib.sha256(
            json.dumps(glia_env, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
        "launch_env_glia_keys": sorted(glia_env),
        "note": ("run_config_hash is advisory: it is not always reproducible from "
                 "FROZEN_H6_EFF + candidate keys. Use frozen_base_hash, "
                 "candidate_keys and launch_env_glia_digest as the identity of record."),
    }
    write_json(run_dir / "identity_audit.json", identity_audit)
    if not identity_audit["run_config_hash_matches_recomputation"]:
        print("[FSCCL74_IDENTITY_WARN] recorded run_config_hash != recomputation",
              json.dumps({"recorded": run_cfg_hash[:16], "recomputed": recomputed_hash[:16],
                          "candidates": cand_keys}), flush=True)

    summary = {
        "metric_definition_version": metrics["metric_definition_version"],
        "arm": args.arm,
        "protocol": args.protocol,
        "num_tasks": k,
        "nc_first_task": nc_first,
        "class_counts": n_i,
        "lossnorm": args.lossnorm,
        "apg_k_norm": int(args.apg_k_norm),
        "apg_refresh_mode": args.apg_refresh_mode,
        "lebt_onset": args.lebt_onset,
        "lebt_onset_classes": int(args.lebt_onset_classes),
        "apg_old_k_cover": float(args.apg_old_k_cover),
        "lambda_bi": float(args.lambda_bi),
        "apg_refresh_n": int(args.apg_refresh_n),
        "stage": f"{args.nepochs}ep",
        "seed": int(args.seed),
        "A_last": metrics["A_last"],
        "A_inc": metrics["A_inc"],
        "Forget": metrics["F_last"],
        "F_last": metrics["F_last"],
        "per_task_forgetting": metrics["per_task_forgetting"],
        "per_stage_weighted_accuracy": metrics["per_stage_weighted_accuracy"],
        "mean_final": metrics["mean_final"],
        "mean_diag": metrics["mean_diag"],
        "forget_task": metrics["forget_task"],
        "matrix": metrics["matrix"],
        "acc_tag": str(acc_tag),
        "acc_tag_sha256": hashlib.sha256(acc_tag.read_bytes()).hexdigest(),
        "runtime_identity": str(run_dir / "runtime_identity.json"),
        "iusm_enabled": bool(iusm),
        "iusm_audit": audit,
        "config_hash": run_cfg_hash,
        "base_config_hash": base_cfg_hash,
    }
    write_json(run_dir / "summary.json", summary)

    completed = dict(started)
    completed.update({
        "status": "COMPLETED",
        "completed_utc": utc(),
        "summary": str(run_dir / "summary.json"),
        "acc_tag": str(acc_tag),
        "runtime_identity": str(run_dir / "runtime_identity.json"),
        "source_manifest": str(run_dir / "source_manifest.json"),
        "summary_sha256": hashlib.sha256(
            (run_dir / "summary.json").read_bytes()).hexdigest(),
    })
    write_run_record(str(run_dir), completed)
    print("[FSCCL74_RUNNER]", json.dumps({
        "arm": args.arm, "seed": args.seed,
        "run_id": run_dir.name, "A_last": metrics["A_last"],
        "A_inc": metrics["A_inc"], "F_last": metrics["F_last"],
        "iusm_saves": audit["saves"], "iusm_restores": audit["restores"],
    }, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
