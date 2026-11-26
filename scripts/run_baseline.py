"""Run an official FACIL-style baseline through BiCyC's main_incremental.

Registers `<name>_compat` into `approach.__all__` at runtime (so argparse accepts
`--approach ewc_compat`), then calls the official main. No official file is edited.
"""
import os
import sys

BICYC_SRC = os.environ.get("BICYC_SRC", "/data/hxz/official_repro/BiCyc/src")
sys.path.insert(0, BICYC_SRC)

import approach

name = os.environ.get("BASELINE_APPROACH", "ewc_compat")
if name not in approach.__all__:
    approach.__all__.append(name)

from torchvision.datasets import cifar as _cifar
_cifar.CIFAR100.train_list = [(fn, None) for fn, _ in _cifar.CIFAR100.train_list]
_cifar.CIFAR100.test_list = [(fn, None) for fn, _ in _cifar.CIFAR100.test_list]
_cifar.CIFAR100.meta = dict(_cifar.CIFAR100.meta)
_cifar.CIFAR100.meta["md5"] = None

os.chdir(BICYC_SRC)
import main_incremental
main_incremental.main()
