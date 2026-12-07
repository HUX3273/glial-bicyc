"""FSCCL-61 Stage 2: the 20 competitive mechanism hypotheses M01-M20.

The decision rules are the FSCCL-60 architecture hypotheses R41-R60, imported
from ``approach.glia60.policies`` WITHOUT modifying them.  FSCCL-61 changes
only the coordinate system in which those rules are applied:

  * FSCCL-60 requested actions around CENTER = [0.6864, 0.2500, 1.0000];
  * FSCCL-61 freezes H6_eff, whose neutral action is
    BASE_ACTION = [1.0000, 0.1000, 1.0000].

A mechanism is therefore the SAME decision rule (deviation from its centre)
re-anchored on the frozen H6_eff base.  This removes the action-centre offset
that made FSCCL-60 results non-attributable, while preserving all 20
hypotheses verbatim.

M12 corresponds to R52 (historical prototype relation graph) plus the
FSCCL-61 layer-wise functional consequence channel: four ``layer_scales`` are
allocated from the measured relation drift / old-class margin pressure.  This
is the only mechanism that uses the layer dimension; all other mechanisms
write the explicit neutral allocation [1,1,1,1].

Mapping (frozen for the whole Stage 2 competition):
  M01<-R41  M02<-R42  M03<-R43  M04<-R44  M05<-R45
  M06<-R46  M07<-R47  M08<-R48  M09<-R49  M10<-R50
  M11<-R51  M12<-R52  M13<-R53  M14<-R54  M15<-R55
  M16<-R56  M17<-R57  M18<-R58  M19<-R59  M20<-R60
"""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, List, Optional, Type

import numpy as np

from ..glia40.policies import CENTER as R40_CENTER
from ..glia40.state import STATE_DIM, Transition40
from ..glia40 import policies as r40
from ..glia60 import policies as r60
from .base import ACTION_HIGH, ACTION_LOW, BASE_ACTION, BASE_ACTION_VEC
from .base import is_neutral as _scalar_neutral
from .policies import BasePolicy61

R60_RULES: Dict[str, Type] = {
    "M01": r60.R41FunctionalResidualPath,
    "M02": r60.R42APGFunctionalDamageGate,
    "M03": r60.R43LEBTTransferUtilityGate,
    "M04": r60.R44FactorizedLEBTAPGGate,
    "M05": r60.R45FunctionalSubspaceAPG,
    "M06": r60.R46TransferCompatibilityMatching,
    "M07": r60.R47TeacherReliabilityArbitration,
    "M08": r60.R48AdaptivePlasticityFloor,
    "M09": r60.R49LearnedPathBypassHysteresis,
    "M10": r60.R50FunctionalDamageRecovery,
    "M11": r60.R51ClasswiseFunctionalMarginSentinel,
    "M12": r60.R52HistoricalPrototypeRelationGraph,
    "M13": r60.R53TransportedFunctionalSignature,
    "M14": r60.R54ConditionalStateActionOutcomeCapture,
    "M15": r60.R55DualTimescaleFunctionalMemory,
    "M16": r60.R56OptimizerStateFunctionalHysteresis,
    "M17": r60.R57RecursiveUpdateEfficacyModel,
    "M18": r60.R58SymmetricCausalUpdateProbing,
    "M19": r60.R59DistributionalStabilityPlasticityArbitration,
    "M20": r60.R60PredictiveFunctionalMetaArbitrator,
}

MECHANISM_IDS = tuple(sorted(R60_RULES))
HOOK_PREFIX = "mechanism_"


