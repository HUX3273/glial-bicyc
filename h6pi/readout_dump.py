#!/usr/bin/env python3
"""H6-PI readout laboratory v3: one GPU pass, unlimited CPU readout experiments.

Why this exists
---------------
lab / lab2 recomputed a fixed list of variants inside the GPU loop, so every new
calibration idea needed another GPU pass.  v3 only dumps the *inputs* of every
possible readout:

  * test features ``x`` per boundary (float16), labels ``y`` (uint8);
  * the two distance matrices the code can form from stored statistics:
      d2_raw[c] = (x - mu_c)^T P_c (x - mu_c)               (H6 primary, raw features)
      d2_off[c] = (x/|x| - mu_c/|mu_c|)^T P_c (..)          (BiCyc official, normalised)
  * the per-class stored statistics needed by any calibration that claims to use
    "stored statistics only": transported trace, creation-time trace, accumulated
    prototype displacement, class birth task, class prior.

After this dump every scalar calibration family (per-class temperature, logdet,
prior, gate, mixtures, oracle) is pure CPU post-processing -- see
``sweep_readout.py``.  No training, no gradient, no RNG dependence; the dump is a
pure function of the saved snapshot.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

import numpy as np
import torch
import torch.nn.functional as F

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(ROOT))
from h6pi.readout_lab import DATA, PROTOCOL_DIR, PROTOCOL_FILES, maha  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--protocol", required=True, choices=sorted(PROTOCOL_FILES))
    ap.add_argument("--out", required=True)
    ap.add_argument("--gpu", type=int, default=0)
    ap.add_argument("--batch-size", type=int, default=512)
    args = ap.parse_args()
    os.environ["CUDA_VISIBLE_DEVICES"] = str(args.gpu)
    sys.path.insert(0, str(SRC))
    from datasets.dataset_config import dataset_config
    from datasets.data_loader import get_loaders
    from approach.models.resnet18 import resnet18

    proto = json.loads((PROTOCOL_DIR / PROTOCOL_FILES[args.protocol]).read_text(encoding="utf-8"))
    num_tasks, cpt = int(proto["num_tasks"]), int(proto["classes_per_task"])
    dataset_config["cifar100_icarl"]["path"] = str(DATA)
    dataset_config["cifar100_icarl"]["class_order"] = [int(x) for x in proto["flat_order"]]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.backends.cudnn.benchmark = True
    _, _, tst_loaders, _ = get_loaders(["cifar100_icarl"], num_tasks, cpt, args.batch_size,
                                       num_workers=4, pin_memory=False, validation=0.1)
    snap = pathlib.Path(args.run_dir) / "snap"
    n_snap = len(list(snap.glob("task*_model.pth")))
    boundaries = list(range(min(n_snap, num_tasks)))
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    # ---- stored-statistics bookkeeping (identical convention to lab2) ----
    fresh_trace: dict[int, float] = {}
    acc_sq_disp: dict[int, float] = {}
    first_task: dict[int, int] = {}
    prev_means = None
    meta_rows = []
    t0 = time.time()
    for t in boundaries:
        st = np.load(snap / f"task{t:02d}.npz")
        means = st["means"].astype(np.float64)
        covs = st["covs"].astype(np.float64)
        P_o = st["covs_inverted"].astype(np.float64)
        offset = [int(x) for x in st["task_offset"]]
        C, S = means.shape
        traces = np.trace(covs, axis1=1, axis2=2)
        for c in range(C):
            if c not in fresh_trace:
                fresh_trace[c] = float(traces[c])
                first_task[c] = int(sum(1 for o in offset[:-1] if o <= c) - 1)
        if prev_means is not None:
            for c in range(min(prev_means.shape[0], C)):
                d = means[c] - prev_means[c]
                acc_sq_disp[c] = acc_sq_disp.get(c, 0.0) + float((d ** 2).sum())
        prev_means = means

        # ---- the only GPU work: test features of this boundary's model ----
        model = resnet18(num_features=64, is_224=False)
        model.load_state_dict(torch.load(snap / f"task{t:02d}_model.pth", map_location="cpu"), strict=True)
        model.to(device).eval()
        xs, ys = [], []
        with torch.no_grad():
            for u in range(t + 1):
                for images, target in tst_loaders[u]:
                    xs.append(model(images.to(device)).float().cpu())
                    ys.append(target.long())
        x = torch.cat(xs).to(device)
        y = torch.cat(ys).to(device)
        del model
        torch.cuda.empty_cache()

        mu = torch.from_numpy(means).float().to(device)
        prec = torch.from_numpy(P_o).float().to(device)
        d2_raw = maha(x, mu, prec).cpu().numpy().astype(np.float32)
        d2_off = maha(F.normalize(x, p=2, dim=-1), F.normalize(mu, p=2, dim=-1), prec).cpu().numpy().astype(np.float32)

        class_counts = np.zeros(C, dtype=np.int64)
        y_np = y.cpu().numpy()
        for c in range(C):
            class_counts[c] = int((y_np == c).sum())
        # exact Gaussian normaliser per class (needed by any proper log-likelihood readout)
        sign, logdet = np.linalg.slogdet(covs + 1e-8 * np.eye(S))
        logdet = np.where(sign > 0, logdet, np.nan)
        np.savez_compressed(
            out / f"b{t:02d}.npz",
            x=x.cpu().numpy().astype(np.float16), y=y_np.astype(np.uint8),
            d2_raw=d2_raw, d2_off=d2_off,
            traces=traces.astype(np.float32),
            fresh=np.array([fresh_trace[c] for c in range(C)], dtype=np.float32),
            logdet=logdet.astype(np.float32),
            sq_disp=np.array([acc_sq_disp.get(c, 0.0) for c in range(C)], dtype=np.float32),
            class_task=np.array([first_task[c] for c in range(C)], dtype=np.int16),
            class_counts=class_counts, task_offset=np.array(offset, dtype=np.int64),
            classes_in_tasks=np.array(st["classes_in_tasks"], dtype=np.int64),
            is_normalization=np.array(bool(st["is_normalization"])),
            lebt_active=np.array(bool(st["lebt_active"])),
            apg_operator=st["apg_operator"].astype(np.float32),
            apg_K=st["apg_K"].astype(np.float32),
        )
        del x, y

        meta_rows.append({"boundary": t, "classes": int(C), "test_images": int(y_np.shape[0])})
        print(f"[lab3] boundary {t}: C={C} n={y_np.shape[0]} ({time.time() - t0:.0f}s)", flush=True)

    (out / "meta.json").write_text(json.dumps({"run_dir": str(args.run_dir), "protocol": args.protocol,
                                               "boundaries": boundaries, "rows": meta_rows}, indent=1))
    print("LAB3_DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
