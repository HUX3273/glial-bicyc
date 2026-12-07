"""FSCCL-61 Stage 1D: real action-log behaviour audit.

The audit measures how far a run's realised action sequence departs from the
Fixed-base control action sequence.  It never uses a hard-coded constant and it
never substitutes action variance for behavioural distance: every number here
comes from the per-act actions actually applied to the optimiser after dose
balancing.

Log format (one JSON object per line, written by ``Glia61Controller.act``):

    {"n": 1, "action": {"distill_mult": 1.0, "apg_blend": 0.2,
                        "lr_mult": 1.0}, "neutral": false}

The deviation is computed per act index::

    step_l1[i] = sum_k |a_i[k] - r_i[k]|
    mean_abs_delta = mean_i step_l1[i]

where ``r`` is either a real Fixed-base action log (which must be neutral at
every step) or the declared constant ``BASE_ACTION`` sequence.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from typing import Dict, List, Sequence

ACTION_KEYS = ("distill_mult", "apg_blend", "lr_mult")
BASE_ACTION = {"distill_mult": 1.0, "apg_blend": 0.10, "lr_mult": 1.0}
BASE_VEC = [BASE_ACTION[k] for k in ACTION_KEYS]
ATOL = 1e-12
METHOD = "per_act_l1_vs_fixed_base_sequence"


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def sha256_obj(obj) -> str:
    return hashlib.sha256(_canon(obj)).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _action_vec(rec: Dict, where: str) -> List[float]:
    action = rec.get("action")
    if not isinstance(action, dict):
        raise ValueError(f"{where}: missing action dict")
    out = []
    for key in ACTION_KEYS:
        if key not in action:
            raise ValueError(f"{where}: missing action key {key}")
        value = float(action[key])
        if not math.isfinite(value):
            raise ValueError(f"{where}: non-finite {key}={action[key]!r}")
        out.append(value)
    return out


def read_action_log(path: str) -> List[Dict]:
    """Parse an action log; indices must be contiguous starting at 1."""
    if not path or not os.path.isfile(path):
        raise FileNotFoundError(f"action log not found: {path}")
    steps: List[Dict] = []
    with open(path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            where = f"{path}:{lineno}"
            index = int(rec.get("n", len(steps) + 1))
            if index != len(steps) + 1:
                raise ValueError(f"{where}: non-contiguous act index {index}")
            steps.append({"n": index, "vec": _action_vec(rec, where)})
    if not steps:
        raise ValueError(f"empty action log: {path}")
    return steps


def bank_sha256(vectors: Sequence[Sequence[float]]) -> str:
    """Hash of the action multiset (order independent)."""
    triples = sorted(tuple(float(x) for x in v) for v in vectors)
    return sha256_obj([[list(t)] for t in triples])


def bank_from_log(path: str) -> List[List[float]]:
    return [list(s["vec"]) for s in read_action_log(path)]


def is_neutral_vec(vec: Sequence[float]) -> bool:
    return all(abs(float(v) - b) <= ATOL for v, b in zip(vec, BASE_VEC))


def _load_reference(path: str, n_steps: int):
    if path:
        ref = read_action_log(path)
        if len(ref) != n_steps:
            raise ValueError(
                f"fixed-base reference has {len(ref)} acts, candidate has {n_steps}")
        for step in ref:
            if not is_neutral_vec(step["vec"]):
                raise ValueError(
                    f"fixed-base reference is not neutral at act {step['n']}")
        return ([list(s["vec"]) for s in ref],
                "FIXED_BASE_ACTION_LOG", sha256_file(path))
    return ([[float(v) for v in BASE_VEC] for _ in range(n_steps)],
            "BASE_ACTION_CONSTANT", sha256_obj({"base_action": BASE_ACTION}))


def behavior_audit(action_log_path: str, fixed_base_log: str = "") -> Dict:
    """Full audit; the per-step deviation table is included in the result."""
    steps = read_action_log(action_log_path)
    n_steps = len(steps)
    ref, provenance, ref_sha = _load_reference(fixed_base_log, n_steps)

    per_step = []
    l1_values = []
    component_abs = [0.0, 0.0, 0.0]
    n_changed = 0
    n_interventions = 0
    sum_vec = [0.0, 0.0, 0.0]
    for i, step in enumerate(steps):
        vec = step["vec"]
        diff = [abs(vec[k] - ref[i][k]) for k in range(3)]
        l1 = float(sum(diff))
        neutral = is_neutral_vec(vec)
        if not neutral:
            n_interventions += 1
        if l1 > ATOL:
            n_changed += 1
        for k in range(3):
            component_abs[k] += diff[k] / n_steps
            sum_vec[k] += vec[k] / n_steps
        l1_values.append(l1)
        per_step.append({"n": step["n"], "l1": l1,
                         "abs": {ACTION_KEYS[k]: diff[k] for k in range(3)},
                         "neutral": neutral})
    mean_abs = float(sum(l1_values) / n_steps)
    return {
        "method": METHOD,
        "action_keys": list(ACTION_KEYS),
        "n_steps": n_steps,
        "n_changed": n_changed,
        "changed_fraction": float(n_changed / n_steps),
        "mean_abs_delta": mean_abs,
        "max_abs_delta": float(max(l1_values)),
        "total_abs_delta": float(sum(l1_values)),
        "mean_abs_component": {ACTION_KEYS[k]: component_abs[k] for k in range(3)},
        "dose": {
            "mean_action": {ACTION_KEYS[k]: sum_vec[k] for k in range(3)},
            "intervention_count": int(n_interventions),
            "intervention_fraction": float(n_interventions / n_steps),
            "mean_step_l1": mean_abs,
            "total_l1": float(sum(l1_values)),
        },
        "dose_bank_sha256": bank_sha256([s["vec"] for s in steps]),
        "dose_bank_size": n_steps,
        "candidate_action_log": os.path.abspath(action_log_path),
        "candidate_action_log_sha256": sha256_file(action_log_path),
        "reference_provenance": provenance,
        "reference_sha256": ref_sha,
        "per_step_sha256": sha256_obj(per_step),
        "per_step": per_step,
    }


COMPACT_KEYS = (
    "method", "n_steps", "n_changed", "changed_fraction", "mean_abs_delta",
    "max_abs_delta", "total_abs_delta", "mean_abs_component", "dose",
    "dose_bank_sha256", "dose_bank_size", "candidate_action_log",
    "candidate_action_log_sha256", "reference_provenance", "reference_sha256",
    "per_step_sha256",
)


def compact(audit: Dict) -> Dict:
    """Summary-sized view; the full per-step table stays in its own artifact."""
    return {k: audit[k] for k in COMPACT_KEYS}
