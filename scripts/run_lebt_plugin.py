"""Launch the OFFICIAL BiCyC main with the LEBT plugin approach.

No official source file is modified: `src/` is the upstream BiCyC tree plus exactly two
ADDED files (`src/approach/bicyc_lebt.py`, `src/approach/lebt_controller.py`).
Two runtime-only actions:

  1. `approach.__all__.append("bicyc_lebt")` so argparse accepts
     `--approach bicyc_lebt` (main_incremental builds its choices from __all__).
  2. Import `approach.bicyc_lebt`, whose `Appr` subclasses the official one.

WHY NOT MONKEY-PATCH `approach.bicyc.Appr`:
    bicyc.py:132 calls `super(Appr, self).__init__(...)` where `Appr` is the
    module-global class name. Replacing it makes that anchor point to the new
    subclass, which recurses into `_OfficialAppr.__init__` again and finally
    raises `TypeError: Appr.__init__() got an unexpected keyword argument
    'exemplars_dataset'`. A sibling module keeps the official globals intact.

Usage:
    python run_lebt_plugin.py --approach bicyc_lebt <other official args...>

Source tree:
    BICYC_SRC env var, else <repo>/src, else /data/hxz/official_repro/BiCyC/src.
    The launcher asserts the imported `approach` package lives inside it, so a
    second BiCyC checkout can never be mixed in silently.
"""
import os
import sys

# Source tree resolution order:
#   1. BICYC_SRC env var (explicit, always wins)
#   2. <repo>/src  -- this repository's src/, which IS the official tree + plugin
#   3. server default -- deployed layout where the official checkout lives apart
_HERE = os.path.dirname(os.path.abspath(__file__))
_REPO_SRC = os.path.join(os.path.dirname(_HERE), "src")
_SERVER_SRC = "/data/hxz/official_repro/BiCyc/src"

if os.environ.get("BICYC_SRC"):
    BICYC_SRC = os.environ["BICYC_SRC"]
elif os.path.isfile(os.path.join(_REPO_SRC, "main_incremental.py")):
    BICYC_SRC = _REPO_SRC
else:
    BICYC_SRC = _SERVER_SRC
BICYC_SRC = os.path.abspath(BICYC_SRC)

# torchvision md5 gates off (locally regenerated CIFAR-100, identical pixels)
from torchvision.datasets import cifar as _cifar
_cifar.CIFAR100.train_list = [(fn, None) for fn, _ in _cifar.CIFAR100.train_list]
_cifar.CIFAR100.test_list = [(fn, None) for fn, _ in _cifar.CIFAR100.test_list]
_cifar.CIFAR100.meta = dict(_cifar.CIFAR100.meta)
_cifar.CIFAR100.meta["md5"] = None

sys.path.insert(0, BICYC_SRC)

# --- invariant: exactly one BiCyC checkout importable as `approach`
import importlib.util as _iu
_spec = _iu.find_spec("approach")
if _spec is None or not _spec.origin.startswith(BICYC_SRC):
    raise SystemExit("FATAL: `approach` resolved outside %s (%s)"
                     % (BICYC_SRC, getattr(_spec, "origin", None)))
print("[plugin] BICYC_SRC = %s" % BICYC_SRC, flush=True)

# --- 1) register the approach name (runtime only)
import approach
if "bicyc_lebt" not in approach.__all__:
    approach.__all__.append("bicyc_lebt")

# --- 2) sanity: the plugin must be a subclass of the untouched official Appr
import approach.bicyc as _ob
import approach.bicyc_lebt as _pl
if not issubclass(_pl.Appr, _ob.Appr):
    raise SystemExit("FATAL: bicyc_lebt.Appr is not a subclass of approach.bicyc.Appr")
print("[plugin] using approach.bicyc_lebt.Appr (%s hooks)" %
      len([m for m in vars(_pl.Appr) if not m.startswith("__")]), flush=True)

os.chdir(BICYC_SRC)
import main_incremental
main_incremental.main()
