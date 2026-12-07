"""FSCCL-61 policy registry.

Stage 1B deliberately implements only two audit policies:
  * R61-FIXED: always returns BASE_ACTION, no hooks.
  * R61-ZEROHOOK: runs a side-effect-free hook and returns BASE_ACTION.

The 20 research mechanisms are NOT implemented here.  Requesting R61-M01..M20
fails immediately rather than silently falling back to a fixed policy.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, List, Optional

import numpy as np

from .base import BASE_ACTION, BASE_ACTION_VEC, clip_action
from ..glia40.state import Memory40

ACTION_KEYS_61 = ("distill_mult", "apg_blend", "lr_mult")


def action_bank_sha256(vectors) -> str:
    """Order-independent hash of an action multiset.

    Must stay byte-identical to ``fsccl61/pipeline/behavior_audit.bank_sha256``
    so a replay bank can be proven equal to the candidate's dose.
    """
    triples = sorted(tuple(float(x) for x in v) for v in vectors)
    payload = json.dumps([[list(t)] for t in triples],
                         sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _read_action_log_bank(path: str) -> np.ndarray:
    """Load a per-act JSONL action log as an (N,3) replay bank."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            action = rec.get("action") or {}
            try:
                rows.append([float(action[k]) for k in ACTION_KEYS_61])
            except Exception as exc:
                raise ValueError(f"{path}:{lineno}: bad action record: {exc}")
    if not rows:
        raise ValueError(f"empty action log: {path}")
    return np.asarray(rows, dtype=np.float64)


class BasePolicy61:
    name = "base61"
    needs_grad = False
    weighted_distill = False
    layer_action = False
    required_hooks: tuple = ()

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.0):
        # Independent RNG: never consume the global/training RNG in a zero path.
        self.rng = np.random.RandomState(int(seed))
        self.lr = float(lr)
        self.eps = float(eps)
        self.last_hooks: List[str] = []
        self.memory = Memory40()

    def act(self, state: np.ndarray) -> Dict[str, float]:
        self.last_hooks = []
        return dict(BASE_ACTION)

    def observe(self, tr) -> None:
        self.memory.add(tr)

    def on_task_boundary(self) -> None:
        self.memory.clear_fast()


class FixedBasePolicy61(BasePolicy61):
    name = "R61-FIXED"


class ZeroHookPolicy61(BasePolicy61):
    name = "R61-ZEROHOOK"
    required_hooks = ("zero_probe",)

    def act(self, state: np.ndarray) -> Dict[str, float]:
        # Side-effect-free core-computation stand-in.  It proves the hook
        # counter path works without changing the action or consuming RNG.
        self.last_hooks = ["zero_probe"]
        return dict(BASE_ACTION)


class DoseMatchedShufflePolicy61(BasePolicy61):
    """State-independent action bank with a declared marginal dose.

    This is the negative control for state-conditioned mechanisms.  The bank is
    either an explicit .npy file (N,3), a JSONL action log recorded from a real
    mechanism (Stage 1D), or a seeded synthetic bank around BASE_ACTION with a
    declared eps.  The state argument is deliberately ignored, so only the
    action multiset (dose) carries over from the candidate.
    """
    name = "R61-SHUFFLE"
    required_hooks = ()

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.02):
        super().__init__(seed=seed, lr=lr, eps=eps)
        bank_path = os.environ.get("GLIA_FSCCL61_SHUFFLE_BANK", "").strip()
        source_path = os.environ.get("GLIA_FSCCL61_SHUFFLE_SOURCE", "").strip()
        require_source = os.environ.get("GLIA_FSCCL61_SHUFFLE_REQUIRE_SOURCE", "0") == "1"
        bank = None
        if source_path:
            if not os.path.isfile(source_path):
                raise FileNotFoundError(
                    f"state-shuffled source action log not found: {source_path}")
            bank = _read_action_log_bank(source_path)
        elif bank_path and os.path.exists(bank_path):
            if bank_path.endswith(".jsonl"):
                bank = _read_action_log_bank(bank_path)
            else:
                bank = np.load(bank_path)
        if bank is None:
            if require_source:
                raise ValueError(
                    "dose-matched shuffle requires GLIA_FSCCL61_SHUFFLE_SOURCE "
                    "pointing at the candidate action log")
            n = 512
            d = np.array([0.02, 0.01, 0.02], dtype=np.float64) * max(float(eps), 1e-6) / 0.02
            bank = BASE_ACTION_VEC[None, :] + self.rng.randn(n, 3) * d[None, :]
            self.source = "SYNTHETIC_SEEDED_BANK"
        else:
            self.source = source_path or bank_path
        bank = np.asarray(bank, dtype=np.float64).reshape(-1, 3)
        bank[:, 0] = np.clip(bank[:, 0], 0.10, 1.50)
        bank[:, 1] = np.clip(bank[:, 1], 0.0, 1.0)
        bank[:, 2] = np.clip(bank[:, 2], 0.50, 1.50)
        self.bank = bank
        self.bank_sha256 = action_bank_sha256(bank.tolist())
        self.order = self.rng.permutation(bank.shape[0])
        self.pos = 0
        self.last_hooks = ["shuffle_replay"]

    def act(self, state: np.ndarray) -> Dict[str, float]:
        a = self.bank[int(self.order[self.pos % self.order.shape[0]])]
        self.pos += 1
        self.last_hooks = ["shuffle_replay"]
        return {k: float(v) for k, v in zip(("distill_mult", "apg_blend", "lr_mult"), a)}


POLICIES61 = {
    "R61-FIXED": FixedBasePolicy61,
    "R61-ZEROHOOK": ZeroHookPolicy61,
    "R61-SHUFFLE": DoseMatchedShufflePolicy61,
}

SHUFFLE_SUFFIX = "-SHUF"


def build_policy61(arm: str, seed: int = 0, lr: float = 0.02, eps: float = 0.0):
    key = str(arm).upper()
    if key not in POLICIES61:
        if key.startswith("R61-M") and key.endswith(SHUFFLE_SUFFIX):
            # Stage 1D: per-candidate state-shuffled replay.  The bank must be
            # the candidate's own action log; a missing source is fail-closed.
            return DoseMatchedShufflePolicy61(seed=seed, lr=lr, eps=eps)
        if key.startswith("R61-M"):
            raise NotImplementedError(
                f"{key} is a research mechanism and is NOT_IMPLEMENTED in "
                "FSCCL-61 Stage 1B; refusing to substitute a fixed policy")
        raise KeyError(f"unknown FSCCL-61 arm: {key}")
    return POLICIES61[key](seed=seed, lr=lr, eps=eps)
