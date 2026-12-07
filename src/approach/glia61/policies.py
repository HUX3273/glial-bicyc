"""FSCCL-61 policy registry.

Audit policies:
  * R61-FIXED: always returns BASE_ACTION, no hooks.
  * R61-ZEROHOOK: runs a side-effect-free hook and returns BASE_ACTION.

Stage 2 M01-M20 are implemented as independent learners in
``mechanisms.py`` and ``mechanism_advanced.py``, with a shared interface but
separate memory/learning/retrieval paths.  The former R41-R60 adapter mapping
was invalidated and quarantined.  Formal promotion remains controlled by the
Stage 2 selector and independent Brain review.  There is no fallback.
"""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, List, Optional

import numpy as np

from .base import BASE_ACTION, BASE_ACTION_VEC, clip_action
from .action_schema import (
    SCALAR_KEYS, LAYER_KEY, LAYER_COUNT, LAYER_CLIP, FULL_KEYS, FULL_N,
    log_to_full_vec, log_to_full_vec_strict, action_to_full_vec, full_vec_to_action,
    neutral_full_vec, bank_sha256, sequence_sha256, normalize_layers,
    schema_fingerprint,
)
from ..glia40.state import Memory40

ACTION_KEYS_61 = SCALAR_KEYS  # backwards-compatible alias


def action_bank_sha256(vectors) -> str:
    """Order-independent hash of the FULL 7-d action multiset.

    Delegates to the single authoritative schema so this is byte-identical to
    ``behavior_audit.bank_sha256`` (Stage 1E).
    """
    return bank_sha256(vectors)


def action_sequence_sha256(vectors) -> str:
    """Order-sensitive hash of the FULL action sequence."""
    return sequence_sha256(vectors)


