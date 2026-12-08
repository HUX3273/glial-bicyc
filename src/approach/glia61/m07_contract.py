"""Canonical M07 randomized layer-intervention contract.

This module is deliberately dependency-light so the runtime, transition writer,
and offline audit use exactly the same contrast geometry and probability rules.
"""
from __future__ import annotations

import math

M07_POLICY = "contextual_randomized_layer_consequence"
M07_DIMENSION_COUNT = 3
M07_DOSE = 0.035
M07_TARGET_DIMENSION_PROBABILITY = 1.0 / 3.0
M07_TARGET_SIGN_PROBABILITY = 0.5
M07_TARGET_JOINT_PROPENSITY = (
    M07_TARGET_DIMENSION_PROBABILITY * M07_TARGET_SIGN_PROBABILITY
)
M07_PROPENSITY_SEMANTICS = (
    "P(selected_dimension,observed_sign|pre_action_context)"
)

# Four layer coordinates x three orthonormal zero-sum contrasts.
M07_LAYER_BASIS = (
    (1.0 / math.sqrt(2.0), 1.0 / math.sqrt(6.0), 1.0 / math.sqrt(12.0)),
    (-1.0 / math.sqrt(2.0), 1.0 / math.sqrt(6.0), 1.0 / math.sqrt(12.0)),
    (0.0, -2.0 / math.sqrt(6.0), 1.0 / math.sqrt(12.0)),
    (0.0, 0.0, -3.0 / math.sqrt(12.0)),
)


def m07_realised_layer_dose(action, dimension: int) -> float:
    """Project the canonical seven-component applied action onto contrast d."""
    d = int(dimension)
    if d not in range(M07_DIMENSION_COUNT):
        raise ValueError("M07 contrast dimension must be 0, 1, or 2")
    if len(action) != 7:
        raise ValueError("M07 applied action must have seven components")
    return sum(
        (float(action[3 + i]) - 1.0) * M07_LAYER_BASIS[i][d]
        for i in range(4)
    )


def m07_stabilized_ipw_weight(joint_propensity: float) -> float:
    """Weight an adaptive assignment to the uniform dimension/sign reference."""
    e = float(joint_propensity)
    if not math.isfinite(e) or not 0.0 < e <= 1.0:
        raise ValueError("M07 joint propensity must be in (0, 1]")
    return M07_TARGET_JOINT_PROPENSITY / e


def validate_m07_intervention(record, action, *, atol: float = 1e-7) -> None:
    """Fail-closed validation of M07 probability and applied-action semantics."""
    if not isinstance(record, dict):
        raise ValueError("M07 intervention must be an object")
    try:
        raw_dimension = record["dimension"]
        raw_sign = record["sign"]
        if (isinstance(raw_dimension, bool) or isinstance(raw_sign, bool)
                or float(raw_dimension) != int(raw_dimension)
                or float(raw_sign) != int(raw_sign)):
            raise ValueError("M07 dimension and sign must be exact integers")
        dimension = int(raw_dimension)
        sign = int(raw_sign)
        p_positive = float(record["propensity_positive"])
        p_dimension = float(record["dimension_propensity"])
        p_sign = float(record["sign_propensity"])
        p_joint = float(record["joint_propensity"])
        propensity = float(record["propensity"])
        requested_dose = float(record["requested_dose"])
        realised_dose = float(record["realised_dose"])
        weight = float(record["stabilized_ipw_weight"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("M07 intervention is missing a required numeric field") from exc

    numeric = (p_positive, p_dimension, p_sign, p_joint, propensity,
               requested_dose, realised_dose, weight)
    if not all(math.isfinite(v) for v in numeric):
        raise ValueError("M07 intervention contains non-finite values")
    if dimension not in range(M07_DIMENSION_COUNT) or sign not in (-1, 1):
        raise ValueError("M07 intervention has invalid contrast assignment")
    if record.get("propensity_semantics") != M07_PROPENSITY_SEMANTICS:
        raise ValueError("M07 propensity semantics declaration mismatch")
    if record.get("weighting_target") != "uniform_three_contrasts_and_two_signs":
        raise ValueError("M07 stabilized weighting target declaration mismatch")
    if not 0.25 <= p_positive <= 0.75:
        raise ValueError("M07 positive-sign propensity outside [0.25, 0.75]")
    expected_sign = p_positive if sign == 1 else 1.0 - p_positive
    if abs(p_sign - expected_sign) > atol:
        raise ValueError("M07 realised-sign propensity mismatch")
    if not 0.0 < p_dimension <= 1.0 or not 0.0 < p_sign <= 1.0:
        raise ValueError("M07 assignment factor outside (0, 1]")
    expected_joint = p_dimension * p_sign
    if abs(p_joint - expected_joint) > atol or abs(propensity - expected_joint) > atol:
        raise ValueError("M07 joint propensity factorisation mismatch")
    expected_weight = m07_stabilized_ipw_weight(expected_joint)
    if abs(weight - expected_weight) > atol:
        raise ValueError("M07 stabilized inverse-propensity weight mismatch")
    if abs(requested_dose - M07_DOSE) > atol:
        raise ValueError("M07 requested dose does not match frozen contract")

    if len(action) != 7:
        raise ValueError("M07 applied action must have seven components")
    if (abs(float(action[0]) - 1.0) > atol
            or abs(float(action[1]) - 0.10) > atol
            or abs(float(action[2]) - 1.0) > atol):
        raise ValueError("M07 must keep all H6_eff scalar controls neutral")
    delta = [float(action[3 + i]) - 1.0 for i in range(4)]
    basis = [M07_LAYER_BASIS[i][dimension] for i in range(4)]
    projected = sum(delta[i] * basis[i] for i in range(4))
    if abs(realised_dose - projected) > atol:
        raise ValueError("M07 realised dose does not match canonical applied action")
    if abs(realised_dose - sign * requested_dose) > atol:
        raise ValueError("M07 applied dose differs from assigned signed dose")
    residual = math.sqrt(sum(
        (delta[i] - realised_dose * basis[i]) ** 2 for i in range(4)
    ))
    if residual > atol:
        raise ValueError("M07 applied action contains an unassigned layer contrast")
