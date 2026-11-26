"""Parameter-compatibility shim for the official LWF approach.

WHY: BiCyC's `main_incremental.py` builds `appr_kwargs` from `base_kwargs`, which
contains BiCyC-specific fields (`num_tasks`, `nc_first_task`, ...). The FACIL-original
`approach/lwf.py` predates those fields, so `Appr(net, device, **appr_kwargs)`
raises TypeError.

WHAT THIS DOES: keeps ONLY the kwargs that the official `__init__` actually declares,
prints the dropped names once for the audit trail, and delegates everything else to
`approach.lwf.Appr`. No algorithmic change, no hyperparameter change.
"""
import inspect

from approach.lwf import Appr as _Official

_ACCEPTED = set(inspect.signature(_Official.__init__).parameters)
_DROPPED = []


class Appr(_Official):
    def __init__(self, *args, **kwargs):
        keep = {k: v for k, v in kwargs.items() if k in _ACCEPTED}
        dropped = sorted(set(kwargs) - set(keep))
        if dropped:
            _DROPPED.append(tuple(dropped))
            if len(_DROPPED) == 1:
                print("[lwf_compat] dropped unsupported kwargs: %s" % dropped, flush=True)
        super().__init__(*args, **keep)

    # BiCyC's main_incremental also passes all_val_loader (used only by BiCyC's own
    # frozen-basis audit). The FACIL-original train_loop does not take it.
    def train_loop(self, t, trn_loader, val_loader, all_val_loader=None):
        return super().train_loop(t, trn_loader, val_loader)
