"""Independent evaluator for a saved LLL_Net checkpoint (dual-evaluator audit).

The training loop logs `acc_tag` through `appr.eval`, which depends on the plugin.
This script re-scores `models/task{T}.ckpt` WITHOUT the plugin:
  build the official resnet18 + LLL_Net (same task list), load the state dict,
  and for each task u run the CIFAR-100 test images of classes 10u..10u+9,
  restrict the logits to those 10 columns, argmax, accuracy.

That is exactly the task-agnostic (`acc_tag`) protocol, computed independently of
`approach/bicyc_lebt.py`.

Usage (on the server):
    PYTHONPATH=src python scripts/reeval_checkpoint.py \
        --ckpt <run>/models/task9.ckpt --data /data/hxz/data/cifar100 --basetask 10

Prints per-task accuracy and their mean (= A_last), so it can be compared with the
t=9 row of raw_log-*.txt.
"""
from __future__ import annotations

import argparse
import os
import sys

import torch
import torchvision
from torchvision import transforms


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", required=True)
    ap.add_argument("--data", default="/data/hxz/data/cifar100")
    ap.add_argument("--basetask", type=int, default=10)
    ap.add_argument("--ntasks", type=int, default=10)
    ap.add_argument("--batch", type=int, default=256)
    ap.add_argument("--no-perm", action="store_true",
                    help="diagnostic: use raw label order instead of the icarl class_order")
    a = ap.parse_args()

    from networks.network import LLL_Net
    from networks import set_tvmodel_head_var

    device = "cuda" if torch.cuda.is_available() else "cpu"
    taskcla = [(t, a.basetask) for t in range(a.ntasks)]
    # `--network resnet18` is a torchvision model (networks.tvmodels), so rebuild it the
    # same way main_incremental does. The checkpoint keys are `model.*` + `heads.N.*`
    # with heads.N = [10, 512], i.e. the standard ResNet-18 feature width.
    init_model = torchvision.models.resnet18(weights=None)
    set_tvmodel_head_var(init_model)
    net = LLL_Net(init_model, taskcla, remove_existing_head=True)
    # LLL_Net creates heads lazily; the checkpoint stores `heads.N.*`, so materialise
    # all N heads BEFORE load_state_dict, otherwise the head weights are dropped.
    for _t, _n in taskcla:
        net.add_head(_n)
    net = net.to(device)
    sd = torch.load(a.ckpt, map_location=device)
    missing, unexpected = net.load_state_dict(sd, strict=False)
    print(f"[ckpt] loaded {a.ckpt}")
    print(f"[ckpt] missing={len(missing)} unexpected={len(unexpected)}")
    if unexpected:
        print(f"[ckpt] unexpected keys: {list(unexpected)[:6]}")
    net.eval()

    tf = transforms.Compose([
        transforms.ToTensor(),
        # dataset_config['cifar100_icarl']['normalize']
        transforms.Normalize((0.5071, 0.4866, 0.4409), (0.2009, 0.1984, 0.2023)),
    ])
    # NOTE: torchvision's CIFAR100 loader refuses this copy because the local
    # cifar-100-python files were regenerated (md5 gate disabled in the runner).
    # Read the official pickle directly instead.
    import pickle
    import numpy as np
    with open(os.path.join(a.data, "cifar-100-python", "test"), "rb") as fh:
        blob = pickle.load(fh, encoding="latin1")
    arr = blob["data"].reshape(-1, 3, 32, 32).astype(np.uint8)
    # blob['data'] is NCHW; ToTensor expects HWC, so transpose each image back.
    imgs = torch.stack([tf(x.transpose(1, 2, 0)) for x in arr])
    raw = blob["labels"] if "labels" in blob else blob["fine_labels"]
    raw = torch.tensor(raw, dtype=torch.long)

    # The benchmark does NOT use the raw 0..99 label order: `cifar100_icarl` applies a
    # fixed class_order permutation, so "task u" holds class_order[10u:10u+10] and the
    # head's column j corresponds to that position. Map original label -> position.
    from datasets.dataset_config import dataset_config
    class_order = dataset_config["cifar100_icarl"]["class_order"]
    pos_of = torch.empty(100, dtype=torch.long)
    for pos, cls in enumerate(class_order):
        pos_of[cls] = pos
    labels = raw if a.no_perm else pos_of[raw]

    accs = []
    with torch.no_grad():
        for u in range(a.ntasks):
            lo, hi = u * a.basetask, (u + 1) * a.basetask
            idx = ((labels >= lo) & (labels < hi)).nonzero(as_tuple=True)[0]
            correct = 0
            for s in range(0, idx.numel(), a.batch):
                b = idx[s:s + a.batch]
                # LLL_Net.forward returns a LIST of per-head logits (one head per task).
                logits = net(imgs[b].to(device))[u]
                pred = logits.argmax(1)
                correct += int((pred == (labels[b].to(device) - lo)).sum())
            acc = 100.0 * correct / idx.numel()
            accs.append(acc)
            print(f"  task {u}: {acc:.4f}  (n={idx.numel()})")

    print(f"\nA_last (independent) = {sum(accs) / len(accs):.4f}")
    print("per-task:", " ".join(f"{x:.2f}" for x in accs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
