"""Official BiCyC Appr + H6-PI per-task snapshots.

``--approach bicyc_pi_b0`` runs the *unmodified* official ``approach.bicyc.Appr``
training/evaluation path; the only addition is the side-effect-only
``SnapshotMixin`` (see ``h6pi_tools/snap.py``), which writes boundary state after
``train_loop`` returns and is a no-op when ``H6PI_SNAP_DIR`` is unset.
"""
from __future__ import annotations

from approach.bicyc import Appr as OfficialAppr
from h6pi_tools.snap import SnapshotMixin


class Appr(SnapshotMixin, OfficialAppr):
    pass
