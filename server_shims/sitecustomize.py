"""Server-local data-root shim for the BT-APG R1-S run.

The official data_loader asks torchvision for /data/cifar100. That path on this
host contains a non-standard CIFAR-100 pickle (key ``labels``, not
``fine_labels``), so torchvision's integrity check refuses it. The standard
CIFAR-100 copy is staged at <worktree>/data/cifar100 and is used only when the
requested root is exactly /data/cifar100. The official data_loader source is
not modified.
"""
import os

import torchvision.datasets as _tvds

_ORIG_CIFAR100 = _tvds.CIFAR100
_LOCAL_CIFAR100 = "/data/hxz/official_repro/BiCyc_btapg_r1s/data/cifar100"


class CIFAR100(_ORIG_CIFAR100):
    def __init__(self, root, *args, **kwargs):
        if os.path.abspath(str(root)) == "/data/cifar100" and os.path.isdir(
            os.path.join(_LOCAL_CIFAR100, "cifar-100-python")
        ):
            root = _LOCAL_CIFAR100
        super(CIFAR100, self).__init__(root, *args, **kwargs)


_tvds.CIFAR100 = CIFAR100
