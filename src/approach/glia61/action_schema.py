"""FSCCL-61 canonical action schema (Stage 1E).

This is the single source of truth for every action component that can affect
the optimizer update.  The full action has SEVEN components:

    distill_mult, apg_blend, lr_mult, layer_scale_0..3

The first three are the H6_eff scalar knobs.  The four ``layer_scale_*`` values
are the per-layer gradient scales consumed by
``Glia40Controller.apply_layer_scales``; they are clipped to [0.50, 1.50] and
mean-normalised to 1.0 in ``Glia40Controller.act`` before being applied to the
gradient.  A neutral layer allocation is [1, 1, 1, 1].

Every consumer MUST import this module:

  * ``Glia61Controller._write_action_log`` (actions.jsonl)
  * ``fsccl61/pipeline/behavior_audit.py``  (Fixed-base audit, dose bank)
  * ``approach/glia61/policies.py``         (dose-matched shuffle bank/hash)

There is no second copy of the schema.  Bank hashes are byte-identical across
the audit and the policy because both use ``bank_sha256`` below.  ``sequence_sha256``
is order-SENSITIVE and is used to prove a state-shuffled replay actually changed
the state->action pairing (a constant sequence or an identity permutation
produces the same sequence hash and is rejected by the aggregator).

Pure standard library (no numpy) so pipeline code can import it too.
"""
from __future__ import annotations

import hashlib
import json
import math
from typing import Dict, List, Mapping, Sequence

SCHEMA_NAME = "fsccl61_full_action_v1"

SCALAR_KEYS = ("distill_mult", "apg_blend", "lr_mult")
LAYER_KEY = "layer_scales"
LAYER_COUNT = 4
LAYER_KEYS = tuple("layer_scale_%d" % i for i in range(LAYER_COUNT))
FULL_KEYS = SCALAR_KEYS + LAYER_KEYS          # 7 ordered components
FULL_N = len(FULL_KEYS)                        # 7

SCALAR_BASE = {"distill_mult": 1.0, "apg_blend": 0.10, "lr_mult": 1.0}
LAYER_BASE = (1.0, 1.0, 1.0, 1.0)
BASE_FULL_VEC = (1.0, 0.10, 1.0, 1.0, 1.0, 1.0, 1.0)
LAYER_CLIP = (0.50, 1.50)
ATOL = 1e-12


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def sha256_obj(obj) -> str:
    return hashlib.sha256(_canon(obj)).hexdigest()


def neutral_full_vec() -> List[float]:
    return [float(v) for v in BASE_FULL_VEC]


def neutral_action() -> Dict[str, object]:
    out: Dict[str, object] = dict(SCALAR_BASE)
    out[LAYER_KEY] = list(LAYER_BASE)
    return out


def is_neutral_full(vec: Sequence[float], atol: float = ATOL) -> bool:
    return (len(vec) == FULL_N
            and all(abs(float(v) - b) <= atol for v, b in zip(vec, BASE_FULL_VEC)))


def _check_scalars(values: Sequence[float], where: str) -> List[float]:
    out = []
    for key, value in zip(SCALAR_KEYS, values):
        v = float(value)
        if not math.isfinite(v):
            raise ValueError("%s: non-finite %s=%r" % (where, key, value))
        out.append(v)
    return out


def _layer_vec(layers: Sequence[float], where: str) -> List[float]:
    if layers is None:
        return [float(v) for v in LAYER_BASE]
    try:
        vals = [float(x) for x in layers]
    except Exception as exc:
        raise ValueError("%s: invalid layer_scales: %s" % (where, exc))
    if len(vals) != LAYER_COUNT:
        raise ValueError("%s: layer_scales must have %d components, got %d"
                         % (where, LAYER_COUNT, len(vals)))
    if not all(math.isfinite(v) for v in vals):
        raise ValueError("%s: non-finite layer_scales=%r" % (where, layers))
    return vals


def action_to_full_vec(action: Mapping, where: str = "action") -> List[float]:
    """Extract the full 7-d vector from a policy action dict.

    ``layer_scales`` is optional in the mapping and defaults to the explicit
    neutral allocation [1,1,1,1] (never silently dropped from the schema).
    """
    scalars = []
    for key in SCALAR_KEYS:
        if key not in action:
            raise ValueError("%s: missing action key %s" % (where, key))
        scalars.append(float(action[key]))
    out = _check_scalars(scalars, where)
    out.extend(_layer_vec(action.get(LAYER_KEY), where))
    return out


def log_to_full_vec(record: Mapping, where: str = "record") -> List[float]:
    """Extract the full 7-d vector from an actions.jsonl record.

    Scalar knobs live under ``record['action']``; ``layer_scales`` lives at the
    top level (written by ``Glia61Controller._write_action_log``).  A missing
    ``layer_scales`` is interpreted as the explicit neutral allocation and the
    caller is expected to honour ``log_has_layer_scales`` for provenance.
    """
    action = record.get("action")
    if not isinstance(action, dict):
        raise ValueError("%s: missing action dict" % where)
    scalars = []
    for key in SCALAR_KEYS:
        if key not in action:
            raise ValueError("%s: missing action key %s" % (where, key))
        scalars.append(float(action[key]))
    out = _check_scalars(scalars, where)
    out.extend(_layer_vec(record.get(LAYER_KEY), where))
    return out


