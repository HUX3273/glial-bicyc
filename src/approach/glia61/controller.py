"""FSCCL-61 controller: H6_eff base action + runtime self-audit."""
from __future__ import annotations

import json
import os
from collections import Counter
from typing import Dict

import numpy as np

from ..glia40.controller import Glia40Controller
from .base import ACTION_KEYS, BASE_ACTION, BASE_ACTION_VEC, action_delta, is_neutral
from .config import effective_config, config_hash
from .identity import (IdentityError, build_identity, check_identity, git_head,
                       source_manifest, update_identity_counts,
                       write_json_atomic)
from .policies import build_policy61

_MANIFEST_FILES = (
    "src/approach/glia61/base.py",
    "src/approach/glia61/config.py",
    "src/approach/glia61/controller.py",
    "src/approach/glia61/identity.py",
    "src/approach/glia61/policies.py",
    "src/approach/glia61/trace.py",
    "src/approach/bicyc_apg.py",
    "src/approach/bicyc_lebt_apg.py",
    "src/approach/glia40/controller.py",
    "src/approach/glia40/state.py",
    "src/approach/ar_policy.py",
)


class Glia61Controller(Glia40Controller):
    def __init__(self, arm: str, seed: int = 0, log_path: str = "",
                 lr: float = 0.02, eps: float = 0.0, grad_every: int = 4):
        arm = str(arm).upper()
        if not arm.startswith("R61-"):
            raise IdentityError(f"FSCCL-61 arm must start with R61-, got {arm!r}")
        super().__init__(
            arm=arm,
            seed=seed,
            log_path=log_path,
            lr=lr,
            eps=eps,
            grad_every=grad_every,
            policy_builder=build_policy61,
            action_center=BASE_ACTION_VEC,
        )
        self.requested_arm = os.environ.get("GLIA_FSCCL61_ARM", arm).strip().upper()
        if self.requested_arm != self.arm:
            raise IdentityError(
                f"requested_arm != instantiated_arm: {self.requested_arm!r} vs {self.arm!r}")
        self.act_count = 0
        self.observe_count = 0
        self.intervention_count = 0
        self.hook_counts: Counter = Counter()
        # Stage 1D: every act writes one line to the real action log.  The
        # behaviour audit and the state-shuffled replay bank are built from
        # this file only; there is no synthetic substitute.
        self.action_log_path = os.environ.get("GLIA_FSCCL61_ACTION_LOG", "").strip()
        self.action_log_count = 0
        self._task_idx = -1
        if self.action_log_path:
            os.makedirs(os.path.dirname(os.path.abspath(self.action_log_path)),
                        exist_ok=True)
        self.run_dir = os.environ.get("GLIA_FSCCL61_RUN_DIR", "").strip()
        self.identity_path = (
            os.path.join(self.run_dir, "runtime_identity.json") if self.run_dir else "")
        self.repo = os.environ.get("GLIA_FSCCL61_REPO", os.getcwd()).strip()
        self.runtime_commit = os.environ.get("GLIA_FSCCL61_RUNTIME_COMMIT", "").strip()
        if not self.runtime_commit:
            self.runtime_commit = git_head(self.repo)
        manifest = source_manifest(self.repo, _MANIFEST_FILES)
        cfg = effective_config()
        h = os.environ.get("GLIA_FSCCL61_CONFIG_HASH", "").strip() or config_hash(cfg)
        self.identity = build_identity(
            requested_arm=self.requested_arm,
            instantiated_arm=self.arm,
            controller_class=self.__class__.__name__,
            policy_class=self.policy.__class__.__name__,
            controller_module=self.__class__.__module__,
            policy_module=self.policy.__class__.__module__,
            runtime_commit=self.runtime_commit,
            manifest=manifest,
            effective_config=cfg,
            config_hash=h,
        )
        check_identity(self.identity, {
            "requested_arm": self.requested_arm,
            "instantiated_arm": self.arm,
            "controller_class": "Glia61Controller",
            "policy_class": self.policy.__class__.__name__,
            "controller_module": "approach.glia61.controller",
            "policy_module": "approach.glia61.policies",
            "runtime_commit": self.runtime_commit,
            "config_hash": h,
        })
        if self.identity_path:
            write_json_atomic(self.identity_path, self.identity)
        self.logger.log({
            "event": "identity",
            "requested_arm": self.requested_arm,
            "instantiated_arm": self.arm,
            "controller_class": self.__class__.__name__,
            "policy_class": self.policy.__class__.__name__,
            "controller_module": self.__class__.__module__,
            "policy_module": self.policy.__class__.__module__,
            "runtime_commit": self.runtime_commit,
            "config_hash": h,
        })

    def act(self, appr, P_np: np.ndarray) -> Dict[str, float]:
        action = super().act(appr, P_np)
        self.act_count += 1
        for name in getattr(self.policy, "last_hooks", []) or []:
            self.hook_counts[str(name)] += 1
        not_neutral = not is_neutral(action)
        if not_neutral:
            self.intervention_count += 1
            self.logger.log({
                "event": "intervention",
                "n": self.act_count,
                "action": action,
                "delta": action_delta(action),
            })
        self._write_action_log(action, neutral=not not_neutral)
        return action

    def _write_action_log(self, action: Dict[str, float], neutral: bool) -> None:
        """One line per act; the only source for the behaviour audit."""
        if not self.action_log_path:
            return
        self.action_log_count += 1
        record = {
            "n": self.action_log_count,
            "task": int(self._task_idx),
            "action": {key: float(action.get(key, BASE_ACTION[key]))
                       for key in ACTION_KEYS},
            "neutral": bool(neutral),
        }
        scales = action.get("layer_scales")
        if isinstance(scales, (list, tuple)) and len(scales) == 4:
            record["layer_scales"] = [float(x) for x in scales]
        with open(self.action_log_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, sort_keys=True) + "\n")

    def on_task_boundary(self, appr, task_for_log_only: int = -1) -> None:
        self._task_idx = int(task_for_log_only)
        super().on_task_boundary(appr, task_for_log_only)

    def observe(self, appr, **kwargs) -> None:
        super().observe(appr, **kwargs)
        self.observe_count += 1

    def flush_identity(self) -> dict:
        snapshot = {
            "act_count": self.act_count,
            "observe_count": self.observe_count,
            "intervention_count": self.intervention_count,
            "mechanism_hook_counts": dict(self.hook_counts),
        }
        if self.identity_path:
            update_identity_counts(
                self.identity_path,
                act_count=self.act_count,
                observe_count=self.observe_count,
                intervention_count=self.intervention_count,
                hook_counts=dict(self.hook_counts),
            )
        self.logger.log({"event": "counters", **snapshot})
        return snapshot

    def close(self) -> None:
        zero_mode = os.environ.get("GLIA_FSCCL61_ZERO_INTERVENTION", "0") == "1"
        snapshot = self.flush_identity()
        if not zero_mode:
            if self.intervention_count <= 0:
                raise IdentityError("INVALID_NO_INTERVENTION: intervention_count == 0")
            for name in getattr(self.policy, "required_hooks", ()) or ():
                if self.hook_counts.get(name, 0) <= 0:
                    raise IdentityError(f"INVALID_NO_INTERVENTION: hook {name} never fired")
        self.logger.log({"event": "close_audit", **snapshot, "zero_mode": zero_mode,
                         "action_log": self.action_log_path,
                         "action_log_count": self.action_log_count})
        super().close()
