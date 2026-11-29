"""LEBT x APG functional-channel fusion (R1-S3).

This module is a *new* sibling plugin.  It does not modify either parent
implementation (``bicyc_lebt`` or ``bicyc_apg``).

Functional definition
---------------------
The audit of the real code shows that LEBT does not own a separate optimizer
step.  Its ``P_A/P_D`` routers act on the A/D adapters and on the bidirectional
distillation loss; only the terms that depend on the new-task feature
``z_new`` inject gradient into the backbone.  APG's ``route_gradient`` acts at
the same 64-D feature tensor.  Since backward is linear, the two channels can
be separated *at the feature tensor* without inventing a new parameter group:

    transport-aware (C3)
        features_cls = P(features)      # CE + anti-collapse: plastic channel
        features_kd  = features         # LEBT A/D + prototype transport: untouched
        => g_backbone = P^T g_plastic + g_transport

    naive (C5)
        features_cls = P(features)
        features_kd  = P(features)
        => g_backbone = P^T (g_plastic + g_transport)

``P`` is APG's activity-geometry operator.  This is the real-code realisation
of ``Delta theta_fused = P_APG Delta theta_plastic + Delta theta_transport``;
it is not a claim that LEBT has an independent parameter update.

The APG base modes are reused verbatim: ``plastic`` -> transport-aware and
``all`` -> naive.  Isotropic / shuffled controls are also available through
the same class for C4 diagnostics.
"""
from __future__ import annotations

import os

from approach.bicyc_lebt import Appr as LEBTAppr
from approach.bicyc_apg import Appr as APGAppr, _FUSION_MODES


_FUSION_TO_BASE = {
    "lebt_apg_transport_aware": "plastic",
    "lebt_apg_naive": "all",
}


class Appr(LEBTAppr, APGAppr):
    """Official BiCyC + LEBT transport + APG plastic-channel routing."""

    def __init__(self, *args, apg_mode: str = "lebt_apg_transport_aware", **kwargs):
        raw = str(apg_mode).lower()
        if raw in _FUSION_TO_BASE:
            base_mode = _FUSION_TO_BASE[raw]
            self.fusion_arm = raw
        else:
            base_mode = raw
            self.fusion_arm = {
                "off": "lebt_apg_off",
                "plastic": "lebt_apg_plastic",
                "all": "lebt_apg_all",
                "shuffled": "lebt_apg_shuffled",
                "isotropic": "lebt_apg_isotropic",
            }.get(raw, raw)

        super().__init__(*args, apg_mode=base_mode, **kwargs)

        if raw in _FUSION_TO_BASE and not self.lebt_mode:
            raise RuntimeError(
                f"{raw} requires GLIA_VAR=lebt; got "
                f"{os.environ.get('GLIA_VAR', 'base')!r}"
            )

    def _apg_emit(self, record: dict):
        rec = dict(record)
        rec["mode"] = self.fusion_arm
        rec["apg_base_mode"] = self.apg_mode
        super()._apg_emit(rec)

    def adapt_distributions(self, t, trn_loader, val_loader):
        # C5 diagnostic: the naive arm also applies the *same* P to the adapter
        # transport update.  C3/C4 deliberately do not set this attribute, so
        # their adapter path remains the original LEBT path bit-for-bit.
        if self.fusion_arm == "lebt_apg_naive" and self.lebt_mode:
            self._lebt.apg_adapter_operator = self._current_operator()
        return super().adapt_distributions(t, trn_loader, val_loader)
