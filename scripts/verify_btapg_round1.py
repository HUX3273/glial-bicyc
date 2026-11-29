#!/usr/bin/env python
"""BT-APG R1 preflight and equivalence harness.

This script does NOT launch the 15-run formal matrix.  It performs the checks
that must pass before any formal run:

  * official-file hash audit against BASELINE_CODE_LOCK.md
  * archived-run config audit (lambda-cycle is read, not guessed)
  * the standalone APG unit tests
  * a 2-task x 2-epoch B0 equivalence test on a deterministic toy protocol

The B0 test compares the official ``bicyc`` Appr with
``bicyc_apg --apg-mode off``.  Off mode is a direct ``super()`` dispatch, so
this is a structural check; the toy run additionally compares per-batch CE
losses and post-step parameter checksums.

Run:
    python scripts/verify_btapg_round1.py --all
    python scripts/verify_btapg_round1.py --preflight
    python scripts/verify_btapg_round1.py --b0-equivalence
"""
import argparse
import copy
import hashlib
import importlib.machinery
import json
import os
import re
import subprocess
import sys
import types
from pathlib import Path
from typing import Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

# `src/datasets` is a namespace package; bind it before importing approach so
# a site-packages package named `datasets` cannot shadow it.
if "datasets" not in sys.modules:
    _ds = types.ModuleType("datasets")
    _ds.__path__ = [str(SRC / "datasets")]
    _ds.__spec__ = importlib.machinery.ModuleSpec("datasets", loader=None, is_package=True)
    _ds.__spec__.submodule_search_locations = [str(SRC / "datasets")]
    sys.modules["datasets"] = _ds

import numpy as np
import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms

from approach.bicyc import Appr as OfficialAppr
from approach.bicyc import CE
from approach.bicyc_apg import Appr as APGAppr


LOCK_PATH = ROOT / "BASELINE_CODE_LOCK.md"
DEFAULT_ARCHIVED = (
    ROOT / "evidence/runs/official_cf_lbi1_s1993/args-2026-11-25-21-51-15.txt"
)

PROTECTED_LOCAL = [
    "src/approach/bicyc.py",
    "src/main_incremental.py",
    "src/datasets/data_loader.py",
    "src/utils.py",
    "src/approach/models/resnet18.py",
]

EXPECTED_CONFIG = {
    "lamb": 1.0,
    "lambda_bi": 1.0,
    "lambda_cycle": 2.0,
    "pair_preserve": True,
    "lambda_pair": 0.05,
    "alpha": 1.0,
    "beta": 1.0,
    "nepochs": 200,
    "batch_size": 256,
    "S": 64,
    "num_tasks": 10,
    "nc_first_task": 10,
    "normalize": True,
    "rotation": True,
    "distillation": "projected_bi",
    "classifier": "bayes",
    "criterion": "ce",
}

OBSERVED_RESNET18_MD5 = "63743c728ce58d5ec52e69e0119c340b"
DATA_LOADER_TRACKS = {
    "local": "f3d5806b0d85af8a58d0c6efc842d4d4",
    "server": "202461662ddb0a003b41922ebf7594f1",
}


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_lock() -> Dict[str, str]:
    text = LOCK_PATH.read_text(encoding="utf-8")
    pairs = re.findall(r"\|\s*`([^`]+)`\s*\|\s*`([0-9a-fA-F]{32})`", text)
    out = {}
    for path, digest in pairs:
        if path.startswith("src/"):
            out[path] = digest.lower()
    return out


def check_hashes(track: str, accept_observed_resnet18: bool) -> dict:
    lock = parse_lock()
    results = {}
    ok = True
    for rel in PROTECTED_LOCAL:
        path = ROOT / rel
        actual = md5(path)
        if rel in lock:
            expected = lock[rel]
            if rel == "src/datasets/data_loader.py":
                expected = DATA_LOADER_TRACKS[track]
                status = "PASS" if actual == expected else "FAIL"
            else:
                status = "PASS" if actual == expected else "FAIL"
            ok = ok and status == "PASS"
        elif rel == "src/approach/models/resnet18.py":
            if accept_observed_resnet18 and actual == OBSERVED_RESNET18_MD5:
                expected = OBSERVED_RESNET18_MD5
                status = "OBSERVED_ONLY"
            else:
                expected = None
                status = "UNREGISTERED"
                ok = False
        else:
            expected = None
            status = "UNREGISTERED"
            ok = False
        results[rel] = {
            "expected": expected,
            "actual": actual,
            "status": status,
        }
    return {"ok": ok, "track": track, "files": results}