def log_has_layer_scales(record: Mapping) -> bool:
    layers = record.get(LAYER_KEY)
    return isinstance(layers, (list, tuple)) and len(layers) == LAYER_COUNT


def log_to_full_vec_strict(record: Mapping, where: str = "record",
                           require_schema: bool = True) -> List[float]:
    """STRICT log parser for formal promotion audits (Stage 1F).

    Unlike ``log_to_full_vec`` (a schema helper that may default missing
    layers to neutral), this function NEVER invents action data:

      * ``layer_scales`` must be explicitly present, a 4-list, all finite;
      * when ``require_schema`` is true, ``record['schema']`` must equal the
        current ``schema_fingerprint()`` exactly;
      * any violation raises ValueError so the caller fails closed.

    Formal candidate and paired-control log audits MUST use this function.
    """
    layers = record.get(LAYER_KEY, None)
    if layers is None:
        raise ValueError("%s: layer_scales missing (strict log audit requires "
                         "all 4 components explicitly recorded)" % where)
    if not isinstance(layers, (list, tuple)):
        raise ValueError("%s: layer_scales must be a list, got %r"
                         % (where, type(layers).__name__))
    if len(layers) != LAYER_COUNT:
        raise ValueError("%s: layer_scales must have %d components, got %d"
                         % (where, LAYER_COUNT, len(layers)))
    if require_schema:
        rec_schema = record.get("schema")
        expected = schema_fingerprint()
        if rec_schema != expected:
            raise ValueError("%s: schema fingerprint mismatch: got %r expected %r"
                             % (where, rec_schema, expected))
    action = record.get("action")
    if not isinstance(action, dict):
        raise ValueError("%s: missing action dict" % where)
    scalars = []
    for key in SCALAR_KEYS:
        if key not in action:
            raise ValueError("%s: missing action key %s" % (where, key))
        scalars.append(float(action[key]))
    out = _check_scalars(scalars, where)
    out.extend(_layer_vec(layers, where))
    return out


def full_vec_to_action(vec: Sequence[float]) -> Dict[str, object]:
    """Inverse mapping for the shuffle policy: 7-d vector -> action dict."""
    if len(vec) != FULL_N:
        raise ValueError("full vector must have %d components, got %d"
                         % (FULL_N, len(vec)))
    out: Dict[str, object] = {k: float(v) for k, v in zip(SCALAR_KEYS, vec[:3])}
    out[LAYER_KEY] = [float(v) for v in vec[3:]]
    return out


def normalize_layers(layers: Sequence[float]) -> List[float]:
    """Mirror Glia40Controller.act: clip to [0.5,1.5], mean-normalise to 1."""
    vals = _layer_vec(layers, "normalize_layers")
    lo, hi = LAYER_CLIP
    vals = [min(hi, max(lo, v)) for v in vals]
    mean = sum(vals) / LAYER_COUNT
    if mean <= 1e-8:
        raise ValueError("normalize_layers: non-positive mean")
    return [v / mean for v in vals]


def project_layer_scales(layers: Sequence[float]) -> List[float]:
    """Project to [0.5,1.5]^4 with exact mean one by scalar water filling."""
    vals = _layer_vec(layers, "project_layer_scales")
    if any(v <= 0.0 for v in vals):
        raise ValueError("project_layer_scales requires strictly positive values")
    lo, hi = 0.0, 4.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        mean = sum(min(1.5, max(0.5, v * mid)) for v in vals) / LAYER_COUNT
        if mean < 1.0:
            lo = mid
        else:
            hi = mid
    scale = 0.5 * (lo + hi)
    out = [min(1.5, max(0.5, v * scale)) for v in vals]
    # Correct the final floating-point residual without leaving the box.
    residual = 4.0 - sum(out)
    for i in range(LAYER_COUNT):
        if abs(residual) <= 1e-12:
            break
        room = (1.5 - out[i]) if residual > 0 else (out[i] - 0.5)
        delta = min(abs(residual), max(0.0, room))
        out[i] += delta if residual > 0 else -delta
        residual += -delta if residual > 0 else delta
    return [float(v) for v in out]


def bank_sha256(vectors: Sequence[Sequence[float]]) -> str:
    """Order-INDEPENDENT hash of the full 7-d action multiset (the dose bank).

    Byte-identical between the audit and the shuffle policy.
    """
    rows = []
    for vec in vectors:
        if len(vec) != FULL_N:
            raise ValueError("bank vector must have %d components, got %d"
                             % (FULL_N, len(vec)))
        rows.append([float(x) for x in vec])
    rows.sort()
    return sha256_obj(rows)


def sequence_sha256(vectors: Sequence[Sequence[float]]) -> str:
    """Order-SENSITIVE hash of the full 7-d action sequence.

    Two runs with the same multiset but a different temporal order have the
    same ``bank_sha256`` but different ``sequence_sha256``.  This is the proof
    that a state-shuffled replay actually broke the state->action pairing.
    """
    rows = []
    for vec in vectors:
        if len(vec) != FULL_N:
            raise ValueError("sequence vector must have %d components, got %d"
                             % (FULL_N, len(vec)))
        rows.append([float(x) for x in vec])
    return sha256_obj(rows)


def schema_fingerprint() -> str:
    return sha256_obj({
        "schema": SCHEMA_NAME,
        "full_keys": list(FULL_KEYS),
        "base_full_vec": list(BASE_FULL_VEC),
        "layer_clip": list(LAYER_CLIP),
        "layer_count": LAYER_COUNT,
    })
