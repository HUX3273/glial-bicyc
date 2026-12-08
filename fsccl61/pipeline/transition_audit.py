"""Strict offline audit for persisted Transition61 JSONL records."""
from __future__ import annotations

import json
import math
from typing import Optional

from approach.glia61.action_schema import (
    FULL_N, LAYER_CLIP, schema_fingerprint,
)
from approach.glia61.transition import (
    OUTCOME_DIM, STATE_DIM, STATE_SCHEMA, STATE_SCHEMA_FINGERPRINT,
    TRANSITION_SCHEMA,
)
from approach.glia61.m07_contract import M07_POLICY, validate_m07_intervention


FORBIDDEN_KEYS = {
    "task", "task_id", "task_index", "epoch", "epoch_index",
    "images", "image", "targets", "labels", "label_sequence",
    "logits", "features", "samples", "old_samples", "future_state",
    "raw_gradient", "gradient_tensor", "parameter_tensor",
}
LAYER_NAMES = ("layer1", "layer2", "layer3", "layer4")


def _finite_tree(value, where: str) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).lower()
            if normalized in FORBIDDEN_KEYS:
                raise ValueError("%s contains forbidden field %s" % (where, key))
            _finite_tree(child, "%s.%s" % (where, key))
    elif isinstance(value, (list, tuple)):
        for i, child in enumerate(value):
            _finite_tree(child, "%s[%d]" % (where, i))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        if not math.isfinite(float(value)):
            raise ValueError("%s contains non-finite numeric value" % where)


def _vector(record, key: str, size: int, where: str):
    value = record.get(key)
    if not isinstance(value, list) or len(value) != size:
        raise ValueError("%s.%s must be a list of length %d" % (where, key, size))
    if any(not isinstance(v, (int, float)) or not math.isfinite(float(v))
           for v in value):
        raise ValueError("%s.%s contains invalid numeric values" % (where, key))
    return [float(v) for v in value]