def _read_action_log_bank(path: str, strict: bool = False) -> np.ndarray:
    """Load a per-act JSONL action log as an (N,7) FULL replay bank."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            try:
                parser = log_to_full_vec_strict if strict else log_to_full_vec
                rows.append(parser(rec, f"{path}:{lineno}", **({"require_schema": True} if strict else {})))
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
    """State-independent replay of a declared FULL action multiset.

    The bank reproduces the candidate's real per-act action multiset over all
    SEVEN schema components.  ``act`` deliberately ignores ``state``: only the
    action multiset (dose) carries over, while the state->action pairing is
    broken by a seeded permutation.

    Stage 1E hardening
    ------------------
    * ``require_source=True`` removes the synthetic-bank fallback entirely.
      It is forced for every research-candidate counterfactual (``R61-M*-SHUF``)
      so a missing candidate log can never silently become a random bank.
    * The bank is (N,7); layer_scales are replayed exactly.  A bank whose
      layer_scales were dropped cannot be produced by ``_read_action_log_bank``.
    """
    name = "R61-SHUFFLE"
    required_hooks = ()

    def __init__(self, seed: int = 0, lr: float = 0.02, eps: float = 0.02,
                 require_source: bool = False):
        super().__init__(seed=seed, lr=lr, eps=eps)
        bank_path = os.environ.get("GLIA_FSCCL61_SHUFFLE_BANK", "").strip()
        source_path = os.environ.get("GLIA_FSCCL61_SHUFFLE_SOURCE", "").strip()
        env_require = os.environ.get("GLIA_FSCCL61_SHUFFLE_REQUIRE_SOURCE", "0") == "1"
        strict = bool(require_source or env_require)
        bank = None
        if source_path:
            if not os.path.isfile(source_path):
                raise FileNotFoundError(
                    f"state-shuffled source action log not found: {source_path}")
            bank = _read_action_log_bank(source_path, strict=strict)
            self.source = source_path
        elif bank_path and os.path.exists(bank_path) and not strict:
            if bank_path.endswith(".jsonl"):
                bank = _read_action_log_bank(bank_path)
            else:
                bank = np.load(bank_path)
                if bank.ndim != 2 or bank.shape[1] != FULL_N:
                    raise ValueError(
                        f"shuffle .npy bank must be (N,{FULL_N}), got {bank.shape}")
            self.source = bank_path
        if bank is None:
            if strict:
                raise ValueError(
                    "dose-matched shuffle REQUIRES the candidate's real action "
                    "log (GLIA_FSCCL61_SHUFFLE_SOURCE); synthetic fallback is "
                    "forbidden for promotion counterfactuals")
            # Legacy generic control only (R61-SHUFFLE, not a candidate replay).
            n = 512
            base = np.asarray(neutral_full_vec(), dtype=np.float64)
            d = np.array([0.02, 0.01, 0.02, 0.0, 0.0, 0.0, 0.0],
                         dtype=np.float64) * max(float(eps), 1e-6) / 0.02
            bank = base[None, :] + self.rng.randn(n, FULL_N) * d[None, :]
            self.source = "SYNTHETIC_SEEDED_BANK"
        bank = np.asarray(bank, dtype=np.float64).reshape(-1, FULL_N)
        if bank.shape[1] != FULL_N:
            raise ValueError(f"shuffle bank must have {FULL_N} components")
        if source_path and strict:
            # Candidate logs contain actions AFTER all normalisation/projection.
            # Preserve their floats verbatim; even tiny changes break exact
            # multiset identity or the near-neutral intervention classification.
            scalar_low = np.asarray([0.10, 0.00, 0.50], dtype=np.float64)
            scalar_high = np.asarray([1.50, 1.00, 1.50], dtype=np.float64)
            if (not np.all(np.isfinite(bank))
                    or np.any(bank[:, :3] < scalar_low[None, :])
                    or np.any(bank[:, :3] > scalar_high[None, :])):
                raise ValueError("candidate replay bank contains invalid scalar actions")
            layer_low, layer_high = LAYER_CLIP
            if (np.any(bank[:, 3:] < layer_low)
                    or np.any(bank[:, 3:] > layer_high)
                    or np.any(np.abs(bank[:, 3:].mean(axis=1) - 1.0) > 1e-10)):
                raise ValueError(
                    "candidate replay bank layer_scales must be bounded and mean-one")
        else:
            # Preserve the legacy synthetic-bank clip path. It is not used by
            # formal M*-SHUF candidate counterfactuals.
            bank[:, 0] = np.clip(bank[:, 0], 0.10, 1.50)
            bank[:, 1] = np.clip(bank[:, 1], 0.0, 1.0)
            bank[:, 2] = np.clip(bank[:, 2], 0.50, 1.50)
        self.bank = bank
        self.replay_applied_actions = bool(source_path and strict)
        self.bank_sha256 = action_bank_sha256(bank.tolist())
        self.sequence_sha256 = action_sequence_sha256(bank.tolist())
        self.schema_fingerprint = schema_fingerprint()
        # A real permutation: if the bank is constant this is an identity
        # permutation and must be rejected as a non-shuffle by the caller.
        self.order = self.rng.permutation(bank.shape[0])
        self.pos = 0
        self.last_hooks = ["shuffle_replay"]

    def act(self, state: np.ndarray) -> Dict[str, float]:
        a = self.bank[int(self.order[self.pos % self.order.shape[0]])]
        self.pos += 1
        self.last_hooks = ["shuffle_replay"]
        return full_vec_to_action(a)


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
            mid = key[5:7]
            if (not (mid.isdigit() and 1 <= int(mid) <= 20)
                    or key != "R61-M" + mid + SHUFFLE_SUFFIX):
                raise KeyError(f"unknown FSCCL-61 shuffle arm: {key!r}")
            # Stage 1E: per-candidate counterfactual.  require_source=True
            # removes the synthetic-bank fallback unconditionally, regardless
            # of environment variables.  The bank MUST be the candidate's own
            # real action log; a missing source raises immediately.
            return DoseMatchedShufflePolicy61(seed=seed, lr=lr, eps=eps,
                                              require_source=True)
        if key.startswith("R61-M"):
            mid = key[5:7]
            if (not (mid.isdigit() and 1 <= int(mid) <= 20)
                    or key != "R61-M" + mid):
                raise KeyError(f"unknown FSCCL-61 mechanism arm: {key!r}")
            # Each authoritative mechanism has its own learner, memory and
            # retrieval/action path.  No R41-R60 adapter fallback exists.
            from .mechanisms import build_mechanism61
            return build_mechanism61(key, seed=seed, lr=lr, eps=eps)
        raise KeyError(f"unknown FSCCL-61 arm: {key}")
    return POLICIES61[key](seed=seed, lr=lr, eps=eps)