class MechanismPolicy61(BasePolicy61):
    """Adapter: unchanged R41-R60 rule, H6_eff action coordinates, full schema."""

    mechanism_id = ""
    rule_class: Type = object

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.35):
        super().__init__(seed=seed, lr=lr, eps=eps)
        self.rule = self.rule_class(seed=seed, lr=lr, eps=eps)
        self.last_action_vec = BASE_ACTION_VEC.copy()
        self.last_hooks = [HOOK_PREFIX + self.mechanism_id.lower()]

    # -- action mapping --------------------------------------------------
    def _recenter(self, action: Dict[str, float]) -> np.ndarray:
        v = np.array([float(action[k]) for k in ("distill_mult", "apg_blend", "lr_mult")],
                     dtype=np.float64)
        return BASE_ACTION_VEC + (v - np.asarray(R40_CENTER, dtype=np.float64))

    def _layer_scales(self, state: np.ndarray) -> List[float]:
        return [1.0, 1.0, 1.0, 1.0]

    def act(self, state: np.ndarray) -> Dict[str, float]:
        s = np.asarray(state, dtype=np.float64).reshape(-1)
        requested = self.rule.act(s)
        v = np.clip(self._recenter(requested), ACTION_LOW, ACTION_HIGH)
        out = {k: float(x) for k, x in zip(("distill_mult", "apg_blend", "lr_mult"), v)}
        out["layer_scales"] = self._layer_scales(s)
        self.last_action_vec = v.copy()
        self.last_hooks = [HOOK_PREFIX + self.mechanism_id.lower()]
        return out

    # -- observation: feed the rule in its own action coordinates -------
    def observe(self, tr: Transition40) -> None:
        old_action = np.asarray(tr.action, dtype=np.float64).reshape(-1)
        rule_action = np.asarray(R40_CENTER, dtype=np.float64) + (
            old_action - BASE_ACTION_VEC)
        self.rule.observe(replace(tr, action=rule_action))
        super().observe(tr)

    def on_task_boundary(self) -> None:
        self.rule.on_task_boundary()
        super().on_task_boundary()

    @property
    def needs_grad(self) -> bool:
        return bool(getattr(self.rule, "needs_grad", False))

    @property
    def weighted_distill(self) -> bool:
        return bool(getattr(self.rule, "weighted_distill", False))


class M12MechanismPolicy61(MechanismPolicy61):
    """M12 + layer-wise functional consequence map (the only layer arm)."""

    mechanism_id = "M12"

    def _layer_scales(self, state: np.ndarray) -> List[float]:
        s = np.asarray(state, dtype=np.float64).reshape(-1)
        # Relation drift (indices 23/24) and old-class margin pressure (21)
        # already drive R52's scalar decision.  Reuse them to allocate the
        # gradient update across the four residual stages; the controller
        # clips to [0.5,1.5] and mean-normalises, so no global budget is added.
        rel = np.array([s[23], s[24]], dtype=np.float64) if s.size > 24 else np.zeros(2)
        pressure = float(max(0.0, 1.0 - s[21])) if s.size > 21 else 0.0
        drift = float(np.clip(np.linalg.norm(rel), 0.0, 2.0))
        base = np.array([0.85, 1.00, 1.15, 1.30], dtype=np.float64)
        gradient = np.array([-0.35, -0.10, 0.15, 0.40], dtype=np.float64)
        scales = base + gradient * np.clip(drift + 0.5 * pressure, 0.0, 1.5)
        return [float(x) for x in np.clip(scales, 0.50, 1.50)]


def _make_policy_class(mid: str) -> Type[MechanismPolicy61]:
    base = M12MechanismPolicy61 if mid == "M12" else MechanismPolicy61
    return type(
        "%sPolicy61" % mid,
        (base,),
        {"mechanism_id": mid, "rule_class": R60_RULES[mid],
         "__module__": __name__},
    )


POLICIES_M61: Dict[str, Type[MechanismPolicy61]] = {
    mid: _make_policy_class(mid) for mid in MECHANISM_IDS
}


def build_mechanism61(arm: str, seed: int = 0, lr: float = 0.02,
                      eps: float = 0.35) -> MechanismPolicy61:
    key = str(arm).strip().upper()
    if not key.startswith("R61-M"):
        raise KeyError(f"not an FSCCL-61 mechanism arm: {arm!r}")
    mid = key[4:7]
    if mid not in POLICIES_M61:
        raise KeyError(f"unknown FSCCL-61 mechanism {mid!r} in arm {arm!r}")
    return POLICIES_M61[mid](seed=seed, lr=lr, eps=eps)