def audit_transition_log(path: str, expected_count: Optional[int] = None,
                         required_intervention_policy: Optional[str] = None) -> dict:
    """Validate all rows and return a compact provenance summary.

    required_intervention_policy makes a mechanism-specific record mandatory
    on every row; it is used for the M07 candidate arm, never its SHUF replay.
    """
    count = 0
    action_min = [float("inf")] * FULL_N
    action_max = [float("-inf")] * FULL_N
    with open(path, encoding="utf-8") as handle:
        for lineno, line in enumerate(handle, 1):
            if not line.strip():
                continue
            where = "%s:%d" % (path, lineno)
            try:
                rec = json.loads(line)
            except Exception as exc:
                raise ValueError("%s invalid JSON: %s" % (where, exc))
            if not isinstance(rec, dict):
                raise ValueError("%s must be a JSON object" % where)
            _finite_tree(rec, where)
            if rec.get("schema") != TRANSITION_SCHEMA:
                raise ValueError("%s transition schema mismatch" % where)
            if rec.get("state_schema") != STATE_SCHEMA:
                raise ValueError("%s state schema mismatch" % where)
            if rec.get("state_schema_fingerprint") != STATE_SCHEMA_FINGERPRINT:
                raise ValueError("%s state schema fingerprint mismatch" % where)
            if rec.get("action_schema_fingerprint") != schema_fingerprint():
                raise ValueError("%s action schema fingerprint mismatch" % where)
            _vector(rec, "state", STATE_DIM, where)
            action = _vector(rec, "action", FULL_N, where)
            _vector(rec, "next_state", STATE_DIM, where)
            _vector(rec, "outcome_proxy", OUTCOME_DIM, where)
            if not isinstance(rec.get("layer_signals"), dict):
                raise ValueError("%s layer_signals must be an object" % where)
            if set(rec["layer_signals"]) != set(LAYER_NAMES):
                raise ValueError("%s must contain exactly four layer signal records" % where)
            for layer, signals in rec["layer_signals"].items():
                if not isinstance(signals, dict):
                    raise ValueError("%s.layer_signals.%s must be an object" %
                                     (where, layer))
                for key in ("new_sketch", "old_sketch", "parameter_update_sketch"):
                    value = signals.get(key)
                    if value is not None and (not isinstance(value, list)
                                              or len(value) != 16):
                        raise ValueError("%s.layer_signals.%s.%s must be length 16" %
                                         (where, layer, key))
            if not isinstance(rec.get("class_signals"), dict):
                raise ValueError("%s class_signals must be an object" % where)
            if any(not str(key).isdigit() for key in rec["class_signals"]):
                raise ValueError("%s class_signals keys must be global class IDs" % where)
            gradient_sketch = rec.get("gradient_sketch")
            if gradient_sketch is not None and (
                    not isinstance(gradient_sketch, list) or len(gradient_sketch) != 128):
                raise ValueError("%s gradient_sketch must be null or length 128" % where)
            jacobian = rec.get("jacobian_sketch")
            if jacobian is not None and (
                    not isinstance(jacobian, list) or len(jacobian) != 64):
                raise ValueError("%s jacobian_sketch must be null or length 64" % where)
            feature_gradient = rec.get("feature_gradient_sketch")
            if feature_gradient is not None and (
                    not isinstance(feature_gradient, list) or len(feature_gradient) != 64):
                raise ValueError("%s feature_gradient_sketch must be null or length 64" % where)
            kd_feature_gradient = rec.get("kd_feature_gradient_sketch")
            if kd_feature_gradient is not None and (
                    not isinstance(kd_feature_gradient, list) or len(kd_feature_gradient) != 64):
                raise ValueError("%s kd_feature_gradient_sketch must be null or length 64" % where)
            info = rec.get("info")
            if not isinstance(info, dict):
                raise ValueError("%s info must be an object" % where)
            proxy_jac = info.get("current_margin_proxy_jacobian_sketch")
            if proxy_jac is not None and (
                    not isinstance(proxy_jac, list) or len(proxy_jac) != 64):
                raise ValueError("%s current margin proxy derivative must be length 64" % where)
            if info.get("outcome_kind") != "training_batch_proxy":
                raise ValueError("%s outcome is not explicitly proxy-qualified" % where)
            if info.get("jacobian_semantics") != \
                    "current_old_prototype_distance_proxy_wrt_feature_mean_v1":
                raise ValueError("%s feature-space Jacobian semantics missing/incorrect" % where)
            if info.get("feature_gradient_semantics") != \
                    "current_batch_total_loss_gradient_wrt_feature_mean_v1":
                raise ValueError("%s total feature-gradient semantics missing/incorrect" % where)
            if info.get("kd_feature_gradient_semantics") != \
                    "current_batch_kd_gradient_wrt_feature_mean_v1":
                raise ValueError("%s KD feature-gradient semantics missing/incorrect" % where)
            intervention = info.get("mechanism_intervention")
            if required_intervention_policy is not None:
                if (not isinstance(intervention, dict)
                        or intervention.get("policy") != required_intervention_policy):
                    raise ValueError("%s missing required intervention policy %s" %
                                     (where, required_intervention_policy))
            if intervention is not None:
                if not isinstance(intervention, dict):
                    raise ValueError("%s invalid causal intervention record" % where)
                if intervention.get("policy") == M07_POLICY:
                    try:
                        validate_m07_intervention(intervention, action)
                    except (TypeError, ValueError, OverflowError) as exc:
                        raise ValueError("%s invalid M07 causal intervention: %s" %
                                         (where, exc))
                elif (int(intervention.get("dimension", -1)) not in range(7)
                      or int(intervention.get("sign", 0)) not in (-1, 1)
                      or not 0.0 < float(intervention.get("propensity", 0.0)) <= 1.0
                      or float(intervention.get("requested_dose", 0.0)) <= 0.0):
                    raise ValueError("%s invalid causal intervention propensity record" % where)
            expected_layer_reg = sum((v - 1.0) ** 2 for v in action[3:]) / 4.0
            if abs(float(info.get("layer_action_regularizer", float("nan")))
                   - expected_layer_reg) > 1e-8:
                raise ValueError("%s layer action regularizer mismatch" % where)
            reward_proxy = rec.get("reward_proxy")
            if not isinstance(reward_proxy, (int, float)) or abs(
                    float(reward_proxy) - float(rec["outcome_proxy"][4])) > 1e-8:
                raise ValueError("%s reward/outcome proxy mismatch" % where)
            if not (0.10 <= action[0] <= 1.50 and 0.0 <= action[1] <= 1.0
                    and 0.50 <= action[2] <= 1.50):
                raise ValueError("%s scalar action outside H6_eff bounds" % where)
            lo, hi = LAYER_CLIP
            if any(v < lo - 1e-8 or v > hi + 1e-8 for v in action[3:]):
                raise ValueError("%s layer action outside bounds" % where)
            if abs(sum(action[3:]) / 4.0 - 1.0) > 1e-5:
                raise ValueError("%s layer scales are not mean-one normalized" % where)
            for i, v in enumerate(action):
                action_min[i] = min(action_min[i], v)
                action_max[i] = max(action_max[i], v)
            count += 1
    if count == 0:
        raise ValueError("empty Transition61 log: %s" % path)
    if expected_count is not None and count != int(expected_count):
        raise ValueError("transition count mismatch: %d != %d" %
                         (count, int(expected_count)))
    return {
        "schema": TRANSITION_SCHEMA,
        "state_schema": STATE_SCHEMA,
        "state_schema_fingerprint": STATE_SCHEMA_FINGERPRINT,
        "action_schema_fingerprint": schema_fingerprint(),
        "transition_count": count,
        "action_min": action_min,
        "action_max": action_max,
        "all_rows_valid": True,
    }
