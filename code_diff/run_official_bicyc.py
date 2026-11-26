"""Run OFFICIAL BiCyc main_incremental.py unchanged, with DECLARED data/env plumbing.

NOT changed: any BiCyc algorithm source (approach/*, main_incremental.py,
datasets/*, networks/*) -- run byte-for-byte from third_party/BiCyc/src/.

Declared adaptations (for reviewer audit):
  1. LD_LIBRARY_PATH set by SHELL (system libstdc++ too old for PIL/torchvision).
  2. torchvision CIFAR100 md5 gates disabled (train/test/meta) so locally
     regenerated CIFAR-100 pickle files -- made from the SAME cifar100_arrays.npz
     that our B0P3 uses -- pass integrity. No images/labels altered.
  3. Data placed at official hardcoded path /data/cifar100/cifar-100-python/.
  4. --seed 1993 / 1994 passed explicitly (official script uses 0-4 by default).

Launch (from BiCyc/src):
  CUDA_VISIBLE_DEVICES=6 LD_LIBRARY_PATH=.../lib:$LD_LIBRARY_PATH \
  python run_official_bicyc.py --approach bicyc --datasets cifar100_icarl \
    --num-tasks 10 --nc-first-task 10 --nepochs 200 --batch-size 256 \
    --criterion ce --classifier bayes --S 64 --lamb 5 --lr 0.1 --weight-decay 5e-4 \
    --normalize --rotation --distillation projected_bi \
    --lambda-bi 5 --lambda-cycle 2 --pair-preserve --lambda-pair 0.05 \
    --seed 1993 --exp-name official_s1993 --results-path ../results_official/
"""
import os, sys

from torchvision.datasets import cifar as _cifar
_cifar.CIFAR100.train_list = [(fn, None) for fn, _ in _cifar.CIFAR100.train_list]
_cifar.CIFAR100.test_list = [(fn, None) for fn, _ in _cifar.CIFAR100.test_list]
_cifar.CIFAR100.meta = dict(_cifar.CIFAR100.meta)
_cifar.CIFAR100.meta["md5"] = None

SRC = "/data/hxz/official_repro/BiCyc/src"
sys.path.insert(0, SRC)
os.chdir(SRC)

import main_incremental
main_incremental.main()
