"""H6 (``bicyc_lebt_apg.Appr``) + H6-PI per-task snapshots.

``--approach bicyc_pi_h6`` is the frozen H6 training/evaluation path
(``LEBTAppr`` x ``APGAppr``) with only the side-effect-only ``SnapshotMixin``.
The H6 profile (H6_eff for T10, H6-EFF-PHASE20 for T20, optionally with explicit
candidate overrides) is installed by ``h6pi/run_pi.py`` through
``glia61.config.FROZEN_H6_EFF`` before construction, exactly like
``bicyc_h6_phase20`` does for the T20 profile.  No H6 mathematics is changed
here.
"""
from __future__ import annotations

from approach.bicyc_lebt_apg import Appr as H6Appr
from h6pi_tools.snap import SnapshotMixin


class Appr(SnapshotMixin, H6Appr):
    pass
