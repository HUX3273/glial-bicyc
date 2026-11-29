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

import numpy as np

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

        # R1-S4 search knobs, all default-off.
        #   GLIA_APG_BLEND:  P_eff = (1-b) I + b P_APG
        #   GLIA_APG_OLD_PROJ / _MIX:  mix APG with an old-class
        #       between-class projection  I - lambda Q Q^T
        self.apg_blend = float(os.environ.get("GLIA_APG_BLEND", "1.0"))
        self.apg_old_proj = float(os.environ.get("GLIA_APG_OLD_PROJ", "0.0"))
        self.apg_old_mix = float(os.environ.get("GLIA_APG_OLD_MIX", "0.5"))
        self.apg_old_k = int(os.environ.get("GLIA_APG_OLD_K", "16"))
        if not (0.0 <= self.apg_blend <= 1.0):
            raise ValueError(f"GLIA_APG_BLEND must be in [0,1], got {self.apg_blend}")
        if not (0.0 <= self.apg_old_proj <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_PROJ must be in [0,1], got {self.apg_old_proj}")
        if not (0.0 <= self.apg_old_mix <= 1.0):
            raise ValueError(f"GLIA_APG_OLD_MIX must be in [0,1], got {self.apg_old_mix}")
        self._apg_old_q = None

    def pre_train_process(self, t, trn_loader):
        """Rebuild LEBT/APG state, then snapshot the old-class subspace."""
        super().pre_train_process(t, trn_loader)
        self._apg_old_q = self._build_old_class_basis()

    def _build_old_class_basis(self):
        """Top old-class between-class directions in the 64-D feature space."""
        if self.apg_old_proj <= 0.0:
            return None
        means = getattr(self, "means", None)
        if means is None or means.shape[0] < 2:
            return None
        M = means.detach().float().cpu().numpy()
        M = M - M.mean(axis=0, keepdims=True)
        # Economy SVD: rows are class means, columns are feature coordinates.
        _, _, vt = np.linalg.svd(M, full_matrices=False)
        k = max(1, min(int(self.apg_old_k), vt.shape[0], int(self.S)))
        return np.ascontiguousarray(vt[:k].T)

    def _current_operator(self) -> np.ndarray:
        P = super()._current_operator()
        if self.fusion_arm != "lebt_apg_transport_aware":
            return P
        dim = P.shape[0]
        if self.apg_blend < 1.0:
            P = (1.0 - self.apg_blend) * np.eye(dim) + self.apg_blend * P
        if self.apg_old_proj > 0.0 and self._apg_old_q is not None:
            Q = self._apg_old_q
            P_old = np.eye(dim) - self.apg_old_proj * (Q @ Q.T)
            P = (1.0 - self.apg_old_mix) * P + self.apg_old_mix * P_old
        return P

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