def load_archived(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def check_config(path: Path) -> dict:
    cfg = load_archived(path)
    diffs = []
    for key, expected in EXPECTED_CONFIG.items():
        if key not in cfg:
            diffs.append({"key": key, "expected": expected, "actual": "<missing>"})
        elif cfg[key] != expected:
            diffs.append({"key": key, "expected": expected, "actual": cfg[key]})
    return {
        "ok": not diffs,
        "source": str(path),
        "lambda_cycle": cfg.get("lambda_cycle"),
        "lambda_bi": cfg.get("lambda_bi"),
        "lamb": cfg.get("lamb"),
        "diffs": diffs,
    }


def run_unit_tests() -> dict:
    env = dict(os.environ)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = str(SRC) + (os.pathsep + existing if existing else "")
    proc = subprocess.run(
        [sys.executable, str(SRC / "approach/test_apg_geometry.py")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        universal_newlines=True,
    )
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout_tail": "\n".join(proc.stdout.splitlines()[-12:]),
        "stderr_tail": "\n".join(proc.stderr.splitlines()[-12:]),
    }


# ---------------------------------------------------------------------------
# Deterministic toy protocol for B0 equivalence
# ---------------------------------------------------------------------------

class ToyDataset(Dataset):
    """Small in-memory CIFAR-shaped dataset.

    `images` is uint8 HWC so the official create_distributions() path can use
    ClassMemoryDataset + the transform, while __getitem__ returns normalized
    tensors for train_backbone().
    """

    def __init__(self, offset: int = 0, n_classes: int = 10, per_class: int = 16, seed: int = 0):
        g = torch.Generator().manual_seed(seed)
        x = (torch.rand(n_classes * per_class, 3, 32, 32, generator=g) * 255).byte()
        self.images = x.permute(0, 2, 3, 1).numpy()  # HWC uint8
        self.labels = [offset + i // per_class for i in range(n_classes * per_class)]
        self.transform = transforms.Compose([
            transforms.ToTensor(),
            transforms.Normalize((0.5071, 0.4866, 0.4409), (0.2009, 0.1984, 0.2023)),
        ])

    def __len__(self):
        return len(self.labels)

    def __getitem__(self, index):
        img = torch.from_numpy(self.images[index]).permute(2, 0, 1).float() / 255.0
        mean = torch.tensor((0.5071, 0.4866, 0.4409), dtype=img.dtype).view(3, 1, 1)
        std = torch.tensor((0.2009, 0.1984, 0.2023), dtype=img.dtype).view(3, 1, 1)
        return (img - mean) / std, int(self.labels[index])


def make_loader(ds: ToyDataset) -> Tuple[DataLoader, DataLoader]:
    trn = DataLoader(ds, batch_size=32, shuffle=True, drop_last=True, num_workers=0)
    val = DataLoader(ds, batch_size=32, shuffle=False, drop_last=True, num_workers=0)
    return trn, val


def state_max_diff(a: Dict[str, torch.Tensor], b: Dict[str, torch.Tensor]) -> float:
    diffs = []
    for key in a:
        diffs.append(float((a[key].float() - b[key].float()).abs().max()))
    return max(diffs) if diffs else 0.0


def snapshot(model: torch.nn.Module) -> Dict[str, torch.Tensor]:
    return {k: v.detach().clone() for k, v in model.state_dict().items()}


def b0_equivalence(device: str = "cpu") -> dict:
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)

    kwargs = dict(
        model=None,
        device=device,
        nepochs=2,
        lr=0.1,
        lr_min=1e-4,
        lr_factor=3,
        lr_patience=5,
        clipgrad=1,
        momentum=0.9,
        wd=5e-4,
        multi_softmax=False,
        wu_nepochs=0,
        wu_lr_factor=1,
        fix_bn=False,
        eval_on_train=False,
        num_tasks=2,
        nc_first_task=10,
        datasets="cifar100_icarl",
        logger=None,
        N=100,
        alpha=1.0,
        lr_backbone=0.01,
        lr_adapter=0.01,
        beta=1.0,
        distillation="projected_bi",
        use_224=False,
        S=64,
        rotation=False,  # toy protocol keeps the loop small; rotation is copied verbatim
        criterion="ce",
        lamb=1.0,
        adaptation_strategy="none",
        pretrained_net=False,
        normalize=True,
        shrink=0.0,
        multiplier=32,
        classifier="bayes",
        nnet="resnet18",
        lambda_bi=1.0,
        lambda_cycle=2.0,
        pair_preserve=True,
        lambda_pair=0.05,
        rho_ce=0.0,
        lambda_fp_ce=0.0,
        fp_use_grad_norm=False,
        lambda_fp_gn=0.0,
        DA_lr=0.0,
        DA_wd=0.0,
    )

    ds0 = ToyDataset(offset=0, seed=101)
    ds1 = ToyDataset(offset=10, seed=202)

    ce_losses: List[float] = []
    step_hashes: List[str] = []

    orig_ce_forward = CE.forward
    orig_sgd_step = torch.optim.SGD.step

    def ce_forward(self, features, targets):
        out = orig_ce_forward(self, features, targets)
        ce_losses.append(float(out[0].detach()))
        return out

    def sgd_step(self, closure=None):
        out = orig_sgd_step(self, closure)
        h = hashlib.md5()
        for group in self.param_groups:
            for p in group["params"]:
                h.update(p.detach().cpu().numpy().tobytes())
        step_hashes.append(h.hexdigest())
        return out

    CE.forward = ce_forward
    torch.optim.SGD.step = sgd_step
    try:
        def run(cls, extra=None):
            nonlocal ce_losses, step_hashes
            ce_losses = []
            step_hashes = []
            torch.manual_seed(20261129)
            np.random.seed(20261129)
            import utils
            utils.seed_everything(seed=20261129)
            appr = cls(**kwargs, **(extra or {}))
            initial = snapshot(appr.model)

            appr.task_offset = [0]
            trn0, val0 = make_loader(ds0)
            appr.train_backbone(0, trn0, val0, 10)
            appr.create_distributions(0, trn0, val0, 10)

            appr.old_model = copy.deepcopy(appr.model).eval()
            appr.task_offset = [0, 10]
            trn1, val1 = make_loader(ds1)
            appr.train_backbone(1, trn1, val1, 10)
            appr.create_distributions(1, trn1, val1, 10)

            return {
                "initial": initial,
                "final": snapshot(appr.model),
                "distiller": snapshot(appr.distiller_module),
                "adapter": snapshot(appr.adapter_module),
                "means": appr.means.detach().clone(),
                "covs": appr.covs.detach().clone(),
                "ce_losses": list(ce_losses),
                "step_hashes": list(step_hashes),
            }

        official = run(OfficialAppr)
        plugin = run(APGAppr, {"apg_mode": "off"})
    finally:
        CE.forward = orig_ce_forward
        torch.optim.SGD.step = orig_sgd_step

    checks = {
        "initial_params_max_abs": state_max_diff(official["initial"], plugin["initial"]),
        "final_params_max_abs": state_max_diff(official["final"], plugin["final"]),
        "distiller_params_max_abs": state_max_diff(official["distiller"], plugin["distiller"]),
        "adapter_params_max_abs": state_max_diff(official["adapter"], plugin["adapter"]),
        "means_max_abs": float((official["means"] - plugin["means"]).abs().max()),
        "covs_max_abs": float((official["covs"] - plugin["covs"]).abs().max()),
        "ce_loss_count": [len(official["ce_losses"]), len(plugin["ce_losses"])],
        "ce_loss_max_abs": float(np.max(np.abs(
            np.asarray(official["ce_losses"]) - np.asarray(plugin["ce_losses"])
        ))) if len(official["ce_losses"]) == len(plugin["ce_losses"]) else float("inf"),
        "step_hash_count": [len(official["step_hashes"]), len(plugin["step_hashes"])],
        "step_hashes_equal": official["step_hashes"] == plugin["step_hashes"],
    }
    checks["ok"] = (
        checks["initial_params_max_abs"] <= 1e-7
        and checks["final_params_max_abs"] <= 1e-6
        and checks["distiller_params_max_abs"] <= 1e-6
        and checks["adapter_params_max_abs"] <= 1e-6
        and checks["means_max_abs"] <= 1e-6
        and checks["covs_max_abs"] <= 1e-6
        and checks["ce_loss_max_abs"] <= 1e-6
        and checks["step_hashes_equal"]
    )
    return checks


def apg_smoke(device: str = "cpu", diag_path: Path = None, mode: str = "plastic") -> dict:
    """Run one APG mode on the toy protocol and audit its diagnostic stream."""
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)

    kwargs = dict(
        model=None,
        device=device,
        nepochs=2,
        lr=0.1,
        lr_min=1e-4,
        lr_factor=3,
        lr_patience=5,
        clipgrad=1,
        momentum=0.9,
        wd=5e-4,
        multi_softmax=False,
        wu_nepochs=0,
        wu_lr_factor=1,
        fix_bn=False,
        eval_on_train=False,
        num_tasks=2,
        nc_first_task=10,
        datasets="cifar100_icarl",
        logger=None,
        N=100,
        alpha=1.0,
        lr_backbone=0.01,
        lr_adapter=0.01,
        beta=1.0,
        distillation="projected_bi",
        use_224=False,
        S=64,
        rotation=False,
        criterion="ce",
        lamb=1.0,
        adaptation_strategy="none",
        pretrained_net=False,
        normalize=True,
        shrink=0.0,
        multiplier=32,
        classifier="bayes",
        nnet="resnet18",
        lambda_bi=1.0,
        lambda_cycle=2.0,
        pair_preserve=True,
        lambda_pair=0.05,
        rho_ce=0.0,
        lambda_fp_ce=0.0,
        fp_use_grad_norm=False,
        lambda_fp_gn=0.0,
        DA_lr=0.0,
        DA_wd=0.0,
    )

    ds0 = ToyDataset(offset=0, seed=101)
    ds1 = ToyDataset(offset=10, seed=202)
    if diag_path is None:
        diag_path = ROOT / f"results/BTAPG_R1/apg_diag/_smoke_{mode}.jsonl"
    diag_path.parent.mkdir(parents=True, exist_ok=True)
    if diag_path.exists():
        diag_path.unlink()

    torch.manual_seed(20261129)
    np.random.seed(20261129)
    import utils
    utils.seed_everything(seed=20261129)
    appr = APGAppr(
        **kwargs,
        apg_mode=mode,
        apg_seed=1993,
        apg_diag_path=str(diag_path),
        apg_horizon_tasks=1.0,
    )
    appr.task_offset = [0]
    trn0, val0 = make_loader(ds0)
    appr.pre_train_process(0, trn0)
    appr.train_backbone(0, trn0, val0, 10)
    appr.old_model = copy.deepcopy(appr.model).eval()
    appr.task_offset = [0, 10]
    trn1, val1 = make_loader(ds1)
    appr.pre_train_process(1, trn1)
    appr.train_backbone(1, trn1, val1, 10)

    records = []
    with diag_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))

    batch_recs = [r for r in records if r.get("event") == "batch"]
    init_recs = [r for r in records if r.get("event") == "init"]
    task_end = [r for r in records if r.get("event") == "task_end"]
    checks = {
        "mode": mode,
        "diag_path": str(diag_path),
        "n_records": len(records),
        "init_present": bool(init_recs),
        "top_k_is_43": bool(init_recs and init_recs[0].get("top_k") == 43),
        "rho_recorded": bool(init_recs and init_recs[0].get("rho") is not None),
        "batch_records": len(batch_recs),
        "q_seen_nonzero": any(r.get("q", {}).get("q_nonzero_fraction", 0) > 0 for r in batch_recs),
        "q_seen_saturated": any(r.get("q", {}).get("q_saturated_fraction", 0) > 0 for r in batch_recs),
        "K_seen_nonzero": any(r.get("K", {}).get("K_trace", 0) > 0 for r in batch_recs),
        "P_seen_non_identity": any(not r.get("P_is_identity", True) for r in batch_recs),
        "P_seen_changed": any(r.get("P_delta_fro", 0) > 0 for r in batch_recs),
        "cls_grad_seen": any(r.get("grad_cls_norm_before", 0) > 0 for r in batch_recs),
        "distill_grad_seen": any(r.get("grad_distill_norm_before", 0) > 0 for r in batch_recs),
        "task_end_present": len(task_end) >= 2,
    }
    if mode in ("plastic", "shuffled", "isotropic"):
        checks["distill_path_unchanged"] = all(
            abs(r.get("grad_distill_norm_before", 0) - r.get("grad_distill_norm_after", 0)) < 1e-6
            for r in batch_recs
            if r.get("grad_distill_norm_before", 0) > 0
        )
    else:
        # B1 routes the D path too; it must actually move.
        checks["distill_path_routed"] = any(
            abs(r.get("grad_distill_norm_before", 0) - r.get("grad_distill_norm_after", 0)) > 1e-8
            for r in batch_recs
            if r.get("grad_distill_norm_before", 0) > 0
        )
    checks["ok"] = all([
        checks["init_present"],
        checks["top_k_is_43"],
        checks["rho_recorded"],
        checks["batch_records"] > 0,
        checks["q_seen_nonzero"],
        checks["K_seen_nonzero"],
        checks["P_seen_non_identity"],
        checks["P_seen_changed"],
        checks["cls_grad_seen"],
        checks["distill_grad_seen"],
        checks.get("distill_path_unchanged", True),
        checks.get("distill_path_routed", True),
        checks["task_end_present"],
    ])
    return checks


