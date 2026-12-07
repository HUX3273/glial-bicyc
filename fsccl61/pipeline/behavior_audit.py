"""FSCCL-61 Stage 1E: real action-log behaviour audit over the FULL schema.

The audit measures how far a run's realised action sequence departs from the
Fixed-base control action sequence.  It never uses a hard-coded constant and it
never substitutes action variance for behavioural distance: every number here
comes from the per-act actions actually applied to the optimiser.

Stage 1E: the full action has SEVEN components (three H6_eff scalar knobs plus
four per-layer gradient scales).  The authoritative schema lives in
``approach.glia61.action_schema``; this module imports it as the single source
of truth so the audit, the dose bank and the shuffle policy stay byte-identical.

Log format (one JSON object per line, written by ``Glia61Controller.act``):

    {"n": 1, "task": 0,
     "action": {"distill_mult": 1.0, "apg_blend": 0.2, "lr_mult": 1.0},
     "layer_scales": [1.0, 1.0, 1.0, 1.0],
     "neutral": false, "schema": "<fingerprint>"}

Deviation is computed per act index over all 7 components::

    step_l1[i] = sum_k |a_i[k] - r_i[k]|
    mean_abs_delta = mean_i step_l1[i]

where ``r`` is either a real Fixed-base action log (neutral at every step) or
the declared constant ``BASE_FULL_VEC`` sequence.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from typing import Dict, List, Sequence

# ---- single authoritative schema (no second copy) -----------------------
try:
    from approach.glia61.action_schema import (
        SCHEMA_NAME, SCALAR_KEYS, LAYER_KEY, LAYER_COUNT, LAYER_KEYS,
        FULL_KEYS, FULL_N, BASE_FULL_VEC, LAYER_BASE, ATOL,
        neutral_full_vec, is_neutral_full, log_to_full_vec,
        log_to_full_vec_strict, log_has_layer_scales,
        bank_sha256, sequence_sha256,
        schema_fingerprint, sha256_obj,
    )
except ImportError as exc:  # fail closed: audit must never fork the schema
    raise ImportError(
        "behavior_audit requires approach.glia61.action_schema on PYTHONPATH "
        "(Stage 1E single action schema)"
    ) from exc

# Backwards-compatible aliases used elsewhere in the pipeline/tests.
ACTION_KEYS = SCALAR_KEYS
BASE_ACTION = {"distill_mult": 1.0, "apg_blend": 0.10, "lr_mult": 1.0}
BASE_VEC = list(BASE_FULL_VEC)
METHOD = "per_act_l1_vs_fixed_base_sequence_full_v1"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_action_log(path: str, strict: bool = True) -> List[Dict]:
    """Parse an action log; indices must be contiguous starting at 1.

    Stage 1F: formal audits use ``strict=True`` -- every row must carry all
    four explicit layer_scales and a matching schema fingerprint.  Missing,
    malformed or non-finite dimensions are rejected, never defaulted to
    neutral.  ``strict=False`` is only for legacy/inspection tooling.
    """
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
            if strict:
                vec = log_to_full_vec_strict(rec, where, require_schema=True)
            else:
                vec = log_to_full_vec(rec, where)
            steps.append({"n": index, "vec": vec,
                          "has_layer_scales": log_has_layer_scales(rec),
                          "schema": rec.get("schema", "")})
    if not steps:
        raise ValueError(f"empty action log: {path}")
    return steps


def bank_from_log(path: str) -> List[List[float]]:
    return [list(s["vec"]) for s in read_action_log(path)]


def is_neutral_vec(vec: Sequence[float]) -> bool:
    return is_neutral_full(vec)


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
    return ([neutral_full_vec() for _ in range(n_steps)],
            "BASE_ACTION_CONSTANT", sha256_obj({"base_action": list(BASE_FULL_VEC),
                                                 "schema": SCHEMA_NAME}))


def behavior_audit(action_log_path: str, fixed_base_log: str = "") -> Dict:
    """Full audit over the 7-component schema; per-step table included."""
    steps = read_action_log(action_log_path)
    n_steps = len(steps)
    ref, provenance, ref_sha = _load_reference(fixed_base_log, n_steps)

    per_step = []
    l1_values = []
    component_abs = [0.0] * FULL_N
    n_changed = 0
    n_interventions = 0
    sum_vec = [0.0] * FULL_N
    n_layer_explicit = 0
    for i, step in enumerate(steps):
        vec = step["vec"]
        diff = [abs(vec[k] - ref[i][k]) for k in range(FULL_N)]
        l1 = float(sum(diff))
        neutral = is_neutral_vec(vec)
        if not neutral:
            n_interventions += 1
        if l1 > ATOL:
            n_changed += 1
        if step["has_layer_scales"]:
            n_layer_explicit += 1
        for k in range(FULL_N):
            component_abs[k] += diff[k] / n_steps
            sum_vec[k] += vec[k] / n_steps
        l1_values.append(l1)
        per_step.append({
            "n": step["n"], "l1": l1,
            "abs": {FULL_KEYS[k]: diff[k] for k in range(FULL_N)},
            "neutral": neutral,
        })
    mean_abs = float(sum(l1_values) / n_steps)
    vectors = [s["vec"] for s in steps]
    # Stage 1F: in strict mode every row carried explicit 4 layer_scales, so
    # the count must equal n_steps.  Enforce it as an invariant.
    if n_layer_explicit != n_steps:
        raise ValueError(
            "incomplete action log: only %d/%d rows had explicit layer_scales"
            % (n_layer_explicit, n_steps))
    return {
        "method": METHOD,
        "schema": SCHEMA_NAME,
        "schema_fingerprint": schema_fingerprint(),
        "action_keys": list(FULL_KEYS),
        "scalar_keys": list(SCALAR_KEYS),
        "layer_keys": list(LAYER_KEYS),
        "n_steps": n_steps,
        "n_changed": n_changed,
        "changed_fraction": float(n_changed / n_steps),
        "n_layer_explicit": n_layer_explicit,
        "mean_abs_delta": mean_abs,
        "max_abs_delta": float(max(l1_values)),
        "total_abs_delta": float(sum(l1_values)),
        "mean_abs_component": {FULL_KEYS[k]: component_abs[k] for k in range(FULL_N)},
        "dose": {
            "mean_action": {FULL_KEYS[k]: sum_vec[k] for k in range(FULL_N)},
            "intervention_count": int(n_interventions),
            "intervention_fraction": float(n_interventions / n_steps),
            "mean_step_l1": mean_abs,
            "total_l1": float(sum(l1_values)),
            "per_component_total_l1": {
                FULL_KEYS[k]: float(component_abs[k] * n_steps) for k in range(FULL_N)
            },
        },
        "dose_bank_sha256": bank_sha256(vectors),
        "dose_sequence_sha256": sequence_sha256(vectors),
        "dose_bank_size": n_steps,
        "candidate_action_log": os.path.abspath(action_log_path),
        "candidate_action_log_sha256": sha256_file(action_log_path),
        "reference_provenance": provenance,
        "reference_sha256": ref_sha,
        "per_step_sha256": sha256_obj(per_step),
        "per_step": per_step,
    }


COMPACT_KEYS = (
    "method", "schema", "schema_fingerprint", "action_keys", "scalar_keys",
    "layer_keys", "n_steps", "n_changed", "changed_fraction",
    "n_layer_explicit", "mean_abs_delta", "max_abs_delta", "total_abs_delta",
    "mean_abs_component", "dose", "dose_bank_sha256",
    "dose_sequence_sha256", "dose_bank_size", "candidate_action_log",
    "candidate_action_log_sha256", "reference_provenance", "reference_sha256",
    "per_step_sha256",
)


def compact(audit: Dict) -> Dict:
    """Summary-sized view; the full per-step table stays in its own artifact."""
    return {k: audit[k] for k in COMPACT_KEYS}