def apg_smoke_all(device: str = "cpu") -> dict:
    modes = ("all", "plastic", "shuffled", "isotropic")
    results = {mode: apg_smoke(device=device, mode=mode) for mode in modes}
    return {"ok": all(r["ok"] for r in results.values()), "modes": results}


# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--archived-args", type=Path, default=DEFAULT_ARCHIVED)
    ap.add_argument("--track", choices=sorted(DATA_LOADER_TRACKS), default="local")
    ap.add_argument("--accept-observed-resnet18", action="store_true",
                    help="Accept the measured resnet18 md5 even though the lock file has no entry.")
    ap.add_argument("--preflight", action="store_true")
    ap.add_argument("--b0-equivalence", action="store_true")
    ap.add_argument("--apg-smoke", action="store_true")
    ap.add_argument("--apg-all-modes", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--emit-config", action="store_true",
                    help="Print the archived config as JSON and exit.")
    args = ap.parse_args()

    if args.emit_config:
        print(json.dumps(load_archived(args.archived_args), ensure_ascii=False))
        return 0

    do_preflight = args.preflight or args.all
    do_b0 = args.b0_equivalence or args.all
    do_smoke = args.apg_smoke
    do_all_modes = args.apg_all_modes or args.all
    if not (do_preflight or do_b0 or do_smoke or do_all_modes):
        ap.error("choose --preflight, --b0-equivalence, --apg-smoke, --apg-all-modes, or --all")

    report = {"ok": True}
    if do_preflight:
        report["hashes"] = check_hashes(args.track, args.accept_observed_resnet18)
        report["config"] = check_config(args.archived_args)
        report["unit_tests"] = run_unit_tests()
        report["ok"] = all([
            report["hashes"]["ok"],
            report["config"]["ok"],
            report["unit_tests"]["ok"],
        ])

    if do_b0:
        report["b0_equivalence"] = b0_equivalence()
        report["ok"] = report["ok"] and report["b0_equivalence"]["ok"]

    if do_smoke:
        report["apg_smoke"] = apg_smoke()
        report["ok"] = report["ok"] and report["apg_smoke"]["ok"]

    if do_all_modes:
        report["apg_all_modes"] = apg_smoke_all()
        report["ok"] = report["ok"] and report["apg_all_modes"]["ok"]

    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
